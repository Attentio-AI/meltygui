"""Links between views (core/rendering/gui_links.py): where a place is on screen and what is under
the pointer, for an editor and a tree on one Source and for two collections (hidden window)."""
import pytest

from editor_host import Host
from meltygui.core.rendering import gui_links
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.model.link_model import Diff, Place, related
from meltygui.model.source_model import Source
from meltygui.view.common.editor_view import draw_editor

CODE = 'gain = 0.5\nmix = 0.5\n\n\ndef blend(low, amount=0.5):\n    amount = 0.5\n    return low * amount\n' + 'pad = 0\n' * 60
WIDE, TALL, SPLIT = 800., 300., 500.


@gui
def both(input_value, tree=None):
    draw_editor(input_value, name='code', left=0., top=0., width=SPLIT, height=TALL)
    draw_any(input_value if tree is None else tree, name='tree', left=SPLIT, top=0., width=WIDE - SPLIT, height=TALL)


@gui
def pair(input_value, other=None):
    draw_any(input_value, name='left', left=0., top=0., width=400., height=TALL)
    draw_any(other, name='right', left=400., top=0., width=400., height=TALL)


@pytest.fixture
def host():
    hosts = []

    def make(view, **arguments):
        made = Host(view, name='host', left=0., top=0., width=WIDE, height=TALL, **arguments)
        made.frame()
        hosts.append(made)
        return made
    yield make
    for made in hosts:
        made.close()


def box(regions):
    (_, clip, rects, _), = regions
    return clip, rects[0]


def test_a_tree_row_and_its_literal_find_each_other(host):
    source = Source(CODE, 'knobs.py')
    made = host(both, input_value=source)
    links = made.cache.links
    # The second of two identical literals: its row is the second, its characters are on the second line.
    clip, (left, top, right, bottom) = box(links.regions(Place(source, ('mix',))))
    assert left >= SPLIT and top > 0. and bottom - top > 8.
    place, found = links.hover((left + right) / 2, (top + bottom) / 2)
    assert place == Place(source, ('mix',))
    (link, a, b, _), = found
    low, high = link.b.span
    assert source.text[low:high] == '0.5' and source.text[:low].endswith('mix = ')
    _, (x0, y0, x1, y1) = box(b)
    assert x1 <= SPLIT and y1 - y0 > 8.
    # And back: the pointer on those characters is on that row, not the first field's.
    back, found = links.hover((x0 + x1) / 2, (y0 + y1) / 2)
    assert back.span is not None and found[0][0].b.path == ('mix',)
    first = box(links.regions(Place(source, ('gain',))))[1]
    assert first[1] < top


def test_a_closed_branch_stands_in_for_what_is_inside_it(host):
    source = Source(CODE, 'knobs.py')
    made = host(both, input_value=source)
    links = made.cache.links
    inside = box(links.regions(Place(source, ('blend', 'parameters', 'amount'))))[1]
    assert inside == box(links.regions(Place(source, ('blend',))))[1]


def test_a_place_follows_the_scroll_and_the_text(host):
    source = Source(CODE, 'knobs.py')
    made = host(both, input_value=source)
    links = made.cache.links
    link = made.cache.links.hover(*middle(box(links.regions(Place(source, ('mix',))))[1]))[1][0][0]
    before = box(links.regions(link.b))[1]
    made.frame(position=(200., 150.), wheel=-2.)
    made.frame(wheel=0.)
    after = box(links.regions(link.b))[1]
    assert after[1] == before[1] - 80. and after[3] <= 0.        # out of sight above: where it would be
    source.splice(0, 0, '# one more line\n')
    made.frame()
    link, = related(Place(source, ('mix',)))
    assert source.text[slice(*link.b.span)] == '0.5'
    moved = box(links.regions(link.b))[1]
    assert moved[1] > after[1]


def middle(rect):
    return (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2


def test_two_collections_are_joined_by_their_diff(host):
    before = {'gain': .5, 'old': 1, 'name': 'sunset'}
    after = {'gain': .75, 'name': 'sunset', 'seed': 7}
    diff = Diff(before, after)
    made = host(pair, input_value=before, other=after)
    links = made.cache.links
    found = {link.kind: (a, b) for link, a, b, _ in links.resolve(diff.edits)}
    assert set(found) == {'change', 'delete', 'insert'}
    gone = box(found['delete'][1])[1]
    assert gone[1] == gone[3]                                     # an insertion point: no height
    assert gone[1] == box(links.regions(Place(after, ('name',))))[1][1]      # above the row that follows it
    came = box(found['insert'][0])[1]
    assert came[1] == came[3] == box(links.regions(Place(before, ('name',))))[1][3]
    # The pointer on a changed row has that link under it.
    row = box(found['change'][0])[1]
    place, hot = links.hover(*middle(row))
    assert place == Place(before, ('gain',)) and hot[0][0].kind == 'change'


def test_without_answers_a_collection_item_is_still_found_by_its_key_path(host, monkeypatch):
    before = {'gain': .5, 'name': 'sunset'}
    after = {'gain': .75, 'name': 'sunset'}
    diff = Diff(before, after)
    made = host(pair, input_value=before, other=after)
    links = made.cache.links
    full = box(links.regions(Place(before, ('gain',))))[1]
    monkeypatch.setattr(gui_links, 'ANSWERS', False)
    bare = box(links.regions(Place(before, ('gain',))))[1]
    assert full[1] <= bare[1] and bare[3] <= full[3] and bare[0] > full[0]       # the value's view, inside its row
    assert [found[0].kind for found in links.resolve(diff.edits)] == ['change']
    place, hot = links.hover(*middle(bare))
    assert place == Place(before, ('gain',)) and len(hot) == 1
