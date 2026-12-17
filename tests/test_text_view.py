"""`draw_text` (view/common/text_view.py): its size when it wraps, is fixed or fills, and at a new width.

The app is one text at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.text_view import draw_text

LEFT, TOP = 10.0, 10.0
PARAGRAPH = 'The editor and the inspector share one document. Change a number on either side and the other follows.'


def app(input_value=None, **size):
    return draw_text(input_value, name='text', left=LEFT, top=TOP, **size)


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


def size(host):
    body = draw_text.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_a_label_is_as_large_as_its_text(show):
    host = show('Saved')
    assert size(host) == pytest.approx(tuple(imgui.calc_text_size('Saved')), abs=1.0)
    assert host.result == (False, 'Saved')


def test_a_fixed_width_wraps_the_paragraph(show):
    host = show(PARAGRAPH, width=160.0)
    lines = imgui.calc_text_size(PARAGRAPH, wrap_width=160.0).y
    assert lines > 2.0 * imgui.get_text_line_height()
    assert size(host) == pytest.approx((160.0, lines), abs=1.0)


def test_a_narrower_width_adds_lines(show):
    wide = size(show(PARAGRAPH, width=300.0))[1]
    narrow = size(show(PARAGRAPH, width=120.0))[1]
    assert narrow > wide


def test_colour_and_empty_values_draw(show):
    assert show('', color=(1.4, 0.8, 0.2)).result == (False, '')
    assert show(None).result == (False, None)
