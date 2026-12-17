"""A scrolling list of choices: the selection first, the choices in `options`.

    _, task = draw_list(task, options=TASKS, label=title, search_text=query)
    _, task = draw_list(task, options=TASKS, item=task_row)       # a view of one choice draws each row

The list owns scrolling, the keyboard (Up, Down, Page Up, Page Down, Home, End) and the selection;
choices compare by value, so two choices with one title stay two rows. Only the rows in sight are
drawn. `item` is a `@gui` view of one choice: it is placed over its row, on the list's highlight.
A press on a view inside it that listens (a button) is that view's own and selects nothing; a
press on a part that does not listen selects the row. `label` names a choice for the default row
and for `search_text`, which keeps the rows whose label holds it (any case).
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, look

TINT = SLATE                    # the tint the list's colours are made from (value_view.look)
BAR = 6.                        # width of the scroll thumb at the right edge
GRIP = 14.                      # width at the right edge where a press takes the thumb: no row is selected there
PAGE = 10                       # rows moved by Page Up and Page Down when the list is not yet measured


class Found:
    """The rows `search_text` keeps, kept until the choices, the label or the text change. A tuple or
    range is the same while it is the same object; any other sequence is compared with a copy, so a
    reorder in place shows (O(n) a run: to drop it, pass tuples)."""

    def __init__(self):
        self.key = None
        self.source = self.copy = None
        self.rows = ()
        self.grab = False       # the thumb is held

    def rows_of(self, options, label, text):
        frozen = isinstance(options, (tuple, range))
        seen = options if frozen or isinstance(options, list) else list(options)
        if (label, text) != self.key or options is not self.source or (not frozen and seen != self.copy):
            needle = text.lower()
            self.key, self.source, self.copy = (label, text), options, None if frozen else list(seen)
            self.rows = tuple(seen) if not needle else tuple(o for o in seen if needle in label(o).lower())
        return self.rows


@gui(listen=())
def end(input_value):
    """Nothing: its position is the last row, which gives the list its scroll range."""


@gui(scroll=True, cursor=mouse_cursor.HAND, no_save=('found',))
def draw_list(input_value, found: Found, options=(), label=str, search_text='', item=None,
              width=0.0, height=0.0, scroll_offset=(0.0, 0.0), draw_state=None, event=None):
    """Returns (True, choice) in the run another row is selected by the pointer or the keyboard. A list
    is a selection of many, edited in place: a press adds or removes its row, a key makes it that one row."""
    event.scrolled()                            # asked: a scroll runs this body, which declares the rows now in sight
    rows = found.rows_of(options, label, search_text)
    line = box_row()
    top = scroll_offset[1]
    many = isinstance(input_value, list)
    current = (input_value[-1] if input_value else None) if many else input_value
    index = rows.index(current) if current in rows else -1
    moved = index
    page = max(int(height // line) - 1, 1) if height > line else PAGE
    reach = len(rows) * line - height
    for key, _ in event.keys():
        if key == glfw.KEY_DOWN:
            moved += 1
        elif key == glfw.KEY_UP:
            moved = max(moved, 0) - 1 if moved >= 0 else len(rows) - 1
        elif key == glfw.KEY_PAGE_DOWN:
            moved += page
        elif key == glfw.KEY_PAGE_UP:
            moved -= page
        elif key == glfw.KEY_HOME:
            moved = 0
        elif key == glfw.KEY_END:
            moved = len(rows) - 1
    pressed, dragged, released = event.left_mouse_down(), event.left_mouse_drag(), event.left_mouse_up()
    toggled = False
    if pressed:
        found.grab = reach > 0 and event.x >= width - GRIP
        at = int((event.y + top) // line)
        if not found.grab and 0 <= at < len(rows):      # below the last row: nothing
            moved, toggled = at, many
    if found.grab and (pressed or dragged or released):
        # The pointer's place along the list's height is the place among the rows: the last one within reach.
        top = min(max(event.y / max(height, 1.), 0.), 1.) * reach
        draw_state.scroll_offset = (scroll_offset[0], top)
    if released:
        found.grab = False
    value, changed = input_value, False
    if rows and (moved != index or toggled):
        moved = min(max(moved, 0), len(rows) - 1)
        choice = rows[moved]
        if not many:
            value = choice
            changed = value != input_value or type(value) is not type(input_value)
        elif not toggled:
            input_value[:] = [choice]
            changed = True
        elif choice in input_value:
            input_value.remove(choice)
            changed = True
        else:
            input_value.append(choice)
            changed = True
        if moved * line < top:                  # bring the selection into sight
            top = moved * line
        elif (moved + 1) * line > top + height:
            top = (moved + 1) * line - height
        draw_state.scroll_offset = (scroll_offset[0], top)
    elif not rows or moved < 0 or moved >= len(rows):
        moved = index
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    box(draw_list, table, width, height)
    first = int(top // line)
    text_y = (line - imgui.core._box_text().y) * .5
    wide = width - BAR
    for at in range(first, min(first + int(height // line) + 2, len(rows))):
        y = at * line - top
        choice = rows[at]
        if (choice in input_value) if many else at == moved:
            draw_list.add_rect_filled(0., y, wide, y + line, table.select, ROUND)
        if item is None:
            draw_list.push_clip_rect(0., y, wide - PAD, y + line, True)
            draw_list.add_text(PAD, y + text_y, table.text, label(choice))
            draw_list.pop_clip_rect()
        else:
            item(choice, key=choice, left=0., top=at * line, width=wide, height=line)
    end(None, name='end', left=0., top=max(len(rows) - 1, 0) * line, width=1., height=line)
    if reach > 0:
        size = max(height * height / (reach + height), 24.)
        at = (height - size) * min(top / reach, 1.)
        draw_list.add_rect_filled(width - BAR + 1, at, width - 1, at + size, table.outline, 3.)
    return changed, value
