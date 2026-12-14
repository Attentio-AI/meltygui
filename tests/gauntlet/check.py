"""Check one author's folder: its app.py against the contract in BRIEF.md and its target.json.

    .venv/bin/python tests/gauntlet/check.py FOLDER

Prints what each STATE change did and a rough overlap with the target, writes FOLDER/out.png,
and ends with PASS or with one FAIL line per problem. kit.py makes the folder.
"""
import ast
import collections
import copy
import json
import os
import sys
import traceback
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gauntlet

CELL = 8            # overlap grid, pixels
GLYPHS = 40         # fewer than this is an empty screen
# Overlap: a good match, and the floor below which the regions are in the wrong place. The sparsest
# screen kept (27, a line plot whose curve is not in its target) scores 0.16.
GOOD, POOR = 0.35, 0.15
# The calls a technique cannot do without (kit.py TECHNIQUES): one of a tuple is enough.
NEEDS = {
    'tabs': [('begin_tab_bar', 'tree_node', 'collapsing_header'), ('set_next_item_open', 'TAB_ITEM_SET_SELECTED')],
    'columns': ['columns', 'next_column'], 'scroller': ['begin_child', ('get_scroll_y', 'set_scroll_y')],
    'responsive': ['get_content_region_available', 'same_line'], 'accordion': ['push_clip_rect'],
    'styled': ['push_style_var'], 'aligned': ['calc_text_size', 'get_content_region_available'],
    'splitter': ['begin_child', 'invisible_button', ('is_item_active', 'mouse_delta', 'get_mouse_drag_delta')],
}
COUNTED = ('same_line', 'begin_child', 'begin_group', 'columns', 'begin_table', 'indent', 'text', 'button', 'dummy',
           'invisible_button', 'collapsing_header', 'tree_node')


def boxes(found, size):
    """Bounding boxes of what shows: glyphs, and solid shapes that are not the window's own background or border."""
    out = []
    for kind, clip, pos, _, col in found:
        if kind == 'glyph':
            x0, y0, x1, y1 = pos
        else:
            if max(gauntlet.rgba(c)[3] for c in col) < 60:
                continue
            xs, ys = [p[0] for p in pos], [p[1] for p in pos]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        x0, y0, x1, y1 = max(x0, clip[0]), max(y0, clip[1]), min(x1, clip[2]), min(y1, clip[3])
        frame = kind == 'tri' and (x1 - x0 >= 0.97 * size[0] or y1 - y0 >= 0.97 * size[1])
        if x1 > x0 and y1 > y0 and not frame and (x1 - x0) * (y1 - y0) < 0.5 * size[0] * size[1]:
            out.append((kind, x0, y0, x1, y1))
    return out


def grid(rects, size):
    cells = np.zeros((int(size[1]) // CELL + 2, int(size[0]) // CELL + 2), bool)
    for x0, y0, x1, y1 in rects:
        cells[max(0, int(y0) // CELL):int(y1) // CELL + 1, max(0, int(x0) // CELL):int(x1) // CELL + 1] = True
    return cells


def overlap(rects, target, size):
    """Shared cells over all cells. A page-sized box in the target is the paper: the drawn side leaves its own out too."""
    w, h = target['size']
    pieces = [i[1:] for i in target['items'] if (i[3] - i[1]) * (i[4] - i[2]) < 0.5 * w * h
              and not (i[0] != 'line' and (i[3] - i[1] >= 0.97 * w or i[4] - i[2] >= 0.97 * h))]
    span = max(size[0], w), max(size[1], h)
    a, b = grid(rects, span), grid(pieces, span)
    return (a & b).sum() / max(1, (a | b).sum())


def same(a, b):
    """Equal, floats to the precision a widget hands them back at."""
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 1e-5 * max(1.0, abs(a))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def bare(path):
    """Whether the file imports with no ImGui context, tried in a child process: a fixture must import anywhere."""
    child = os.fork()
    if child == 0:
        try:
            sys.stdout = sys.stderr = open(os.devnull, 'w')
            gauntlet.load(path)
            os._exit(0)
        except BaseException:
            os._exit(3)
    return not os.waitpid(child, 0)[1]


def check(folder, say=print):
    """The problems with FOLDER/app.py, none when it passes. Writes FOLDER/out.png."""
    folder = Path(folder)
    importable = bare(folder / 'app.py')
    with gauntlet.Host((800, 600)) as host:     # a context exists while the screen is imported
        return examine(folder, host, importable, say)


def examine(folder, host, importable, say):
    path = folder / 'app.py'
    problems = []
    try:
        app = gauntlet.load(path)
    except Exception:
        traceback.print_exc()
        return ['app.py does not import']
    if not importable:
        problems.append('app.py calls ImGui while it is being imported (it crashed or raised with no context): '
                        'call ImGui only inside draw()')
    missing = [name for name in ('TITLE', 'SIZE', 'STATE', 'draw') if not hasattr(app, name)]
    if missing:
        return [f'app.py has no {name}' for name in missing]
    host.size = size = tuple(float(v) for v in app.SIZE)
    host.fresh()
    start = copy.deepcopy(app.STATE)
    try:
        for _ in range(gauntlet.SETTLE):
            host.frame(app.draw)
        base = gauntlet.layout()
        host.frame(app.draw)
    except Exception:
        traceback.print_exc()
        return problems + ['draw() raised']
    if not np.array_equal(gauntlet.layout(), base):
        problems.append('two frames with the same STATE differ: the layout must not depend on time or on a frame count')
    if not same(app.STATE, start):
        problems.append('draw() changed STATE without any input')
    found = gauntlet.shapes()
    drawn = boxes(found, size)
    glyphs = sum(kind == 'glyph' for kind, *_ in drawn)
    if glyphs < GLYPHS:
        problems.append(f'only {glyphs} glyphs drawn: the screen is nearly empty')
    gauntlet.picture(found, size, host.atlas).save(folder / 'out.png')
    rects = [box[1:] for box in drawn]
    if rects:
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
        say(f'  drew {glyphs} glyphs and {len(drawn) - glyphs} solid triangles, from {x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f} '
            f'in a {size[0]:.0f} x {size[1]:.0f} window')
        if x1 > size[0] + 1:
            problems.append('content runs past the right edge of the window')
    target = json.loads((folder / 'target.json').read_text()) if (folder / 'target.json').exists() else {}
    if target and rects:
        score = overlap(rects, target, size)
        say(f'  overlap with the target layout {score:.2f} (coarse {CELL} px cells; text metrics differ, '
            f'so {GOOD} or more is a good match)')
        if score < POOR:
            problems.append(f'overlap with the target is {score:.2f}: the regions are not where the target has them')
    if len(start) < 2:
        problems.append('STATE needs at least two entries that change the layout')
    moved = 0
    for key, value in gauntlet.variants(start):
        with gauntlet.moved(app, key, value):
            try:
                changed = not np.array_equal(host.settled(app.draw), base)
            except Exception:
                traceback.print_exc()
                problems.append(f'draw() raised with STATE[{key!r}] = {value!r}')
                continue
            moved += changed
            bottom = max((box[4] for box in boxes(gauntlet.shapes(), size)), default=0)
            say(f'  STATE[{key!r}] = {value!r}: {"layout changed" if changed else "no position moved"}, content bottom {bottom:.0f}')
    if moved < 2:
        problems.append('fewer than two STATE changes altered the frame')
    text = path.read_text()
    calls = collections.Counter()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Call):
            name = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
            group = ('cursor moves' if name.startswith('set_cursor') else 'draw-list calls' if name.startswith(('add_', 'path_'))
                     else name if name in COUNTED else None)
            if group:
                calls[group] += 1
    for need in NEEDS.get(target.get('technique'), ()):
        options = need if isinstance(need, tuple) else (need,)
        if not any(option in text for option in options):
            problems.append(f'this screen is to be built the way TASK.md says, and app.py never uses {" or ".join(options)}')
    if target.get('technique') == 'styled' and calls['dummy']:
        problems.append('TASK.md asks for spacing through style values: app.py still uses dummy spacers')
    say('  calls in app.py: ' + ', '.join(f'{k} {v}' for k, v in calls.most_common()))
    say(f'  app.py is {len(text.splitlines())} lines')
    say('  wrote out.png: compare it with target.png')
    return problems


if __name__ == '__main__':
    warnings.simplefilter('ignore')
    sys.dont_write_bytecode = True
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = check(sys.argv[1])
    for problem in found:
        print('FAIL:', problem)
    print('PASS' * (not found), end='\n' * (not found))
    sys.exit(bool(found))
