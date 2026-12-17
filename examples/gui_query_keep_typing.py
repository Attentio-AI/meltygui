"""Clear, then keep typing: what `draw_query` left to wish for, tried as one view beside it.

    .venv/bin/python examples/gui_query_keep_typing.py

`draw_query` (top) composes `draw_button` and `draw_str`. A press on its Clear gives the keyboard to
no view (the button asks for no keys), so typing ends and the next keystrokes go nowhere until the
field is clicked again. `keep_typing` (below) is the same query as one view with one `event`: Clear
is a chip at the right end of its own row, so the press lands on the view that has the keyboard
and typing goes on in the emptied field. Escape then brings back the query Clear took: Clear is
where the typing session begins again. It is built from the parts `draw_str` is built from
(value_view.py: `Field`, `box`, `look`, `high`).

Try: click either field, type, press Clear, type again without clicking; press Escape after Clear.
"""
import meltygui_imgui as imgui

from meltygui import gui, os_window
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_query
from meltygui.view.common.value_view import PAD, ROUND, RING, SLATE, Field, box, high, look, warm

CLEAR = 'Clear'                 # the chip's label
GAP = 4.0                       # pixels between the text and the chip


@gui(cursor=mouse_cursor.TEXT, no_save=('field',), height=None)
def keep_typing(input_value: str, field=None, width=0.0, height=0.0, canvas=None, draw_state=None, cache=None,
                event=None):
    """Return (True, query) for each keystroke and for Clear, which keeps the keyboard."""
    warm()
    height = high(height, canvas)
    node = cache.current
    was = field
    if field is not None and field.node != node:
        field = None
    elif field is not None and input_value != field.gave:
        field.load(input_value)
    # Input, asked on every run: the press that opens the field gives this view the keyboard only if it had asked before.
    pressed = event.keys()
    text = event.text()
    down = event.left_mouse_down()
    chip = imgui.core._box_text(CLEAR).x + 2.0 * PAD
    room = max(width - chip - GAP, 1.0)         # the text's part of the row; the chip has the rest
    value = input_value
    if event.focus_lost():
        field = None
    cleared = down and event.x > room
    if cleared:
        if field is None:
            field = Field(value, node, whole=False)
        field.first = value                     # what Escape brings back
        field.load('')
        value = ''
    elif field is None and down:
        field = Field(value, node, whole=False)
    if field is not None and not cleared:
        field.pointer(event)
    if field is not None and (pressed or text):
        done = field.typed(pressed, text)
        value = field.text
        if done == 'drop':
            value = field.first
        field.gave = value
        if done is not None:
            field = None
    if field is not was:
        draw_state.field = field
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, room, height)
    if field is not None:
        field.paint(draw_list, table, room, height, y)
    else:
        draw_list.push_clip_rect(0.0, 0.0, room - PAD, height, True)
        draw_list.add_text(PAD, y, table.text, value)
        draw_list.pop_clip_rect()
    left = room + GAP
    draw_list.add_rect_filled(left, 0.0, width, height, table.field, ROUND)
    draw_list.add_rect(left + 0.5, 0.5, width - 0.5, height - 0.5, table.outline, ROUND, 0, RING)
    draw_list.add_text(left + PAD, y, table.text, CLEAR)
    return value != input_value, value


@os_window(min_width=320, min_height=120)
def keep_typing_compare():
    draw_query(name='composed')
    imgui.dummy(0.0, GAP)
    keep_typing(name='single')
