"""`draw_tabs` (view/common/tabs_view.py): a press picks the option itself, also between two of one title.

The app is one strip at (10, 10), driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common.tabs_view import draw_tabs, edges

LEFT, TOP = 10.0, 10.0


class Doc:
    """A document compared by identity: two of one title are still two."""
    def __init__(self, path):
        self.path = path


def title(doc):
    return doc.path.rsplit('/', 1)[-1]


DOCS = (Doc('app/main.py'), Doc('tools/main.py'), Doc('README.md'))


def app(input_value=None, **size):
    return draw_tabs(input_value, name='tabs', options=DOCS, label=title, left=LEFT, top=TOP, **size)


@pytest.fixture
def host():
    made = Host(app, input_value=DOCS[0], width=None)
    yield made
    made.close()


def middle(at):
    lines = edges([title(doc) for doc in DOCS], 1e8)
    return LEFT + (lines[at] + lines[at + 1]) * 0.5


def test_a_press_picks_the_option_under_it_even_with_the_same_title(host):
    host.frame((middle(1), TOP + 5.0), True)
    assert host.result[0] is True
    assert host.result[1] is DOCS[1]                    # the second 'main.py', not the first
    host.frame((middle(1), TOP + 5.0), False)
    host.frame((middle(0), TOP + 5.0), True)
    assert host.result[1] is DOCS[0]


def test_a_press_on_the_lit_tab_changes_nothing(host):
    host.frame((middle(0), TOP + 5.0), True)
    assert host.result == (False, DOCS[0])
