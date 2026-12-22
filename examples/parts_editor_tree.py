"""The stock editor and the stock tree of one source, and two ordinary views that join them.

    .venv/bin/python examples/parts_editor_tree.py [file.py]

examples/gui_editor_tree.py with one import and two calls more. The editor and the tree say
what they draw without being asked to: the editor each line as `(source, line)` and each literal
with an inline widget as `(source, line, column)`, the tree each row as `(source, *keys)`. Which
row edits which literal is the source's to say (`position`), not either view's.

`links` is one way to see it: a ribbon over both panes from the row under the pointer to its
literal, or from the literal to its row. `card` is another, a floating window to act from: it
keeps what the pointer last rested on, edits the value and brings its line into the editor's sight.

Try: the sample has `LEFT = {"gain": 12, "bias": 12}` and `RIGHT` the same on the next line.
Point at each 12 in the code, then at each row of the tree, before editing any. Drag a row's
number and watch the ribbon follow the literals after it. Move and resize the card, drag the
divider, scroll the code away and press `Show in code` on the card.
"""
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

from meltygui import Source, columns, gui, imgui, os_window, pointed, shown, where
from meltygui.model.tree_model import Branch
from meltygui.rust import draw_any, draw_button, draw_editor

SAMPLE = '''LEFT = {"gain": 12, "bias": 12}
RIGHT = {"gain": 12, "bias": 12}

LIMIT = 12

class Palette:
    size = 12
    offset = (0.5, 0.5, 0.5)


def normalize(n):
    return n / LIMIT
'''
REST = 0.25                         # seconds the pointer rests on something before the card takes it
TIE = (2.2, 1.5, 0.5, 0.9)          # the ribbon and the frames at its ends, above white
TEXT = (0.86, 0.88, 0.92, 1.0)
DIM = (0.5, 0.55, 0.65, 1.0)

scratch = Path(tempfile.mkdtemp(prefix='melty-parts-editor-tree-')) / 'twin_keys.py'
if len(sys.argv) > 1:
    shutil.copyfile(sys.argv[1], scratch)
else:
    scratch.write_text(SAMPLE)
source = Source(scratch)


def position(source, keys):
    """(line, column) at which the code has the value under `keys`, in the text as it is now.
    None where it has none. This is the source's knowledge: neither view is asked."""
    branch = source.tree.down(keys[:-1]) if len(keys) > 1 else source.tree
    try:
        _, low, _ = branch.tree.spot(branch, keys[-1])
    except (AttributeError, KeyError):
        return None
    before = source.file.native.slice(0, low)
    return before.count('\n'), low - before.rfind('\n') - 1


def pairs(source):
    """[(row, its literal's spots, keys)] for the rows the tree has drawn: the literal's own part, else its line."""
    found = []
    for row in shown(source):
        keys = row.value[1:]
        if isinstance(keys[0], str):                # (a line or a literal has a number there: the editor drew it)
            place = position(source, keys)
            if place is not None:
                found.append((row, where((source, *place)) or where((source, place[0])), keys))
    return found


# --- one way to see the connection: a ribbon over both ------------------------
@gui(through=True)
def links(input_value: Source):
    """The row under the pointer joined to the literal it edits, and the literal to its row."""
    draw = imgui.get_window_draw_list()
    top = pointed()                                 # the topmost part: a literal before the line it is on
    for row, ends, _ in pairs(input_value):
        for end in ends:
            if row.pointed or (top is not None and top.value == end.value):
                draw.add_rect(end.x - 2.0, end.y, end.x + end.width + 2.0, end.y + end.height, TIE, 4.0, 0, 1.5)
                draw.add_rect(row.x + 2.0, row.y + 1.0, row.x + row.width - 2.0, row.y + row.height - 1.0, TIE, 4.0, 0, 1.5)
                # Under its line as far as the tree, then across: the ribbon strikes out none of the text beside the literal.
                ax, ay, by = end.x + end.width + 2.0, end.y + end.height, row.y + row.height * 0.5
                turn = max(row.x - 70.0, ax)
                draw.add_line(ax, ay, turn, ay, TIE, 2.0)
                draw.add_bezier_cubic(turn, ay, turn + 35.0, ay, row.x - 33.0, by, row.x + 2.0, by, TIE, 2.0)


# --- another: a card to act from ----------------------------------------------
@gui(no_save=('aim', 'seek'))
def card(input_value: Source, keys: list, aim=None, seek=False, width=0.0, height=0.0, draw_state=None, cache=None):
    """What the pointer last rested on: its keys, where the code has it, its value to edit and a
    button that scrolls the editor to it. `keys` is kept while the pointer is elsewhere, and
    what it only passes on the way here is not taken: it has to rest for `REST` seconds."""
    found = pairs(input_value)
    spot = pointed()
    over = None
    if spot is not None and type(spot.value) is tuple and spot.value[0] is input_value:
        over = next((path for row, ends, path in found
                     if spot.value[1:] == path or any(spot.value == end.value for end in ends)), None)
    now = time.monotonic()
    if over is None or list(over) == keys:
        draw_state.aim = None
    elif aim is not None and aim[0] == over and now - aim[1] >= REST:
        keys[:] = over
        draw_state.aim = None
    elif aim is None or aim[0] != over:
        # Look again once it has rested there: the one wake a timer makes (docs/GUI_VIEW_GUIDE.md, threads).
        draw_state.aim = (over, now)
        threading.Timer(REST, cache.wake, (cache.current,)).start()
    imgui.indent(8.0)
    place = position(input_value, tuple(keys)) if keys else None
    if place is None:
        imgui.text_colored('Rest the pointer on a literal or a row', *DIM)
        return
    imgui.text_colored(' . '.join(map(str, keys)), *TEXT)
    imgui.text_colored(f'line {place[0] + 1}, column {place[1] + 1}', *DIM)
    branch = input_value.tree.down(keys[:-1]) if len(keys) > 1 else input_value.tree
    value = branch[keys[-1]]
    if not isinstance(value, Branch):
        edited, value = draw_any(value, name='value', width=width - 16.0, height=None)
        if edited:
            branch[keys[-1]] = value
    pressed, _ = draw_button('Show in code', name='show', width=None)
    frame = where(input_value, draw_editor)
    if (pressed or seek) and frame:
        # Put the line three lines under the editor's top. Drawn, its own part says how far that is. Not
        # drawn, the nearest line that is says about how far (folds hide lines between): look again then.
        line = where((input_value, place[0]))
        lines = line or [found for found in shown(input_value) if len(found.value) == 2 and type(found.value[1]) is int]
        moved = False
        if lines:
            near = min(lines, key=lambda found: abs(found.value[1] - place[0]))
            moved = near.scroll(0.0, near.y + (place[0] - near.value[1] - 3) * near.height - frame[0].y)
        draw_state.seek = moved and not line


@os_window(name='Source, its tree and what joins them', app_id='meltygui-parts-editor-tree', width=1360, height=840)
def app(split: list):
    with columns(('code', 'properties'), sizes=split or (790, None)) as panes:
        with panes.cell('code'):
            draw_editor(source)
        with panes.cell('properties'):
            draw_any(source, expand=2)
        split[:] = panes.sizes()
    links(source, left=0.0, top=0.0)
    card(source, melty_window=True, initial={'left': 520.0, 'top': 420.0, 'width': 250.0, 'height': 150.0})
