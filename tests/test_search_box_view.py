"""`draw_search_box` (view/common/search_box_view.py): typing filters at once, Clear empties it,
a text passed from elsewhere replaces the typed one, and two boxes keep apart.

The app is two boxes, one under the other, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.search_box_view import draw_search_box

LEFT, TOP, WIDTH, STEP = 10.0, 10.0, 300.0, 40.0


def app(input_value='', other='', **size):
    one = draw_search_box(input_value, name='one', left=LEFT, top=TOP, width=WIDTH)
    draw_search_box(other, name='two', left=LEFT, top=TOP + STEP, width=WIDTH)
    return one


@pytest.fixture
def host():
    made = Host(app, input_value='')
    yield made
    made.close()


def field(top=TOP):
    return LEFT + WIDTH - 20.0, top + 8.0            # the field fills the line after the button


def test_typing_is_returned_on_every_key_and_clear_empties_it(host):
    host.click(*field())
    for char in 'ab':
        host.frame(text=char)
        assert host.result == (True, host.arguments['input_value'])
    assert host.arguments['input_value'] == 'ab'
    host.click(LEFT + 6.0, TOP + 8.0)                   # Clear, first on the line
    assert host.arguments['input_value'] == ''
    host.click(*field())
    host.frame(text='c')
    assert host.arguments['input_value'] == 'c'         # typing again starts from the cleared text


def test_a_passed_text_replaces_the_typed_one_and_the_other_box_is_untouched(host):
    host.click(*field())
    host.frame(text='x')
    host.frame(input_value='saved')                     # a saved search loaded from elsewhere
    host.frame(text='!')
    assert host.arguments['input_value'] == 'saved!'
    assert host.arguments.get('other', '') == ''



@gui(listen=())
def loader(input_value: str):
    """A saved search button: a press returns the saved search."""
    pressed, _ = draw_button('saved', name='load', width=60.0)
    if pressed:
        return input_value != 'saved', 'saved'
    return False, input_value


def root(input_value: dict):
    """The loader and the box are views of their own, as in an app's toolbar and pane."""
    loaded, query = loader(input_value['query'], name='loader', left=LEFT, top=TOP, width=60.0, height=30.0)
    if loaded:
        input_value['query'] = query
    typed, input_value['query'] = draw_search_box(input_value['query'], name='box', left=LEFT, top=TOP + STEP,
                                                  width=WIDTH)
    return loaded or typed, input_value


def test_a_saved_search_loads_while_the_box_is_being_typed_in():
    held = {'query': ''}
    host = Host(root, input_value=held)
    try:
        host.click(*field(TOP + STEP))
        host.frame(text='x')
        assert held['query'] == 'x'
        host.frame()
        host.click(LEFT + 6.0, TOP + 8.0)               # the press also takes the focus from the field
        host.frame()
        assert held['query'] == 'saved'
    finally:
        host.close()
