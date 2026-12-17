"""`draw_text` (view/common/text_view.py): its lines rewrap when its column narrows, and the
control stacked under it follows.

The app is a column of a fixed width holding a paragraph above a button, driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.text_view import draw_text

PARAGRAPH = 'Long text wraps when the pane that holds it narrows, and what is under it moves down. ' * 3


@gui(height=None)
def column(input_value: str, color=None, wrap=True, width=0.):
    draw_text(input_value, name='text', color=color, wrap=wrap)
    draw_button('Below', name='below', width=None)


def app(input_value='', width=400., **options):
    return column(input_value, name='column', left=0., top=0., width=width, **options)


@pytest.fixture
def show():
    hosts = []

    def make(text, **arguments):
        hosts.append(Host(app, input_value=text, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.position(node, content=True), tuple(host.cache.graph.rect(node)[2:])


def test_narrowing_rewraps_and_moves_the_view_below(show):
    host = show(PARAGRAPH, width=400.)
    _, (wide, tall) = rect(host, draw_text)
    assert wide == 400.
    assert tall == pytest.approx(imgui.calc_text_size(PARAGRAPH, wrap_width=400.).y, abs=1.)
    (_, below), _ = rect(host, draw_button)
    for narrow in (300., 160., 90., 400.):            # narrow past the first width, then reverse
        host.frame(width=narrow)
        _, (now_wide, now_tall) = rect(host, draw_text)
        (_, now_below), _ = rect(host, draw_button)
        assert now_wide == narrow
        assert now_tall == pytest.approx(imgui.calc_text_size(PARAGRAPH, wrap_width=narrow).y, abs=1.)
        assert now_below - now_tall == pytest.approx(below - tall, abs=1.)
    assert (now_tall, now_below) == pytest.approx((tall, below), abs=1.)


def test_no_wrap_and_empty_and_an_hdr_colour_draw(show):
    line = imgui.get_text_line_height()
    _, (_, tall) = rect(show(PARAGRAPH, width=120., wrap=False), draw_text)
    assert tall == pytest.approx(line, abs=1.)
    _, (_, tall) = rect(show('', width=120.), draw_text)
    assert tall == pytest.approx(line, abs=1.)
    show('Bright', color=(1.6, -.1, .4, 1.))
