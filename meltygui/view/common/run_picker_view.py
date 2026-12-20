"""A run picker: search many named runs, shortlist several, change your mind while searching.

    runs = {'lr3e-4/seed0': (2.31, 1.92, ...), ...}     # name -> equal-length tuple of floats
    _, chosen = draw_run_picker(chosen, options=runs)    # chosen: a list of names, edited in place

- The query (`draw_str` at the top) only filters the rows. Every term must appear in the name, in
  any case and order. The shortlist (`draw_chips`) stays below the rows, whatever the query hides.
  It grows upward from the bottom, so a choice never moves the rows under the pointer, up to
  `SHELF` of the height, and scrolls past that.
- A press on a row adds or removes its run. A press on a chip removes it. Additions keep their order.
- Drag from a row up or down: every row passed takes the pressed row's new state. Drag back and
  the rows left behind return to what they were. The release keeps it.
- Each row draws its curve (`draw_sparkline`) on one scale shared by all runs, so rows compare.
  The top of the scale ignores the highest few runs (`CLIP`): a diverged run hits the ceiling.
Levers: `CURVE` (least room for a curve), `LINE` (row height over a value row), `GAP`, `CLIP`, `SHELF`.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.chips_view import draw_chips, squeeze
from meltygui.view.common.sparkline_view import draw_sparkline
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, draw_str, look, row as value_row

CURVE = 60.0                    # the least width of a curve: in less the curve gives way and the names take the row
SHELF = .3                      # the shortlist takes at most this share of the picker's height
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


@gui(cursor=mouse_cursor.HAND, no_save=('presses', 'reach', 'held'))
def run_row(input_value: str, values=(), chosen=False, span=None, split=0.0, presses=0, reach=0.0, held=False,
            width=0.0, height=0.0, draw_state=None, event=None):
    """One run: its check, its name up to `split` and its curve after it. Returns (True, name) on a
    press, a drag and a release. `presses` counts presses, `reach` is where a held one is, down from the top."""
    pressed, dragged, released = event.left_mouse_down(), event.left_mouse_drag(), event.left_mouse_up()
    if pressed:
        draw_state.presses, draw_state.reach, draw_state.held = presses + 1, event.y, True
    elif dragged:
        draw_state.reach = event.y
    if released:
        draw_state.held = False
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
    ink.add_text(2 * PAD + mark, y, table.text, squeeze(input_value, split - 3 * PAD - mark))
    ink.pop_clip_rect()
    if split < width:
        draw_sparkline(values, name='curve', span=span, left=split, top=2.0,
                       width=width - split - PAD, height=max(height - 4.0, 1.0))
    return pressed or dragged or released, input_value


class Sweep:
    """A drag across rows: where it started, what it sets, and the choices before it."""
    def __init__(self, at, press, adds, before):
        self.at, self.press, self.adds, self.before = at, press, adds, before

    def cover(self, shown, to):
        """The choices with the rows from the start to `to` set: the others as they were before."""
        low, high = sorted((self.at, min(max(to, 0), len(shown) - 1)))
        passed = shown[low:high + 1]
        if not self.adds:
            return [name for name in self.before if name not in passed]
        return self.before + [name for name in passed if name not in self.before]


@gui(scroll=True, no_save=('sweep',))
def run_rows(input_value: dict, chosen=None, query='', span=None, sweep=None, width=0.0, height=0.0, draw_state=None):
    """The runs `query` lets through, one `run_row` each. Edits `chosen` in place."""
    line = value_row() * LINE
    changed = False
    shown = [name for name in input_value if matches(name, query)]
    lead = 3 * PAD + imgui.core._box_text(CHECK).x
    longest = max((imgui.core._box_text(name).x for name in shown), default=0.0)
    split = lead + longest if width - lead - longest - PAD >= CURVE else width
    for at, name in enumerate(shown):
        picked = name in chosen
        acted, _, row = run_row(name, key=name, values=input_value[name], chosen=picked, span=span, split=split,
                                left=0.0, top=at * line, width=width, height=line, return_extras=True)
        if acted and row.held and (sweep is None or (sweep.at, sweep.press) != (at, row.presses)):
            sweep = draw_state.sweep = Sweep(at, row.presses, not picked, list(chosen))
        if sweep is not None and sweep.at == at:
            if row.held:
                covered = sweep.cover(shown, at + int(row.reach // line))
                if covered != chosen:
                    chosen[:] = covered
                    changed = True
            else:
                sweep = draw_state.sweep = None
    return changed, chosen


@gui(scroll=True, no_save=('tall',))
def shortlist(input_value: list, tall=0.0, width=0.0, height=0.0, draw_state=None):
    """The chosen names as chips. `tall` is how high they are, for the picker to size this by."""
    # Declared only with chips to show: a 0 high view in a scroll view misses the list's edits
    # (.scratch/scroll_child_misses_list_edit.py in the experiment worktree).
    removed, measured = False, 0.0
    if input_value:
        removed, _ = draw_chips(input_value, name='chips', left=0.0, top=0.0, width=width)
        measured = imgui.get_item_rect_max().y
    if measured != tall:
        draw_state.tall = measured
    return removed, input_value


@gui(no_save=('scaled', 'shelf'))
def draw_run_picker(input_value: list, options=None, query='', scaled=None, shelf=0.0, width=0.0, height=0.0,
                    draw_state=None, cache=None):
    """Search `options` ({name: values}) and edit `input_value`, the chosen names, in place.
    Returns (changed, input_value). The query is the picker's own and is kept."""
    runs = options or {}
    if scaled is None or scaled[0] is not runs or scaled[1] != len(runs):
        scaled = draw_state.scaled = (runs, len(runs), scale(runs))
    typed, query = draw_str(query, name='query', left=0.0, top=0.0, width=width)
    if typed:
        draw_state.query = query
    top, bottom = box_row() + GAP, height - shelf
    toggled, _ = run_rows(runs, name='runs', chosen=input_value, query=query, span=scaled[2],
                          left=0.0, top=top, width=width, height=max(bottom - top, 1.0))
    # The shelf is as high as the chips were, and a line at least while there are any: a new line
    # of them shows from the next frame.
    least = box_row() + GAP if input_value else 0.0
    removed, _, chips = shortlist(input_value, name='chosen', left=0.0, top=height - max(shelf, least) + GAP,
                                  width=width, height=max(max(shelf, least) - GAP, 1.0), return_extras=True)
    tall = max(min(chips.tall + GAP, height * SHELF), least) if input_value else 0.0
    if abs(tall - shelf) > .5:
        draw_state.shelf = tall
        cache.wake_next(cache.current)
    return removed or toggled, input_value

