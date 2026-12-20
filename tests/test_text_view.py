"""`draw_text` (view/common/text_view.py): it wraps to the width it is given, a label wraps to its
own text, and a caller's font style changes its size.

The app is a text at (10, 10) above a button, driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.core.styling.relative_style import style
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.text_view import draw_text
from test_relative_style import rules, typeface  # noqa: F401  (fixtures: Melty's fonts, baked)

WORDS = 'The quick brown fox jumps over the lazy dog. ' * 6


def app(input_value='', **size):
    draw_text(input_value, name='text', left=10.0, top=10.0, **size)
    draw_button('Below', name='below', width=None)


@pytest.fixture
def show():
    hosts = []

    def make(text, **size):
        hosts.append(Host(app, input_value=text, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node))


def test_a_paragraph_grows_taller_as_it_narrows(show):
    host = show(WORDS, width=600.0)
    wide = rect(host, draw_text)
    host.frame(width=200.0)
    narrow = rect(host, draw_text)
    line = imgui.get_text_line_height()
    assert narrow[2] == 200.0
    assert narrow[3] > wide[3] + line
    assert narrow[3] == pytest.approx(imgui.calc_text_size(WORDS, wrap_width=200.0).y, abs=1.0)
    below = rect(host, draw_button)
    assert below[1] >= narrow[1] + narrow[3]            # the next control moves down with it
    host.frame(width=600.0)
    assert rect(host, draw_text) == wide                # and back


def test_a_label_wraps_to_its_text(show):
    host = show('Gain', width=None)
    assert rect(host, draw_text)[2] == pytest.approx(imgui.calc_text_size('Gain').x, abs=1.0)


def test_empty_text_is_one_line(show):
    host = show('', width=200.0)
    assert rect(host, draw_text)[3] == pytest.approx(imgui.get_text_line_height(), abs=1.0)


def test_a_font_style_from_the_caller_resizes_it(rules, typeface):
    look = []

    def styled():
        with style(font_size=look[0] if look else 0):
            draw_text('Gain', name='text', width=None)

    host = typeface(styled)
    host.settle()
    plain = rect(host, draw_text)
    look.append(12)
    host.settle()
    large = rect(host, draw_text)
    assert large[2] > plain[2] and large[3] > plain[3]


def test_it_runs_once_per_resize_and_not_when_idle(show, monkeypatch):
    from meltygui.view.common import text_view
    runs = []
    wrapped = text_view.imgui.text_wrapped
    monkeypatch.setattr(text_view.imgui, 'text_wrapped', lambda text: (runs.append(text), wrapped(text)))
    host = show(WORDS, width=600.0)
    del runs[:]
    host.frame(), host.frame()
    assert runs == []
    for width in (500.0, 400.0, 300.0):
        host.frame(width=width)
        assert len(runs) == 1
        del runs[:]
