"""Links between views (core/rendering/gui_links.py): what is linked, where its ends stand and what a zip
scrolls. The views run on the headless ImGui context, so nothing here needs a window."""
import gc
import random
import time
import weakref
from types import SimpleNamespace

import pytest

from conftest import begin_frame, end_frame
from meltygui import imgui
from meltygui.core.rendering import gui_links
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_links import ADDED, CHANGED, REMOVED, SAME, Address, Lines, Link, Links, Spread, corresponding, link, settle
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_window_prototype import _GuiWindow
from meltygui.editor import links as editor_links
from meltygui.editor.links import changed
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common import dict_view
from meltygui.view.common.editor_view import draw_editor

TEXT = '''first = 4
second = 4

class Knobs:
    level = 7
    class Deep:
        gain = 0.5
'''


@pytest.fixture(autouse=True)
def linked(monkeypatch):
    """The pairs a test links are gone after it."""
    monkeypatch.setattr(gui_links, 'LINKED', [])


class Stage:
    """Frames of `view()` without graphics or input."""

    def __init__(self, view):
        self.view, self.window = view, _GuiWindow(graphics=False)
        self.cache, self.links = self.window.cache, self.window.cache.links
        self.cache.imgui = imgui            # (without graphics a surface has none, and `present` reads the pointer from it)
        self.frame()

    def frame(self):
        imgui.get_io().mouse_pos = (-100, -100)
        begin_frame()
        imgui.begin('links', flags=imgui.WINDOW_NO_SAVED_SETTINGS)
        token = _window.set(self.window)
        self.window.native.begin_frame(scope=('test', 'links'), width=800., cache=self.cache)
        try:
            with self.cache.frame():
                self.view()
            self.cache.flush()
            if self.links.locators:         # as `RetainedGui.present` does, which needs a GL context for the views
                self.links.present(imgui.get_window_draw_list(), (0., 0.))
        finally:
            self.window.native.end_frame()
            _window.reset(token)
            imgui.end()
            end_frame()

    def one(self, kind):
        """The only locator of the module's `Located`."""
        found, = [locator for locator in self.links.locators.values() if isinstance(locator, kind.Located)]
        return found


@pytest.fixture
def stage():
    from meltygui.core.melty import Melty
    from meltygui.core.styling.style_core import ImGuiStyleManager
    kept, stages = Melty.style_manager, []
    if not isinstance(kept, ImGuiStyleManager):
        Melty.style_manager = ImGuiStyleManager()

    def make(view):
        stages.append(Stage(view))
        return stages[-1]
    yield make
    for made in stages:
        made.window.close()
    Melty.style_manager = kept


@pytest.fixture
def source():
    made = []

    def make(text=TEXT):
        made.append(Source(text, 'a.py'))
        return made[-1]
    yield make
    for each in made:
        each.close()


# --- addresses ---------------------------------------------------------------
def test_an_address_is_the_identity_of_its_container_and_the_key():
    one, twin = {'gain': 1}, {'gain': 1}
    assert Address(one, 'gain') == Address(one, 'gain')
    assert Address(one, 'gain') != Address(twin, 'gain') and Address(one, 'gain') != Address(one, 'level')
    assert Address(one, Lines(1, 2)) == Address(one, Lines(1, 2))
    held = {Address(one, 'gain'): 'row'}
    assert held[Address(one, 'gain')] == 'row' and Address(twin, 'gain') not in held


# --- what corresponds --------------------------------------------------------
def test_changed_lines_of_two_texts(source):
    old = source('a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n')
    new = source('a = 1\nb = 20\nc = 3\nextra = 9\nd = 4\n')
    pairs = changed(old, new)
    assert [(a.key, b.key, kind) for a, b, kind in pairs] == [
        (Lines(1, 2), Lines(1, 2), CHANGED), (Lines(3, 3), Lines(3, 4), ADDED), (Lines(4, 5), Lines(5, 5), REMOVED)]
    assert all(a.subject is old and b.subject is new for a, b, _ in pairs)
    assert changed(old, new) is pairs
    epoch = gui_links.EPOCH[0]
    new.splice(0, 0, 'top = 0\n')
    again = changed(old, new)
    assert again is not pairs and gui_links.EPOCH[0] > epoch        # (held links are read again)
    assert [(a.key, b.key, kind) for a, b, kind in again] == [
        (Lines(0, 0), Lines(0, 1), ADDED), (Lines(1, 2), Lines(2, 3), CHANGED),
        (Lines(3, 3), Lines(4, 5), ADDED), (Lines(4, 5), Lines(6, 6), REMOVED)]


def test_a_text_in_two_linked_pairs_is_told_apart_in_each(source):
    one, two, three = source('x = 1\n'), source('x = 2\n'), source('x = 3\n')
    into = [changed(one, three), changed(two, three)]               # two texts against one
    assert [changed(one, three)[0][0].subject, changed(two, three)[0][0].subject] == [one, two]
    out = [changed(one, two), changed(one, three)]                  # and one against two
    epoch = gui_links.EPOCH[0]
    assert changed(one, two) is out[0] and changed(one, three) is out[1] and changed(two, three) is into[1]
    assert gui_links.EPOCH[0] == epoch                              # nothing moved: every held link stays


def test_a_linked_pair_does_not_keep_its_texts_alive():
    old, new = Source('a = 1\n', 'a.py'), Source('a = 2\n', 'a.py')
    link(old, new)
    link(old, new)
    assert len(gui_links.LINKED) == 1 and len(list(corresponding())) == 1
    gone = weakref.ref(old), weakref.ref(new)
    old.close(), new.close()
    del old, new
    gc.collect()
    assert [held() for held in gone] == [None, None]
    assert list(corresponding()) == [] and not gui_links.LINKED


def test_two_dicts_are_linked_by_their_keys_at_every_depth():
    old, new = {'a': 1, 'deep': {'x': 1, 'y': 2}, 'gone': 0}, {'a': 1, 'deep': {'x': 1, 'y': 3}, 'came': 0}
    found = {(first, second): kind for first, second, kind in dict_view.matching(old, new)}
    assert found == {(Address(old, 'a'), Address(new, 'a')): SAME, (Address(old, 'deep'), Address(new, 'deep')): SAME,
                     (Address(old['deep'], 'x'), Address(new['deep'], 'x')): SAME,
                     (Address(old['deep'], 'y'), Address(new['deep'], 'y')): CHANGED}


def test_linked_dicts_may_hold_arrays():
    numpy = pytest.importorskip('numpy')
    old, new = {'weight': numpy.zeros(3)}, {'weight': numpy.ones(3)}
    assert [(a.key, kind) for a, _, kind in dict_view.matching(old, new)] == [('weight', CHANGED)]


def test_linked_dicts_may_hold_themselves():
    class Loop(dict):
        reads = 0

        def __iter__(self):
            self.reads += 1
            assert self.reads < 20, 'the same dict is read again and again'
            return super().__iter__()

    old, new = Loop(x=1), Loop(x=2)
    old['me'], new['me'] = old, new
    assert {a.key for a, _, _ in dict_view.matching(old, new)} == {'x', 'me'}


# --- rows --------------------------------------------------------------------
def test_rows_are_the_addresses_of_their_keys(stage):
    data = {'a': {'x': 1, 'deep': {'y': 2}}, 'b': 3, 'c': 4, 'd': 5, 'e': 6, 'f': 7, 'g': 8}
    order = [(data, 'a'), (data['a'], 'x'), (data['a'], 'deep')] + [(data, key) for key in 'bcdefg']      # `deep` is closed
    made = stage(lambda: draw_any(data, name='rows', expand=2, left=0., top=0., width=300., height=63.))
    rows = made.one(dict_view)
    line = rows.line
    assert rows.node in made.links.locators and rows.reach() == len(order) * line - 63.

    def check(scrolled):
        # The rows from where the scroll's bucket begins through the view and a bucket more, in order: a
        # scroll inside the bucket reads nothing again (`BUCKET`), and what is out of sight is not drawn.
        seen = rows.visible(0)
        first = int(scrolled // gui_links.BUCKET * gui_links.BUCKET // line)
        assert len(seen) >= min(int(63. // line), len(order) - first)
        assert seen == [(Address(*order[first + at]), (0., (first + at) * line, 300., line)) for at in range(len(seen))]
    check(0.)
    stamp = rows.stamp()
    assert len(rows.visible(600.)) == len(order)
    rows.scroll_to(4 * line)
    made.frame()
    assert rows.scroll() == (0., 4 * line) and rows.stamp() == stamp
    check(4 * line)
    # Anywhere in the content, in view or not: a row's place does not move with the scroll.
    for at, (subject, key) in enumerate(order):
        assert rows.locate(Address(subject, key)) == ((0., at * line, 300., line), True)
    assert rows.locate(Address(data['a']['deep'], 'y')) is None         # a plain dict does not know what holds it
    assert rows.locate(Address(dict(data), 'b')) is None and rows.locate(Address(data, 'missing')) is None


def test_a_key_in_a_closed_branch_of_the_code_is_found_at_the_nearest_open_row(stage, source):
    code = source()
    knobs = code.tree['Knobs']
    deep = knobs['Deep']
    shut = stage(lambda: draw_any(code, name='shut', expand=1, left=0., top=0., width=300., height=400.)).one(dict_view)
    at = shut.locate(Address(code.tree, 'Knobs'))
    assert at == ((0., 2 * shut.line, 300., shut.line), True)
    assert shut.locate(Address(knobs, 'level')) == (at[0], False) == shut.locate(Address(deep, 'gain'))
    half = stage(lambda: draw_any(code, name='half', expand=2, left=0., top=0., width=300., height=400.)).one(dict_view)
    assert half.locate(Address(knobs, 'level')) == ((0., 3 * half.line, 300., half.line), True)
    assert half.locate(Address(deep, 'gain')) == ((0., 4 * half.line, 300., half.line), False)
    full = stage(lambda: draw_any(code, name='full', expand=3, left=0., top=0., width=300., height=400.)).one(dict_view)
    assert full.locate(Address(deep, 'gain')) == ((0., 5 * full.line, 300., full.line), True)


# --- text and rows -----------------------------------------------------------
def test_each_literal_is_linked_to_its_own_row_and_followed_through_edits(stage, source):
    code, state = source(), EditorState()

    def both():
        draw_editor(code, name='text', state=state, left=0., top=0., width=400., height=400., fold_defaults=False)
        draw_any(code, name='rows', expand=2, left=400., top=0., width=400., height=400.)

    made = stage(both)
    text, rows = made.one(editor_links), made.one(dict_view)
    ed = text.ed

    def ends():
        return {found.a.key: (found.ra, found.rb, found.exact, found.kind) for found in made.links.between(text, rows)}

    def literal(line, column, width=1):
        return ed.x(line, column), line * ed.lh, width * ed.cw, ed.lh

    def row(at):
        return 0., at * rows.line, 400., rows.line

    before = ends()
    assert before['first'] == (literal(0, len('first = ')), row(0), True, SAME)
    assert before['second'] == (literal(1, len('second = ')), row(1), True, SAME)       # the same text, another row
    assert before['level'] == (literal(4, len('    level = ')), row(3), True, SAME)
    assert before['gain'][1:3] == (row(4), False)                                       # its branch is closed
    assert made.links.between(text, rows) is made.links.between(text, rows)             # nothing moved: held

    code.splice(0, 0, '# one\n# two\n\n')
    made.frame()                                # the tree is not read again yet
    for _ in range(2):
        moved = ends()
        assert moved['first'] == (literal(3, len('first = ')), row(0), True, SAME)
        assert moved['second'] == (literal(4, len('second = ')), row(1), True, SAME)
        assert [end[1] for end in moved.values()] == [end[1] for end in before.values()]
        code.settle()                           # and once it is
        made.frame()

    at = code.text.index('4')
    code.splice(at, at + 1, '425')              # the literal itself, typed in
    made.frame()
    assert ends()['first'][:2] == (literal(3, len('first = '), 3), row(0))


def test_idle_frames_run_nothing_and_a_view_that_is_gone_is_forgotten(stage, source):
    code, state, shown, asked = source(), EditorState(), [True], []

    def both():
        draw_editor(code, name='text', state=state, left=0., top=0., width=400., height=400., fold_defaults=False)
        if shown[0]:
            draw_any(code, name='rows', expand=2, left=400., top=0., width=400., height=400.)

    made = stage(both)
    code.settle()
    for _ in range(4):
        made.frame()
    text, rows = made.one(editor_links), made.one(dict_view)
    held, runs = made.links.between(text, rows), made.cache.executor.runs
    made.cache.request_frame = lambda: asked.append(True)
    for _ in range(4):
        made.frame()
    assert made.cache.executor.runs == runs and not asked and made.links.between(text, rows) is held
    shown[0] = False
    made.frame()
    assert list(made.links.locators.values()) == [text] and not made.links.found


# --- the shared layout -------------------------------------------------------
def test_rows_settle_near_their_targets_without_overlapping():
    assert settle([30., 100., 200.], 20.) == [30., 100., 200.]
    assert settle([100., None, None, 300.], 20.) == [100., 120., 140., 300.]        # no target: under the row above
    assert settle([100., 100.], 20.) == [90., 110.]                                 # the same place: they straddle it
    assert settle([100., None, 100.], 20.) == [80., 100., 120.]
    assert settle([-50., 0., 0.], 20.) == [0., 20., 40.]                            # nothing above 0
    assert settle([None, None], 20.) == [0., 20.] and settle([], 20.) == []
    pick = random.Random(5)
    for _ in range(300):
        tops = settle([pick.choice((None, pick.uniform(-50., 400.))) for _ in range(pick.randint(1, 20))], 20.)
        assert tops[0] >= 0. and all(below - above >= 20. - 1e-6 for above, below in zip(tops, tops[1:]))


def test_rows_laid_out_by_the_text_stand_level_with_their_literals(stage, source):
    code, state = source('# top\n\nfirst = 4\n\n\n\nsecond = 4\n\n\n\nthird = 1\nfourth = 2\n'), EditorState()

    def both():
        draw_editor(code, name='text', state=state, left=0., top=0., width=400., height=400., fold_defaults=False)
        draw_any(code, name='rows', left=400., top=0., width=400., height=400.)

    made = stage(both)
    text, rows = made.one(editor_links), made.one(dict_view)
    high = text.ed.lh
    assert rows.line > high and rows.tops is None

    def middles():
        return [rows.locate(Address(code.tree, key))[0][1] + rows.line * .5 for key in ('first', 'second', 'third', 'fourth')]

    def level(first):
        # Two rows are taller than two lines: the last two stand around the middle of theirs.
        low, near = (first + 8.5) * high, rows.line * .5
        return pytest.approx([(first + .5) * high, (first + 4.5) * high, low + high * .5 - near, low + high * .5 + near])

    own = middles()
    assert own == [(at + .5) * rows.line for at in range(4)]
    made.links.spreads[rows.node] = Spread(text.node, time.monotonic() - 1.)        # its glide is over
    made.cache.wake(rows.node)
    made.frame()
    assert len(rows.tops) == 4 and middles() == level(2)
    code.splice(0, 0, '# one\n# two\n')         # lines above: `present` sees the text move, the rows are laid in the next frame
    made.frame()
    made.frame()
    assert middles() == level(4)
    made.links.spreads.clear()
    made.cache.wake(rows.node)
    made.frame()
    assert rows.tops is None and middles() == own


class Pane:
    """A locator of nothing but its scroll and the places it is given (`shut` only stands in for a closed branch)."""

    def __init__(self, node, reach, places=()):
        self.node, self.y, self.far, self.places = node, 0., reach, dict(places)
        self.runs = 0

    def stamp(self):
        return self.runs

    def scroll(self):
        return 0., self.y

    def reach(self):
        return self.far

    def scroll_to(self, y):
        self.y, self.runs = y, self.runs + 1

    def visible(self, margin):
        return [(address, rect) for address, rect in self.places.items() if address.key.__class__ is not Lines]

    def locate(self, address):
        found = self.places.get(address)
        return None if found is None else (found, address.key != 'shut')

    def focus(self):
        return None


def surface():
    """What `Links` asks of its surface to level two views 200 pixels high."""
    return Links(SimpleNamespace(graph=SimpleNamespace(rect=lambda node: (0., 0., 100., 200.)), uniques={1: 'one', 2: 'two'},
                                 request_frame=None))


def zipped():
    """Two zipped panes: three things 20 high, at 100, 200, 300 in the first and at 90, 290, 390 in the second."""
    thing, links = {}, surface()
    places = [{Address(thing, at): (0., top, 50., 20.) for at, top in enumerate(tops)} for tops in ((100., 200., 300.), (90., 290., 390.))]
    places[0][Address(thing, 'shut')], places[1][Address(thing, 'shut')] = (0., 150., 50., 20.), (0., 0., 50., 20.)
    one, two = Pane(1, 1000., places[0]), Pane(2, 350., places[1])
    links.locator(1, one)
    links.locator(2, two)
    assert [found.exact for found in links.between(one, two)] == [True, True, True, False]
    links.zipped = {links.pair(1, 2)}
    links.track()
    return links, one, two


def test_the_follower_scrolls_level_with_the_middle_of_the_leader():
    links, one, two = zipped()
    # The middle of a pane is 100 below its top. On a thing the two are level edge for edge; between two
    # things the follower covers its own distance while the leader covers the other.
    for scroll, target in ((10., 0.), (60., 100.), (110., 200.), (160., 250.)):
        one.y = scroll
        assert links.level(one, two) == pytest.approx(target)
        links.follow(one, two)
        assert two.y == pytest.approx(target) and links.seen[2] == two.y
    # Before the first link and past the last the level runs on, as far as the follower scrolls.
    one.y = 300.
    assert links.level(one, two) == pytest.approx(390.)
    links.follow(one, two)
    assert two.y == 350.
    one.y = 0.
    assert links.level(one, two) == pytest.approx(-10.)
    links.follow(one, two)
    assert two.y == 0.
    # The other way round.
    two.y = 100.
    assert links.level(two, one) == pytest.approx(60.)
    links.follow(two, one)
    assert one.y == pytest.approx(60.)


def test_nothing_levels_two_views_without_an_exact_link():
    links, one, two = zipped()
    links.found.clear()
    assert links.level(one, two) is None
    links.found[(1, 2)] = (None, [Link(Address({}, 1), Address({}, 1), (0., 0., 1., 1.), (0., 50., 1., 1.), False, SAME)])
    assert links.level(one, two) is None
    links.follow(one, two)
    assert two.y == 0. and not two.runs


def test_a_zip_follows_who_scrolled_and_keeps_the_slack():
    links, one, two = zipped()
    one.y = 60.
    links.track()
    assert (one.y, two.y) == (60., pytest.approx(100.)) and two.runs == 1
    links.track()
    assert two.runs == 1 and one.runs == 0              # the follower's own scroll leads nobody back
    two.y = 130.
    links.track(slip=True)                              # Shift and the wheel: one side alone
    assert one.y == 60.
    one.y = 110.
    links.track()
    assert two.y == pytest.approx(230.)                 # level is 200
    links.zipped.clear()
    one.y = 0.
    links.track()
    assert two.y == pytest.approx(230.)


def test_a_change_is_told_from_the_side_that_is_drawn_first(source):
    old, new = source('a = 1\n'), source('a = 1\nb = 2\n')
    link(old, new)
    upper, lower = (0., 16., 90., 0.), (0., 16., 90., 16.)
    before, after = Pane(1, 0., {Address(old, Lines(1, 1)): upper}), Pane(2, 0., {Address(new, Lines(1, 2)): lower})
    links = surface()
    assert [(found.ra, found.rb, found.kind) for found in links.between(before, after)] == [(upper, lower, ADDED)]
    before.node, after.node = 2, 1
    assert [(found.ra, found.rb, found.kind) for found in links.between(after, before)] == [(lower, upper, REMOVED)]
    other = Pane(3, 0.)
    assert links.between(before, other) == []           # a view of neither text
