"""draw_documents: switch notes by tab, read a long one, keep each note's scroll."""
import pytest
from editor_host import Host

from meltygui.rust import draw_documents, draw_tab
from meltygui.view.common.documents_view import _page, _reader, pieces

NOTES = {'a': ('Alpha', 'short'), 'b': ('Beta', '\n'.join(f'line {i}' for i in range(3000))),
         'c': ('Alpha', '')}
IDS = ['a', 'b', 'c']


def title(id):
    return NOTES[id][0]


def text(id):
    return NOTES[id][1]


@pytest.fixture
def show():
    hosts = []

    def open_view(**arguments):
        host = Host(draw_documents, **{'left': 10.0, 'top': 10.0, 'width': 400.0, 'height': 300.0,
                                       'options': IDS, 'label': title, 'content': text, **arguments})
        hosts.append(host)
        host.frame()
        return host

    yield open_view
    for host in hosts:
        host.close()


def nodes(host, view):
    body = view.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def press(host, index):
    x, y, width, height = host.cache.graph.rect(nodes(host, draw_tab)[index])
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    result = host.frame(point, True)
    host.frame(point, False)
    host.arguments['input_value'] = host.result[1]
    host.frame()
    return result


def scrolled(host):
    shown = set(host.cache.graph.visible_nodes())
    return [host.cache.graph.state(node).scroll_offset[1] for node in nodes(host, _reader) if node in shown]


def test_switch_read_and_keep_each_scroll(show):
    host = show(input_value='a')
    assert press(host, 1) == (True, 'b')
    assert press(host, 1) == (False, 'b')
    for _ in range(3):
        host.frame((200.0, 200.0), wheel=-5)
    host.frame((-100.0, -100.0))
    (far,) = scrolled(host)
    assert far > 0
    assert press(host, 2) == (True, 'c')         # same caption as 'a', its own ID
    assert press(host, 1) == (True, 'b')
    assert scrolled(host) == [far]


def test_missing_and_empty_selection_draw_only_the_tabs(show):
    for value in (None, 'gone'):
        host = show(input_value=value)
        assert host.result == (False, value)
        assert len(nodes(host, draw_tab)) == 3
    host = show(input_value='a', options=[])
    assert host.result == (False, 'a') and not nodes(host, draw_tab)


def test_idle_runs_nothing(show):
    host = show(input_value='b')
    host.frame()
    runs = host.cache.executor.runs
    for _ in range(3):
        host.frame()
    assert host.cache.executor.runs == runs


def test_a_note_taller_than_one_view_scrolls_to_its_last_line(show):
    lines = '\n'.join(f'line {i}' for i in range(20000))
    NOTES['long'] = ('Long', lines + '\n' * 5000 + 'word ' * 20000 + '\nTHE END')
    try:
        host = show(input_value='long', options=['long'])
        for _ in range(4):
            host.frame((200.0, 200.0), wheel=-100000)
        (offset,) = scrolled(host)
        assert offset > 20000 * 10      # the lines run past the 8192 px a single view may be tall
        for node in nodes(host, _page):
            assert host.cache.graph.rect(node)[3] < 8192
    finally:
        del NOTES['long']


@pytest.mark.parametrize('text', ['', 'one', 'a\n\nb\n\n\nc', 'x' * 50 + '\n\n' + 'y ' * 40, '\n' * 30, 'word ' * 100])
def test_pieces_join_back_to_the_note(text):
    for per_row, rows in ((4, 3), (10, 1), (1, 1)):
        found = pieces(text, per_row, rows)
        assert ''.join(found) == text
