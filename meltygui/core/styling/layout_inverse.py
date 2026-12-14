"""Solve a local size or trailing-margin request on an unstyled layout tape."""
from collections import defaultdict
from dataclasses import dataclass
from numbers import Real

import numpy as np

from meltygui import imgui

_PAINT = ("text", "image", "fill", "line", "graphic")
_ITEMS = ("invisible", "button", "child")
_CHECKED = (*_PAINT, *_ITEMS, "outline")
_TOL = 1e-3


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


def _contains(a, b):
    return a[0] <= b[0]+1 and a[1] <= b[1]+1 and a[2] >= b[2]-1 and a[3] >= b[3]-1


def _group(records, target):
    """Join visual leaves to tape indices and walk up to the first enclosing face."""
    window = records[target].window
    paint = [i for i, r in enumerate(records) if r.window == window and r.kind in _PAINT]
    if target not in paint:
        return None
    linked = records[target].leaf is not None
    if linked:
        paint = [i for i in paint if records[i].leaf is not None]
    leaves = [(records[i].leaf if linked else i, _PAINT.index(records[i].kind), *records[i].values)
              for i in paint]
    _, members = imgui.core._visual_groups(leaves)
    groups = [{paint[j] for j in group} for group in members]
    path = sorted((g for g in groups if target in g), key=len)
    face = target
    group = {face}
    if path and not any(records[i].kind == "fill" for i in path[0]):
        group = path[0]
    else:
        for g in path:
            fills = [i for i in g if records[i].kind == "fill" and
                     all(_contains(records[i].values, records[j].values) for j in g)]
            if fills and (records[target].kind != "fill" or target in fills):
                face, group = fills[0], g
                break
    ancestors = {i for g in path if group < g for i in g - group if records[i].kind == "fill"
                 and _contains(records[i].values, records[face].values)}
    return face, group, ancestors, paint


def _goal(records, info, axis, resize):
    """Signed edge movement, protecting the selected face and existing hit boxes."""
    face, group, ancestors, paint = info
    row = records[face]
    box = row.values
    end, cross = axis+2, 1-axis
    first = last = face
    if row.kind != "fill":
        if resize:
            return None
        # An implied row has no face. Its extreme leaves define its edges.
        first = min(group, key=lambda i: records[i].values[axis])
        last = max(group, key=lambda i: records[i].values[end])
        box = tuple((min if k < 2 else max)(records[i].values[k] for i in group) for k in range(4))
    # Coefficients of (additional gap, additional size) for each observed edge.
    fixed, grow, advance = (0., 0.), (0., 1.), (1., 1.)
    rows = []
    later = []
    hits = [i for i, r in enumerate(records) if r.kind in _ITEMS and r.window == row.window]
    # An opening row paints at full height behind a shorter allocation.
    bounds = [i for i in hits if records[i].kind == "invisible"
              and abs(records[i].values[axis] - box[axis]) <= _TOL
              and records[i].values[cross] <= box[cross] + 1
              and records[i].values[cross+2] >= box[cross+2] - 1]
    limit = box[end]
    if len(bounds) == 1:
        limit = min(limit, records[bounds[0]].values[end])
        if limit < box[end]:
            visible = list(box)
            visible[end] = limit
            ancestors.update(i for i in paint if i not in group and records[i].kind == "fill"
                             and _contains(records[i].values, visible))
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
        elif overlap > 0 and v[axis] >= limit - _TOL:
            near = far = advance
            later.append(i)
        elif r.kind in _ITEMS and overlap > 0 and abs(v[axis] - box[axis]) <= 1:
            # An allocation can include its trailing gap, unlike a tight hit box.
            short = i in bounds and limit < box[end]
            separate = short and any(d.kind == "dummy" and d.window == row.window
                                     and abs(d.values[axis] - limit) < _TOL for d in records)
            far = advance if v[end] > box[end] + 1 or (short and not separate) else grow
        for edge, delta in ((axis, near), (end, far), (cross, fixed), (cross+2, fixed)):
            if delta is not None:
                rows.append((None, (i, edge), delta))

    cursor = len(records)-1
    if axis == 1 and records[cursor].window == row.window and records[cursor].values[1] >= limit - _TOL:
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
        if np.max(np.abs(residual)) < _TOL:
            return [(i, float(d)) for i, d in zip(chosen, delta, strict=True) if abs(d) > 1e-10]
    return None


def _prefer(matrix, goal, shared):
    # Link measuring and drawing passes before considering local expressions.
    if shared and (solved := _solve(matrix[:, shared], goal)):
        return [(shared[i], delta) for i, delta in solved]
    return _solve(matrix, goal)


def _anchors(records, rows, matrix, keys, goal, axis, ancestors, face, curves):
    """Measure edge response per pixel of relative gap or size. Moving the
    parent origin shifts its contents too, even when the far edge is fixed."""
    from meltygui.core.styling.layout_trace import _Delta

    near = next((n for n, (a, b, _) in enumerate(rows) if a is None and b == (face, axis)), None)
    if near is None:
        return
    edges = [n for n, (a, b, _) in enumerate(rows) if a is None and b[1] % 2 == axis]
    panels = [n for n in edges if rows[n][1][0] in ancestors]
    # A perpendicular neighbour can share both of the face's edges. Only
    # allow its extent to follow when the measurement also proves the link.
    span = records[face].values[axis::2]
    aligned = {n for n in edges if rows[n][1][1] == axis+2
               and records[rows[n][1][0]].values[axis::2] == span}
    summaries = [matrix[:, j] for j, (source, _) in enumerate(keys)
                 if isinstance(source, _Delta) and source.contribution and matrix[panels, j].any()
                 and all(abs(matrix[n, j]-matrix[near, j]) < _TOL for n in edges if n not in panels)]
    for k in (0, 1):
        responses = []
        for j, key in enumerate(keys):
            if isinstance(key[0], _Delta) or (k == 0 and not matrix[panels, j].any()):
                continue
            gains = [curves.get(((axis, name), key), (0.,))[0] for name in ("space", "size")]
            if None in gains or abs(gains[k]) < _TOL or abs(gains[1-k]) > _TOL:
                continue
            column = matrix[:, j] / gains[k]
            # Compare in the selected face's moving frame. Its external
            # anchor may be fractional and may differ on the other axis.
            relative = column - column[near]
            if all(abs(relative[n] - goal[n, 2*axis+k]) < _TOL
                   or (k == 1 and n in aligned and abs(relative[n]-1) < _TOL)
                   for n in edges if n not in panels):
                responses.append(column[edges])
        if responses and np.ptp(responses, axis=0).max() < _TOL:
            goal[edges, 2*axis+k] = responses[0]
        elif not responses and summaries and np.ptp(summaries, axis=0).max() < _TOL:
            # An independent sum is in contribution units. Keep its signed
            # parent gain, adding only its translation to the ordinary flow.
            goal[edges, 2*axis+k] += summaries[0][edges]
            goal[panels, 2*axis+k] = summaries[0][panels]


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

    def _directions(self, records, group):
        # Only trust a paint-to-frame join if every submitted leaf of that
        # kind is accounted for. Derivatives still have to prove the effect.
        local = set()
        for kind, owners in self.paint.items():
            leaves = [i for i, r in enumerate(records) if r.kind == kind]
            if len(leaves) == len(owners):
                for i, tokens in zip(leaves, owners, strict=True):
                    if i in group:
                        local.update(tokens)
        directions = {}
        aliases = {}
        for key, uses in self.uses.items():
            # A drawing helper may receive only coordinates and a label.
            # Keep the caller's actual numeric field reads in that case,
            # without making unrelated rows or synthetic offsets eligible.
            source, owner = key
            if local and owner not in local and not (isinstance(source, int) and owner in self.arguments):
                continue
            if len({i for i, _ in uses}) != len(uses):
                continue
            labels = tuple(label for _, label in uses)
            if labels not in aliases:
                directions[key] = dict.fromkeys(labels, 1.)
                aliases[labels] = key
        return directions

    def _project(self, tape, target, axes):
        from meltygui.core.styling.layout_axes import Budget, siblings

        records = tape.records
        faces = _group(records, target)
        if faces is None:
            return
        face, group, ancestors, _ = faces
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

        directions = self._directions(records, group)
        for budget in budgets.values():
            directions.update(budget.sources(tape, self))
        curves = tape.sweep([{}], measures, directions)
        columns, keys = [], []
        for key, weights in directions.items():
            if not budgets and not any((m, key) in curves for m in measures):
                continue
            column = _vector(tape.forward(**weights), rows)
            if np.isfinite(column).all() and np.any(column):
                columns.append(column)
                keys.append(key)
        if not columns:
            return
        matrix = np.column_stack(columns)
        goal = np.array([d for _, _, d in rows])
        for j, (_, (index, edge), _) in enumerate(rows):
            if index in ancestors and not matrix[j].any():
                goal[j] = 0
        for axis, resize in axes:
            if axis not in budgets and (ancestors or resize):
                _anchors(records, rows, matrix, keys, goal, axis, ancestors, face, curves)
        spaces = {axis for axis, name in measures if name == "space"}
        return rows, goal, matrix, keys, spans, budgets, face, spaces, _vector(records, rows)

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
        rows, coefficients, matrix, keys, spans, budgets, face, spaces, original = self.projection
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
                for j, (a, (index, edge), _) in enumerate(rows):
                    if a is None and edge % 2 == axis:
                        out[j] = motion.get(index, (0., 0.))[edge//2]
        from meltygui.core.styling.layout_trace import _Delta

        shared = [i for i, (source, _) in enumerate(keys) if not isinstance(source, _Delta)]
        if budgets:
            # At a clamp the two one-sided columns can differ. Query the
            # direction toward the request without changing the cached fit.
            reverse = np.flatnonzero(matrix.T @ goal < 0)
            if reverse.size:
                matrix = matrix.copy()
                for j in reverse:
                    weights = {label: -1. for _, label in self.uses[keys[j]]}
                    direction = _vector(tape.forward(**weights), rows)
                    if np.isfinite(direction).all():
                        matrix[:, j] = -direction
        solved = _prefer(matrix, goal, shared)
        if not solved:
            return
        adjustments, changes, shifts = {}, {}, {}
        for index, delta in solved:
            source, token = key = keys[index]
            for site, label in self.uses[key]:
                if site in adjustments:
                    return
                adjustments[site] = {token: (self.owners[token], delta)}
                shifts[label] = delta
            changes[self.names[source]] = delta
        point = tape.at(**shifts)
        predicted = point.records
        # The closing cursor also carries decisions made after the final leaf.
        if None in predicted[-1].values or not np.allclose(
                _vector(predicted, rows) - original, expected, rtol=0., atol=_TOL):
            return
        return _Placement(self.root, self.signature, self.fields, adjustments, changes, predicted[:-1], point=point)
