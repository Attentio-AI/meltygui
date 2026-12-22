"""Places (core/rendering/places.py): what data is at a point and where a view shows it, asked of
unchanged views through a hidden window (reserved desktop). No view here has code for it."""
import sys
import time

import pytest

from editor_host import Host
from meltygui.core.rendering import places
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.places import ABOVE, BELOW, INSIDE, SHOWN
from meltygui.editor import syntax
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common.dict_view import Tree
from meltygui.view.common.editor_view import draw_editor
from meltygui.view.common.value_view import draw_float, draw_int

TEXT = '''GAIN = 0.5
LEVEL = 0.5
NAME = 'melty'

class Knobs:
    level = 7
    label = 'knob'

def mix(low, amount=0.25):
    return low * amount
'''
SPLIT = 400.           # the editor's width; the tree is to its right


def both(source=None, state=None, rows=None, expand=2, height=560.):
    """The unchanged caller: one source in an editor and in `draw_any`."""
    draw_editor(source, name='source', state=state, left=0., top=0., width=SPLIT, height=height, fold_defaults=False)
    return draw_any(source, name='tree', tree=rows, expand=expand, left=SPLIT, top=0., width=400., height=height)


class Ink:
    """A draw list that counts what is drawn on it."""

    def __init__(self):
        self.drawn = []

    def __getattr__(self, name):
        return lambda *arguments: self.drawn.append((name, arguments))


@pytest.fixture
def show():
    syntax.tools()
    hosts = []

    def make(view=both, text=TEXT, **arguments):
        source = Source(text, 'sample.py')
        host = Host(view, source=source, state=EditorState(), rows=Tree(), **arguments)
        host.source, host.places = source, host.cache.places
        hosts.append(host)
        host.frame()
        return host
    yield make
    for host in hosts:
        host.close()


def hover(host, x, y, ink=None):
    """Move the pointer to a point, as a user does: a link starts when the pointer moves."""
    ink = ink or Ink()
    for at in ((x - 1., y), (x, y)):
        host.frame(position=at)
        host.places.paint(ink, (0., 0.))
    return ink


def editor_of(host):
    return next(node for node, mapper in host.places.mapped.items() if mapper.caret is not None)


def tree_of(host):
    return next(node for node, mapper in host.places.mapped.items() if mapper.caret is None)


def at(host, text, nth=0):
    """A surface point inside the `nth` occurrence of `text` in the editor."""
    ed = host.arguments['state'].editor
    index = -1
    for _ in range(nth + 1):
        index = host.source.text.index(text, index + 1)
    x, y = ed.where(index)
    return x + ed.cw * .5, y + ed.lh * .5


def test_a_literal_in_the_code_is_its_row_in_the_tree(show):
    host = show()
    place, node = host.places.what(*at(host, '0.5'))
    assert node == editor_of(host) and place.keys == ('GAIN',)
    spots = {spot.node: spot for spot in host.places.where(place)}
    row = spots[tree_of(host)]
    assert row.state == SHOWN and row.x == SPLIT and row.y == 0.
    literal = spots[editor_of(host)]
    assert literal.w == pytest.approx(3 * host.arguments['state'].editor.cw)


def test_equal_literals_are_different_places(show):
    host = show()
    first, _ = host.places.what(*at(host, '0.5'))
    second, _ = host.places.what(*at(host, '0.5', 1))
    assert (first.keys, second.keys) == (('GAIN',), ('LEVEL',))
    tree = tree_of(host)
    rows = [next(spot.y for spot in host.places.where(place) if spot.node == tree) for place in (first, second)]
    assert rows[1] - rows[0] == host.arguments['rows'].rows.line


def test_a_row_of_the_tree_is_its_literal_in_the_code(show):
    host = show()
    line = host.arguments['rows'].rows.line
    place, node = host.places.what(SPLIT + 200., line * 1.5)
    assert node == tree_of(host) and place.keys == ('LEVEL',) and place.subject is host.source
    literal = next(spot for spot in host.places.where(place) if spot.node == editor_of(host))
    ed = host.arguments['state'].editor
    assert (literal.x, literal.y) == pytest.approx((ed.x(1, len('LEVEL = ')), ed.lh))


def test_the_link_follows_an_edit_in_the_same_frame(show):
    host = show()
    place, _ = host.places.what(SPLIT + 200., host.arguments['rows'].rows.line * 1.5)
    host.source.splice(0, 0, '# a new first line\n')
    host.source.tree['LEVEL'] = 0.125
    host.frame()
    literal = next(spot for spot in host.places.where(place) if spot.node == editor_of(host))
    ed = host.arguments['state'].editor
    assert literal.y == 2 * ed.lh and literal.w == pytest.approx(len('0.125') * ed.cw)


def test_a_held_button_keeps_the_place_it_was_pressed_on(show):
    """A number dragged in the tree stays linked to its literal while the pointer leaves its row."""
    host = show()
    line = host.arguments['rows'].rows.line
    ink = hover(host, SPLIT + 200., line * .5)
    assert host.places.focus[0].keys == ('GAIN',) and ink.drawn
    host.frame((SPLIT + 200., line * .5), True)
    for step in range(1, 5):
        host.frame((SPLIT + 200. + 9. * step, line * (.5 + step)), True)
        host.places.paint(ink, (0., 0.))
        assert host.places.focus[0].keys == ('GAIN',)
    assert host.source.tree['GAIN'] != .5
    literal = next(spot for spot in host.places.where(host.places.focus[0]) if spot.node == editor_of(host))
    assert literal.w == pytest.approx(len(str(host.source.tree['GAIN'])) * host.arguments['state'].editor.cw)
    host.frame((SPLIT + 200., line * 4.5), False)
    host.frame((SPLIT + 201., line * 4.5))
    host.places.paint(ink, (0., 0.))
    assert host.places.focus[0].keys != ('GAIN',)


def twice(source=None, state=None, rows=None, other=None):
    draw_editor(source, name='one', state=state, left=0., top=0., width=SPLIT, height=280., fold_defaults=False)
    draw_editor(source, name='two', state=other, left=0., top=280., width=SPLIT, height=280., fold_defaults=False)
    draw_any(source, name='tree', tree=rows, expand=2, left=SPLIT, top=0., width=400., height=560.)


def test_every_view_of_a_source_shows_the_place(show):
    host = show(twice, other=EditorState())
    place = places.home(host.source, ('LEVEL',))
    spots = host.places.where(place)
    assert len(spots) == 3 and len({spot.node for spot in spots}) == 3
    assert sorted(spot.y for spot in spots if spot.x < SPLIT) == [host.arguments['state'].editor.lh,
                                                                host.arguments['state'].editor.lh + 280.]


def test_a_closed_branch_holds_what_is_inside_it(show):
    host = show(expand=1)
    place, _ = host.places.what(*at(host, '7'))
    assert place.keys == ('Knobs', 'level')
    line = host.arguments['rows'].rows.line
    row = next(spot for spot in host.places.where(place) if spot.node == tree_of(host))
    assert row.state == INSIDE and row.y == 3 * line
    # Bringing it into sight opens the branch: the row is then its own.
    mapper = host.places.mapped[tree_of(host)]
    assert mapper.reveal(places.View(host.cache, tree_of(host)), place, 100.)
    host.frame()
    row = next(spot for spot in host.places.where(place) if spot.node == tree_of(host))
    assert row.state == SHOWN and row.y == 4 * line


def test_bringing_place_after_place_leaves_open_only_the_last(show):
    host = show(expand=1)
    tree = tree_of(host)
    view, reveal = places.View(host.cache, tree), host.places.mapped[tree].reveal
    rows = host.arguments['rows']
    assert reveal(view, places.home(host.source, ('Knobs', 'level')), 60.)
    host.frame()
    assert rows.flipped == [('Knobs',)]
    assert reveal(view, places.home(host.source, ('mix', 'parameters', 'amount')), 60.)
    host.frame()
    assert set(rows.flipped) == {('mix',), ('mix', 'parameters')}
    reveal(view, None, 0.)
    assert not reveal(view, places.home(host.source, ('GAIN',)), 0.)
    assert set(rows.flipped) == {('mix',), ('mix', 'parameters')}


def test_a_place_scrolled_out_is_on_the_edge_it_left_by(show):
    host = show(text=TEXT + '\n' * 80 + 'LAST = 3\n' + '\n' * 40, height=200.)
    place = places.home(host.source, ('LAST',))
    spots = {spot.node: spot for spot in host.places.where(place)}
    assert spots[editor_of(host)].state == BELOW and spots[editor_of(host)].y == 200.
    mapper = host.places.mapped[editor_of(host)]
    assert mapper.reveal(places.View(host.cache, editor_of(host)), place, 40.)
    host.frame()
    host.frame()
    literal = next(spot for spot in host.places.where(place) if spot.node == editor_of(host))
    assert literal.state == SHOWN and literal.y == pytest.approx(40., abs=host.arguments['state'].editor.lh)
    first = places.home(host.source, ('GAIN',))
    assert next(spot for spot in host.places.where(first) if spot.node == editor_of(host)).state == ABOVE


# --- views with no mapper: what the call alone says ---------------------------
RAN = []


@gui(listen=())
def meter(input_value: float, width=0., height=0.):
    """A bar for a number: an ordinary view."""
    RAN.append(input_value)


@gui
def meters(input_value: dict):
    for key, value in input_value.items():
        meter(value, key=key, height=20.)


def panel(data=None, rows=None, source=None, state=None):
    draw_any(data, name='data', tree=rows, expand=2, left=0., top=0., width=300., height=400.)
    meters(data['training'], name='meters', left=300., top=0., width=300., height=400.)


def test_a_view_called_with_a_key_shows_that_item(show):
    data = {'name': 'melty', 'training': {'rate': .5, 'decay': .5, 'epochs': 12}}
    host = show(panel, data=data)
    line = host.arguments['rows'].rows.line
    # The row of `decay` in the collection: its place is the dict that keeps it and its key.
    place, _ = host.places.what(150., line * 3.5)
    assert place.subject is data['training'] and place.keys == ('decay',)
    bars = [spot for spot in host.places.where(place) if spot.x >= 300.]
    bar, = bars
    assert 20. <= bar.y < 40. and (bar.h, bar.state) == (20., SHOWN)
    # And back: the second bar is the row of `decay`, though `rate` holds an equal number.
    place, _ = host.places.what(450., bar.y + 10.)
    assert place.subject is data['training'] and place.keys == ('decay',)
    rows = [spot for spot in host.places.where(place) if spot.x < 300.]
    assert [(spot.y, spot.state) for spot in rows] == [(3 * line, SHOWN)]


def test_an_edit_runs_the_other_views_of_its_container(show):
    """A number dragged in the collection is written into the nested dict: the view that was passed
    that dict draws the new number, though its caller invalidated nothing."""
    data = {'name': 'melty', 'training': {'rate': .5, 'decay': .5, 'epochs': 12}}
    host = show(panel, data=data)
    line = host.arguments['rows'].rows.line
    del RAN[:]
    y = line * 3.5
    host.frame((200., y), True)
    for step in range(1, 6):
        host.frame((200. + 8. * step, y), True)
    host.frame((240., y), False)
    host.frame()
    host.frame()
    assert data['training']['decay'] != .5 and RAN and RAN[-1] == data['training']['decay']
    # With nothing edited nothing runs.
    del RAN[:]
    host.frame()
    assert not RAN


SIZES = {'width': 12, 'height': 12, 'frames': 48}


@gui
def fields(input_value: dict):
    """An outside caller's view: fields in another order than the dict's, with no key or name."""
    draw_int(input_value['height'], left=0., top=0., width=200., height=24.)
    draw_int(input_value['width'], left=0., top=40., width=200., height=24.)
    draw_int(input_value['frames'] * 2, left=0., top=80., width=200., height=24.)


def sized(source=None, state=None, rows=None, by_name=False):
    draw_any(SIZES, name='data', tree=rows, left=0., top=0., width=300., height=400.)
    if by_name:
        # The same fields called from a body that names the dict as a global.
        draw_int(SIZES['height'], name='tall', left=300., top=0., width=200., height=24.)
        draw_int(SIZES['width'], name='wide', left=300., top=40., width=200., height=24.)
        draw_int(SIZES['frames'] * 2, name='doubled', left=300., top=80., width=200., height=24.)
    else:
        fields(SIZES, name='fields', left=300., top=0., width=200., height=120.)


@pytest.mark.parametrize('by_name', (False, True))
def test_a_call_shows_what_its_argument_is_written_as(show, by_name):
    """`draw_int(input_value['height'])` has no key and holds the same number as `width`: the
    expression it was called with says which item it is."""
    data = SIZES
    host = show(sized, by_name=by_name)
    line = host.arguments['rows'].rows.line
    place, _ = host.places.what(400., 12.)
    assert place.subject is data and place.keys == ('height',)
    assert [spot.y for spot in host.places.where(place) if spot.x < 300.] == [line]
    place, _ = host.places.what(400., 52.)
    assert place.keys == ('width',)
    # The row of `width` is the second field, not the first; the doubled one is no item at all.
    place, _ = host.places.what(150., line * .5)
    assert [spot.y for spot in host.places.where(place) if spot.x >= 300.] == [40.]
    # (Inside `fields` it is the dict that view was passed, whole.)
    found = host.places.what(400., 92.)
    assert found is None if by_name else found[0].subject is data and not found[0].keys


def knobs(source=None, state=None, rows=None, scope=None):
    """An app's own control for a class attribute beside the code of the class (`Knobs`: a global)."""
    draw_editor(scope, name='code', state=state, left=0., top=0., width=SPLIT, height=300., fold_defaults=False)
    draw_float(Knobs.level, name='level', left=SPLIT, top=0., width=200., height=24.)      # noqa: F821


def test_a_control_of_a_class_attribute_is_its_literal_in_the_code(show, tmp_path, monkeypatch):
    """`draw_float(Knobs.gain)` beside an editor on `Source(Knobs)`: the control is the literal."""
    import importlib.util
    path = tmp_path / 'knobs_sample.py'
    path.write_text('class Knobs:\n    gain = 0.5\n    level = 0.5\n')
    spec = importlib.util.spec_from_file_location('knobs_sample', path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'knobs_sample', module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(sys.modules[__name__], 'Knobs', module.Knobs, raising=False)
    scope = Source(module.Knobs)
    scope.file.ready()
    host = show(knobs, scope=scope)
    scope.tree
    for _ in range(200):
        # The file's text and its tree arrive from their threads: wait for the literal's span.
        scope.file.ready()
        host.frame()
        if scope.file.grown.locate(('Knobs', 'level')) is not None and host.arguments['state'].editor is not None \
                and not host.arguments['state'].editor.standin:
            break
        time.sleep(.005)
    place, _ = host.places.what(SPLIT + 100., 12.)
    assert place.subject is scope.file and place.keys == ('Knobs', 'level')
    ed = host.arguments['state'].editor
    literal = next(spot for spot in host.places.where(place) if spot.x < SPLIT)
    assert (literal.x, literal.y) == pytest.approx((ed.x(2, len('    level = ')), 2 * ed.lh))


# --- relations ---------------------------------------------------------------
def versions(source=None, state=None, rows=None, new=None, other=None):
    draw_editor(source, name='old', state=state, left=0., top=0., width=SPLIT, height=300., fold_defaults=False)
    draw_editor(new, name='new', state=other, left=SPLIT, top=0., width=SPLIT, height=300., fold_defaults=False)


def test_two_versions_of_a_text_are_paired_by_their_diff(show):
    new = Source(TEXT.replace('LEVEL = 0.5', 'LEVEL = 0.75').replace("    label = 'knob'\n", '') + 'ADDED = 1\n', 'sample.py')
    host = show(versions, new=new, other=EditorState())
    ink = Ink()
    host.places.paint(ink, (0., 0.))
    relation, = host.places.auto.values()
    kinds = [pair[4] for pair in relation.pairs()]
    assert kinds == ['change', 'delete', 'add']
    bands = [call for call in ink.drawn if call[0] == 'add_quad_filled']
    assert len(bands) == 3 * places.STEPS
    # An edit moves the pairs with it, in the frame that makes it.
    low = relation.pairs()[0][0]
    host.source.splice(0, 0, '# one more line\n')
    found = relation.pairs()
    assert found[0][:2] == (0, len('# one more line\n')) and found[0][4] == 'delete'
    assert found[1][0] == low + len('# one more line\n') and found[1][4] == 'change'


def test_nothing_is_drawn_for_a_place_shown_once(show):
    host = show(versions, new=Source('nothing alike\n', 'other.py'), other=EditorState())
    ink = hover(host, *at(host, '0.5'))
    assert host.places.focus is not None and not ink.drawn


def test_a_pointer_that_rests_starts_no_link(show):
    """A window that opens under the pointer reads nothing: the views are indexed when it first moves."""
    host = show()
    ink = Ink()
    for _ in range(3):
        host.frame(position=at(host, '0.5'))
        host.places.paint(ink, (0., 0.))
    assert host.places.focus is None and not host.places.placed and not ink.drawn
    hover(host, *at(host, '0.5'), ink)
    assert host.places.focus[0].keys == ('GAIN',) and host.places.placed and ink.drawn
    # With nothing changed the index is read again for nobody.
    held = dict(host.places.placed)
    host.places.paint(ink, (0., 0.))
    assert all(host.places.placed[node] is was for node, was in held.items())
