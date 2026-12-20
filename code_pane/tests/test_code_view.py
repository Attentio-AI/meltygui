"""draw_code through a hidden window (reserved desktop): tabs, switching, closing, restart, context, idle.

    .venv/bin/pytest -q code_pane/tests
"""
import os
import shutil
from collections import namedtuple
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))          # the repo's hidden-window host (tests/editor_host.py)

import editor_host                                # noqa: E402
from meltygui.core.conversion.load_save_v2 import dumps, loads   # noqa: E402
from meltygui.core.rendering.gui_window_prototype import _GuiWindow   # noqa: E402
from meltygui.core.runtime.app_session import AppSession, prune   # noqa: E402
from meltygui.model.source_file_model import FILES, flush, opened   # noqa: E402

import code_pane.code_view as code_view           # noqa: E402
from meltygui import gui                          # noqa: E402
from code_pane import apply, context, draw_code, open_file   # noqa: E402
from meltygui.state.core_undo import UndoManager  # noqa: E402

SAMPLE = ROOT / 'examples' / 'coding_workspace_sample'
LONG = ''.join(f'def f{n}():\n    return {n}\n\n\n' for n in range(120))


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A private copy of the sample project plus a long file; their texts go with the test."""
    monkeypatch.setenv('MELTY_GLOBAL', str(tmp_path / 'melty-global.json'))
    folder = tmp_path / 'project'
    shutil.copytree(SAMPLE, folder, ignore=shutil.ignore_patterns('__pycache__'))
    (folder / 'long.py').write_text(LONG)
    yield folder
    flush()
    for path in list(FILES):
        if path.startswith(str(tmp_path)):
            FILES.pop(path)


def host(code, registry=None):
    """draw_code in a hidden window; `registry` is a session's saved view state (a restart)."""
    window = editor_host._GuiWindow
    editor_host._GuiWindow = lambda: _GuiWindow(state_registry=registry)
    try:
        return editor_host.Host(draw_code, input_value=code, name='code', left=0., top=0., width=700., height=400.)
    finally:
        editor_host._GuiWindow = window


def ready(shown, code, frames=20):
    """Frames until the active file's editor has its text and a reading (`settle` waits for it)."""
    path = code['active']
    opened(path).ready(reading=True)
    for _ in range(frames):
        shown.frame()
        ed = state(code).editor
        if ed is not None and not ed.standin and ed.pane is not None:
            ed.doc.source.settle()
            shown.frame()
            return ed
    raise AssertionError(f'{path} never loaded: editor {ed}, standin {ed and ed.standin}, pane {ed and ed.pane}, '
                         f'file loaded {opened(path).loaded}')


def state(code):
    return code_view.desk(code).state


def test_an_empty_dict_draws_nothing_and_has_no_context(project):
    code = {}
    shown = host(code)
    try:
        assert shown.frame() == (False, {}) and code == {}
        assert context(code) is None
        open_file(code, project / 'tempo' / 'beats.py')
        assert code == {'files': [str(project / 'tempo' / 'beats.py')], 'active': str(project / 'tempo' / 'beats.py')}
    finally:
        shown.close()


def test_open_file_jumps_and_context_is_the_enclosing_def_then_the_selection(project):
    code = {}
    beats = project / 'tempo' / 'beats.py'
    open_file(code, beats, line=10)
    open_file(code, str(beats))                  # a second open activates the same tab
    assert code['files'] == [str(beats)]
    shown = host(code)
    try:
        ed = ready(shown, code)
        shown.frame()
        assert ed.doc.place(ed.doc.caret)[0] == 9, 'the caret is on line 10'
        found = context(code)
        assert (found.path, found.first, found.last) == (str(beats), 9, 11)
        assert found.text.startswith('def bar_ms') and context(code) is found
        barred = lambda: [line + 1 for line, mark in ed.marks['context'].on(0, 99) if mark.shape == 'bar']
        assert barred() == [9, 10, 11], 'the editor shows which lines the chat gets'
        state(code).pane.select(ed.doc.start(3), ed.doc.start(6))     # lines 4 .. 6, whole
        shown.frame()
        picked = context(code)
        assert picked is not found and (picked.first, picked.last) == (4, 6)
        shown.frame()
        assert barred() == [4, 5, 6]
        assert picked.text == ''.join(line + '\n' for line in beats.read_text().split('\n')[3:6])
    finally:
        shown.close()


def test_a_tab_switch_keeps_caret_and_scroll_and_a_close_moves_to_the_neighbour(project):
    code = {}
    long, beats = project / 'long.py', project / 'tempo' / 'beats.py'
    open_file(code, long, line=300)
    shown = host(code)
    try:
        ed = ready(shown, code)
        shown.frame()
        caret, scrolled = ed.doc.caret, ed.pane.scroll_offset[1]
        assert scrolled > 0 and ed.doc.place(caret)[0] == 299
        open_file(code, beats)
        other = ready(shown, code)
        assert other is not ed and other.pane.scroll_offset[1] == 0.
        open_file(code, long)
        shown.frame()
        shown.frame()
        assert state(code).editor is ed and ed.doc.caret == caret
        assert ed.pane.scroll_offset[1] == scrolled, 'the long file comes back where it was'
        open_file(code, beats)
        shown.frame()
        code_view.close_file(code, str(beats))
        shown.frame()
        assert code == {'files': [str(long)], 'active': str(long)}
        code_view.close_file(code, str(long))
        assert shown.frame() == (False, code) and code == {'files': [], 'active': None}
        assert context(code) is None
    finally:
        shown.close()


Attached = namedtuple('Attached', 'path first last text')     # the chat's own copy of a context, by value


def test_apply_replaces_what_the_context_named_as_one_undo_step(project):
    code = {}
    beats = project / 'tempo' / 'beats.py'
    text = beats.read_text()
    open_file(code, beats, line=5)
    shown = host(code)
    try:
        ed = ready(shown, code)
        shown.frame()
        ctx = context(code)
        new = 'def beat_ms(bpm: float) -> float:\n    return 60e3 / bpm'
        assert apply(code, ctx, new) == ctx.text, 'the text it replaced'
        shown.frame()
        flush()
        assert beats.read_text() == text.replace(ctx.text, new) == ed.doc.text
        assert apply(code, ctx, 'stale') is False, 'those lines no longer hold it'
        state(code).pane.select(ed.doc.start(13), ed.doc.start(14))   # the swing line, whole
        shown.frame()
        assert apply(code, context(code), 'def swing(bpm, ratio=0.5):\n')
        shown.frame()
        assert ed.doc.line(13) == 'def swing(bpm, ratio=0.5):'
        UndoManager.stack.undo()
        UndoManager.stack.undo()
        shown.frame()
        flush()
        assert ed.doc.text == text == beats.read_text(), 'Ctrl+Z takes both back'
    finally:
        shown.close()


def test_apply_by_value_in_a_file_that_is_not_shown_then_revert(project):
    """The chat hands back a copy rebuilt from a saved message, for any file: still current while its lines hold the text."""
    code = {}
    beats, song = project / 'tempo' / 'beats.py', project / 'tempo' / 'song.py'
    text = beats.read_text()
    open_file(code, song)
    shown = host(code)
    try:
        ready(shown, code)
        old = 'def bar_ms(bpm: float, beats: int = 4) -> float:\n    """Milliseconds per bar of `beats` beats."""\n    return beat_ms(bpm) * beats'
        new = 'def bar_ms(bpm, beats=4):\n    return beat_ms(bpm) * beats'
        assert apply(code, Attached(str(beats), 9, 11, old), new) == old
        ed = ready(shown, code)
        assert code['active'] == str(beats) and ed.doc.text == text.replace(old, new), 'opened on the change'
        assert apply(code, Attached(str(beats), 9, 11, old), new) is False
        assert apply(code, Attached(str(beats), 9, 10, new), old) == new, 'Revert'
        shown.frame()
        flush()
        assert beats.read_text() == text
        assert apply(code, Attached(str(beats), 5, 5, 'Milliseconds per beat'), 'Time of a beat') == 'Milliseconds per beat'
        assert ed.doc.line(4) == '    """Time of a beat at `bpm`."""', 'a part of a line'
    finally:
        shown.close()


@gui(height=None)
def listing(input_value: list):
    SEEN.append(list(input_value))


@gui
def browser(input_value: dict):
    """The files pane gets the open files by identity, as in the coding workspace."""
    listing(input_value.setdefault('files', []), name='listing')
    draw_code(input_value, name='code')


def test_open_and_close_reach_a_view_holding_the_files_list(project):
    code = {}
    beats = str(project / 'tempo' / 'beats.py')
    SEEN.clear()
    shown = editor_host.Host(browser, input_value=code, left=0., top=0., width=700., height=400.)
    try:
        shown.frame()
        open_file(code, beats)
        shown.frame()
        assert SEEN[-1] == [beats]
        code_view.close_file(code, beats)
        shown.frame()
        assert SEEN[-1] == []
    finally:
        shown.close()


def test_after_a_close_the_context_is_the_next_files(project):
    """Two fresh files at caret 0 have equal versions: the context must still tell them apart."""
    code = {}
    readme, song = project / 'README.md', project / 'tempo' / 'song.py'
    open_file(code, readme)
    shown = host(code)
    try:
        ready(shown, code)
        open_file(code, song)
        ready(shown, code)
        assert context(code).path == str(song)
        code_view.close_file(code, str(song))
        between = context(code)                  # read before the pane ran again: what it still shows
        assert between is None or between.text in song.read_text()
        shown.frame()
        found = context(code)
        assert found.path == str(readme) and found.text == readme.read_text().split('\n')[0]
    finally:
        shown.close()


def test_a_file_deleted_on_disk_keeps_its_tab_and_text(project):
    code = {}
    song = project / 'tempo' / 'song.py'
    text = song.read_text()
    open_file(code, song)
    shown = host(code)
    try:
        ed = ready(shown, code)
        song.unlink()
        for _ in range(5):
            shown.frame()
        assert code['files'] == [str(song)] and ed.doc.text == text
        assert context(code) is not None
    finally:
        shown.close()


def test_a_restart_restores_tabs_and_each_files_caret(project):
    """The dict is the caller's (@save); the per-file editor state is the pane's own saved view state."""
    session = AppSession()
    code = {}
    long, beats = project / 'long.py', project / 'tempo' / 'beats.py'
    open_file(code, long, line=200)
    shown = host(code, session.draw_state_registry)
    try:
        ed = ready(shown, code)
        shown.frame()
        caret = ed.doc.caret
        open_file(code, beats, line=5)
        ready(shown, code)
        shown.frame()
        shown.window.cache.prepare_save()
    finally:
        shown.close()
    saved = loads(dumps(session), run_on_load=False)
    prune(saved)
    code = loads(dumps(code))                    # what @save gives back
    shown = host(code, saved.draw_state_registry)
    try:
        ed = ready(shown, code)
        assert code['active'] == str(beats) and ed.doc.place(ed.doc.caret)[0] == 4
        open_file(code, long)
        ed = ready(shown, code)
        assert ed.doc.caret == caret, 'a tab not shown at exit keeps its caret'
    finally:
        shown.close()


SEEN = []


@gui(height=None)
def chip(input_value: dict):
    SEEN.append(context(input_value))


@gui
def workspace(input_value: dict):
    """A cached root, as the coding workspace's: the chat's chip reads `context` beside the pane."""
    chip(input_value, name='chip')
    draw_code(input_value, name='code')


def test_a_cached_reader_of_context_follows_the_caret(project):
    code = {}
    open_file(code, project / 'tempo' / 'beats.py', line=5)
    SEEN.clear()
    shown = editor_host.Host(workspace, input_value=code, left=0., top=0., width=700., height=400.)
    try:
        ed = ready(shown, code)
        for _ in range(3):
            shown.frame()
        assert SEEN[-1] is not None and (SEEN[-1].first, SEEN[-1].last) == (4, 6), 'beat_ms'
        runs = len(SEEN)
        for _ in range(3):
            shown.frame()
        assert len(SEEN) == runs, 'the chip is idle while nothing moves'
        code_view.desk(code).state.pane.select(ed.doc.start(14))       # into swing
        for _ in range(3):
            shown.frame()
        assert (SEEN[-1].first, SEEN[-1].last) == (14, 17) and len(SEEN) <= runs + 2
    finally:
        shown.close()


def test_clicks_in_the_editor_move_the_context_and_run_no_view_twice(project, monkeypatch):
    """Clicks move the caret, the context and its bar. (The double render a click caused in the real app, when
    the pane's subscription woke it in the same frame, does not show in this host: check it on a desktop with
    `Toggles.developer_mode`.)"""
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles, 'developer_mode', True)
    code = {}
    open_file(code, project / 'tempo' / 'beats.py')
    shown = editor_host.Host(workspace, input_value=code, left=0., top=0., width=700., height=400.)
    try:
        ed = ready(shown, code)
        for _ in range(3):
            shown.frame()
        cache = shown.window.cache
        cache.doubled.clear()
        # Where the editor's rows start in the window: one click, then the line it landed on.
        x = ed.gutter + 3 * ed.cw
        shown.click(x, 200.)
        shown.frame()
        top = 200. - state(code).pane.y(ed.doc.place(ed.doc.caret)[0] + 1) - ed.lh * .5
        cache.doubled.clear()
        for line in (9, 14, 4):
            shown.click(x, top + state(code).pane.y(line) + ed.lh * .5)
            shown.frame()
            shown.frame()
            assert ed.doc.place(ed.doc.caret)[0] == line - 1 and SEEN[-1].first <= line <= SEEN[-1].last
        assert not cache.doubled, 'a view ran twice in a frame'
    finally:
        shown.close()




def test_idle_runs_no_body_and_one_run_per_frame(project, monkeypatch):
    code = {}
    open_file(code, project / 'tempo' / 'beats.py')
    shown = host(code)
    try:
        ready(shown, code)
        for _ in range(3):
            shown.frame()
        runs = []
        tabs = code_view.draw_tabs          # called once in every run of the pane's body
        monkeypatch.setattr(code_view, 'draw_tabs', lambda *a, **k: runs.append(1) or tabs(*a, **k))
        for _ in range(10):
            shown.frame()
        assert runs == [], 'nothing runs when idle'
        open_file(code, project / 'tempo' / 'song.py')
        runs.clear()
        shown.frame()
        assert len(runs) == 1, 'one body run in the frame after an open'
    finally:
        shown.close()
