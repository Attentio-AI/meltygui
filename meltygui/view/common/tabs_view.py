"""Tabs: a compact strip of the choices side by side; a press on one selects it.

    picked, Desk.open = draw_tabs(Desk.open, options=FILES, label=short)      # FILES: a module constant
    draw_tabs(mode, options={'Edit': 0, 'View': 1}, width=None)                # {label: choice}, as wide as its tabs

A tab stands for its choice, not its label: two files both shown as `README.md` are two tabs, and
each selects its own value. The selected tab is the choice that *is* `input_value`, else the first
one equal to it. When the tabs do not fit the width they shrink together and their labels clip.

`options` and `label` are what a dropdown takes (choice_view.py `entries`): keep them module
constants, a tuple built in the caller's body is a new argument on every run. The colours are
`look(tint)` of the value views (value_view.py); GAP is the space between tabs.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

TINT = SLATE                    # the tint the tabs' colours are made from
GAP = 2.0                       # between two tabs


def chosen(found, value):
    """The index of `value` in the rows `found`: the choice that is it, else the first equal one, else -1."""
    for at, (_, choice) in enumerate(found):
        if choice is value:
            return at
    for at, (_, choice) in enumerate(found):
        if choice == value:
            return at
    return -1


def spans(found, width):
    """[(left, width)] of each tab: as wide as its label, all shrunk together to fit `width`."""
    wide = [imgui.core._box_text(text).x + 2.0 * PAD for text, _ in found]
    room = width - GAP * max(len(wide) - 1, 0)
    scale = min(1.0, room / sum(wide)) if wide and room > 0.0 else 1.0
    placed, left = [], 0.0
    for across in wide:
        placed.append((left, across * scale))
        left += across * scale + GAP
    return placed


@gui(cursor=mouse_cursor.HAND)
def tab(input_value: str, selected=False, width=0.0, height=0.0, event=None):
    """One tab: its label in a box, filled when `selected`. Returns (True, label) on left press."""
    table = look(TINT)
    fill = table.select if selected else (table.on if event.is_hovered() else table.field)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, fill, ROUND)
    if selected:
        draw_list.add_rect(0.5, 0.5, width - 0.5, height - 0.5, table.outline, ROUND)
    text = imgui.core._box_text(input_value)
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_text(max((width - text.x) * 0.5, PAD), (height - text.y) * 0.5, table.text, input_value)
    draw_list.pop_clip_rect()
    return event.left_mouse_down(), input_value


@gui(height=None)
def draw_tabs(input_value, options=(), label=str, width=0.0, height=0.0, canvas=None):
    """Returns (True, choice) in the run another tab is pressed. Width fills by default, `width=None`
    is as wide as the tabs. Height wraps to one row."""
    found = entries(options, label)
    if canvas.width is None:
        width = min(width, sum(across for _, across in spans(found, 1e8)) + GAP * max(len(found) - 1, 0))
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)          # the tabs are views placed by hand: this is what a wrapping size measures
    current = chosen(found, input_value)
    value = input_value
    for at, ((text, choice), (left, across)) in enumerate(zip(found, spans(found, width))):
        # Keyed by position: equal labels stay separate tabs.
        pressed, _ = tab(text, key=at, selected=at == current, left=left, top=0.0, width=across, height=height)
        if pressed:
            value = choice
    return value is not input_value, value
