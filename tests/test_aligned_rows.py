"""Shared rows for a side by side diff: `editor/rows.py` `Spaced` and examples/aligned_rows.py (hidden GL window, reserved desktop).

What is expected comes from here, never from the code under test: `layout` pads the two texts row by row, and
`Pair.screen` reads the line numbers each editor painted and where their blocks are in the window.
"""
import gc
import random
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace

import pytest

import meltygui
import meltygui.core.windowing.window_constants as glfw
import meltygui.view.common.editor_view as view
from editor_host import Host
from meltygui import Source, gui
from meltygui.editor import editor, syntax
from meltygui.editor.editor import Editor
from meltygui.editor.rows import Rows, Spaced
from meltygui.state.core_undo import UndoManager
from meltygui.state.editor_state import EditorState

with pytest.MonkeyPatch.context() as patch:
    # As a plain view: the real decorator boots the app and opens its window when the main module returns.
    patch.setattr(meltygui, 'os_window', lambda **options: gui(use_cache=options.get('use_cache', True)))
    patch.syspath_prepend(str(Path(__file__).parents[1] / 'examples'))
    import aligned_rows
    from scroll_sample import revisions

SHIFT, CTRL = glfw.MOD_SHIFT, glfw.MOD_CONTROL
OLD, NEW = revisions()
TALL = 400.         # height of both panes


# --- ground truth -----------------------------------------------------------
def layout(old, new):
    """[(old line or None, new line or None)] per row: each change as tall as its longer side."""
    rows = []
    for _, i, j, p, q in SequenceMatcher(None, old.split('\n'), new.split('\n')).get_opcodes():
        rows += [(i + n if i + n < j else None, p + n if p + n < q else None) for n in range(max(j - i, q - p))]
    return rows


def equal(old, new):
    """The line pairs of the diff's equal blocks."""
    old, new = old.split('\n'), new.split('\n')
    return [(i + n, p + n) for kind, i, j, p, _ in SequenceMatcher(None, old, new).get_opcodes() if kind == 'equal'
            for n in range(j - i)]


def longest(kind, old=OLD, new=NEW):
    """(i, j, p, q) of the longest change of a kind."""
    codes = SequenceMatcher(None, old.split('\n'), new.split('\n')).get_opcodes()
    return max((code for code in codes if code[0] == kind), key=lambda code: code[2] - code[1] + code[4] - code[3])[1:]


def unlevel(a, b):
    """The equal pairs both sides show that are not on one row, and the two row counts when they differ."""
    found = [(i, p, a.rows.row(i), b.rows.row(p)) for i, p in equal(a.doc.text, b.doc.text)
             if not a.rows.hidden(i) and not b.rows.hidden(p) and a.rows.row(i) != b.rows.row(p)]
    return found + [('count', a.rows.count, b.rows.count)] * (a.rows.count != b.rows.count)


# --- without a window -------------------------------------------------------
def sessions(old, new, gaps=((), ())):
    """Two editor sessions with a scroll offset each, levelled once by `share`."""
    pair = [Editor(language='text', fold_defaults=False, source=Source(text, name))
            for text, name in ((old, 'before.txt'), (new, 'after.txt'))]
    for ed, ranges in zip(pair, gaps):
        ed.pane = SimpleNamespace(scroll_offset=(0., 0.))
        ed.ranges(ranges)
    cache = SimpleNamespace(editors=dict(enumerate(pair)), wake=lambda node: None, wake_next=lambda node: None,
                            window_rect=lambda node: (0., 0., 380., TALL))
    link = aligned_rows.Link()
    pair[0].again = lambda shared=True: aligned_rows.share(cache, pair[0].source, pair[1].source, link, shared)
    assert pair[0].again()
    return pair


def edited(rng, lines):
    """A few random line edits, insertions and deletions, the start and the end included."""
    lines = list(lines)
    for _ in range(rng.randint(1, 6)):
        at = rng.choice((0, len(lines), rng.randint(0, len(lines))))
        kind, many = rng.choice(('edit', 'insert', 'delete')), rng.choice((1, 1, 2, 9))
        came = [rng.choice(('', 'pass', f'new_{rng.random():.6f}')) for _ in range(many)]
        lines[at:at + (0 if kind == 'insert' else many)] = [] if kind == 'delete' else came
    return lines


def documents(count):
    """Seeded pairs of texts: edited copies, with duplicate lines and with or without a last newline, and the extremes."""
    yield from (('', ''), ('', 'a\nb\n'), ('a\nb\n', ''), ('a', 'a'), ('a\n', 'a'), ('a\nb', 'b\na'), ('\n\n\n', '\n'),
                ('a\nb\nc\n', 'x\ny\nz\nw\n'), ('a\n' * 30, 'a\n' * 17), ('\u00e9\t \n\u4e2d\n', '\u4e2d\n\u00e9\t \n'))
    for seed in range(count):
        rng = random.Random(seed)
        old = [rng.choice(('', 'pass', 'return x', f'line_{n}')) for n in range(rng.randint(0, 70))]
        new = [f'other_{n}' for n in range(rng.randint(0, 40))] if seed % 20 == 0 else edited(rng, old)
        yield tuple('\n'.join(lines) + '\n' * rng.randint(0, 1) for lines in (old, new))


@pytest.mark.parametrize('folded', (False, True))
def test_spaced_answers_like_a_list_of_rows(folded):
    for seed in range(60):
        rng = random.Random(seed)
        lines = rng.randint(1, 40)
        text = Rows(lines)
        hidden = set()
        if folded:
            heads = sorted(rng.sample(range(lines), min(lines, 6)))
            ranges = [(head, last - 1) for head, last in zip(heads[::2], heads[1::2]) if last - 1 > head]
            text.gaps(ranges)
            hidden = {line for head, last in ranges for line in range(head + 1, last + 1)}
        shown = [line for line in range(lines) if line not in hidden]
        spacers = {row: rng.randint(1, 9) for row in rng.sample(range(len(shown) + 1), rng.randint(0, min(len(shown), 5)))}
        rows = Spaced(text)
        rows.space(sorted(spacers.items()))
        # The model: every displayed row as its line, or None for an empty one.
        model = []
        for row in range(len(shown) + 1):
            model += [None] * spacers.get(row, 0) + shown[row:row + 1]
        assert rows.count == len(model), seed
        for line in range(lines):
            head = max(found for found in shown if found <= line)
            assert rows.row(line) == model.index(head), (seed, line)
        for row in range(-3, len(model) + 4):
            below = [line for line in model[max(row, 0):] if line is not None]
            assert rows.line(row) == (below[0] if below else shown[-1]), (seed, row)
        for line in range(lines + 1):
            following = [found for found in shown if found >= line]
            own = model.index(following[0]) if following else len(model)
            empty = own
            while empty and model[empty - 1] is None:
                empty -= 1
            assert (rows.before(line), rows.before(line, True)) == (empty, own), (seed, line)
        rows.space(())
        assert [rows.line(row) for row in range(-2, lines + 2)] == [text.line(row) for row in range(-2, lines + 2)]


def test_every_pair_of_texts_is_laid_out_like_its_padded_diff():
    pairs = [(OLD, NEW), (NEW, OLD), (OLD, OLD), *documents(240)]
    for at, (old, new) in enumerate(pairs):
        a, b = sessions(old, new)
        assert not unlevel(a, b), (at, old, new)
        rows = layout(old, new)
        assert [a.rows.row(line) for line in range(a.doc.lines)] == [n for n, (i, _) in enumerate(rows) if i is not None], at
        assert [b.rows.row(line) for line in range(b.doc.lines)] == [n for n, (_, p) in enumerate(rows) if p is not None], at
        assert a.rows.count == b.rows.count == len(rows), at
        assert (a.source.text, b.source.text) == (old, new), at


def test_random_folds_on_either_side_leave_the_lines_both_show_level():
    for seed, (old, new) in enumerate(documents(200)):
        rng = random.Random(seed)
        gaps = []
        for text in (old, new):
            lines = text.count('\n') + 1
            ends = sorted(rng.sample(range(lines), min(lines, 2 * rng.randint(0, 4)) // 2 * 2))
            gaps.append([(head, last) for head, last in zip(ends[::2], ends[1::2])])
        a, b = sessions(old, new, gaps)
        assert not unlevel(a, b), (seed, gaps, old, new)
        for ed, ranges in ((a, gaps[0]), (b, gaps[1])):
            for head, _ in ranges[::2]:
                ed.toggle(head)
                a.again()
                assert not unlevel(a, b), (seed, gaps, head, old, new)
        assert (a.source.text, b.source.text) == (old, new)


# --- the two editors in a window --------------------------------------------
class Ink:
    """A draw list that also keeps the texts drawn to it."""
    def __init__(self, dl):
        self.dl, self.texts = dl, []

    def __getattr__(self, name):
        return getattr(self.dl, name)

    def add_text(self, x, y, color, text):
        self.texts.append((x, y, text))
        self.dl.add_text(x, y, color, text)


class Pair(Host):
    """Two `draw_editor` views side by side and `share` after them, as the example's `demo` calls them."""
    def __init__(self, old=OLD, new=NEW, shared=True):
        self.sources = Source(old, version=1), Source(new, version=1)       # (a path would read the project's roster)
        self.states = EditorState(), EditorState()
        self.link, self.shared, self.folds = aligned_rows.Link(), shared, (None, None)
        self.painted, self.bodies, self.requests = {}, [], []
        self.most = 0           # body runs of one editor in one frame, at most
        super().__init__(self.both)
        self.cache.request_frame = lambda: self.requests.append(1)
        self.settle()

    def both(self):
        for side, name in enumerate(('Before', 'After')):
            view.draw_editor(self.sources[side], state=self.states[side], name=name, left=400. * side, top=0.,
                             width=380., height=TALL, fold_defaults=False, folds=self.folds[side],
                             errors=())     # (an error's chip would cover the line number `screen` reads)
        self.early = list(self.bodies)      # who ran before `share` in this frame
        return aligned_rows.share(self.cache, *self.sources, self.link, self.shared)

    def frame(self, *arguments, **options):
        self.bodies.clear()
        result = super().frame(*arguments, **options)
        self.most = max(self.most, *(sum(state is ran for ran in self.bodies) for state in self.states))
        return result

    def settle(self):
        """Frames until the last reading of both texts has landed, no flash is on and nothing asks for another one."""
        for frames in range(100000):
            runs = self.cache.executor.runs
            self.frame()
            if runs == self.cache.executor.runs and not self.cache.later and not self.cache.woken \
                    and all(ed.source.version == ed.doc.version and not ed.flash for ed in self.pair):
                return frames
        raise AssertionError('never idle')

    pair = property(lambda self: tuple(state.editor for state in self.states))
    tops = property(lambda self: tuple(ed.pane.scroll_offset[1] for ed in self.pair))
    texts = property(lambda self: tuple(source.text for source in self.sources))

    def screen(self, side):
        """{line: y in the window} of the lines this side painted that are inside its pane."""
        ed, found = self.pair[side], {}
        for node, (owner, offsets) in self.painted.items():
            if owner is ed and node in self.cache.records:
                y = self.cache.window_rect(node)[1]
                found.update((line, y + offset) for line, offset in offsets.items() if 0 <= y + offset <= TALL - ed.lh)
        return found

    def blank(self, side):
        """The lines the rows place inside the pane that are not painted there."""
        ed, on = self.pair[side], self.screen(side)
        top = ed.pane.scroll_offset[1]
        return [line for line in range(ed.doc.lines) if not ed.rows.hidden(line)
                and 0 <= ed.rows.row(line) * ed.lh - top <= TALL - ed.lh and on.get(line) != ed.rows.row(line) * ed.lh - top]

    def uncovered(self, side):
        """The rows with text inside the pane that no declared block (`Editor.shown`) covers."""
        ed = self.pair[side]
        first, last = int(self.tops[side] // ed.lh), int((self.tops[side] + TALL - 1) // ed.lh)
        covered = {row for _, _, top, rows in ed.shown for row in range(top, top + rows)}
        return [row for row in range(first, min(last + 1, ed.rows.count))
                if row not in covered and ed.rows.row(ed.rows.line(row)) == row]

    def slanted(self):
        """The equal pairs painted at two heights, or on one side only."""
        a, b = self.screen(0), self.screen(1)
        old, new = self.pair
        return [(i, p, a.get(i), b.get(p)) for i, p in equal(*self.texts)
                if (i in a or p in b) and not old.rows.hidden(i) and not new.rows.hidden(p) and a.get(i) != b.get(p)]

    def whole(self):
        """Nothing blank, nothing slanted, one offset."""
        return self.tops[0] == self.tops[1] and not (self.blank(0) or self.blank(1) or self.uncovered(0) or self.uncovered(1)
                                                     or self.slanted() or unlevel(*self.pair))

    def lag(self, limit=6):
        """Frames after this one until the screen is whole again."""
        for frames in range(limit):
            if self.whole():
                return frames
            self.frame()
        raise AssertionError(('not whole', self.tops, self.blank(0), self.blank(1), self.slanted()[:4], unlevel(*self.pair)[:4]))

    def prompt(self, lead):
        """After a scroll of the `lead` pane: that pane is whole in its own frame, and so is the other one. Only when
        the other had run in this frame already (its flash ended, a reading landed) is it whole in the next."""
        assert self.tops[0] == self.tops[1] and not self.blank(lead) and not self.uncovered(lead) and not unlevel(*self.pair)
        ran = any(state is self.states[1 - lead] for state in self.early)
        return self.lag() <= ran and self.most == 1

    def put(self, side, line, column=0, anchor=None):
        """The keyboard and the caret at a position (the selection from `anchor`, a position too)."""
        ed, pane = self.pair[side], self.states[side].pane
        pane.focus()
        pane.select(ed.doc.index(line, column), None if anchor is None else ed.doc.index(*anchor))
        self.frame()
        self.frame()
        assert ed.focused and ed.doc.place(ed.doc.caret) == (line, column)
        return ed

    def keys(self, *presses, text=''):
        return self.frame(keys=[(press, 0) if isinstance(press, int) else press for press in presses], text=text)

    def in_sight(self, side):
        """The caret's line is inside the pane."""
        ed = self.pair[side]
        return 0 <= ed.rows.row(ed.doc.line_of(ed.doc.caret)) * ed.lh - self.tops[side] <= TALL - ed.lh

    def point(self, side, row, x=200.):
        """Window point of a displayed row."""
        ed = self.pair[side]
        return 400. * side + x, (row + .5) * ed.lh - self.tops[side]


@pytest.fixture(scope='module')
def ending():
    """The analysis threads of the closed editors: one still in native code when Python exits aborts the process."""
    threads = []
    gc.collect()
    gc.freeze()         # what is imported by now is left out of the collection after each test
    yield threads
    gc.unfreeze()
    for thread in threads:
        thread.join(2.)


@pytest.fixture
def open_pair(monkeypatch, ending):
    syntax.tools()
    UndoManager.stack.history.clear()
    UndoManager.stack.redo_stack.clear()
    hosts, paint, session, imgui = [], view.paint, view.session, view.imgui

    class Recording:
        """imgui, with a draw list that keeps its texts."""
        ink = None

        def __getattr__(self, name):
            return getattr(imgui, name)

        def get_window_draw_list(self):
            self.ink = Ink(imgui.get_window_draw_list())
            return self.ink

    def painting(ed, block, *rest):
        host, recording = hosts[-1], Recording()
        view.imgui = recording
        try:
            return paint(ed, block, *rest)
        finally:
            view.imgui = imgui
            numbers = [(int(text) - 1, y // ed.lh * ed.lh) for x, y, text in recording.ink.texts if x < ed.gutter and text.isdigit()]
            host.painted[host.cache.current] = ed, dict(numbers)

    def running(state, *rest):
        hosts[-1].bodies.append(state)
        return session(state, *rest)

    monkeypatch.setattr(editor, 'QUIET', 0.)        # a text is read again at once after an edit
    monkeypatch.setattr(editor, 'FLASH', .01)
    monkeypatch.setattr(view, 'FLASH', .01)
    monkeypatch.setattr(view, 'paint', painting)
    monkeypatch.setattr(view, 'session', running)

    class Opened(Pair):
        def __init__(self, *arguments, **options):
            hosts.append(self)
            super().__init__(*arguments, **options)

    yield Opened
    for host in hosts:
        for model in [model for source in host.sources for model in source.models]:
            model.close()
            ending.extend(filter(None, [getattr(model, '_thread', None)]))
        host.close()
    hosts.clear()
    gc.collect()        # here, not on the thread that lints: a native window goes on the thread it was made on


@pytest.fixture
def pair(open_pair):
    return open_pair()


def test_the_sample_is_level_on_screen_from_top_to_bottom(pair):
    rows, lh = layout(OLD, NEW), pair.pair[0].lh
    assert pair.tops == (0., 0.) and pair.whole()
    seen = set(), set()
    for _ in range(40):
        for side in (0, 1):
            on = pair.screen(side)
            seen[side].update(on)
            assert on == {row[side]: n * lh - pair.tops[side] for n, row in enumerate(rows)
                          if row[side] is not None and 0 <= n * lh - pair.tops[side] <= TALL - lh}
        pair.frame((200., 200.), wheel=-3)
        pair.frame()
    assert [len(lines) for lines in seen] == [text.count('\n') + 1 for text in (OLD, NEW)] and pair.texts == (OLD, NEW)


@pytest.mark.parametrize('old, new, longer', (
    (OLD, ''.join(f'added_{n} = {n}\n' for n in range(128)) + OLD, 1),
    ('', ''.join(f'line_{n} = {n}\n' for n in range(160)), 1),
    (''.join(f'gone_{n} = {n}\n' for n in range(128)) + OLD, OLD, 0)), ids=('addition', 'all new', 'deletion'))
def test_a_fresh_comparison_opens_at_the_top(open_pair, old, new, longer):
    """A long run on one side at the very start: the first levelling puts empty rows above the other side's first line."""
    pair = open_pair(old, new)
    assert pair.tops == (0., 0.) and pair.whole()
    assert pair.screen(longer).get(0) == 0., 'the run starts at the top of its pane'

def test_wheel_over_either_pane_moves_both_in_the_same_frame(pair):
    rng, moved, reach = random.Random(1), 0, len(layout(OLD, NEW)) * pair.pair[0].lh - TALL
    for turn in range(60):
        side, step = turn % 2, rng.choice((-3, -2, -1, 1, 2)) if turn < 40 else 2
        for _ in range(5):
            was = pair.tops
            pair.frame((400. * side + 200., 200.), wheel=step)
            assert pair.tops[0] == pair.tops[1], 'the other pane follows in the frame of the wheel'
            assert not pair.uncovered(0) and not pair.uncovered(1) and not pair.blank(0) and not pair.blank(1)
            assert not pair.slanted()
            assert pair.tops[side] == min(max(was[side] - 40. * step, 0.), reach)
            moved += pair.tops != was
    assert moved > 200 and pair.most == 1, 'no editor body runs twice in a frame'


def test_a_fast_flick_leaves_neither_pane_blank(pair):
    for step in (-20,) * 9 + (20,) * 9:
        pair.frame((200., 200.), wheel=step)
        assert pair.prompt(0), step


def test_a_jump_shows_both_panes_whole_in_its_own_frame(pair):
    old, new = pair.pair

    def measure(name, act, side):
        act()
        assert pair.in_sight(side) and pair.prompt(side), name
        pair.settle()

    def jump(side, line):
        pair.states[side].pane.jump(line)
        pair.frame()

    measure('jump down on the left', lambda: jump(0, 150), 0)
    assert old.doc.line_of(old.doc.caret) == 149
    measure('jump up on the right', lambda: jump(1, 5), 1)
    pair.put(0, 0)
    measure('Ctrl+End on the left', lambda: pair.keys((glfw.KEY_END, CTRL)), 0)
    assert old.doc.caret == old.doc.size
    measure('Ctrl+Home on the left', lambda: pair.keys((glfw.KEY_HOME, CTRL)), 0)
    assert pair.tops == (0., 0.)
    pair.put(1, 0)
    measure('Ctrl+End on the right', lambda: pair.keys((glfw.KEY_END, CTRL)), 1)
    measure('Ctrl+Home on the right', lambda: pair.keys((glfw.KEY_HOME, CTRL)), 1)
    for turn in range(12):
        measure(f'PageDown {turn}', lambda: pair.keys(glfw.KEY_PAGE_DOWN), 1)
    assert new.doc.line_of(new.doc.caret) == new.doc.lines - 1


def test_a_follower_that_ran_before_the_jump_is_whole_one_frame_later(pair):
    pair.put(0, 0)
    for key in (glfw.KEY_END, glfw.KEY_HOME):
        # As when its flash ends or its reading lands in the frame of the key: no body runs twice in a frame.
        pair.cache.wake(list(pair.cache.editors)[1])
        pair.keys((key, CTRL))
        assert any(state is pair.states[1] for state in pair.early) and pair.prompt(0)
        pair.settle()


def test_a_run_of_empty_rows_taller_than_a_view_scrolls_and_jumps_whole(open_pair):
    """1500 inserted rows are 24000 px in one block, past the 8192 px one view shows."""
    head, tail = [f'head_{n} = {n}' for n in range(20)], [f'tail_{n} = {n}' for n in range(40)]
    pair = open_pair('\n'.join(head + tail), '\n'.join(head + [f'came_{n} = {n}' for n in range(1500)] + tail))
    ed = pair.pair[0]
    assert ed.rows.row(20) == 1520 and pair.whole()
    for step in (-30,) * 24 + (30,) * 24:
        pair.frame((200., 200.), wheel=step)
        assert pair.prompt(0), step
    for line in (59, 0, 20):
        pair.states[0].pane.jump(line + 1)
        pair.frame()
        assert pair.in_sight(0) and pair.prompt(0), line
        pair.settle()


@pytest.mark.parametrize('side', (0, 1))
def test_typing_enter_backspace_and_undo_keep_the_rows_level(pair, side):
    ed = pair.pair[side]
    line = (longest('insert')[0] - 4, longest('delete')[2] - 4)[side]       # a little above the empty rows of this side
    pair.put(side, line)
    pair.keys(glfw.KEY_END)
    lags = []

    def step(name, *presses, text=''):
        pair.keys(*presses, text=text)
        assert not unlevel(*pair.pair), (name, 'the rows are level in the frame of the key')
        assert pair.tops[0] == pair.tops[1] and pair.in_sight(side), name
        lags.append((name, pair.lag()))

    step('text', ord('#'), text='#')
    step('Escape', glfw.KEY_ESCAPE)
    for _ in range(3):
        step('Enter', glfw.KEY_ENTER)
    assert ed.doc.lines == (OLD, NEW)[side].count('\n') + 4 and ed.doc.line_of(ed.doc.caret) == line + 3
    for _ in range(4):
        step('Backspace', glfw.KEY_BACKSPACE)
    assert pair.texts == (OLD, NEW)
    pair.keys(glfw.KEY_HOME)
    pair.keys(glfw.KEY_HOME)
    ed.doc.select(ed.doc.start(line))
    step('Backspace over a newline', glfw.KEY_BACKSPACE)
    assert ed.doc.lines == (OLD, NEW)[side].count('\n')
    while UndoManager.stack.history:
        UndoManager.undo()
        pair.frame()
        assert not unlevel(*pair.pair) and pair.in_sight(side)
        lags.append(('undo', pair.lag()))
    assert pair.texts == (OLD, NEW) and max(late for _, late in lags) <= 1, lags
    pair.settle()
    assert pair.whole() and pair.most == 1


@pytest.mark.parametrize('side', (0, 1))
def test_deleting_a_selection_across_a_change_and_undoing_it(pair, side):
    (i, j, p, q), other = longest('insert' if side else 'delete'), (OLD, NEW)[1 - side]
    first, last = ((i, j), (p, q))[side]
    ed = pair.put(side, last + 3, 0, (first - 3, 0))
    gone = ed.doc.slice(*ed.doc.selection)
    assert gone.count('\n') == last - first + 6
    pair.keys(glfw.KEY_DELETE)
    assert ed.doc.lines == (OLD, NEW)[side].count('\n') + 1 - gone.count('\n')
    assert not unlevel(*pair.pair) and pair.tops[0] == pair.tops[1]
    assert pair.lag() <= 1 and pair.in_sight(side), 'the caret stays in view'
    assert pair.texts[1 - side] == other
    UndoManager.undo()
    pair.frame()
    assert pair.texts == (OLD, NEW) and not unlevel(*pair.pair) and pair.lag() <= 1
    # (A restored text taller than the pane is centred, in a plain editor too: its caret is out of sight.)
    assert any(line in pair.screen(side) for line in range(first - 3, last + 3))


def test_an_undo_made_from_the_other_pane_shows_what_it_restored(pair):
    pair.put(1, 3)
    pair.keys(glfw.KEY_ENTER)
    pair.put(0, 160)
    assert pair.tops[0] > 1000. and pair.whole()
    UndoManager.undo()
    pair.frame()
    pair.settle()
    assert pair.texts == (OLD, NEW) and pair.whole()
    assert 3 in pair.screen(1), 'the change an undo makes is brought into view, whichever pane has the keyboard'


def test_an_edit_from_outside_leaves_the_empty_rows_in_sight_where_they_are(pair):
    i, _, p, _ = longest('insert')
    top = (pair.pair[0].rows.before(i) + 20) * pair.pair[0].lh      # deep in the empty rows of the left
    while pair.tops[0] < top:
        pair.frame((200., 200.), wheel=-1)
    pair.settle()
    was = pair.tops
    line = pair.pair[1].rows.line(int(was[1] // pair.pair[1].lh))
    end = pair.pair[1].doc.end(p + 60)
    pair.sources[1].splice(end, end, '0')       # one character on a line further down
    pair.settle()
    assert pair.whole() and pair.tops == was, (line, pair.pair[1].rows.line(int(pair.tops[1] // pair.pair[1].lh)))


@pytest.mark.parametrize('side, line, key', (
    pytest.param(1, longest('insert')[3], glfw.KEY_BACKSPACE, id='below the run only it has'),
    pytest.param(0, longest('delete')[1], glfw.KEY_BACKSPACE, id='below the run only the left has'),
    pytest.param(1, longest('insert')[3] + 3, glfw.KEY_DELETE, id='on the last row, a row added above')))
def test_one_key_next_to_a_long_change_leaves_the_caret_in_sight(pair, side, line, key):
    ed = pair.put(side, line)
    assert pair.whole() and pair.in_sight(side)
    was = pair.tops
    pair.keys(key)
    pair.settle()
    assert pair.whole()
    assert pair.in_sight(side), (was, pair.tops, ed.rows.row(ed.doc.line_of(ed.doc.caret)) * ed.lh)


def test_random_typing_on_both_sides_stays_level(pair):
    rng, late = random.Random(4), []
    for turn in range(40):
        side = rng.randint(0, 1)
        ed = pair.pair[side]
        line = rng.randint(1, ed.doc.lines - 1)
        pair.put(side, line)
        pair.keys(rng.choice((glfw.KEY_ENTER, glfw.KEY_BACKSPACE, glfw.KEY_DELETE)))
        assert not unlevel(*pair.pair) and pair.tops[0] == pair.tops[1], turn
        late.append(pair.lag())
    assert max(late) <= 1 and pair.most == 1, late


@pytest.mark.parametrize('side', (0, 1))
def test_the_caret_steps_over_the_empty_rows(pair, side):
    i, _, p, _ = longest('delete' if side else 'insert')
    below = (i, p)[side]        # the first real line under the empty rows
    ed = pair.put(side, below - 3, 2)
    assert ed.rows.row(below) - ed.rows.row(below - 1) > 40
    for key, lines in ((glfw.KEY_DOWN, range(below - 2, below + 4)), (glfw.KEY_UP, range(below + 2, below - 4, -1))):
        for line in lines:
            pair.keys(key)
            assert ed.doc.line_of(ed.doc.caret) == line and pair.tops[0] == pair.tops[1] and pair.in_sight(side)
    # A page that ends in the empty rows goes on to the nearest line past them.
    pair.put(side, below - 1)
    pair.keys(glfw.KEY_PAGE_DOWN)
    assert ed.doc.line_of(ed.doc.caret) == below
    pair.keys(glfw.KEY_PAGE_UP)
    assert ed.doc.line_of(ed.doc.caret) == below - 1


def test_a_selection_across_the_empty_rows_copies_only_text(pair, monkeypatch):
    clip = []
    monkeypatch.setattr(view.imgui, 'set_clipboard_text', clip.append)
    below = longest('insert')[0]
    ed = pair.put(0, below - 2)
    for _ in range(4):
        pair.keys((glfw.KEY_DOWN, SHIFT))
    pair.keys((glfw.KEY_C, CTRL))
    assert clip == ['\n'.join(OLD.split('\n')[below - 2:below + 2]) + '\n'] and ed.doc.line_of(ed.doc.caret) == below + 2


def test_the_ends_of_the_text_beside_empty_rows_act_as_in_a_plain_editor(open_pair):
    pair = open_pair('one\ntwo', 'zero\nhalf\none\ntwo\nthree\nfour')
    ed = pair.put(0, 0, 2)
    assert ed.rows.row(0) == 2 and ed.rows.count == 6
    pair.keys(glfw.KEY_UP)
    first = ed.doc.place(ed.doc.caret)
    pair.put(0, 1, 1)
    pair.keys(glfw.KEY_DOWN)
    assert (first, ed.doc.place(ed.doc.caret)) == ((0, 0), (1, 3)), 'Up on the first line goes to its start, Down on the last to its end'


def test_a_click_on_an_empty_row_does_nothing_and_one_below_lands(pair):
    below = longest('insert')[0]
    ed = pair.put(0, below - 2, 3)
    while pair.tops[0] < (ed.rows.row(below) - 12) * ed.lh:
        pair.frame((200., 200.), wheel=-1)
    pair.settle()
    place, tops = ed.doc.place(ed.doc.caret), pair.tops
    for row in (ed.rows.row(below) - 1, ed.rows.row(below) - 8):
        pair.click(*pair.point(0, row))
        pair.click(*pair.point(0, row, 10.))        # in the gutter
        assert ed.doc.place(ed.doc.caret) == place and ed.doc.selection == (ed.doc.caret,) * 2 and pair.tops == tops
    for line in (below + 1, below):
        pair.click(*pair.point(0, ed.rows.row(line), ed.gutter + 2.2 * ed.cw))
        assert ed.doc.place(ed.doc.caret) == (line, min(2, len(ed.doc.line(line))))
    assert pair.tops == tops and pair.texts == (OLD, NEW)


def scope(name, lines):
    return [f'def {name}():', *(f'    {name}_{n} = {n}' for n in range(lines)), '', '']


def test_folds_on_one_side_keep_the_lines_both_show_level(open_pair):
    head, tail = scope('head', 5), scope('tail', 30)
    old = '\n'.join(head + scope('both', 8) + scope('gone', 6) + tail)
    new = '\n'.join(head + scope('both', 8) + scope('came', 12) + tail)
    pair = open_pair(old, new)
    a, b = pair.pair
    plain = [[ed.rows.row(line) for line in range(ed.doc.lines)] for ed in pair.pair]

    def toggle(side, name):
        ed = pair.pair[side]
        line = pair.texts[side].split('\n').index(f'def {name}():')
        pair.click(400. * side + ed.gutter - view.FOLD / 2, pair.point(side, ed.rows.row(line))[1])
        assert not unlevel(a, b) and pair.tops[0] == pair.tops[1], (name, 'level in the frame of the click')
        assert pair.lag() <= 1
        return ed.rows.folded(line)

    assert toggle(0, 'both') == 8 and not b.rows.runs
    assert a.rows.row(a.doc.lines - 1) == plain[0][-1], 'the other side still shows them: nothing below moves'
    assert toggle(1, 'both') == 8 and a.rows.count == b.rows.count == len(layout(old, new)) - 8, 'folded on both: the rows close up'
    assert toggle(0, 'both') == 0 and toggle(1, 'both') == 0
    # Inside the changed run, whose two sides are of different length.
    assert toggle(1, 'came') == 12
    assert toggle(0, 'gone') == 6
    assert toggle(0, 'gone') == 0 and toggle(1, 'came') == 0
    assert [[ed.rows.row(line) for line in range(ed.doc.lines)] for ed in pair.pair] == plain, 'expanded again: as before'
    # From the keyboard.
    pair.put(1, 9, 4)
    pair.keys((glfw.KEY_MINUS, CTRL))
    assert b.rows.runs == 1 and not a.rows.runs and not unlevel(a, b) and pair.lag() <= 1 and pair.in_sight(1)
    pair.keys((glfw.KEY_EQUAL, CTRL))
    assert not b.rows.runs and not unlevel(a, b) and pair.lag() <= 1 and pair.in_sight(1)
    assert pair.texts == (old, new)


def test_the_callers_folds_keep_the_rows_level(pair):
    (i, j, _, _), (_, _, p, q) = longest('delete'), longest('insert')
    pair.folds = [(i, j - 1)], [(p, q - 1)]
    pair.frame()
    assert not unlevel(*pair.pair) and pair.lag() <= 1
    assert pair.pair[0].rows.count == len(layout(OLD, NEW)) - (j - i - 1) - (q - p - 1), 'each long run closes to one row on both sides'
    pair.folds = None, None
    pair.frame()
    assert not unlevel(*pair.pair) and pair.lag() <= 1 and pair.pair[0].rows.count == len(layout(OLD, NEW))


def test_the_callers_folds_can_move_to_other_lines(open_pair):
    text = '\n'.join(f'line_{n} = {n}' for n in range(60))
    pair = open_pair(text, text)
    for ranges in ([(5, 9)], [(12, 16)]):       # as many rows hidden, elsewhere
        pair.folds = ranges, None
        pair.frame()
        pair.settle()
        assert pair.pair[0].rows.closed(1) == ranges and not unlevel(*pair.pair), ranges


def test_nothing_runs_once_settled(pair):
    pair.put(0, 40)
    pair.keys(glfw.KEY_ENTER)
    pair.frame((600., 200.), wheel=-3)
    pair.settle()
    calls = []
    for name in ('wake', 'wake_next', 'invalidate_id'):
        setattr(pair.cache, name, lambda node, name=name: calls.append((name, node)))
    pair.requests.clear()
    runs, state = pair.cache.executor.runs, (pair.tops, [ed.tick for ed in pair.pair], [ed.rows.spacers for ed in pair.pair])
    for _ in range(60):
        pair.frame()
        assert not pair.bodies and not calls and not pair.requests and not pair.cache.later and not pair.cache.woken
    assert pair.cache.executor.runs == runs, 'no view ran'
    assert state == (pair.tops, [ed.tick for ed in pair.pair], [ed.rows.spacers for ed in pair.pair])


@pytest.mark.parametrize('both', (False, True))
def test_turning_it_off_frees_the_panes_and_on_levels_them_again(pair, both):
    a, b = pair.pair
    below = longest('insert')[0] + 10
    while a.rows.line(int(pair.tops[0] // a.lh)) < below:
        pair.frame((200., 200.), wheel=-1)
    pair.settle()
    lines = [ed.rows.line(int(top // ed.lh)) for ed, top in zip(pair.pair, pair.tops)]
    pair.shared = False
    pair.frame()
    assert not a.rows.spacers and not b.rows.spacers and (a.rows.count, b.rows.count) == (a.doc.lines, b.doc.lines)
    pair.frame()
    assert [ed.rows.line(int(top // ed.lh)) for ed, top in zip(pair.pair, pair.tops)] == lines, 'each keeps its top line'
    was = pair.tops
    pair.frame((600., 200.), wheel=-2)
    pair.frame()
    assert pair.tops == (was[0], was[1] + 80.) and not (pair.blank(0) or pair.blank(1)), 'only the pane under the pointer moves'
    if both:
        pair.frame((200., 200.), wheel=-6)
    pair.click(*pair.point(0, int(pair.tops[0] // a.lh) + 9))
    tops = [ed.rows.line(int(top // ed.lh)) for ed, top in zip(pair.pair, pair.tops)]
    assert a.focused and pair.in_sight(0)
    pair.shared = True
    pair.frame()
    assert not unlevel(a, b) and pair.tops[0] == pair.tops[1]
    kept = [ed.rows.line(int(pair.tops[0] // ed.lh)) == line for ed, line in zip(pair.pair, tops)]
    assert kept == [True, False], 'the pane with the keyboard keeps its top line, whichever scrolled since'
    assert pair.lag() <= 1 and pair.texts == (OLD, NEW)


def test_the_next_and_previous_change_come_into_view_on_both_sides(pair):
    codes = [code for code in SequenceMatcher(None, OLD.split('\n'), NEW.split('\n')).get_opcodes() if code[0] != 'equal']
    a, b = pair.pair
    seen = []
    for step in (1,) * len(codes) + (-1,) * len(codes):
        aligned_rows.jump(pair.cache, pair.result, step)
        pair.frame()
        pair.frame()
        assert pair.whole()
        seen.append(pair.tops[0])
    forward, back = seen[:len(codes)], seen[len(codes):]
    assert forward == sorted(forward) and back == sorted(back, reverse=True)
    for _, i, j, p, q in codes:
        row = min(a.rows.row(i) if j > i else a.rows.before(i), b.rows.row(p) if q > p else b.rows.before(p))
        assert any(0 <= row * a.lh - top < TALL for top in (0., *forward))
