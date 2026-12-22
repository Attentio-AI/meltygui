"""Hub's read-only inspector and stream protocol, without a network connection."""
import io
import json
import pickle
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest

from examples.hub_index import Sample
from meltygui import Hub, gui
from meltygui.model import hub_live
from meltygui.view.common.dict_view import Rows
from meltygui.rust import draw_any
from meltygui.view.common.dict_view import Tree
from editor_host import Host


def test_config_is_independent_of_desktop(monkeypatch, tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert hub_live.Feed(10).config == Path.home() / '.config' / 'thermostat-remote'


def test_same_project_path_on_two_computers():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    row = dict(project='Garden', project_root='/src/garden', id='a')
    studio = dict(row, source_id='local', computer='Studio')
    mini = dict(row, source_id='mini', computer='Mini')
    feed._publish('', feed.listing, dict(conversations=[studio, mini]))
    assert len(hub.projects) == 2
    assert len(set(map(str, hub.projects))) == 2
    held = hub.projects['mini:/src/garden']
    assert list(held) == ['mini:a']
    feed._publish('', feed.listing, dict(conversations=[mini]))
    assert hub.projects['Garden'] is held


def test_open_chat_moves_and_restores_by_identity():
    sample = Sample(10)
    hub = Hub(_feed=sample)
    rows = Rows(hub, 1, ())
    rows.flip(1)
    assert len(sample.watchers) == 1
    rows.flip(3)
    chat = hub.chats['Light through glass']
    assert len(sample.watchers) == 2
    saved = pickle.dumps(rows.flipped)
    assert b'Light through glass' not in saved
    sample.updated = True
    sample.show()
    rows.top = rows.check(rows.top)
    assert rows.top.open[1].open[0].value is chat
    rows = Rows(hub, 1, pickle.loads(saved))
    assert rows.top.open[1].open[0].value is chat
    assert chat.title == 'Glass in sunlight'
    rows.flip(2)
    assert len(sample.watchers) == 1


def test_live_projections_and_messages():
    sample = Sample(10)
    hub = Hub(_feed=sample)
    working = hub.chats.where(lambda c: c.working)
    sunlight = hub.chats.find('sunlight OPUS')
    assert not sunlight
    models = working.group_by('model')
    opus = models['Opus']
    chat = opus[0]
    assert hub.projects['MeltyGUI'][0] is hub.computers['Studio'][0] is chat
    assert chat.messages[-1].role == 'user'
    sample.updated = True
    sample.show()
    assert not working and not models and not opus
    assert sunlight[0] is chat
    assert hub.chats[0] is chat
    assert '2.4' in chat.messages[-1].text
    sample.updated = False
    sample.show()
    assert opus[0] is chat


def test_duplicate_names_and_missing_fields():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    feed._publish('', feed.listing, {'conversations': [{'id': 'a'}, {'id': 'a', 'source_id': 'b'}]})
    assert hub.chats['local:a'] is not hub.chats['b:a']
    with pytest.raises(KeyError, match='Ambiguous'):
        hub.chats['Untitled']
    assert len(hub.projects['local:No project']) == 1
    feed._publish('', feed.listing, {})
    assert not hub.chats


def test_python_projection_and_iteration_finish_on_their_starting_list():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    original = list(hub.chats)
    entries = iter(hub.chats.items())
    values = iter(hub.chats.values())
    first = next(entries)
    assert next(values) is first[1]

    def select(chat):
        if chat is first[1]:
            feed._publish('', feed.listing, {})
        return chat.title != 'Untitled'

    selected = hub.chats.where(select)
    assert list(selected) == original
    assert [key for key, _ in entries] == original[1:]
    assert [chat.key for chat in values] == original[1:]
    assert not selected


def test_snapshot_stays_consistent_if_a_chat_disappears_mid_draw():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    seen = []

    @gui
    def read(input_value):
        rows = Rows(input_value.chats, 1, ())
        key = rows.top.keys[0]
        if not seen:
            reply = {'conversations': [dict(id='new', title='New chat')]}
            worker = Thread(target=feed._publish, args=('', feed.listing, reply))
            worker.start()
            worker.join()
        seen.append((rows.top.keys.changed(), rows.top.item(key), input_value.status))

    first = hub.chats[0]
    host = Host(read, input_value=hub, width=800, height=450)
    try:
        host.frame()
        host.frame()
        assert seen == [(False, first, '5 of 5 chats'), (False, hub.chats['New chat'], '1 of 1 chats')]
    finally:
        host.close()


def test_inspector_wakes_and_settles():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    tree = Tree()
    tree.flipped = [('Chats',), ('Chats', 'local:glass')]
    host = Host(draw_any, input_value=hub, tree=tree, width=800, height=450)
    try:
        host.frame()
        chat = tree.rows.top.open[1].open[1].value
        feed.updated = True
        worker = Thread(target=feed.show)
        worker.start()
        worker.join()
        host.frame()
        assert tree.rows.top.open[1].open[0].value is chat
        host.frame()
        runs = host.cache.executor.runs
        for _ in range(30):
            host.frame()
        assert runs == host.cache.executor.runs
    finally:
        host.close()


def test_stream_only_reads_and_ignores_heartbeats(monkeypatch):
    feed = hub_live.Feed(10)
    topics = {feed.listing: ''}
    requests = []

    class Reply(io.BytesIO):
        status = 200

    class Connection:
        sock = None

        def connect(self):
            pass

        def request(self, method, url):
            requests.append((method, url))

        def getresponse(self):
            return Reply((f'{feed.listing}\t{{"tag":"abc","conversations":[]}}\n'
                          f'\t{{}}\n{feed.listing}\t{{"unchanged":true}}\n').encode())

        def close(self):
            pass

    monkeypatch.setattr(hub_live, '_connect', lambda config: Connection())
    with pytest.raises(ConnectionError):
        feed._stream(topics)
    [(method, url)] = requests
    assert method == 'GET' and urlsplit(url).path == '/api/live'
    assert json.loads(parse_qs(urlsplit(url).query)['topics'][0]) == topics
    assert feed.tags == {feed.listing: 'abc'} and feed.latest.version == 1
