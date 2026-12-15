"""F2 source control, checked headless: edit the shared colour and the shared gap by each route and record what
the file says, what the live class says and which uses follow.

    cd ~/Desktop/meltygui-w1-f2
    HOME=$OUT/home PYOPENGL_PLATFORM=osmesa .venv/bin/python -B trials/f2/source/check.py direct $OUT/source
    HOME=$OUT/home PYOPENGL_PLATFORM=osmesa .venv/bin/python -B trials/f2/source/check.py helper $OUT/source

Routes: `live` assigns the class attribute (what a live control does), `tree` assigns through `source.tree`
(what `draw_any(source.tree)` does), `text` replaces the literal in `source.text` (what typing in the editor
does), `disk` rewrites the file from outside. Each edit is made on a private copy and then put back.
The headless host has no hotswap: where a route changes the file only, the live class is told by hand and
the report says so (`by hand`). Run the app itself (run.py) to see the host that hotswaps.
Levers: COLOR, GAP, EXTREME (the edits), ROUTES.
"""
import ctypes
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import glfw

glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_NULL)
assert glfw.init()
glfw.window_hint(glfw.CONTEXT_CREATION_API, glfw.OSMESA_CONTEXT_API)
from tests.gauntlet import gauntlet

imgui = gauntlet.imgui
sys.modules['conftest'] = gauntlet.load(ROOT / 'tests/conftest.py')
Host = gauntlet.load(ROOT / 'tests/editor_host.py').Host
import numpy as np

COLOR, GAP = (0.8, 0.25, 0.2), 24          # the edits
EXTREME = [-30, 400]                       # a gap that overlaps, and one that leaves the view
ROUTES = ('live', 'tree', 'text', 'disk')
VERTEX = [('pos', 'f4', 2), ('uv', 'f4', 2), ('col', 'u4')]


class Stage:
    def __init__(self, variant, out):
        self.folder = Path(out) / f'{variant}-{time.time_ns()}'
        self.folder.mkdir(parents=True)
        self.path = self.folder / f'control_{variant}.py'
        shutil.copy(Path(__file__).parent / self.path.name, self.path)
        spec = importlib.util.spec_from_file_location(f'f2_control_{variant}', self.path)
        self.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.module
        spec.loader.exec_module(self.module)
        self.host = Host(lambda: self.module.samples(0, 0))
        self.frames(4)

    def frames(self, count=3):
        for _ in range(count):
            self.host.frame()

    def node(self, function, index=0):
        definition = function.__gui_definition__[0]
        return [n for n, (_, _, f) in self.host.cache.records.items() if f is definition][index]

    def vertices(self, node):
        found = [np.frombuffer(ctypes.string_at(dl.vtx_buffer_data, dl.vtx_buffer_size * imgui.VERTEX_SIZE), dtype=VERTEX)
                 for dl in self.host.cache.captures[node].draw_lists if dl.vtx_buffer_size]
        return np.concatenate(found) if found else np.zeros(0, VERTEX)

    def seen(self):
        """The colour word each button's fill is drawn in, and each stack's three gaps and run count."""
        from meltygui.rust import draw_button
        out = {'buttons': {}}
        for index, label in enumerate(('One', 'Two', 'Three')):
            words, counts = np.unique(self.vertices(self.node(draw_button, index))['col'], return_counts=True)
            out['buttons'][label] = hex(int(words[counts.argmax()])) if len(words) else None
        for who in ('passed', 'reads'):
            boxes = [self.module.SEEN[who, label] for label in 'ABCD']
            out[who] = {'gaps': [round(boxes[i + 1][1] - boxes[i][3], 1) for i in range(3)], 'runs': self.module.SEEN[who, 'runs']}
        return out


def field(variant, name):
    """Where a field lives: (read from the class, write to the class, path in source.tree, the text before its literal)."""
    if variant == 'helper' and name == 'gap':
        return (lambda look: look.spacing['rows']['gap'],
                lambda look, v: setattr(look, 'spacing', {**look.spacing, 'rows': {**look.spacing['rows'], 'gap': v}}),
                ('spacing', 'rows', 'gap'), "'rows': {'gap': ")
    return (lambda look: getattr(look, name), lambda look, v: setattr(look, name, v), (name,), f'    {name} = ')


def literal(text, key):
    """The literal after `key` in the file's text, up to the end of the value."""
    start = text.index(key) + len(key)
    depth, end = 0, start
    while end < len(text):
        c = text[end]
        if c in '([{':
            depth += 1
        elif c in ')]}':
            if depth == 0:
                break
            depth -= 1
        elif c in ',\n#' and depth == 0:
            break
        end += 1
    return text[start:end].strip()


def edit(stage, variant, name, value, route):
    """One edit by one route. Returns what had to be done by hand for the live class to have it."""
    read, write, path, key = field(variant, name)
    look, source, helped = stage.module.Look, stage.module.source, []
    if route == 'live':
        write(look, value)
    elif route == 'tree':
        branch = source.tree
        for part in path[:-1]:
            branch = branch[part]
        branch[path[-1]] = value
    else:
        text = source.text if route == 'text' else stage.path.read_text()
        fresh = text.replace(key + literal(text, key), key + repr(value), 1)
        if route == 'text':
            source.text = fresh
        else:
            stage.path.write_text(fresh)
    # The file is written by the io thread: frames pass, as in an app, until it holds the value.
    deadline = time.monotonic() + 2.0
    while route != 'live' and time.monotonic() < deadline and literal(stage.path.read_text(), key) != repr(value):
        stage.frames(1)
        time.sleep(0.005)
    stage.frames(3)
    if read(look) != value:
        helped.append('live class told by hand: this host does not hotswap')
        write(look, value)
    stage.frames(4)
    return helped


def check():        # not `main`: a module with an `@os_window` names its entry in `__main__`
    variant, out = sys.argv[1], sys.argv[2]
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None      # e.g. gap:tree on a fresh copy
    stage = Stage(variant, out)
    found = {'variant': variant, 'file': str(stage.path), 'binding': imgui.core.__file__, 'cases': {}}
    start = stage.seen()
    for name, value in (('color', COLOR), ('gap', GAP)):
        read, write, path, key = field(variant, name)
        other = '    other = ' if name == 'color' else '    lone = '
        for route in ROUTES:
            if only and f'{name}:{route}' not in only:
                continue
            clock = time.monotonic()
            before, was = stage.seen(), read(stage.module.Look)
            helped = edit(stage, variant, name, value, route)
            after, text = stage.seen(), stage.path.read_text()
            case = {
                'tree path': list(path), 'file literal': literal(text, key), 'live value': read(stage.module.Look),
                'by hand': helped, 'independent literal': literal(text, other),
                'buttons before': before['buttons'], 'buttons after': after['buttons'],
                'passed gaps': [before['passed']['gaps'], after['passed']['gaps']],
                'passed ran': after['passed']['runs'] - before['passed']['runs'],
                'reads gaps': [before['reads']['gaps'], after['reads']['gaps']],
                'reads ran': after['reads']['runs'] - before['reads']['runs'],
            }
            if name == 'gap' and route == 'live':
                case['extremes'] = {}
                for extreme in EXTREME:      # past what fits, then back: the control must survive both
                    edit(stage, variant, name, extreme, route)
                    case['extremes'][str(extreme)] = stage.seen()['passed']['gaps']
            edit(stage, variant, name, was, route)      # reversal by the same route
            back = stage.seen()
            case['reversed'] = {'file literal': literal(stage.path.read_text(), key),
                                'buttons': back['buttons'] == start['buttons'],
                                'passed drawn as at the start': back['passed']['gaps'] == start['passed']['gaps']}
            case['seconds'] = round(time.monotonic() - clock, 2)
            found['cases'][f'{name} by {route}'] = case
            print(name, route, json.dumps(case), flush=True)
    Path(out, f'source-{variant}{"-" + "-".join(only).replace(":", "-") if only else ""}.json').write_text(json.dumps(found, indent=1))
    sys.stdout.flush()
    os._exit(0)     # the app module's runtime threads and exit hooks belong to a window this host never opened


if __name__ == '__main__':
    check()
