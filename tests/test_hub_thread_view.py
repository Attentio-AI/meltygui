"""The thread of examples/hub_thread.py on the offline sample through a hidden window (reserved desktop):
editors only for the changes in sight, a jump, a wheel scroll, the modes, a new edit, nothing run when idle."""
import gc
import importlib.util
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import Hub
from meltygui.model.hub_sample import Sample

spec = importlib.util.spec_from_file_location('hub_thread_example', Path(__file__).parents[1] / 'examples' / 'hub_thread.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


@pytest.fixture
def show():
    gc.collect()  # Release prior editor cycles here before a Hub worker can collect them.
    hub = Hub(Sample(story=True), cache=False).wait()
    chat = hub.chats[0].wait()
    host = Host(app.reader, input_value=0, thread=chat.thread, name='thread', left=0., top=0., width=900., height=600.)
    host.hub, host.chat, host.thread = hub, chat, chat.thread
    settle(host)
    yield host
    hub.close()
    host.close()


def settle(host, frames=3):
    for _ in range(frames):
        host.frame()


def made(change):
    """The sides of a change an editor was given: a `Source` exists only once one draws it."""
    return sorted(which for which, side in change._sides.items() if side is not None and side._source is not None)


def test_changes_in_sight_are_editors_and_the_rest_cost_nothing(show):
    changes = show.thread.changes
    assert made(changes[0]) == ['diff'] and len(changes[0].diff.source.sessions) == 1
    assert all(made(change) == [] for change in changes[2:])
    assert show.result == (False, 0)


def test_naming_a_change_goes_to_it_and_a_scroll_names_the_one_in_sight(show):
    changes = show.thread.changes
    show.frame(input_value=4, go=1)
    settle(show)
    assert show.result == (False, 4) and made(changes[4]) == ['diff'] and made(changes[5]) == ['after']
    show.frame(mode='Split')                        # measured again: the one being read stays in sight
    settle(show)
    assert show.result == (False, 4) and made(changes[4]) == ['after', 'before', 'diff']
    show.frame(mode='Diff', input_value=2, go=2)
    settle(show)
    assert made(changes[2]) == ['before']           # a deleted file is its old lines, with their numbers
    for _ in range(40):                             # back up to the start by the wheel, over an editor
        show.frame(position=(450., 300.), wheel=3.)
    settle(show)
    assert show.result[1] == 0
    show.frame(input_value=5, go=3)
    settle(show)
    assert made(changes[5]) == ['after'] and show.result == (False, 5)
    show.frame(input_value=0, go=4)
    settle(show)
    assert show.result == (False, 0)
    for _ in range(40):                             # away by the wheel: the first is still the one named
        show.frame(position=(450., 300.), wheel=-3.)
    settle(show)
    away = show.result[1]
    show.frame(input_value=0, go=5)                 # a press on the first goes to it, whatever was marked
    settle(show)
    assert away != 0 and show.result == (False, 0)


def test_modes_switch_every_editor(show):
    change = show.thread.changes[0]
    show.frame(mode='Split')
    settle(show)
    assert made(change) == ['after', 'before', 'diff'] and len(change.before.source.sessions) == len(change.after.source.sessions) == 1
    show.frame(mode='Before', input_value=1, go=1)
    settle(show)
    assert made(show.thread.changes[1]) == ['after']      # a new file has no before: it stays what it is


def test_a_new_edit_arrives_and_nothing_runs_when_idle(show):
    cache = show.cache
    cache.executor.end_frame()
    runs = cache.executor.runs
    settle(show, 5)
    assert runs == cache.executor.runs
    for _ in range(3):
        show.hub.link.tick()
    show.hub.wait(lambda: len(show.chat.work._sync()) == 11)
    settle(show)
    assert cache.executor.runs > runs and len(show.thread.changes) == 7
    show.frame(input_value=6, go=1)
    settle(show)
    assert made(show.thread.changes[6]) == ['diff'] and show.result == (False, 6)
    runs = cache.executor.runs
    settle(show, 5)
    assert runs == cache.executor.runs


def test_find_keeps_the_rows_with_the_words_and_an_empty_thread_says_so(show):
    show.frame(find='dock.after')
    settle(show)
    assert [row.kind for row in show.thread.find('dock.after')] == ['change'] and made(show.thread.changes[1]) == []
    show.frame(find='no such words')
    settle(show)
    show.frame(thread=None, find='')
    settle(show)
    assert show.result == (False, 0)
