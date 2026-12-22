"""Links (core/rendering/gui_links.py): what a body says it shows, how long that holds, and which places
are paired where the window presents (hidden window, a draw list that records)."""
import pytest
import meltygui_imgui as imgui

from editor_host import Host
from meltygui.core.rendering import gui_links
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.model.source_model import Source
from meltygui.rust import link, place
from meltygui.view.common.dict_view import GAP
from meltygui.view.common.editor_view import draw_editor
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP     # a collection's row at the font of the test's ImGui context
SIZE = 100.                             # a view of `pair`: `one` stands at x 0, `two` at x 200
AWAY = (-100., -100.)
RED = (1., 0., 0.)
TEXT = 'gain = 0.5\nrate = 0.5\n\nclass Knobs:\n    rate = 0.5\n'


class Ink:
    """The draw list `gui_links.draw` is given: `ends` are the framed boxes, `ribbons` the bands."""

    flags = 0

    def __init__(self):
        self.ends, self.colors, self.lines, self.clips = [], [], [], 0

    def add_rect_filled(self, *_):
        pass

    ribbons = property(lambda self: len(self.lines) // 2)

    def push_clip_rect(self, *_):
        self.clips += 1

    def pop_clip_rect(self):
        self.clips -= 1

    def add_quad_filled(self, *_):
        pass

    def add_polyline(self, points, *_):
        self.lines.append(points)

    def add_rect(self, left, top, right, bottom, color, *_):
        self.ends.append((left + 1, top, right - 1, bottom))
        self.colors.append(color[:3])


@gui
def side(input_value: tuple):
    for said in input_value:
        link(*said)


@gui
def pair(one=(), two=()):
    """Two views side by side, each saying the links it is given; None: that view is not there."""
    for at, said in enumerate((one, two)):
        if said is not None:
            side(said, name=('one', 'two')[at], left=at * 2 * SIZE, top=0., width=SIZE, height=SIZE)


@pytest.fixture
def show():
    hosts = []

    def make(view, **arguments):
        hosts.append(Host(view, **{'name': 'host', 'left': 0., 'top': 0., 'width': 800., 'height': 400., **arguments}))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.fixture
def source():
    made = Source(TEXT)
    made.tree.keys()
    made.settle()
    len(made.tree)
    yield made
    made.close()


def draw(host, pointer=AWAY):
    """What the links of `host` put on the window with the pointer there."""
    imgui.get_io().mouse_pos = pointer
    imgui.get_io().key_alt = False
    ink = Ink()
    gui_links.draw(host.cache, ink, (0., 0.))
    assert ink.clips == 0
    return ink


def said(host):
    """{the name of a view: the tokens it is held to show}."""
    calls = host.cache.invocations
    return {calls[node][1].get('name') if node in calls else None: [token for token, _, _ in found[1:]]
            for node, found in host.cache.links.items()}


# --- tokens ---

def test_place_is_the_container_and_the_key():
    data = {'a': 1, 'b': 1}
    assert place(data, 'a') == place(data, 'a') != place(data, 'b')
    assert place(data, 'a') != place(dict(data), 'a')
    assert place([1, 1], 0) != place([1, 1], 1)


def test_place_of_a_source_is_the_source_and_the_path(source):
    tree = source.tree
    assert place(tree, 'rate') == place(source, 'rate') == (source, ('rate',))
    assert place(tree['Knobs'], 'rate') == (source, ('Knobs', 'rate'))


def test_place_asks_only_a_container_that_names_its_items():
    class Config(dict):
        __getattr__ = dict.__getitem__              # its attributes are its keys: `__link__` is a KeyError

    data = Config(a=1)
    assert place(data, 'a') == (id(data), 'a')


# --- where a value stands in the text ---

def test_span_tells_identical_literals_apart(source):
    span = source.grown.span
    found = [span(('gain',)), span(('rate',)), span(('Knobs', 'rate'))]
    assert len(set(found)) == 3 and [source.text[low:high] for low, high in found] == ['0.5'] * 3
    assert [source.text.count('\n', 0, low) for low, _ in found] == [0, 1, 4]


@pytest.mark.parametrize('path', [('rate',), ('Knobs', 'rate')])
def test_span_follows_edits_without_a_reading(source, monkeypatch, path):
    monkeypatch.setattr(source, 'ask', lambda *_, **__: None)
    tree, read = source.grown, source.version
    shown = lambda: source.text[slice(*tree.span(path))]
    source.splice(0, 0, '# é\n')                                    # before it
    assert shown() == '0.5'
    low, _ = tree.span(path)
    source.splice(low + 2, low + 2, '7')                            # inside it
    assert shown() == '0.75'
    source.splice(*tree.span(path), '12.25')                        # all of it
    assert shown() == '12.25'
    source.splice(len(source.text), len(source.text), 'more = 1\n')  # after it
    assert shown() == '12.25' and source.text[:tree.span(path)[0]].endswith('rate = ')
    assert tree.version == read < source.head


def test_span_of_what_the_text_has_not(source, monkeypatch):
    span = source.grown.span
    assert span(('gone',)) is span(('Knobs', 'gone')) is span(('gone', 'rate')) is None
    monkeypatch.setattr(source, 'ask', lambda *_, **__: None)
    source.splice(span(('gain',))[1], span(('gain',))[1], '5')      # at its end: a reading has to say whose it is
    assert span(('gain',)) is None and span(('rate',)) is not None


# --- how long a link holds ---

def test_a_run_replaces_the_links_of_the_last(show):
    host = show(pair, one=(('a',), ('b',)), two=(('a',),))
    assert said(host) == {'one': ['a', 'b'], 'two': ['a']}
    draw(host)
    host.frame(one=(('c',),))
    assert said(host) == {'one': ['c'], 'two': ['a']}
    draw(host)
    host.frame()                                                    # nothing ran: they hold
    draw(host)
    assert said(host) == {'one': ['c'], 'two': ['a']}


@pytest.mark.parametrize('silent', [(), None], ids=['says nothing', 'retired'])
def test_links_are_dropped_with_their_run(show, silent):
    host = show(pair, one=(('a',),), two=(('a',),))
    assert draw(host, (50., 50.)).ribbons == 1
    host.frame(two=silent)
    ink = draw(host, (50., 50.))
    assert said(host) == {'one': ['a']} and not ink.ribbons and not ink.ends


@pytest.mark.xfail(reason='known limit: a second run without a link, before the first drawing, is not seen (gui_links.draw)', strict=True)
def test_links_are_dropped_when_the_view_ran_twice_before_a_present(show):
    host = show(pair, one=(('a',),), two=(('a',),))
    host.frame(two=())                                              # no draw between the two runs
    draw(host)
    host.frame()
    draw(host)
    assert said(host) == {'one': ['a']}


def test_a_view_that_closes_on_a_click_takes_its_links_along(show):
    shut = []

    @gui
    def part(input_value: int, event=None):
        link('a')
        return event.left_mouse_down(), input_value

    @gui(use_cache=False)
    def root():
        if not shut and part(1, name='part', left=0., top=0., width=SIZE, height=SIZE)[0]:
            shut.append(True)

    host = show(root)
    for down in (False, True, False):                               # the release runs `part`, then the root is without it
        host.frame((50., 50.), down)
        draw(host, (50., 50.))
    assert shut and not host.cache.links


# --- what is paired ---

def test_one_dict_in_two_collections_is_linked_row_by_row(show):
    data = {'a': 5, 'b': 5, 'inner': {'a': 5}}

    @gui
    def both():
        for at, name in enumerate(('first', 'second')):
            draw_any(data, name=name, expand=2, left=at * 300., top=0., width=200., height=200.)

    host = show(both)
    tokens = said(host)
    rows = [place(data, 'a'), place(data, 'b'), place(data, 'inner'), place(data['inner'], 'a')]
    assert tokens['first'] == tokens['second'] == rows
    for row in range(4):
        ink = draw(host, (100., (row + .5) * ROW))
        assert ink.ribbons == 1
        assert ink.ends == [(0., row * ROW, 200., (row + 1) * ROW), (300., row * ROW, 500., (row + 1) * ROW)]
    assert not draw(host).ends


def test_a_row_of_the_tree_is_linked_to_its_literal_in_the_editor(show, source):
    @gui
    def both():
        draw_editor(source, name='text', left=0., top=0., width=300., height=200.)
        draw_any(source, name='tree', expand=2, left=400., top=0., width=200., height=200.)

    host = show(both)
    tops = []
    for row in (0, 1, 3):                                           # gain, rate, Knobs.rate
        ink = draw(host, (500., (row + .5) * ROW))
        assert ink.ribbons == 1 and ink.ends[1][:2] == (400., row * ROW)
        left, top, right, bottom = ink.ends[0]
        assert 0. < left < right < 300. and bottom > top
        tops.append(top / (bottom - top))
    assert tops == pytest.approx([0., 1., 4.])                      # each on its own line, the three literals being equal


def relation(show):
    """The module's own example: two texts, and a coloured link between lines of them that is no end itself."""
    where = lambda part: (0., part[0] * 10., 50., len(part) * 10.)
    return show(pair, one=(('old', where), ((('old', range(1, 3)), ('new', range(2, 6))), (), RED)), two=(('new', where),))


def test_a_relation_finds_its_parts_and_shows_no_end_itself(show):
    ink = draw(relation(show), (10., 15.))
    assert ink.ribbons == 1 and ink.ends == [(0., 10., 50., 30.), (200., 20., 250., 60.)]


def test_a_coloured_relation_is_drawn_without_the_pointer(show):
    ink = draw(relation(show))
    assert ink.ribbons == 1 and ink.colors == [RED, RED]


def test_alt_keeps_the_lit_link_while_the_pointer_is_elsewhere(show):
    host = show(pair, one=(('a',), ('b',)), two=(('a',), ('b',)))
    assert draw(host, (50., 50.)).ribbons == 2                      # over both ends of the left view
    imgui.get_io().key_alt = True
    ink = Ink()
    imgui.get_io().mouse_pos = AWAY
    gui_links.draw(host.cache, ink, (0., 0.))
    assert ink.ribbons == 2                                         # held
    assert draw(host).ribbons == 0                                  # Alt released, the pointer away


def test_a_relation_joins_each_further_place_to_the_first(show):
    where = lambda part: (0., part * 10., 50., 10.)
    host = show(pair, one=(('code', where),), two=(((('code', 1), ('code', 4), ('code', 7)), (0., 0., 100., 10.)),))
    ink = draw(host, (250., 5.))                                    # over the row that is made from two others
    assert ink.ribbons == 3                                         # row to its code, each origin to that
    assert ink.colors == [gui_links.TINT] * 2 + [gui_links.FLOW] * 2


def test_a_value_read_into_a_variable_is_linked_only_where_the_view_says_so(show):
    """The limit: a number has no identity, so a view of `data['gain']` passed on by value shows nothing of where it came from."""
    from meltygui.view.common.value_view import draw_float
    data = {'gain': .5, 'bias': .5}

    @gui
    def told(input_value: float, of=None):
        link(of)

    @gui
    def both(say=False):
        draw_any(data, name='data', left=0., top=0., width=200., height=200.)
        gain = data['gain']
        draw_float(gain, name='plain', left=300., top=0., width=100., height=20.)
        told(gain, name='told', of=place(data, 'gain'), left=300., top=40., width=100., height=20.)

    host = show(both)
    assert draw(host, (350., 10.)).ribbons == 0                     # the stock view of the variable: nothing
    assert draw(host, (350., 50.)).ribbons == 1                     # the view that names the place
    assert draw(host, (100., .5 * ROW)).ends == [(0., 0., 200., ROW), (300., 40., 400., 60.)]


def test_a_coloured_end_is_drawn_without_the_pointer(show):
    ink = draw(show(pair, one=(('a', None, RED),), two=(('a',),)))
    assert ink.ribbons == 1 and ink.colors == [RED, RED]


def test_equal_tuples_of_one_dict_are_not_linked(show):
    data = {'inner': (4, 8), 'outer': (4, 8)}                       # Python folds the two literals into one object
    host = show(draw_any, input_value=data, name='data', expand=2, width=200., height=200.)
    assert not draw(host, (100., 1.5 * ROW)).ends                   # inner[0] is edited apart from outer[0]


def test_a_part_that_is_nowhere_is_no_end(show):
    host = show(pair, one=(('model', lambda part: None),), two=((('model', 'part'),),))
    assert not draw(host, (50., 50.)).ends                          # not the whole of the view that was asked


def test_a_part_out_of_sight_to_the_right_stays_at_the_edge_of_its_view(show):
    host = show(pair, one=(('a', (500., 0., 20., 10.)),), two=(('a',),))
    ends = sorted(draw(host, (250., 50.)).ends)
    assert ends == [(100., 0., 100., 10.), (200., 0., 300., 100.)]


@pytest.mark.parametrize('token', ['text', 7, None, (), ('model',), ('model', 1, 'rest'), frozenset({1})], ids=repr)
def test_a_token_of_any_shape(show, token):
    asked = []
    host = show(pair, one=((token,), ('model', lambda part: asked.append(part) or (0., 0., 9., 9.))), two=((token,),))
    ink = draw(host, (250., 50.))
    assert len(ink.ends) == 2 and ink.ribbons == 1 and asked == []  # no (model, part): nobody is asked


def test_an_unhashable_token_does_not_stop_the_window(show):
    host = show(pair, one=(('a',),), two=(('a',),))
    try:
        host.frame(one=((['a'],),))
    except TypeError:
        pass                                                        # its body says so: fine
    draw(host)


def test_the_pointer_on_an_edge_is_over_one_of_two_neighbours(show):
    parts = (('a', (0., 0., 50., 20.)), ('b', (0., 20., 50., 20.)))
    host = show(pair, one=parts, two=parts)
    top = lambda x, y: [end[1] for end in draw(host, (x, y)).ends]
    assert top(0., 0.) == [0., 0.] and top(49., 19.5) == [0., 0.]
    assert top(0., 20.) == [20., 20.]                               # the shared edge is the lower one's
    assert top(0., 40.) == top(50., 10.) == []


def test_a_part_of_no_size_is_an_end_but_never_under_the_pointer(show):
    host = show(pair, one=(('a', (10., 10., 0., 0.)),), two=(('a',),))
    assert not draw(host, (10., 10.)).ends
    assert draw(host, (250., 50.)).ends == [(10., 10., 10., 10.), (200., 0., 300., 100.)]


# --- a window without links ---

def test_a_window_without_links_does_no_link_work(show, monkeypatch):
    calls = []
    monkeypatch.setattr(gui_links, 'draw', lambda *_: calls.append(1))
    host = show(pair)

    def present():
        with host.cache.capture_frame():
            host.cache.present((0., 0.))

    present()
    assert host.cache.links == {} and calls == []
    host.frame(one=(('a',),))
    present()
    assert calls == [1]


def test_a_link_from_an_immediate_root_is_nothing(show):
    @gui(use_cache=False)
    def root():
        link('a')

    assert show(root).cache.links == {}
    link('a')                                                       # and outside of any window
