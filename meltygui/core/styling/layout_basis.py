"""Opt-in layout analysis. Only trace() submits a view. All probes use its tape."""
import ast
import inspect
import textwrap
from collections import defaultdict, deque
from dataclasses import dataclass
from numbers import Real
from types import CodeType, FunctionType

import numpy as np
from meltygui_imgui.layout import Recorder

from meltygui import imgui

# Geometric positional arguments, excluding identifiers, labels and colours.
_SINKS = {
    "dummy": (0, 2), "button": (1, 3), "invisible_button": (1, 3), "begin_child": (1, 3),
    "same_line": (0, 2), "set_cursor_pos": (0, 1), "set_cursor_screen_pos": (0, 1),
    "set_cursor_pos_x": (0, 1), "set_cursor_pos_y": (0, 1),
    "add_rect": (0, 4), "add_rect_filled": (0, 4), "add_text": (0, 2), "add_image": (1, 3),
}
_COORDS = {"width", "height", "position", "spacing", "x", "y", "local_pos", "screen_pos",
           "pos_x", "pos_y", "upper_left_x", "upper_left_y", "lower_right_x", "lower_right_y", "a", "b"}


class _Slice(ast.NodeVisitor):
    """One symbol graph for the whole body, including control dependencies."""

    def __init__(self):
        self.sources = {}
        self.origins = {}
        self.literals = set()
        self.controls = []
        self.exits = set()
        self.roots = set()

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.origins[node] = self.sources.get(node.id, (None,))

    def visit_Return(self, node):
        self.generic_visit(node)
        self.exits.update(self.controls)

    def visit_If(self, node):
        self.visit(node.test)
        self.controls.append(node.test)
        before = self.sources.copy()
        for statement in node.body:
            self.visit(statement)
        yes, self.sources = self.sources, before
        for statement in node.orelse:
            self.visit(statement)
        self.controls.pop()
        for name in yes.keys() | self.sources.keys():
            left, right = yes.get(name, (None,)), self.sources.get(name, (None,))
            if left != right:
                self.sources[name] = tuple(dict.fromkeys(left + right))

    def visit_Call(self, node):
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        if name in _SINKS:
            start, stop = _SINKS[name]
            self.roots.update(node.args[start:stop])
            self.roots.update(k.value for k in node.keywords if k.arg in _COORDS)
            self.roots.update(self.controls)
            self.roots.update(self.exits)
        self.generic_visit(node)

    def visit_Assign(self, node):
        self.visit(node.value)
        for target in node.targets:
            for part in ast.walk(target):
                if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Store):
                    self.sources[part.id] = (node.value, *self.controls)
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, Real):
                        self.literals.add(node.value)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit_Assign(ast.Assign(targets=[node.target], value=node.value))

    def visit_AugAssign(self, node):
        self.visit(node.value)
        if isinstance(node.target, ast.Name):
            name = node.target.id
            self.origins[node.target] = self.sources.get(name, (None,))
            self.sources[name] = (node.target, node.value, *self.controls)

    def sites(self):
        pending, expanded, sites = list(self.roots), set(), {}
        while pending:
            expr = pending.pop()
            if expr in expanded:
                continue
            expanded.add(expr)
            for ref in ast.walk(expr):
                if (isinstance(ref, ast.Attribute) and isinstance(ref.ctx, ast.Load)
                        and isinstance(ref.value, (ast.Name, ast.Attribute))):
                    sites[ref] = ast.unparse(ref)
                for value in self.origins.get(ref, ()):
                    if value is None:
                        sites[ref] = ref.id
                    elif value in self.literals:
                        sites[value] = ref.id
                    else:
                        pending.append(value)
        return sites


class _Instrument(ast.NodeTransformer):
    def __init__(self, sites):
        self.sites = sites

    def _read(self, name, value):
        read = ast.Name(id="__layout_read", ctx=ast.Load())
        return ast.Call(read, [ast.Constant(name), value], [])

    def visit_AugAssign(self, node):
        # The first read of an argument may be implicit, as in height += gap.
        name = self.sites.pop(node.target, None)
        self.generic_visit(node)
        if name is None:
            return node
        start = ast.Assign([node.target], self._read(name, ast.Name(name, ast.Load())))
        return [ast.copy_location(start, node), node]

    def visit(self, node):
        result = super().visit(node)
        if node not in self.sites:
            return result
        return ast.copy_location(self._read(self.sites[node], result), node)


def _instrument(draw, read):
    source, start = inspect.getsourcelines(draw)
    tree = ast.parse(textwrap.dedent("".join(source)))
    body, = tree.body
    if not isinstance(body, ast.FunctionDef):
        raise TypeError("Expected a source-backed draw function")
    unsupported = (ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Global, ast.Nonlocal,
                   ast.Yield, ast.YieldFrom, ast.For, ast.While, ast.comprehension, ast.NamedExpr)
    if any(isinstance(n, (*unsupported, ast.FunctionDef)) for stmt in body.body for n in ast.walk(stmt)):
        raise ValueError("Trace a single draw body without loops, nested scopes or global writes")
    # Bind original defaults once. Compiling the copy must never run a decorator,
    # annotation or default expression again.
    body.decorator_list = []
    body.returns = None
    args = body.args
    args.defaults = []
    args.kw_defaults = [None] * len(args.kwonlyargs)
    for arg in ast.walk(args):
        if isinstance(arg, ast.arg):
            arg.annotation = None
    graph = _Slice()
    graph.visit(body)
    _Instrument(graph.sites()).visit(body)
    ast.increment_lineno(ast.fix_missing_locations(tree), start - 1)
    namespace = {**draw.__globals__, **inspect.getclosurevars(draw).nonlocals, "__layout_read": read}
    module = compile(tree, draw.__code__.co_filename, "exec")
    code, = (c for c in module.co_consts if isinstance(c, CodeType))
    return FunctionType(code, namespace)


def trace(draw, /, *args, **kwargs):
    """Submit one plain Python drawing function in the current ImGui window."""
    if inspect.ismethod(draw):
        args = (draw.__self__, *args)
        draw = draw.__func__
    bound = inspect.signature(draw).bind(*args, **kwargs)
    bound.apply_defaults()
    tape, inputs, seeded = Recorder(), {}, {}

    def read(name, value):
        if value is max:
            return tape.maximum
        if value is min:
            return tape.minimum
        if isinstance(value, bool) or not isinstance(value, Real):
            return value
        if name not in seeded:
            inputs[name] = float(value)
            seeded[name] = tape.seed(name, value)
        elif inputs[name] != value:
            raise ValueError(f"{name} changed during layout recording")
        return seeded[name]

    submit = _instrument(draw, read)
    with tape:
        submit(*bound.args, **bound.kwargs)
    return _Probe(tape, inputs)


@dataclass(frozen=True)
class _Step:
    values: dict
    geometry: tuple
    basis: tuple
    singular_values: tuple
    unknown: int
    nonsmooth: int


@dataclass(frozen=True)
class _Report:
    steps: tuple
    recapture: tuple


class _QR:
    """Keep just R as additional rows arrive. Orthogonal transforms preserve column geometry."""

    def __init__(self, names):
        self.names = names
        self.r = np.empty((0, len(names)))

    def update(self, rows, priority):
        if len(rows):
            self.r = np.linalg.qr(np.vstack((self.r, rows)), mode="r")
        if not self.r.size:
            return (), ()
        lengths = np.linalg.norm(self.r, axis=0)
        work = self.r / np.where(lengths > 0, lengths, 1)
        spectrum = np.linalg.svd(work, compute_uv=False)
        threshold = 1e-8 * spectrum[0]
        # Column-pivoted QR on the small, unit-scaled R. Prefer a local
        # measurement when two remaining columns explain the same movement.
        chosen = []
        for _ in range(np.count_nonzero(spectrum > threshold)):
            norms = np.linalg.norm(work, axis=0)
            best = norms.max()
            if best <= threshold:
                break
            pivot = min(np.flatnonzero(norms >= best * (1 - 1e-10)), key=priority)
            chosen.append(self.names[pivot])
            q = work[:, pivot] / norms[pivot]
            for _ in range(2):
                work -= np.outer(q, q @ work)
            work[:, pivot] = 0
        return tuple(chosen), tuple(map(float, spectrum))


def _regions(records):
    """Use the original visual groups as a locality preference, never as proof of dependence."""
    windows = defaultdict(list)
    kinds = ("text", "image", "fill", "line", "graphic")
    for i, r in enumerate(records):
        if r.leaf is not None and r.kind in kinds:
            windows[r.window].append((i, kinds.index(r.kind), *r.values))
    groups = []
    for leaves in windows.values():
        _, members = imgui.core._visual_groups(leaves)
        groups.extend({leaves[i][0] for i in group} for group in members)
    return groups


def _features(records, measures):
    if measures is not None:
        for (i, a), (j, b) in measures.values():
            x, y = records[i].values[a], records[j].values[b]
            yield None if x is None or y is None else y - x
        return
    # Sizes and offsets from the preceding rectangle preserve translations
    # without repeating every ancestor's motion throughout a stack.
    previous = {}
    for r in records:
        if len(r.values) != 4:
            continue
        x, y, right, bottom = r.values
        left, top = previous.get(r.window, (0, 0))
        for start, end in ((left, x), (top, y), (x, right), (y, bottom)):
            yield None if start is None or end is None else end - start
        previous[r.window] = (right, bottom)


def _smooth(columns):
    # A tie can have a different derivative on each side. Such a row
    # cannot be used as a linear map, even if all its components are known.
    positive, negative = np.asarray(columns, dtype=float).transpose(1, 2, 0)
    known = np.isfinite(positive).all(axis=1) & np.isfinite(negative).all(axis=1)
    smooth = np.isclose(positive, -negative, rtol=1e-8, atol=1e-10).all(axis=1)
    return positive[known & smooth], int(sum(~known)), int(sum(known & ~smooth))


def _signs(gates):
    return tuple(None if g is None else (g > 0) - (g < 0) for g, _ in gates.values())


def _crossings(values, bounds, gaps, slopes):
    """Walk along a bounded input to just past a predicted switch."""
    for name, (lo, hi) in bounds.items():
        for sign, end, rates in ((1, hi, slopes[name][0]), (-1, lo, slopes[name][1])):
            room = sign * (end - values[name])
            if room <= 0:
                continue
            distances = sorted({-gap / rate for gap, rate in zip(gaps, rates, strict=True)
                                if gap is not None and rate and 0 <= -gap / rate < room})
            for distance, following in zip(distances, [*distances[1:], room]):
                # Stay inside a narrow interval between two nearby switches.
                step = distance + min((hi - lo) * .001, (following - distance) / 2)
                yield {**values, name: values[name] + sign * step}


@dataclass
class _Probe:
    tape: Recorder
    inputs: dict

    def explore(self, bounds, measures=None, *, limit=12):
        """Find independent directions for selected edges, including latent switches.

        Bounds control exploration only. Each input remains an independent
        candidate. A Python guard crossing is a request for a new submission.
        """
        if limit < 1:
            raise ValueError("At least one configuration is required")
        for name, (lo, hi) in bounds.items():
            if not np.isfinite([lo, hi]).all() or not lo <= self.inputs[name] <= hi:
                raise ValueError(f"Bounds must include the recorded {name}")
        names = tuple(self.inputs)
        if not names:
            return _Report((_Step({}, (), (), (), 0, 0),), ())
        edges = None if measures is None else [end for pair in measures.values() for end in pair]
        groups = _regions(self.tape.records)
        affected = [set() for _ in names]

        def locality(i):
            visible = affected[i]
            span = min((len(group) for group in groups if visible <= group), default=np.inf)
            return (not visible, span, len(visible), i)

        geometry, joint = _QR(names), _QR(names)
        steps, recapture = [], []
        seen, signatures = set(), set()
        queue = deque([(self.inputs.copy(), True)])
        for side in (0, 1):
            queue.append(({**self.inputs, **{k: b[side] for k, b in bounds.items()}}, True))
        guards = None
        while queue and len(steps) < limit:
            values, endpoint = queue.popleft()
            key = tuple(values.values())
            if key in seen:
                continue
            seen.add(key)
            point = self.tape.at(**values)
            gates = point.boundaries(edges)
            signs = _signs(gates)
            current = [sign for (kind, _), sign in zip(gates, signs, strict=True) if kind == "guard"]
            if guards is None:
                guards = current
            if current != guards:
                # After the first changed guard, later signs are unknown. Two
                # original thresholds can therefore have identical signatures.
                if not endpoint or signs not in signatures:
                    recapture.append(values)
                signatures.add(signs)
                continue
            if not endpoint and signs in signatures:
                continue
            signatures.add(signs)

            columns, slopes = [], {}
            for i, name in enumerate(names):
                local, rates = [], []
                for sign in (1, -1):
                    direction = {name: sign}
                    records = point.forward(**direction)
                    local.append(list(_features(records, measures)))
                    rates.append([v for _, v in point.boundaries(edges, **direction).values()])
                    affected[i].update(j for j, r in enumerate(records)
                                       if r.leaf is not None and any(r.values))
                columns.append(local)
                slopes[name] = rates
            observed, unknown, ties = _smooth(columns)
            decisions, missing, corners = _smooth(list(slopes.values()))
            active, _ = geometry.update(observed, locality)
            basis, spectrum = joint.update(np.vstack((observed, decisions)), locality)
            steps.append(_Step(values, active, basis, spectrum, unknown + missing, ties + corners))
            gaps = [g for g, _ in gates.values()]
            proposals = list(_crossings(values, bounds, gaps, slopes))
            queue.extendleft((candidate, False) for candidate in reversed(proposals))
        return _Report(tuple(steps), tuple(recapture))
