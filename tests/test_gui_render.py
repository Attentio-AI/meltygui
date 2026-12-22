"""Links between what a surface shows (core/rendering/gui_render.py), through a hidden window
(reserved desktop): `draw_editor(source)` beside `draw_any(source)`, two editors under a diff,
plain dicts, and a retained view that reads the links."""
import pytest

from editor_host import Host
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_render import link
from meltygui.core.rendering.named import Span
from meltygui.editor import syntax
from meltygui.model.changes_model import Changes
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common.dict_view import Tree
from meltygui.view.common.editor_view import draw_editor

TEXT = '''GAIN = 0.5
SAME = 0.5
NAME = 'melty'

class Knobs:
    level = 7
    gain = 0.5
'''
SPLIT = 400.           # the editor's width; the tree is to its right


def both(source=None, state=None, rows=None, expand=2, tree=True):
    """A caller that draws the text and its tree side by side, as examples/gui_editor_tree.py does."""
    draw_editor(source, name='source', state=state, left=0., top=0., width=SPLIT, height=560., fold_defaults=False)
    if tree:
        draw_any(source, name='tree', tree=rows, expand=expand, left=SPLIT, top=0., width=400., height=560.)


@pytest.fixture
def show():
    syntax.tools()
    hosts = []

    def make(text=TEXT, **arguments):
        source, state, rows = Source(text), EditorState(), Tree()
        host = Host(both, source=source, state=state, rows=rows, **arguments)
        host.source, host.state, host.render = source, state, host.cache.render
        hosts.append(host)
        source.settle()
        for _ in range(3):
            host.frame()
        return host
    yield make
    for host in hosts:
        host.close()
        host.source.close()


def row(host, *keys):
    """The view of the tree's row at `keys`, and a point in it."""
    node = next(node for node, parts in host.render.paths.items() if parts == keys)
    (x, y, width, height), _ = host.render.box(node)
    return node, (x + width * .5, y + height * .5)


def text(host, low, high):
    """A point inside the characters `low .. high` of the editor's text."""
    (x, y, width, height), = host.state.pane.where(Span(low, high))
    return x + width * .5, y + height * .5


def spans(found):
    return [(link.a.part, link.b.part) for link in found]


def test_a_row_links_to_its_own_literal(show):
    host = show()
    for keys, low in ((('GAIN',), TEXT.index('0.5')), (('SAME',), TEXT.index('0.5', 12)), (('Knobs', 'gain'), TEXT.rindex('0.5'))):
        node, point = row(host, *keys)
        host.frame(point)
        (found,) = host.render.links()
        # Three fields hold the same literal: each row is linked to its own characters.
        assert (found.kind, found.a.node, found.b.part) == ('same', node, Span(low, low + 3))
        assert found.b.obj is host.source and found.b.rect == (*text_box(host, low, low + 3),)


def text_box(host, low, high):
    (x, y, width, height), = host.state.pane.where(Span(low, high))
    return x, y, width, height


def test_code_links_to_the_row_that_holds_it(show):
    host = show()
    low = TEXT.index('0.5', 12)
    host.frame(text(host, low, low + 3))
    (found,) = host.render.links()
    assert found.a.part == Span(low, low + 3) and found.b.node == row(host, 'SAME')[0]
    # Code that is no value of its own is its section's: the `class` line belongs to the row of Knobs.
    host.frame(text(host, TEXT.index('class'), TEXT.index('class') + 5))
    (found,) = host.render.links()
    assert found.b.node == row(host, 'Knobs')[0] and found.a.part == Span(TEXT.index('class'), len(TEXT) - 1)
    # Past the end of a line and in the gutter there is nothing to link.
    host.frame((SPLIT - 30., 5.))
    assert host.render.links() == []
    host.frame((5., 5.))
    assert host.render.links() == []


def test_a_closed_section_takes_the_links_of_its_items(show):
    host = show(expand=1)
    assert all(parts != ('Knobs', 'level') for parts in host.render.paths.values())
    host.frame(text(host, TEXT.index('7'), TEXT.index('7') + 1))
    (found,) = host.render.links()
    assert found.b.node == row(host, 'Knobs')[0]


def test_a_drag_keeps_its_link_and_follows_the_text(show):
    host = show()
    node, (x, y) = row(host, 'GAIN')
    host.frame((x, y))
    host.frame((x, y), True)
    for step in range(1, 5):
        host.frame((x + step * 20., y + step * 12.), True)       # over other rows on the way
        host.source.settle()
        (found,) = host.render.links()
        assert found.a.node == node
    value = host.source['GAIN']
    assert value != .5
    low = TEXT.index('0.5')
    assert found.b.part == Span(low, low + len(repr(value)))
    host.frame((x + 80., y + 48.), False)
    host.frame((x + 80., y + 48.))


def test_text_is_placed_where_it_scrolled_to(show):
    host = show(text=TEXT + '\n' * 80)
    node, point = row(host, 'GAIN')
    host.frame(point)
    (before,) = host.render.links()
    assert before.b.clip[1] <= before.b.rect[1] < before.b.clip[3]
    host.state.pane.ed.pane.scroll_offset = (0., 400.)
    host.frame(point)
    (after,) = host.render.links()
    # Out of sight above: the place is where the text is, and its view's rectangle says it is cut off.
    assert after.b.rect[1] == before.b.rect[1] - 400. and after.b.rect[1] + after.b.rect[3] < after.b.clip[1]


def test_typing_in_the_text_links_the_caret(show):
    host = show()
    low = TEXT.index('7')
    x, y = text(host, low, low + 1)
    host.click(x + 3., y)
    host.frame((x + 3., y), text='1')
    host.source.settle()
    host.frame()
    host.frame()
    (found,) = host.render.links()
    assert found.b.node == row(host, 'Knobs', 'level')[0] and host.source['Knobs']['level'] in (17, 71)


def test_views_that_are_gone_leave_nothing(show):
    host = show()
    assert host.render.paths and len(host.render.guides) == 1
    host.frame(tree=False)
    host.frame()
    assert not host.render.paths and len(host.render.guides) == 1


def test_a_retained_reader_runs_again_when_a_link_moved(show):
    runs = []

    @gui(listen=())
    def reader(input_value=None, cache=None):
        runs.append(len(cache.render.read()))

    def app(**arguments):
        both(**arguments)
        reader(None, name='reader', left=0., top=570., width=100., height=20.)

    source, state = Source(TEXT + '\n' * 80), EditorState()
    host = Host(app, source=source, state=state, rows=Tree())
    try:
        render = host.cache.render
        host.source, host.state, host.render = source, state, render
        source.settle()
        for _ in range(3):
            host.frame()
        host.cache.executor.end_frame()
        twice = []

        def frame(*arguments):
            host.frame(*arguments)
            twice.extend(host.cache.executor.end_frame() or ())

        frame()
        node, point = row(host, 'GAIN')
        frame(point)
        frame(point)
        assert runs[-1] == 1
        count = len(runs)
        # Idle: nothing moved, the reader is replayed.
        frame(point)
        frame(point)
        assert len(runs) == count
        # The editor scrolls: nobody told the reader, and the place it read is elsewhere.
        state.pane.ed.pane.scroll_offset = (0., 60.)
        frame(point)
        frame(point)
        assert len(runs) == count + 1
        # The pointer leaves: the link is gone, and the reader shows none.
        frame((-100., -100.))
        frame((-100., -100.))
        assert runs[-1] == 0
        # No body ran twice in a frame for any of it.
        assert not twice
    finally:
        host.close()
        source.close()


def test_changes_pair_the_lines_that_differ():
    syntax.tools()
    old = Source('a = 1\nb = 2\nc = 3\nd = 4\n', 'old.py')
    new = Source('a = 1\nb = 20\nd = 4\ne = 5\n', 'new.py')
    changes = Changes(old, new)
    assert [(kind, tuple(a[1]), tuple(b[1])) for kind, a, b in changes.pairs()] == [
        ('changed', (6, 18), (6, 13)), ('added', (24, 24), (19, 25))]
    states = EditorState(), EditorState()

    def app():
        draw_editor(old, name='old', state=states[0], left=0., top=0., width=390., height=560.)
        draw_editor(new, name='new', state=states[1], left=410., top=0., width=390., height=560.)
        link(changes)

    host = Host(app)
    try:
        for _ in range(3):
            host.frame()
        found = host.cache.render.links()
        assert [link.kind for link in found] == ['changed', 'added']
        assert found[0].a.obj is old and found[0].b.obj is new and found[0].a.rect[0] < 400. < found[0].b.rect[0]
        # An empty span at the start of a line is the edge above it: an added run fans out of a line.
        assert found[1].a.rect[3] == 0. and found[1].b.rect[3] > 0.
        # An edit of either text is another set of pairs, with nothing said to the views.
        new.splice(0, 0, 'z = 0\n')
        host.frame()
        assert [link.kind for link in host.cache.render.links()] == ['added', 'changed', 'added']
        # Not declared any more: gone with the frame that left it out.
        host.view = lambda: None
        host.cache.render.begin()
        assert host.cache.render.links() == []
    finally:
        host.close()
        old.close()
        new.close()


def test_a_pressed_ribbon_brings_its_ends_into_sight():
    from meltygui.view.common.links_view import across, draw_links
    syntax.tools()
    old = Source('a = 1\n' + 'x = 0\n' * 90 + 'b = 2\n', 'old.py')
    new = Source('a = 1\n' + 'x = 0\n' * 90 + 'b = 3\n', 'new.py')
    changes, states = Changes(old, new), (EditorState(), EditorState())

    def app():
        draw_editor(old, name='old', state=states[0], left=0., top=0., width=370., height=560., fold_defaults=False)
        draw_links(None, name='between', left=370., top=0., width=60., height=560.)
        draw_editor(new, name='new', state=states[1], left=430., top=0., width=370., height=560., fold_defaults=False)
        link(changes)

    host = Host(app)
    try:
        for _ in range(3):
            host.frame()
        render = host.cache.render
        # The change is far below both viewports: nothing of its ribbon is on the surface.
        (found,) = render.links()
        assert across([found], 400., 300.) is None
        states[0].pane.ed.pane.scroll_offset = (0., 1200.)
        host.frame()
        host.frame()
        (found,) = render.links()
        assert found.a.clip[1] <= found.a.rect[1] < found.a.clip[3] and found.b.rect[1] > found.b.clip[3]
        # Its left end is in sight now, the right one below: the ribbon runs from the row to the bottom edge.
        x, y = 372., found.a.rect[1] + found.a.rect[3] * .5
        assert across([found], x, y) is found
        host.click(x, y)
        for _ in range(3):
            host.frame()
        (found,) = render.links()
        assert found.b.clip[1] <= found.b.rect[1] and found.b.rect[1] + found.b.rect[3] <= found.b.clip[3]
    finally:
        host.close()
        old.close()
        new.close()


def test_a_view_of_the_links_settles():
    """Render output shown by the generic view: its rows are places too, and name nothing another view shows."""
    syntax.tools()
    source, state, runs = Source(TEXT), EditorState(), []

    @gui(listen=())
    def listed(input_value=None, cache=None):
        found = [(held.kind, str(held.a.part), str(held.b.part)) for held in cache.render.read()]
        runs.append(len(found))
        draw_any(found, name='found', left=0., top=0., width=380., height=100.)

    def app():
        both(source=source, state=state, rows=Tree())
        listed(None, name='listed', left=0., top=565., width=400., height=110.)

    host = Host(app)
    try:
        host.source, host.state, host.render = source, state, host.cache.render
        source.settle()
        for _ in range(3):
            host.frame()
        _, point = row(host, 'GAIN')
        for _ in range(4):
            host.frame(point)
        count = len(runs)
        assert runs[-1] == 1
        for _ in range(4):
            host.frame(point)
        assert len(runs) == count
    finally:
        host.close()
        source.close()


def test_a_call_names_the_item_it_was_passed():
    """A hand written view: what links its fields to the rows of the same dict is how its calls spell their value."""
    from meltygui.view.common.value_view import draw_int
    settings = {'width': 12, 'height': 12, 'frames': 48, 'size': {'depth': 12}}

    @gui
    def inner(input_value: int):
        return draw_int(input_value)                 # the caller's value, handed on whole

    @gui
    def dimensions(input_value: dict):
        a, input_value['height'] = draw_int(input_value['height'], name='tall', left=0., top=0., width=200., height=24.)
        b, input_value['width'] = draw_int(input_value['width'], name='wide', left=0., top=30., width=200., height=24.)
        c, input_value['size']['depth'] = inner(input_value['size']['depth'], name='deep', left=0., top=60., width=200., height=24.)
        draw_int(len(input_value), name='count', left=0., top=90., width=200., height=24.)
        return a or b or c, input_value

    def app():
        draw_any(settings, name='fields', expand=2, left=0., top=0., width=390., height=560.)
        dimensions(settings, name='size', left=410., top=0., width=390., height=560.)

    host = Host(app)
    try:
        host.frame()
        render = host.cache.render
        host.render = render
        for top, keys in ((0., ('height',)), (30., ('width',)), (60., ('size', 'depth'))):
            # Three fields hold 12: each is linked to the row of its own key, whatever the order and the labels.
            host.frame((420., top + 12.))
            (found,) = render.links()
            assert render.paths[found.b.node] == keys and found.a.rect[0] >= 410.
            # And from the row back to the field.
            _, point = row(host, *keys)
            host.frame(point)
            (found,) = render.links()
            assert found.b.rect[:2] == (410., top)
        # A value that is no item of anything links nothing.
        host.frame((420., 102.))
        assert render.links() == []
        # An edit in the field reaches the dict, and the link stays on the same row.
        host.frame((420., 12.))
        host.frame((420., 12.), True)
        host.frame((480., 12.), True)
        host.frame((480., 12.), False)
        assert settings['height'] != 12 and settings['width'] == 12
        (found,) = render.links()
        assert render.paths[found.b.node] == ('height',)
    finally:
        host.close()


def test_plain_dicts_link_row_to_row():
    data = {'gain': .25, 'training': {'rate': .3, 'gain': .25}}

    def app():
        draw_any(data, name='all', expand=3, left=0., top=0., width=390., height=560.)
        draw_any(data['training'], name='part', left=410., top=0., width=390., height=560.)

    host = Host(app)
    try:
        host.frame()
        render = host.cache.render
        host.render = render
        nodes = [node for node, parts in render.paths.items() if parts[-1] == 'gain']
        assert len(nodes) == 3
        inner = next(node for node, parts in render.paths.items() if parts == ('training', 'gain'))
        (x, y, width, height), _ = render.box(inner)
        host.frame((x + width * .5, y + height * .5))
        (found,) = render.links()
        # The same key of another dict is another thing: only the row of the same dict is linked.
        assert found.a.node == inner and render.paths[found.b.node] == ('gain',) and found.b.rect[0] > 400.
        assert found.a.obj is data['training'] and found.b.obj is data['training']
    finally:
        host.close()
