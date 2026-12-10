"""Ctrl+B in the native editor view, on a hidden GL window (reserved desktop): the key, the jump,
the usage picker and the caller's part for places in other files."""
import os
import time

import pytest

import meltygui.core.windowing.window_constants as glfw
import meltygui.view.common.editor_view as view
from editor_host import Host
from meltygui.editor import lookup, syntax
from meltygui.editor.marks import Mark
from meltygui.model.roster_model import Roster
from meltygui.model.source_model import Source
from meltygui.model.source_file_model import FILES as OPENED, File, opened
from meltygui.state.editor_state import EditorState
from test_editor_lookup import FILES, place
from test_editor_view import at, declared, keys

CTRL = glfw.MOD_CONTROL
# scene.py with its last use of `build` far below the first screen.
SCENE = FILES['scene.py'] + ''.join(f'\n\ndef extra_{n}():\n    return {n}\n' for n in range(40)) + '\n\ntail = build(1)\n'
TAIL = SCENE.split('\n').index('tail = build(1)')


@pytest.fixture
def project(tmp_path):
    """open(name, **arguments): a host with the editor on that file of a small project, given its roster."""
    syntax.tools()
    texts = {**FILES, 'scene.py': SCENE}
    for name, text in texts.items():
        (tmp_path / name).write_text(text)
    roster = Roster(str(tmp_path), paths=[str(tmp_path / name) for name in texts], roots=[str(tmp_path)])
    roster.settle()
    hosts = []

    def open(name, **arguments):
        source, state = Source(texts[name], str(tmp_path / name)), EditorState()
        roster.join(source)
        host = Host(view.draw_editor, input_value=source, name=name, state=state, left=0., top=0.,
                    fold_defaults=False, path=str(tmp_path / name), roster=roster, **{'width': 700., 'height': 400., **arguments})
        host.ed, host.state, host.folder = state.editor, state, tmp_path
        hosts.append(host)
        return host
    yield open
    for host in hosts:
        host.close()
    roster.close()


def press_b(host):
    """Ctrl+B, then the frames until its answer was taken: the lookup runs on a pool thread and wakes the view."""
    host.frame(keys=[(glfw.KEY_B, CTRL)])
    ed = host.ed
    for _ in range(200):
        if ed.lookup.pending is None and not ed.lookup.owed:
            break
        if ed.lookup.pending is not None:
            ed.lookup.pending.result()
        time.sleep(.002)
        host.frame()
    host.frame()
    return host.result


def test_ctrl_b_on_a_use_jumps_to_its_definition_out_of_sight_and_flashes_it(project):
    editor = project('scene.py')
    ed = editor.ed
    editor.state.pane.focus()
    editor.state.pane.jump(TAIL + 1, token='build')
    editor.frame()
    editor.frame()
    assert ed.doc.place(ed.doc.caret) == (TAIL, 7) and ed.pane.scroll_offset[1] > 1000
    editor.frame(keys=[(glfw.KEY_B, CTRL)])
    assert ed.doc.place(ed.doc.caret) == (TAIL, 7), 'the press only asks: nothing is looked up in its frame'
    ed.lookup.pending.result(timeout=1)
    deadline = time.monotonic() + 1
    while ed.lookup.pending is not None and time.monotonic() < deadline:
        editor.frame()
    changed, _ = editor.result
    assert ed.doc.place(ed.doc.caret) == (5, 4) and ed.doc.caret == ed.doc.anchor and not changed, 'the caret is on the name of the definition'
    assert ed.pane.scroll_offset[1] == 0 and ed.marks['flash'].on(5) == [(5, Mark('flash', 4, 9))], 'brought into view and flashed'
    assert editor.state.caret == ed.doc.caret and not ed.lookup.open and declared(editor, 'choices') == []


def test_ctrl_b_on_a_definition_opens_the_picker_and_enter_jumps_into_a_fold(project):
    editor = project('scene.py')
    ed, menu = editor.ed, editor.ed.lookup
    editor.click(ed.gutter - view.FOLD / 2, at(editor, 10, 0)[1])
    assert ed.rows.hidden(11), 'the scope holding two of the uses is collapsed'
    editor.click(*at(editor, 5, 6))
    press_b(editor)
    assert menu.open and menu.rows == [('return build(count), build(count + 1)', 'scene.py:12')] * 2 + [('tail = build(1)', f'scene.py:{TAIL + 1}')]
    node = declared(editor, 'choices')[0]
    assert editor.cache.graph.rect(node)[3] == 3 * ed.lh and node in editor.cache.graph.windows(), 'the picker is the list popover'
    assert ed.doc.place(ed.doc.caret) == (5, 6), 'several uses: no jump yet'
    keys(editor, glfw.KEY_DOWN)
    assert menu.index == 1
    changed, value = keys(editor, glfw.KEY_ENTER)
    assert not changed and value.text == SCENE, 'Enter picks: it is no line break'
    assert not menu.open and ed.doc.place(ed.doc.caret) == (11, 25) and not ed.rows.hidden(11), 'the fold over the place opened'
    assert ed.marks['flash'].on(11) == [(11, Mark('flash', 25, 30))]
    editor.frame()
    assert declared(editor, 'choices') == []


def test_the_picker_closes_on_escape_and_on_a_caret_move_and_a_click_picks(project):
    editor = project('scene.py')
    ed, menu = editor.ed, editor.ed.lookup
    editor.click(*at(editor, 5, 6))
    press_b(editor)
    assert menu.open
    keys(editor, glfw.KEY_ESCAPE)
    assert not menu.open and ed.doc.place(ed.doc.caret) == (5, 6)
    press_b(editor)
    keys(editor, glfw.KEY_RIGHT)
    assert not menu.open and ed.doc.place(ed.doc.caret) == (5, 7), 'a key that is not the list\'s closes it and does its own'
    press_b(editor)
    x, y = editor.cache.position(declared(editor, 'choices')[0])
    editor.frame((x + 22, y + 1.5 * ed.lh))
    assert menu.index == 1, 'the row under the pointer is the selection'
    editor.click(x + 22, y + 2.5 * ed.lh)
    editor.frame()
    assert not menu.open and ed.doc.place(ed.doc.caret) == (TAIL, 7), 'a click on a row jumps there'
    assert ed.pane.scroll_offset[1] > 1000


def test_a_place_in_another_file_is_handed_to_the_caller(project):
    places = []
    editor = project('scene.py', on_open=lambda *where: places.append(where))
    ed = editor.ed
    editor.click(*at(editor, *place(SCENE, 'Circle(index)')))
    caret = ed.doc.caret
    press_b(editor)
    assert places == [(str(editor.folder / 'shapes.py'), 1, 6)] and ed.doc.caret == caret, 'a file line and a column from 0'
    # A definition used in this file and in the other: the picker lists both, the caller gets the other file's.
    other = project('shapes.py', on_open=lambda *where: places.append(where))
    other.click(*at(other, 5, 6))
    press_b(other)
    menu = other.ed.lookup
    assert [tag for _, tag in menu.rows] == ['shapes.py:11', 'shapes.py:11', 'scene.py:1', 'scene.py:3', 'scene.py:8']
    keys(other, glfw.KEY_DOWN, glfw.KEY_DOWN, glfw.KEY_DOWN, glfw.KEY_ENTER)
    assert places[1:] == [(str(editor.folder / 'scene.py'), 3, 7)] and not menu.open and other.ed.doc.place(other.ed.doc.caret) == (5, 6)


def peeked(host, ed, check):
    """Frames until `check()` holds: a lookup is answered on a pool thread and a file is read on the io thread."""
    for _ in range(300):
        if check():
            return True
        if ed.lookup.pending is not None:
            ed.lookup.pending.result()
        time.sleep(.002)
        host.frame()
    return check()


def test_without_on_open_another_files_place_opens_in_a_popup_and_the_next_from_it(project):
    """No `on_open`: the place is shown in a popup of the editor's own, a `draw_editor` on that file at the
    place, which has the keyboard. Its Ctrl+B opens the next one from it; Escape closes the innermost."""
    lone = project('shapes.py')
    folder, twice, frame = lone.folder, [], lone.frame
    lone.cache.executor.end_frame()

    def ended(*arguments, **named):
        # Each frame ends as the app's draw ends it: `end_frame` names the views that ran twice in it.
        result = frame(*arguments, **named)
        twice.append(lone.cache.executor.end_frame())
        return result
    lone.frame = ended
    try:
        lone.click(*at(lone, 5, 6))
        press_b(lone)
        assert len(lone.ed.lookup.rows) == 5
        keys(lone, glfw.KEY_PAGE_DOWN, glfw.KEY_ENTER)                # scene.py:8, its `square(count)`
        # It opens once the file is read (on the io thread): the frame after.
        assert peeked(lone, lone.ed, lambda: lone.ed.peeked is not None and lone.ed.peeked.editor is not None
                      and not lone.ed.peeked.editor.standin)
        peek = lone.ed.peeked
        assert peek.editor.path == os.path.realpath(folder / 'scene.py') and peek.editor.doc.text == SCENE
        assert peek.editor.doc.place(peek.editor.doc.caret) == (7, 18) and peek.editor.focused, 'on the place, with the keyboard'
        assert lone.ed.doc.place(lone.ed.doc.caret) == (5, 6) and len(declared(lone, 'draw_editor')) == 2
        # Ctrl+B in the popup, on `square`: its definition is in shapes.py, shown in the next popup.
        lone.frame(keys=[(glfw.KEY_B, CTRL)])
        assert peeked(lone, peek.editor, lambda: peek.editor.peeked is not None and peek.editor.peeked.editor is not None)
        deeper = peek.editor.peeked.editor
        assert deeper.path == os.path.realpath(folder / 'shapes.py') and deeper.doc.place(deeper.doc.caret) == (5, 4)
        assert deeper.focused and len(declared(lone, 'draw_editor')) == 3
        keys(lone, glfw.KEY_ESCAPE)
        lone.frame()
        assert peek.editor.peeked is None and lone.ed.peeked is peek and len(declared(lone, 'draw_editor')) == 2, 'the innermost closed'
        keys(lone, glfw.KEY_ESCAPE)
        lone.frame()
        assert lone.ed.peeked is None and len(declared(lone, 'draw_editor')) == 1
        press_b(lone)
        keys(lone, glfw.KEY_ENTER)
        assert lone.ed.doc.place(lone.ed.doc.caret) == (10, 11), 'the buffer\'s own places still jump'
        assert not any(twice), f'a view ran twice in a frame: {[found for found in twice if found]}'
    finally:
        for name in FILES:
            OPENED.pop(os.path.realpath(folder / name), None)


def test_a_peek_fits_a_small_editor_with_its_place_in_sight(project):
    small = project('shapes.py', width=480., height=160.)
    folder = small.folder
    try:
        small.click(*at(small, 5, 6))
        press_b(small)
        keys(small, glfw.KEY_PAGE_DOWN, glfw.KEY_ENTER)
        assert peeked(small, small.ed, lambda: small.ed.peeked is not None and small.ed.peeked.editor is not None
                      and not small.ed.peeked.editor.standin)
        inner, (popup,) = small.ed.peeked.editor, small.cache.focus.stack
        inner.wake()                # a later run of its editor (the flash ending) declares the pane again
        small.frame()
        small.frame()
        x, y, width, height = small.cache.window_rect(popup.node)
        assert 0. <= x and x + width <= 480. and 0. <= y and y + height <= 160., 'inside the editor'
        line, _ = inner.doc.place(inner.doc.caret)
        top = inner.rows.row(line) * inner.lh - inner.pane.scroll_offset[1]
        assert 0. <= top and top + inner.lh <= height, 'the place is in sight'
    finally:
        for name in FILES:
            OPENED.pop(os.path.realpath(folder / name), None)


def test_a_peek_opens_at_its_first_place_and_size_and_keeps_the_ones_it_is_given(project):
    lone = project('shapes.py')
    folder, cache = lone.folder, lone.cache

    def show():
        lone.click(*at(lone, 5, 6))
        press_b(lone)
        keys(lone, glfw.KEY_PAGE_DOWN, glfw.KEY_ENTER)
        assert peeked(lone, lone.ed, lambda: lone.ed.peeked is not None and lone.ed.peeked.editor is not None
                      and not lone.ed.peeked.editor.standin)
        (popup,) = cache.focus.stack
        return popup.node
    try:
        node = show()
        x, y, _, _ = cache.graph.info(node)['rect']
        given = (x + 30., y + 40., 520., 600.)          # the user moved and resized it: taller than the editor
        cache.graph.allocate(node, given)
        lone.frame()                                    # (the frame the drag ends in)
        lone.ed.wake()                                  # the opener runs and declares the popup again
        lone.frame()
        lone.frame()
        assert cache.graph.info(node)['rect'] == given, 'not cut to the editor, not set back'
        keys(lone, glfw.KEY_ESCAPE)
        lone.frame()
        assert cache.graph.info(show())['rect'] == given, 'the next opening keeps them'
    finally:
        for name in FILES:
            OPENED.pop(os.path.realpath(folder / name), None)


def test_a_peek_opened_again_shows_its_own_place_not_the_last_ones_scroll(project):
    small = project('scene.py', width=480., height=100.)
    folder = small.folder
    try:
        for column, line in ((28, 5), (20, 0)):     # `square`, then `Circle`, of its import: shapes.py's line 6, then 1
            small.click(*at(small, 0, column))
            press_b(small)
            assert peeked(small, small.ed, lambda: small.ed.peeked is not None and small.ed.peeked.editor is not None
                          and not small.ed.peeked.editor.standin)
            inner, (popup,) = small.ed.peeked.editor, small.cache.focus.stack
            inner.wake()
            small.frame()
            small.frame()
            height = small.cache.window_rect(popup.node)[3]
            top = inner.rows.row(line) * inner.lh - inner.pane.scroll_offset[1]
            assert inner.doc.place(inner.doc.caret)[0] == line and 0. <= top and top + inner.lh <= height, f'line {line} in sight'
            keys(small, glfw.KEY_ESCAPE)
            small.frame()
            assert small.ed.peeked is None
    finally:
        for name in FILES:
            OPENED.pop(os.path.realpath(folder / name), None)


def test_escape_drops_a_peek_whose_file_is_on_its_way(project, monkeypatch):
    lone = project('shapes.py')
    target, held, arrive = os.path.realpath(lone.folder / 'scene.py'), [True], File.arrive
    monkeypatch.setattr(File, 'arrive', lambda file: False if held[0] and file.path == target else arrive(file))
    try:
        lone.click(*at(lone, 5, 6))
        press_b(lone)
        keys(lone, glfw.KEY_PAGE_DOWN, glfw.KEY_ENTER)
        assert os.path.realpath(lone.ed.peek.path) == target and lone.ed.peeked is None, 'asked for, its file not here yet'
        keys(lone, glfw.KEY_ESCAPE)
        held[0] = False
        file = opened(target)
        file.native.wait(False)
        file.land()
        lone.frame()
        lone.frame()
        assert lone.ed.peek is None and lone.ed.peeked is None and not lone.cache.focus.stack, 'it does not open when the file comes'
    finally:
        for name in FILES:
            OPENED.pop(os.path.realpath(lone.folder / name), None)


def test_nothing_to_go_to_flashes_red_and_a_read_only_view_still_jumps(project, monkeypatch):
    import meltygui.editor.editor as session
    monkeypatch.setattr(session, 'FLASH', .02)
    editor = project('scene.py', editable=False)
    ed = editor.ed
    editor.click(*at(editor, 7, 6))
    press_b(editor)
    assert ed.marks['flash'].on(7) == [(7, Mark('flash', 4, 10, lookup.MISS))], 'a keyword leads nowhere: the word says so'
    time.sleep(.06)
    editor.frame()
    assert ed.marks['flash'] is None, 'the flash ends by itself'
    editor.click(*at(editor, 11, 13))
    press_b(editor)
    assert ed.doc.place(ed.doc.caret) == (5, 4) and editor.result[1].text == SCENE


def test_a_single_line_field_has_no_lookup():
    syntax.tools()
    state = EditorState()
    host = Host(view.draw_editor, input_value='build', name='field', state=state, left=0., top=0., width=300., height=24.,
                single_line=True, focus=True)
    try:
        host.frame()
        host.frame(keys=[(glfw.KEY_B, CTRL)])
        assert state.editor.lookup.pending is None and not state.editor.lookup.owed and host.result == (False, 'build')
    finally:
        host.close()
