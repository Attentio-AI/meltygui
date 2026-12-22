"""Read Hub in Python or pass the same objects to draw_any.

    hub = Hub()
    active = hub.chats.where(lambda c: c.working)
    by_model = active.group_by('model')
    chat = hub.projects['meltygui'][0]
    for message in chat.messages:
        print(message.role, message.text)

Indexes load asynchronously. Holding a chat and reading messages keeps its
transcript live. The inspector subscribes only for the lifetime of an open row.
"""
from collections import Counter
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from meltygui import Source
from meltygui.model.hub_patch import hunks
from types import MappingProxyType
from urllib.parse import urlencode
import weakref

from meltygui.core.rendering.keyed import LiveKeys, keyed_as
from meltygui.model.hub_live import Feed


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
            self.feed.watch(self, branch._path)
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
    order: int
    phase: str
    truncated: bool

    @property
    def label(self):
        return 'You' if self.role == 'user' else 'Progress' if self.phase == 'commentary' else 'Assistant'


@dataclass(frozen=True)
class Activity:
    key: str
    label: str
    timestamp: str
    order: int
    status: str
    hunks: tuple


def _transcript(answer):
    """Parse edits on the stream thread. Materialize Sources only for displayed excerpts."""
    messages = tuple(Message(m.get('role'), m.get('text') or '', m.get('timestamp') or '', m.get('order') or 0,
                             m.get('phase'), bool(m.get('truncated'))) for m in answer.get('messages') or ())
    work = []
    for i, activity in enumerate(answer.get('activities') or ()):
        files = activity.get('files') or [f for p in activity.get('command_parts') or () for f in p.get('files') or ()]
        work.append(Activity(str(activity.get('id') or i), activity.get('label') or activity.get('kind') or 'Work',
                             activity.get('timestamp') or '', activity.get('order') or 0,
                             activity.get('status') or '', tuple(h for f in files for h in hunks(f))))
    timeline = sorted((*messages, *work), key=lambda entry: (entry.timestamp, entry.order))
    lines = {'Details': None}
    if answer.get('loading'):
        lines['Conversation'] = 'Loading…'
    elif not timeline:
        lines['Conversation'] = 'No messages yet'
    if answer.get('truncated'):
        lines['History'] = 'Older messages omitted by Hub'
    prose = []
    for i, entry in enumerate(timeline):
        if isinstance(entry, Activity):
            lines[_Label(str(i), 'Work')] = entry.label
            for n, patch in enumerate(entry.hunks):
                lines[_Label(f'{i}/{n}', 'Edit')] = patch.path
        else:
            lines[_Label(str(i), entry.label)] = entry.text
            prose.append(f'## {entry.label}\n{entry.text}')
    return dict(messages=messages, work=tuple(work), lines=lines, timeline=tuple(timeline),
                truncated=bool(answer.get('truncated')), prose='\n\n'.join(prose))


class Chat(_Branch):
    def __init__(self, hub, key, row):
        self._hub, self._feed, self.key = hub, hub._feed, key
        self._path = '/api/chat/conversation?' + urlencode(
            dict(source=row.get('source_id') or 'local', id=row['id'], context='ref'))
        self._release = self._source = self._prose = None

    def _row(self):
        return self._hub._listing()[0].get(self.key, {})

    @property
    def title(self):
        return self._row().get('title') or 'Untitled'

    @property
    def project(self):
        row = self._row()
        return self._hub.projects[f"{row.get('source_id') or 'local'}:{row.get('project_root') or self.project_name}"]

    @property
    def project_name(self):
        return self._row().get('project') or 'No project'

    @property
    def computer(self):
        return self._row().get('computer') or 'Unknown computer'

    @property
    def model(self):
        return self._row().get('model') or self._row().get('backend') or 'Unknown model'

    @property
    def working(self):
        row = self._row()
        return row.get('turn_status') in ('running', 'starting') or bool(row.get('agents_working'))

    @property
    def starred(self):
        return self.key in self._hub._listing()[1]

    @property
    def answer(self):
        if self._release is None:
            self._release = self._feed.watch(self, self._path)
        return self._feed.read().data.get(self._path, {})

    def release(self):
        if self._release:
            self._release()
            self._release = None

    @property
    def messages(self):
        return self.answer.get('messages', ())

    @property
    def work(self):
        return self.answer.get('work', ())

    @property
    def source(self):
        prose = self.answer.get('prose', '')
        if self._source is None:
            self._source = Source(prose, 'conversation.md')
        elif prose is not self._prose:
            self._source.put(prose)
        self._prose = prose
        return self._source

    def _items(self):
        answer = self._feed.read().data.get(self._path, {})
        return answer.get('lines') or {'Details': None, 'Conversation': answer.get('error') or 'Loading…'}

    def _get(self, key):
        if key != 'Details':
            return self._items()[key]
        row = self._row()
        return MappingProxyType({
            'Title': self.title, 'Project': self.project_name, 'Computer': self.computer,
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
        matches = [v for k, v in items.items() if str(k) == key or getattr(v, 'title', None) == key]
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
            context = ' '.join((chat.title, chat.project_name, chat.computer, chat.model)).casefold()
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
            if field == 'computer':
                for machine in self._hub._listing()[2]:
                    result[_Label(machine['id'], machine.get('name') or 'Unknown computer')] = {}
            for key, chat in self._items().items():
                name = chat.project_name if field == 'project' else str(getattr(chat, field))
                row = chat._row()
                if field == 'computer':
                    identity = row.get('source_id') or 'local'
                elif field == 'project':
                    identity = f"{row.get('source_id') or 'local'}:{row.get('project_root') or name}"
                else:
                    identity = name
                result.setdefault(_Label(identity, name), {})[key] = chat
            members.clear()
            members.update(result)
            groups = {}
            names = Counter(map(str, result)) if field == 'project' else {}
            for identity, chats in result.items():
                index = held.get(identity)
                if index is None:
                    cls = Project if field == 'project' else Index
                    held[identity] = index = cls(self._hub, lambda key=identity: subset(key))
                if names.get(str(identity), 0) > 1:
                    computer = next(iter(chats.values())).computer
                    identity = _Label(identity[:], f'{identity}    {computer}')
                groups[identity] = index
            return groups

        grouped = Index(self._hub, groups)
        return grouped


class Project(Index):
    @property
    def chats(self):
        return self

    @property
    def name(self):
        return self[0].project_name if self else ''


class Hub(_Branch):
    """Newest chats plus active ones and three per project. Close to stop the stream."""
    def __init__(self, limit=100, *, _feed=None):
        self._feed = _feed or Feed(limit)
        self._answer = None
        self._projecting = ContextVar('hub_listing', default=None)
        self._data = {}, set(), ()
        self._chats = weakref.WeakValueDictionary()
        self.chats = Index(self, self._index)
        self.projects = self.chats.group_by('project')
        self.computers = self.chats.group_by('computer')
        weakref.finalize(self, self._feed.close)
        self._feed.start(_transcript)

    def close(self):
        self._feed.close()

    def _listing(self):
        source = self._projecting.get()
        if source is not None:
            return source
        data = self._feed.read().data.get(self._feed.listing)
        if data is not self._answer:
            rows = {f"{r.get('source_id') or 'local'}:{r['id']}": r
                    for r in data.get('conversations') or () if r.get('id')}
            self._data = rows, set(data.get('stars') or ()), data.get('computers') or ()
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
        return {'Hub': self.status, 'Chats': self.chats, 'Projects': self.projects, 'Computers': self.computers}
