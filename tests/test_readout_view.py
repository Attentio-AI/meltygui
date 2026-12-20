"""`draw_readout` (view/common/readout_view.py): its size when it wraps or is fixed, and the exact text it draws."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common import readout_view
from meltygui.view.common.readout_view import GAP, MISSING, SWATCH, draw_readout
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD
SERIES = {'loss': (1.5, 0.1234567, float('nan')), 'val': (2.0, 0.1234568, float('inf')), 'a long name': (3.0,)}


class Spy:
    """Stands in for the module's imgui and records what is drawn as (text, x, clip)."""
    def __init__(self, drawn):
        self.drawn, self.clips = drawn, []

    def __getattr__(self, name):
        return getattr(imgui, name)

    def get_window_draw_list(self):
        return self

    def push_clip_rect(self, *rect):
        self.clips.append(rect[:4])

    def pop_clip_rect(self):
        self.clips.pop()

    def add_text(self, x, y, color, text):
        self.drawn.append((text, x, self.clips[-1]))

    def add_rect_filled(self, *args):
        pass


@pytest.fixture
def show(monkeypatch):
    hosts, drawn = [], []
    monkeypatch.setattr(readout_view, 'imgui', Spy(drawn))

    def make(step=0, series=SERIES, **size):
        hosts.append(Host(lambda **a: draw_readout(left=10.0, top=10.0, **a), input_value=step, series=series, **size))
        hosts[-1].frame()
        return hosts[-1]
    make.drawn = drawn
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_readout.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def texts(show, host=None):
    return [text for text, *_ in show.drawn]


def test_wrap_height_is_rows_times_row(show):
    assert size(show(height=None, width=200.0))[1] == pytest.approx(3 * ROW, abs=1.0)


def test_width_none_wraps_to_content(show):
    host = show(step=1, width=None, height=None)
    wide = lambda s: imgui.calc_text_size(s).x
    want = SWATCH + GAP + wide('a long name') + GAP + wide('0.1234567')
    assert size(host)[0] == pytest.approx(want, abs=3.0)


def test_narrow_width_stacks_each_name_over_its_value(show):
    host = show(step=1, width=90.0, height=None)
    assert size(host)[1] == pytest.approx(6 * ROW, abs=1.0)
    value = next(d for d in show.drawn if d[0] == '0.1234567')
    assert value[1] >= 0 and value[1] + imgui.calc_text_size(value[0]).x <= 90.0 + 0.5
    name = next(d for d in show.drawn if d[0] == 'loss')
    assert name[1] + imgui.calc_text_size('loss').x <= name[2][2]      # the whole name, unclipped


def test_exact_values_follow_the_step(show):
    host = show(step=1, width=200.0, height=None)
    assert '0.1234567' in texts(show) and '0.1234568' in texts(show)
    show.drawn.clear()
    host.frame(input_value=2)
    assert texts(show).count('nan') == 1 and 'inf' in texts(show) and MISSING in texts(show)
    assert '0.1234567' not in texts(show)


@pytest.mark.parametrize('step', [-1, 3, 10])
def test_step_outside_shows_dashes(show, step):
    show(step=step, width=200.0, height=None)
    assert texts(show).count(MISSING) == 3 and 'nan' not in texts(show)


@pytest.mark.parametrize('series', [None, {}])
def test_no_series_draws_nothing(show, series):
    host = show(series=series, width=200.0, height=None)
    assert size(host)[1] == 0 and not show.drawn


def test_fixed_height_drops_rows_past_the_bottom(show):
    show(width=200.0, height=ROW + 2.0)
    assert 'loss' in texts(show) and 'val' not in texts(show)
