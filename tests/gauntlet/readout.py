"""How the layout work does on the gauntlet, against what really happens.

    .venv/bin/python tests/gauntlet/readout.py recorder [name ...]
    .venv/bin/python tests/gauntlet/readout.py finder [name ...]
    .venv/bin/python tests/gauntlet/readout.py solver [name ...]
    .venv/bin/python tests/gauntlet/readout.py unknowns [name ...]
    .venv/bin/python tests/gauntlet/readout.py hosted [name ...]

recorder   Every sized item (dummy, button, invisible_button, begin_child) gets a seed on its width and
           height. Each seed's predicted movement is compared with a resubmission where that size
           really is one pixel larger.
finder     layout_basis.prepare traces draw(). Every input it finds that can be changed from outside
           (a module constant, a STATE number, a field) is changed for real, and the tape's replay of
           that input is compared with the resubmission.
solver     prepare(visual=True) records draw() with the screen's STATE as its argument. For a sample of
           painted rectangles and texts the inverse solver is asked for a gap, a size, and both axes at
           once. Each placement it returns is drawn for real and compared with what it predicted.
unknowns   The recorder's seeds again: the share of each screen the tape cannot tell (what the edge
           inspector draws dashed), the reasons it gives, and which ImGui constructs go with it.
hosted     Each screen as an embedded app (gui_module) in a styled view, with and without a relative
           margin: does the measured solver place it, the native rule, or nothing, and does the margin
           break the screen.

A value is right, unknown (the tape says it cannot tell) or wrong (it claims a value that is not what
happened). Wrong is the one that must stay at zero. The controls check explicit solver placement
and ordinary margin movement separately. Each takes seconds.
Every screen is measured apart from the others (a child process, or for hosted a worker that is started again),
so a screen that brings the process down costs only itself.
"""
import collections
import contextlib
import copy
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
from types import CodeType, FunctionType

sys.path.insert(0, str(Path(__file__).parent))
import gauntlet
from gauntlet import imgui

TOL = 2e-2          # pixels: records are single precision
SIZED = {'dummy': (0, 1), 'invisible_button': (1, 2), 'button': (1, 2), 'begin_child': (1, 2),
         'image': (1, 2), 'image_button': (1, 2)}      # where width and height are

# solver: what is asked of each sampled record, and how many records of each kind a screen is asked about.
REQUESTS = {'a gap below': {'bottom': 12}, 'taller': {'height': 12}, 'a gap to the right': {'right': 12}, 'wider': {'width': 12},
            'gaps below and right': {'bottom': 6, 'right': 10}, 'wider and taller': {'width': 10, 'height': 6}}
ASKED = {'fill': 10, 'text': 5}
ROOT = 'def gauntlet_root(state):\n    draw()\n'     # gives the solver the screen's own objects as an argument
# unknowns: what a screen is built from, by the call that shows it.
BUILT = {'columns': 'columns', 'tables': 'begin_table', 'wrapped text': 'text_wrapped', 'indents': 'indent',
         'text items': 'text', 'child windows': 'begin_child', 'same line': 'same_line',
         'painted rectangles': 'add_rect_filled', 'a placed cursor': 'set_cursor_screen_pos'}
# hosted: the margin tried (four pixels above and six below each item one level in), and frames until settled.
MARGIN = [0, (0, 4, 0, 6)]
LOOP = '\n\nimport glfw\nwhile True:\n    glfw.wait_events()\n    imgui.new_frame()\n    draw()\n'
HOSTED_FRAMES = 6
# The first list exercises explicit placement, the second ordinary hosted margins.
CONTROLS = {'solver': '''
import meltygui_imgui as imgui
TITLE = "control"
SIZE = (300, 400)
STATE = {"rows": [{"id": "a", "tall": 30, "gap": 8}, {"id": "b", "tall": 30, "gap": 8}, {"id": "c", "tall": 30, "gap": 8}]}

def card(row):
    x, y = imgui.get_cursor_screen_pos()
    imgui.invisible_button(row["id"], 140, row["tall"])
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x + 140, y + row["tall"], 0xff776644)
    draw.add_text(x + 6, y + 6, 0xffffffff, row["id"])
    imgui.dummy(0, row["gap"])

def draw():
    for row in STATE["rows"]:
        card(row)
''', 'hosted': '''
import meltygui_imgui as imgui
TITLE = "control"
SIZE = (240, 200)
STATE = {"rows": ["a", "b", "c", "d"]}

def draw():
    imgui.begin_child("list", 200, 160, False)
    for key in STATE["rows"]:
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        imgui.invisible_button(key, width, 28)
        imgui.get_window_draw_list().add_rect_filled(x, y, x + width, y + 24, 0xff335577)
    imgui.end_child()
'''}


class Seeds:
    """Wraps the sized ImGui calls for a block: `tape` seeds each positive size, `bump` really changes one."""

    def __init__(self):
        self.tape = self.bump = None
        self.count = itertools.count()

    def wrap(self, name, fn):
        def call(*args, **kw):
            if self.tape is None and self.bump is None:
                return fn(*args, **kw)
            i, args = next(self.count), list(args)
            for axis, slot, word in zip('wh', SIZED[name], ('width', 'height')):
                where, at = (args, slot) if slot < len(args) else (kw, word) if word in kw else (None, None)
                if where is None or type(where[at]) not in (int, float) or where[at] <= 0:
                    continue        # zero and negative select other sizing modes
                key = f'{name}{i}.{axis}'
                if self.bump and key in self.bump:
                    where[at] += self.bump[key]
                if self.tape is not None:
                    where[at] = self.tape.seed(key, where[at])
            return fn(*args, **kw)
        return call

    @contextlib.contextmanager
    def installed(self):
        real = {name: getattr(imgui, name) for name in SIZED}
        for name, fn in real.items():
            setattr(imgui, name, self.wrap(name, fn))
        try:
            yield self
        finally:
            for name, fn in real.items():
                setattr(imgui, name, fn)


def recorded(host, draw, seeds=None, tape=False, bump=None):
    """One submission inside a Recorder. Its sized items are seeded when `tape`, one is really bumped when `bump`."""
    from meltygui_imgui.layout import Recorder

    def inside(draw):
        with Recorder() as recorder:
            if seeds:
                seeds.count = itertools.count()
                seeds.tape, seeds.bump = (recorder if tape else None), bump
            try:
                draw()
            finally:
                if seeds:
                    seeds.tape = seeds.bump = None
        return recorder
    return host.frame(draw, inside)


def compare(predicted, actual, base):
    """Counts of right, unknown and wrong values, and how many really moved."""
    out = collections.Counter()
    for p, a, b in zip(predicted, actual, base):
        for x, y, z in zip(p.values, a.values, b):
            moved = abs(y - z) > TOL
            out['moved'] += moved
            if x is None:
                out['unknown'] += 1
                out['moved unknown'] += moved
            else:
                out['wrong' if abs(x - (y - z)) > TOL else 'right'] += 1
    return out


def recorder(app, host):
    with Seeds().installed() as seeds:
        start = host.settled(app.draw)
        base = recorded(host, app.draw)
        kinds, values = [r.kind for r in base.records], [r.values for r in base.records]
        tape = recorded(host, app.draw, seeds, tape=True)
        if [r.kind for r in tape.records] != kinds:
            return {'seeding changed what was drawn': 1}
        out = collections.Counter(seeds=len(tape._seeds), screens=1)
        for key in tape._seeds:
            for _ in range(2):      # ImGui's scroll bars follow the frame before
                recorded(host, app.draw, seeds, bump={key: 1})
            actual = recorded(host, app.draw, seeds, bump={key: 1})
            if not gauntlet.alike(host.settled(app.draw), start):     # the change left a mark: start clean again
                out['seeds that leave a mark'] += 1
                host.fresh()
                host.settled(app.draw)
            if [r.kind for r in actual.records] != kinds:
                out['drawn items changed'] += 1
                continue
            out += compare(tape.forward(**{key: 1}), actual.records, values)
        out['unknown with no reason given'] = int(bool(out['unknown']) and not tape.losses)
        return out


def outside(app, name, value):
    """(get, set) for an input that lives where it can be changed for real, else None."""
    if type(value) not in (int, float):
        return None
    key = re.fullmatch(r"STATE\[['\"](\w+)['\"]\]", name)
    if key and type(app.STATE.get(key.group(1))) in (int, float):
        return (lambda: app.STATE[key.group(1)]), (lambda v: app.STATE.__setitem__(key.group(1), v))
    if name.isidentifier() and type(getattr(app, name, None)) in (int, float):
        return (lambda: getattr(app, name)), (lambda v: setattr(app, name, v))
    if '.' in name and '[' not in name:
        head, attr = name.rsplit('.', 1)
        try:
            owner = eval(head, vars(app))
            setattr(owner, attr, getattr(owner, attr))
        except Exception:
            return None
        if type(getattr(owner, attr)) in (int, float):
            return (lambda: getattr(owner, attr)), (lambda v: setattr(owner, attr, v))
    return None


def finder(app, host):
    from meltygui.core.styling import layout_basis
    try:
        plan = layout_basis.prepare(app.draw)
    except Exception as e:
        return {f'rejected at prepare: {type(e).__name__}': 1}
    start = host.settled(app.draw)
    base = recorded(host, app.draw)
    kinds, values = [r.kind for r in base.records], [r.values for r in base.records]
    try:
        probe = host.frame(app.draw, lambda draw: plan())
    except Exception as e:
        return {f'draw raised under tracing: {type(e).__name__} in {traceback.extract_tb(e.__traceback__)[-1].name}': 1}
    traced = probe.tape.records
    if [r.kind for r in traced][:len(kinds)] != kinds or any(
            abs(x - y) > TOL for a, b in zip(traced, values) for x, y in zip(a.values, b)):
        return {'tracing changed what was drawn': 1}
    out = collections.Counter({'traced cleanly': 1, 'inputs': len(probe.inputs)})
    wrong = 0
    for name, value in probe.inputs.items():
        source = outside(app, name, value)
        if source is None or source[0]() != value:
            out['inputs not reachable from outside'] += 1
            continue
        get, put = source
        step = 1 if type(value) is int or abs(value) >= 4 else (0.25 * abs(value) or 0.1)
        put(value + step)
        try:
            host.settled(app.draw)
            actual = recorded(host, app.draw)
        except Exception:
            out['inputs whose real change breaks the screen'] += 1
            continue
        finally:
            put(value)
            with contextlib.suppress(Exception):
                if not gauntlet.alike(host.settled(app.draw), start):     # the change left a mark: start clean again
                    out['inputs that leave a mark'] += 1
                    host.fresh()
                    host.settled(app.draw)
        replay = probe.tape.at(**{name: value + step}).records
        known = any(v is not None for r in replay for v in r.values)
        if [r.kind for r in actual.records] != kinds:
            out['inputs that change the drawn items: ' + ('replay still claims values' if known else 'replay says unknown')] += 1
            continue
        got = collections.Counter()
        for a, r, b in zip(actual.records, replay, values):
            for x, y in zip(a.values, r.values):
                got['unknown' if y is None else 'right' if abs(x - y) <= TOL else 'wrong'] += 1
        wrong += bool(got['wrong'])
        out['inputs ' + ('wrong' if got['wrong'] else 'right' if not got['unknown'] else 'unknown')] += 1
    out['screens with a wrong replay'] = int(bool(wrong))
    return out


def viewed(size, call):
    """`call` inside a view's capture with its hierarchy on, as a styled view records: paint carries its visual leaf."""
    capture = imgui.DrawCapture('readout')
    try:
        capture.begin_view(size[0], size[1], 0, 0, b'panel')
        imgui.core._show_hierarchy(capture, True)
        try:
            return call()
        finally:
            capture.end_view(True)
    finally:
        capture.close()


def spread(items, count):
    """At most `count` of `items`, evenly over them."""
    step = max(1, len(items) / count)
    return [items[int(i * step)] for i in range(min(count, len(items)))]


def solver(app, host):
    from meltygui_imgui.layout import Recorder

    from meltygui.core.styling import layout_basis
    scope = vars(app)
    path = Path(tempfile.gettempdir()) / 'gauntlet_root.py'      # the tracer reads a function's source from its file
    path.write_text(ROOT)
    code = next(c for c in compile(ROOT, str(path), 'exec').co_consts if isinstance(c, CodeType))
    root = FunctionType(code, scope)
    helpers = {f for f in scope.values() if type(f) is FunctionType and f.__globals__ is scope}
    try:
        plan = layout_basis.prepare(root, visual=True, helpers=helpers)
    except Exception as e:
        return {f'rejected at prepare: {type(e).__name__}: {str(e)[:44]}': 1}

    def frames(call, count=gauntlet.SETTLE):
        for _ in range(count):
            got = host.frame(app.draw, lambda draw: viewed(app.SIZE, call))
        return got

    def plain():
        with Recorder() as tape:
            root(app.STATE)
        return tape.records

    start = copy.deepcopy(app.STATE)
    base = frames(plain)
    try:
        probe = frames(lambda: plan(app.STATE), 1)
    except Exception as e:
        return {f'draw raised under tracing: {type(e).__name__}': 1}
    records = probe.tape.records[:-1]       # the recording adds a closing cursor read
    if [r.kind for r in records] != [r.kind for r in base] or any(
            abs(x - y) > TOL for a, b in zip(records, base) for x, y in zip(a.values, b.values)):
        return {'tracing changed what was drawn': 1}
    out = collections.Counter({'traced cleanly': 1, 'screens with a measurement to adjust': int(bool(probe.visual.uses))})
    if not probe.visual.uses:
        return out
    solved = wrong = 0
    for kind, count in ASKED.items():
        for target in spread([i for i, r in enumerate(records) if r.kind == kind], count):
            for label, request in REQUESTS.items():
                out['requests'] += 1
                try:
                    move = probe.solve(target, **request)
                except Exception as e:
                    out[f'solve raised: {type(e).__name__}'] += 1
                    continue
                if not move or not move.adjustments:
                    out['requests with no verified solution'] += 1
                    continue
                solved += 1
                out[f'solved: {label}'] += 1

                def place(move=move):
                    with Recorder() as tape:
                        plan.place(move, app.STATE)
                    return tape.records
                try:
                    actual = frames(place)
                except Exception as e:
                    verdict = f'placed WRONG: placing raised {type(e).__name__}'
                else:
                    if [r.kind for r in actual] != [r.kind for r in move.records]:
                        verdict = 'placed WRONG: other items were drawn'
                    elif any(y is None or abs(x - y) > TOL for a, b in zip(actual, move.records) for x, y in zip(a.values, b.values)):
                        verdict = 'placed WRONG: positions differ from the prediction'
                    else:
                        verdict = 'placed as predicted'
                out[verdict] += 1
                wrong += verdict != 'placed as predicted'
                frames(plain)
    out['screens with a solved request'] = int(bool(solved))
    out['screens with a wrong placement'] = int(bool(wrong))
    out['STATE changed'] = int(app.STATE != start)
    return out


def unknowns(app, host):
    with Seeds().installed() as seeds:
        host.settled(app.draw)
        tape = recorded(host, app.draw, seeds, tape=True)
    if not tape._seeds:
        return {'screens with no sized item to seed': 1}
    out = collections.Counter(screens=1)
    for key in tape._seeds:
        for record in tape.forward(**{key: 1}):
            out['readings'] += len(record.values)
            out['readings unknown'] += sum(v is None for v in record.values)
    for loss in tape.losses:
        out[f'lost: {loss[-1] if isinstance(loss, (tuple, list)) else loss}'] += 1
    out['screens fully known'] = int(not out['readings unknown'])
    out['screens over nine tenths unknown'] = int(out['readings unknown'] > .9 * out['readings'])
    out['screens with unknowns and no reason given'] = int(bool(out['readings unknown']) and not tape.losses)
    used = set().union(*(f.__code__.co_names for f in vars(app).values()
                         if type(f) is FunctionType and f.__globals__ is vars(app)))
    for label, call in BUILT.items():       # hidden keys, summed for `built`
        if call in used:
            out.update({f'_screens {label}': 1, f'_readings {label}': out['readings'], f'_unknown {label}': out['readings unknown']})
    return out


def built(total):
    """`unknowns`: the unknown share of the screens that use a construct, against the screens that do not."""
    rows = []
    for label in BUILT:
        screens, cells, lost = (total[f'_{what} {label}'] for what in ('screens', 'readings', 'unknown'))
        rest = total['readings'] - cells
        if cells and rest:
            rows.append(((lost / cells) - (total['readings unknown'] - lost) / rest, label, screens, lost / cells,
                         (total['readings unknown'] - lost) / rest))
    print('\nUNKNOWN SHARE BY WHAT A SCREEN IS BUILT FROM')
    for _, label, screens, with_, without in sorted(rows, reverse=True):
        print(f'  {label:20} {screens:3} screens  {with_:4.0%} unknown, the other screens {without:4.0%}')


@contextlib.contextmanager
def counted_children():
    """gui_module loses count of a child opened as `with imgui.begin_child(...)`: the binding's own exit ends it past
    the shim, and the host then ends it again (an ImGui assertion). Route the exit through the shim while a screen is
    measured. Remove once hosting handles the with form."""
    from meltygui.core.rendering import gui_module as hosting
    begin = hosting.Imgui.begin_child

    class Opened:
        def __init__(self, shim, visible):
            self.shim, self.visible = shim, visible

        def __bool__(self):
            return bool(self.visible)

        def __enter__(self):
            return self.visible

        def __exit__(self, *exc):
            self.shim.end_child()

        def __getattr__(self, name):
            return getattr(self.visible, name)

    hosting.Imgui.begin_child = lambda self, *args, **kwargs: Opened(self, begin(self, *args, **kwargs))
    try:
        yield
    finally:
        hosting.Imgui.begin_child = begin


def leaves(value, path='STATE'):
    """Every plain value of a STATE with where it is and its type: a tracked number left behind shows as a new type.
    What a screen measures for its own next frame (keys starting `measured`) is its to change."""
    if isinstance(value, dict):
        return [x for key, item in value.items() if not str(key).startswith('measured')
                for x in leaves(item, f'{path}.{key}')]
    if isinstance(value, (list, tuple)):
        return [x for i, item in enumerate(value) for x in leaves(item, f'{path}[{i}]')]
    return [(path, type(value).__name__, value)]


def hosted(name, source=None):
    """Needs the test host (tests/editor_host.py) and its window: run it alone, not inside a gauntlet Host."""
    import ctypes
    import hashlib
    tests = str(Path(__file__).parents[1])
    if tests not in sys.path:
        sys.path.insert(0, tests)
    from editor_host import Host

    from meltygui import gui_module, style
    from meltygui.core.styling import relative_style
    if source is None:
        source, size = (gauntlet.SCREENS / f'{name}.py').read_text(), gauntlet.target(name)['size']
    else:
        size = tuple(map(int, re.search(r'SIZE = \((\d+), (\d+)\)', source).groups()))
    folder = Path(tempfile.mkdtemp(prefix='gauntlet-hosted-'))
    saved = relative_style.STYLES.copy()

    def run(margin):
        path = folder / f'{name}_{"margin" if margin else "plain"}.py'
        path.write_text(source + LOOP)
        guest = gui_module(path, background=False, live=False)

        def app():
            if margin is None:
                return guest(name='guest', left=0, top=0, width=size[0], height=size[1])
            with style(margin=margin):
                return guest(name='guest', left=0, top=0, width=size[0], height=size[1])

        host = Host(app)
        try:
            node, = [n for n, (_, _, fn) in host.cache.records.items() if fn is guest.__gui_definition__[0]]
            capture, module = host.cache.captures[node], next(iter(host.cache.bindings.values())).state.app
            frames, state = [], None
            for n in range(HOSTED_FRAMES):
                if n:
                    host.cache.graph.invalidate_node(node)
                    host.frame()
                if module.error:
                    return {'error': str(module.error).strip().splitlines()[-1][:90]}
                state = state or leaves(module.namespace.get('STATE'))
                frames.append(hashlib.md5(b''.join(
                    ctypes.string_at(lst.vtx_buffer_data, lst.vtx_buffer_size * imgui.VERTEX_SIZE)
                    for lst in capture.draw_lists if lst.vtx_buffer_size)).hexdigest())
            placed = getattr(getattr(capture, 'layout', None), 'applied', None)
            return {'error': None, 'frames': frames, 'settled': frames[-1] == frames[-2], 'placed': placed is not None,
                    'kept': leaves(module.namespace.get('STATE')) == state}
        finally:
            host.close()
            relative_style.STYLES.clear()
            relative_style.STYLES.update(saved)
            relative_style.EDITS[0] += 1

    with counted_children():
        plain = run(None)
        if plain['error']:
            return {f'does not host: {plain["error"]}': 1}
        styled = run(MARGIN)
    out = collections.Counter(hosted=1)
    if styled['error']:
        out[f'the margin breaks it: {styled["error"]}'] += 1
        return out
    out['settled'] = int(plain['settled'] and styled['settled'])
    out['kept'] = int(plain['kept'] and styled['kept'])
    out['never settles under the margin'] = int(plain['settled'] and not styled['settled'])
    out['STATE changed under the margin'] = int(not styled['kept'])
    moved = styled['frames'][-1] != plain['frames'][-1]
    out['placed by the measured solver' if styled['placed'] else 'moved by the native rule' if moved else 'unchanged by the margin'] += 1
    return out


MODES = {'recorder': recorder, 'finder': finder, 'solver': solver, 'unknowns': unknowns, 'hosted': hosted}


def measured(mode, name, source=None):
    """One screen's counts. `source` is a control's text; a screen is read from screens/."""
    try:
        if mode == 'hosted':
            return hosted(name, source)
        if source is None:
            app = gauntlet.load(name)
        else:
            path = Path(tempfile.gettempdir()) / f'gauntlet_{name}.py'
            path.write_text(source)
            app = gauntlet.load(path)
        with gauntlet.Host(app.SIZE) as host:
            return MODES[mode](app, host)
    except Exception as e:
        return {f'readout failed: {type(e).__name__}: {str(e)[:60]}': 1}


def apart(mode, name):
    """One screen's counts from a child process. A tracked number that reaches arithmetic the tape lacks raises inside
    an open child window or style push, ImGui asserts while unwinding, and the next screen then takes the process
    down: this way such a screen costs only itself."""
    read, write = os.pipe()
    child = os.fork()
    if child == 0:
        try:
            os.write(write, json.dumps(dict(measured(mode, name))).encode())
        finally:
            os._exit(0)
    os.close(write)
    with os.fdopen(read, 'rb') as pipe:
        data = pipe.read()
    status = os.waitpid(child, 0)[1]
    if os.WIFSIGNALED(status) or not data:
        return {f'readout crashed: signal {os.WTERMSIG(status)}' if os.WIFSIGNALED(status) else 'readout crashed': 1}
    return json.loads(data)


RESULT = 'gauntlet result '     # a worker's line for one screen


def worked(mode, names):
    """(name, counts) for each screen from a worker: another Python that measures them in turn and is started again
    after a screen that took it down. For a readout that must not fork (hosting holds a window)."""
    left = list(names)
    while left:
        worker = subprocess.Popen([sys.executable, __file__, mode, '--worker', *left], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, close_fds=False)
        for line in worker.stdout:
            if line.startswith(RESULT) and left:
                yield left.pop(0), json.loads(line[len(RESULT):])
        if worker.wait() and left:      # it died on the screen it had reached
            yield left.pop(0), {f'readout crashed: exit {worker.returncode}': 1}
        elif left:
            yield left.pop(0), {'readout gave no result': 1}


def shown(found):
    return ', '.join(f'{k} {v}' for k, v in found.items() if v and not k.startswith('_'))


def main(mode, picked):
    total = collections.Counter()
    if mode in CONTROLS:
        print(f'{"control":34}', shown(measured(mode, 'control', CONTROLS[mode])), '\n')
    names = picked or gauntlet.names()
    for name, found in worked(mode, names) if mode == 'hosted' else ((name, apart(mode, name)) for name in names):
        print(f'{name[:34]:34}', shown(found))
        total.update(found)
    print('\nTOTAL')
    for key, count in total.most_common():
        if not key.startswith('_'):
            print(f'  {count:8}  {key}')
    if mode == 'unknowns':
        built(total)


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in MODES:
        sys.exit(__doc__)
    if sys.argv[1] != 'hosted':     # hosting brings its own context and window
        imgui.create_context()      # a screen may read the style while it is imported
        imgui.get_io().ini_file_name = None
    if sys.argv[2:3] == ['--worker']:
        for name in sys.argv[3:]:
            print(RESULT + json.dumps(dict(measured(sys.argv[1], name))), flush=True)
    else:
        main(sys.argv[1], sys.argv[2:])
