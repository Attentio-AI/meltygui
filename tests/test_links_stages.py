"""Links between the places one datum is shown (core/rendering/links.py), stage by stage, on a hidden window.

`curve` and `ribbon` are recorded in place of painted. A recorded rectangle is checked two ways: against
the place worked out here from the views' own geometry (`literal`, `row`), and by asking the view that
lies under it what it shows there (`under`), as the pointer would."""
import time

import pytest

from editor_host import Host
from meltygui import columns
from meltygui.core.rendering import links
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.editor import syntax
from meltygui.model.comparison_model import Comparison
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common.dict_view import BAR, GAP, PAD, Tree
from meltygui.view.common.editor_view import draw_editor
from meltygui.view.common.value_view import LEAD, draw_float

# A collection's row at the font of the test's ImGui context (tests/test_gui_collection_keys.py).
ROW = 13. + 2. * LEAD + 2. * GAP
WIDTH, HEIGHT = 800., 400.
AWAY = -100., -100.
PATIENCE = 3.           # seconds a reading or a worker may take before the test says what is missing

TEXT = '''GAIN = 0.5
ON = True
NAME = 'melty'

class Knobs:
    level = 7
    label = 'knob'
'''
# Every leaf of TEXT: the line and the text of its literal, and its keys.
LEAVES = {(0, '0.5'): ('GAIN',), (1, 'True'): ('ON',), (2, "'melty'"): ('NAME',),
          (5, '7'): ('Knobs', 'level'), (6, "'knob'"): ('Knobs', 'label')}


class Pane:
    """One column: an editor or a collection, and the state it is drawn with."""
    def __init__(self, value, view=draw_any, **arguments):
        self.value, self.view, self.on = value, view, True
        self.state = EditorState() if view is draw_editor else Tree()
        self.arguments = {**arguments, 'state' if view is draw_editor else 'tree': self.state}

    ed = property(lambda self: self.state.editor)


def code(source, **arguments):
    return Pane(source, draw_editor, fold_defaults=False, **arguments)


class Shown(Host):
    """A host of panes side by side that presents their links after a frame."""
    def __init__(self, *panes):
        self.panes, self.curves, self.ribbons, self.inks = panes, [], [], set()

        @gui
        def side(shown: tuple):
            with columns(tuple(f'pane {at}' for at in range(len(panes)))) as cells:
                for at, pane in enumerate(panes):
                    with cells.cell(f'pane {at}'):
                        if shown[at]:
                            pane.view(pane.value, name=f'view {at}', **pane.arguments)
        super().__init__(side, shown=(True,) * len(panes), width=WIDTH, height=HEIGHT)

    def look(self, position=None, **step):
        """One frame and its presentation: the curves, each (rectangle, rectangle, hot)."""
        self.frame(position, **step)
        self.curves, self.ribbons, self.inks = [], [], set()
        links.present(self.cache, None, (0., 0.))
        return self.curves

    def until(self, wanted):
        """Frames until `wanted()` holds of the last one, or PATIENCE ran out: the caller asserts."""
        end = time.monotonic() + PATIENCE
        while self.look() is not None and not wanted() and time.monotonic() < end:
            pass
        return self

    def place(self, at):
        """The rectangle of the view in pane `at`."""
        graph = self.cache.graph
        node = next(node for node, (_, arguments) in self.cache.invocations.items() if arguments.get('name') == f'view {at}')
        (x, y), (_, _, w, h) = graph.origin(node), graph.rect(node)
        return x, y, x + w, y + h

    # --- where a place should be ---
    def literal(self, at, line, text):
        """The rectangle of `text` on `line` of the editor in pane `at`, cut at the editor's top."""
        ed, (x, y, _, _) = self.panes[at].ed, self.place(at)
        column, top = ed.doc.line(line).index(text), y + ed.rows.row(line) * ed.lh - ed.pane.scroll_offset[1]
        return x + ed.x(line, column) - ed.scroll_x, max(top, y), x + ed.x(line, column + len(text)) - ed.scroll_x, top + ed.lh

    def row(self, at, *keys):
        """The rectangle of the row of `keys` in the collection in pane `at`: key and value."""
        x, y, right, _ = self.place(at)
        top = y + self.keys(at).index(keys) * ROW + GAP
        return x, top, right - BAR - PAD, top + ROW - 2. * GAP

    def keys(self, at):
        return [node.path + (node.keys[index],) for _, node, index in self.panes[at].state.rows.window(0, 99)]

    # --- what a place shows ---
    def under(self, rect):
        """What the view under `rect` shows there: (line, text) of an editor, the keys of a collection's row."""
        for at, pane in enumerate(self.panes):
            x, y, right, bottom = self.place(at)
            if x <= rect[0] < rect[2] <= right and y <= rect[1] < rect[3] <= bottom:
                middle = (rect[1] + rect[3]) / 2. - y
                if pane.view is not draw_editor:
                    return self.keys(at)[int(middle // ROW)]
                ed = pane.ed
                (line, low), (_, high) = (ed.spot(edge - x, middle, ed.pane.scroll_offset[1])
                                          for edge in (rect[0] + .25 * ed.cw, rect[2] - .25 * ed.cw))
                return line, ed.doc.line(line)[low:high]
        raise AssertionError(f'{rect} lies in no view')

    def joined(self):
        """What each curve joins, left to right."""
        return sorted(((self.under(a), self.under(b)) for a, b, _ in self.curves), key=repr)

    def hot(self):
        return sorted(((self.under(a), self.under(b)) for a, b, hot in self.curves if hot), key=repr)


@pytest.fixture
def show(monkeypatch):
    syntax.tools()
    hosts = []

    def curve(dl, a, b, hot, color=links.FIELD):
        hosts[-1].curves.append((a, b, hot))
        hosts[-1].inks.add(color)

    def ribbon(dl, a, b, color, hot):
        hosts[-1].ribbons.append((a, b, color, hot))
    monkeypatch.setattr(links, 'curve', curve)
    monkeypatch.setattr(links, 'ribbon', ribbon)

    def make(*panes):
        hosts.append(Shown(*panes))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()
        for pane in host.panes:
            if isinstance(pane.value, Source):
                pane.value.close()


def middle(rect):
    return (rect[0] + rect[2]) / 2., (rect[1] + rect[3]) / 2.


def near(*rects):
    return [pytest.approx(rect, abs=.01) for rect in rects]


def linked(show, text=TEXT, leaves=LEAVES, expand=2):
    """An editor and the collection of one source, once every leaf is joined."""
    source = Source(text, 'name.py')
    host = show(code(source), Pane(source, expand=expand))
    host.source = source
    return host.until(lambda: len(host.curves) >= len(leaves))


def test_stage_1_a_literal_and_its_control(show):
    host = linked(show, 'GAIN = 0.5\n', [0])
    (a, b, hot), = host.curves
    assert not hot and [a, b] == near(host.literal(0, 0, '0.5'), host.row(1, 'GAIN'))
    assert host.under(a) == (0, '0.5') and host.under(b) == ('GAIN',)
    assert 0. < a[0] < a[2] < WIDTH / 2. < b[0] < b[2] < WIDTH


def test_stage_2_every_visible_leaf_is_joined(show):
    host = linked(show)
    assert host.joined() == sorted(LEAVES.items(), key=repr) and host.inks == {links.FIELD}
    for a, b, hot in host.curves:
        (line, text), keys = host.under(a), host.under(b)
        assert not hot and [a, b] == near(host.literal(0, line, text), host.row(1, *keys))


def test_stage_3_hover_in_either_direction(show):
    host = linked(show)
    assert host.source.head == 0, 'nothing was edited yet'
    for (line, text), keys in LEAVES.items():
        for place in host.literal(0, line, text), host.row(1, *keys):
            host.look(middle(place))
            assert host.hot() == host.joined() == [((line, text), keys)]
    host.look(AWAY)
    assert host.hot() == [] and len(host.curves) == len(LEAVES)


def attached(host, leaves):
    """Every leaf is joined, each end exactly where the views are now, and no frame until then has a wrong one."""
    def arrived():
        assert set(host.joined()) <= set(leaves.items())
        return len(host.curves) == len(leaves)
    host.until(arrived)
    assert host.joined() == sorted(leaves.items(), key=repr)
    for a, b, _ in host.curves:
        assert [a, b] == near(host.literal(0, *host.under(a)), host.row(1, *host.under(b)))


def test_stage_4_attachments_follow(show):
    long = TEXT + ''.join(f'# {n}\n' for n in range(80))
    host = linked(show, long)
    ed = host.panes[0].ed

    host.source.splice(0, 0, '# one\n# two\n')
    leaves = {(line + 2, text): keys for (line, text), keys in LEAVES.items()}
    attached(host, leaves)

    low = host.source.text.index('0.5')
    host.source.splice(low, low + 3, '0.12345678')
    leaves = {(line, '0.12345678' if text == '0.5' else text): keys for (line, text), keys in leaves.items()}
    attached(host, leaves)

    # Typed at its end. Its place is not known again before the next reading (`Tree.where`), asked for here at once.
    host.source.splice(low + 10, low + 10, '9')
    host.source.settle()
    leaves = {(line, '0.123456789' if keys == ('GAIN',) else text): keys for (line, text), keys in leaves.items()}
    attached(host, leaves)

    # A wheel notch over the editor: the comments leave, the first literal is cut, the others move up with their lines.
    before = host.literal(0, 3, 'True')
    host.look((WIDTH / 4., HEIGHT / 2.), wheel=-1)
    host.look(AWAY)
    moved = ed.pane.scroll_offset[1]
    assert 2. * ed.lh < moved < 3. * ed.lh and host.literal(0, 3, 'True')[1] == pytest.approx(before[1] - moved)
    attached(host, leaves)
    host.look((WIDTH / 4., HEIGHT / 2.), wheel=5)
    host.look(AWAY)
    assert ed.pane.scroll_offset[1] == 0.

    # A fold over the class: its two marks stand at the end of the line the fold shows.
    host.source.settle()
    host.look()
    assert ed.toggle(6) and ed.rows.hidden(7) and ed.rows.hidden(8)
    host.look()
    host.look()
    x, y, _, _ = host.place(0)
    end = x + ed.x(6, len('class Knobs:'))
    marks = {host.under(b): a for a, b, _ in host.curves}
    assert set(marks) == set(LEAVES.values())
    for keys in ('Knobs', 'level'), ('Knobs', 'label'):
        assert marks[keys] == near((end, y + 6 * ed.lh, end + ed.cw, y + 7 * ed.lh))[0]
    assert marks['GAIN',] == near(host.literal(0, 2, '0.123456789'))[0]
    assert ed.toggle(6)
    host.look()
    attached(host, leaves)

    # The divider dragged 120 to the left, then another width of the host.
    # (Handed to the layout itself: the hidden host runs no ImGui frame that would tell it of the press.)
    left, y = host.place(1)[0], HEIGHT - 20.
    divide = (host.place(0)[2] + left) / 2.
    for x, down, pressed in (divide, True, True), (divide - 60., True, False), (divide - 120., True, False), (divide - 120., False, False):
        host.cache.geometry.pointer((x, y), down=down, pressed=pressed, released=not down)
    host.look(AWAY)
    assert host.place(1)[0] == pytest.approx(left - 120.)
    attached(host, leaves)
    host.look(width=640., resizing=True)
    assert host.place(1)[2] == pytest.approx(640., abs=6.)
    attached(host, leaves)


def test_stage_5_equal_values_are_told_apart(show):
    leaves = {(0, '1.25'): ('a',), (1, '1.25'): ('b',), (2, '1.25'): ('c',), (3, 'True'): ('d',), (4, 'True'): ('e',)}
    host = linked(show, 'a = 1.25\nb = 1.25\nc = 1.25\nd = True\ne = True\n', leaves)
    attached(host, leaves)
    for (line, text), keys in leaves.items():
        for place in host.literal(0, line, text), host.row(1, *keys):
            host.look(middle(place))
            assert host.hot() == host.joined() == [((line, text), keys)]


def test_stage_6_two_views_of_a_dict_pair_equal_keys(show):
    # (The same key and value at both levels: only the container tells them apart.)
    data = {'gain': .5, 'pitch': 2., 'voice': {'pitch': 2., 'loud': True}}
    leaves = [('gain',), ('pitch',), ('voice', 'loud'), ('voice', 'pitch')]
    host = show(Pane(data, expand=2), Pane(data, expand=2))
    host.look()
    assert host.joined() == [(keys, keys) for keys in leaves] and host.inks == {links.FIELD}
    for a, b, _ in host.curves:
        assert [a, b] == near(host.row(0, *host.under(a)), host.row(1, *host.under(b)))
    for keys in leaves:
        for at in 0, 1:
            host.look(middle(host.row(at, *keys)))
            assert host.hot() == host.joined() == [(keys, keys)]

    part = show(Pane(data['voice']), Pane(data, expand=2))
    part.look(AWAY)
    assert part.joined() == [((key,), ('voice', key)) for key in ('loud', 'pitch')]
    for a, b, _ in part.curves:
        assert [a, b] == near(part.row(0, *part.under(a)), part.row(1, *part.under(b)))


def blocks(host, *changes):
    """The ribbons of `changes`, (kind, first, stop, first, stop) in lines, where the editors are now."""
    found = []
    for kind, *lines in changes:
        bands = []
        for at, (first, stop) in enumerate(zip(lines[::2], lines[1::2])):
            (x, y, right, _), lh = host.place(at), host.panes[at].ed.lh
            bands.append((x, y + first * lh, right, y + stop * lh))
        found.append((*near(*bands), links.CHANGE[kind], False))
    return found


def test_stage_7_ribbons_between_two_compared_sources(show):
    before = Source('a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n', 'before.py')
    after = Source('a = 1\nb = 20\nc = 3\nnew = 0\nd = 4\nf = 6\n', 'after.py')
    changes = Comparison(before, after)
    host = show(code(before), code(after))
    host.until(lambda: len(host.ribbons) == 3)
    assert host.ribbons == blocks(host, ('replace', 1, 2, 1, 2), ('insert', 3, 3, 3, 4), ('delete', 4, 5, 5, 5))
    assert host.curves == [], 'two sources share no field'

    after.splice(0, 0, 'top = 1\n')
    host.until(lambda: len(host.ribbons) == 4)
    assert host.ribbons == blocks(host, ('insert', 0, 0, 0, 1), ('replace', 1, 2, 2, 3), ('insert', 3, 3, 4, 5), ('delete', 4, 5, 6, 6))
    after.text = before.text
    host.until(lambda: not host.ribbons)
    assert host.ribbons == [] and changes.changes == []


class Untouched:
    """Stands in for what must not be used."""
    def __getattribute__(self, name):
        raise AssertionError(f'{name} was asked for')


@pytest.mark.parametrize('pane', [lambda: Pane({'a': 1., 'b': 2.}), lambda: Pane({'a': 1., 'c': {'d': 3.}, 'e': {'f': 4.}}, expand=2),
                                  lambda: code(Source(TEXT, 'name.py'))], ids=['collection', 'branches', 'editor'])
def test_cost_one_view_alone_reads_nothing(show, monkeypatch, pane):
    host = show(pane())
    host.look()
    assert host.cache.fields and host.curves == host.ribbons == []
    with monkeypatch.context() as patch:
        patch.setattr(host.cache, 'graph', Untouched())
        patch.setattr(host.cache, 'imgui', Untouched())
        assert links.present(host.cache, Untouched(), (0., 0.)) is None
    assert host.curves == host.ribbons == []


def test_lifetime_a_view_no_longer_called_leaves_no_field(show):
    host = linked(show)
    fields, both = host.cache.fields, len(host.cache.fields)
    editor, ed = next((node, ed) for node, (holder, ed) in fields.items() if holder == 0)
    assert ed is host.panes[0].ed
    host.look(shown=(True, False))
    host.look()
    assert fields == {editor: (0, ed)} and host.curves == []
    host.look(shown=(False, True))
    host.look()
    assert editor not in fields and set(fields) <= set(host.cache.records) and host.curves == []
    assert sorted(what for holder, what in fields.values() if holder) == sorted(LEAVES.values())
    host.look(shown=(False, False))
    host.look()
    assert fields == {}
    host.look(shown=(True, True))
    host.until(lambda: len(host.curves) == len(LEAVES))
    assert len(fields) == both and host.joined() == sorted(LEAVES.items(), key=repr)


def test_lifetime_an_app_without_collection_or_editor_keeps_nothing(show):
    # (A number of its own: one read from a container, `draw_float(mix['gain'])`, is a field.)
    host = show(Pane(None, lambda value, tree, **arguments: draw_float(.5, **arguments)))
    host.look()
    assert host.cache.records and host.cache.fields == {}


def test_lost_a_literal_scrolled_out_has_no_mark(show):
    host = linked(show, TEXT + ''.join(f'# {n}\n' for n in range(80)))
    ed = host.panes[0].ed
    host.look((WIDTH / 4., HEIGHT / 2.), wheel=-20)
    host.look(AWAY)
    assert ed.pane.scroll_offset[1] > 7 * ed.lh, 'every literal is above the editor'
    assert host.curves == []
    host.look(middle(host.row(1, 'GAIN')))
    assert host.curves == [], 'its row does not say where it went'


def test_lost_code_of_a_closed_branch_highlights_nothing(show):
    host = linked(show, leaves=[0, 1, 2], expand=1)
    top = [((line, text), keys) for (line, text), keys in LEAVES.items() if len(keys) == 1]
    assert host.joined() == sorted(top, key=repr)
    host.look(middle(host.literal(0, 5, '7')))
    assert host.hot() == [] and host.joined() == sorted(top, key=repr)
