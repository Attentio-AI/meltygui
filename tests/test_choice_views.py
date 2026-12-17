"""`draw_radio` (radio_view.py) and `draw_tabs` (tabs_view.py): the dropdown's call, options that
share a label, and a list for several tabs. One view at (10, 10) in the GL test host."""
from os.path import basename

import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.radio_view import draw_radio
from meltygui.view.common.tabs_view import draw_tab, draw_tabs, select

PATHS = ('src/main.py', 'tests/main.py', 'README.md')
LEFT, TOP = 10.0, 10.0


def app(shown=draw_tabs, input_value=None, **options):
    return shown(input_value, name="choice", left=LEFT, top=TOP, width=400.0, **options)


@pytest.fixture
def show():
    hosts = []

    def make(view, value, **options):
        hosts.append(Host(app, shown=view, input_value=value, **options))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def centres(host, part):
    """The centre of each `part` (a tab or a button) in drawing order."""
    body = part.__gui_definition__[0]
    found = [node for node, record in host.cache.records.items() if record[2] is body]
    rects = sorted(host.cache.position(node) + tuple(host.cache.graph.rect(node)[2:]) for node in found)
    return [(x + w * 0.5, y + h * 0.5) for x, y, w, h in rects]


def test_select():
    assert select('a', 'a') == (False, 'a') and select('a', 'b') == (True, 'b')
    chosen = ['a']
    assert select(chosen, 'a') == (False, chosen)
    assert select(chosen, 'b', shift=True) == (True, ['a', 'b']) and select(chosen, 'a', True)[1] is chosen
    assert select(chosen, 'b', True) == (True, []) and select(chosen, 'c') == (True, ['c'])


@pytest.mark.parametrize('view, part', [(draw_tabs, draw_tab), (draw_radio, draw_button)])
def test_same_label_picks_its_own_path(show, view, part):
    host = show(view, PATHS[0], options=PATHS, label=basename)
    first, second, _ = centres(host, part)
    host.click(*second)
    assert host.arguments['input_value'] == 'tests/main.py'
    host.frame(second, True)                        # the current one again: no edit
    assert host.result == (False, 'tests/main.py')
    host.frame(second, False)
    host.click(*first)
    assert host.arguments['input_value'] == 'src/main.py'


@pytest.mark.parametrize('view, part', [(draw_tabs, draw_tab), (draw_radio, draw_button)])
def test_equal_text_and_a_dict(show, view, part):
    host = show(view, '1', options=(1, '1'))           # one label twice, `str` equal too
    host.click(*centres(host, part)[0])
    assert host.arguments['input_value'] == 1 and type(host.arguments['input_value']) is int
    host = show(view, 1.0, options={'Half': 0.5, 'Full': 1.0})
    host.click(*centres(host, part)[0])
    assert host.arguments['input_value'] == 0.5


@pytest.mark.parametrize('view', [draw_tabs, draw_radio])
@pytest.mark.parametrize('value, options', [(None, PATHS), ('gone', PATHS), ('x', ()), ([], ())])
def test_nothing_to_pick(show, view, value, options):
    host = show(view, value, options=options)
    assert host.result == (False, value)


def test_a_list_selects_several_in_place(show):
    chosen = ['src/main.py']
    host = show(draw_tabs, chosen, options=PATHS, label=basename)
    first, second, third = centres(host, draw_tab)
    host.io.key_shift = True
    host.click(*second)
    assert chosen == ['src/main.py', 'tests/main.py'] and host.arguments['input_value'] is chosen
    host.click(*first)
    host.click(*second)
    assert chosen == []                                 # still a list: still several
    host.io.key_shift = False
    host.click(*third)
    assert chosen == ['README.md'] and host.arguments['input_value'] is chosen
