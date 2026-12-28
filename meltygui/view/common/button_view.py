"""A button: a label in a box that says when it was pressed.

    pressed, _ = draw_button('Run', name='run', left=8.0, top=8.0, width=60.0)
    if pressed:
        ...

    draw_button('Run', name='run', width=None, height=None)     # as large as its label
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, box, box_row


@gui(cursor=mouse_cursor.HAND, height=None)
def draw_button(input_value: str, width=0.0, height=0.0, canvas=None, event=None):
    """Return (True, label) on left press. Width fills by default. Use width=None
    to wrap the styled label with padding. Height wraps by default. For a row,
    call imgui.same_line() between buttons."""
    pressed = event.left_mouse_down()
    label = imgui.core._box_text(input_value).x
    # On a wrapping axis `width` / `height` are the room the button may take: it takes its own size of it.
    if canvas.width is None:
        width = min(width, label + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)          # the box is a draw list shape: this is what a wrapping size measures
    fill = (.026244, .037908, .0486, 1.) if event.is_hovered() else None
    ink = (.418625, .699125, .95625, 1.)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, width, height, fill)
    x = max((width - label) * 0.5, PAD)
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_text(x, y, ink, input_value)
    draw_list.pop_clip_rect()
    return pressed, input_value
