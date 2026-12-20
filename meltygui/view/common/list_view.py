"""A scrolling list that picks one record by its ID, for lists of thousands.

    _, state.pick = draw_list(state.pick, options=RECORDS, label=title, search_text=state.query)

`options` is a {id: record} dict, or a sequence whose items are their own IDs. `label` names a
record and is a module constant, like `options`. Rows with equal labels stay apart by ID: the ID
is shown dim at the row's right end whenever it is not the label itself. `search_text` keeps the
rows whose label or ID holds every word of it, in any case.

Only the rows in sight are drawn. The wheel scrolls, the thumb at the right edge drags, a press
picks, and the arrows, Page Up, Page Down, Home and End move the pick once the list has the
keyboard. A new search centres the pick when it is among the results.
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, look

TINT = SLATE
WHEEL = 3                       # rows per wheel step
BAR = 10.0                      # the strip at the right edge that holds the thumb and takes its drag
THUMB = 4.0                     # the thumb's width
SHORTEST = 24.0                 # the thumb's least height


class Rows:
    """`options` as (id, text) rows, and the ones `search_text` keeps. Built when either changes."""

    def __init__(self, options, label):
        self.options, self.label, self.query = options, label, None
        pairs = options.items() if isinstance(options, dict) else ((item, item) for item in options)
        self.all = [(choice, str(label(record))) for choice, record in pairs]
        self.hay = [f'{text}\t{choice}'.lower() for choice, text in self.all]
        self.shown, self.where = self.all, None

    def search(self, query):
        """Returns whether the kept rows changed."""
        if query == self.query:
            return False
        self.query = query
        words = query.lower().split()
        self.shown = [row for row, hay in zip(self.all, self.hay) if all(word in hay for word in words)]
        self.where = None
        return True

    def index(self, choice):
        """Where `choice` is among the kept rows; -1 when it is not."""
        if self.where is None:
            try:
                self.where = {row[0]: at for at, row in enumerate(self.shown)}
            except TypeError:               # unhashable IDs: search the rows
                self.where = {}
        if self.where or not self.shown:
            return self.where.get(choice, -1)
        return next((at for at, row in enumerate(self.shown) if row[0] == choice), -1)


def into_view(offset, at, line, height):
    """The offset that shows row `at` whole, moving as little as it can."""
    return min(max(offset, (at + 1) * line - height), at * line)


@gui(cursor=mouse_cursor.HAND, no_save=('rows', 'hover', 'thumb'))
def draw_list(input_value=None, options=(), label=str, search_text='', offset=0.0, rows=None, hover=-1,
              thumb=False, width=0.0, height=0.0, canvas=None, draw_state=None, event=None):
    """Returns (True, id) in the run another record is picked."""
    fresh = rows is None or rows.options is not options or rows.label is not label
    if fresh:
        rows = draw_state.rows = Rows(options, label)
    line = box_row()
    found = rows.search(search_text) and not fresh      # a reopened list keeps its saved offset
    shown = rows.shown
    if canvas.height is None:
        height = min(height, max(len(shown), 1) * line)
        imgui.dummy(width, height)
    total = len(shown) * line
    value = input_value
    at = rows.index(value)
    if found:
        offset = (at + 0.5) * line - height * 0.5 if at >= 0 else 0.0
    # The keyboard. Asking is what gives the list the keyboard on a press.
    steps = {glfw.KEY_DOWN: 1, glfw.KEY_UP: -1, glfw.KEY_PAGE_DOWN: int(height // line),
             glfw.KEY_PAGE_UP: -int(height // line), glfw.KEY_HOME: -len(shown), glfw.KEY_END: len(shown)}
    for key, mods in event.keys():
        if key in steps and shown:
            at = min(max(at + steps[key] if at >= 0 else 0, 0), len(shown) - 1)
            value = shown[at][0]
            offset = into_view(offset, at, line, height)
    # The pointer: the wheel scrolls, a press picks the row under it or takes the thumb.
    offset -= event.mouse_wheel() * WHEEL * line
    if event.left_mouse_down():
        thumb = event.x >= width - BAR and total > height
        under = int((event.y + offset) // line)
        if not thumb and 0 <= under < len(shown):
            at, value = under, shown[under][0]
    if event.left_mouse_drag() and thumb:
        offset += event.dy * total / height
    offset = min(max(offset, 0.0), max(total - height, 0.0))
    event.mouse_moved()
    hover = int((event.y + offset) // line) if event.is_hovered() and event.x < width - BAR else -1
    draw_state.offset, draw_state.hover, draw_state.thumb = offset, hover, thumb
    # The drawing: the rows in sight, then the thumb.
    table = look(TINT)
    ink = imgui.get_window_draw_list()
    box(ink, table, width, height)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    lift = (line - imgui.core._box_text().y) * 0.5
    right = width - BAR
    for row in range(int(offset // line), min(len(shown), int((offset + height) // line) + 1)):
        choice, text = shown[row]
        top = row * line - offset
        if row == at:
            ink.add_rect_filled(0.0, top, width, top + line, table.select, ROUND)
        elif row == hover:
            ink.add_rect_filled(0.0, top, width, top + line, table.on, ROUND)
        end = right
        if text != str(choice):
            tag = str(choice)
            end = right - imgui.core._box_text(tag).x
            ink.add_text(end, top + lift, table.dim, tag)
        ink.push_clip_rect(0.0, top, end - PAD, top + line, True)
        ink.add_text(PAD, top + lift, table.text, text)
        ink.pop_clip_rect()
    if total > height:
        tall = max(height * height / total, SHORTEST)
        top = offset / (total - height) * (height - tall)
        ink.add_rect_filled(width - THUMB - 3.0, top, width - 3.0, top + tall, table.dim, THUMB * 0.5)
    ink.pop_clip_rect()
    return value != input_value, value
