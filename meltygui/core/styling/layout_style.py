"""Connect relative margins to measured sibling flow inside a retained view."""
from bisect import bisect_right
from itertools import count, pairwise

from meltygui import imgui
from meltygui.core.styling.layout_inverse import (
    _ITEMS,
    _PAINT,
    _TOL,
    _matches,
    _owners,
    _Placement,
)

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


def _leading(offsets, axis):
    def enter(fn, args, kwargs):
        for owner in _owners((*args, *kwargs.values())):
            amount = offsets.get((fn, id(owner)))
            if amount:
                point = list(imgui.get_cursor_screen_pos())
                point[axis] += amount
                imgui.set_cursor_screen_pos(point)
                return
    return enter


def _family(groups, records):
    """One row or column of peers. Leave mixed nesting to native placement."""
    parents = {parent for _, parent, _ in groups if parent >= 0}
    peers = [(target, parent, sides) for i, (target, parent, sides) in enumerate(groups) if i not in parents]
    if not peers or len({parent for _, parent, _ in peers}) != 1:
        return None
    for axis in (1, 0):
        end = axis + 2
        ordered = sorted(peers, key=lambda p: records[p[0]].values[axis])
        if not any(sides[axis] or sides[end] for _, _, sides in ordered):
            continue
        boxes = [records[i].values for i, _, _ in ordered]
        if any(a[end] > b[axis] + _TOL for a, b in pairwise(boxes)):
            continue
        if max(b[1-axis] for b in boxes) >= min(b[3-axis] for b in boxes):
            continue
        return axis, tuple(i for i, _, _ in ordered), tuple((s[axis], s[end]) for _, _, s in ordered)
    return None


def _sources(visual, records, targets):
    """Join the paint site to all uses of the same measurement on that object."""
    owners = {}
    for kind, tokens in visual.paint.items():
        leaves = [i for i, r in enumerate(records) if r.kind == kind]
        if len(leaves) == len(tokens):
            owners.update(zip(leaves, tokens, strict=True))
    by_owner = {}
    for (source, token), uses in visual.uses.items():
        if len(uses) == 1 or len({site for site, _ in uses}) == len(uses):
            by_owner.setdefault(token, {})[source] = uses
    choices = []
    for index in targets:
        row = {}
        for token in owners.get(index, ()):
            for source, uses in by_owner.get(token, {}).items():
                if source not in row or len(uses) > len(row[source][1]):
                    row[source] = token, uses
        choices.append(row)
    if not choices:
        return
    for source in choices[0]:
        if all(source in row for row in choices):
            active = [row[source] for row in choices]
            if len({token for token, _ in active}) == len(active):
                yield source, active


def _project(probe, targets, axis):
    """One directional query per distinct source, independent of the row count."""
    tape, visual = probe.tape, probe.visual
    records = tape.records
    end = axis + 2
    if records[-1].values[axis] + _TOL < records[targets[-1]].values[end]:
        return
    faces = set(targets)
    panels = [i for i, r in enumerate(records) if r.kind == "fill" and i not in faces
              and r.values[axis] <= records[targets[0]].values[axis]
              and r.values[end] >= records[targets[-1]].values[end]]
    # Query just relative strides and sizes together. Materialize all the
    # rectangles only once, when verifying a proposed joint movement.
    sources = dict(_sources(visual, records, targets))
    directions = {source: {label: 1 for _, uses in active for _, label in uses}
                  for source, active in sources.items()}
    measures = {a: ((a, axis), (b, axis)) for a, b in pairwise((*targets, len(records)-1))}
    measures.update({("size", i): ((i, axis), (i, end)) for i in (*targets, *panels)})
    curves = tape.sweep([{}], measures, directions)
    flows, summaries, shared = [], [], []
    wrapping = set()
    for source, active in sources.items():
        if any((("size", i), source) in curves for i in targets):
            continue
        gains = [curves.get((i, source), (0,))[0] for i in targets]
        if None in gains:
            continue
        sizes = {i: curves[("size", i), source][0] for i in panels if (("size", i), source) in curves}
        if None in sizes.values():
            continue
        wrapping.update(sizes)
        if any(gains):
            if sizes:
                shared.append((source, active, gains))
            else:
                flows.append((source, active, gains))
        elif sizes:
            summaries.append((source, active, next(iter(sizes.values()))))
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
    for leading, trailing in amounts:
        pushes.append(pushes[-1] + leading + trailing)
    faces = set(targets)
    for i, (before, after) in enumerate(zip(records, predicted, strict=True)):
        if before.kind not in _PAINT and before.kind not in _ITEMS and before.kind != "outline":
            continue
        box = before.values
        if None in after.values:
            return False
        motion = [b - a for a, b in zip(box, after.values, strict=True)]
        if abs(motion[1-axis]) > _TOL or abs(motion[3-axis]) > _TOL:
            return False
        if box[axis] <= starts[0] and box[end] >= ends[-1] and i not in faces:
            expected = pushes[-1] if i in wrapping else 0.
            if abs(motion[axis]) > _TOL or abs(motion[end] - expected) > _TOL:
                return False
            continue
        n = bisect_right(starts, box[axis] + _TOL) - 1
        near = far = pushes[n] + amounts[n][0] if n >= 0 else 0.
        if n >= 0 and before.kind in _ITEMS and box[end] > ends[n] + 1:
            far = pushes[n+1]
        if abs(motion[axis] - near) > _TOL or abs(motion[end] - far) > _TOL:
            return False
    cursor = predicted[-1].values[axis]
    return cursor is not None and abs(cursor - records[-1].values[axis] - pushes[-1]) < _TOL


def _options(visual, active, amounts):
    # A shared first edge lets the preceding item's spacing supply every
    # subsequent leading margin, including a signed overlap.
    if not amounts[0][0]:
        gaps = [b + (amounts[i+1][0] if i+1 < len(amounts) else 0.)
                for i, (_, b) in enumerate(amounts)]
        yield None, None, gaps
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
            offsets, shifts, leading = {}, {}, {}
            for (token, uses), gain, gap, (front, _) in zip(active, gains, gaps, amounts, strict=True):
                if not gain:
                    break
                if entry and front:
                    labels = visual.starts.get((entry, token))
                    if not labels:
                        break
                    leading[entry, token] = shifts[labels[axis]] = front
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
                before = _leading(leading, axis) if leading else None
                return _Placement(visual.root, visual.signature, visual.fields, offsets, changes,
                                  predicted, before, point)
    return None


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
        self.leaves = ()
        self.selection = self.request = None
        self.columns = ()
        self.skipped = False

    def _solution(self, scope):
        probe = self.probe
        groups = imgui.core._layout_margins(scope, self.leaves)
        if self.request != groups:
            self.request, self.applied = groups, None
            family = _family(groups, probe.tape.records)
            if family is not None:
                axis, targets, amounts = family
                if self.selection != (axis, targets):
                    self.columns = tuple(_project(probe, targets, axis))
                    self.selection = (axis, targets)
                self.applied = _place(probe, targets, axis, amounts, self.columns)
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
            if not _matches(visual, plan.root, (), args):
                self.probe = None
        if self.probe is None:
            # Purely lateral insets on a stack already use native placement.
            if self.vertical_only and not _vertical_margin(scope.margin):
                return fn(**args)
            imgui.core._layout_take(scope, -1)
            probe, result = plan._record((), args)
            self.probe = probe
            self.applied = self.selection = self.request = None
            self.columns = ()
            self.leaves = tuple((i, _PAINT.index(r.kind), *r.values)
                                for i, r in enumerate(probe.tape.records) if r.kind in _PAINT)
            if probe.visual.uses and self.leaves:
                self._solution(scope)
            if self.applied is not None and imgui.core._layout_commit(
                    scope, self.selection[0], self.applied.records):
                return _plain(result, args, self.applied)
            # A capture that cannot be repositioned uses ordinary layout on
            # the next requested frame. Never execute a body twice in one frame.
            scope.levels().owner.wake_next(scope.node)
            return _plain(result, args)

        placement = self._solution(scope)
        if placement is None:
            return fn(**args)
        imgui.core._layout_take(scope, self.selection[0])
        return plan.place(placement, **args)
