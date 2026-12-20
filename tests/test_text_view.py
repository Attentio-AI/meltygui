"""`draw_text` (view/common/text_view.py): it wraps at the width it is given and is as high as its lines.

The app is one text at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.text_view import draw_text, wrap

LEFT, TOP = 10.0, 10.0
PARAGRAPH = 'Long text wraps at the edge of its pane and grows down as the pane narrows.'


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


def test_a_narrower_width_wraps_into_more_lines(show):
    wide, narrow = show(PARAGRAPH, width=600.0), show(PARAGRAPH, width=120.0)
    line = imgui.get_text_line_height()
    assert size(wide) == pytest.approx((600.0, line))
    assert size(narrow)[0] == 120.0
    assert size(narrow)[1] == pytest.approx(line * len(wrap(PARAGRAPH, 120.0))) and size(narrow)[1] > 3 * line


def test_a_wrapping_width_is_the_longest_line(show):
    host = show('Gain\nExposure', width=None)
    assert size(host) == pytest.approx((imgui.calc_text_size('Exposure').x, 2 * imgui.get_text_line_height()))


def test_empty_text_keeps_one_line(show):
    host = show('', width=None)
    assert size(host)[0] <= 1.0 and size(host)[1] == pytest.approx(imgui.get_text_line_height())


def test_lines_fit_and_keep_every_character(show):
    show('')                                            # a font to measure in
    text = 'a ' + 'w' * 40 + ' tail\n\nnext'
    lines = wrap(text, 60.0)
    assert all(imgui.calc_text_size(line).x <= 60.0 for line in lines)
    assert ''.join(lines).replace(' ', '') == text.replace(' ', '').replace('\n', '')
    assert lines[-2:] == ['', 'next']


def test_idle_frames_do_not_run_it_and_a_new_width_runs_it_once(show, monkeypatch):
    import meltygui.view.common.text_view as text_view
    runs = []
    monkeypatch.setattr(text_view, 'wrap', lambda *a: runs.append(a) or wrap(*a))
    host = show(PARAGRAPH, width=300.0)
    runs.clear()
    host.frame(), host.frame()
    assert runs == []
    host.frame(width=140.0), host.frame()
    assert len(runs) == 1
