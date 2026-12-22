"""The relationship reads live calls on a hidden GL window."""
import pytest

from editor_host import Host
from examples import trace_properties as demo
from meltygui import Source, gui
from meltygui.editor import syntax
from meltygui.rust import draw_any, draw_editor
from meltygui.state.editor_state import EditorState

TEXT = 'RIGHT = {"gain": 12, "bias": 12}\nACCENT = (0.2, 0.4, 0.8)\n'


@pytest.fixture
def split(monkeypatch):
    syntax.tools()
    source, state, painted = Source(TEXT, 'sample.py'), EditorState(), []

    @gui
    def app():
        draw_editor(source, state=state, width=400., height=200., left=0., top=0.)
        draw_any(source, expand=2, width=400., height=200., left=400., top=0.)

    monkeypatch.setattr(demo, 'paint', lambda *args: painted.append(args))
    host = Host(lambda: demo.observe(app, demo.trace, 800., 200.))
    try:
        source.settle()
        host.frame()
        yield host, state, painted
    finally:
        host.close()
        source.close()


def test_equal_values_on_one_line_choose_the_hovered_literal(split):
    host, state, painted = split
    ed = state.editor
    for col in (TEXT.index('12'), TEXT.rindex('12')):
        x = ed.x(0, col)
        host.frame((x + ed.cw, ed.lh / 2))
        assert painted[-1][0][0] == x
    assert painted[-1][1][1] > painted[-2][1][1]


def test_inline_colour_has_extra_cells(split):
    host, state, painted = split
    ed = state.editor
    end = ed.x(1, len(ed.doc.line(1)))
    host.frame((end - ed.cw, ed.lh * 1.5))
    assert painted[-1][0][2] == end


def test_middle_click_reveals_offscreen_value_and_idle_stays_cached(split):
    host, state, painted = split
    source = state.editor.source
    source.put('\n' * 30 + TEXT)
    source.settle()
    host.frame()
    host.frame((490., 10.))
    assert painted[-1][0] is None and painted[-1][2][-1] == 31
    host.cache.executor.end_frame()
    for held in (True, False):
        host.io.mouse_down[2] = held
        host.frame()
        assert not host.cache.executor.end_frame()
    for _ in range(3):
        host.frame()
    assert 0 <= state.pane.y(31) < 200
    assert painted[-1][0][1] == state.pane.y(31)
    runs = host.cache.executor.runs
    for _ in range(12):
        host.frame()
    assert host.cache.executor.runs == runs


def test_drag_a_value_then_remove_all_properties(split):
    host, state, painted = split
    ed = state.editor
    host.frame((ed.x(0, TEXT.rindex('12')), ed.lh / 2))
    _, top, _, bottom = painted[-1][1]
    host.cache.executor.end_frame()
    for x, down in ((670., True), (678., True), (678., False)):
        host.frame((x, (top + bottom) / 2), down)
        assert not host.cache.executor.end_frame()
    ed.source.settle()
    host.frame()
    assert ed.source['RIGHT']['gain'] == 12
    assert ed.source['RIGHT']['bias'] == 14
    ed.source.put('')
    ed.source.settle()
    host.frame()
    painted.clear()
    host.frame((480., 10.))
    assert not painted
