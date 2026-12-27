"""Drive the public tab strip through the native input and cache paths."""
from os.path import basename

import pytest
from editor_host import Host

from meltygui.rust import draw_tab, draw_tabs

FILES = ('src/main.py', 'tests/main.py', 'README.md')


@pytest.fixture
def show():
    hosts = []

    def open_strip(**arguments):
        host = Host(draw_tabs, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_strip
    for host in hosts:
        host.close()


def boxes(host, view=draw_tab):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, shift=False):
    x, y, width, height = boxes(host)[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    host.io.key_shift = shift
    result = host.frame(point, True)
    assert not executor.end_frame()
    host.io.key_shift = False
    host.frame(point, False)
    assert not executor.end_frame()
    return result


def test_equal_captions_pick_the_original_objects(show):
    host = show(input_value=FILES[0], options=FILES, label=basename)
    changed, selected = press(host, 1)
    assert changed and selected is FILES[1]
    assert press(host, 1) == (False, FILES[1])
    assert press(host, 0) == (True, FILES[0])


def test_display_names_and_mixed_types(show):
    host = show(input_value=None, options={'One': 1, 'Text': '1'})
    assert press(host, 0) == (True, 1)
    assert press(host, 1) == (True, '1')
    mixed = show(input_value=1, options=(1, '1'))
    assert press(mixed, 1) == (True, '1')


def test_rebuilt_options_keep_the_pressed_tab(show):
    def points():
        return [(i, i + 1) for i in range(3)]

    host = show(input_value=None, options=points())
    x, y, width, height = boxes(host)[1]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True, options=points())
    assert result == (True, (1, 2))
    assert not executor.end_frame()
    assert host.frame(point, False, options=points()) == (False, (1, 2))
    assert not executor.end_frame()


def test_list_edits_and_release_are_delivered_once(show):
    selected = []
    host = show(input_value=selected, options=FILES)
    for index, shift, expected, changed in [
        (1, False, [FILES[1]], True),
        (1, False, [FILES[1]], False),
        (0, True, [FILES[1], FILES[0]], True),
        (0, False, [FILES[0]], True),
        (0, True, [], True)
    ]:
        edited, result = press(host, index, shift)
        assert result is selected and selected == expected and edited is changed
        assert host.result == (False, expected)


def test_empty_and_filtered_choices_keep_the_selection(show):
    assert show().result == (False, None)
    assert show(input_value=FILES[0], options={}).result == (False, FILES[0])
    host = show(input_value=FILES[0], options=FILES[1:])
    assert host.result == (False, FILES[0])
    assert press(host, 0) == (True, FILES[1])


def test_wrap_and_narrow_row(show):
    host = show(input_value=None, options=FILES, width=None)
    (strip,) = boxes(host, draw_tabs)
    x, y, w, h = boxes(host)[-1]
    assert strip[2:] == pytest.approx((x + w, h), abs=1)
    host.frame(width=100)
    assert boxes(host)[-1][1] > y
    assert press(host, 2) == (True, FILES[2])
    host.frame(width=100, height=32)
    assert all(y == 0 and x + w <= 101 and h == 32 for x, y, w, h in boxes(host))
    assert press(host, 0) == (True, FILES[0])


@pytest.mark.parametrize('height', [None, 32])
def test_caption_stays_put_when_a_tab_is_clipped(show, monkeypatch, height):
    from test_relative_style import raster

    from meltygui.core.runtime.toggles import Toggles

    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    host = show(options=('a-long-filename.png',), width=240, height=height)
    root, = host.cache.root_ids

    def prefix():
        return raster(host.cache, root)[:, :48]

    initial = prefix()
    for width in (100, 64, 240):
        host.frame(width=width, resizing=True)
        assert (prefix() == initial).all()


def test_no_idle_runs(show):
    host = show(input_value='A', options=('A', 'B'))
    press(host, 1)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
