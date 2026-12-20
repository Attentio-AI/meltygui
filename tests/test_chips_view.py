"""Drive the chip strip through the native input and cache paths."""
import pytest
from editor_host import Host

from meltygui.view.common.chips_view import draw_chip, draw_chips

NAMES = ('alpha', 'beta', 'gamma')


@pytest.fixture
def show():
    hosts = []

    def open_strip(**arguments):
        host = Host(draw_chips, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_strip
    for host in hosts:
        host.close()


def boxes(host, view=draw_chip):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index):
    x, y, width, height = boxes(host)[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True)
    assert not executor.end_frame()
    host.frame(point, False)
    assert not executor.end_frame()
    return result


def test_press_removes_in_place_once(show):
    items = list(NAMES)
    host = show(input_value=items)
    assert host.result == (False, items)
    changed, result = press(host, 1)
    assert changed and result is items and items == ['alpha', 'gamma']
    assert host.result == (False, items)


def test_other_chips_keep_working_after_a_removal(show):
    items = list(NAMES)
    host = show(input_value=items)
    press(host, 0)
    assert press(host, 1) == (True, items) and items == ['beta']
    assert press(host, 0)[0] and items == []


def test_duplicates_remove_one(show):
    items = ['a', 'a', 'b']
    host = show(input_value=items)
    press(host, 1)
    assert items == ['a', 'b']


def test_wraps_in_a_narrow_width(show):
    items = list(NAMES)
    host = show(input_value=items, width=None)
    y = boxes(host)[0][1]
    assert all(b[1] == y for b in boxes(host))
    host.frame(width=100)
    assert boxes(host)[-1][1] > y
    assert press(host, 2) == (True, items) and items == ['alpha', 'beta']


def test_empty_list_takes_no_height(show):
    items = []
    host = show(input_value=items, width=None)
    assert host.result == (False, items)
    assert boxes(host) == []
    (strip,) = boxes(host, draw_chips)
    assert strip[3] == pytest.approx(0, abs=1)


def test_label_names_non_string_items(show):
    items = [1, 2, 3]
    host = show(input_value=items, label=lambda n: f'run {n}')
    assert press(host, 1) == (True, items) and items == [1, 3]



def test_a_label_too_long_keeps_its_start_and_end():
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.chips_view import squeeze
    name = 'transformer/lr3e-4/warmup2000/seed4'

    @gui
    def measure(input_value: float):
        full = imgui.core._box_text(name).x
        short = squeeze(name, full * input_value)
        return True, (squeeze(name, 1e4), short, imgui.core._box_text(short).x <= full * input_value)

    host = Host(measure, input_value=.5)
    host.adopt = False
    try:
        whole, short, fits = host.frame()[1]
        assert whole == name and fits
        assert short.startswith('tr') and short.endswith('seed4') and '\u2026' in short
        host.frame(input_value=0.0)
        assert host.result[1][1] == '\u2026'
    finally:
        host.close()
