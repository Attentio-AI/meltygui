"""`draw_search_box` (view/common/search_box_view.py): typing filters, Clear empties, a passed query shows.

The app is one search box at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import draw_str

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **size):
    return draw_search_box(input_value, name='search', left=LEFT, top=TOP, width=300.0, **size)


@pytest.fixture
def host():
    made = Host(app, input_value='')
    yield made
    made.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


def middle(host, view):
    left, top, width, height = rect(host, view)          # in the search box's coordinates
    return LEFT + left + width * 0.5, TOP + top + height * 0.5


def test_type_then_clear(host):
    host.click(*middle(host, draw_str))
    assert host.frame(text='a') == (True, 'a')          # each keystroke is returned
    assert host.frame(text='b') == (True, 'ab')
    host.frame(middle(host, draw_button), True)
    assert host.result == (True, '')                    # Clear wins over what the field committed
    host.frame(down=False)
    assert host.frame() == (False, '')
    host.frame(middle(host, draw_button), True)
    assert host.result == (False, '')                   # Clear on an empty query is no edit


def test_a_passed_query_shows_while_typing(host):
    host.click(*middle(host, draw_str))
    host.frame(text='x')
    host.frame(input_value='saved')                     # loaded from elsewhere
    assert host.frame(text='!') == (True, 'saved!')
    assert host.frame(keys=[(glfw.KEY_BACKSPACE, 0)]) == (True, 'saved')


def test_the_button_is_first_and_the_field_fills(host):
    button, field = rect(host, draw_button), rect(host, draw_str)
    assert button[0] == 0.0
    assert field[0] + field[2] == pytest.approx(300.0)
    assert field[3] == button[3]


def test_a_passed_query_is_returned(host):
    host.click(*middle(host, draw_str))
    host.frame(text='ga')
    assert host.frame(input_value='ian') == (False, 'ian')     # what the box returns is what it shows
    host.frame((0.0, 0.0), True)                                # typing ends elsewhere
    assert host.frame(input_value='sc', down=False) == (False, 'sc')



@gui
def pane(input_value: str):
    return draw_search_box(input_value, name='search', width=300.0)


def load_while_typing(box):
    """Type 'ga', then press a button whose caller loads 'saved': the press ends typing in that frame."""
    query = ['']

    def loader():
        loaded, _ = draw_button('Load', name='load', left=LEFT, top=200.0, width=60.0)
        if loaded:
            query[0] = 'saved'
        _, query[0] = box(query[0], name='box', left=LEFT, top=TOP, width=300.0, height=40.0)

    made = Host(loader)
    try:
        made.click(*middle(made, draw_str))
        made.frame(text='ga')
        made.frame((LEFT + 20.0, 205.0))               # the pointer comes to the button
        made.click(LEFT + 20.0, 205.0)
        made.frame()
    finally:
        made.close()
    return query[0]


@pytest.mark.parametrize('box', [pane, draw_search_box], ids=['in a pane', 'under the root'])
def test_a_query_loaded_by_a_button_survives_the_end_of_typing(box):
    assert load_while_typing(box) == 'saved'
