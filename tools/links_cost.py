"""What links cost, idle and drawing, against git HEAD: .venv/bin/python tools/links_cost.py

Needs a display (a reserved desktop): the views run in the hidden window of tests/editor_host.py. HEAD is
exported to a scratch folder in /tmp with this checkout's built extensions. Two processes of each build stay
up and take turns on one core, a block of frames at a time, in the order S C C S then C S S C, so drift cancels.
The difference between the two processes of ONE build is printed too: a smaller difference between builds is
noise. CPU wall time. The GPU's own time for the ribbons is outside it.

Levers: ROUNDS and BLOCK (frames a process times: ROUNDS * BLOCK), VIEWS, KEYS.
"""
import gc
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import repeat
from pathlib import Path
from statistics import median
from time import perf_counter, perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
ROUNDS, BLOCK, WARM = 12, 14, 2      # blocks a process, timed frames a block, untimed frames before them
VIEWS, KEYS = 512, 40
IDLE = 120                           # idle frames counted for body runs
QUIET = .15                          # seconds without a body run before a scene counts as settled
AWAY = -100., -100.
SIZE = 1000, 1100                    # the surface: every row of the dicts is in sight
PAINTS = ('plain', 'one dict', 'two dicts', 'two dicts, hovered', 'code')
FRAMES = ('same', 'same, keyed', 'new values', 'new values, keyed')


class Counted:
    """A draw list that counts the calls made on it."""
    def __init__(self, draw_list):
        self.draw_list, self.calls = draw_list, Counter()

    def __getattr__(self, name):
        method = getattr(self.draw_list, name)

        def call(*values, **arguments):
            self.calls[name] += 1
            return method(*values, **arguments)
        return call


class Bench:
    """The scenes of one build, in its own process."""
    def __init__(self, scratch):
        import conftest
        conftest._ensure_gl_context()
        import meltygui_imgui as imgui
        from editor_host import Host
        from meltygui.core.rendering.gui_any import draw_any
        from meltygui.core.rendering.gui_prototype import gui
        from meltygui.core.rendering.keyed import KeyPath
        from meltygui.editor import syntax
        from meltygui.model.source_model import Source
        from meltygui.view.common.editor_view import draw_editor
        try:
            from meltygui.core.rendering import gui_links
        except ImportError:
            gui_links = None
        self.imgui, self.links, self.io = imgui, gui_links, imgui.get_io()
        self.io.ini_file_name = None
        self.io.display_size = SIZE
        syntax.tools()

        @gui
        def cell(input_value: int):
            imgui.text('cell')
            return False, input_value

        @gui
        def grid(input_value: list, keys=()):
            for at, (key, value) in enumerate(zip(keys, input_value)):
                cell(value, key=key, left=at % 16 * 50., top=at // 16 * 20., width=50., height=20.)
            return False, input_value

        half, tall = SIZE[0] * .5, float(SIZE[1])
        data = {f'key {at}': at for at in range(KEYS)}

        @gui
        def one():
            draw_any(data, name='first', left=0., top=0., width=half, height=tall)

        @gui
        def two():
            draw_any(data, name='first', left=0., top=0., width=half, height=tall)
            draw_any(data, name='second', left=half, top=0., width=half, height=tall)

        path = Path(scratch) / 'sample.py'
        shutil.copy(ROOT / 'examples/gui_editor_sample.py', path)
        source = Source(path.read_text(), str(path))
        source.ask(now=True)
        source.land()

        @gui
        def code():
            draw_editor(source, name='text', left=0., top=0., width=half, height=tall)
            draw_any(source, name='tree', left=half, top=0., width=half, height=tall)

        place = dict(left=0., top=0., width=float(SIZE[0]), height=tall)
        plain, keyed = range(VIEWS), [KeyPath(f'row {at}', (at,)) for at in range(VIEWS)]
        self.scenes = {'plain': Host(grid, input_value=list(plain), keys=plain, name='plain', **place),
                       'one dict': Host(one, name='one', **place), 'two dicts': Host(two, name='two', **place),
                       'code': Host(code, name='code', **place),
                       'keyed': Host(grid, input_value=list(plain), keys=keyed, name='keyed', **place)}
        for host in [*self.scenes.values()] * 2:      # twice: a late answer of a worker thread is taken in too
            self.settle(host)

    def frame(self, host):
        host.frame(AWAY)
        host.cache.executor.end_frame()

    def settle(self, host):
        """Frames until no body ran for QUIET seconds: worker threads (the editor's reading) have answered."""
        start = last = perf_counter()
        while perf_counter() - last < QUIET:
            before = host.cache.executor.runs
            self.frame(host)
            if host.cache.executor.runs != before:
                last = perf_counter()
            assert last - start < 5., 'a scene never came to rest'

    def about(self):
        """What the scenes hold, and what an idle frame runs."""
        import glfw
        from OpenGL import GL
        import meltygui
        found = dict(package=str(Path(meltygui.__file__).parents[1]), gpu=GL.glGetString(GL.GL_RENDERER).decode(),
                     gl=GL.glGetString(GL.GL_VERSION).decode(), views={}, idle={}, asked={}, drawn={}, places={},
                     window={glfw.PLATFORM_WAYLAND: 'Wayland', glfw.PLATFORM_X11: 'X11'}.get(glfw.get_platform(), 'other'))
        for name, host in self.scenes.items():
            cache, asked = host.cache, []
            cache.request_frame = lambda: asked.append(True)
            before = cache.executor.runs
            for _ in range(IDLE):
                self.frame(host)
                if self.links:
                    self.paint(name, 1)
            found['views'][name] = len(cache.records)
            found['idle'][name], found['asked'][name] = cache.executor.runs - before, len(asked)
            cache.request_frame = None
            if self.links:
                found['places'][name] = len(cache.places)
                found['drawn'][name] = self.drawn(name)
        if self.links:
            found['drawn']['two dicts, hovered'] = self.drawn('two dicts, hovered')
        return found

    def pin(self, cpu):
        """Keep the thread that draws on one core: the cores of a machine are not equally fast."""
        os.sched_setaffinity(0, {cpu})

    def presenting(self, name):
        """The cache of a scene, with the pointer where its present finds it."""
        cache = self.scenes[name.partition(',')[0]].cache
        self.io.mouse_pos = AWAY
        if name.endswith('hovered'):
            left, top = cache.graph.origin(next(iter(cache.places)))
            self.io.mouse_pos = left + 5., top + 5.
        return cache

    def drawn(self, name):
        cache = self.presenting(name)
        with cache.capture_frame():
            counted = Counted(self.imgui.get_window_draw_list())
            self.links.paint(cache, counted, (0, 0))
        return counted.calls

    def paint(self, name, times):
        """Microseconds of one `gui_links.paint`, over `times` calls: more than one only where none draws."""
        cache, links = self.presenting(name), self.links
        with cache.capture_frame():
            draw_list = self.imgui.get_window_draw_list()
            start = perf_counter_ns()
            for _ in repeat(None, times):
                links.paint(cache, draw_list, (0, 0))
            return (perf_counter_ns() - start) / 1000 / times

    def paints(self, name):
        """A block of presents, each after a frame of its own."""
        host = self.scenes[name.partition(',')[0]]
        times = 200 if name == 'plain' else 1
        samples = []
        for _ in range(WARM + BLOCK):
            self.frame(host)
            samples.append(self.paint(name, times))
        return samples[WARM:]

    def frames(self, name):
        """A block of frames that declare all the views again: only the parent is dirty, or every value is new."""
        host = self.scenes['keyed' if name.endswith('keyed') else 'plain']
        cache, values = host.cache, host.arguments['input_value']
        root, fresh = next(iter(cache.root_ids)), name.startswith('new')
        samples = []
        for _ in range(WARM + BLOCK):
            if fresh:
                values[:] = [value + 1 for value in values]
            cache.invalidate_id(root)
            before = cache.executor.runs
            start = perf_counter_ns()
            host.frame(AWAY)
            samples.append((perf_counter_ns() - start) / 1000)
            cache.executor.end_frame()
            ran = cache.executor.runs - before
            assert ran == (VIEWS + 1 if fresh else 1), (name, ran)
        return samples[WARM:]


def serve(root, scratch):
    """A worker: one JSON request a line, one JSON answer a line."""
    answers = os.fdopen(os.dup(1), 'w', buffering=1)
    os.dup2(2, 1)                    # whatever a library prints is no answer
    sys.path[:] = [root, str(Path(root) / 'tests')] + [path for path in sys.path if path != str(ROOT / 'tools')]
    bench = Bench(scratch)
    answers.write(json.dumps(bench.about()) + '\n')
    for line in sys.stdin:
        kind, name = json.loads(line)
        gc.collect()
        answers.write(json.dumps(getattr(bench, kind)(name)) + '\n')


class Worker:
    def __init__(self, label, root, scratch):
        home = scratch / label
        home.mkdir()
        self.label, self.log = label, home / 'stderr.txt'
        env = os.environ | {'PYTHONHASHSEED': '0', 'MELTY_GLOBAL': str(home / 'melty-global.json')}
        env.pop('PYTHONPATH', None)
        for name in ('CACHE', 'CONFIG', 'DATA', 'STATE'):
            env[f'XDG_{name}_HOME'] = str(home / name.lower())
        with self.log.open('w') as log:
            self.process = subprocess.Popen([sys.executable, __file__, 'serve', str(root), str(home)], cwd=home, env=env,
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True)

    def answer(self):
        line = self.process.stdout.readline()
        if not line:
            sys.exit(f'{self.label} stopped:\n{self.log.read_text()[-3000:]}')
        return json.loads(line)

    def ask(self, kind, name):
        self.process.stdin.write(json.dumps((kind, name)) + '\n')
        self.process.stdin.flush()
        return self.answer()


def export(folder):
    """HEAD, with the files git ignores that this checkout's package was built with (the native extensions)."""
    folder.mkdir()
    archive = subprocess.run(['git', 'archive', 'HEAD'], cwd=ROOT, check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', str(folder)], input=archive, check=True)
    ignored = subprocess.run(['git', 'ls-files', '--others', '--ignored', '--exclude-standard', '-z', 'meltygui'],
                             cwd=ROOT, check=True, capture_output=True, text=True).stdout.split('\0')
    for path in ignored:
        if path and '__pycache__' not in path:
            shutil.copy(ROOT / path, folder / path)
    return folder


def busy():
    """The ticks each CPU has worked, by its number. Empty where the system does not tell (not Linux)."""
    try:
        lines = Path('/proc/stat').read_text().splitlines()
    except OSError:
        return {}
    ticks = {line.split()[0][3:]: [int(tick) for tick in line.split()[1:9]] for line in lines if line.startswith('cpu')}
    return {int(cpu): sum(found) - found[3] - found[4] for cpu, found in ticks.items() if cpu}


def calmest(before, after):
    """The CPU that, with the other thread of its core, did least between two readings of `busy`."""
    def load(cpu):
        shared = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list')
        threads = shared.read_text().replace('-', ',').split(',') if shared.exists() else [cpu]
        return sum(after[int(thread)] - before[int(thread)] for thread in threads)
    return min(sorted(before), key=load, default=None)


def apart(some, others):
    """How much longer the frames of `others` took: the median over the rounds, each compared within itself."""
    return median(median(b) - median(a) for a, b in zip(some, others))


def tail(samples):
    return sorted(samples)[int(.95 * (len(samples) - 1))]


def main():
    began = perf_counter()
    with tempfile.TemporaryDirectory(prefix='links-cost-', dir='/tmp') as scratch:
        scratch = Path(scratch)
        stock = export(scratch / 'stock')
        workers = [Worker('stock 1', stock, scratch), Worker('links 1', ROOT, scratch),
                   Worker('links 2', ROOT, scratch), Worker('stock 2', stock, scratch)]
        try:
            measure(workers, stock)
        finally:
            for worker in workers:
                worker.process.kill()
                worker.process.wait()
    print(f'{perf_counter() - began:.0f} s in all')


def measure(workers, stock):
    before = busy()
    about = {worker.label: worker.answer() for worker in workers}
    cpu = calmest(before, busy())
    if cpu is not None:
        for worker in workers:
            worker.ask('pin', cpu)
    for label, found in about.items():
        assert found['package'] == str(stock if label.startswith('stock') else ROOT), (label, found['package'])
    links = about['links 1']
    print(f'{links["gpu"]}, OpenGL {links["gl"]}, hidden {links["window"]} window. Medians in us, '
          f'{ROUNDS * BLOCK} frames in each of 2 processes a build, all on CPU {cpu}.')

    turns = workers, [workers[1], workers[0], workers[3], workers[2]]
    paints = {name: [] for name in PAINTS}
    frames = {(name, worker.label): [] for name in FRAMES for worker in workers}
    for at in range(ROUNDS):
        for worker in turns[at % 2]:
            if worker.label.startswith('links'):
                for name in PAINTS:
                    paints[name] += worker.ask('paints', name)
        for name in FRAMES:
            for worker in turns[at % 2]:
                frames[name, worker.label].append(worker.ask('frames', name))

    titles = {'plain': f'(1) {VIEWS} plain views', 'one dict': f'(2) one dict of {KEYS} keys',
              'two dicts': '(3) that dict twice', 'two dicts, hovered': '    the same, pointer on a row',
              'code': '(4) editor and tree of one source'}
    print(f'\n{"gui_links.paint":36} {"median":>8} {"p95":>8} {"places":>7}  drawn')
    for name in PAINTS:
        drawn = links['drawn'][name]
        print(f'{titles[name]:36} {median(paints[name]):8.2f} {tail(paints[name]):8.2f} '
              f'{links["places"][name.partition(",")[0]]:7}  '
              + (', '.join(f'{count} {call}' for call, count in drawn.items()) or 'nothing'))

    titles = {'same': '(5) unchanged, parent runs', 'same, keyed': '    the same, KeyPath keys',
              'new values': '    every value new',
              'new values, keyed': '    every value new, KeyPath keys'}
    print(f'\n{f"frame, {VIEWS} views declared again":36} {"stock":>8} {"links":>8} {"diff":>8} {"noise":>8} {"ns a view":>10}')
    for name in FRAMES:
        one = {worker.label: frames[name, worker.label] for worker in workers}
        both = {build: [a + b for a, b in zip(one[f'{build} 1'], one[f'{build} 2'])] for build in ('stock', 'links')}
        diff = apart(both['stock'], both['links'])
        noise = max(abs(apart(one[f'{build} 1'], one[f'{build} 2'])) for build in both)
        print(f'{titles[name]:36} {median(sum(both["stock"], [])):8.1f} {median(sum(both["links"], [])):8.1f} {diff:+8.1f} {noise:8.1f} '
              f'{diff * 1000 / VIEWS:+10.0f}' + ('  within noise' if abs(diff) <= noise else ''))
    print('diff: median over the rounds, each compared within itself. noise: the same between the two processes of one build')

    print(f'\n{f"{IDLE} idle frames":36} {"views":>8} {"runs":>14} {"frames asked":>14}   (stock / links)')
    for name in links['idle']:
        print(f'{name:36} {links["views"][name]:8} {about["stock 1"]["idle"][name]:6} / {links["idle"][name]:<5} '
              f'{about["stock 1"]["asked"][name]:6} / {links["asked"][name]:<5}')


if __name__ == '__main__':
    serve(*sys.argv[2:]) if sys.argv[1:2] == ['serve'] else main()
