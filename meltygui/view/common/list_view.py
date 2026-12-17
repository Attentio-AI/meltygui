"""A list to pick one record from by its ID: a search box over a scrolling list of titles.

    RECORDS = {1041: {'title': 'Invoice'}, 2207: {'title': 'Invoice'}, ...}
    TITLE = lambda record: record['title']
    picked, Pick.id = draw_list(Pick.id, options=RECORDS, label=TITLE, name='records')

`options` is a dict `{id: record}`, or a sequence whose IDs are the positions. The value is the ID
picked, so two records with one title are still two choices: each row shows its title, `label` of
the record, and its ID dim at the right. A press on a row picks it.

`search_text` is the query in the box, kept with the view's session. A caller that passes one
pins it: the box shows it on every run it is passed. A record is shown when the query is in its
title or its ID, letter case aside.

- `draw_list`: the box and, under it, `rows`.
- `rows`: the scroll view. Only the rows in view are declared, as `entry` views keyed by ID, so a
  scroll or a pick costs what is in view, never the number of records.
- `Matches`: the IDs the query finds, kept per view. The titles are read once per `options`
  object; a query that extends the last one searches only what that one found.
Keep `options` and `label` module constants, or keep the same objects: a new dict is read again.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

TINT = SLATE                    # the tint the rows' colours are made from
GAP = 4.0                       # between the search box and the list
BAR = 8.0                       # width of the scroll thumb's lane at the right
THUMB = 24.0                    # the scroll thumb is at least this tall


def records(options):
    """[(id, record)] of `options`: a dict's items, a sequence's positions."""
    if isinstance(options, dict):
        return list(options.items())
    return list(enumerate(options))


class Matches:
    """The IDs of `options` whose title or ID holds the query, and the text of each record."""

    def __init__(self):
        self.options = None         # the options and label the texts were read from
        self.label = None
        self.size = -1
        self.ids = []
        self.titles = {}            # id -> the title shown
        self.texts = []             # (id, lowered 'title id') in the options' order
        self.query = None
        self.found = []

    def find(self, options, label, query):
        """The IDs that match `query`, in the options' order. Same arguments: the same list."""
        if options is not self.options or label is not self.label or len(options) != self.size:
            self.options, self.label, self.size = options, label, len(options)
            self.titles = {key: str(label(record)) for key, record in records(options)}
            self.texts = [(key, f'{title} {key}'.lower()) for key, title in self.titles.items()]
            self.query = None
        if query == self.query:
            return self.found
        needle = query.lower()
        searched = self.texts
        # Typing on narrows what the last query found. To search fields other than the title, change `texts`.
        if self.query is not None and needle.startswith(self.query.lower()):
            known = set(self.found)
            searched = [(key, text) for key, text in self.texts if key in known]
        self.found = [key for key, text in searched if needle in text]
        self.query = query
        return self.found


@gui(listen=())
def end(input_value):
    """Nothing: its position is the last row, which gives the list its scroll range."""


@gui(cursor=mouse_cursor.HAND)
def entry(input_value: bool, text='', tag='', width=0.0, height=0.0, event=None):
    """One record's row: its title, and its ID dim at the right. `input_value` is whether it is the
    one picked; a press picks it."""
    pressed = event.left_mouse_down()
    hot = event.is_hovered()
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    if input_value:
        draw_list.add_rect_filled(0.0, 0.0, width, height, table.select, ROUND)
    elif hot:
        draw_list.add_rect_filled(0.0, 0.0, width, height, table.field, ROUND)
    y = (height - imgui.core._box_text().y) * 0.5
    right = width - PAD - imgui.core._box_text(tag).x
    draw_list.add_text(right, y, table.dim, tag)
    draw_list.push_clip_rect(0.0, 0.0, max(right - PAD, 0.0), height, True)
    draw_list.add_text(PAD, y, table.text, text)
    draw_list.pop_clip_rect()
    if pressed and not input_value:
        return True, True
    return False, input_value


@gui(scroll=True)
def rows(input_value, found=(), titles=None, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    """The IDs in `found` as rows, from `titles`; returns (True, id) in the run another is picked."""
    event.scrolled()                # asked on every run: a scroll runs this view, which declares the rows come into sight
    line = box_row()
    top = scroll_offset[1]
    first = max(int(top // line), 0)
    shown = found[first:first + int(height // line) + 2]
    wide = max(width - BAR, 1.0)
    value = input_value
    for at, key in enumerate(shown, first):
        picked, _ = entry(key == input_value, key=key, text=titles[key], tag=str(key),
                          left=0.0, top=at * line, width=wide, height=line)
        if picked:
            value = key
    end(None, name='end', left=0.0, top=max(len(found) - 1, 0) * line, width=1.0, height=line)
    reach = len(found) * line - height
    if reach > 0:
        # The scroll thumb, painted in view coordinates: where the rows in view are among all of them.
        size = max(height * height / (reach + height), THUMB)
        at = (height - size) * min(top / reach, 1.0)
        imgui.get_window_draw_list().add_rect_filled(width - BAR + 2.0, at, width - 2.0, at + size, look(TINT).outline, 3.0)
    return value != input_value, value


@gui(no_save=('matches',))
def draw_list(input_value: object = None, options=(), label=str, search_text='', matches: Matches = None,
              width=0.0, height=0.0, canvas=None, draw_state=None):
    """Returns (True, id) in the run another record is picked. Width and height fill; a height that
    wraps is as tall as the rows found, up to the room there is."""
    if matches is None:
        matches = draw_state.matches = Matches()
    typed, query = draw_search_box(search_text, name='search', width=width)
    if typed:
        draw_state.search_text = query
    found = matches.find(options, label, query)
    line = box_row()
    top = imgui.get_cursor_pos_y() + GAP
    room = max(height - top, line)
    if canvas.height is None:
        room = min(room, max(len(found), 1) * line)
    return rows(input_value, name='rows', found=found, titles=matches.titles, left=0.0, top=top, width=width, height=room)
