"""Tabs: a compact strip of `options`, the current one lit; a press picks another.

    changed, Open.doc = draw_tabs(Open.doc, options=DOCS, label=title, width=1e8)

A press returns the option itself, `options[at]`, never a value found again by its label: two
files titled 'main.py' are two tabs, and each picks its own file. The lit tab is the option that
is the value (`is`), or the first equal to it when none is (a value read back from a pickle).

- The strip is as wide as its labels and the press is the view's only over it (`event.reach`): the
  rest of the box moves the window. Narrower than its labels, the tabs share the width and each
  label is cut at its tab's edge.
- Keep `options` and `label` module constants: a tuple built in the caller's body is a new argument
  on every run.

The levers: `TINT` the colours (`look(tint)` of value_view.py), `LINE` the rule under the strip,
`edges` how the width is shared.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

TINT = SLATE                    # the tint the tabs' colours are made from
LINE = 1.0                      # thickness of the rule under the strip, which the lit tab stands on


def current(options, value):
    """The index of the tab of `value`: the option that is it, else the first equal to it, else -1."""
    for at, option in enumerate(options):
        if option is value:
            return at
    for at, option in enumerate(options):
        if option == value:
            return at
    return -1


def edges(texts, width):
    """The x of each tab's edges: as wide as its label, or an equal share when they do not fit `width`."""
    found = [0.0]
    for text in texts:
        found.append(found[-1] + imgui.core._box_text(text).x + 2.0 * PAD)
    if found[-1] > width and texts:
        share = width / len(texts)
        found = [at * share for at in range(len(texts) + 1)]
    return found


@gui(cursor=mouse_cursor.HAND, height=None)
def draw_tabs(input_value, options=(), label=str, width=0.0, height=0.0, canvas=None, event=None):
    """Returns (True, option) in the run another tab is pressed. Width fills by default; `width=None`
    is as wide as the labels."""
    texts = [label(option) for option in options]
    lines = edges(texts, width)
    strip = lines[-1]
    if canvas.width is None:
        width = min(width, strip)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)          # the strip is draw list shapes: this is what a wrapping size measures
    event.reach(0.0, 0.0, strip, height)
    pressed = event.left_mouse_down()
    index = current(options, input_value)
    lit = index
    if pressed:
        for at in range(len(options)):
            if lines[at] <= event.x < lines[at + 1]:
                lit = at
    value = input_value
    if lit >= 0:
        value = options[lit]
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, height - LINE, width, height, table.outline)
    y = max(0.0, (height - imgui.core._box_text().y) * 0.5)
    for at, text in enumerate(texts):
        left, right = lines[at], lines[at + 1]
        colour = table.dim
        if at == lit:
            draw_list.add_rect_filled(left, 0.0, right, height, table.on, ROUND, imgui.DRAW_ROUND_CORNERS_TOP)
            colour = table.text
        elif at > 0 and at - 1 != lit:
            draw_list.add_rect_filled(left - 0.5, height * 0.25, left + 0.5, height * 0.75, table.outline)
        draw_list.push_clip_rect(left + PAD * 0.5, 0.0, right - PAD * 0.5, height, True)
        draw_list.add_text(left + PAD, y, colour, text)
        draw_list.pop_clip_rect()
    return lit != index, value
