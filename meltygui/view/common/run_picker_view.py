"""Find training runs among many, shortlist several, and change your mind while searching.

    _, chosen = draw_run_picker(chosen, options=runs)       # runs: {name: (loss at step 0, 1, ...)}

- The search on top keeps the runs whose names hold every word typed, in any case.
- Under it, a chip (`draw_chips`) for each chosen run the search hides: its close mark drops it.
  A chosen run the search shows is marked in its row instead, so a press on a row never moves
  the rows under the pointer.
- Each row is a run: its name, its curve (`draw_sparkline`, all rows on the scale of the rows
  shown) and its last value. A press on a row chooses it or drops it.
- The button before the search orders the rows by name or by last value, lowest first.

`chosen` is edited in place. Keep `runs` one dict: rebuilding it every run reruns the list.
"""
from math import inf, isfinite

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.chips_view import draw_chips
from meltygui.view.common.sparkline_view import draw_sparkline
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, draw_str, look

SEARCH = ''               # Font Awesome magnifier before the search field
BY_NAME, BY_LAST = '', ''   # the order button: by name, or lowest last value first
CURVE = .28                     # share of a row's width its curve gets
GAP = 2.0                       # between rows
DIGITS = '.4g'                  # how a run's last value is shown
WIDEST = '-0.0000'              # the value column is as wide as this


def matches(runs, query):
    """The names in `runs` holding every word of `query`, in order."""
    words = query.lower().split()
    return [name for name in runs if all(word in name.lower() for word in words)]


def span(curve):
    """(lowest, highest, last) finite value of a curve; inf, -inf, None when it has none."""
    finite = [value for value in curve if isfinite(value)]
    if not finite:
        return inf, -inf, None
    return min(finite), max(finite), finite[-1]


@gui(cursor=mouse_cursor.HAND)
def run_row(input_value: str, curve=(), chosen=False, low=0.0, high=0.0, last=None, width=0.0, height=0.0,
            event=None):
    """One run. Returns (True, name) in the run it is pressed."""
    pressed = event.left_mouse_down()
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    if chosen or event.is_hovered():
        ink.add_rect_filled(0.0, 0.0, width, height, table.select if chosen else table.field, ROUND)
    shown = '' if last is None else format(last, DIGITS)
    number = imgui.core._box_text(WIDEST).x
    curve_width = max(width * CURVE, 1.0)
    name_width = max(width - curve_width - number - 4 * PAD, 0.0)
    y = (height - imgui.core._box_text().y) * .5
    ink.push_clip_rect(0.0, 0.0, PAD + name_width, height, True)
    ink.add_text(PAD, y, table.text, input_value)
    ink.pop_clip_rect()
    ink.add_text(width - PAD - imgui.core._box_text(shown).x, y, table.text if chosen else table.dim, shown)
    draw_sparkline(curve, name='curve', bounds=(low, high) if low <= high else None,
                   left=2 * PAD + name_width, top=0.0, width=curve_width, height=height)
    return pressed, input_value


@gui(scroll=True, no_save=('spans',))
def run_list(input_value: list, options=None, shown=(), ranked=False, spans=None, width=0.0, draw_state=None):
    """The runs named in `shown`, one `run_row` each. A press adds a run to `input_value` or drops it."""
    runs = options or {}
    if spans is None:
        spans = draw_state.spans = {}           # id(curve) -> (curve, its span): a curve is measured once
    found = shown
    measured = []
    for name in found:
        curve = runs[name]
        known = spans.get(id(curve))
        if known is None or known[0] is not curve:
            known = spans[id(curve)] = (curve, span(curve))
        measured.append(known[1])
    if ranked:
        order = sorted(range(len(found)), key=lambda at: (measured[at][2] is None, measured[at][2] or 0.0))
        found, measured = [found[at] for at in order], [measured[at] for at in order]
    low = min((low for low, _, _ in measured), default=inf)
    high = max((high for _, high, _ in measured), default=-inf)
    chosen = set(input_value)
    step = box_row() + GAP
    changed = False
    for at, name in enumerate(found):
        pressed, _ = run_row(name, key=name, curve=runs[name], chosen=name in chosen, low=low, high=high,
                             last=measured[at][2], left=0.0, top=at * step, width=width, height=step - GAP)
        if not pressed:
            continue
        if name in chosen:
            input_value.remove(name)
        else:
            input_value.append(name)
        changed = True
    return changed, input_value


@gui
def draw_run_picker(input_value: list, options=None, query='', ranked=False, draw_state=None):
    """Shortlist names of `options` ({name: curve}). Returns (changed, input_value), edited in place."""
    flip, _ = draw_button(BY_LAST if ranked else BY_NAME, name='order', width=None)
    if flip:
        ranked = draw_state.ranked = not ranked
    imgui.same_line()
    imgui.text(SEARCH)
    imgui.same_line()
    typed, query = draw_str(query, name='query')
    if typed:
        draw_state.query = query
    found = matches(options or {}, query)
    shown = set(found)
    hidden = [name for name in input_value if name not in shown]
    removed, kept = draw_chips(hidden, name='hidden')
    if removed:
        kept = set(kept)
        input_value[:] = [name for name in input_value if name in shown or name in kept]
    picked, _ = run_list(input_value, name='runs', options=options, shown=found, ranked=ranked)
    return removed or picked, input_value
