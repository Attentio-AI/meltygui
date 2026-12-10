"""`draw_editor(Source(path))` through a hidden window (reserved desktop): the file is the editor's value,
and what the caller does not pass (lint, tints, spelling, the project's roster) is its source's own."""
import os
import time

import pytest

import meltygui
import meltygui.core.windowing.window_constants as glfw
import meltygui.view.common.editor_view as view
from editor_host import Host
from meltygui.core.melty import Melty
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.runtime.toggles import Toggles
from meltygui.editor import syntax
from meltygui.model.editor_model import Analysis
from meltygui.model.source_file_model import FILES, File, flush
from meltygui.model.source_model import Source
from meltygui.model.source_version_model import Fixed
from meltygui.model.spell_model import Spelling
from meltygui.state.editor_state import EditorState

TEXT = '''import os


class Knob:  # [tint=(0.9, 0.2, 0.2)]
    level = 7       # a knob wiht a levle


def turn(knob):
    return missing + knob.level
''' + ''.join(f'\n\ndef extra_{n}():\n    return Knob\n' for n in range(40))
UNDEFINED = 8         # the line of `missing`, from 0


@pytest.fixture
def file(tmp_path):
    """A file of its own project (a folder with no marker is its own root). Its text and roster are
    the process's: both go with the test."""
    path = tmp_path / 'knob.py'
    path.write_text(TEXT)
    syntax.tools()
    yield path
    FILES.pop(os.path.realpath(path), None)
    roster = Melty.rosters.pop(str(tmp_path.resolve()), None)
    if roster is not None:
        roster.close()


def host(value, name='file', **arguments):
    state = EditorState()
    shown = Host(view.draw_editor, input_value=value, name=name, state=state, left=0., top=0., width=700., height=400.,
                 **arguments)
    shown.state = state
    return shown


def shows(shown, check, seconds=5.):
    """Run frames until `check()` holds: what other threads finish is taken by the frame loop."""
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() > end:
            return False
        time.sleep(.002)
        shown.frame()
    return True


def loaded(shown):
    return shows(shown, lambda: shown.state.editor is not None and not shown.state.editor.standin
                 and shown.state.editor.doc.text == TEXT)


def at(ed, line, column):
    """Window point of a document position."""
    return ed.x(line, column) + .25 * ed.cw - ed.scroll_x, (ed.rows.row(line) + .5) * ed.lh - ed.pane.scroll_offset[1]


def models(source, kind):
    return [model for model in source.models if type(model) is kind]


def test_the_file_is_the_value_and_an_edit_is_in_it(file):
    assert meltygui.Source is Source
    scope = Source(str(file))
    shown = host(scope)
    try:
        assert loaded(shown)
        ed = shown.state.editor
        assert ed.source is scope.file and ed.path == scope.file.path and shown.result == (False, scope)
        shown.click(*at(ed, 4, 13))
        changed, value = shown.frame(keys=[(glfw.KEY_0, 0)], text='0')
        assert changed and value is scope, 'the value comes back as the caller passed it'
        flush()
        assert file.read_text() == TEXT.replace('level = 7 ', 'level = 70 ') == scope.file.text
    finally:
        shown.close()


def test_lint_tints_spelling_and_the_roster_are_the_sources_own(file, monkeypatch):
    monkeypatch.setattr(Toggles.TextEditor, 'enable_spell_check', True)
    scope = Source(str(file))
    shown = host(scope)
    second = None
    try:
        assert loaded(shown)
        ed = shown.state.editor
        assert shows(shown, lambda: ed.mark('errors', UNDEFINED, 'error') is not None), 'an undefined name'
        assert shows(shown, lambda: ed.marks.get('tints') is not None and len(ed.marks['tints']) > 0), 'the tint Knob states'
        assert shows(shown, lambda: ed.marks.get('spelling') is not None and len(ed.marks['spelling']) > 0, 10.)
        roster = Melty.rosters[str(file.parent.resolve())]
        assert roster.joined[os.path.realpath(file)] is scope.file, "the file is its project's"
        second = host(scope, name='second')
        assert loaded(second)
        assert len(models(scope.file, Analysis)) == 1 and len(models(scope.file, Spelling)) == 1, 'one of each per source'
        assert second.state.editor.own.analysis is ed.own.analysis
    finally:
        shown.close()
        if second is not None:
            second.close()


def test_what_the_caller_passes_wins_and_a_field_has_no_models(file):
    scope = Source(str(file))
    shown = host(scope, errors=[])
    field = Source('x = 1\n')
    line = host(field, name='field', single_line=True)
    try:
        assert loaded(shown)
        ed = shown.state.editor
        analysis = ed.own.analysis
        assert shows(shown, lambda: any(found == UNDEFINED + 1 for found, _ in analysis.errors)), 'the source finds it'
        shown.frame()
        assert len(ed.marks['errors']) == 0, 'the caller said none'
        assert not list(field.models) and line.state.editor.own is None, 'a one line field is no code file'
    finally:
        shown.close()
        line.close()


def test_a_restart_shows_the_last_rows_until_the_file_arrives_then_the_caret_where_it_was(file, monkeypatch):
    shown = host(Source(str(file)))
    try:
        assert loaded(shown)
        ed = shown.state.editor
        shown.click(*at(ed, 8, 11))
        saved = shown.state
        assert saved.caret > 0 and saved.view_text
    finally:
        shown.close()
    # The next launch: the file is read again, and its text is late.
    FILES.pop(os.path.realpath(file))
    held = [True]
    arrive = File.arrive
    monkeypatch.setattr(File, 'arrive', lambda found: False if held[0] else arrive(found))
    fresh = EditorState()
    for name in ('caret', 'anchor', 'collapsed', 'gaps', 'view_first', 'view_rows', 'view_text', 'view_numbers'):
        setattr(fresh, name, getattr(saved, name))
    scope = Source(str(file))
    restarted = Host(view.draw_editor, input_value=scope, name='file', state=fresh, left=0., top=0., width=700., height=400.)
    try:
        standin = fresh.editor
        assert standin.standin and restarted.result == (False, scope), 'the rows of the last session, read only'
        assert standin.doc.line(8).startswith('    return missing')
        held[0] = False
        scope.file.land()                  # what the frame loop does when the io thread wakes it (`Bell`)
        assert shows(restarted, lambda: not fresh.editor.standin, 1.), 'the view runs again when the text arrives'
        assert fresh.editor.doc.text == TEXT and fresh.editor.doc.caret == saved.caret
    finally:
        restarted.close()


def test_typing_runs_the_editor_once_a_frame(file):
    """The source's own models follow every edit, and none of them runs the editor a second time in
    the frame of the edit or in the frame a reading lands (the red double render mark)."""
    scope = Source(str(file))
    shown = host(scope)
    doubles = shown.cache.executor.end_frame
    try:
        assert loaded(shown)
        ed = shown.state.editor
        assert shows(shown, lambda: ed.mark('errors', UNDEFINED, 'error') is not None)
        shown.click(*at(ed, 4, 13))
        doubles()
        twice = []
        for char in '0 x':
            shown.frame(keys=[(glfw.KEY_0, 0)], text=char)
            twice.append(doubles())
        end = time.monotonic() + .5               # the readings of the edits land
        while time.monotonic() < end:
            time.sleep(.005)
            shown.frame()
            twice.append(doubles())
        assert scope.file.text != TEXT and not any(twice), 'a view ran twice in a frame'
    finally:
        shown.close()


def test_the_saved_rows_keep_what_a_pane_shows_of_a_long_line(file):
    """The rows of the last session go into the app's session at every exit and are read at launch: a line of a
    megabyte keeps what a pane can show of it."""
    file.write_text('x = 1\ny = "' + 'a' * (1 << 20) + '"\n')
    shown = host(Source(str(file)))
    try:
        assert shows(shown, lambda: shown.state.editor is not None and not shown.state.editor.standin
                     and shown.state.editor.doc.lines >= 2)
        shown.frame()
        assert shown.state.view_text.startswith('x = 1\ny = "aaa') and len(shown.state.view_text) < 4096
    finally:
        shown.close()


PANEL = '''from knob import Knob, turn


def build():
    return turn(Knob())
'''


def show(path, line, column):
    """`on_open`: Ctrl+B led to another file, its editor goes there."""
    Source(path).jump(line, column)


def press_b(shown, ed):
    """Ctrl+B, then the frames until its answer was taken (it is looked up on a pool thread)."""
    shown.frame(keys=[(glfw.KEY_B, glfw.MOD_CONTROL)])
    return shows(shown, lambda: ed.lookup.pending is None and not ed.lookup.owed)


HALF = 350.        # each editor's share of the window


@gui
def pair(input_value, other=None, states=(), width=0., height=0.):
    """Two files side by side, as cleanslate's ideal/two_column_demo.py shows them."""
    for at, (source, state) in enumerate(zip((input_value, other), states)):
        view.draw_editor(source, key=at, state=state, left=at * HALF, top=0., width=HALF - 4., height=400., on_open=show)



def test_ctrl_b_goes_through_the_files_project_and_jump_shows_another_files_place(file):
    """Ctrl+B needs nothing but the files: a use leads to its definition in its own file, and a place
    in another file is the caller's (`on_open`), where `Source(path).jump` moves the editor on that
    file there and gives it the keyboard, each editor running once a frame."""
    panel = file.with_name('panel.py')
    panel.write_text(PANEL)
    states = (EditorState(), EditorState())
    shown = Host(pair, input_value=Source(str(file)), other=Source(str(panel)), states=states)
    doubles = shown.cache.executor.end_frame
    try:
        assert shows(shown, lambda: all(state.editor is not None and not state.editor.standin and state.editor.doc.lines > 1 for state in states))
        Melty.rosters[str(file.parent.resolve())].settle()
        ed, other = states[0].editor, states[1].editor
        shown.click(*at(ed, 12, 12))                  # `return Knob` in extra_0
        assert press_b(shown, ed) and ed.doc.place(ed.doc.caret) == (3, 6), 'to the definition in its own file'
        shown.click(*at(ed, 0, 0))
        x, y = at(other, 4, 18)                       # inside `Knob()` in panel.py
        shown.click(x + HALF, y)
        caret = other.doc.caret
        assert other.focused and not ed.focused and other.doc.place(caret)[0] == 4
        doubles()
        twice = [None]
        shown.frame(keys=[(glfw.KEY_B, glfw.MOD_CONTROL)])
        twice.append(doubles())
        end = time.monotonic() + 2.
        while not (ed.doc.place(ed.doc.caret) == (3, 6) and ed.focused and not other.focused) and time.monotonic() < end:
            time.sleep(.002)
            shown.frame()
            twice.append(doubles())
        shown.frame()
        twice.append(doubles())
        assert other.doc.caret == caret, 'the place is the other file\'s'
        assert ed.doc.place(ed.doc.caret) == (3, 6) and ed.focused and not other.focused, 'the editor on that file went there'
        assert not any(twice), f'a view ran twice in a frame: {twice}'
    finally:
        shown.close()
        FILES.pop(os.path.realpath(panel), None)


def test_a_version_that_is_not_the_file_is_read_only(file):
    version = Fixed(str(file), lambda: TEXT.encode())
    shown = host(version)
    try:
        assert shows(shown, lambda: version.loaded and shown.state.editor.doc.text == TEXT)
        ed = shown.state.editor
        shown.click(*at(ed, 4, 13))
        changed, value = shown.frame(keys=[(glfw.KEY_0, 0)], text='0')
        assert not changed and ed.doc.text == TEXT == version.text
    finally:
        shown.close()
