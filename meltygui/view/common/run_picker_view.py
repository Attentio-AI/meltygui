"""Find training runs among many, shortlist several and change your mind.

    _, chosen = draw_run_picker(chosen, options=runs)     # runs: {name: (loss at step 0, 1, ...)}

- The search field narrows the list. Every word must appear in a name, in any case and order.
- A press on a row adds that run to the list of chosen names, edited in place, or takes it out
  again. The chips under the list are the chosen runs whatever the search shows: a press on one
  takes it out. Shift and a press does the same to every row from the one pressed last without it.
- Each row draws its curve on the scale all runs share, and its last value.

Levers: the curve's share of a row (`CURVE`, within `NARROWEST` and `WIDEST`), `GAP` between the
parts, `SEARCH` the glyph before the field. The name takes what the curve and the last value leave.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.chips_view import draw_chips
from meltygui.view.common.sparkline_view import draw_sparkline
from meltygui.view.common.value_view import PAD, ROUND, SLATE, draw_str, look, row

CURVE = .25                     # of a row's width, the curve's
NARROWEST, WIDEST = 48.0, 160.0
SEARCH = ''               # Font Awesome's magnifier
ELLIPSIS = '…'             # where a long name's middle was
GAP = 4.0                       # between the search, the chips and the list
DIGITS = '.4g'                  # how a last value is shown


def bounds(values):
    """(low, high) of the finite values, None when there are none."""
    finite = [value for value in values if math.isfinite(value)]
    return (min(finite), max(finite)) if finite else None


def last(values):
    """The last finite value, None when there is none."""
    for value in reversed(values):
        if math.isfinite(value):
            return value
    return None


def elide(text, room):
    """`text` in `room` pixels: its middle gives way first, since names of runs differ at both ends."""
    if imgui.calc_text_size(text).x <= room:
        return text
    low, high = 0, len(text)            # the most characters kept that fit
    while low < high:
        keep = (low + high + 1) // 2
        if imgui.calc_text_size(cut(text, keep)).x <= room:
            low = keep
        else:
            high = keep - 1
    return cut(text, low)


def cut(text, keep):
    head = (keep + 1) // 2
    return text[:head] + ELLIPSIS + text[len(text) - keep // 2:]


class Index:
    """What the picker knows of `runs`, read again only for the runs whose values are new objects:
    every name in lower case, every run's bounds, and the span they share."""

    def __init__(self):
        self.runs = None
        self.seen = {}              # name -> (values, lower name, bounds, last value)
        self.span = None            # the same tuple until it changes: it is an argument of every curve

    def read(self, runs):
        seen = {}
        for name, values in runs.items():
            known = self.seen.get(name)
            if known is None or known[0] is not values:
                known = (values, str(name).lower(), bounds(values), last(values))
            seen[name] = known
        self.runs, self.seen = runs, seen
        found = [known[2] for known in seen.values() if known[2] is not None]
        span = (min(low for low, _ in found), max(high for _, high in found)) if found else None
        if span != self.span:
            self.span = span

    def find(self, query):
        """The names every word of `query` is in, in the order of `runs`."""
        words = query.lower().split()
        return [name for name, known in self.seen.items() if all(word in known[1] for word in words)]


@gui(cursor=mouse_cursor.HAND, no_save=('shift',))
def run(input_value: str, chosen=False, values=(), span=None, shift=False, width=0.0, height=0.0, event=None,
        draw_state=None):
    """One row: its name, its curve and its last value. Returns (True, name) on a press; `shift` says
    whether Shift was held."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift
    hot = event.is_hovered()
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    if chosen or hot:
        ink.add_rect_filled(0.0, 0.0, width, height, table.select if chosen else table.field, ROUND)
    y = (height - imgui.get_text_line_height()) * .5
    end = last(values)
    text = '' if end is None else format(end, DIGITS)
    number = imgui.calc_text_size('-0.00000').x
    across = min(max(width * CURVE, NARROWEST), WIDEST)
    curve = width - PAD - number - GAP - across
    ink.push_clip_rect(0.0, 0.0, curve - GAP, height, True)
    ink.add_text(PAD, y, table.text, elide(str(input_value), curve - GAP - PAD))
    ink.pop_clip_rect()
    draw_sparkline(values, name='curve', span=span, left=curve, top=2.0, width=across, height=height - 4.0)
    ink.add_text(width - PAD - imgui.calc_text_size(text).x, y, table.text if chosen or hot else table.dim, text)
    return pressed, input_value


@gui(listen=())
def end(input_value):
    """Nothing: its place is the last row's, which gives the list its scroll range."""


def toggle(chosen, names, name, anchor):
    """A press on `name`: in or out of `chosen`. With an `anchor` (the row Shift was not held on, in
    `names`), every row from it to `name` goes the way the anchor's went."""
    if anchor not in names:
        if name in chosen:
            chosen.remove(name)
        else:
            chosen.append(name)
        return
    first, final = sorted((names.index(anchor), names.index(name)))
    keep = anchor in chosen
    for other in names[first:final + 1]:
        if keep and other not in chosen:
            chosen.append(other)
        elif not keep and other in chosen:
            chosen.remove(other)


@gui(scroll=True)
def found(input_value: list, names=(), runs=None, span=None, anchor=None, width=0.0, height=0.0,
          scroll_offset=(0.0, 0.0), event=None, draw_state=None):
    """The rows of `names` in sight, each a `run`. A press adds its name to `input_value` or takes it
    out; Shift extends that to every row since the last press without it."""
    event.scrolled()                # asked on every run: a scroll declares the rows that came into sight
    line = row()
    first = int(scroll_offset[1] // line)
    changed = False
    for at in range(first, min(first + int(height // line) + 2, len(names))):
        name = names[at]
        chosen = name in input_value
        pressed, _, row_state = run(name, key=name, chosen=chosen, values=runs[name], span=span,
                                    left=0.0, top=at * line, width=width, height=line, return_extras=True)
        if pressed:
            toggle(input_value, names, name, anchor if row_state.shift else None)
            if not row_state.shift:
                draw_state.anchor = name
            changed = True
    if names:
        end(None, name='end', left=0.0, top=(len(names) - 1) * line, width=1.0, height=line)
    return changed, input_value


@gui(no_save=('index',))
def draw_run_picker(input_value: list, options=None, query='', strip=0.0, index: Index = None, height=0.0,
                    draw_state=None, cache=None):
    """Pick names from `options` ({name: values}) into the list `input_value`, edited in place.
    Returns (changed, list)."""
    runs = options or {}
    if index is None:
        index = draw_state.index = Index()
    index.read(runs)
    imgui.text_disabled(SEARCH)
    imgui.same_line()
    typed, query = draw_str(query, name='search', height=None)
    if typed:
        draw_state.query = query
    imgui.dummy(0.0, GAP)
    # The chips go under the list, so a row never moves under the pointer when one is added. The
    # list leaves them the height they had last run (`strip`): a new row of chips shows one frame later.
    room = height - imgui.get_cursor_pos_y() - (strip + GAP if input_value else 0.0)
    picked, _ = found(input_value, name='found', names=index.find(query), runs=runs, span=index.span,
                      height=max(room, row()))
    removed, _, chips = draw_chips(input_value, name='chosen', left=0.0, top=height - strip, return_extras=True)
    if chips.height != strip:
        draw_state.strip = chips.height
        cache.wake_next(cache.current)  # once: the list takes the room the chips now leave
    return removed or picked, input_value
