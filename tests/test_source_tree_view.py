"""`draw_editor(source)` beside `draw_any(source.tree)`, driven through a hidden window (reserved desktop):
an edit in either shows in the other."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering import gui_any
from meltygui.core.rendering.gui_any import draw_any, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.editor import syntax
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

# A collection's row at the font of the test's ImGui context (ImGui's own, 13 high): what
# dict_view.pitch() measures there. `dict_view.ROW` is the same at the UI font, 18.
ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP
from meltygui.view.common.editor_view import draw_editor

TEXT = '''GAIN = 0.5
ON = True
NAME = 'melty'
COUNT = 3

class Knobs:
    level = 7
    label = 'knob'
'''
SPLIT = 400.           # the editor's width; the tree is to its right
ENTER = (glfw.KEY_ENTER, 0)


def both(source=None, state=None, rows=None, editor=True):
    """A caller that draws the text and its tree side by side, as an app does."""
    if editor:
        draw_editor(source, name='source', state=state, left=0., top=0., width=SPLIT, height=560., fold_defaults=False)
    return draw_any(source.tree, name='tree', tree=rows, expand=2, left=SPLIT, top=0., width=400., height=560.)


@pytest.fixture
def show():
    syntax.tools()
    hosts = []

    def make(text=TEXT, editor=True):
        source, state, rows = Source(text), EditorState(), Tree()
        host = Host(both, source=source, state=state, rows=rows, editor=editor)
        host.source, host.state, host.rows = source, state, rows
        hosts.append(host)
        return host
    yield make
    for host in hosts:
        host.close()
        host.source.close()


@pytest.fixture
def drawn():
    """The values a view registered for the names 'GAIN' and 'level' was run with, in order."""
    kept = [dict(table) for table in (gui_any.NAMES, gui_any.SHAPES, gui_any.TYPES)]
    found = []

    @is_default_for('GAIN', 'level', 'EXTRA')
    @gui(listen=())
    def record(input_value, editable=True):
        found.append(input_value)
    yield found
    for table, was in zip((gui_any.NAMES, gui_any.SHAPES, gui_any.TYPES), kept):
        table.clear()
        table.update(was)
    gui_any.ROUTES.clear()


def field(row):
    """A point in the value field of row `row` of the tree."""
    return SPLIT + 200., row * ROW + ROW * .5


def landed(host, frames=3):
    """Everything asked for is read, and the frames after it ran."""
    host.source.settle()
    for _ in range(frames):
        host.frame()


def keys(host):
    rows = host.rows.rows
    return [node.keys[index] for _, node, index in rows.window(0, 99)]


def test_the_tree_shows_the_code(show):
    host = show()
    assert keys(host) == ['GAIN', 'ON', 'NAME', 'COUNT', 'Knobs', 'level', 'label']


@pytest.mark.parametrize('alias', [False, True])
def test_shared_source_edit_runs_cached_parent_once(alias):
    from meltygui import columns

    source = Source("""class Look:
    gain = 0.75
    enabled = True
    tint = (0.15, 0.62, 1.4)
    layers = [{"opacity": 0.8}, {"opacity": 0.3}]
""", 'look.py')
    state, reports = EditorState(), []

    @gui
    def properties(input_value: object):
        with columns(('code', 'values')) as panes:
            with panes.cell('code'):
                edited, _ = draw_editor(source, state=state)
            with panes.cell('values'):
                changed, _ = draw_any(source, expand=4)
            if edited or changed:
                reports.append((edited, changed))

    host = Host(properties, input_value=source if alias else [], width=800., height=550.)
    cache = host.cache
    try:
        source.settle()
        host.frame()
        collection = next(node for node, record in cache.records.items() if record[2].__name__ == 'draw_collection')
        cache.executor.end_frame()
        twice = []
        for row, steps in ((2, [(0, True), (0, False)]), (6, [(0, True), (32, True), (-16, True), (-16, False)])):
            x, y = cache.graph.convert_point((185., ROW * (row + .5)), source=collection, source_content=True)
            for dx, down in steps:
                host.frame((x + dx, y), down)
                twice.extend(cache.records[n][2].__name__ for n in cache.executor.end_frame() or ())
                source.settle()
        host.frame()
        twice.extend(cache.records[n][2].__name__ for n in cache.executor.end_frame() or ())
        assert source['Look']['enabled'] is False and source['Look']['layers'][0]['opacity'] != .8
        assert state.editor.seen == source.head
        assert reports == [(False, True)] * 3
        assert not twice
    finally:
        host.close()
        source.close()


def test_direct_source_follows_shape_and_returns_the_buffer():
    source, rows = Source(TEXT), Tree()
    host = Host(draw_any, input_value=source, tree=rows, expand=2, width=400., height=560.)
    try:
        assert host.result[1] is source
        host.click(200., ROW * 1.5)
        assert source['ON'] is False and host.result[1] is source
        source.text = 'options = [1, 2]\n'
        source.settle()
        host.frame()
        assert [node.keys[i] for _, node, i in rows.rows.window(0, 9)] == ['options', 0, 1]
    finally:
        host.close()
        source.close()


@pytest.mark.parametrize('read', [len, lambda b: 'extra' in b, lambda b: tuple(b.keys())])
def test_cached_structural_read_follows_a_held_branch(read):
    seen = []

    @gui(listen=())
    def summary(input_value: object):
        seen.append(read(input_value))
        return False, input_value

    source = Source(TEXT)
    branch = source['Knobs']
    host = Host(summary, input_value=branch, width=100., height=32.)
    try:
        before = read(branch)
        host.frame()
        assert seen == [before]
        source.text += '    extra = 3\n'
        source.settle()
        host.frame()
        assert seen[-1] != before and seen[-1] == read(branch)
    finally:
        host.close()
        source.close()


def test_source_color_is_one_row_and_margin_items_edit_the_tuple(show):
    host = show('background = (0.47, 0.26, 0.37)\nmargin = (10, 13, 16, 8)\n')
    assert keys(host) == ['background', 'margin', 0, 1, 2, 3]
    x, y = field(3)
    host.frame((x, y), True)
    host.frame((x + 20., y), True)
    host.frame((x + 20., y), False)
    landed(host)
    assert host.source.tree['margin'] == (10, 18, 16, 8)
    assert host.source.text.endswith('margin = (10, 18, 16, 8)\n')


def test_drag_every_margin_in_the_styled_source_tree():
    from meltygui import imgui, style

    source = Source('font_size = -1\noutline = 2\nmargin = (-22, -4, 13, 6)\nradius = 0.25\n')
    rows = Tree()

    @gui(width=400, height=380)
    def panel():
        with style(margin=(-22, -4, 13, 6)):
            draw_any(source.tree, name='params', tree=rows, width=400, height=None, expand=2)
            imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (1., 0., 0.))

    host = Host(lambda: panel(name='panel', left=0, top=0))
    host.source = source
    try:
        landed(host)
        assert rows.rows.count == 8
        for expected in (-1, 2, -22, -4, 13, 6):
            node, = [node for node, record in host.cache.records.items()
                     if record[2].__name__ == 'draw_int' and host.cache.invocations[node][0] == expected]
            x, y = host.cache.position(node)
            _, _, width, height = host.cache.graph.rect(node)
            point = x + width / 2, y + height / 2
            end = point[0] + 4, point[1]
            host.frame(point, True)
            host.frame(end, True)
            host.frame(end, False)
            landed(host)
        assert source.tree['font_size'] == 0
        assert source.tree['outline'] == 3
        assert source.tree['margin'] == (-21, -3, 14, 7)
        assert 'margin = (-21, -3, 14, 7)' in source.text
    finally:
        host.close()
        source.close()


def test_an_edit_in_the_tree_is_in_the_text_and_the_editor_follows(show):
    host = show()
    session = next(iter(host.source.sessions))
    host.click(*field(1))                                       # the chip of ON
    assert host.source.text == TEXT.replace('ON = True', 'ON = False')
    host.click(*field(3))                                       # COUNT: type a number
    host.frame(text='42')
    host.frame(keys=[ENTER])
    host.click(*field(6))                                       # Knobs.label: every keystroke is written
    host.frame(text='s')
    assert host.source.text == TEXT.replace('ON = True', 'ON = False').replace('COUNT = 3', 'COUNT = 42').replace("'knob'", "'knobs'")
    landed(host)
    assert session.seen == host.source.head and session.doc.line(3) == 'COUNT = 42'      # the editor's session is on that text
    assert host.source.tree['COUNT'] == 42 and not host.source.grown.pending


def test_rounded_radius_read_back_after_a_drag_runs_once_per_frame(show):
    host = show('radius = 0.290834431599999\n', editor=False)
    x, y = field(0)
    host.cache.executor.end_frame()
    for at, down in ((x, True), (x + 64, True), (x + 64, False)):
        host.frame((at, y), down)
        assert not host.cache.executor.end_frame()
        host.source.settle()
    landed(host)
    assert host.source.tree['radius'] == 0.450834431599999


def test_a_drag_in_the_tree_does_not_snap_back(show, drawn):
    host = show()
    del drawn[:]
    x, y = field(5)                                             # Knobs.level is drawn by the recording view; drag COUNT instead
    x, y = field(3)
    host.frame((x, y), True)
    seen = []
    for step in range(1, 30):
        host.frame((x + 4. * step, y), True)                    # a notch a frame: each is a splice, read on the source's thread
        seen.append(host.source.tree['COUNT'])
    host.frame((x + 116., y), False)
    assert seen == sorted(seen) and seen[-1] == 32, seen
    assert host.source.text.splitlines()[3] == 'COUNT = 32'
    landed(host)
    assert host.source.tree['COUNT'] == 32


def test_typing_in_the_editor_shows_in_the_tree(show, drawn):
    host = show()
    assert drawn == [0.5, 7]
    host.click(60., 8.)                                         # the editor takes the keyboard; the caret goes to line 0
    host.frame(keys=[(glfw.KEY_END, 0)])
    host.frame(text='2')
    host.frame(text='5')
    assert host.source.text.startswith('GAIN = 0.525\n')
    landed(host)
    assert drawn == [0.5, 7, 0.525] and host.source.tree['GAIN'] == 0.525


def test_held_keys_follow_nested_add_and_remove_in_the_editor(show):
    host = show()
    branch = host.source['Knobs']
    held = branch.keys()
    assert held[-1] == 'label'
    pane = host.state.pane
    end = len(TEXT.rstrip())
    pane.select(end)
    pane.focus()
    host.frame()
    host.frame(keys=[ENTER])
    host.frame(text='extra = 3')
    landed(host)
    assert list(held) == list(branch) == keys(host)[-3:] == ['level', 'label', 'extra']
    assert held[-1] == 'extra' and held.index('extra') == 2
    pane.select(len(host.source.text.rstrip()), end)
    host.frame()
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)])
    landed(host)
    assert host.source.text == TEXT
    assert list(held) == list(branch) == keys(host)[-2:] == ['level', 'label']
    assert held[-1] == 'label' and 'extra' not in held


def test_a_key_typed_in_the_editor_is_a_row_of_the_tree(show, drawn):
    host = show()
    tree = host.source.tree
    host.click(60., 8.)
    host.frame(keys=[(glfw.KEY_HOME, 0)])
    for char in 'EXTRA = 1':
        host.frame(text=char)
    host.frame(keys=[ENTER])
    landed(host)
    assert host.source.tree is not tree                         # other keys: another object for the view
    assert keys(host) == ['EXTRA', 'GAIN', 'ON', 'NAME', 'COUNT', 'Knobs', 'level', 'label']
    assert 1 in drawn
    host.click(*field(2))                                       # the rows moved down by one: ON is row 2 now
    assert host.source.text.splitlines()[2] == 'ON = False'


def test_a_tree_alone_follows_a_splice_from_outside(show, drawn):
    host = show(editor=False)
    assert drawn == [0.5, 7] and not host.source.sessions
    host.source.splice(TEXT.index('0.5'), TEXT.index('0.5') + 3, '0.875')
    host.frame()
    landed(host)
    assert drawn == [0.5, 7, 0.875]
    host.click(*field(1))
    assert host.source.text.splitlines()[:2] == ['GAIN = 0.875', 'ON = False']


def test_idle_frames_run_no_view(show):
    host = show()
    landed(host, 6)
    runs = host.cache.executor.runs
    for _ in range(5):
        host.frame()
    assert host.cache.executor.runs == runs                    # nothing polls the source
    host.frame(text='x')                                        # (no view has the keyboard: nothing to run either)
    host.source.splice(0, 0, '# a comment\n')                  # an edit that changes no key and no value
    landed(host, 6)
    runs = host.cache.executor.runs
    for _ in range(5):
        host.frame()
    assert host.cache.executor.runs == runs


def test_one_reading_runs_the_tree_once(show, drawn):
    host = show()
    landed(host, 6)
    host.cache.executor.end_frame()
    drawn.clear()
    host.source.splice(TEXT.index('0.5'), TEXT.index('0.5') + 3, '0.25')
    host.source.settle()
    for _ in range(6):
        host.frame()
        assert not host.cache.executor.end_frame()
    assert drawn == [0.25]
