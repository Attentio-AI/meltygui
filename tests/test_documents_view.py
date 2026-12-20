"""Switch notes with draw_documents and read a note longer than one view can be."""
import pytest
from editor_host import Host

from meltygui.rust import draw_documents, draw_tab, draw_text

LONG = '\n'.join(f'line {i}' for i in range(3000))
NOTES = {1: 'Short', 2: LONG, 3: ''}


@pytest.fixture
def host():
    host = Host(draw_documents, input_value=None, options=tuple(NOTES), label=lambda note: f'Note {note}',
                content=NOTES.get, left=0., top=0., width=500., height=300.)
    yield host
    host.close()


def boxes(host, view):
    body = view.__gui_definition__[0]
    return [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def test_first_note_is_shown_and_a_tab_switches(host):
    assert host.result == (True, 1)
    x, y, width, height = boxes(host, draw_tab)[1]
    assert host.frame((x + width / 2, y + height / 2), True) == (True, 2)
    assert host.frame(None, False) == (False, 2)


def test_long_note_is_drawn_in_pieces_past_one_view(host):
    host.frame(input_value=2)
    pieces = boxes(host, draw_text)
    assert max(top + tall for _, top, _, tall in pieces) > 8192
    assert all(tall <= 8192 for *_, tall in pieces)


def test_closed_note_falls_back_and_empty_options_show_nothing(host):
    host.frame(input_value=2)
    assert host.frame(options=(1, 3)) == (True, 1)
    assert host.frame(options=()) == (True, None)
    assert host.frame() == (False, None)
