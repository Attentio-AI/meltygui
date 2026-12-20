"""Find one record among many and pick it by its ID, in one pane: a search field, the count of
matches and the matching rows.

    _, Pick.id = draw_finder(Pick.id, options=PEOPLE, label=name)

`options` is a {id: record} dict, or a sequence whose items are their own IDs. `label(record)`
names a row. Keep `options` and `label` the same objects between runs: a new one rebuilds the
index. Every word typed must appear in a row's name or ID, in any case. A name that more than one
record shares shows its ID dim at the row's right end, so equal names stay apart. Equal IDs
are one choice.

A press picks a row, the wheel scrolls, the thumb at the right edge drags. After a press the
arrows, Page Up, Page Down, Home and End move the pick. The query and the scroll are kept with
the view. Levers: `WHEEL`, `BAR`, the `look(TINT)` colours, and `Index.search` for matching.
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, draw_str, high, look

TINT = SLATE
GAP = 4.0                       # between the field and the count, and above the rows
WHEEL = 3                       # rows per wheel step
BAR = 10.0                      # the strip at the right edge that holds the thumb and takes its drag
THUMB = 4.0
SHORTEST = 24.0                 # the thumb's least height


class Index:
    """`options` as (id, name) rows, the names more than one record has, and the rows a query keeps."""

    def __init__(self, options, label):
        self.options, self.label, self.size = options, label, len(options)
        pairs = options.items() if isinstance(options, dict) else ((item, item) for item in options)
        self.rows = [(choice, str(label(record))) for choice, record in pairs]
        self.hay = [f'{name}\t{choice}'.lower() for choice, name in self.rows]
        seen, self.repeated = set(), set()
        for _, name in self.rows:
            (self.repeated if name in seen else seen).add(name)
        self.query, self.shown = '', range(len(self.rows))
        self.found = None                   # (shown, id, where): the last `where` answer

    def stale(self, options, label):
        return options is not self.options or label is not self.label or len(options) != self.size

    def search(self, query):
        """The row numbers whose name or ID holds every word of `query`. The same object while the
        query is unchanged. A query that extends the last one only searches the last result."""
        if query != self.query:
            words = query.lower().split()
            base = self.shown if self.query and query.startswith(self.query) else range(len(self.rows))
            hay = self.hay
            self.shown = [at for at in base if all(word in hay[at] for word in words)] if words else range(len(self.rows))
            self.query = query
        return self.shown

    def where(self, shown, choice):
        """The position of `choice` among `shown`, or -1."""
        if self.found and self.found[0] is shown and self.found[1] is choice:
            return self.found[2]
        rows = self.rows
        at = next((i for i, row in enumerate(shown) if rows[row][0] == choice), -1)
        self.found = (shown, choice, at)
        return at


def into_view(offset, at, line, height):
    """The offset that shows row `at` whole, moving as little as it can."""
    return min(max(offset, (at + 1) * line - height), at * line)


def counted(found, total, query):
    return f'{found:,} of {total:,}' if query else f'{total:,}'


@gui(listen=(), width=None, height=None)
def tally(input_value: str, width=0.0, height=0.0, canvas=None):
    """The count beside the field, right aligned in the width its caller gives."""
    height = high(height, canvas)
    text = imgui.core._box_text(input_value)
    if canvas.width is None:
        width = min(width, text.x + PAD)
        imgui.dummy(width, 0.0)
    ink = imgui.get_window_draw_list()
    ink.add_text(width - text.x, (height - text.y) * 0.5, look(TINT).dim, input_value)


@gui(cursor=mouse_cursor.HAND, no_save=('hover', 'thumb'))
def matches(input_value=None, index=None, shown=(), query='', offset=0.0, searched=None, last=None,
            hover=-1, thumb=False, width=0.0, height=0.0, canvas=None, draw_state=None, event=None):
    """The rows of `shown`, only those in sight drawn. Returns (True, id) when another is picked."""
    line = box_row()
    if canvas.height is None:
        height = min(height, max(len(shown), 1) * line)
        imgui.dummy(width, height)
    total = len(shown)
    value = input_value
    at = index.where(shown, value)
    if query != searched:               # a new search centres the pick, or starts at the top
        offset = (at + 0.5) * line - height * 0.5 if at >= 0 else 0.0
    elif value != last and at >= 0:     # the caller picked another
        offset = into_view(offset, at, line, height)
    # The keyboard, once a press has given it to the list. Asked on every run.
    page = max(int(height // line) - 1, 1)
    steps = {glfw.KEY_DOWN: 1, glfw.KEY_UP: -1, glfw.KEY_PAGE_DOWN: page, glfw.KEY_PAGE_UP: -page,
             glfw.KEY_HOME: -total, glfw.KEY_END: total}
    for key, _ in event.keys():
        if key in steps and total:
            at = min(max(at + steps[key] if at >= 0 else 0, 0), total - 1)
            value = index.rows[shown[at]][0]
            offset = into_view(offset, at, line, height)
    # The pointer, only over the rows: below them a left drag still moves the window.
    event.reach(0.0, 0.0, width, min(total * line, height))
    offset -= event.mouse_wheel() * WHEEL * line
    if event.left_mouse_down():
        thumb = event.x >= width - BAR and total * line > height
        under = int((event.y + offset) // line)
        if not thumb and 0 <= under < total:
            at, value = under, index.rows[shown[under]][0]
    if event.left_mouse_drag() and thumb:
        offset += event.dy * total * line / height
    offset = min(max(offset, 0.0), max(total * line - height, 0.0))
    event.mouse_moved()
    hover = int((event.y + offset) // line) if event.is_hovered() and event.x < width - BAR else -1
    if (offset, query, value, hover, thumb) != (draw_state.offset, searched, last, draw_state.hover, draw_state.thumb):
        draw_state.offset, draw_state.searched, draw_state.last = offset, query, value
        draw_state.hover, draw_state.thumb = hover, thumb
    # The drawing: the rows in sight, then the thumb.
    table = look(TINT)
    ink = imgui.get_window_draw_list()
    box(ink, table, width, height)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    lift = (line - imgui.core._box_text().y) * 0.5
    if not total:
        ink.add_text(PAD, lift, table.dim, 'No matches' if query else 'Nothing to find')
    right = width - BAR
    for row in range(int(offset // line), min(total, int((offset + height) // line) + 1)):
        choice, name = index.rows[shown[row]]
        top = row * line - offset
        if row == at:
            ink.add_rect_filled(0.0, top, width, top + line, table.select, ROUND)
        elif row == hover:
            ink.add_rect_filled(0.0, top, width, top + line, table.on, ROUND)
        end = right
        tag = str(choice)
        if name in index.repeated and tag != name:
            end = right - imgui.core._box_text(tag).x
            ink.add_text(end, top + lift, table.dim, tag)
        ink.push_clip_rect(0.0, top, end - PAD, top + line, True)
        ink.add_text(PAD, top + lift, table.text, name)
        ink.pop_clip_rect()
    if total * line > height:
        tall = max(height * height / (total * line), SHORTEST)
        top = offset / (total * line - height) * (height - tall)
        ink.add_rect_filled(width - THUMB - 3.0, top, width - 3.0, top + tall, table.dim, THUMB * 0.5)
    ink.pop_clip_rect()
    return value != input_value, value


@gui(no_save=('index',))
def draw_finder(input_value=None, options=(), label=str, query='', index=None, width=0.0, height=0.0,
                canvas=None, draw_state=None):
    """Search `options` and pick one by its ID. Returns (changed, id). `options` is {id: record}
    or a sequence of IDs; `label(record)` names a row. Equal names show their IDs."""
    if index is None or index.stale(options, label):
        index = draw_state.index = Index(options, label)
    total = len(index.rows)
    room = imgui.core._box_text(counted(total, total, True)).x + PAD
    _, typed = draw_str(query, name='query', width=max(width - room - GAP, 1.0))
    if typed != query:
        query = draw_state.query = typed
    shown = index.search(query)
    imgui.same_line(spacing=GAP)
    tally(counted(len(shown), total, query), width=room)
    imgui.dummy(0.0, GAP)
    return matches(input_value, index=index, shown=shown, query=query,
                   height=None if canvas.height is None else 1e8)
