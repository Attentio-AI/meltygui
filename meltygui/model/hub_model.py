"""Hub: Hub's chats as live Python objects, read only.

    from meltygui import Hub
    hub = Hub()                                   # Hub's address and this device's certificate (REMOTE)
    draw_any(hub)                                 # chats, running, unread, projects, computers: a chat is read when opened
    chat = hub.chats['font']                      # a title, a part of one, an id, a position (0: the newest)
    chat.project.chats, chat.computer.projects    # one object per chat, project and computer, however it is reached
    chat.messages[-1].text, chat.reply            # the conversation: asked for when it is first read
    draw_editor(chat.source)                      # the same as one text, which follows the conversation
    hub.wait(lambda: not chat.running)            # a script waits; a view never does, it is run again

One graph of shared objects (`Hub`, `Group`, `Chat`, `Project`, `Computer`, `Entries`, `Message`,
`Activity`), each a `Part`: what `draw_collection` asks of a value (`keyed_as` at the end). A row's
key is a `Named`: it reads as the title and is the id, so a chat keeps its open branch, its scroll
and its saved state through a rename and a new order.

Reading is all it does: `Remote` has `get` and `stream` and nothing that writes, and the stream is
followed with GET alone (another set of topics is another GET /api/live, never the POST).
One thread (`Hub._follow`) holds one stream on Hub's list and on the conversations something reads;
it starts with the first read, and a view that read is run again when what it could draw changed
(`Readers`). Nothing is asked while nothing changes.

Cost: a closed chat is its row of the list. Opening it (`Chat._ask`) reads the newest part at once
(`tail`) and follows the whole; a conversation whose news nobody read `MISSED` times is let go
until it is read again. The list as last answered is kept in `Hub.cache` for the next start.

`hub.opened` is the chat whose row was last pressed open in a view: the model tells a press from
the view reading its rows again by the order `draw_collection` asks in (`Chat._keys`, `Keys.changed`).
Two collections drawing one hub in the same frame can blur it.

Levers: `LIMIT` (rows asked for), `WATCH` (conversations followed at once), `MISSED`, `KEEP`,
`RETRY`, `PARTS` and `ROWS` (what a hub and a chat draw), `status`, `Chat.text` (the transcript).
Not here: sending and marks (on purpose), streamed typing (`events=1`), older pages of a truncated
transcript (`before=`), tool output, images.
"""
import http.client
import json
import os
import socket
import ssl
import threading
import time
import zlib
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from urllib.parse import quote, urlencode, urlsplit

from meltygui.core.rendering.gui_readers import Readers
from meltygui.core.rendering.keyed import LiveKeys, keyed_as

REMOTE = Path.home() / '.config' / 'thermostat-remote'   # Hub's remote setup: url, certificate
LOCAL = 'http://127.0.0.1:8765'     # Hub on its own computer, where there is no remote setup
LIMIT = 40                          # rows of the list asked for, besides every active chat
WATCH = 16                          # conversations followed at once (Hub takes 24 topics a stream)
MISSED = 2                          # news of a conversation nobody read before it is let go
KEEP = 10.                          # seconds between two writes of the list kept for the next start
RETRY = (2., 30.)                   # seconds before Hub is asked again when it does not answer: first, most
PARTS = ('chats', 'running', 'unread', 'projects', 'computers')     # what a hub draws
ROWS = ('title', 'status', 'asked', 'model', 'project', 'computer', 'context', 'messages', 'work')   # what a chat draws


class HubError(Exception):
    """What Hub answered instead: its text is meant for a person."""

    def __init__(self, text, status=400):
        super().__init__(text)
        self.status = status


class Remote:
    """Hub by its address and this device's certificate. It reads: `get` and `stream` are GET."""

    def __init__(self, url=None):
        if url is None:
            file = REMOTE / 'url'
            url = file.read_text().strip() if file.exists() else LOCAL
        self.url = urlsplit(url)
        self.context = None
        if self.url.scheme == 'https':
            self.context = ssl.create_default_context(cafile=str(REMOTE / 'ca.crt'))
            self.context.load_cert_chain(str(REMOTE / 'device.pem'), str(REMOTE / 'device-key.pem'))
        self.name = f'{self.url.hostname}-{self.url.port or (443 if self.context else 80)}'

    def connect(self, wait):
        if self.context:
            return http.client.HTTPSConnection(self.url.hostname, self.url.port or 443, context=self.context, timeout=wait)
        return http.client.HTTPConnection(self.url.hostname, self.url.port or 80, timeout=wait)

    def get(self, path, wait=15.):
        """The answer of GET `path`, or HubError with what Hub said."""
        link = self.connect(wait)
        try:
            link.request('GET', path)
            reply = link.getresponse()
            return answered(reply.status, reply.read())
        finally:
            link.close()

    def stream(self, topics):
        """GET /api/live on {path: the tag held}: iterate it for (path, answer); `close` ends it from any thread."""
        return Stream(self, topics)


def answered(status, body):
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if status != 200 or not isinstance(data, dict):
        raise HubError(data.get('error') if isinstance(data, dict) and data.get('error') else f'Hub answered {status}', status)
    return data


class Stream:
    def __init__(self, remote, topics):
        self.link, self.reply = remote.connect(30.), None
        self.link.connect()
        self.sock = self.link.sock          # http.client lets go of it once the reply streams
        try:
            self.link.request('GET', '/api/live?' + urlencode({'topics': json.dumps(topics)}))
            self.reply = self.link.getresponse()
            if self.reply.status != 200:
                answered(self.reply.status, self.reply.read())
        except BaseException:
            self.close()
            raise

    def __iter__(self):
        while True:
            line = self.reply.readline()
            if not line:
                raise ConnectionError('the stream ended')
            path, _, body = line.partition(b'\t')
            data = json.loads(body)
            if path:
                yield path.decode(), data
            elif 'beat' in data:            # silent for two beats: Hub is gone
                self.sock.settimeout(2 * data['beat'] + 2)

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        for part in (self.reply, self.link):
            if part is not None:
                try:
                    part.close()
                except OSError:
                    pass


class Named(str):
    """A row's key: it reads as the name and is the id. The same key through a rename and a new
    order, in this run and the next: a saved open branch is found by it. A str, the id, because a
    view's saved state keeps strings (core/conversion/load_save_v2.py); its hash is the same in every run."""
    __slots__ = ('id', 'name', 'mark')

    def __new__(cls, id, name=''):
        made = str.__new__(cls, id)
        made.id, made.name, made.mark = id, name, zlib.crc32(id.encode())
        return made

    def __str__(self):
        return self.name or self.id

    def __repr__(self):
        return f'<{self.id}>'

    def __hash__(self):
        return self.mark

    def __reduce__(self):
        return Named, (self.id, self.name)


class Keys(list, LiveKeys):
    """A part's keys as a view read them, and whether the part has others now."""

    def __init__(self, part):
        self.part, self.names, self.seen = part, part._names(), part.hub.turn
        super().__init__(self.names)

    def updated(self):
        hub = self.part.hub
        hub._note()
        hub._grown = None
        return self.seen != hub.turn

    def changed(self):
        part = self.part
        hub = part.hub
        self.seen = hub.turn
        part._read()
        changed = part._names() is not self.names
        hub._grown = part if changed else None      # its rows are read again next: `Chat._keys`
        return changed


class Part:
    """What a collection view asks of every object of the graph. `_names`: its keys now, the same
    list while they are the same. `_item`: what a key draws. `_count`: cheap, it asks Hub nothing.
    `_keys`: a view opens it. `_read`: a view that has it open runs."""
    hub = None

    def _names(self):
        raise NotImplementedError

    def _item(self, key):
        return getattr(self, key)

    def _count(self):
        return len(self._names())

    def _keys(self):
        self.hub._grown = self
        self._read()
        return Keys(self)

    def _read(self):
        self.hub._note()


def when(at):
    """A time as a row shows it, local: epoch seconds, or a transcript's ISO text."""
    if not at:
        return ''
    if isinstance(at, str):
        try:
            at = datetime.fromisoformat(at.replace('Z', '+00:00')).timestamp()
        except ValueError:
            return at
    local = time.localtime(at)
    return f'{time.strftime("%b", local)} {local.tm_mday} {time.strftime("%H:%M", local)}'


def size(count):
    """Tokens as Hub's header counts them: 55844 is 55.8k."""
    for unit, word in ((1e6, 'M'), (1e3, 'k')):
        if count >= unit:
            return f'{count / unit:.3g}{word}'
    return str(count)


def status(row, starred=False, unread=False):
    """A chat's state in a line: its turn, what waits behind it, its marks."""
    turn, parts = row.get('turn_status') or '', []
    if turn in ('starting', 'running'):
        parts.append(f"running, {row['turn_phase']}" if row.get('turn_phase') else turn)
    elif turn == 'failed' and row.get('turn_error'):
        parts.append(f"failed, {row['turn_error']}")
    elif turn:
        parts.append(turn)
    queued = len(row.get('queued_messages') or ())
    parts += [f'{queued} queued'] * bool(queued) + ['agents working'] * bool(row.get('agents_working'))
    parts += ['task running'] * bool(row.get('tasks_waiting')) + ['unread'] * unread + ['starred'] * starred
    return ', '.join(parts)


def word(model):
    """A model's short name: what follows the last `/` and precedes `:`."""
    return (model or '').rsplit('/', 1)[-1].split(':')[0]


class Message(Part):
    """What the person or the model said. `raw` is Hub's own (chat-api.md, Messages)."""
    FIELDS = ['role', 'when', 'text']

    def __init__(self, chat, id):
        self.chat, self.hub, self.key, self.raw = chat, chat.hub, Named(id), {}

    role = property(lambda self: self.raw.get('role') or '')
    text = property(lambda self: self.raw.get('text') or '')
    when = property(lambda self: when(self.raw.get('timestamp')))
    images = property(lambda self: [image.get('token') for image in self.raw.get('images') or ()])
    mine = property(lambda self: self.raw.get('role') == 'user')

    def _label(self):
        who = 'you' if self.mine else self.raw.get('by') or word(self.chat.model) or 'reply'
        return f'{who} {self.when}'

    def _shown(self):
        return self.text

    def _names(self):
        return self.FIELDS

    def __repr__(self):
        return f'Message({self._label()!r})'


class Activity(Part):
    """Something the model did: a command, a read, an edit, a tool (chat-api.md, Activities)."""
    FIELDS = ['kind', 'label', 'description', 'status', 'when']

    def __init__(self, chat, id):
        self.chat, self.hub, self.key, self.raw = chat, chat.hub, Named(id), {}

    kind = property(lambda self: self.raw.get('kind') or '')
    label = property(lambda self: self.raw.get('label') or self.raw.get('kind') or '')
    description = property(lambda self: self.raw.get('description') or '')
    status = property(lambda self: self.raw.get('status') or '')
    when = property(lambda self: when(self.raw.get('timestamp')))

    @property
    def changes(self):
        """The files it edited, each a `Change` (model/hub_thread.py): `changes[0].after.source` is code."""
        return [change for change in self.chat.thread.changes if change.activity == self.key.id]

    def _label(self):
        return self.label

    def _shown(self):
        return self.description or self.status

    def _names(self):
        return self.FIELDS

    def __repr__(self):
        return f'Activity({self.label!r})'


class Entries(Part):
    """A conversation's messages, or what the model did (`work`), oldest first. A sequence of
    `Message`s or `Activity`s by position; a view draws each as its text. Reading it asks for the
    conversation: it is empty until that is here."""

    def __init__(self, chat, field, kind):
        self.chat, self.hub, self.field, self.kind = chat, chat.hub, field, kind
        self.items, self.named, self.found, self.version = [], [], {}, -1

    def _sync(self):
        chat = self.chat
        version = chat.version
        if self.version != version:
            found, items = {}, []
            for raw in (chat.body or {}).get(self.field) or ():
                id = str(raw.get('id') or f"{raw.get('timestamp')}/{raw.get('order')}")
                while id in found:
                    id += "'"
                item = self.found.get(id) or self.kind(chat, id)
                item.raw = raw
                item.key.name = item._label()
                found[id] = item
                items.append(item)
            named = [item.key for item in items]
            self.items, self.found, self.version = items, found, version
            if named != self.named:
                self.named = named
        return self.items

    def _names(self):
        self._sync()
        return self.named

    def _item(self, key):
        self._sync()
        return self.found[key.id]._shown()

    def _count(self):
        return len(self._sync())

    def _read(self):
        self.chat._ask()

    def __len__(self):
        self.chat._ask()
        return len(self._sync())

    def __iter__(self):
        self.chat._ask()
        return iter(self._sync())

    def __getitem__(self, at):
        self.chat._ask()
        items = self._sync()
        if at.__class__ in (int, slice):
            return items[at]
        return self.found[at.id if at.__class__ is Named else at]

    def __repr__(self):
        return f'<{len(self.items)} {self.field}>'


class Chat(Part):
    """One conversation: its row of Hub's list, and the conversation itself once something reads it.

        title, status, running, starred, unread, asked (text), at (epoch), model, effort, backend, context
        project, computer       the shared `Project` and `Computer`
        row                     Hub's row as it is (chat-api.md, A row)
        messages, work          `Entries`: the conversation, asked for by the first read
        reply                   the last thing the model said
        text, source            the transcript as markdown, and as a `Source` for `draw_editor`
        thread                  the same in reading order, each code change as `Source`s (model/hub_thread.py)
        state                   '' when the conversation is here, 'loading', or why it is not
    """

    def __init__(self, hub, id, source, name):
        self.hub, self.id, self.key = hub, id, Named(id)
        self.path = f'/api/chat/conversation?source={quote(source)}&id={quote(name)}&context=ref'
        self.readers = Readers()
        self._row, self._drawn = {}, None
        self.starred = self.unread = self.listed = False
        self.project = self.computer = None
        self.body, self.state, self.version = None, '', 0
        self.watched, self.missed = False, 0
        self.messages, self.work = Entries(self, 'messages', Message), Entries(self, 'activities', Activity)
        self._fields = list(ROWS), ['state', *ROWS]
        self._text, self._source, self._thread = (None, ''), None, None

    def _set(self, row, starred, unread, project, computer):
        self._row, self.starred, self.unread, self.project, self.computer = row, starred, unread, project, computer
        self.key.name = row.get('title') or 'New chat'
        self._drawn = self.id, self.key.name, status(row, starred, unread), row.get('last_user_message_at'), row.get('model'), row.get('effort'), self.context

    @property
    def row(self):
        self.hub._note()
        return MappingProxyType(self._row)

    title = property(lambda self: self.row.get('title') or 'New chat')
    model = property(lambda self: self.row.get('model') or '')
    effort = property(lambda self: self.row.get('effort') or '')
    backend = property(lambda self: self.row.get('backend') or '')
    status = property(lambda self: status(self.row, self.starred, self.unread))
    running = property(lambda self: self.row.get('turn_status') in ('starting', 'running'))
    at = property(lambda self: self.row.get('last_user_message_at') or self.row.get('created_at') or 0.)
    asked = property(lambda self: when(self.at))

    @property
    def context(self):
        usage = (self.body or {}).get('token_usage') or self._row.get('token_usage') or {}
        if not usage.get('used'):
            return ''
        return f"{size(usage['used'])} of {size(usage['limit'])}" if usage.get('limit') else size(usage['used'])

    @property
    def reply(self):
        for message in reversed(self.messages[:]):
            if not message.mine:
                return message.text
        return ''

    @property
    def text(self):
        """The conversation as markdown: who said what and when, what the model did between as one line each."""
        self._ask()
        stamp = self.version, self.state, self._drawn
        if self._text[0] != stamp:
            parts = [f'# {self.title}', ' '.join(filter(None, (self.project.name, 'on', self.computer.name + ',', word(self.model), self.effort)))]
            said = [(entry.raw.get('timestamp') or '', entry.raw.get('order') or 0, entry) for entry in (*self.messages._sync(), *self.work._sync())]
            steps = []
            for _, _, entry in sorted(said, key=lambda found: found[:2]):
                if entry.__class__ is Activity:
                    steps.append(f'- {entry.label}' + (f': {entry.description.splitlines()[0][:160]}' if entry.description else ''))
                    continue
                parts += ['\n'.join(steps)] * bool(steps) + [f"## {'You' if entry.mine else word(self.model).capitalize() or 'Reply'}, {entry.when}", entry.text.strip()]
                steps = []
            parts += ['\n'.join(steps)] * bool(steps) + [f'({self.state})'] * bool(self.state)
            self._text = stamp, '\n\n'.join(parts) + '\n'
        return self._text[1]

    @property
    def source(self):
        """The transcript as a `Source`: the same one for every caller, spliced where the conversation moved on (render thread)."""
        text = self.text
        if self._source is None:
            from meltygui.model.source_model import Source
            self._source = self._text[0], Source(text, f"{self.title.replace('/', ' ')[:80]}.md")
        elif self._source[0] != self._text[0]:
            self._source[1].put(text)
            self._source = self._text[0], self._source[1]
        return self._source[1]

    @property
    def thread(self):
        """The conversation as it is read, each code change as `Source`s where it happened (model/hub_thread.py)."""
        if self._thread is None:
            from meltygui.model.hub_thread import Thread
            self._thread = Thread(self)
        return self._thread

    def wait(self, timeout=15.):
        """A script waits until the whole conversation is here, or Hub said why not. Returns the chat."""
        self.hub.wait(lambda: self._ask() or not self.state.startswith('loading') and bool(self.state or self.body is not None), timeout)
        return self

    def _ask(self):
        """Something reads the conversation: it is followed from here on, and that reader is run again with its news."""
        self.readers.note()
        self.missed = 0
        if not self.watched:
            self.hub._watch(self)

    _read = _ask

    def _keys(self):
        """A view opens the chat. After a view looked for changes and found none it is a press on its
        row (`Hub.opened`); after it found some, or under a part it just read, the view reads its rows again."""
        hub = self.hub
        if hub._grown is None and hub._opened is not self:
            hub._opened = self
            if hub._openers.found:
                hub._openers.wake()
        self._ask()
        return Keys(self)

    def _take(self, data):
        """An answer for the conversation (under the hub's lock). Returns whether what it draws changed."""
        was = self.state
        if 'error' in data:
            self.state = str(data['error'])
        elif data.get('unchanged'):
            self.state = '' if self.body is not None and not self.body.get('partial') else self.state
        elif self.body is not None and (data.get('loading') or data.get('partial') and not self.body.get('partial')):
            return False                    # still being fetched, or the newest part after the whole: what is held says more
        else:
            data.pop('tag', None)
            self.body = data
            self.version += 1
            self.state = 'loading' if data.get('loading') else 'loading earlier messages' if data.get('partial') else ''
            self.missed += 1
            return True
        return self.state != was

    def _names(self):
        return self._fields[bool(self.state)]

    def _item(self, key):
        if key in ('project', 'computer'):
            return getattr(self, key).name
        return getattr(self, key)

    def _count(self):
        return len(ROWS) + bool(self.state)

    def __str__(self):
        return self.key.name

    def __repr__(self):
        return f'Chat({self.key.name!r})'


class Group(Part):
    """Chats, projects or computers in Hub's order. Iterated and sliced as a list; `group[what]`
    takes a position, a key, an id, a name, or a part of a name (the first that has it)."""

    def __init__(self, hub):
        self.hub, self.members, self.named, self.found = hub, [], [], {}

    def _set(self, members):
        if members != self.members:
            self.members, self.found, self.named = members, {member.id: member for member in members}, [member.key for member in members]

    def _names(self):
        return self.named

    def _item(self, key):
        return self.found[key.id if key.__class__ is Named else key]

    def _count(self):
        return len(self.members)

    def __len__(self):
        self.hub._note()
        return len(self.members)

    def __iter__(self):
        self.hub._note()
        return iter(self.members)

    def __getitem__(self, what):
        self.hub._note()
        if what.__class__ in (int, slice):
            return self.members[what]
        if what.__class__ is Named:
            what = what.id
        found = self.found.get(what)
        if found is None and what.__class__ is str:
            part = what.casefold()
            found = (next((member for member in self.members if member.key.name == what), None)
                     or next((member for member in self.members if part in member.key.name.casefold()), None))
        if found is None:
            raise KeyError(what)
        return found

    def get(self, what, default=None):
        try:
            return self[what]
        except (KeyError, IndexError):
            return default

    def __contains__(self, what):
        return self.get(what) is not None

    def __repr__(self):
        return f'<{len(self.members)} of Hub: {", ".join(str(key) for key in self.named[:3])}{", ..." * (len(self.named) > 3)}>'


class Project(Part):
    """A folder chats run in, on one computer. Drawn as its `chats`. `name`, `root`, `computer`, `tint`, `background`."""

    def __init__(self, hub, id, computer, root):
        self.hub, self.id, self.key, self.computer, self.root = hub, id, Named(id), computer, root
        self.name, self.tint, self.background, self.chats = '', None, None, Group(hub)

    def _names(self):
        return self.chats.named

    def _item(self, key):
        return self.chats._item(key)

    def __repr__(self):
        return f'Project({self.name!r})'


class Computer(Part):
    """A computer Hub runs chats on. Drawn as its `projects`. `name`, `kind`, `icon`, `error`, `entry` (Hub's own), `chats`."""

    def __init__(self, hub, id):
        self.hub, self.id, self.key, self.entry = hub, id, Named(id), {}
        self.name, self.projects, self.chats = id, Group(hub), Group(hub)

    kind = property(lambda self: self.entry.get('kind') or '')
    icon = property(lambda self: self.entry.get('icon') or '')
    error = property(lambda self: self.entry.get('error') or '')

    def _names(self):
        return self.projects.named

    def _item(self, key):
        return self.projects._item(key)

    def __repr__(self):
        return f'Computer({self.name!r})'


class Hub(Part):
    """Hub's chats, live. `chats` (newest first), `running`, `unread`, `projects`, `computers`:
    `Group`s of the shared objects. `state`: '' while Hub answers, 'connecting', or why it does
    not. `opened`: the chat a view's user last pressed open. `user`, `total`.

    `link` is what answers: a `Remote` (the default: made by the thread, from REMOTE), or anything
    with its `get` and `stream` (model/hub_sample.py). `cache`: the file the list is kept in for
    the next start; None is the link's own under the cache folder, False none."""

    def __init__(self, link=None, limit=LIMIT, cache=None):
        self.hub, self.link, self.limit, self.cache = self, link, limit, cache
        self.readers = Readers()
        self.chats, self.projects, self.computers = Group(self), Group(self), Group(self)
        self.running, self.unread = Group(self), Group(self)      # the chats a turn runs in; those with a reply not read
        self.state, self.user, self.total = 'connecting', '', 0
        self.turn = 0                       # rises whenever something a view could draw changed
        self._fields = list(PARTS), ['state', *PARTS]
        self._chats, self._projects, self._computers, self._paths = {}, {}, {}, {}
        self._held, self._watched, self._drawn = {}, [], None      # path -> tag; the chats followed, oldest first
        self._lock = threading.Condition()
        self._wake = threading.Event()      # the topics changed, or it is time to ask again
        self._stream = self._thread = None
        self._answered = self._closed = False
        self._opened, self._openers, self._grown = None, Readers(), None      # `opened`, who reads it, the part a view reads again
        self._saved, self._fresh = 0., None

    # --- reading ---------------------------------------------------------
    def _note(self):
        """The running view reads the list: it runs again when the list changes. The first read starts the thread."""
        self.readers.note()
        if self._thread is None and not self._closed:
            self._thread = threading.Thread(target=self._follow, daemon=True, name='hub')
            self._thread.start()

    @property
    def opened(self):
        """The chat whose row a view last opened by a press, None before one. A reader runs again at the next."""
        self._openers.note()
        return self._opened

    def wait(self, until=None, timeout=15.):
        """A script waits: for Hub's first answer (or its reason for none), or until `until()` holds. Returns the hub."""
        self._note()
        with self._lock:
            self._lock.wait_for(until or (lambda: self._answered), timeout)
        return self

    def close(self):
        """Stop following Hub. What was read stays."""
        self._closed = True
        self._kick()

    def _names(self):
        return self._fields[bool(self.state)]

    def _item(self, key):
        return getattr(self, key)

    def __repr__(self):
        return f'Hub({self.state or f"{len(self.chats.members)} chats"})'

    # --- following -------------------------------------------------------
    def _path(self):
        return f'/api/chat?limit={int(self.limit)}&active=1'

    def _topics(self):
        return (self._path(), *(chat.path for chat in self._watched))

    def _watch(self, chat):
        with self._lock:
            if chat.watched:
                return
            chat.watched = True
            self._watched.append(chat)
            self._paths[chat.path] = chat
            if len(self._watched) > WATCH:
                self._watched.pop(0).watched = False
            if chat.body is None:
                chat.state = 'loading'
                threading.Thread(target=self._first, args=(chat,), daemon=True, name='hub tail').start()
        self._kick()

    def _first(self, chat):
        """The newest part of a conversation at once, from Hub's saved copy: the stream brings the whole."""
        try:
            data = self._reach().get(chat.path + '&tail=1')
        except Exception:                   # the stream says why
            return
        self._apply(chat, data)

    def _kick(self):
        """The topics changed: the thread opens the stream now wanted."""
        self._wake.set()
        stream = self._stream
        if stream is not None:
            stream.close()

    def _reach(self):
        with self._lock:
            if self.link is None:
                self.link = Remote()
            return self.link

    def _follow(self):
        pause = RETRY[0]
        try:
            link = self._reach()
        except (OSError, ssl.SSLError):
            self._say(f'No Hub certificate in {REMOTE}: Hub, Settings, Remote, "Setup script (Linux)"')
            return
        if self.cache is None:
            name = getattr(link, 'name', None)
            if name:
                from meltygui.core.runtime.paths import cache_root
                self.cache = cache_root() / 'hub' / f'{name}.json'
        self._load()
        while not self._closed:
            topics = self._topics()
            self._wake.clear()
            try:
                stream = self._stream = link.stream({path: self._held.get(path, '') for path in topics})
                try:
                    if self._topics() == topics and not self._closed:
                        for path, data in stream:
                            self._take(path, data)
                            pause = RETRY[0]
                            if self._topics() != topics or self._closed:
                                break
                        else:
                            raise ConnectionError('the stream ended')
                finally:
                    self._stream = None
                    stream.close()
            except Exception as problem:    # anything: the graph outlives what Hub sends
                if self._topics() == topics and not self._closed:
                    where = f' at {link.url.netloc}' if hasattr(link, 'url') else ''
                    self._say(f'Hub is unreachable{where}: {problem}' if str(problem) else f'Hub is unreachable{where}')
                    self._wake.wait(pause)
                    pause = min(pause * 2, RETRY[1])
        self._store(True)

    def _say(self, state):
        with self._lock:
            changed = state != self.state
            self.state, self._answered = state, True
            self.turn += changed
            self._lock.notify_all()
        if changed and self.readers.found:
            self.readers.wake()

    def _take(self, path, data):
        if path != self._path():
            chat = self._paths.get(path)
            if chat is not None:
                if 'tag' in data:
                    self._held[path] = data['tag']
                self._apply(chat, data)
            return
        if 'error' in data:
            return self._say(str(data['error']))
        with self._lock:
            changed = False
            if 'tag' in data:
                self._held[path] = data.pop('tag')
                for computer in data.get('computers') or ():
                    computer.pop('local_models', None)      # most of an answer, and read nowhere here
                self._fresh = data
                changed = self._list(data)
            self.turn += changed
        self._say('')
        if changed and self.readers.found:
            self.readers.wake()
        self._store()

    def _apply(self, chat, data):
        with self._lock:
            changed = chat._take(data)
            self.turn += changed
            dropped = chat.watched and chat.missed > MISSED
            if dropped:                     # nobody read its news: it is asked for again when someone does
                chat.watched, chat.missed = False, 0
                self._watched.remove(chat)
            self._lock.notify_all()
        if changed and chat.readers.found:
            chat.readers.wake()
        if dropped:
            self._kick()

    def _list(self, answer):
        """Hub's list into the graph (under the lock). Returns whether what it draws changed."""
        stars, reads = set(answer.get('stars') or ()), answer.get('reads') or {}
        computers, projects, chats, inside, on = {}, {}, [], {}, {}
        for entry in answer.get('computers') or ():
            id = entry.get('id') or 'local'
            computer = computers[id] = self._computers.get(id) or self._computers.setdefault(id, Computer(self, id))
            computer.entry, computer.name = entry, entry.get('name') or id
        for row in answer.get('conversations') or ():
            source, name = row.get('source_id') or 'local', str(row.get('id'))
            id = f'{source}:{name}'
            chat = self._chats.get(id) or self._chats.setdefault(id, Chat(self, id, source, name))
            computer = computers.get(source)
            if computer is None:
                computer = computers[source] = self._computers.get(source) or self._computers.setdefault(source, Computer(self, source))
                computer.name = row.get('computer') or source
            root = row.get('project_root') or row.get('project') or ''
            place = f'{source}:{root}'
            project = projects.get(place)
            if project is None:
                project = projects[place] = self._projects.get(place) or self._projects.setdefault(place, Project(self, place, computer, root))
                project.name, project.tint, project.background = row.get('project') or os.path.basename(root), row.get('tint'), row.get('background')
                inside[place] = []
            unread = row.get('turn_status') == 'completed' and id in reads and reads[id] != row.get('completed_turn')
            chat._set(row, id in stars, unread, project, computer)
            inside[place].append(chat)
            on.setdefault(source, []).append(chat)
            chats.append(chat)
        names = [project.name for project in projects.values()]
        for place, project in projects.items():     # a folder name on two computers says which
            project.key.name = project.name if names.count(project.name) == 1 else f'{project.name} on {project.computer.name}'
            project.chats._set(inside[place])
        for id, computer in computers.items():
            computer.key.name = computer.name
            computer.projects._set([project for project in projects.values() if project.computer is computer])
            computer.chats._set(on.get(id, []))
        listed = set(chats)
        for chat in self.chats.members:
            chat.listed = chat in listed
        for chat in chats:
            chat.listed = True
        self.chats._set(chats)
        self.running._set([chat for chat in chats if chat._row.get('turn_status') in ('starting', 'running')])
        self.unread._set([chat for chat in chats if chat.unread])
        self.projects._set(list(projects.values()))
        self.computers._set(list(computers.values()))
        self.user, self.total = answer.get('user') or '', answer.get('total') or len(chats)
        drawn = [chat._drawn for chat in chats], [project.key.name for project in projects.values()], [computer.name for computer in computers.values()]
        if drawn == self._drawn:
            return False
        self._drawn = drawn
        return True

    # --- the list kept for the next start ---------------------------------
    def _load(self):
        if not self.cache:
            return
        try:
            kept = json.loads(Path(self.cache).read_text())
            if kept['path'] != self._path():
                return
            with self._lock:
                self._list(kept['answer'])
                self._held[kept['path']] = kept['tag']
                self.turn += 1
                self._lock.notify_all()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):      # no file, or one changed by hand: no list kept
            return
        if self.readers.found:
            self.readers.wake()

    def _store(self, now=False):
        path = self._path()
        if not self.cache or self._fresh is None or path not in self._held or not now and time.monotonic() - self._saved < KEEP:
            return
        answer, self._fresh, self._saved = self._fresh, None, time.monotonic()
        try:
            file = Path(self.cache)
            file.parent.mkdir(parents=True, exist_ok=True)
            draft = file.with_suffix(f'.{os.getpid()}.tmp')
            draft.write_text(json.dumps({'path': path, 'tag': self._held[path], 'answer':
                                         {name: answer.get(name) for name in ('conversations', 'computers', 'stars', 'reads', 'user', 'total')}}))
            os.chmod(draft, 0o600)
            os.replace(draft, file)
        except OSError:
            pass


keyed_as(Part, keys=lambda part: part._keys(), get=lambda part, key: part._item(key), count=lambda part: part._count())
