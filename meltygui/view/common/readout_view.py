"""The exact values of several runs at one step, side by side.

    _, state.hot = draw_readout(state.hot, series=chosen, step=step)   # series = {run name: floats}

A header "step N", then a row per run in the dict's order: a swatch in the run's colour
(series_view.ink), its name and its value at `step`, right aligned so the digits compare. The highest
and lowest finite value have a faint fill behind their row. The value edited is the highlighted run:
the one under the pointer, None when it leaves, so a caller can hand it on (`bold=state.hot`).

The levers are DIGITS (how a value is written), SWATCH (its size as a share of the row), and the two
fills in the body. Colours are `look(SLATE)` of the value views; rows are `row()` high.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.series_view import ink
from meltygui.view.common.value_view import PAD, ROUND, SLATE, look, row

DIGITS = '.7g'                  # how a value is written; nan and inf come out as such
SWATCH = .5                     # the swatch's side, as a share of the row
GAP = PAD                       # between the swatch, the name and the value
LEADER = .16                    # alpha of the fill behind the highest value; the lowest gets half
CUT = '...'




def cut(text, room):
    """`text` shortened with an ellipsis to fit `room` pixels."""
    if imgui.core._box_text(text).x <= room:
        return text
    while text and imgui.core._box_text(text + CUT).x > room:
        text = text[:-1]
    return text + CUT


def at(values, step):
    """The value of a run at `step`, or None when the run is shorter."""
    if step is None or not 0 <= step < len(values):
        return None
    return float(values[step])


@gui(height=None, no_save=('inside',))
def draw_readout(input_value: object = None, series=None, step=None, inside=False, width=0.0, height=0.0, canvas=None,
                 draw_state=None, event=None):
    """The values of `series` at `step`, the run `input_value` highlighted. Returns (changed, the
    run under the pointer or None)."""
    event.mouse_moved()                         # asked on every run, before anything returns: the row under the pointer
    hot = event.is_hovered()
    line = row()
    table = look(SLATE)
    names = list(series) if series else []
    total = line * (len(names) + 1 if names else 1)
    if canvas.height is None:
        height = min(height, total)
        imgui.dummy(width, height)
    draw_list = imgui.get_window_draw_list()
    head = 'step' if step is None else f'step {step}'
    y = (line - imgui.core._box_text().y) * .5
    if not names:
        draw_list.add_text(PAD, y, table.dim, 'No runs selected')
        found = None
    else:
        found = input_value if input_value in series and not inside else None
        if hot:
            index = int(event.y // line) - 1
            if 0 <= index < len(names):
                found = names[index]
        values = [at(series[name], step) for name in names]
        texts = [None if v is None else format(v, DIGITS) for v in values]
        finite = [v for v in values if v is not None and math.isfinite(v)]
        high, low = (max(finite), min(finite)) if finite else (None, None)
        column = max([imgui.core._box_text(t or 'n/a').x for t in texts])
        side = line * SWATCH
        room = width - 2 * PAD - side - 2 * GAP - column
        draw_list.add_text(PAD, y, table.dim, head)
        for i, name in enumerate(names):
            top = (i + 1) * line
            value = values[i]
            if name == found:
                draw_list.add_rect_filled(0., top, width, top + line, table.on, ROUND)
            if high != low and value is not None:
                # The leader and the trailer: the fill is the run's own colour, so the mark names its run.
                for mark, alpha in ((high, LEADER), (low, LEADER * .5)):
                    if value == mark:
                        r, g, b, _ = ink(name)
                        draw_list.add_rect_filled(0., top, width, top + line, (r, g, b, alpha), ROUND)
            draw_list.add_rect_filled(PAD, top + (line - side) * .5, PAD + side, top + (line + side) * .5,
                                      ink(name), 1.5)
            draw_list.push_clip_rect(0., top, width, top + line, True)
            draw_list.add_text(PAD + side + GAP, top + y, table.text, cut(str(name), room))
            text = texts[i]
            if text is None:
                text = 'n/a'
            shade = table.dim if value is None else table.text
            draw_list.add_text(width - PAD - imgui.core._box_text(text).x, top + y, shade, text)
            draw_list.pop_clip_rect()
    draw_state.inside = hot
    return found != input_value, found
