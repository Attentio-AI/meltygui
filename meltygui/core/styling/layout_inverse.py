"""Solve a local size or trailing-margin request on an unstyled layout tape."""
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from math import isfinite
from numbers import Real

import numpy as np

from meltygui import imgui
from meltygui.core.styling.layout_axes import Budget, anchored, siblings
from meltygui.core.styling.layout_relations import (
    ITEMS,
    TOL,
    Elements,
    Measurements,
    Rates,
    contains,
)


def _identity(args, kwargs):
    def token(v):
        if isinstance(v, (list, tuple)):
            return type(v), tuple(map(id, v))
        if isinstance(v, (str, int, float, bool, type(None))):
            return type(v), v
        return id(v)
    return tuple(map(token, args)), {k: token(v) for k, v in kwargs.items()}


def _reachable(args, kwargs):
    """Only reuse item objects supplied by the caller. A temporary copy in
    a loop would have a new identity during placement."""
    pending = list(args) + list(kwargs.values())
    seen = set()
    while pending:
        value = pending.pop()
        if id(value) in seen or (type(value) not in (str, list, tuple, dict) and isinstance(value, (Real, type(None)))):
            continue
        seen.add(id(value))
        if type(value) in (list, tuple):
            pending.extend(value)
        elif type(value) is dict:
            pending.extend(value.values())
    return seen


def _owners(scope):
    # A measuring helper sometimes receives a wrapper around the object
    # passed directly to the painter. Never use equal dimensions as identity.
    for obj in scope:
        if type(obj) not in (str, list, tuple, dict) and isinstance(obj, (Real, type(None), type)):
            continue
        yield obj
        if type(obj) is dict:
            for child in obj.values():
                if isinstance(child, (dict, tuple)):
                    yield child


def _matches(measured, root, args, kwargs):
    if root is not measured.root or _identity(args, kwargs) != measured.signature:
        return False
    for mapping, name, original in measured.fields:
        value = mapping.get(name)
        if not isinstance(value, Real) or value != original:
            return False
    return True


@dataclass
class _Placement:
    root: object
    signature: tuple
    fields: tuple
    adjustments: dict
    changes: dict
    records: tuple
    before: object = None
    point: object = None

    def check(self, root, args, kwargs):
        if not _matches(self, root, args, kwargs):
            raise ValueError("Layout changed, record the unstyled layout again")

    def measure(self, site, value, scope):
        changes = self.adjustments.get(site)
        if changes:
            for obj in _owners(scope):
                change = changes.get(id(obj))
                if change and change[0] is obj:
                    return value + change[1]
        return value


def _goal(records, info, axis, resize):
    """Signed edge movement, protecting the selected face and existing hit boxes."""
    face, group, ancestors, paint = info.index, info.members, info.parents, info.paint
    row = records[face]
    box = info.bounds
    end, cross = axis+2, 1-axis
    first = last = face
    if row.kind != "fill":
        if resize:
            return None
        # An implied row has no face. Its extreme leaves define its edges.
        first = min(group, key=lambda i: records[i].values[axis])
        last = max(group, key=lambda i: records[i].values[end])
    # Coefficients of (additional gap, additional size) for each observed edge.
    fixed, grow, advance = (0., 0.), (0., 1.), (1., 1.)
    rows = []
    later = []
    hits = [i for i, r in enumerate(records) if r.kind in ITEMS and r.window == row.window]
    limit, reserved = info.allocation(records, hits, axis)
    if limit < box[end]:
        visible = list(box)
        visible[end] = limit
        ancestors.update(i for i in paint if i not in group and records[i].kind == "fill"
                         and contains(records[i].values, visible))
    strokes = [i for i, r in enumerate(records) if r.kind == "outline" and r.window == row.window]
    for i in paint + hits + strokes:
        r = records[i]
        v = r.values
        overlap = min(box[cross+2], v[cross+2]) - max(box[cross], v[cross])
        near = far = fixed
        if i in ancestors:
            far = advance
        elif i == face or (r.kind == "outline" and v == box):
            far = grow
        elif i in group:
            if resize:
                # Labels may move inside a resized face. Preserve their size.
                rows.append(((i, axis), (i, end), fixed))
                near = far = None
        elif overlap > 0 and v[axis] >= limit - TOL:
            near = far = advance
            later.append(i)
        elif r.kind in ITEMS and overlap > 0 and abs(v[axis] - box[axis]) <= 1:
            # An allocation can include its trailing gap, unlike a tight hit box.
            far = advance if v[end] > box[end] + 1 or i == reserved else grow
        for edge, delta in ((axis, near), (end, far), (cross, fixed), (cross+2, fixed)):
            if delta is not None:
                rows.append((None, (i, edge), delta))

    cursor = len(records)-1
    if axis == 1 and records[cursor].window == row.window and records[cursor].values[1] >= limit - TOL:
        rows.append((None, (cursor, axis), advance))
        later.append(cursor)
    measures = {"size": ((first, axis), (last, end))}
    if later or ancestors:
        next_edge = ((min(later, key=lambda j: records[j].values[axis]), axis) if later else
                     (min(ancestors, key=lambda j: records[j].values[end]), end))
        measures["space"] = ((last, end), next_edge)
    elif not resize:
        return
    for i in (*ancestors, *strokes):
        measures[i] = ((i, axis), (i, end))
    return rows, measures, box[end] - box[axis]


def _vector(records, rows):
    def edge(ref):
        return records[ref[0]].values[ref[1]] if ref else 0.
    return np.array([float("nan") if (x := edge(a)) is None or (y := edge(b)) is None else y - x
                     for a, b, _ in rows])


def _solve(matrix, goal):
    """Pivot on the column most aligned with the residual, keeping the solution sparse."""
    chosen = []
    residual = goal
    norms = np.linalg.norm(matrix, axis=0)
    unit = matrix / np.where(norms, norms, 1.)
    for _ in range(matrix.shape[1]):
        scores = np.abs(unit.T @ residual)
        scores[chosen] = 0
        best = scores.max()
        if best <= 1e-10:
            break
        # Rounding a normalized column must not switch between proportional
        # inputs as the number of following rows changes.
        pivot = int(np.argmax(scores >= best * (1 - 1e-12)))
        chosen.append(pivot)
        basis = matrix[:, chosen]
        q, r = np.linalg.qr(basis, mode="reduced")
        delta = np.linalg.lstsq(r, q.T @ goal, rcond=1e-9)[0]
        residual = goal - basis @ delta
        if np.max(np.abs(residual)) < TOL:
            return [(i, float(d)) for i, d in zip(chosen, delta, strict=True) if abs(d) > 1e-10]
    return None


def _prefer(matrix, goal, shared):
    # Link measuring and drawing passes before considering local expressions.
    if shared and (solved := _solve(matrix[:, shared], goal)):
        return [(shared[i], delta) for i, delta in solved]
    return _solve(matrix, goal)


def leading(offsets):
    """Move the cursor before reading an item's geometry."""
    def enter(fn, args, kwargs):
        for axis, values in enumerate(offsets):
            if values:
                for owner in _owners((*args, *kwargs.values())):
                    amount = values.get((fn, id(owner)))
                    if amount:
                        point = list(imgui.get_cursor_screen_pos())
                        point[axis] += amount
                        imgui.set_cursor_screen_pos(point)
                        break
    return enter if any(offsets) else None


class Fit:
    """Only the requested edge differences and eligible local directions enter QR."""

    def __init__(self, tape, rows, directions):
        self.rows = rows
        self.original = _vector(tape.records, rows)
        self.matrix, self.directions = self._columns(tape, directions)

    def _columns(self, tape, directions, negative=()):
        measures = {i: (a, b) for i, (a, b, _) in enumerate(self.rows)}
        inputs = {d: d.weights for d in directions}
        for d in negative:
            inputs[d] = {label: -v for label, v in d.weights.items()}
        rates = Rates(tape, measures, inputs)
        # Materialize only usable, nonzero columns of this request.
        active = {d for _, d in rates.curves}
        active.difference_update(d for (_, d), (v,) in rates.curves.items() if v is None or not isfinite(v))
        selected = [d for d in directions if d in active]
        indices = {d: j for j, d in enumerate(selected)}
        matrix = np.zeros((len(self.rows), len(indices)))
        for (i, d), (value,) in rates.curves.items():
            if d in indices:
                matrix[i, indices[d]] = -value if d in negative else value
        return matrix, selected

    def place(self, tape, visual, goal, expected, *, local=False, reverse=False):
        matrix, directions = self.matrix, self.directions
        if reverse:
            # At a clamp the two one-sided responses can differ.
            negative = {directions[j] for j in np.flatnonzero(matrix.T @ goal < 0)}
            if negative:
                matrix, directions = self._columns(tape, directions, negative)
        if not directions:
            return
        shared = [j for j, d in enumerate(directions) if d.shared]
        solved = _prefer(matrix, goal, shared)
        if not solved:
            return
        adjustments, changes, shifts = {}, {}, {}
        entries = {}, {}
        for j, delta in solved:
            d = directions[j]
            if shifts.keys() & d.weights.keys():
                return
            shifts.update((name, weight * delta) for name, weight in d.weights.items())
            if d.entry is not None:
                entries[d.entry].update((k, v * delta) for k, v in d.offsets.items())
                continue
            for (site, token), weight in d.offsets.items():
                if local and site in adjustments:
                    return
                adjustments.setdefault(site, {})[token] = (visual.owners[token], weight * delta)
            changes[visual.names[d.source]] = delta
        point = tape.at(**shifts)
        predicted = point.records
        # The closing cursor carries decisions made after the final leaf.
        if None in predicted[-1].values or not np.allclose(
                _vector(predicted, self.rows) - self.original, expected, rtol=0., atol=TOL):
            return
        return _Placement(visual.root, visual.signature, visual.fields, adjustments, changes,
                          predicted[:-1] if local else predicted, leading(entries), point)


def _anchors(records, fit, goal, axis, ancestors, face, rates):
    """A resize may also drive a perpendicular sibling with the same span."""
    edges = [n for n, (a, b, _) in enumerate(fit.rows) if a is None and b[1] % 2 == axis]
    refs = [fit.rows[n][1] for n in edges]
    if (face, axis) not in refs:
        return
    origin = refs.index((face, axis))
    panels = [n for n, (i, _) in enumerate(refs) if i in ancestors]
    span = records[face].values[axis::2]
    aligned = {n for n, (i, k) in enumerate(refs) if k == axis+2 and records[i].values[axis::2] == span}

    def columns(name, other):
        for j, direction in enumerate(fit.directions):
            gain = rates[(axis, name), direction]
            if (axis, other) in rates.measures:
                cross = rates[(axis, other), direction]
                if cross is None or abs(cross) > TOL:
                    gain = None
            yield direction, gain, fit.matrix[edges, j]

    for k, (name, other) in enumerate((("space", "size"), ("size", "space"))):
        if (axis, name) in rates.measures:
            col = 2*axis+k
            goal[edges, col] = anchored(columns(name, other), goal[edges, col], origin, panels,
                                        sizing=bool(k), aligned=aligned if k else ())


class Visual:
    """Candidate uses and their object identities belong to this unstyled submission."""

    def __init__(self, root, sources, args, kwargs):
        self.root = root
        self.sources = sources
        self.signature = _identity(args, kwargs)
        self.reachable = _reachable(args, kwargs)
        self.arguments = {id(v) for v in (*args, *kwargs.values())}
        self.uses = defaultdict(list)
        self.names = {}
        self.owners = {}
        self.count = 0
        self.paint = defaultdict(list)
        self.selection = None
        self.projection = None
        self.fields = ()

    def observations(self, run):
        self.elements = Elements(run.tape.records)
        # Keep only actual numeric reads. Do not run properties or application
        # code again to validate a placement.
        fields = []
        for key, (label, _) in run.seeds.items():
            if key[0] != "field":
                continue
            _, token, member, _ = key
            owner = run.owners.get(token)
            mapping = owner if type(owner) is dict else getattr(owner, "__dict__", None)
            if mapping is not None and isinstance(mapping.get(member), Real):
                fields.append((mapping, member, run.inputs[label]))
        self.fields = tuple(fields)
        self.dimensions = {label: run.inputs[label] for key, (label, _) in run.seeds.items()
                           if key[0] == "viewport" or (key[0] == "local" and key[1] is self.root.fn)}

    def recorder(self, run):
        from meltygui_imgui.layout import _Scalar

        def measure(site, value, scope):
            if isinstance(site, str):
                self.paint[site].append({id(obj) for obj in _owners(scope) if not isinstance(obj, _Scalar)})
                return value
            if type(value) not in (int, float, _Scalar) and (isinstance(value, bool) or not isinstance(value, Real)):
                return value
            source = self.sources[site]
            if isinstance(source, str):
                if not isinstance(value, _Scalar) or value.node <= 1:
                    return value
                name, source = source, value.node
            else:
                name = source.__name__
            label = None
            for obj in _owners(scope):
                token = id(obj)
                if token not in self.reachable:
                    continue
                if label is None:
                    self.names[source] = name
                    self.count += 1
                    label = f"@{self.count} {name}"
                self.owners[token] = obj
                self.uses[source, token].append((site, label))
            return value + run.tape.seed(label, 0) if label else value

        return measure

    @cached_property
    def measurements(self):
        return Measurements(self.elements.records, self)

    def _project(self, tape, target, axes):
        records = tape.records
        faces = self.elements.face(target)
        if faces is None:
            return
        face, ancestors = faces.index, faces.parents
        rows, measures, spans, budgets = [], {}, {}, {}
        for axis, resize in axes:
            objective = _goal(records, faces, axis, resize)
            if objective is None:
                return
            edges, sizes, span = objective
            spans[axis] = span
            for a, b, d in edges:
                if len(axes) == 1 or b[1] % 2 == axis:
                    rows.append((a, b, (0., 0.) * axis + d + (0., 0.) * (1-axis)))
            measures.update({(axis, name): m for name, m in sizes.items()})
            if not resize and records[face].kind == "fill" and self.dimensions:
                peers, parent = siblings(records, face, ancestors, axis)
                budget = Budget.find(tape, self.dimensions, axis, peers, parent)
                if budget:
                    budgets[axis] = budget

        directions = dict(self.measurements.local(faces.members))
        for budget in budgets.values():
            directions.update(budget.sources(tape, self.measurements))
        rates = Rates(tape, measures, {d: d.weights for d in directions.values()})
        active = {d for _, d in rates.curves}
        fit = Fit(tape, rows, [d for d in directions.values() if budgets or d in active])
        if not fit.directions:
            return
        goal = np.array([d for _, _, d in rows])
        for j, (_, (index, _), _) in enumerate(rows):
            if index in ancestors and not fit.matrix[j].any():
                goal[j] = 0
        for axis, resize in axes:
            if axis not in budgets and (ancestors or resize):
                _anchors(records, fit, goal, axis, ancestors, face, rates)
        spaces = {axis for axis, name in measures if name == "space"}
        return fit, goal, spans, budgets, face, spaces

    def solve(self, tape, target, bottom, height, right, width):
        if not 0 <= target < len(tape.records)-1:
            raise IndexError(target)
        if not (bottom or height or right or width):
            return _Placement(self.root, self.signature, self.fields, {}, {}, tape.records[:-1])
        request = (right, width, bottom, height)
        if not np.isfinite(request).all():
            return
        axes = tuple((k, bool(request[2*k+1])) for k in (0, 1) if any(request[2*k:2*k+2]))
        selection = target, axes
        if selection != self.selection:
            self.projection = self._project(tape, *selection)
            self.selection = selection
        if self.projection is None:
            return
        fit, coefficients, spans, budgets, face, spaces = self.projection
        if any(request[axis*2] and axis not in spaces for axis in spans):
            return
        if any(span + request[axis*2+1] <= 0 for axis, span in spans.items()):
            return
        goal = coefficients @ request
        expected = goal.copy() if budgets else goal
        for axis, budget in budgets.items():
            gap = request[axis*2]
            offsets = [gap if n > budget.edges[face] else 0. for n in range(len(budget.targets))]
            for linear, out in ((True, goal), (False, expected)):
                motion = budget.motion(tape, offsets, gap, linear=linear)
                if motion is None:
                    return
                for j, (a, (index, edge), _) in enumerate(fit.rows):
                    if a is None and edge % 2 == axis:
                        out[j] = motion.get(index, (0., 0.))[edge//2]
        return fit.place(tape, self, goal, expected, local=True, reverse=bool(budgets))
