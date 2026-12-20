"""The first draw_run_picker, kept to compare with meltygui/view/common/run_picker_view.py:
the shortlist above the rows (a new line of chips moves them), a press toggles one row, no sweep.

    .venv/bin/python examples/picker_demo.py --first
"""
import math

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.chips_view import draw_chips
from meltygui.view.common.sparkline_view import draw_sparkline
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, draw_str, look, row as value_row

CURVE = 60.0                    # a curve keeps at least this width, the names take what they need of the rest
CLIP = .95                      # the scale's top: this quantile of the runs' highest values (1.0: the highest)
LINE = 1.25                     # a row's height, in value rows
GAP = 4.0                       # between the search, the shortlist and the rows
CHECK = ''                # Font Awesome's check, before a chosen run's name


def matches(name, query):
    """Whether every whitespace separated term of `query` is in `name`, ignoring case."""
    name = name.lower()
    return all(term in name for term in query.lower().split())


def scale(runs):
    """(low, high) for every run's curve: the lowest finite value, and the `CLIP` quantile of
    each run's highest. None when no run has a finite value."""
    lows, highs = [], []
    for values in runs.values():
        finite = [v for v in values if math.isfinite(v)]
        if finite:
            lows.append(min(finite))
            highs.append(max(finite))
    if not lows:
        return None
    highs.sort()
    return min(lows), max(highs[min(int(CLIP * len(highs)), len(highs) - 1)], min(lows))


@gui(cursor=mouse_cursor.HAND)
def run_row(input_value: str, values=(), chosen=False, span=None, split=0.0, width=0.0, height=0.0, event=None):
    """One run: its check, its name up to `split` and its curve after it. Returns (pressed, name)."""
    pressed = event.left_mouse_down()
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    fill = table.select if chosen else table.on if event.is_hovered() else None
    if fill is not None:
        ink.add_rect_filled(0.0, 0.0, width, height, fill, ROUND)
    mark = imgui.core._box_text(CHECK).x
    y = (height - imgui.core._box_text().y) * .5
    if chosen:
        ink.add_text(PAD, y, table.text, CHECK)
    ink.push_clip_rect(0.0, 0.0, split - PAD, height, True)
    ink.add_text(2 * PAD + mark, y, table.text, input_value)
    ink.pop_clip_rect()
    draw_sparkline(values, name='curve', span=span, left=split, top=2.0,
                   width=max(width - split - PAD, 1.0), height=max(height - 4.0, 1.0))
    return pressed, input_value


@gui(scroll=True)
def run_rows(input_value: dict, chosen=None, query='', span=None, width=0.0, height=0.0):
    """The runs `query` lets through, one `run_row` each. Edits `chosen` in place."""
    line = value_row() * LINE
    changed = False
    shown = [name for name in input_value if matches(name, query)]
    lead = 3 * PAD + imgui.core._box_text(CHECK).x
    longest = max((imgui.core._box_text(name).x for name in shown), default=0.0)
    split = max(min(lead + longest, width - CURVE - PAD), lead)
    for at, name in enumerate(shown):
        picked = name in chosen
        pressed, _ = run_row(name, key=name, values=input_value[name], chosen=picked, span=span, split=split,
                             left=0.0, top=at * line, width=width, height=line)
        if pressed:
            chosen.remove(name) if picked else chosen.append(name)
            changed = True
    return changed, chosen


@gui(no_save=('scaled',))
def draw_run_picker(input_value: list, options=None, query='', scaled=None, width=0.0, height=0.0, draw_state=None):
    """Search `options` ({name: values}) and edit `input_value`, the chosen names, in place.
    Returns (changed, input_value). The query is the picker's own and is kept."""
    runs = options or {}
    if scaled is None or scaled[0] is not runs or scaled[1] != len(runs):
        scaled = draw_state.scaled = (runs, len(runs), scale(runs))
    typed, query = draw_str(query, name='query', left=0.0, top=0.0, width=width)
    if typed:
        draw_state.query = query
    top = box_row() + GAP
    removed, _ = draw_chips(input_value, name='chosen', left=0.0, top=top, width=width)
    if input_value:
        top = imgui.get_item_rect_max().y + GAP
    toggled, _ = run_rows(runs, name='runs', chosen=input_value, query=query, span=scaled[2],
                          left=0.0, top=top, width=width, height=max(height - top, 1.0))
    return removed or toggled, input_value

