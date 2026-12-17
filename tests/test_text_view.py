"""`draw_text` (view/common/text_view.py): a paragraph wraps at the width it has, and the
views stacked under it move when it grows taller. Driven through the GL test host."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.text_view import draw_text

PARAGRAPH = 'Long text wraps at the width of its pane and grows down, pushing the controls under it.'


@gui
def stack(input_value: str, width=0.0):
    draw_text(input_value, name='text')
    draw_button('Below', name='below', width=None)


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


@pytest.fixture
def show():
    hosts = []

    def make(input_value=PARAGRAPH, **arguments):
        hosts.append(Host(stack, input_value=input_value, left=0.0, top=0.0, height=600.0, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def test_narrowing_the_pane_rewraps_and_moves_the_stack_down(show):
    host = show(width=800.0)
    line = imgui.get_text_line_height()
    _, _, wide, one = rect(host, draw_text)
    assert wide == pytest.approx(800.0, abs=1.0)
    assert one == pytest.approx(line, abs=1.0)
    below = rect(host, draw_button)[1]
    host.frame(width=160.0)
    _, _, narrow, many = rect(host, draw_text)
    assert narrow == pytest.approx(160.0, abs=1.0)
    assert many > 3.0 * line
    assert rect(host, draw_button)[1] - below == pytest.approx(many - one, abs=1.0)
    host.frame(width=800.0)
    assert rect(host, draw_text)[3] == pytest.approx(one, abs=1.0)


def test_empty_text_draws(show):
    host = show(width=300.0, input_value='')
    assert rect(host, draw_text)[2] == pytest.approx(300.0, abs=1.0)
