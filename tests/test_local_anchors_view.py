"""The synchronized panes of examples/local_anchors.py: two real editors in one hidden window (reserved desktop)."""
import gc
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'examples'))

import local_anchors as demo  # noqa: E402
import meltygui.core.windowing.window_constants as glfw  # noqa: E402
import meltygui.view.common.editor_view as view  # noqa: E402
from editor_host import Host  # noqa: E402
from meltygui import Source  # noqa: E402
from meltygui.core.rendering.core_decoration import Core  # noqa: E402
from meltygui.editor import syntax  # noqa: E402
from meltygui.editor.editor import Editor  # noqa: E402
from meltygui.state.core_undo import UndoManager  # noqa: E402
from meltygui.state.editor_state import EditorState  # noqa: E402
from scroll_sample import revisions  # noqa: E402

CTRL = glfw.MOD_CONTROL
LEFT, RIGHT = 0, 1
SIDES = pytest.mark.parametrize('side', (LEFT, RIGHT), ids=('left', 'right'))
STEP = 40.      # pixels of one wheel step
SPEED = {True: 6.67, False: 2.90}       # the most pixels one pane moves for a pixel of the other, in Even and in Lead


def slack():
    """Pixels that whole-pixel offsets may cost when the panes take turns leading: 4.3 in Even, 2.5 in Lead."""
    return 1 + SPEED[demo.Link.even] / 2


class Panes(Host):
    """The demo's root under the test host. `asked`: the last frame asked for another, as the app's loop reads it
    (a request made before a frame is that frame's; one made during it gives one more)."""

    def __init__(self, width=1120, height=720, texts=None, even=True):
        from conftest import _ensure_gl_context
        import meltygui_imgui as imgui
        _ensure_gl_context()
        self.display = tuple(imgui.get_io().display_size)
        imgui.get_io().display_size = (width, height)
        demo.before, demo.after = (Source(text, 'camera.py') for text in texts or revisions())
        demo.Link.active, demo.Link.even, demo.Link.lead, demo.Link.seen = True, even, LEFT, None
        demo.changes.cache_clear()
        self.asked, self.asks = False, 0
        super().__init__(self.root)
        self.settle()

    def root(self):
        demo.sync(self.cache)
        demo.versions(None)
        demo.ribbons(self.cache, demo.before, demo.after)

    def ask(self):
        self.asked = True
        self.asks += 1

    def frame(self, position=None, down=None, keys=(), text='', **rest):
        Core.melty.frame_count += 1         # edits of one frame are one undo step
        self.cache.request_frame = self.ask
        for item in keys:
            self.cache.imgui_input.key(*((item, 0) if isinstance(item, int) else item))
        for char in text:
            self.cache.imgui_input.character(ord(char))
        self.asked, runs = False, self.cache.executor.runs
        result = super().frame(position, down, **rest)
        self.runs = self.cache.executor.runs - runs
        self.doubles = [self.cache.records[node][2].__name__ for node in self.cache.executor.end_frame() or ()
                        if node in self.cache.records]
        return result

    def settle(self, limit=20):
        """The frames the app's loop would still draw with no more input. Returns how many."""
        for drawn in range(limit):
            if not self.asked:
                return drawn
            self.frame()
        raise AssertionError('the window never comes to rest')

    @property
    def sides(self):
        return demo.panes(self.cache, demo.before, demo.after)

    @property
    def eds(self):
        return [ed for _, ed, _ in self.sides]

    @property
    def offsets(self):
        return [ed.pane.scroll_offset[1] for ed in self.eds]

    @property
    def limits(self):
        return [max(ed.rows.count * ed.lh - rect[3], 0.) for _, ed, rect in self.sides]

    def wanted(self, lead):
        """What the pane opposite `lead` should be scrolled to, from the state now."""
        eds = self.eds
        cuts = demo.changes(eds[0].doc, eds[0].doc.version, eds[1].doc, eds[1].doc.version)[1][lead]
        return demo.follow(eds[lead], eds[1 - lead], cuts, min(rect[3] for _, _, rect in self.sides),
                           band=demo.BAND if demo.Link.even else 1.)

    @property
    def aligned(self):
        """One pane is exactly where the other one puts it (Even may let either of them place the other)."""
        return any(self.offsets[1 - lead] == self.wanted(lead) for lead in (LEFT, RIGHT))

    def middle(self, side):
        x, y, w, h = self.sides[side][2]
        return x + w / 2, y + h / 2

    def wheel(self, side, steps, settle=False):
        """Turn the wheel over a pane: positive `steps` go down. One frame, and with `settle` the ones it asks for."""
        self.frame(self.middle(side), wheel=-steps)
        if settle:
            self.settle()
        return self.offsets

    def at(self, side, line, column=0):
        """Window point of a document position."""
        _, ed, (x, y, _, _) = self.sides[side]
        return (x + ed.x(line, column) + .25 * ed.cw - ed.scroll_x,
                y + (ed.rows.row(line) + .5) * ed.lh - ed.pane.scroll_offset[1])

    def center(self, side):
        """The line in the middle of a pane."""
        _, ed, rect = self.sides[side]
        return ed.rows.line(int((ed.pane.scroll_offset[1] + rect[3] / 2) // ed.lh))

    def caret(self, side, line=None):
        """Put the caret on a line in sight, the middle one by default."""
        self.click(*self.at(side, self.center(side) if line is None else line))
        self.settle()


@pytest.fixture(autouse=True)
def undo_stack():
    UndoManager.stack.history.clear()
    UndoManager.stack.redo_stack.clear()
    yield
    UndoManager.stack.history.clear()
    UndoManager.stack.redo_stack.clear()


@pytest.fixture
def show(monkeypatch):
    """Opens the panes; `bodies` holds the editors whose body ran since it was last cleared."""
    import meltygui_imgui as imgui
    for name in ('before', 'after'):
        monkeypatch.setattr(demo, name, getattr(demo, name))
    for name in ('active', 'even', 'lead', 'seen'):
        monkeypatch.setattr(demo.Link, name, getattr(demo.Link, name))
    syntax.tools()
    gc.disable()        # a closed window may only be freed on this thread, not on a source's: collected below
    opened = []
    bodies, window = [], Editor.window
    monkeypatch.setattr(Editor, 'window', lambda ed, *rest: bodies.append(ed) or window(ed, *rest))

    def show(*size, **options):
        opened.append(Panes(*size, **options))
        opened[-1].bodies = bodies
        return opened[-1]

    yield show
    for host in opened:
        host.io.mouse_down[0] = False
        host.close()
        imgui.get_io().display_size = host.display
    opened.clear()
    bodies.clear()
    gc.collect(0)
    gc.enable()


@pytest.fixture(params=(True, False), ids=('Even', 'Lead'))
def panes(show, request):
    """The panes in both ways the wheel can drive them."""
    return show(even=request.param)


@pytest.fixture
def pair(show):
    """The panes as the demo opens them."""
    return show()


def covered(host, side):
    """Whether the blocks an editor declares hold every row in its viewport."""
    _, ed, rect = host.sides[side]
    top = ed.pane.scroll_offset[1]
    rows = range(int(top // ed.lh), min(int((top + rect[3] - 1) // ed.lh) + 1, ed.rows.count))
    shown = {row for _, _, first, count in ed.shown for row in range(int(first), int(first + count))}
    return set(rows) <= shown


def declared(host, side):
    """The block views declared inside an editor."""
    node, parent = host.sides[side][0], host.cache.graph.parent
    found = 0
    for block, record in host.cache.records.items():
        if record[2].__name__ == 'block':
            while block and block != node:
                block = parent(block)
            found += block == node
    return found


def lines(ed, prefix):
    return [line for line in range(ed.doc.lines) if ed.doc.line(line).startswith(prefix)]


# --- 1. the same frame -----------------------------------------------------
@SIDES
@pytest.mark.parametrize('steps', (1, 12))
def test_one_wheel_frame_moves_both_panes(panes, side, steps):
    assert panes.offsets == [0., 0.]
    now = panes.wheel(side, steps)
    assert min(now) > 0 and panes.aligned
    assert (max(now) if demo.Link.even else now[side]) == steps * STEP
    panes.settle()
    assert panes.offsets == now, 'nothing arrives later'


@SIDES
@pytest.mark.parametrize('steps', (1, 3, 12, 25))
def test_the_rows_in_view_are_declared_in_the_frame_of_the_wheel(panes, side, steps):
    missing = []
    for at in range(60 // steps):
        panes.wheel(side, steps)
        missing += [(at, pane, panes.offsets) for pane in (LEFT, RIGHT)
                    if not covered(panes, pane) or declared(panes, pane) != len(panes.eds[pane].shown)]
    assert missing == []


# --- 2. one run a frame ----------------------------------------------------
@SIDES
def test_no_body_runs_twice_in_a_frame_while_the_panes_scroll(panes, side):
    found = []
    for at in range(60):
        panes.bodies.clear()
        panes.wheel(side if at % 20 < 15 else 1 - side, 1)
        if panes.doubles or len(panes.bodies) != len(set(panes.bodies)):
            found.append((at, panes.doubles, len(panes.bodies)))
    assert found == []


@SIDES
def test_no_body_runs_twice_in_a_frame_for_keys_and_edits(pair, side):
    pair.wheel(side, 10, settle=True)
    pair.caret(side)
    found = []
    for keys in (glfw.KEY_PAGE_DOWN, glfw.KEY_ENTER, glfw.KEY_ENTER, glfw.KEY_PAGE_UP, (glfw.KEY_END, CTRL), (glfw.KEY_HOME, CTRL)):
        pair.bodies.clear()
        pair.frame(keys=[keys])
        found.append((keys, pair.doubles, len(pair.bodies) - len(set(pair.bodies))))
    assert [item for item in found if item[1] or item[2]] == []


# --- 3. idle ---------------------------------------------------------------
@SIDES
def test_nothing_runs_and_nothing_is_written_once_the_scroll_has_settled(panes, side, monkeypatch):
    panes.wheel(side, 7)
    panes.settle()
    writes = []
    monkeypatch.setattr(panes.cache, 'invalidate_id', lambda node: writes.append(node))
    seen, offsets, asks = demo.Link.seen, panes.offsets, panes.asks
    panes.bodies.clear()
    for _ in range(10):
        panes.frame()
        assert panes.runs == 0
    assert panes.bodies == [] and writes == [] and panes.asks == asks
    assert demo.Link.seen is seen and panes.offsets == offsets


# --- 4. reversal and drift -------------------------------------------------
@SIDES
@pytest.mark.parametrize('first', (0, 9))
def test_wheeling_down_and_back_up_returns_both_panes_exactly(panes, side, first):
    panes.wheel(side, first, settle=True)
    start = panes.offsets
    for step in (1, -1):
        for _ in range(30):
            panes.wheel(side, step)
    assert panes.offsets == start


@pytest.mark.parametrize('step, count', ((1, 20), (.5, 40), (.25, 80)))
def test_alternating_the_pane_under_the_wheel_leaves_no_growing_offset(panes, step, count):
    panes.wheel(LEFT, 4, settle=True)
    start, path, ends = panes.offsets, [at % 2 for at in range(count)], []
    for _ in range(6):
        for side in path:
            panes.wheel(side, step)
        assert all(0 < now < limit for now, limit in zip(panes.offsets, panes.limits)), 'no end was reached'
        for side in reversed(path):
            panes.wheel(side, -step)
        ends.append(panes.offsets)
    assert ends == [ends[0]] * 6, 'no trip adds to the one before'
    if step == .25 and not demo.Link.even:
        assert max(abs(a - b) for a, b in zip(start, ends[0])) <= slack()      # [159, 459] from [160, 461]
    else:
        assert ends[0] == start


def test_moving_the_pointer_and_clicking_in_the_other_pane_moves_nothing(panes):
    for steps in (3, 9, 6, 11):
        panes.wheel(LEFT, steps, settle=True)
        now = panes.offsets
        panes.frame(panes.middle(RIGHT))
        panes.settle()
        assert panes.offsets == now
        panes.caret(RIGHT)
        assert panes.offsets == now
        panes.caret(LEFT)
        assert panes.offsets == now


def test_changing_the_leading_side_without_motion_moves_no_more_than_the_rounding(panes):
    """Forced: in the demo a side takes the lead only by moving."""
    moved = []
    for at in range(45):
        panes.wheel(LEFT if at % 3 else RIGHT, 1)
        was, seen = panes.offsets, []
        for _ in range(4):
            demo.Link.lead, demo.Link.seen = 1 - demo.Link.lead, None
            panes.frame()
            seen.append(panes.offsets)
        assert seen[1:] == [seen[1]] * 3, 'further changes move nothing'
        moved += [abs(a - b) for now in seen for a, b in zip(was, now)]
    assert max(moved) <= slack()


def test_fractional_wheel_steps_return_a_plain_editor_to_where_it_was():
    """No demo here: one editor alone. A touchpad turns the wheel by fractions."""
    syntax.tools()
    state = EditorState()
    host = Host(view.draw_editor, input_value=Source(revisions()[1]), name='plain', state=state, left=0., top=0.,
                width=700., height=400.)
    try:
        host.frame((300, 200), wheel=-10)
        for step in (-.37, .37):
            for _ in range(20):
                host.frame((300, 200), wheel=step)
        assert state.editor.pane.scroll_offset[1] == 10 * STEP
    finally:
        host.close()


# --- 5. long regions -------------------------------------------------------
def travel(panes, side, step):
    """Offsets after each wheel step over a pane, until one moves nothing."""
    found = [panes.offsets]
    while len(found) < 400:
        found.append(panes.wheel(side, step))
        if found[-1] == found[-2]:
            return found[:-1]
    raise AssertionError('no end')


@pytest.mark.parametrize('side, prefix, count', ((LEFT, 'toe_', 72), (RIGHT, 'legacy_', 47)), ids=('insert', 'delete'))
def test_a_long_region_passes_smoothly_and_whole_through_the_other_pane(panes, side, prefix, count):
    _, ed, rect = panes.sides[1 - side]
    region = lines(ed, prefix)
    assert len(region) == count
    path = [now[1 - side] for now in travel(panes, side, 1)]
    jumps = [(now - was) / STEP for was, now in zip(path, path[1:])]
    fastest = 1 if demo.Link.even else (2.90, 2.23)[side]
    assert min(jumps) >= 0 and max(jumps) <= fastest, (min(jumps), max(jumps))
    seen = {line for line in region for top in path if top <= ed.rows.row(line) * ed.lh <= top + rect[3] - ed.lh}
    assert seen == set(region), 'rows that were never in view'


@SIDES
def test_even_moves_neither_pane_further_than_the_wheel(pair, side):
    path = travel(pair, side, 1)
    assert max(abs(b - a) for was, now in zip(path, path[1:]) for a, b in zip(was, now)) <= STEP


# --- 6. the ends -----------------------------------------------------------
@SIDES
def test_the_ends_of_one_pane_are_the_ends_of_the_other(panes, side):
    assert panes.offsets == [0., 0.]
    assert panes.wheel(side, 500) == panes.limits
    panes.settle()
    assert panes.offsets == panes.limits
    assert panes.wheel(side, -500) == [0., 0.]


@SIDES
def test_wheel_steps_reach_both_ends_at_full_speed(panes, side):
    for step, ends in ((1, panes.limits), (-1, [0., 0.])):
        path = travel(panes, side, step)
        assert path[-1] == ends
        moves = [max(abs(b - a) for a, b in zip(was, now)) for was, now in zip(path, path[1:])]
        assert len([move for move in moves if move < STEP - 1]) <= 2, ('steps that lost their size', moves[-12:])


# --- 7. other ways to move -------------------------------------------------
@SIDES
def test_page_down_ctrl_end_and_ctrl_home_are_followed_in_the_same_frame(pair, side):
    pair.caret(side)
    for keys in (glfw.KEY_PAGE_DOWN, (glfw.KEY_END, CTRL), (glfw.KEY_HOME, CTRL)):
        was = pair.offsets
        pair.frame(keys=[keys])
        now = pair.offsets
        assert now[side] != was[side] and now[1 - side] != was[1 - side] and demo.Link.lead == side
        assert pair.aligned and covered(pair, LEFT) and covered(pair, RIGHT)
        pair.settle()
        assert pair.offsets == now


@SIDES
def test_dragging_the_scroll_bar_is_followed_in_the_same_frame(pair, side):
    x, y, w, h = pair.sides[side][2]
    x += w - view.BAR / 2
    pair.frame((x, y + 10), True)
    for down in (60, 140, 90, h - 10, 10):
        was = pair.offsets
        pair.frame((x, y + down), True)
        now = pair.offsets
        assert now[side] != was[side] and now[1 - side] != was[1 - side], down
        assert pair.aligned and covered(pair, 1 - side)
    pair.frame((x, y + 10), False)
    pair.settle()
    assert pair.offsets == [0., 0.]


@SIDES
def test_a_selection_dragged_past_the_edge_is_followed_in_the_same_frame(pair, side, monkeypatch):
    monkeypatch.setattr(view, 'CREEP', 400.)
    x, y, w, h = pair.sides[side][2]
    pair.frame(pair.at(side, 5, 3), True)
    for _ in range(12):
        pair.frame((x + w / 2, y + h + 30), True)
        assert pair.aligned
    assert pair.offsets[side] > 0 and demo.Link.lead == side
    pair.frame((x + w / 2, y + h + 30), False)


def followed(panes, side):
    """Frames the other pane needed after the last one, drawing only those that were asked for."""
    for late in range(4):
        if demo.Link.lead == side and panes.aligned:
            return late
        assert panes.asked, f'the other pane is stale and no frame comes: {panes.offsets}, wanted {panes.wanted(side)}'
        panes.frame()
    raise AssertionError('never aligned')


@SIDES
def test_a_key_in_the_frame_after_typing_is_followed_at_most_one_frame_late(pair, side):
    """The caller confirms an edit in the frame after it: input is then delivered by the tree, after `sync`."""
    pair.wheel(side, 12, settle=True)
    pair.caret(side)
    pair.frame(keys=[glfw.KEY_X], text='x')
    pair.frame(keys=[glfw.KEY_ESCAPE])
    pair.frame(keys=[glfw.KEY_Y], text='y')
    pair.frame(keys=[(glfw.KEY_HOME, CTRL)])
    assert pair.offsets[side] == 0
    assert followed(pair, side) <= 1
    pair.settle()
    assert pair.offsets == [0., 0.] and pair.aligned


@SIDES
def test_a_press_on_a_half_hidden_row_is_followed_at_most_one_frame_late(pair, side):
    """A new press is delivered by the tree too, and a half hidden row scrolls into view."""
    pair.wheel(side, 1.3, settle=True)
    _, ed, (x, y, _, _) = pair.sides[side]
    was = pair.offsets[side]
    hidden = was % ed.lh
    assert hidden > 0
    pair.frame((x + ed.gutter + 40, y + (ed.lh - hidden) / 2), True)
    assert pair.offsets[side] < was, 'the row under the pointer came into view'
    assert followed(pair, side) <= 1
    pair.frame(down=False)
    pair.settle()
    assert pair.aligned


@SIDES
@pytest.mark.parametrize('typed', (False, True), ids=('at rest', 'right after typing'))
def test_a_jump_the_app_asks_for_is_followed(pair, side, typed):
    """`Pane.jump`, as a go to definition or a search result does."""
    pair.wheel(side, 12, settle=True)
    pair.caret(side)
    if typed:
        pair.frame(keys=[glfw.KEY_ENTER])
    pair.eds[side].handle.jump(150)
    pair.frame()
    assert pair.offsets[side] > 1000
    assert followed(pair, side) <= 1


@SIDES
def test_an_undo_out_of_sight_is_followed(pair, side):
    pair.caret(side, 3)
    pair.frame(keys=[glfw.KEY_ENTER])
    pair.settle()
    pair.wheel(1 - side, 30, settle=True)
    assert min(pair.offsets) > 0
    UndoManager.undo()
    pair.frame()
    assert pair.offsets[side] == 0
    assert followed(pair, side) <= 1
    pair.settle()
    assert pair.offsets == [0., 0.] and [ed.doc.text for ed in pair.eds] == list(revisions())


# --- 8. editing ------------------------------------------------------------
@SIDES
@pytest.mark.parametrize('lead', (LEFT, RIGHT), ids=('left leads', 'right leads'))
@pytest.mark.parametrize('steps', (5, 14, 26, 38))
def test_a_new_line_moves_neither_pane_and_the_next_wheel_step_aligns_them(pair, side, lead, steps):
    pair.wheel(lead, steps, settle=True)
    pair.caret(side)
    was, ed, count = pair.offsets, pair.eds[side], pair.eds[side].doc.lines
    cuts = demo.changes.cache_info().misses
    pair.frame(keys=[glfw.KEY_END])
    pair.frame(keys=[glfw.KEY_ENTER])
    pair.settle()
    assert ed.doc.lines == count + 1 and demo.changes.cache_info().misses == cuts + 1, 'one new diff'
    assert pair.offsets == was
    now = pair.wheel(side, 1)
    assert now != was and pair.aligned
    pair.settle()
    assert pair.offsets == now


def test_typing_and_undo_in_both_panes_move_neither_and_the_next_wheel_step_aligns_them(pair):
    pair.wheel(LEFT, 10, settle=True)
    texts, was = [[ed.doc.text for ed in pair.eds]], pair.offsets
    for side in (LEFT, RIGHT, LEFT):
        pair.caret(side)
        pair.frame(keys=[glfw.KEY_END])
        pair.frame(keys=[glfw.KEY_ENTER])
        pair.settle()
        texts.append([ed.doc.text for ed in pair.eds])
        assert texts[-1][side] != texts[-2][side] and texts[-1][1 - side] == texts[-2][1 - side]
        assert [demo.before.text, demo.after.text] == texts[-1] and pair.offsets == was
        kinds = demo.changes(pair.eds[0].doc, pair.eds[0].doc.version, pair.eds[1].doc, pair.eds[1].doc.version)[0]
        assert kinds[-1][2] == pair.eds[0].doc.lines and kinds[-1][4] == pair.eds[1].doc.lines
    was = pair.wheel(LEFT, 1, settle=True)
    assert pair.aligned
    for then in reversed(texts[:-1]):
        UndoManager.undo()
        pair.frame()
        pair.settle()
        assert [ed.doc.text for ed in pair.eds] == then and pair.offsets == was
    pair.wheel(RIGHT, 1)
    assert pair.aligned


# --- 9. apart --------------------------------------------------------------
@SIDES
def test_apart_each_pane_scrolls_alone_and_linking_follows_the_last_that_moved(pair, side):
    pair.wheel(LEFT, 5, settle=True)
    demo.Link.active = False
    pair.frame()
    was = pair.offsets
    assert pair.wheel(1 - side, 4)[side] == was[side]
    now = pair.wheel(side, 9)
    assert now[1 - side] == was[1 - side] + 4 * STEP and now[side] == was[side] + 9 * STEP
    pair.settle()
    demo.Link.active = True
    pair.frame()
    assert demo.Link.lead == side and pair.offsets[side] == now[side], 'the pane that moved last stays'
    assert pair.aligned and pair.offsets[1 - side] != now[1 - side] and covered(pair, 1 - side)


def test_the_chip_over_the_gap_unlinks_and_links_without_further_input(pair):
    def press(active):
        for _ in range(3):
            (_, _, (x, y, w, _)), (_, _, (u, _, _, _)) = pair.sides
            pair.click((x + w + u) / 2, y - 24)
            pair.settle()
            if demo.Link.active == active:
                return
        raise AssertionError('the chip does nothing')

    pair.wheel(LEFT, 5, settle=True)
    was = pair.offsets
    press(False)
    assert pair.offsets == was
    apart = pair.wheel(RIGHT, 9, settle=True)
    assert apart[LEFT] == was[LEFT]
    press(True)
    assert pair.offsets[RIGHT] == apart[RIGHT] and pair.offsets[LEFT] != apart[LEFT] and pair.aligned


# --- 10. folds -------------------------------------------------------------
@SIDES
@pytest.mark.parametrize('how', ('gutter', 'chord'))
def test_a_fold_in_one_pane_keeps_the_panes_together(pair, side, how):
    ed = pair.eds[side]
    head = lines(ed, 'def blend')[0]
    while not pair.offsets[side] + 100 < ed.rows.row(head) * ed.lh < pair.offsets[side] + 400:
        pair.wheel(side, 1)
    pair.settle()
    was, rows = pair.offsets, ed.rows.count
    if how == 'gutter':
        pair.click(pair.sides[side][2][0] + ed.gutter - view.FOLD / 2, pair.at(side, head)[1])
    else:
        pair.caret(side, head)
        pair.frame(keys=[(glfw.KEY_MINUS, CTRL)])
    pair.settle()
    assert ed.rows.count < rows and ed.rows.folded(head)
    assert pair.offsets[side] == was[side] and pair.aligned
    for at in (side, 1 - side):
        for steps in (1, 3, -2):
            before = pair.offsets
            now = pair.wheel(at, steps, settle=True)
            assert (now[0] - before[0]) * steps > 0 and (now[1] - before[1]) * steps > 0 and pair.aligned
            assert covered(pair, LEFT) and covered(pair, RIGHT)
    pair.caret(side)
    for key, ends in ((glfw.KEY_END, pair.limits), (glfw.KEY_HOME, [0., 0.])):
        pair.frame(keys=[(key, CTRL)])
        pair.settle()
        assert pair.offsets == ends


# --- 11. sizes and texts ---------------------------------------------------
@pytest.mark.parametrize('width, height', ((420, 200), (200, 90), (1120, 3600), (420, 3600)))
def test_small_and_tall_windows_scroll_within_range(show, width, height):
    pair = show(width, height)
    for even in (True, False):
        demo.Link.even = even
        for side in (LEFT, RIGHT):
            for steps in (1, 5, 40, 500, -3, -500):
                now = pair.wheel(side, steps)
                assert all(0 <= at <= limit for at, limit in zip(now, pair.limits)), (side, steps, now, pair.limits)
    if height == 3600:
        assert pair.limits == [0., 0.] and pair.offsets == [0., 0.]


@pytest.mark.parametrize('texts', (('', ''), ('', revisions()[1]), (revisions()[0], ''), (revisions()[0],) * 2, ('a\n' * 300, 'b\n' * 90)),
                         ids=('both empty', 'no left', 'no right', 'the same', 'nothing shared'))
def test_empty_equal_and_unrelated_texts_scroll_within_range(show, texts):
    pair = show(texts=texts)
    for even in (True, False):
        demo.Link.even = even
        for side in (LEFT, RIGHT):
            for steps in (1, 9, 500, -4, -500):
                now = pair.wheel(side, steps)
                assert all(0 <= at <= limit for at, limit in zip(now, pair.limits)), (side, steps, now, pair.limits)
    assert now == [0., 0.]
    if texts[0] == texts[1]:
        pair.wheel(LEFT, 9)
        assert pair.offsets[0] == pair.offsets[1]
