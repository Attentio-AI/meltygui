"""`shown(value)`: a view that relates the views a value is drawn in (core/rendering/gui_shown.py)."""
import pytest

from editor_host import Host
from meltygui import gui
from meltygui.core.rendering.gui_shown import shown, shows


class Thing:
    pass


@pytest.fixture
def scene():
    runs, seen = {'card': 0, 'link': 0, 'other': 0}, {}
    things = Thing(), Thing()

    @gui
    def card(input_value, note: list, tick=0):
        runs['card'] += 1

    @gui
    def other(input_value):
        runs['other'] += 1

    @gui
    def link(input_value, second=None):
        runs['link'] += 1
        seen['first'], seen['second'] = shown(input_value, card), shown(second)
        seen['places'] = [item.place() for item in seen['first'] + seen['second']]

    @gui
    def root(input_value, tick=0, shift=0., linked=True, floating=False):
        card(things[0], name='a', tick=tick, left=10. + shift, top=20., width=100., height=50.)
        if linked:
            link(things[0], things[1], name='link', left=200., top=5., width=40., height=300.)
        card(things[1], name='b', left=300., top=40., width=120., height=60.)
        other(things[1], name='c', left=300., top=140., width=120., height=60.)
        if floating:
            card(things[0], name='w', melty_window=True, initial={'left': 50., 'top': 220., 'width': 90., 'height': 40.})

    host = Host(root, input_value=None, name='root', left=0., top=0., width=600., height=400.)
    host.runs, host.seen, host.things = runs, seen, things
    yield host
    host.close()


def test_the_asker_finds_the_views_of_each_value_in_its_own_coordinates(scene):
    scene.frame()
    first, second = scene.seen['first'], scene.seen['second']
    # `card` draws the first value; the second is drawn by a card and by `other`. The asker is left out of both.
    assert len(first) == 1 and len(second) == 2
    assert (first[0].left, first[0].top, first[0].width, first[0].height) == (-190., 15., 100., 50.)
    assert sorted((item.left, item.top) for item in second) == [(100., 35.), (100., 135.)]
    # A parameter the view holds is read by name.
    assert first[0].tick == 0 and first[0].note == []


def test_the_asker_runs_after_a_shown_view_ran_once_and_in_that_frame(scene):
    scene.frame()
    scene.frame()
    runs = dict(scene.runs)
    scene.frame()
    assert scene.runs == runs                                   # idle: nothing runs
    scene.cache.executor.end_frame()                            # (the host presents here: runs are counted per frame)
    scene.frame(tick=1)                                         # the first card runs for its argument
    assert scene.runs['card'] == runs['card'] + 1 and scene.runs['link'] == runs['link'] + 1
    assert scene.cache.executor.end_frame() is None             # no view ran twice in the frame
    scene.frame()
    assert scene.runs['link'] == runs['link'] + 1               # and it settles


def test_the_asker_runs_when_a_shown_view_moves_appears_or_goes(scene):
    scene.frame()
    scene.frame()
    runs = scene.runs['link']
    scene.frame(shift=30.)                                      # moved without running
    scene.frame()
    assert scene.runs['link'] == runs + 1 and scene.seen['first'][0].left == -160.


def test_a_floating_window_on_the_value_is_found_when_it_opens(scene):
    scene.frame()
    scene.frame()
    runs = scene.runs['link']
    scene.frame(floating=True)
    scene.frame()
    assert scene.runs['link'] == runs + 1
    assert sorted((item.width, item.height) for item in scene.seen['first']) == [(90., 40.), (100., 50.)]


def test_a_view_that_stops_asking_is_forgotten(scene):
    scene.frame()
    assert scene.cache.asking
    scene.frame(linked=False)
    scene.frame()
    assert not scene.cache.asking


# --- parts: two views of one dict by different authors, a third that pairs their parts by key --------------------
@pytest.fixture
def panels():
    data, seen, runs = {'gain': 12, 'bias': 12}, {}, {'third': 0}

    @gui
    def field(input_value):
        pass

    @gui
    def fields(input_value):
        """Its parts are views: named by the `name=` each call has anyway."""
        for row, key in enumerate(input_value):
            field(input_value[key], name=key, left=0., top=row * 30., width=80., height=24.)

    @gui(listen=())
    def bars(input_value, only=None):
        """Its parts are painted, in the other order: it says where each one is."""
        for row, key in enumerate(reversed(input_value)):
            if only is None or key == only:
                shows(key, 10., row * 20., 50., 16.)

    @gui(listen=())
    def third(input_value):
        runs['third'] += 1
        a, b = shown(input_value, fields)[0], shown(input_value, bars)[0]
        seen.update(a=a, b=b, pointed=(a.pointed, b.pointed), wheel=(a.wheel, b.wheel),
                    pairs={key: (part.top, b.part(key) and b.part(key).top) for key, part in a.parts().items()})

    @gui
    def root(input_value, only=None, over=False):
        fields(data, name='fields', left=20., top=40., width=100., height=100.)
        bars(data, name='bars', only=only, left=300., top=10., width=100., height=100.)
        # Drawn over both, and it only paints: the pointer goes through it to them.
        third(data, name='third', left=0., top=0., width=600. if over else 5., height=400. if over else 5.)

    host = Host(root, input_value=None, name='root', left=0., top=0., width=600., height=400.)
    host.seen, host.data, host.runs = seen, data, runs
    host.frame()
    yield host
    host.close()


def test_parts_are_paired_by_key_when_their_values_tie_and_their_order_differs(panels):
    # Both show 12. 'gain' is the first row of one view and the second of the other.
    assert panels.seen['pairs'] == {'gain': (40., 30.), 'bias': (70., 10.)}
    assert panels.seen['a'].part('gain').width == 80. and panels.seen['b'].part('gain').height == 16.


def test_what_a_run_says_it_shows_replaces_what_the_run_before_said(panels):
    panels.frame(only='bias')
    panels.frame()
    assert panels.seen['pairs'] == {'gain': (40., None), 'bias': (70., 10.)}


@pytest.mark.parametrize('over', [False, True])
def test_the_asker_is_told_which_part_the_pointer_is_on(panels, over):
    panels.frame(over=over)
    panels.frame()
    runs = panels.runs['third']
    panels.frame((30., 80.))                                    # on the second field: a view named 'bias'
    panels.frame()
    assert panels.seen['pointed'] == ('bias', None) and panels.runs['third'] == runs + 1
    panels.frame((40., 85.))                                    # still on it: nothing to tell
    panels.frame()
    assert panels.runs['third'] == runs + 1
    panels.frame((320., 35.))                                   # on the box the other view painted 'gain' in
    panels.frame()
    assert panels.seen['pointed'] == (None, 'gain')


def test_a_wheel_turned_over_a_shown_view_reaches_the_asker_in_that_frame(panels):
    panels.frame((30., 80.))
    panels.frame()
    runs = panels.runs['third']
    panels.frame((30., 80.), wheel=-2.)
    assert panels.seen['wheel'] == (-2., 0.) and panels.runs['third'] == runs + 1
    panels.frame()
    assert panels.cache.imgui_input.turned is None and panels.runs['third'] == runs + 1


def test_of_two_copies_of_a_panel_the_asker_is_shown_its_own_first():
    data, seen = {'gain': 12}, {}

    @gui
    def meter(input_value):
        pass

    @gui
    def reader(input_value, name=''):
        seen[name] = [item.node for item in shown(input_value, meter)]

    @gui
    def panel(input_value, name=''):
        meter(input_value, name='meter', left=0., top=0., width=50., height=20.)
        reader(input_value, name=name, left=60., top=0., width=50., height=20.)

    @gui
    def root(input_value):
        panel(data, name='one', left=0., top=0., width=200., height=50.)
        panel(data, name='two', left=0., top=100., width=200., height=50.)

    host = Host(root, input_value=None, name='root', left=0., top=0., width=600., height=400.)
    host.frame()
    parent = host.cache.graph.parent
    assert len(seen['one']) == len(seen['two']) == 2 and seen['one'] == seen['two'][::-1]
    assert parent(seen['one'][0]) != parent(seen['two'][0])
    host.close()


def test_a_bare_number_has_no_identity_to_ask_by():
    """The counterexample: two plain floats that are equal. `shown` joins on the object a view was passed, and a
    number is its value: asking for 4.0 cannot say which of two results it is. A container and its keys can."""
    seen, results = {}, {'a': 4.0, 'b': 4.0}

    @gui
    def reading(input_value):
        pass

    @gui
    def third(input_value):
        seen['by value'] = len(shown((-2.) * (-2.), reading)), len(shown(2. * 2., reading))
        seen['by key'] = sorted(shown(results)[0].parts())

    @gui
    def table(input_value):
        for row, key in enumerate(input_value):
            reading(input_value[key], name=key, left=0., top=row * 30., width=60., height=20.)

    @gui
    def root(input_value):
        reading((-2.) * (-2.), name='first', left=0., top=0., width=60., height=20.)
        reading(2. * 2., name='second', left=0., top=30., width=60., height=20.)
        table(results, name='table', left=100., top=0., width=100., height=100.)
        third(None, name='third', left=300., top=0., width=20., height=20.)

    host = Host(root, input_value=None, name='root', left=0., top=0., width=600., height=400.)
    host.frame()
    # Whatever the two questions find, they find the same: nothing tells the squares of -2 and 2 apart.
    assert seen['by value'][0] == seen['by value'][1]
    assert seen['by key'] == ['a', 'b']
    host.close()
