"""Check one author's folder: its app.py against the contract in BRIEF.md and its target.json.

    .venv/bin/python tests/gauntlet/check.py FOLDER

Prints what each STATE change did and a rough overlap with the target, writes FOLDER/out.png,
and ends with PASS or with one FAIL line per problem. kit.py makes the folder.
"""
import ast
import collections
import copy
import difflib
import json
import os
import re
import sys
import traceback
import warnings
from itertools import pairwise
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
    'wrap': [('text_wrapped', 'push_text_wrap_pos', 'wrap_width'), 'begin_child'],
    'typeset': ['set_window_font_scale', 'calc_text_size', ('get_text_line_height', 'get_font_size', 'get_frame_height')],
    'fitting': ['calc_text_size', 'get_content_region_available'],
    'tiles': [(' % ', 'divmod'), (' // ', 'divmod', 'int('), ('invisible_button', 'dummy')],
    'breakpoints': ['get_content_region_available', 'begin_child'],
    'overflow': ['begin_child', 'set_scroll_y', 'get_content_region_available'],
    'clamps': [('min(', 'max('), ('round(', 'int(', ' // ')],
    'popups': [('begin_popup', 'get_foreground_draw_list', 'begin_combo'), 'set_next_window_position'],
    'feedback': [('get_item_rect_size', 'get_item_rect_max', 'calc_text_size', 'get_cursor_pos')],
    'faces': ['FONTS', 'push_font', ('get_text_line_height', 'get_font_size')],
    'pictures': ['IMAGES', ('imgui.image(', 'image_button('), ('uv0', 'uv1', '(0.', '(0,')],
    'collage': ['IMAGES', 'add_image', 'add_image_rounded'],
    'vector': [('add_bezier_cubic', 'add_bezier_quadratic'), 'path_arc_to', ('path_stroke', 'path_fill_convex'),
               ('add_polyline', 'add_ngon', 'add_triangle_filled', 'add_quad_filled'), 'add_rect_filled_multicolor'],
    'grids': ['begin_table', 'table_setup_scroll_freeze', ('TABLE_SCROLL_Y', 'TABLE_SCROLL_X'),
              'TABLE_COLUMN_WIDTH_STRETCH', 'TABLE_COLUMN_WIDTH_FIXED', 'table_set_background_color'],
    'menus': ['WINDOW_MENU_BAR', 'begin_menu_bar', 'begin_menu', ('small_button', 'arrow_button'), 'begin_tab_bar',
              ('begin_popup', 'get_foreground_draw_list')],
    'controls': [('v_slider_float', 'v_slider_int'), ('drag_float2', 'drag_float3', 'drag_float4'),
                 ('color_edit3', 'color_edit4', 'color_button'), ('plot_lines', 'plot_histogram'), 'push_item_width'],
    'trees': ['tree_node', 'set_next_item_open', ('TREE_NODE_LEAF', 'TREE_NODE_BULLET'),
              ('TREE_NODE_FRAMED', 'TREE_NODE_SPAN_FULL_WIDTH', 'TREE_NODE_DEFAULT_OPEN')],
    'skin': ['push_style_var', 'push_style_color', ('STYLE_FRAME_ROUNDING', 'STYLE_CHILD_ROUNDING'),
             ('STYLE_FRAME_BORDERSIZE', 'STYLE_CHILD_BORDERSIZE'), ('STYLE_BUTTON_TEXT_ALIGN', 'STYLE_SELECTABLE_TEXT_ALIGN')],
}
# Ports of real applications (PORT.md; kit.py `new port`). The licences taken, what a port may import and must
# not call, the lines that mark its three parts, what origin.json holds, and how much of its interface must be
# the original's: at least LINES that call ImGui, VERBATIM of them word for word, or for a translation FOLLOWED of
# its calls in the original's order. SPELLED: ImGui's names where pyimgui writes them another way.
PERMISSIVE = {'MIT', 'MIT-0', 'BSD-2-Clause', 'BSD-3-Clause', 'Apache-2.0', 'Zlib', 'ISC', 'BSL-1.0', '0BSD',
              'Unlicense', 'CC0-1.0'}
MODULES = {'meltygui_imgui', 'numpy', 'math', 'array', 'collections', 'dataclasses', 'enum', 'itertools', 'functools',
           'colorsys', 'textwrap', 'string', 're', 'typing', 'datetime', 'calendar', 'json', 'bisect', 'operator',
           'copy', 'numbers', 'fractions', 'decimal', 'statistics', 'contextlib', 'abc', 'struct', '__future__'}
BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'input', 'breakpoint'}
PARTS = ('# ---- stand-ins', '# ---- original', '# ---- bridge')
ORIGIN = ('name', 'what', 'url', 'commit', 'files', 'license', 'copyright', 'language', 'binding', 'changed')
LINES, VERBATIM, FOLLOWED = 60, 0.7, 0.6
SPELLED = {'set_next_window_pos': 'set_next_window_position', 'get_window_pos': 'get_window_position',
           'get_content_region_avail': 'get_content_region_available', 'text_unformatted': 'text',
           'tree_node_ex': 'tree_node', 'get_mouse_pos': 'get_mouse_position', 'begin_child_frame': 'begin_child'}
# From screen 141 on: what a technique must show as the screen starts (`shown`): faces pushed, pictures drawn.
SHOWN = {'faces': ('faces', 4), 'pictures': ('pictures', 5), 'collage': ('pictures', 5)}
# The techniques about abrupt changes (screens from 101 on), and whether each must name its BREAKS: the STATE
# numbers along which the layout jumps. `abrupt` sweeps each one. Lever: STEPS points from LOW to HIGH times the
# starting value, and JUMP, the pixels by which equal steps must move the layout unequally.
ABRUPT = {'wrap': True, 'typeset': True, 'fitting': True, 'tiles': True, 'breakpoints': True, 'branches': True,
          'overflow': True, 'clamps': True, 'popups': True, 'feedback': False}
STEPS, LOW, HIGH, JUMP = 24, 0.6, 1.4, 3.0
RICH = 250          # glyphs a screen with no measured original must draw
KEPT = 'measured'   # STATE keys a screen may write itself: what it measured for the next frame
COUNTED = ('same_line', 'begin_child', 'begin_group', 'columns', 'begin_table', 'indent', 'text', 'button', 'dummy',
           'invisible_button', 'collapsing_header', 'tree_node')


def boxes(found, size):
    """Bounding boxes of what shows: glyphs, pictures, and solid shapes that are not the window's own background or border."""
    out = []
    for kind, clip, pos, _, col in found:
        if kind in ('glyph', 'image'):
            x0, y0, x1, y1 = pos
        else:
            if kind == 'tri' and max(gauntlet.rgba(c)[3] for c in col) < 60:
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


def abrupt(app, host, key):
    """Where the layout changes abruptly along STATE[key]: equal steps that do not move it equally. [] when it is smooth.
    Items appearing at some steps only count; a list that grows by the same amount each step does not."""
    value = app.STATE[key]
    points = [value * (LOW + (HIGH - LOW) * i / STEPS) for i in range(STEPS + 1)]
    if type(value) is int:
        points = sorted({max(0, round(p)) for p in points})
        if len(points) < 7:
            points = list(range(max(0, value - 3), value + 4))
    laid = []
    for point in points:
        with gauntlet.moved(app, key, point):
            laid.append(host.settled(app.draw))
    host.settled(app.draw)
    steps = []      # (from, to, pixels moved per unit or None when items came or went, extent grown per unit)
    for (a, before), (b, after) in pairwise(zip(points, laid)):
        moved = float(np.abs(after - before).max()) / (b - a) if len(before) == len(after) and len(before) else None
        extent = float(np.abs(after.max(axis=0) - before.max(axis=0)).max()) / (b - a) if len(before) and len(after) else 0.0
        steps.append((a, b, moved, extent))
    span = (points[-1] - points[0]) / (len(points) - 1)
    fresh = [s for s in steps if s[2] is None]
    if len(fresh) > len(steps) / 2:     # a list getting longer: abrupt only where its extent does not grow evenly
        rates, jumps = [(a, b, extent) for a, b, _, extent in steps], []
    else:                               # items come or go at a few places: each is a switch
        rates, jumps = [(a, b, moved) for a, b, moved, _ in steps if moved is not None], [(a + b) / 2 for a, b, *_ in fresh]
    values = sorted(rate for _, _, rate in rates)
    if values and (values[-1] - values[0]) * span > JUMP:
        middle = values[len(values) // 2]
        jumps += [(a + b) / 2 for a, b, rate in rates if abs(rate - middle) * span > JUMP]
    return sorted({round(j, 1) for j in jumps}), (points[0], points[-1])


def scrolls(app, host):
    """(a child window's content is taller than it, one is scrolled away from the top), seen while a frame is drawn."""
    imgui = gauntlet.imgui
    begin, end = imgui.begin_child, imgui.end_child
    seen = [False, False]

    def close():
        seen[0] |= imgui.get_scroll_max_y() > 0
        seen[1] |= imgui.get_scroll_y() > 0
        return end()

    class Opened:       # `with imgui.begin_child(...)` ends through the binding, past a patched end_child
        def __init__(self, child):
            self.child = child

        def __bool__(self):
            return bool(self.child)

        def __enter__(self):
            return self.child

        def __exit__(self, *exc):
            close()

        def __getattr__(self, name):
            return getattr(self.child, name)

    imgui.begin_child, imgui.end_child = (lambda *a, **k: Opened(begin(*a, **k))), close
    try:
        host.settled(app.draw)
    finally:
        imgui.begin_child, imgui.end_child = begin, end
    return tuple(seen)


def layers(app, host):
    """Whether a frame at the starting STATE opens a layer above the page: a pop up, a tooltip, or foreground paint."""
    imgui = gauntlet.imgui
    names = ('begin_popup', 'begin_popup_modal', 'begin_combo', 'begin_tooltip', 'get_foreground_draw_list')
    real = {name: getattr(imgui, name) for name in names}
    seen = [False]

    def watch(name):
        def call(*args, **kwargs):
            opened = real[name](*args, **kwargs)
            seen[0] |= name in ('begin_tooltip', 'get_foreground_draw_list') or bool(opened)
            return opened
        return call

    for name in names:
        setattr(imgui, name, watch(name))
    try:
        host.settled(app.draw)
    finally:
        for name in names:
            setattr(imgui, name, real[name])
    return seen[0]


def shown(app, host):
    """What a frame at the starting STATE uses: {'faces': how many different fonts it pushes, 'pictures': how
    many pictures it draws (a rounded one is many patches: counted once per two dozen)}."""
    imgui = gauntlet.imgui
    push, pushed = imgui.push_font, set()

    def watch(font):
        pushed.add(id(font))
        return push(font)

    imgui.push_font = watch
    try:
        host.settled(app.draw)
    finally:
        imgui.push_font = push
    kinds = collections.Counter(shape[0] for shape in gauntlet.shapes())
    return {'faces': len(pushed), 'pictures': kinds['image'] + (kinds['patch'] + 23) // 24}


def unequipped(path, size):
    """The error a screen ends in on a host that gives it no faces and no pictures, None when it draws."""
    with gauntlet.Host(size, equipped=False) as plain:
        try:
            app = gauntlet.load(path)
            for _ in range(2):
                plain.frame(app.draw)
        except Exception as e:
            return f'{type(e).__name__}: {e}'
    return None


def unsafe(path):
    """What a port must not hold, found without running it: an import outside MODULES, a call in BANNED."""
    try:
        tree = ast.parse(path.read_text())
    except (OSError, SyntaxError) as e:
        return [f'app.py cannot be read as Python: {e}']
    found = []
    for node in ast.walk(tree):
        named = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                 else [node.module or '.'] if isinstance(node, ast.ImportFrom) else [])
        found += [f'app.py imports {name}: a port takes only the modules PORT.md names' for name in named
                  if name.split('.')[0] not in MODULES]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BANNED:
            found.append(f'app.py calls {node.func.id}(): a port opens and runs nothing')
    return found


def calls(text, binding='imgui'):
    """The ImGui calls of Python or C++ source in order, under pyimgui's names."""
    found = re.findall(rf'(?:ImGui::|\b{binding}\.|(?:->|\.)(?=Add[A-Z]|Path[A-Z]|add_|path_))([A-Za-z_]\w*)\s*\(', text)
    names = (re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', name).lower() for name in found)
    return [SPELLED.get(name, name) for name in names]


def ported(folder, text, target, say, notes):
    """The problems of a port beyond a screen's: its origin and licence, its three parts, and how much of its
    interface is the original's. That is measured against FOLDER/original/ and goes to notes['kept']; a folder
    rebuilt from the repo has no original/ and keeps the figure recorded."""
    origin = target.get('origin')
    if origin is None:
        try:
            origin = json.loads((folder / 'origin.json').read_text())
        except (OSError, ValueError):
            return ['origin.json is missing or is not JSON']
    problems = [f'origin.json has no {field}' for field in ORIGIN if not origin.get(field)]
    if origin.get('license') not in PERMISSIVE:
        problems.append(f'origin.json names the licence {origin.get("license")!r}: only {", ".join(sorted(PERMISSIVE))} are taken')
    if not (folder / 'LICENSE').exists() or len((folder / 'LICENSE').read_text(errors='replace')) < 150:
        problems.append("LICENSE is missing: copy the application's licence text whole")
    marks = [text.find('\n' + part) for part in PARTS]
    if -1 in marks or marks != sorted(marks):
        return [*problems, f'app.py needs these three marker lines, in this order: {", ".join(PARTS)}']
    named = re.search(r'^import meltygui_imgui as (\w+)', text, re.MULTILINE)
    binding = named.group(1) if named else 'imgui'
    body = text[marks[1]:marks[2]]
    lines = [line.strip() for line in body.splitlines() if re.search(rf'\b{binding}\.\w+\(|\.(?:add|path)_\w+\(', line)]
    say(f'  the original part has {len(lines)} lines that call ImGui')
    if len(lines) < LINES:
        problems.append(f'the original part has {len(lines)} lines that call ImGui: an interface of at least {LINES} is wanted')
    if re.search(rf'\b{binding}\.\w+\(', text[marks[0]:marks[1]]):
        problems.append('the stand-ins call ImGui: they are data only, the interface belongs in the original part')
    kept = target.get('kept')
    sources = [p.read_text(errors='replace') for p in sorted((folder / 'original').rglob('*')) if p.is_file()]
    if not sources:
        if kept is None:
            problems.append('original/ is empty: put the source files the interface came from there, unchanged')
        notes['kept'] = kept
        return problems
    if origin.get('translated'):
        mine, theirs = calls(body, binding), calls('\n'.join(sources))
        match = difflib.SequenceMatcher(None, mine, theirs, autojunk=False)
        kept, floor = sum(block.size for block in match.get_matching_blocks()) / max(1, len(mine)), FOLLOWED
        say(f"  a translation: {kept:.0%} of its {len(mine)} ImGui calls follow the original's order")
    else:
        published = {line.strip() for source in sources for line in source.splitlines()}
        kept, floor = sum(line in published for line in lines) / max(1, len(lines)), VERBATIM
        say(f"  {kept:.0%} of those lines are the original's, word for word")
    notes['kept'] = round(kept, 2)
    if kept < floor:
        problems.append(f"{kept:.0%} of the interface is the original's and {floor:.0%} is wanted: put its own lines back "
                        'where you rewrote them (PORT.md: you move it, you do not rewrite it)')
    return problems


def check(folder, say=print, notes=None):
    """The problems with FOLDER/app.py, none when it passes. Writes FOLDER/out.png. `notes` gets what kit.keep
    records beside a screen: its `size`, the `breaks` found, the `sticky` entries (changed and put back, they
    leave the screen drawing another way), and for a port how much of it was `kept`."""
    folder = Path(folder)
    if '"ported"' in ((folder / 'target.json').read_text() if (folder / 'target.json').exists() else ''):
        found = unsafe(folder / 'app.py')       # a port's code comes from outside: read it before running it
        if found:
            return found
    importable = bare(folder / 'app.py')
    with gauntlet.Host((800, 600)) as host:     # a context exists while the screen is imported
        return examine(folder, host, importable, say, {} if notes is None else notes)


def examine(folder, host, importable, say, notes):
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
    notes.update(size=[int(v) for v in app.SIZE], breaks={})
    target = json.loads((folder / 'target.json').read_text()) if (folder / 'target.json').exists() else {}
    technique = target.get('technique')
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
    if not same(*({k: v for k, v in state.items() if not k.startswith(KEPT)} for state in (app.STATE, start))):
        problems.append('draw() changed STATE without any input')
    start = copy.deepcopy(app.STATE)        # with what the screen measured for itself
    found = gauntlet.shapes()
    drawn = boxes(found, size)
    glyphs = sum(kind == 'glyph' for kind, *_ in drawn)
    if glyphs < GLYPHS:
        problems.append(f'only {glyphs} glyphs drawn: the screen is nearly empty')
    elif 'subject' in target and glyphs < RICH:
        problems.append(f'only {glyphs} glyphs drawn: a real screen of this kind shows more (at least {RICH})')
    gauntlet.picture(found, size, host.atlas, host.pictures).save(folder / 'out.png')
    rects = [box[1:] for box in drawn]
    if rects:
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
        say(f'  drew {glyphs} glyphs and {len(drawn) - glyphs} solid triangles, from {x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f} '
            f'in a {size[0]:.0f} x {size[1]:.0f} window')
        if x1 > size[0] + 1:
            problems.append('content runs past the right edge of the window')
    if target.get('items') and rects:
        score = overlap(rects, target, size)
        say(f'  overlap with the target layout {score:.2f} (coarse {CELL} px cells; text metrics differ, '
            f'so {GOOD} or more is a good match)')
        if score < POOR and technique not in ABRUPT:     # a rework may leave its original's layout behind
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
        try:        # the programs that run a screen put a value back and go on
            back = gauntlet.alike(host.settled(app.draw), base)
        except Exception:
            traceback.print_exc()
            problems.append(f'draw() raised after STATE[{key!r}] was {value!r} and was put back')
            host.fresh()
            host.settled(app.draw)
            continue
        if not back and key not in notes.setdefault('sticky', []):
            notes['sticky'].append(key)
            say(f'  STATE[{key!r}] leaves a mark: put back, the screen draws another way than it started '
                '(a scroll bar that stays, a pop up left open, something outside STATE)')
    try:
        if not gauntlet.alike(host.settled(app.draw), base):
            problems.append('once every STATE entry was changed and put back, the screen no longer draws as it started: '
                            'something outside STATE remembers a change')
    except Exception:
        traceback.print_exc()
        problems.append('draw() raised once every STATE entry was changed and put back')
    host.fresh()        # what follows starts from a clean context
    host.settled(app.draw)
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
    if ABRUPT.get(technique):
        named = getattr(app, 'BREAKS', ())
        named = (named,) if isinstance(named, str) else tuple(named)
        if not named:
            problems.append('app.py has no BREAKS: name the STATE numbers along which the layout changes abruptly')
        for key in named:
            if type(start.get(key)) not in (int, float) or not start[key]:
                problems.append(f'BREAKS names {key!r}, which is not a STATE number above zero')
                continue
            try:
                jumps, (low, high) = abrupt(app, host, key)
            except Exception:
                traceback.print_exc()
                problems.append(f'draw() raised while STATE[{key!r}] was swept from {LOW} to {HIGH} times its value')
                host.fresh()
                continue
            say(f'  STATE[{key!r}] from {low:g} to {high:g}: ' + (f'abrupt at {", ".join(f"{j:g}" for j in jumps[:8])}' if jumps else 'moves evenly'))
            if jumps:
                notes['breaks'][key] = jumps
            else:
                problems.append(f'BREAKS names {key!r}, but from {low:g} to {high:g} the layout only moves evenly: '
                                'nothing wraps, switches or stops there')
    if technique == 'feedback' and not any(key.startswith(KEPT) for key in start):
        problems.append(f'TASK.md asks for sizes kept for the next frame: STATE has no key starting with {KEPT!r}')
    if hasattr(app, 'FONTS') or hasattr(app, 'IMAGES'):
        error = unequipped(path, size)
        if error:
            problems.append('the screen must also draw on a host that loads no faces and no pictures (FONT and IMAGE '
                            f'stay empty: use FONT.get and IMAGE.get as API.md shows), and there it ends in {error[:120]}')
    if technique in SHOWN:
        what, least = SHOWN[technique]
        count = shown(app, host)[what]
        say(f'  {what} in the starting frame: {count}')
        if count < least:
            problems.append(f'TASK.md asks for {what}: the starting frame shows {count}, at least {least} are wanted')
    if technique == 'skin' and calls['draw-list calls']:
        problems.append('TASK.md asks for a look made with style values only: app.py still paints with the draw list')
    if technique in ('popups', 'menus') and not layers(app, host):
        problems.append('no layer is open as the screen starts: STATE is to start with one of its drop downs or menus open')
    if technique == 'overflow':
        taller, scrolled = scrolls(app, host)
        if not taller:
            problems.append('no child window holds more than fits: the content must be taller than its region as the screen starts')
        elif not scrolled:
            problems.append('nothing is scrolled: STATE is to start with the scroll position away from the top')
    if technique == 'ported':
        problems += ported(folder, text, target, say, notes)
    for need in NEEDS.get(technique, ()):
        options = need if isinstance(need, tuple) else (need,)
        if not any(option in text for option in options):
            problems.append(f'this screen is to be built the way TASK.md says, and app.py never uses {" or ".join(options)}')
    if technique == 'styled' and calls['dummy']:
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
