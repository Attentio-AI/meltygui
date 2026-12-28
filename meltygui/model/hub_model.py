"""Read Hub in Python or pass the same objects to draw_any.

    hub = Hub()
    active = hub.chats.where(lambda c: c.working)
    by_model = active.group_by('model')
    chat = hub.wait().computers['local'].projects['meltygui'].chats[0].wait()
    for message in chat.messages:
        print(message.role, message.text)
    for entry in chat.timeline:                   # prose and code changes, in the order they happened
        ...                                       # a Message, or an Edit (model/hub_edits.py)
    draw_editor(chat.edits.find('gain')[0].after) # a change as a live Source
    chat.edits.group_by('path')                   # a file's history through the conversation
    draw_editor(chat.source, editable=False)      # the conversation as one text that follows it

Indexes load asynchronously. Reading messages or expanding a chat subscribes to it.
Reading is all it does: the feed (model/hub_live.py) sends GET alone.
"""
from collections import Counter
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from hashlib import blake2b
from types import MappingProxyType
from urllib.parse import urlencode
import weakref

from meltygui.core.rendering.keyed import LiveKeys, keyed_as
from meltygui.model.hub_edits import Edit, Edits
from meltygui.model.hub_live import Feed


def local_time(timestamp):
    if not timestamp:
        return ''
    try:
        return datetime.fromisoformat(timestamp).astimezone().strftime('%H:%M')
    except ValueError:
        return timestamp[11:16]

class _Label(str):
    """A stable key. Only str(key), used for drawing, sees the current label."""
    def __new__(cls, key, title):
        value = super().__new__(cls, key)
        value.title = title
        return value

    def __str__(self):
        return self.title

    def __reduce__(self):
        return str, (self[:],)


class _Keys(list, LiveKeys):
    def __init__(self, branch):
        self.feed = branch._feed
        self.version = self.feed.read().version
        if isinstance(branch, Chat):
            self.feed.watch(branch._path)
        super().__init__(branch._items())

    def changed(self):
        return self.version != self.feed.read().version

    updated = changed


class _Branch:
    def _get(self, key):
        return self._items()[key]


keyed_as(_Branch, keys=_Keys, get=lambda branch, key: branch._get(key),
         count=lambda branch: len(branch._items()))


@dataclass(frozen=True)
class Message:
    role: str
    text: str
    timestamp: str
    phase: str
    order: int = 0
    turn_id: str = ''
    by: str = ''

    @property
    def who(self):
        if self.role == 'user':
            return 'You'
        if self.by == 'worker':
            return 'Agent'
        return 'Progress' if self.phase == 'commentary' else 'Assistant'


@dataclass(frozen=True)
class Work:
    """Something the model did: a command, a read, an edit, a tool (chat-api.md, Activities)."""
    kind: str
    label: str
    description: str
    status: str
    timestamp: str
    order: int = 0
    turn_id: str = ''
    edits: Edits = Edits()


@dataclass(frozen=True)
class Turn:
    id: str
    messages: tuple
    work: tuple
    edits: Edits


class _EditRows(_Branch):
    """A chat's edits as inspector rows: each opens as the keys and values of its code."""
    def __init__(self, feed, edits):
        self._feed = feed
        self._rows = {_Label(edit.id, edit.label): edit for edit in edits}

    def _items(self):
        return self._rows

    def _get(self, key):
        return self._rows[key].after


def _changes(activity):
    """The files an activity changed: an edit's own, and those of a command's parts (a patch run in a shell)."""
    files = list(activity.get('files') or ()) if activity.get('kind') == 'edit' else []
    for part in activity.get('command_parts') or ():
        if isinstance(part, dict):
            files.extend(part.get('files') or ())
    return [file for file in files if isinstance(file, dict) and (file.get('diff') or file.get('rows'))]


def _transcript(answer, previous=None):
    """Parse on the stream thread. Reuse unchanged edits so their local Sources survive replies."""
    messages = tuple(Message(m.get('role', ''), m.get('text') or '', m.get('timestamp') or '',
                             m.get('phase', ''), m.get('order') or 0, m.get('turn_id') or m.get('edit_turn_id') or '',
                             m.get('by') or '') for m in answer.get('messages') or ())
    held = {edit.id: edit for edit in (previous or {}).get('edits', ())}
    work = []
    for activity in answer.get('activities') or ():
        files = []
        when, order = activity.get('timestamp') or '', activity.get('order') or 0
        key = activity.get('id') or f'{when}/{order}'
        for at, file in enumerate(_changes(activity)):
            # Hub can replace a reconstructed excerpt with recorded rows for the same activity.
            content = (file.get('path'), file.get('kind'), file.get('rows') or file.get('diff'))
            stamp = blake2b(repr(content).encode(), digest_size=12).hexdigest()
            identity = f"{answer.get('id', '')}/{key}/{at}/{stamp}"
            files.append(held.get(identity) or Edit(identity, activity, file))
        kind = activity.get('kind') or ''
        work.append(Work(kind, activity.get('label') or kind, activity.get('description') or '',
                         activity.get('status') or '', when, order, activity.get('turn_id') or '', Edits(files)))

    turns, timeline = {}, []
    current = ''
    for entry in sorted((*messages, *work), key=lambda e: (e.timestamp, e.order)):
        if isinstance(entry, Message) and entry.role == 'user':
            current = entry.turn_id or f'{entry.timestamp}/{entry.order}'
        group = turns.setdefault(entry.turn_id or current, ([], []))
        if isinstance(entry, Message):
            group[0].append(entry)
            timeline.append(entry)
        else:
            group[1].append(entry)
            timeline.extend(entry.edits)
    edits = Edits(entry for entry in timeline if isinstance(entry, Edit))
    turns = tuple(Turn(key, tuple(said), tuple(done), Edits(e for a in done for e in a.edits))
                  for key, (said, done) in turns.items())
    return dict(messages=messages, work=tuple(work), edits=edits, files=edits.group_by('path'), turns=turns,
                timeline=tuple(timeline), truncated=bool(answer.get('truncated')), loading=bool(answer.get('loading')))


class Chat(_Branch):
    def __init__(self, hub, key, row):
        self._hub, self._feed, self.key = hub, hub._feed, key
        self._path = '/api/chat/conversation?' + urlencode(
            dict(source=row.get('source_id') or 'local', id=row['id'], context='ref'))
        self.id = row['id']
        self._last = row
        self._text = self._rows = None

    def _row(self):
        self._last = self._hub._listing()[0].get(self.key, self._last)
        return self._last

    @property
    def row(self):
        return MappingProxyType(self._row())

    @property
    def title(self):
        return self._row().get('title') or 'Untitled'

    @property
    def project(self):
        return self._hub._group('project', self._row())

    @property
    def computer(self):
        return self._hub._group('computer', self._row())

    @property
    def model(self):
        return self._row().get('model') or self._row().get('backend') or 'Unknown model'

    @property
    def running(self):
        row = self._row()
        return row.get('turn_status') in ('running', 'starting') or bool(row.get('agents_working'))

    working = running

    @property
    def unread(self):
        read = self._hub._listing()[3].get(self.key)
        row = self._row()
        return read is not None and row.get('turn_status') == 'completed' and row.get('completed_turn') != read

    @property
    def starred(self):
        return self.key in self._hub._listing()[1]

    def _answer(self):
        """The conversation as last answered, {} until then. The first read starts following it."""
        self._feed.watch(self._path)
        return self._feed.read(self._path).data.get(self._path, {})

    def wait(self, timeout=15.):
        """Wait for the transcript in a script. Views subscribe on first read."""
        self._feed.watch(self._path)
        self._feed.wait(self._path, timeout)
        return self

    @property
    def files(self):
        """Each recorded path maps to its edits in order."""
        return self._answer().get('files', {})

    @property
    def turns(self):
        return self._answer().get('turns', ())

    @property
    def reply(self):
        return next((m.text for m in reversed(self.messages)
                     if m.role == 'assistant' and m.phase != 'commentary' and m.by != 'worker'), '')

    @property
    def messages(self):
        """Messages in reading order. Empty until the first answer arrives."""
        return self._answer().get('messages', ())

    @property
    def work(self):
        """What the model did, oldest first."""
        return self._answer().get('work', ())

    @property
    def edits(self):
        """Every file change as an `Edit` (model/hub_edits.py), oldest first: `find`, `where`, `group_by`."""
        return self._answer().get('edits', Edits())

    @property
    def timeline(self):
        """Messages and Edits in the order they happened."""
        return self._answer().get('timeline', ())

    @property
    def state(self):
        """'' once the conversation is here, else what a view says instead."""
        answer = self._answer()
        if answer.get('error'):
            return answer['error']
        if not answer or answer.get('loading'):
            return 'Loading…'
        return 'Older messages omitted by Hub' if answer.get('truncated') else ''

    @property
    def source(self):
        """The conversation as one markdown `Source`, the same one on every read: spliced where it moved on (render thread)."""
        timeline = self.timeline
        if self._text is None or self._text[0] is not timeline or self._text[2] != self.title:
            parts = [f'# {self.title}']
            for entry in timeline:
                if entry.__class__ is Message:
                    parts.append(f'## {entry.who}, {local_time(entry.timestamp)}\n\n{entry.text.strip()}')
                else:
                    parts.append(f'- {entry.label}')
            if self._text is None:
                from meltygui.model.source_model import Source
                self._text = timeline, Source('\n\n'.join(parts) + '\n', f"/dev/null/hub/{self.key.replace('/', ' ')}.md"), self.title
                self._text[1].fixed = True
            else:
                self._text[1].put('\n\n'.join(parts) + '\n')
                self._text = timeline, self._text[1], self.title
        return self._text[1]

    def _items(self):
        answer = self._feed.read(self._path).data.get(self._path, {})
        items = {'Details': None}
        if answer.get('edits'):
            items['Edits'] = answer['edits']
        if not answer or answer.get('loading') or answer.get('error'):
            items['Conversation'] = answer.get('error') or 'Loading…'
        else:
            items.update(Messages=answer['messages'], Work=answer['work'])
        return items

    def _get(self, key):
        if key == 'Edits':
            edits = self._items()[key]
            if self._rows is None or self._rows[0] is not edits:
                self._rows = edits, _EditRows(self._feed, edits)
            return self._rows[1]
        if key != 'Details':
            return self._items()[key]
        row = self._row()
        return MappingProxyType({
            'Title': self.title, 'Project': self.project.name, 'Computer': self.computer.name,
            'Model': self.model, 'Status': row.get('turn_phase') or row.get('turn_status') or 'Idle',
            'Starred': self.starred,
        })


class Index(_Branch, Mapping):
    """Look up by canonical key, unique name, or position, newest first."""
    def __init__(self, hub, build):
        self._hub, self._feed, self._build = hub, hub._feed, build
        self._version = None

    def _items(self):
        source = self._hub._listing()
        if source is not self._version:
            # Python callers can be outside a frame. A filter must read one list throughout.
            token = self._hub._projecting.set(source)
            try:
                self._values = self._build()
                self._version = source
            finally:
                self._hub._projecting.reset(token)
        return self._values

    def __len__(self):
        return len(self._items())

    def __iter__(self):
        return iter(self._items())

    def items(self):
        return self._items().items()

    def values(self):
        return self._items().values()

    def __getitem__(self, key):
        items = self._items()
        if isinstance(key, int):
            return list(items.values())[key]
        if key in items:
            return items[key]
        matches = [v for k, v in items.items() if str(k) == key or getattr(v, 'title', None) == key or getattr(v, 'name', None) == key]
        if len(matches) != 1:
            raise KeyError(f'Ambiguous name: {key}' if matches else key)
        return matches[0]

    def where(self, predicate):
        """A live subset. The predicate reads chat list fields only."""
        return Index(self._hub, lambda: {k: c for k, c in self._items().items() if predicate(c)})

    def find(self, text):
        """Match every word across the title, project, computer and model."""
        words = text.casefold().split()

        def matches(chat):
            context = ' '.join((chat.title, chat.project.name, chat.computer.name, chat.model)).casefold()
            return all(word in context for word in words)

        return self.where(matches)

    def group_by(self, field):
        """Partition chats by project, computer, model or another chat property."""
        members = {}
        held = weakref.WeakValueDictionary()

        def subset(identity):
            grouped._items()
            return members.get(identity, {})

        def groups():
            result = {}
            for key, chat in self._items().items():
                value = getattr(chat, field)
                name = _Label(value.key, value.name) if isinstance(value, Group) else str(value)
                result.setdefault(name, {})[key] = chat
            members.clear()
            members.update(result)
            groups = {}
            for identity in result:
                index = held.get(identity)
                if index is None:
                    held[identity] = index = Index(self._hub, lambda key=identity: subset(key))
                groups[identity] = index
            return groups

        grouped = Index(self._hub, groups)
        return grouped


class Group(_Branch):
    """A computer or project, shared by every index that leads to it."""

    def __init__(self, hub, field, key, row):
        self.key, self._feed = key, hub._feed
        self.root = row.get('project_root') or ''
        self.chats = hub.chats.where(lambda chat: getattr(chat, field) is self)
        if field == 'computer':
            self.projects = hub.projects.where(lambda p: p.computer is self)
        else:
            self.computer = hub._group('computer', row)

    def _items(self):
        if hasattr(self, 'projects'):
            return {'Name': self.name, 'Chats': self.chats, 'Projects': self.projects}
        return {'Name': self.name, 'Root': self.root, 'Computer': self.computer.name, 'Chats': self.chats}

    def __str__(self):
        return self.name


class Hub(_Branch):
    """Newest chats plus active ones and three per project. Close to stop the stream."""
    def __init__(self, limit=100, *, _feed=None):
        self._feed = _feed or Feed(limit)
        self._answer = None
        self._projecting = ContextVar('hub_listing', default=None)
        self._data = {}, set(), (), {}
        self._chats = weakref.WeakValueDictionary()
        self.chats = Index(self, self._index)
        self._groups = {}
        self.projects = Index(self, lambda: self._places('project'))
        self.computers = Index(self, lambda: self._places('computer'))
        self.running = self.chats.where(lambda c: c.running)
        self.unread = self.chats.where(lambda c: c.unread)
        weakref.finalize(self, self._feed.close)
        self._feed.start(_transcript)

    def close(self):
        self._feed.close()

    def wait(self, timeout=15.):
        """Wait for the listing outside a view."""
        self._feed.wait(self._feed.listing, timeout)
        return self

    def _group(self, field, row):
        source = row.get('source_id') or 'local'
        name = row.get(field) or ('No project' if field == 'project' else 'Unknown computer')
        key = source if field == 'computer' else f"{source}:{row.get('project_root') or name}"
        group = self._groups.get((field, key))
        if group is None:
            group = self._groups[field, key] = Group(self, field, key, row)
        group.name = name
        return group

    def _places(self, field):
        result = {}
        if field == 'computer':
            for machine in self._listing()[2]:
                group = self._group(field, dict(source_id=machine['id'], computer=machine.get('name')))
                result[group.key] = group
        for chat in self.chats.values():
            group = getattr(chat, field)
            result[group.key] = group
        names = Counter(group.name for group in result.values())
        return {_Label(key, f'{g.name}    {g.computer.name}' if field == 'project' and names[g.name] > 1 else g.name): g
                for key, g in result.items()}

    def _listing(self):
        source = self._projecting.get()
        if source is not None:
            return source
        data = self._feed.read().data.get(self._feed.listing)
        if data is not self._answer:
            rows = {f"{r.get('source_id') or 'local'}:{r['id']}": r
                    for r in data.get('conversations') or () if r.get('id')}
            self._data = rows, set(data.get('stars') or ()), data.get('computers') or (), data.get('reads') or {}
            self._answer = data
        return self._data

    def _index(self):
        index = {}
        for key, row in self._listing()[0].items():
            chat = self._chats.get(key)
            if chat is None:
                self._chats[key] = chat = Chat(self, key, row)
            marker = '★ ' if chat.starred else 'Running    ' if chat.working else ''
            title = ' '.join(chat.title.split())
            index[_Label(key, marker + title)] = chat
        return index

    @property
    def status(self):
        snapshot = self._feed.read()
        data = snapshot.data.get(self._feed.listing) or {}
        count = len(data.get('conversations') or ())
        return snapshot.status or data.get('error') or f"{count} of {data.get('total', count)} chats"

    def _items(self):
        return {'Hub': self.status, 'Chats': self.chats, 'Projects': self.projects, 'Computers': self.computers,
                'Running': self.running, 'Unread': self.unread}
