"""One positive unit of one measured input, on the submitted layout.

Use inspect_layout immediately after a prepared draw in the same @gui body.
The caller keeps just a selection. Nothing here runs application drawing code.
"""
from dataclasses import dataclass
from math import isfinite

from meltygui import imgui

_NEAR = 6.0
_SIDES = ("left", "top", "right", "bottom")
_OPPOSITE = (2, 3, 0, 1)


def _segments(records):
    """Cursor and size observations are pairs. Only rectangles have selectable sides."""
    edges = {}
    for i, record in enumerate(records):
        if len(record.values) != 4 or any(v is None or not isfinite(v) for v in record.values):
            continue
        left, t, r, b = record.values
        if record.kind == "text":
            # A constant offset clears the glyphs without changing the response.
            left -= 3.0
            t -= 3.0
            r += 3.0
            b += 3.0
        if b > t:
            edges[i, 0, record.kind] = (left, t, left, b)
            edges[i, 2, record.kind] = (r, t, r, b)
        if r > left:
            edges[i, 1, record.kind] = (left, t, r, t)
            edges[i, 3, record.kind] = (left, b, r, b)
    return edges


def _hit(edges, x, y):
    best = None
    distance = _NEAR * _NEAR
    for edge, (left, t, r, b) in edges.items():
        dx = max(left - x, 0.0, x - r)
        dy = max(t - y, 0.0, y - b)
        d = dx * dx + dy * dy
        if d <= distance:
            distance = d
            best = edge
    return best


def _rate(response, edge):
    i, side, _ = edge
    return response[i].values[side]


@dataclass(slots=True)
class _Offset:
    weights: dict


def _measurements(probe):
    """Expose the solver's shared helper and field offsets, in paint order."""
    visual = probe.visual
    if visual is None or not visual.uses:
        return probe.inputs

    from meltygui.core.styling.layout_trace import _Delta

    # The sizing pass can run backwards. A row is the recorded owner, never
    # the position of a seed in that pass or a match on its numeric value.
    rows = {token: [] for paints in visual.paint.values() for owners in paints for token in owners}
    for (source, token), weights in visual._directions(probe.tape.records, ()).items():
        if len(weights) > 1 and not isinstance(source, _Delta):
            rows.setdefault(token, []).append((visual.names[source], weights))

    inputs = probe.inputs.copy()
    for index, (token, fields) in enumerate((item for item in rows.items() if item[1]), 1):
        owner = visual.owners[token]
        key = owner.get("uid", owner.get("id")) if type(owner) is dict else owner
        tag = str(key) if type(key) in (str, int) else ""
        if not tag or len(tag) > 16 or not tag.isprintable():
            tag = f"row {index}"
        for name, weights in sorted(fields, key=lambda field: field[0]):
            label = f"{name} [{tag}]"
            unique = label
            suffix = 1
            while unique in inputs:
                suffix += 1
                unique = f"{label}#{suffix}"
            inputs[unique] = _Offset(weights)
    return inputs


def _weights(inputs, name):
    value = inputs[name]
    return value.weights if isinstance(value, _Offset) else {name: 1}


def _controllers(tape, inputs, edge):
    """Only a pick asks the other directions. Prefer a changing span over a translation."""
    matches = []
    uncertain = False
    i, side, _ = edge
    # A pick needs just two scalars per direction. Only the chosen
    # direction needs a complete set of rectangles for paint.
    at = i, side
    measures = {"edge": (None, at), "span": ((i, _OPPOSITE[side]), at)}
    rates = tape.sweep([{}], measures, {name: _weights(inputs, name) for name in inputs})
    for name in inputs:
        rate = rates.get(("edge", name))
        if rate is None:
            continue  # A zero rate is absent from the sparse result.
        if rate[0] is None:
            uncertain = True
        else:
            matches.append((name, ("span", name) not in rates))
    return [name for name, _ in sorted(matches, key=lambda match: match[1])], uncertain


def _anchor(records, response, edges):
    """For a menu pick, mark a small painted span that grows one for one when possible."""
    def rank(edge):
        i, side, kind = edge
        other = _OPPOSITE[side]
        change = response[i].values
        gain = 0.0
        if change[other] is not None:
            gain = change[side] - change[other]
            if side < 2:
                gain = -gain
        box = records[i].values
        return (kind not in ("fill", "outline", "image"), gain != 1, gain <= 0, gain == 0,
                side < 2, abs(box[side] - box[other]))

    return min((edge for edge in edges if _rate(response, edge)), key=rank, default=None)


def _response(tape, inputs, edges, selection, picked=None):
    """A saved selection stores a source, a side and the result of the last pick, never a tape."""
    source, target, rank, count, uncertain = selection or (None, None, 0, 0, False)
    if source not in inputs or target not in edges:
        if source not in inputs:
            source = next(iter(inputs), None)
        target = None
        rank = count = 0
        uncertain = False
    if picked is not None:
        repeat = count > 0 and picked == target
        matches, uncertain = _controllers(tape, inputs, picked)
        count = len(matches)
        rank = 0
        if matches:
            if repeat and source in matches:
                rank = (matches.index(source) + 1) % count
            source = matches[rank]
        target = picked
    response = tape.forward(**_weights(inputs, source)) if source is not None else tape.forward()
    if target is None:
        target = _anchor(tape.records, response, edges)
    result = source, target, rank, count, uncertain
    return selection if result == selection else result, response


def _label(edge, labels):
    i, side, kind = edge
    name = (labels or {}).get(i, f"{kind.capitalize()} {i + 1}")
    return f"{name}  {_SIDES[side]}"


def _status(selection, response, labels):
    source, target, rank, count, uncertain = selection
    if source is None and target is None:
        return "No measured inputs"
    if target is None:
        return "No measured movement"
    title = _label(target, labels)
    value = _rate(response, target)
    if value is None:
        return f"{title}   Unknown"
    if not value:
        if count:
            return f"{title}   No change"
        return f"{title}   " + ("No known input" if uncertain else "Fixed")
    if count > 1:
        return f"{title}   Input {rank + 1}/{count}"
    if uncertain:
        return f"{title}   Other inputs unknown"
    return title


def _choices(inputs):
    """Keep long lists of field reads accessible through the dropdown's submenus."""
    names = tuple(inputs)
    if len(names) <= 16:
        return names
    return {f"{i + 1} - {min(i + 12, len(names))}": {name: name for name in names[i:i + 12]}
            for i in range(0, len(names), 12)}


@dataclass(slots=True)
class _Reading:
    """One value for the picker to edit and return with its updated readout."""
    tape: object
    inputs: dict
    choices: tuple | dict
    edges: dict
    labels: dict | None
    hot: tuple | None
    selection: tuple
    response: tuple

    @property
    def amount(self):
        value = self.inputs[self.selection[0]]
        return "offset +1" if isinstance(value, _Offset) else f"{value:g}  + 1"

    def choose(self, source):
        state = (source, None, 0, 0, False)
        self.selection, self.response = _response(self.tape, self.inputs, self.edges, state)


def inspect_layout(probe, event, selection=(), *, inputs=None, labels=None, primary=False, bar=None):
    """Paint signed edge responses on an existing drawing and return the selection to keep.

        plan = prepare(panel, visual=True)

        @gui
        def preview(input_value: list, event=None, selection=(), draw_state=None):
            probe = plan(input_value)
            draw_state.selection = inspect_layout(probe, event, selection)

    Middle-click an edge to choose an input, again to cycle. Use primary=True only
    on a dedicated preview where left clicks on edges are available. The source
    menu picks any input directly. A visual probe also lists row-local offsets
    such as "one [b]". One unit is added to all paired reads on that row together.
    For a completed Recorder pass inputs={seed_name: value} for its measurements.
    Optional labels maps record indices to titles.

    A floating readout takes no layout space. To dock it in space already reserved
    by the caller, pass bar=(left, top, width). Use unstyled geometry as in prepare.
    To disable, use the ordinary drawing view in place of this preview. The demo
    in cleanslate/layout_derivatives.py shows both paths.
    """
    from meltygui.view.common.layout_inspector_view import controls, paint

    if inputs is None and hasattr(probe, "tape"):
        tape, inputs = probe.tape, _measurements(probe)
    else:
        tape = probe
        if inputs is None:
            inputs = {}
    edges = _segments(tape.records)
    event.mouse_moved()
    hot = _hit(edges, event.x, event.y) if event.is_hovered() else None
    if primary:
        clicked = event.left_mouse_clicked()
        if hot is None:
            event.reach(0.0, 0.0, 0.0, 0.0)
        else:
            left, t, r, b = edges[hot]
            event.reach(left - _NEAR, t - _NEAR, r + _NEAR, b + _NEAR)
    else:
        clicked = event.middle_mouse_clicked()
    selection, response = _response(tape, inputs, edges, selection, hot if clicked else None)
    reading = _Reading(tape, inputs, _choices(inputs), edges, labels, hot, selection, response)
    if bar is None:
        bottom = max((line[3] for line in edges.values()), default=0.0)
        wide, tall = imgui.get_main_viewport().size
        width = min(600.0, max(1.0, wide - 16.0))
        height = 134.0 if width >= 535.0 else 210.0
        top = min(bottom + 10.0, max(0.0, tall - height - 68.0))
        initial = {"left": 8.0, "top": top, "width": width, "height": height}
        placement = {"melty_window": True, "initial": initial}
    else:
        x, y, width = bar
        placement = {"left": x, "top": y, "width": width, "height": None}
    cursor = imgui.get_cursor_screen_pos() if bar is not None else None
    try:
        changed, chosen = controls(reading, name="Derivatives", primary=primary, **placement)
    finally:
        if cursor is not None:
            imgui.set_cursor_screen_pos(cursor)
    if changed and chosen.selection[0] in inputs:
        reading.choose(chosen.selection[0])
    paint(imgui.get_window_draw_list(), edges, reading.response, reading.selection[1], hot)
    return reading.selection
