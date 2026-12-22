"""What shared rows cost (examples/aligned_rows.py): per version, per frame, in space, and one very tall empty run.

    .venv/bin/python tests/benchmark_aligned_rows.py [--no-gl]

Needs a display for the last two tables (a hidden GL window): run it on a reserved desktop, or pass `--no-gl`.
The example's own functions are measured, so run it again after changing them. Levers: `SIZES` (document lines),
`LIMIT` (seconds one diff may take before it is reported as over), `TALL` (spacers tried above one line).
"""
import argparse
import gc
import random
import signal
import statistics
import sys
import time
from bisect import bisect_right
from contextlib import contextmanager
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'examples')]
import conftest  # noqa: E402  (creates the ImGui context)
import meltygui  # noqa: E402
from meltygui import columns as panes_of, gui  # noqa: E402
from meltygui.editor.document import Document  # noqa: E402
from meltygui.editor.rows import Rows, Spaced  # noqa: E402
from meltygui.model.source_model import Source  # noqa: E402

SIZES = 2_000, 20_000, 200_000
LIMIT = 4.
TALL = 0, 400, 500, 1_000, 50_000, 500_000
SCREEN = 40         # rows in the viewport
LH = 16.           # the editor's row height under the test font, checked where rows are drawn


@contextmanager
def no_window():
    """Import an example without its `@os_window` root: declaring one opens it when this script ends."""
    kept = meltygui.os_window
    meltygui.os_window = lambda **options: lambda view: view
    try:
        yield
    finally:
        meltygui.os_window = kept


with no_window():
    import aligned_rows as shared
    import revision_ribbons as original
from scroll_sample import revisions  # noqa: E402


# --- documents ---------------------------------------------------------------
def unit(n):
    return [f'def step_{n}(signal, gain={n % 7}):', f'    scaled_{n} = signal * gain + {n}', '    if signal is None:',
            '        return x', f'    total = scaled_{n} + offset[{n % 97}]', '    for item in items:',
            f'        total += item * {n % 13}', '    return x', '', '']


def pair(lines, seed=7):
    """(before, after) line lists: about 1 % of the lines touched in scattered runs, and one inserted quarter."""
    old = [line for n in range(lines // 10) for line in unit(n)]
    return old, edited(old, seed)


def edited(old, seed=7):
    chance, lines = random.Random(seed), len(old)
    new, at, fresh = [], 0, lines
    while at < len(old):
        if chance.random() < .004:
            kind, run = chance.choice(('insert', 'delete', 'replace')), chance.randint(1, 4)
            if kind != 'delete':
                new += [f'    patched_{fresh + k} = {k}' for k in range(run)]
                fresh += run
            at += run * (kind != 'insert')
        else:
            new.append(old[at])
            at += 1
    middle = len(new) * 2 // 5 // 10 * 10
    new[middle:middle] = [line for n in range(lines, lines + lines // 40) for line in unit(n)]
    return new


def project(lines):
    """The first `lines` lines of this package's own files, one after the other, or all there are: real repetition."""
    found = []
    for path in sorted((ROOT / 'meltygui').rglob('*.py')):
        found += path.read_text(errors='replace').split('\n')
        if len(found) >= lines:
            break
    return found[:lines]


def text(lines):
    return '\n'.join(lines) + '\n'


def side(source, rows=None):
    """What the example reads of an editor session, without a view."""
    doc = Document(source=source)
    return SimpleNamespace(doc=doc, source=source, rows=rows or Spaced(Rows(doc.lines, [], True, [])), lh=LH, gutter=40.,
                           pane=SimpleNamespace(scroll_offset=(0., 0.)))


# --- timing ------------------------------------------------------------------
class Over(Exception):
    pass


def timed(call, limit=LIMIT):
    """(result, milliseconds), or (None, None) when it takes longer than `limit` seconds."""
    def stop(*_):
        raise Over
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, limit)
    start = time.perf_counter()
    try:
        return call(), (time.perf_counter() - start) * 1000
    except Over:
        return None, None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def best(call, times=3):
    return min(timed(call)[1] for _ in range(times))


def each(call, arguments):
    """Nanoseconds per call over `arguments`, the loop included."""
    start = time.perf_counter()
    for argument in arguments:
        call(argument)
    return (time.perf_counter() - start) / len(arguments) * 1e9


def show(title, names, rows):
    print(f'\n{title}')
    wide = max(len(row[0]) for row in rows)
    print(' ' * wide + ''.join(f'{name:>18}' for name in names))
    for label, *cells in rows:
        print(f'{label:{wide}}' + ''.join(f'{cell if isinstance(cell, str) else "over" if cell is None else f"{cell:,.3f}":>18}'
                                          for cell in cells))


# --- A. per version ----------------------------------------------------------
def codes(a, b, autojunk=True):
    return SequenceMatcher(None, a, b, autojunk).get_opcodes()


def trimmed(a, b, autojunk=True):
    """The diff of what is left between the common first and last lines."""
    head, most = 0, min(len(a), len(b))
    while head < most and a[head] == b[head]:
        head += 1
    tail = 0
    while tail < most - head and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    return codes(a[head:len(a) - tail], b[head:len(b) - tail], autojunk)


def rough(a, b):
    """The changed runs from the lines that occur once in each text, in order: enough to have the right number."""
    once = [{line: at for at, line in enumerate(lines)} for lines in (a, b)]
    count = [{}, {}]
    for held, lines in zip(count, (a, b)):
        for line in lines:
            held[line] = held.get(line, 0) + 1
    runs, i, p = [], 0, 0
    for at, line in enumerate(a):
        if at < i or count[0][line] > 1 or count[1].get(line) != 1 or once[1][line] < p:
            continue
        # From this anchor back to the last run, then on as far as both agree.
        j, q = at, once[1][line]
        while j > i and q > p and a[j - 1] == b[q - 1]:
            j, q = j - 1, q - 1
        if j > i or q > p:
            runs.append(('replace' if j > i and q > p else 'delete' if j > i else 'insert', i, j, p, q))
        i, p = at, once[1][line]
        while i < len(a) and p < len(b) and a[i] == b[p]:
            i, p = i + 1, p + 1
    if i < len(a) or p < len(b):
        runs.append(('replace', i, len(a), p, len(b)))
    return runs


def columns(found):
    return found, tuple(zip(*found)) or ((),) * 5


def folds(ed):
    """The caller's ranges that collapse the body of every function."""
    lines = ed.doc.rows(0, ed.doc.lines)
    heads = [at for at, line in enumerate(lines) if line.startswith('def ')]
    return [(at, at + 7) for at in heads if at + 7 < len(lines)]


def version(size):
    """One size's per-version times, and what the other tables need of it."""
    old, new = pair(size)
    (a, b), built = timed(lambda: tuple(Source(text(lines), name) for lines, name in ((old, 'a.py'), (new, 'b.py'))))
    a, b = side(a), side(b)
    read = best(lambda: (a.doc.rows(0, a.doc.lines), b.doc.rows(0, b.doc.lines)))
    x, y = a.doc.rows(0, a.doc.lines), b.doc.rows(0, b.doc.lines)
    _, full = timed(lambda: codes(x, y))
    _, exact = timed(lambda: codes(x, y, False))
    typed = [*x]
    typed[len(typed) // 2] += '  # typed'
    _, one = timed(lambda: codes(x, typed))
    _, one_exact = timed(lambda: codes(x, typed, False))
    _, cut = timed(lambda: trimmed(x, typed))
    own = project(size)
    _, real = timed(lambda: codes(own, edited(own)))
    # The example's own diff, whatever it is by now, then its levelling. Over the limit, the levelling
    # and the frames are measured with a diff that is only close: `rough`.
    found, asked = timed(lambda: shared.changes(a.doc, a.doc.version, b.doc, b.doc.version))
    if found is None:
        found = columns(rough(x, y))
    texts = (a.rows.text, b.rows.text)
    pairs = shared.anchors(a, b, *found)
    level = best(lambda: shared.level(texts, shared.anchors(a, b, *found)))
    spacers = shared.level(texts, pairs)
    space = best(lambda: [ed.rows.space(each) for ed, each in zip((a, b), spacers)])
    for ed in (a, b):
        ed.rows.gaps(folds(ed))
    folded = best(lambda: shared.level(texts, shared.anchors(a, b, *found)), 1)
    closed = len(a.rows.closed(1)) + len(b.rows.closed(1))
    for ed in (a, b):
        ed.rows.gaps([])
    cells = (f'{a.doc.lines:,}/{b.doc.lines:,}', f'{len(found[0]):,}', built, read, full, exact, f'{len(own):,}', real, one, one_exact, cut,
             asked, level, space, f'{closed:,}', folded)
    return cells, SimpleNamespace(size=size, a=a, b=b, found=found, spacers=spacers)


VERSION = ('lines', 'changes found', 'Source() both', 'read all lines, both', 'opcodes, autojunk', 'opcodes, exact', 'project code, lines', 'project code: opcodes, autojunk',
           'one line typed: opcodes, autojunk', 'one line typed: opcodes, exact', 'one line typed: opcodes, trimmed',
           'example: changes()', 'example: anchors() + level()', 'example: Spaced.space(), both', 'folds closed, both',
           'example: anchors() + level(), folded')


# --- B. per frame ------------------------------------------------------------
class Ink:
    """A draw list that draws nothing and counts the quads: one per change."""
    quads = 0

    def push_clip_rect(self, *_): pass
    pop_clip_rect = add_rect_filled = add_text = push_clip_rect

    def add_quad_filled(self, *_):
        self.quads += 1


def frames(case, count=60):
    """[(label, value)]: map lookups in ns, then the two ribbon passes in ms at `count` places down the document."""
    a, b = case.a, case.b
    chance = random.Random(3)
    lines = [chance.randrange(a.doc.lines) for _ in range(20_000)]
    rows = [chance.randrange(a.rows.count) for _ in range(20_000)]
    cells = []
    for name, given in (('row', lines), ('line', rows), ('before', lines)):
        cells += [each(getattr(a.rows.text, name), given), each(getattr(a.rows, name), given)]
    ink = Ink()
    quiet = SimpleNamespace(get_window_draw_list=lambda: ink, calc_text_size=lambda text: SimpleNamespace(x=60., y=12.))
    tall = SCREEN * LH
    rects = {1: (0., 0., 500., tall), 2: (542., 0., 500., tall)}
    cache = SimpleNamespace(origin=(0., 0.), window_rect=rects.get, editors={1: a, 2: b})
    kept = shared.imgui, original.imgui, original.changes, shared.changes
    shared.imgui = original.imgui = quiet
    # The prototype keeps the equal runs too, and skips them in its loop.
    whole = codes_of(case)
    original.changes, shared.changes = lambda *_: whole, lambda *_: case.found
    try:
        sight, every, drawn = [], [], []
        for step in range(count):
            top = (a.rows.count - SCREEN) * step // (count - 1) * LH
            a.pane.scroll_offset = b.pane.scroll_offset = (0., top)
            ink.quads = 0
            sight.append(timed(lambda: shared.ribbons(cache, ((1, a), (2, b)), ('Before', 'After')))[1])
            drawn.append(ink.quads)
        plain = [ed.rows for ed in (a, b)]
        a.rows, b.rows = a.rows.text, b.rows.text       # the prototype has natural spacing
        for step in range(max(count * 2_000 // case.size, 5)):
            every.append(timed(lambda: original.ribbons(cache, a.source, b.source))[1])
        a.rows, b.rows = plain
    finally:
        shared.imgui, original.imgui, original.changes, shared.changes = kept
    return (*cells, f'{statistics.mean(drawn):.1f} / {max(drawn)}', statistics.median(sight), max(sight),
            statistics.median(every))


def codes_of(case):
    """Every run of the example's diff, the equal ones between its changes included."""
    runs, i, p = [], 0, 0
    for change in case.found[0]:
        if change[1] > i or change[3] > p:
            runs.append(('equal', i, change[1], p, change[3]))
        runs.append(change)
        i, p = change[2], change[4]
    if i < case.a.doc.lines:
        runs.append(('equal', i, case.a.doc.lines, p, case.b.doc.lines))
    return runs


FRAME = ('Rows.row, ns', 'Spaced.row, ns', 'Rows.line, ns', 'Spaced.line, ns', 'Rows.before, ns', 'Spaced.before, ns',
         'changes in sight, mean / most', 'ribbons() in sight, ms', 'ribbons() in sight, worst ms',
         'prototype ribbons(), every change, ms')


# --- C. space ----------------------------------------------------------------
def blank(rows, spacers, total):
    """The share of scroll positions, one per row, at which a pane shows empty rows only."""
    tops = max(total - SCREEN, 0) + 1
    ends = [row + through for row, through in zip(rows.at, rows.sums)]
    hidden = sum(max(min(end, tops + SCREEN - 1) - (end - count) - SCREEN + 1, 0) for end, (_, count) in zip(ends, spacers))
    return hidden / tops


def cost(case):
    a, b = case.a, case.b
    total, natural = a.rows.count, max(a.doc.lines, b.doc.lines)
    assert total == b.rows.count, 'levelled sides are as long as each other'
    empty = [sum(count for _, count in spacers) for spacers in case.spacers]
    most = max((count for spacers in case.spacers for _, count in spacers), default=0)
    share = [blank(ed.rows, spacers, total) for ed, spacers in zip((a, b), case.spacers)]
    return (f'{a.doc.lines:,} / {b.doc.lines:,}', f'{natural:,}', f'{total:,}', f'{total / natural - 1:+.1%}',
            f'{empty[0]:,} / {empty[1]:,}', f'{most:,}', f'{most / SCREEN:,.1f}', f'{share[0]:.1%} / {share[1]:.1%}')


SPACE = ('lines, before / after', 'natural scroll, rows', 'shared rows', 'longer than natural', 'empty rows, before / after',
         'largest empty run, rows', 'largest empty run, screens', 'scroll with a pane all empty')


def sample():
    old, new = revisions()
    a, b = side(Source(old, 'a.py')), side(Source(new, 'b.py'))
    found = shared.changes(a.doc, a.doc.version, b.doc, b.doc.version)
    spacers = shared.level((a.rows.text, b.rows.text), shared.anchors(a, b, *found))
    for ed, given in zip((a, b), spacers):
        ed.rows.space(given)
    return SimpleNamespace(size=a.doc.lines, a=a, b=b, found=found, spacers=spacers)


# --- E. quality ---------------------------------------------------------------
def quality():
    """Texts whose lines all repeat: autojunk drops them as anchors, so one edit changes everything after it."""
    table = [f'    ({n % 5}, {n % 3}),' for n in range(300)]
    calls = [line for n in range(100) for line in ('    stack.push(value)', '    if stack.full():', '        stack.drain()')]
    cells = []
    for lines in (table, calls):
        for new in (lines[:150] + ['    odd()'] + lines[150:], lines[:150] + ['    odd()'] + lines[151:]):
            for autojunk in (True, False):
                changed = [code for code in codes(lines, new, autojunk) if code[0] != 'equal']
                cells.append(f'{sum(j - i for _, i, j, _, _ in changed)} / {sum(q - p for _, _, _, p, q in changed)}')
    return [(name, *cells[at:at + 4]) for at, name in ((0, '300 rows of a table'), (4, '100 times the same three calls'))]


# --- D. real frames ----------------------------------------------------------
def screen(view, width=1120, height=int(SCREEN * LH)):
    """An `editor_host.Host` that also does what a real surface does after the bodies: the retained packets are
    presented and drawn to the hidden window. `frame` returns the milliseconds of input, bodies, composition and GL."""
    import glfw
    import meltygui_imgui as imgui
    from editor_host import Host
    from meltygui.core.rendering.gui_window_prototype import _window
    from meltygui.view.common import error_view
    from OpenGL import GL as gl
    window, renderer = conftest._ensure_gl_context()
    glfw.set_window_size(window, width, height)
    imgui.get_io().display_size = width, height

    class Screen(Host):
        errors = []

        def frame(self, position=None, wheel=0., keys=(), text='', down=False):
            io, cache = self.io, self.cache
            io.delta_time = 1 / 60
            if position is not None:
                io.mouse_pos = position
            io.mouse_wheel, io.mouse_down[0] = wheel, down
            start = time.perf_counter()
            for item in keys:
                cache.imgui_input.key(*item)
            for char in text:
                cache.imgui_input.character(ord(char))
            token = _window.set(self.window)
            self.window.native.begin_frame(scope=('test', 'editor'), width=io.display_size[0], cache=cache)
            try:
                with cache.capture_frame():
                    if not cache.process_host_input():
                        cache.flush()
                    with cache.frame():
                        view(cache)
                    cache.flush()
                    cache.present((0., 0.))
            finally:
                self.window.native.end_frame()
                _window.reset(token)
            gl.glViewport(0, 0, width, height)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            renderer.render(imgui.get_draw_data())
            gl.glFinish()
            return (time.perf_counter() - start) * 1000

        def pixels(self, first, rows):
            """The drawn image of `rows` screen rows from row `first`."""
            import numpy as np
            raw = gl.glReadPixels(0, height - int((first + rows) * LH), width, int(rows * LH), gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
            return np.frombuffer(raw, np.uint8).reshape(int(rows * LH), width, 3)[::-1]

        def close(self):
            super().close()
            error_view.show_error = report

    # Errors are drawn in a window over the view: keep their text instead.
    report, Screen.errors = error_view.show_error, []
    error_view.show_error = lambda message, *_: Screen.errors.append(message)
    return Screen(view)


def scroll(host, source, top):
    node, ed = next((node, ed) for node, ed in host.cache.editors.items() if ed.source is source)
    ed.pane.scroll_offset = (0., float(top))
    host.cache.wake_next(node)
    return ed


def spread(times):
    times = sorted(times)
    return times[len(times) // 2], times[int(len(times) * .95)]


@gui
def editors(input_value):
    """The example's two panes on a pair of sources."""
    from meltygui.rust import draw_editor
    a, b = input_value
    with panes_of(('before', 'after'), padding=42) as panes:
        for name, source in (('before', a), ('after', b)):
            with panes.cell(name):
                draw_editor(source, name=name)


def whole_frames(size=20_000, count=100):
    """Whole frames on this project's own code: the wheel over the first of two editors, then typing in it, the
    shared parts added one at a time."""
    import meltygui.core.windowing.window_constants as key
    old = project(size)
    new = edited(old)
    cells = []
    for mode in ('one', 'both', 'shared', 'ribbons'):
        a, b = Source(text(old), 'before.py'), Source(text(new), 'after.py')
        link, both = shared.Link(), (a, b)

        def view(cache):
            editors(both, width=1120., height=SCREEN * LH)
            if mode in ('shared', 'ribbons'):
                sides = shared.share(cache, a, b, link)
                if sides and mode == 'ribbons':
                    shared.ribbons(cache, sides, ('Before', 'After'))
            elif mode == 'both' and len(cache.editors) == 2:
                (_, one), (node, other) = cache.editors.items()
                if one.pane is not None and other.pane is not None and one.pane.scroll_offset != other.pane.scroll_offset:
                    other.pane.scroll_offset = one.pane.scroll_offset
                    cache.wake_next(node)
        host = screen(view)
        for source in (a, b):
            source.settle()
        for _ in range(4):
            host.frame()
        for source in (a, b):
            scroll(host, source, size // 10 * LH)
        for _ in range(4):
            host.frame((200., 300.))
        runs = host.cache.executor.runs
        times = [host.frame((200., 300.), wheel=-1.35) for _ in range(count)]
        bodies = (host.cache.executor.runs - runs) / count
        idle = [host.frame((200., 300.)) for _ in range(count)][count // 2:]
        version = a.native.version
        for down in (True, False):
            host.frame((200., 300.), down=down)
        typed = [host.frame(keys=[(key.KEY_A, 0)], text='a') for _ in range(6)]
        assert a.native.version > version, 'the keys reached the first editor'
        cells.append((*spread(times), f'{bodies:.1f}', spread(idle)[0], spread(typed)[0], str(len(host.errors))))
        for message in dict.fromkeys(host.errors):
            print(f'  {mode}: {message}')
        host.close()
        del host
        gc.collect()
    return cells


WHOLE = 'scroll, median ms', 'scroll, p95 ms', 'bodies run per frame', 'idle, median ms', 'one character typed, median ms', 'errors'


def tall(count, auto_cache=True, line=100):
    """`count` empty rows above `line` of a 200 line document, drawn. Every text row is compared with the same
    line drawn without the spacer, at places before, across and after the run."""
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.rust import draw_editor
    source = Source(text(pair(200)[0]), 'tall.py')
    kept, Toggles.Rust.auto_cache = Toggles.Rust.auto_cache, auto_cache
    host = screen(lambda cache: draw_editor(source, name='tall', width=1120., height=SCREEN * LH, fold_defaults=False))

    def ink(top):
        """Bright pixels of each screen row with the document at row `top`, left of the scroll bar, and the time."""
        scroll(host, source, top * LH)
        slow = max(host.frame() for _ in range(3))
        return (host.pixels(0, SCREEN)[:, :600].max(axis=2) > 90).reshape(SCREEN, -1).sum(axis=1), slow
    try:
        source.settle()
        for _ in range(3):
            host.frame()
        ed = scroll(host, source, 0)
        assert ed.lh == LH, f'set LH to {ed.lh}'
        plain = {top + at: found for top in (40, 80, 120) for at, found in enumerate(ink(top)[0])}
        ed.rows = Spaced(ed.rows)
        ed.rows.space([(line, count)] if count else ())
        ed.touch()
        lost, jumps, end = set(), [], line + count
        for top in (line - 30, line - 5, line + count // 2, end - SCREEN - 1, end - SCREEN + 1, end - 20, end - 5, end, end + 9, end + 27):
            top = max(top, line - 30)
            found, slow = ink(top)
            jumps.append(slow)
            for at, now in enumerate(found[1:], 1):     # (the first row lacks what the line above draws into it)
                row = top + at
                if line <= row < end:
                    if now and row > line:      # (the line above reaches a few pixels into the first empty row)
                        lost.add('ink in the run')
                    continue
                shown = row if row < line else row - count
                if plain.get(shown, 0) and now < plain[shown] / 2:
                    lost.add(shown + 1)
        high = max(rows for _, _, _, rows in ed.shown) * LH
        lines = sorted(at for at in lost if isinstance(at, int))
        gone = f'{lines[0]}-{lines[-1]} ({len(lines)})' if lines else 'ink in the run' if lost else 'none'
        scroll(host, source, (line + max(count // 2 - 20, 0)) * LH)
        host.frame((300., 300.))
        wheel = [host.frame((300., 300.), wheel=-1.2 if step % 40 < 20 else 1.2) for step in range(60)]
        idle = [host.frame((300., 300.)) for _ in range(60)][30:]
        return (f'{(32 + count) * LH:,.0f}', f'{high:,.0f}', gone, statistics.median(jumps), max(jumps), *spread(wheel),
                spread(idle)[0], f'{len(host.errors)}'), list(dict.fromkeys(host.errors))
    finally:
        host.close()
        Toggles.Rust.auto_cache = kept


HIGH = ('block with its empty rows, px', 'tallest view declared, px', 'file lines not drawn', 'jump, median ms', 'jump, worst ms',
        'scroll in the run, median ms', 'scroll in the run, p95 ms', 'idle, median ms', 'errors')


def flip(names, columns):
    return [(name, *(column[at] for column in columns)) for at, name in enumerate(names)]


def main(gl=True):
    begun = time.perf_counter()
    found = [version(size) for size in SIZES]
    sizes = [f'{size:,} lines' for size in SIZES]
    show('A. Per version (ms)', sizes, flip(VERSION, [cells for cells, _ in found]))
    print(f'   over: stopped after {LIMIT:g} s')
    cases = [case for _, case in found]
    for case in cases:
        for ed, spacers in zip((case.a, case.b), case.spacers):
            ed.rows.space(spacers)
    show(f'B. Per frame, a {SCREEN} row viewport, nothing drawn', sizes, flip(FRAME, [frames(case) for case in cases]))
    show('C. Space', ['sample', *sizes], flip(SPACE, [cost(case) for case in (sample(), *cases)]))
    show('E. Diff quality: lines marked changed, before / after, for one edit at line 150 of 300',
         ['insert, autojunk', 'insert, exact', 'replace, autojunk', 'replace, exact'], quality())
    if gl:
        from meltygui.editor import syntax
        syntax.tools()
        gc.disable()        # a collection on a source's thread would drop a closed host's native state there
        cells = whole_frames()
        show('B2. Whole frames, two editors, 20,000 lines of project code', ['wheel on one', 'both, natural', 'share()', '+ ribbons()'],
             flip(WHOLE, cells))
        wide = [(count, True) for count in TALL] + [(50_000, False)]
        drawn = [(tall(count, auto), gc.collect())[0] for count, auto in wide]
        show('D. One run of empty rows above line 100 of 200, by its rows', [f'{count:,}' + ('' if auto else ', raster') for count, auto in wide],
             flip(HIGH, [cells for cells, _ in drawn]))
        for (count, auto), (_, errors) in zip(wide, drawn):
            for message in errors:
                print(f'   {count:,} rows, auto_cache={auto}: {message}')
    print(f'\n{time.perf_counter() - begun:.1f} s')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-gl', action='store_true', help='skip the tables that need a display')
    main(not parser.parse_args().no_gl)
