"""`Hub` (model/hub_model.py) on the offline `Sample`, and `Remote` on a local stand-in that speaks
Hub's wire format: nothing here reaches a real Hub, and nothing waits on a timer (`Hub.wait`)."""
import json
import pickle
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from meltygui import Hub
from meltygui.model.hub_model import MISSED, HubError, Named, Remote
from meltygui.model.hub_sample import Sample


@pytest.fixture
def hub():
    made = Hub(Sample()).wait()
    yield made
    made.close()


def paths(hub, part='conversation'):
    return [path for path in hub.link.asked if part in path]


def test_the_graph_shares_its_objects(hub):
    chat = hub.chats[0]
    assert hub.state == '' and len(hub.chats) == 36 and hub.total == 36
    assert chat.project.chats[chat.key] is chat and chat.computer.chats[chat.id] is chat
    assert chat.computer.projects[chat.project.key] is chat.project
    assert hub.projects[chat.project.key] is chat.project and hub.computers[chat.computer.name] is chat.computer
    assert hub.running[0] is chat and chat.running and all(found.unread for found in hub.unread) and len(hub.unread) == 2


def test_chats_are_found_by_title_part_id_and_place(hub):
    chat = hub.chats['Hub chats as live Python objects']
    assert hub.chats['live python'] is chat and hub.chats[chat.id] is chat and hub.chats[chat.key] is chat and hub.chats[1] is chat
    assert hub.chats.get('no such chat') is None and 'live python' in hub.chats
    # A folder name on two computers says which.
    assert [str(key) for key in hub.projects._names() if 'meltygui' in str(key)] == ['meltygui on BFD', 'meltygui on Mac Mini']
    with pytest.raises(KeyError):
        hub.chats['no such chat']


def test_a_closed_chat_costs_its_row(hub):
    chat = hub.chats[1]
    assert (chat.title, chat.status, chat.model, chat.context) == ('Hub chats as live Python objects', 'completed, unread', 'opus', '29.1k of 367k')
    assert chat._count() == 9 and chat.messages._count() == 0 and [str(key) for key in hub.chats._names()][:1] == [hub.chats[0].title]
    assert not paths(hub)                # its row, its count and the list's keys asked Hub nothing
    chat.wait()
    assert chat.state == '' and len(chat.messages) == 4 and len(chat.work) == 5
    assert chat.messages[0].mine and chat.messages[-1].text == chat.reply and chat.reply.startswith('The cause is')
    assert chat.text.startswith('# Hub chats as live Python objects\n\nthermostat on BFD, opus medium\n\n## You, ')
    assert '\n- Ran 1 command: .venv/bin/pytest' in chat.text and '## Opus, ' in chat.text
    assert len(set(paths(hub))) == 2      # the newest part at once, then the whole on the stream


def test_a_refused_conversation_says_why(hub):
    chat = hub.chats['Owned by another profile'].wait()
    assert chat.state == 'Conversation unavailable for this account.' and not len(chat.messages)
    assert chat._names()[0] == 'state' and chat.text.endswith('(Conversation unavailable for this account.)\n')


def test_keys_survive_a_new_order_a_rename_and_a_restart(hub):
    chat, other = hub.chats[4], hub.chats[9]
    key, turn = chat.key, hub.turn
    names = hub.chats._names()
    hub.link.send(other.id, 'And now?')
    hub.wait(lambda: hub.chats[0] is other)
    assert hub.chats._names() is not names and hub.chats[5] is chat and chat.key is key and hub.turn > turn
    assert other.running and other in hub.running.members
    names = hub.chats._names()
    hub.link.rename(chat.id, 'Renamed')
    hub.wait(lambda: chat.title == 'Renamed')
    assert hub.chats._names() is names and str(key) == 'Renamed' and hub.chats['Renamed'] is chat
    kept = pickle.loads(pickle.dumps(('chats', key)))
    assert kept == ('chats', key) and hash(kept) == hash(('chats', key)) and repr(kept[1]) == repr(key) and str(kept[1]) == 'Renamed'
    assert Named(chat.id) == key and hub.chats[kept[1]] is chat


def test_a_conversation_follows_its_chat(hub):
    chat = hub.chats[2].wait()
    count, first = len(chat.messages), chat.messages[0]
    hub.link.send(chat.id, 'One more thing')
    hub.wait(lambda: len(chat.messages) == count + 1)
    assert chat.messages[-1].text == 'One more thing' and chat.messages[0] is first and chat.running
    hub.link.reply(chat.id, 'Done.')
    hub.wait(lambda: chat.reply == 'Done.')
    assert not chat.running and chat.unread and chat.text.rstrip().endswith('Done.')


def test_news_nobody_reads_lets_a_conversation_go(hub):
    chat = hub.chats[2].wait()
    assert chat.watched
    for at in range(MISSED + 1):        # the whole was one already
        hub.link.work(chat.id, description=f'step {at}')
        hub.wait(lambda: not chat.watched or chat.work._count() and chat.work._sync()[-1].description == f'step {at}')
    hub.wait(lambda: not chat.watched)
    assert not chat.watched and chat.path not in hub._topics()
    held = len(chat.work._sync())
    hub.link.work(chat.id, description='unseen')
    assert len(chat.work) == held        # read again: followed again, and its news arrives
    hub.wait(lambda: chat.work[-1].description == 'unseen')
    assert chat.watched and chat.work[-1].description == 'unseen'


class Dead:
    """A link whose Hub does not answer."""
    name = None

    def get(self, path, wait=15.):
        raise ConnectionError('refused')

    def stream(self, topics):
        raise ConnectionError('refused')


def test_the_list_is_kept_for_the_next_start(tmp_path):
    cache = tmp_path / 'hub' / 'sample.json'
    hub = Hub(Sample(), cache=cache).wait()
    hub.close()
    hub._thread.join(5)
    kept = json.loads(cache.read_text())
    assert len(kept['answer']['conversations']) == 36 and cache.stat().st_mode & 0o777 == 0o600
    later = Hub(Dead(), cache=cache).wait()
    try:
        assert later.state == 'Hub is unreachable: refused' and later._names()[0] == 'state'
        assert len(later.chats) == 36 and later.chats[0].title == 'Relative font changes at runtime'
    finally:
        later.close()


def test_no_hub_is_a_state_not_an_error():
    hub = Hub(Dead(), cache=False).wait()
    try:
        assert hub.state == 'Hub is unreachable: refused' and not len(hub.chats) and hub.chats.get(0) is None and hub.opened is None
        chat_less = [str(key) for key in hub._names()]
        assert chat_less == ['state', 'chats', 'running', 'unread', 'projects', 'computers']
    finally:
        hub.close()


def test_a_missing_certificate_and_a_closed_port_say_so(tmp_path, monkeypatch):
    from meltygui.model import hub_model
    import socket
    with socket.socket() as taken:           # a port nothing listens on: never Hub's own
        taken.bind(('127.0.0.1', 0))
        closed = taken.getsockname()[1]
    monkeypatch.setattr(hub_model, 'REMOTE', tmp_path)
    monkeypatch.setattr(hub_model, 'LOCAL', f'http://127.0.0.1:{closed}')
    hub = Hub(cache=False).wait()           # no remote setup: Hub's own computer is tried
    hub.close()
    assert hub.state.startswith(f'Hub is unreachable at 127.0.0.1:{closed}: ')
    (tmp_path / 'url').write_text(f'https://127.0.0.1:{closed}\n')
    hub = Hub(cache=False).wait()
    hub.close()
    assert hub.state.startswith(f'No Hub certificate in {tmp_path}')


@pytest.fixture
def served():
    """The sample behind HTTP as Hub serves it (chat-api.md, Live updates): every request is recorded."""
    sample = Sample()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.server.seen.append(('GET', self.path))
            if self.path.startswith('/api/live?'):
                from urllib.parse import parse_qs, urlsplit
                feed = sample.stream(json.loads(parse_qs(urlsplit(self.path).query)['topics'][0]))
                self.server.feeds.append(feed)
                self.send_response(200)
                self.end_headers()
                try:
                    self.wfile.write(b'\t' + json.dumps({'id': 'stream', 'beat': 10}).encode() + b'\n')
                    for path, data in feed:
                        self.wfile.write(path.encode() + b'\t' + json.dumps(data).encode() + b'\n')
                        self.wfile.flush()
                except OSError:
                    pass
                finally:
                    feed.close()
                return
            try:
                status, body = 200, sample.get(self.path)
            except HubError as problem:
                status, body = problem.status, {'error': str(problem)}
            body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.server.seen.append(('POST', self.path))
            self.send_error(405)

        def log_message(self, *found):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    server.seen, server.feeds, server.sample = [], [], sample
    threading.Thread(target=server.serve_forever, args=(.01,), daemon=True).start()
    yield server
    for feed in server.feeds:
        feed.close()
    server.shutdown()
    server.server_close()


def test_remote_reads_hub_with_get_alone(served):
    hub = Hub(Remote(f'http://127.0.0.1:{served.server_address[1]}'), cache=False).wait()
    try:
        assert hub.state == '' and len(hub.chats) == 36
        chat, other = hub.chats[1].wait(), hub.chats[6]
        assert len(chat.messages) == 4 and chat.reply.startswith('The cause is')
        served.sample.send(other.id, 'And now?')
        hub.wait(lambda: hub.chats[0] is other)
        assert hub.chats[0] is other and other.running
        refused = hub.chats['Owned by another profile'].wait()
        assert refused.state == 'Conversation unavailable for this account.'
        assert served.seen and {method for method, _ in served.seen} == {'GET'}
        assert all(path.startswith(('/api/live?', '/api/chat?', '/api/chat/conversation?')) for _, path in served.seen)
    finally:
        hub.close()
    assert not hasattr(Remote, 'post') and not hasattr(Remote, 'send')
