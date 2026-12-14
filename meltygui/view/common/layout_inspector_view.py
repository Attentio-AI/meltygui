"""Edges on the caller's draw list, with a separate source picker and readout.

Use meltygui.inspect_layout. The colours and stroke widths here apply to the key too.
"""
from math import sqrt

from meltygui import gui, imgui, style
from meltygui.core.styling.layout_inspector import _label, _rate, _Reading, _status
from meltygui.view.common.choice_view import draw_dropdown

_BACK = (0.12, 0.15, 0.20, 1.0)
_INK = (0.94, 0.96, 1.0)
_DIM = (0.67, 0.74, 0.83)
_POSITIVE = (0.21, 0.90, 0.75)
_NEGATIVE = (1.00, 0.43, 0.49)
_ZERO = (0.43, 0.51, 0.62)
_UNKNOWN = (0.78, 0.67, 0.98)
_PICK = (1.00, 0.80, 0.32)
_SHADOW = (0.04, 0.06, 0.09)
_KEY = ((1, "+ right / down"), (-1, "- left / up"), (0, "0 still"), (None, "unknown"))


def _stroke(value):
    if value is None:
        return _UNKNOWN, 1.5
    if not value:
        return _ZERO, 1.0
    colour = _POSITIVE if value > 0 else _NEGATIVE
    strength = sqrt(abs(value))
    return (*colour, 0.50 + min(0.50, strength * 0.50)), 1.0 + min(4.0, 2.0 * strength)


def _line(draw, segment, value, faint=False):
    colour, width = _stroke(value)
    if faint:
        colour = (*colour[:3], 0.22 if value == 0 else 0.70)
        width = max(1.0, width * 0.45)
    if value is not None:
        draw.add_line(*segment, colour, width)
        return
    left, t, r, b = segment
    x0, y0 = draw.get_clip_rect_min()
    x1, y1 = draw.get_clip_rect_max()
    left, t, r, b = max(x0, left), max(y0, t), min(x1, r), min(y1, b)
    if r < left or b < t:
        return
    if left == r:
        for y in range(0, int(b - t) + 1, 9):
            draw.add_line(left, t + y, r, min(b, t + y + 5), colour, width)
    else:
        for x in range(0, int(r - left) + 1, 9):
            draw.add_line(left + x, t, min(r, left + x + 5), b, colour, width)


def paint(draw, edges, response, target, hot):
    """A white hover and gold handles leave the signed colour on the picked line."""
    for edge, segment in edges.items():
        i, side, kind = edge
        if edge != hot and edge != target:
            _line(draw, segment, response[i].values[side], kind == "text")
    for edge, colour in ((hot, _INK), (target, _PICK)):
        if edge is None or (edge == target and colour == _INK):
            continue
        line = edges[edge]
        i, side, _ = edge
        rate = response[i].values[side]
        width = _stroke(rate)[1]
        draw.add_line(*line, _SHADOW, width + 5.0)
        draw.add_line(*line, colour, width + 3.0)
        if rate is None:
            draw.add_line(*line, _SHADOW, width + 1.0)
        _line(draw, line, rate)
        if edge == target:
            for x, y in (line[:2], line[2:]):
                draw.add_circle_filled(x, y, 5.5, _SHADOW)
                draw.add_circle_filled(x, y, 4.0, _PICK)


def _text(draw, x, y, right, colour, text):
    if right > x:
        draw.push_clip_rect(x, y, right, y + imgui.get_text_line_height() + 2.0, True)
        draw.add_text(x, y, colour, text)
        draw.pop_clip_rect()


@style(hierarchy=False)
@gui(tint=_BACK, listen=(), no_save=("input_value",))
def controls(input_value: _Reading | None = None, primary=False, width=0.0):
    """The first line names the input and the sampled output. The second keeps the selection visible."""
    if input_value is None:
        return False, input_value
    draw = imgui.get_window_draw_list()
    line = imgui.get_text_line_height()
    row = line + 14.0
    right = width - 14.0
    narrow = width < 535.0
    y = 14.0
    source = input_value.selection[0]
    choices = input_value.choices
    reading = input_value
    changed = False
    if choices:
        limit = right if narrow else width * 0.50
        end = max(70.0, limit - 92.0)
        draw.add_text(14.0, y, _DIM, "Input")
        picked, chosen = draw_dropdown(source, name="source", choices=choices, left=68.0,
                                       top=y - 5.0, width=end - 68.0, height=line + 10.0)
        changed = picked and chosen != source
        if changed:
            reading.choose(chosen)
        _text(draw, end + 12.0, y, limit, _INK, reading.amount)
    else:
        draw.add_text(14.0, y, _DIM, "No measured inputs")
        if not reading.edges:
            imgui.dummy(width, line + 28.0)
            return False, reading
    _, target, _, count, _ = reading.selection
    edge = reading.hot or target
    if narrow:
        y += row
    if edge:
        sample = _label(edge, reading.labels) if reading.hot else "Selected edge"
        rate = _rate(reading.response, edge)
        number = "Unknown"
        if rate is not None:
            number = f"{rate:+.4g} px" if rate else "0 px"
        x = right - imgui.calc_text_size(number).x
        text = imgui.calc_text_size(sample).x
        left = 14.0 if narrow else width * 0.50 + 16.0
        _text(draw, max(left, x - 14.0 - text), y, x - 10.0, _INK, sample)
        draw.add_text(x, y, _stroke(rate)[0] if rate is None or rate else _INK, number)
    y += row
    status = _status(reading.selection, reading.response, reading.labels) if choices or target else ""
    hint = "Click edge" if primary else "Middle-click edge"
    hint += " again to cycle" if count > 1 else " to pick"
    if imgui.calc_text_size(hint).x + imgui.calc_text_size(status).x + 60.0 > width:
        hint = "Click" if primary else "Middle-click"
        hint += " again" if count > 1 else " edge"
    start = right - imgui.calc_text_size(hint).x
    if status:
        draw.add_circle_filled(19.0, y + line * 0.5, 4.0, _PICK)
        _text(draw, 32.0, y, start - 12.0, _PICK, status)
    _text(draw, start, y, right, _DIM, hint)
    y += row
    draw.add_line(14.0, y - 6.0, right, y - 6.0, (*_ZERO, 0.4))
    y += 4.0
    x = 14.0
    for sample_rate, text in _KEY:
        size = imgui.calc_text_size(text).x + 37.0
        if x > 14.0 and x + size > right:
            x = 14.0
            y += row
        middle = y + line * 0.5
        if sample_rate:
            for i, strength in enumerate((0.25, 1, 2)):
                pos = x + i * 9.0
                _line(draw, (pos, middle, pos + 8.0, middle), sample_rate * strength)
        else:
            _line(draw, (x, middle, x + 26.0, middle), sample_rate)
        draw.add_text(x + 34.0, y, _DIM, text)
        x += size + 19.0
    imgui.set_cursor_pos((0.0, 0.0))
    imgui.dummy(width, y + line + 12.0)
    return changed, reading
