"""`draw_readout` (view/common/readout_view.py): the text of a value, its wrapped height, its clipping."""
import pytest

from editor_host import Host
from meltygui.view.common.readout_view import draw_readout, text
from meltygui.view.common.value_view import LEAD
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

ROW = 13.0 + 2.0 * LEAD
LEFT, TOP = 10.0, 10.0


@pytest.fixture
def show():
    hosts = []

    def make(values, **size):
        hosts.append(Host(draw_readout, input_value=values, left=LEFT, top=TOP, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_readout.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_text():
    assert text(0.25) == '0.25'
    assert text(3) == '3.0'
    assert text(None) == '-'
    assert text(float('nan')) == 'nan'
    assert text(float('-inf')) == '-inf'
    assert text(1e-9) == '1e-09'
    assert text(1e22) == '1e+22'
    assert text(0.1 + 0.2) == '0.30000000000000004'


def test_height_wraps_to_the_rows(show):
    host = show({'loss': 0.5, 'lr': 1e-4, 'acc': None}, width=200.0)
    assert size(host) == pytest.approx((200.0, 3 * ROW), abs=1.0)


def test_empty_dict_wraps_to_zero_height(show):
    assert size(show({}, width=200.0))[1] == 0.0
    assert size(show(None, width=200.0))[1] == 0.0


def test_a_long_name_is_clipped_at_a_narrow_width(show):
    host = show({'a_very_long_series_name_indeed': 1.2345678901234}, width=40.0)
    host.frame()
    assert size(host)[0] == 40.0


def test_a_fixed_height_is_kept(show):
    assert size(show({'a': 1.0}, width=100.0, height=50.0))[1] == 50.0
