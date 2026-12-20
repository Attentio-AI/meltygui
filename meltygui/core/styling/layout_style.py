"""Explicit measured placement for a retained view. Ordinary styles use native flow."""
from bisect import bisect_right
from itertools import count, pairwise

import numpy as np

from meltygui import imgui
from meltygui.core.styling.layout_axes import (
    Budget,
    anchored,
    families,
    members,
    spacing,
)
from meltygui.core.styling.layout_inverse import (
    Fit,
    _matches,
    _owners,
    _Placement,
    leading,
)
from meltygui.core.styling.layout_relations import CHECKED, ITEMS, TOL, Direction, Rates

# Automatic tracing is restricted to plain drawing code. In particular a
# dual number must never escape through a model write or a nested view.
_CALLS = {
    "range", "enumerate", "zip", "reversed", "min", "max", "abs", "len", "sum", "bool",
    "get_cursor_screen_pos", "get_cursor_pos", "get_content_region_available",
    "get_window_draw_list", "get_item_rect_min", "get_item_rect_max", "get_item_rect_size",
    "get_text_line_height", "calc_text_size", "set_cursor_pos", "set_cursor_screen_pos",
    "set_cursor_pos_x", "set_cursor_pos_y", "invisible_button", "dummy", "same_line",
    "is_item_clicked", "is_item_hovered", "is_item_active", "is_item_visible",
    "add_rect_filled", "add_rect", "add_text", "add_image", "push_clip_rect", "pop_clip_rect",
    "push_id", "pop_id", "push_style_var", "pop_style_var", "begin_group", "end_group",
}


def _vertical_margin(margin):
    if hasattr(margin, "_palette"):
        stops = margin._palette[0]
        return any(callable(stop) or stop[1] or stop[3] for stop in stops)
    return callable(margin) or margin[1] or margin[3]


def entry_points(run, visual):
    """Probe the cursor before row helpers and inline rows for a leading margin."""
    visual.starts = {}
    calls = count()

    def enter(fn, args, kwargs):
        tokens = {id(obj) for obj in _owners((*args, *kwargs.values())) if id(obj) in visual.reachable}
        if not tokens:
            return
        x, y = imgui.get_cursor_screen_pos()
        n = next(calls)
        labels = f"entry {n} x", f"entry {n} y"
        for token in tokens:
            key = fn, token
            visual.starts[key] = labels if key not in visual.starts else None
        imgui.set_cursor_screen_pos((x + run.tape.seed(labels[0], 0), y + run.tape.seed(labels[1], 0)))

    return enter


def _project(probe, targets, axis):
    """One directional query per distinct source, independent of the row count."""
    tape, visual = probe.tape, probe.visual
    records = tape.records
    end = axis + 2
    if records[-1].values[axis] + TOL < records[targets[-1]].values[end]:
        return
    faces = set(targets)
    panels = [i for i, r in enumerate(records) if r.kind == "fill" and i not in faces
              and r.values[axis] <= records[targets[0]].values[axis]
              and r.values[end] >= records[targets[-1]].values[end]]
    # Query just relative strides and sizes together. Materialize all the
    # rectangles only once, when verifying a proposed joint movement.
    sources = dict(visual.measurements.repeated(targets))
    directions = {source: {label: 1 for _, uses in active for _, label in uses}
                  for source, active in sources.items()}
    measures = {a: ((a, axis), (b, axis)) for a, b in pairwise((*targets, len(records)-1))}
    measures.update({("size", i): ((i, axis), (i, end)) for i in (*targets, *panels)})
    rates = Rates(tape, measures, directions)
    flows, summaries, shared = [], [], []
    wrapping = set()
    for source, active in sources.items():
        if any(rates[("size", i), source] != 0 for i in targets):
            continue
        gains = [rates[i, source] for i in targets]
        if None in gains:
            continue
        sizes = {i: v for i in panels if (v := rates[("size", i), source]) != 0}
        if None in sizes.values():
            continue
        wrapping.update(sizes)
        if any(gains):
            if sizes:
                shared.append((source, active, gains))
            else:
                flows.append((source, active, gains))
        elif sizes:
            from meltygui.core.styling.layout_trace import _Delta

            scale = len(active) if isinstance(source, _Delta) and source.contribution else next(iter(sizes.values()))
            summaries.append((source, active, scale))
    for flow in shared:
        yield *flow, None, wrapping
    # A separately computed total and the row stride can have independent
    # sources. Couple them by their measured effects, never by equal literals.
    for flow in flows:
        for summary in summaries or (None,):
            yield *flow, summary, wrapping


def _verify(records, predicted, axis, targets, amounts, wrapping):
    """Check the joint solution, including prepainted backgrounds and hit rectangles."""
    end = axis+2
    starts = [records[i].values[axis] for i in targets]
    ends = [records[i].values[end] for i in targets]
    pushes = [0.]
    for front, back in amounts:
        pushes.append(pushes[-1] + front + back)
    faces = set(targets)
    for i, (before, after) in enumerate(zip(records, predicted, strict=True)):
        if before.kind not in CHECKED:
            continue
        box = before.values
        if None in after.values:
            return False
        motion = [b - a for a, b in zip(box, after.values, strict=True)]
        if abs(motion[1-axis]) > TOL or abs(motion[3-axis]) > TOL:
            return False
        if box[axis] <= starts[0] and box[end] >= ends[-1] and i not in faces:
            expected = pushes[-1] if i in wrapping else 0.
            if abs(motion[axis]) > TOL or abs(motion[end] - expected) > TOL:
                return False
            continue
        n = bisect_right(starts, box[axis] + TOL) - 1
        near = far = pushes[n] + amounts[n][0] if n >= 0 else 0.
        if n >= 0 and before.kind in ITEMS and box[end] > ends[n] + 1:
            far = pushes[n+1]
        if abs(motion[axis] - near) > TOL or abs(motion[end] - far) > TOL:
            return False
    cursor = predicted[-1].values[axis]
    return cursor is not None and abs(cursor - records[-1].values[axis] - pushes[-1]) < TOL


def _options(visual, active, amounts):
    if not amounts[0][0]:
        yield None, None, spacing(amounts)
        return
    # Before the first row there is no preceding gap. Probe the row entry
    # and account separately for helpers used to size a surrounding panel.
    first = active[0][0]
    for (fn, token), labels in visual.starts.items():
        if token != first or not labels:
            continue
        for summary in (None, *(site for site, _ in active[0][1])):
            yield fn, summary, [b for _, b in amounts]


def _place(probe, targets, axis, amounts, columns):
    visual, tape = probe.visual, probe.tape
    for source, active, gains, panel, wrapping in columns:
        for entry, summary, gaps in _options(visual, active, amounts):
            offsets, shifts, entries = {}, {}, ({}, {})
            for (token, uses), gain, gap, (front, _) in zip(active, gains, gaps, amounts, strict=True):
                if not gain:
                    break
                if entry and front:
                    labels = visual.starts.get((entry, token))
                    if not labels:
                        break
                    entries[axis][entry, token] = shifts[labels[axis]] = front
                for site, label in uses:
                    change = (gap + (front if site == summary else 0.)) / gain
                    if change:
                        offsets.setdefault(site, {})[token] = (visual.owners[token], change)
                        shifts[label] = change
            else:
                if panel:
                    _, contributions, scale = panel
                    change = sum(a + b for a, b in amounts) / scale
                    for token, uses in contributions:
                        for site, label in uses:
                            offsets.setdefault(site, {})[token] = (visual.owners[token], change)
                            shifts[label] = change
                point = tape.at(**shifts)
                predicted = point.records
                if not _verify(tape.records, predicted, axis, targets, amounts, wrapping):
                    continue
                # Multiple inputs can move precisely the same gap. Apply one
                # verified offset in source order, never their sum.
                changes = {visual.names[source]: amounts}
                if panel:
                    changes[visual.names[panel[0]]] = amounts
                return _Placement(visual.root, visual.signature, visual.fields, offsets, changes,
                                  predicted, leading(entries), point)
    return None


def _directions(sources, gaps, *, separate=False):
    """One column per expression, weighted by the individual spacing requests."""
    for source, active in sources:
        sites = [site for site, _ in active[0][1]] if separate and len(active[0][1]) > 1 else [None]
        for site in sites:
            direction = Direction.weighted(source, active, gaps, site)
            if direction.weights:
                yield direction


def _entries(visual, sources, axis, amounts):
    """Keep the cursor entry independent from a separately measured wrapping total."""
    seen = set()
    for _, active in sources:
        tokens = tuple(token for token, _ in active)
        if tokens in seen:
            continue
        seen.add(tokens)
        for (fn, token), labels in visual.starts.items():
            if not labels or token != tokens[0]:
                continue
            offsets, weights = {}, {}
            for key, (front, _) in zip(tokens, amounts, strict=True):
                labels = visual.starts.get((fn, key))
                if not labels:
                    break
                offsets[fn, key] = weights[labels[axis]] = front
            else:
                yield Direction(None, weights, offsets, entry=axis)


def _anchor(tape, choices, axis, targets, offsets, panel, terminal, total):
    if panel is None:
        return 0., (0., 0.)
    # Sample just the relative advance and the intended panel and face edges.
    edges = [(i, k) for i in (*targets, panel) for k in (axis, axis+2)]
    measures = {edge: (None, edge) for edge in edges}
    sample, amount = next(((i, v) for i, v in zip(targets, offsets, strict=True) if v), (terminal, total))
    if sample is not None and amount:
        measures["advance"] = ((targets[0], axis), (sample, axis))
    rates = Rates(tape, measures, {d: d.weights for d in choices})

    def columns():
        for d in choices:
            change = rates["advance", d]
            gain = change / amount if change is not None else None
            yield d, gain, np.array([rates[e, d] for e in edges], dtype=float)

    desired = np.repeat([*offsets, 0.], 2)
    motion = anchored(columns(), desired, 0, [len(edges)-2, len(edges)-1])
    return motion[0], motion[-2:]


def _joint(probe, families):
    """Solve all active levels together. The linear fit selects adjustments.
    Replay at the actual span checks clamp handoffs and every paint and hit edge."""
    tape, visual = probe.tape, probe.visual
    records = tape.records
    edges = [(None, (i, k), None) for i, r in enumerate(records)
             if r.kind in CHECKED for k in range(4)]
    columns, axes = [], set()
    linear, expected = {}, {}

    def add(goal, index, axis, change):
        key = index, axis
        goal[key] = goal.get(key, 0.) + change

    for axis, targets, amounts, panel in families:
        axes.add(axis)
        first = amounts[0][0]
        gaps = spacing(amounts)
        offsets = [0.]
        for gap in gaps:
            offsets.append(offsets[-1]+gap)
        total = offsets.pop()
        sources = list(visual.measurements.repeated(targets))
        choices = list(_directions(sources, gaps))
        if not choices:
            return
        if first:
            columns.extend(_entries(visual, sources, axis, amounts))
            columns.extend(_directions(sources, gaps, separate=True))
        else:
            columns.extend(choices)
        starts = [v+lead for v, (lead, _) in zip(offsets, amounts, strict=True)] if first else offsets
        budget = Budget.find(tape, visual.dimensions, axis, targets, panel)
        if budget:
            columns.extend(d for _, d in budget.sources(tape, visual.measurements))
            for goal in (linear, expected):
                motion = budget.motion(tape, starts, total, linear=goal is linear)
                if motion is None:
                    return
                for i, (near, far) in motion.items():
                    add(goal, i, axis, near)
                    add(goal, i, axis+2, far)
            continue

        slots = members(records, targets, axis)
        if not slots:
            return
        end = records[targets[-1]].values[axis+2]
        terminal = next((i for i in range(max(slots)+1, len(records)) if records[i].kind == "cursor"
                         and records[i].window == records[targets[0]].window
                         and records[i].values[axis] >= end-TOL), None)
        anchor, growth = _anchor(tape, choices, axis, targets, offsets, panel, terminal, total)
        if terminal is None and gaps[-1] and not any(growth):
            return
        if terminal is not None:
            edges.append((None, (terminal, axis), None))
        for goal in (linear, expected):
            if terminal is not None:
                add(goal, terminal, axis, anchor+total)
            if panel is not None:
                add(goal, panel, axis, growth[0])
                add(goal, panel, axis+2, growth[1])
            for i, n in slots.items():
                add(goal, i, axis, anchor+starts[n])
                add(goal, i, axis+2, anchor+starts[n])

    fit = Fit(tape, edges, columns)
    goal = np.array([linear.get(edge, 0.) for _, edge, _ in edges])
    verified = [expected.get(edge, 0.) for _, edge, _ in edges]
    placement = fit.place(tape, visual, goal, verified)
    if placement:
        return (2 if len(axes) == 2 else axes.pop()), placement


def _plain(result, args, placement=None):
    """The temporary numeric objects must not enter the renderer's return cache."""
    from meltygui_imgui.layout import _Scalar

    def unpack(value):
        if isinstance(value, _Scalar):
            return placement.point._value(value) if placement is not None else value.value
        if any(value is arg for arg in args.values()):
            return value
        if isinstance(value, tuple):
            items = tuple(map(unpack, value))
            if all(a is b for a, b in zip(items, value, strict=True)):
                return value
            return type(value)(*items) if hasattr(value, "_fields") else items
        if type(value) is list:
            for i, entry in enumerate(value):
                value[i] = unpack(entry)
        elif type(value) is dict:
            for key, entry in value.items():
                value[key] = unpack(entry)
        return value

    return unpack(result)


class Layout:
    """One view's neutral recording. No side effects occur until the view is submitted."""

    def __init__(self, fn):
        self.code = fn.__code__
        self.plan = None
        self.probe = None
        self.applied = None
        self.selection = self.request = None
        self.columns = ()
        self.skipped = False

    def _solution(self, scope):
        probe = self.probe
        groups = imgui.core._layout_margins(scope, probe.visual.elements.leaves)
        if self.request != groups:
            self.request, self.applied = groups, None
            family, sequences = families(groups, probe.tape.records)
            # A flow-only fit must not push a previously pinned edge out of
            # the viewport. Check independent extent reads before trying it.
            if family is not None and len(sequences) == 1 and probe.visual.dimensions:
                axis, targets, _, panel = sequences[0]
                if Budget.find(probe.tape, probe.visual.dimensions, axis, targets, panel):
                    family = None
            if family is not None and len(sequences) <= 1:
                axis, targets, amounts = family
                if self.selection != (axis, targets):
                    self.columns = tuple(_project(probe, targets, axis))
                    self.selection = (axis, targets)
                self.applied = _place(probe, targets, axis, amounts, self.columns)
            if self.applied is None and sequences:
                joint = _joint(probe, sequences)
                if joint:
                    axis, self.applied = joint
                    self.selection = axis, None
        return self.applied

    def hosted(self, scope, app, *args):
        if self.plan is None:
            from meltygui.core.styling.layout_children import Children

            self.plan = Children.hosted(app.namespace)
        return self.plan.draw(self, scope, app.run, *args)

    def draw(self, scope, fn, args):
        app = args.get("app")
        if app is not None and hasattr(imgui.core, "_layout_row"):
            from meltygui.core.rendering.gui_module import App

            if isinstance(app, App):
                app.layout = self, scope
                try:
                    return fn(**args)
                finally:
                    app.layout = None
        if self.skipped:
            return fn(**args)
        if "begin_child" in self.code.co_names and hasattr(imgui.core, "_layout_row"):
            from meltygui.core.styling.layout_children import Children

            if self.plan is None:
                self.plan = Children.direct(fn)
                if self.plan is None:
                    self.skipped = True
                    return fn(**args)
            return self.plan.draw(self, scope, self.plan.submit, fn, args)
        if not any(type(v) in (tuple, list) and v for v in args.values()):
            self.probe = self.applied = None
            return fn(**args)
        if self.plan is None or not self.plan._current():
            from meltygui.core.styling.layout_basis import _Probe
            from meltygui.core.styling.layout_trace import Plan

            try:
                self.plan = Plan(fn, _Probe, None, None, True, automatic=True)
            except (OSError, TypeError, ValueError, SyntaxError, RecursionError):
                self.skipped = True
                return fn(**args)
            if not self.plan.sources or not any(
                b.draws and {"add_rect_filled", "add_text", "add_image"}.intersection(b.original.co_names)
                for b in self.plan.bodies
            ):
                self.skipped = True
                return fn(**args)
            across = {"same_line", "set_cursor_pos", "set_cursor_screen_pos", "set_cursor_pos_x"}
            self.vertical_only = not any(across.intersection(b.original.co_names) for b in self.plan.bodies)
            self.probe = None
        plan = self.plan
        if self.probe is not None:
            visual = self.probe.visual
            if (not _matches(visual, plan.root, (), args) or
                    (plan.viewport and self.room != imgui.get_content_region_available())):
                self.probe = None
        if self.probe is None:
            # Purely lateral insets on a stack already use native placement.
            if self.vertical_only and not _vertical_margin(scope.items):
                return fn(**args)
            if plan.viewport:
                self.room = imgui.get_content_region_available()
            imgui.core._layout_take(scope, -1)
            probe, result = plan._record((), args)
            self.probe = probe
            self.applied = self.selection = self.request = None
            self.columns = ()
            if probe.visual.uses and probe.visual.elements.leaves:
                self._solution(scope)
            if self.applied is not None and imgui.core._layout_commit(
                    scope, self.selection[0], self.applied.records):
                return _plain(result, args, self.applied)
            # A capture that cannot be repositioned uses ordinary layout on
            # the next requested frame. Never execute a body twice in one frame.
            scope.styles().owner.wake_next(scope.node)
            return _plain(result, args)

        placement = self._solution(scope)
        if placement is None:
            return fn(**args)
        imgui.core._layout_take(scope, self.selection[0])
        return plan.place(placement, **args)
