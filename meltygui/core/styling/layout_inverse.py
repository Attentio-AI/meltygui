"""Solve a local size or trailing-margin request on an unstyled layout tape."""
from collections import defaultdict
from dataclasses import dataclass
from numbers import Real

import numpy as np

from meltygui import imgui

_PAINT = ("text", "image", "fill", "line", "graphic")
_ITEMS = ("invisible", "button", "child")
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


def _goal(records, target, axis, resize):
    """Specify signed edge movement, protecting the selected face and existing hit boxes."""
    info = _group(records, target)
    if info is None:
        return None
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
    for i in paint + hits:
        r = records[i]
        v = r.values
        overlap = min(box[cross+2], v[cross+2]) - max(box[cross], v[cross])
        near = far = fixed
        if i in ancestors:
            far = advance
        elif i == face:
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
    if not later and not ancestors:
        return None
    next_edge = ((min(later, key=lambda j: records[j].values[axis]), axis) if later else
                 (min(ancestors, key=lambda j: records[j].values[end]), end))
    measures = {"size": ((first, axis), (last, end)), "space": ((last, end), next_edge)}
    for i in ancestors:
        measures[i] = ((i, axis), (i, end))
    return rows, measures, ancestors, group, box[end] - box[axis]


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


class Visual:
    """Candidate uses and their object identities belong to this unstyled submission."""

    def __init__(self, root, sources, args, kwargs):
        self.root = root
        self.sources = sources
        self.signature = _identity(args, kwargs)
        self.reachable = _reachable(args, kwargs)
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
            if local and key[1] not in local:
                continue
            if len({i for i, _ in uses}) != len(uses):
                continue
            labels = tuple(label for _, label in uses)
            if labels not in aliases:
                directions[key] = dict.fromkeys(labels, 1.)
                aliases[labels] = key
        return directions

    def _project(self, tape, target, axis, resize):
        records = tape.records
        objective = _goal(records, target, axis, resize)
        if objective is None:
            return None
        rows, measures, ancestors, group, span = objective
        goal = np.array([d for _, _, d in rows])
        directions = self._directions(records, group)
        curves = tape.sweep([{}], measures, directions)
        columns, keys = [], []
        for key, weights in directions.items():
            if not any((m, key) in curves for m in measures):
                continue
            column = _vector(tape.forward(**weights), rows)
            if np.isfinite(column).all() and np.any(column):
                columns.append(column)
                keys.append(key)
        if not columns:
            return None
        matrix = np.column_stack(columns)
        # A fixed background has no response to any relevant row measurement.
        for j, (_, (index, edge), _) in enumerate(rows):
            if index in ancestors and edge == axis+2 and not matrix[j].any():
                goal[j] = 0
        return rows, goal, matrix, keys, span, _vector(records, rows)

    def solve(self, tape, target, bottom, height, right, width):
        if (bottom or height) and (right or width):
            raise ValueError("Solve one layout axis at a time")
        if not 0 <= target < len(tape.records)-1:
            raise IndexError(target)
        if not (bottom or height or right or width):
            return _Placement(self.root, self.signature, self.fields, {}, {}, tape.records[:-1])
        axis = 0 if right or width else 1
        gap, size = (bottom, height) if axis else (right, width)
        selection = target, axis, bool(size)
        if selection != self.selection:
            self.projection = self._project(tape, *selection)
            self.selection = selection
        if self.projection is None:
            return None
        rows, coefficients, matrix, keys, span, original = self.projection
        if span + size <= 0:
            return None
        goal = coefficients @ (gap, size)
        # Prefer a shared measurement across the sizing and drawing passes.
        # Only introduce extra degrees of freedom when those are insufficient.
        from meltygui.core.styling.layout_trace import _Delta

        shared = [i for i, (source, _) in enumerate(keys) if not isinstance(source, _Delta)]
        solved = _solve(matrix[:, shared], goal) if shared else None
        if solved:
            solved = [(shared[i], delta) for i, delta in solved]
        else:
            solved = _solve(matrix, goal)
        if not solved:
            return None
        adjustments, changes, shifts = {}, {}, {}
        for index, delta in solved:
            source, token = key = keys[index]
            for site, label in self.uses[key]:
                if site in adjustments:
                    return None
                adjustments[site] = {token: (self.owners[token], delta)}
                shifts[label] = delta
            changes[self.names[source]] = delta
        # The local Jacobian may have crossed a clamp or a Python guard.
        predicted = tape.at(**shifts).records
        moved = _vector(predicted, rows) - original
        if not np.allclose(moved, goal, rtol=0., atol=_TOL):
            return None
        return _Placement(self.root, self.signature, self.fields, adjustments, changes, predicted[:-1])
