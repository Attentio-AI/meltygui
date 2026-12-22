"""Read Hub in Python or pass the same objects to draw_any.

    hub = Hub()
    active = hub.chats.where(lambda c: c.working)
    by_model = active.group_by('model')
    chat = hub.projects['meltygui'][0]
    for message in chat.messages:
        print(message.role, message.text)
    for entry in chat.timeline:                   # prose and code changes, in the order they happened
        ...                                       # a Message, or an Edit (model/hub_edits.py)
    draw_editor(chat.edits.find('gain')[0].after) # a change as a live Source
    chat.edits.group_by('path')                   # a file's history through the conversation
    draw_editor(chat.source)                      # the whole conversation as one text that follows it

Indexes load asynchronously. Holding a chat and reading messages keeps its
transcript live. The inspector subscribes only for the lifetime of an open row.
Reading is all it does: the feed (model/hub_live.py) sends GET alone.
"""
from collections import Counter
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from textwrap import wrap
from types import MappingProxyType
from urllib.parse import urlencode
import weakref

from meltygui.core.rendering.keyed import LiveKeys, keyed_as
from meltygui.model.hub_edits import Edit, Edits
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
    phase: str
    order: int = 0

    @property
    def who(self):
        return 'You' if self.role == 'user' else 'Progress' if self.phase == 'commentary' else 'Assistant'


@dataclass(frozen=True)
class Work:
    """Something the model did: a command, a read, an edit, a tool (chat-api.md, Activities)."""
    kind: str
    label: str
    description: str
    status: str
    timestamp: str
    order: int = 0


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
        files += part.get('files') or () if isinstance(part, dict) else ()
    return [file for file in files if isinstance(file, dict) and (file.get('diff') or file.get('rows'))]


def _transcript(answer):
    """On the stream thread, keep the speech, the work and the parsed edits, and prepare the inspector's single-line rows."""
    messages = tuple(Message(m.get('role', ''), m.get('text') or '', m.get('timestamp') or '',
                             m.get('phase', ''), m.get('order') or 0) for m in answer.get('messages') or ())
    activities = answer.get('activities') or ()
    work = tuple(Work(a.get('kind') or '', a.get('label') or a.get('kind') or '', a.get('description') or '',
                      a.get('status') or '', a.get('timestamp') or '', a.get('order') or 0) for a in activities)
    chat = answer.get('id') or ''
    edits = Edits(Edit.of(chat, a, at, file) for a in activities for at, file in enumerate(_changes(a)))
    # Stable: entries of one moment keep Hub's order, speech before the work that followed it.
    timeline = tuple(sorted(messages + edits, key=lambda entry: (entry.timestamp if entry.__class__ is Message else entry.when,
                                                               entry.order)))
    lines = {'Details': None}
    if edits:
        lines['Edits'] = edits
    if answer.get('loading'):
        lines['Conversation'] = 'Loading…'
    elif not messages:
        lines['Conversation'] = 'No messages yet'
    for index in reversed(range(len(messages))):
        message = messages[index]
        label = f'{message.who}    {message.timestamp[11:16]}'
        parts = message.text.splitlines() or ['[Attachment]']
        for n, part in enumerate(parts):
            for i, line in enumerate(wrap(part, 44, replace_whitespace=False, break_on_hyphens=False) or ['']):
                lines[_Label(f'{index}/{n}/{i}', label)] = line
                label = ''
    if answer.get('truncated'):
        lines['History'] = 'Older messages omitted by Hub'
    return {'messages': messages, 'work': work, 'edits': edits, 'timeline': timeline, 'lines': lines,
            'truncated': bool(answer.get('truncated')), 'loading': bool(answer.get('loading'))}


class Chat(_Branch):
    def __init__(self, hub, key, row):
        self._hub, self._feed, self.key = hub, hub._feed, key
        self._path = '/api/chat/conversation?' + urlencode(
            dict(source=row.get('source_id') or 'local', id=row['id'], context='ref'))
        self._pinned = False
        self._text = self._rows = None

    def _row(self):
        return self._hub._listing()[0].get(self.key, {})

    @property
    def title(self):
        return self._row().get('title') or 'Untitled'

    @property
    def project(self):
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

    def _answer(self):
        """The conversation as last answered, {} until then. The first read starts following it."""
        if not self._pinned:
            self._feed.watch(self, self._path)
            self._pinned = True
        return self._feed.read().data.get(self._path, {})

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
        if self._text is None or self._text[0] is not timeline:
            parts = [f'# {self.title}']
            for entry in timeline:
                if entry.__class__ is Message:
                    parts.append(f'## {entry.who}, {entry.timestamp[11:16]}\n\n{entry.text.strip()}')
                else:
                    parts.append(f'- {entry.label}')
            if self._text is None:
                from meltygui.model.source_model import Source
                self._text = timeline, Source('\n\n'.join(parts) + '\n', f"/dev/null/hub/{self.key.replace('/', ' ')}.md")
            else:
                self._text[1].put('\n\n'.join(parts) + '\n')
                self._text = timeline, self._text[1]
        return self._text[1]

    def _items(self):
        answer = self._feed.read().data.get(self._path, {})
        return answer.get('lines') or {'Details': None, 'Conversation': answer.get('error') or 'Loading…'}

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
            'Title': self.title, 'Project': self.project, 'Computer': self.computer,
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
            context = ' '.join((chat.title, chat.project, chat.computer, chat.model)).casefold()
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
                name = str(getattr(chat, field))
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
                    held[identity] = index = Index(self._hub, lambda key=identity: subset(key))
                if names.get(str(identity), 0) > 1:
                    computer = next(iter(chats.values())).computer
                    identity = _Label(identity[:], f'{identity}    {computer}')
                groups[identity] = index
            return groups

        grouped = Index(self._hub, groups)
        return grouped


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
