"""`draw_any(hub)` on the offline sample through a hidden window (reserved desktop): rows by title,
a chat read when it is opened, open branches through a new order, a rename and a restart, nothing run when idle."""
import gc
import pytest

from editor_host import Host
from meltygui import Hub
from meltygui.core.conversion.load_save_v2 import dumps, loads
from meltygui.core.rendering.gui_any import draw_any
from meltygui.model.hub_sample import Sample
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

# A collection's row at the font of the test's ImGui context (ImGui's own, 13 high), as in test_gui_collection_keys.py.
ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP
PARTS = ['chats', 'running', 'unread', 'projects', 'computers']
FIELDS = ['title', 'status', 'asked', 'model', 'project', 'computer', 'context', 'messages', 'work']


@pytest.fixture
def show():
    gc.collect()  # Release prior editor cycles here before a Hub worker can collect them.
    hosts = []

    def make(tree=None, **arguments):
        hub, tree = Hub(Sample()), tree or Tree()
        host = Host(draw_any, input_value=hub, name='hub', tree=tree, left=0., top=0., width=500., height=900., **arguments)
        host.hub, host.tree = hub, tree
        hosts.append(host)
        settle(host)
        return host
    yield make
    for host in hosts:
        host.hub.close()
        host.close()


def settle(host, until=None, frames=3):
    """Hub answered (or `until` holds), and the frames after it ran."""
    host.hub.wait(until)
    for _ in range(frames):
        host.frame()


def labels(host):
    return [str(node.keys[index]) for _, node, index in host.tree.rows.window(0, 99)]


def press(host, label, after=0):
    """A click on the chevron of the first row labelled `label` at or after row `after`."""
    host.click(6., (labels(host).index(label, after) + .5) * ROW)
    host.frame()


def asked(host):
    return [path for path in host.hub.link.asked if 'conversation' in path]


def test_rows_are_titles_and_a_closed_chat_asks_nothing(show):
    host = show()
    hub = host.hub
    assert labels(host) == PARTS
    press(host, 'chats')
    assert labels(host)[1:4] == [chat.title for chat in hub.chats[:3]] and len(labels(host)) == len(PARTS) + 36
    press(host, 'projects')
    assert 'meltygui on Mac Mini' in labels(host)
    assert not asked(host) and hub.opened is None


def test_opening_a_chat_reads_it(show):
    host = show()
    hub = host.hub
    press(host, 'chats')
    chat = hub.chats[1]
    press(host, chat.title)
    assert hub.opened is chat
    settle(host, lambda: chat.state == '' and chat.body is not None)
    assert asked(host) and all(chat.path in path for path in asked(host))
    assert labels(host)[3:3 + len(FIELDS)] == FIELDS
    press(host, 'messages')
    assert labels(host)[11:15] == [str(message.key) for message in chat.messages] and labels(host)[11].startswith('you ')
    refused = hub.chats['Owned by another profile']
    press(host, refused.title)
    settle(host, lambda: refused.state.startswith('Conversation'))
    assert labels(host)[labels(host).index(refused.title) + 1] == 'state' and hub.opened is refused


def test_an_open_chat_stays_open_through_a_new_order_and_a_rename(show):
    host = show()
    hub = host.hub
    press(host, 'chats')
    chat, other = hub.chats[2], hub.chats[7]
    press(host, chat.title)
    settle(host, lambda: chat.state == '' and chat.body is not None)
    press(host, 'messages')
    opened = labels(host)[4:4 + len(FIELDS) + len(chat.messages)]
    assert opened[:8] == FIELDS[:8] and opened[8].startswith('you ') and opened[-1] == 'work'
    hub.link.send(other.id, 'And now?')
    settle(host, lambda: hub.chats[0] is other)
    assert labels(host)[1] == other.title and labels(host)[4] == chat.title
    assert labels(host)[5:5 + len(opened)] == opened and hub.opened is chat      # read again by the view: no press
    hub.link.rename(chat.id, 'Renamed')
    settle(host, lambda: chat.title == 'Renamed')
    assert labels(host)[4] == 'Renamed' and labels(host)[5:5 + len(opened)] == opened and hub.opened is chat


def test_open_branches_come_back_after_a_restart(show):
    host = show()
    press(host, 'chats')
    chat = host.hub.chats[2]
    press(host, chat.title)
    settle(host, lambda: chat.state == '' and chat.body is not None)
    press(host, 'messages')
    before = labels(host)
    tree = loads(dumps(host.tree))        # as a session keeps a view's state
    later = show(tree=tree)
    again = later.hub.chats[chat.id]
    assert again is not chat
    settle(later, lambda: again.state == '' and again.body is not None)
    assert labels(later) == before and later.hub.opened is None


def test_nothing_runs_when_idle_and_a_change_runs_the_view_once(show):
    host = show()
    hub = host.hub
    press(host, 'chats')
    chat = hub.chats[2]
    press(host, chat.title)
    settle(host, lambda: chat.state == '' and chat.body is not None)
    cache = host.cache
    cache.executor.end_frame()
    runs = cache.executor.runs
    for _ in range(5):
        host.frame()
    assert runs == cache.executor.runs
    hub.link.work(chat.id, description='once')
    hub.wait(lambda: chat.work._count() and chat.work._sync()[-1].description == 'once')
    twice = []
    for _ in range(3):
        host.frame()
        twice += cache.executor.end_frame() or ()
    assert cache.executor.runs > runs and not twice
    runs = cache.executor.runs
    for _ in range(5):
        host.frame()
    assert runs == cache.executor.runs
