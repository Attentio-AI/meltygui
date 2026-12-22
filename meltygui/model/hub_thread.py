"""Thread: a Hub conversation as it is read, with every code change as real `Source`s where it happened.

    thread = chat.thread                    # the same one for every caller, following the conversation
    for row in thread.rows: ...             # 'head', 'text', 'code', 'steps', 'change', oldest first
    change = thread.changes[0]              # one file of one edit (chat-api.md, Activities, `edit`)
    draw_editor(change.after.source, editable=False, line_numbers=change.after.numbers, marks=change.after.marks)
    change.before, change.diff              # the other sides: the old lines, and both in one text
    thread.files['dock/clock.py']           # every change to one file, in order
    chat.work[4].changes                    # the same objects from the activity

Prose stays text. A change is parsed from Hub's unified `diff` (its `rows` when there is none) into
`Row`s, and each `Side` is a `Source(text, filename)` of its own: the lines Hub recorded, their file
line numbers, and a band on what was added or removed. Nothing is read from or written to a disk:
the filename (`Change.filename`) only says which file the text is of and is no path that exists.

Levers: `LANGUAGES` (extension to `draw_editor` language), `ADD`, `DEL`, `GAP` (band colours),
`NOTES` (what a change says about its diff), `Thread._build` (what a row is).
"""
import re
from collections import namedtuple

LANGUAGES = {'py': 'python', 'pyi': 'python', 'pyw': 'python', 'python': 'python', 'md': 'markdown', 'markdown': 'markdown',
             'rs': 'rust', 'js': 'javascript', 'ts': 'typescript', 'json': 'json', 'toml': 'toml', 'sh': 'shell', 'bash': 'shell',
             'html': 'html', 'css': 'css', 'swift': 'swift', 'c': 'c', 'cpp': 'cpp', 'h': 'c', 'yaml': 'yaml', 'yml': 'yaml'}
SUFFIX = {'python': 'py', 'markdown': 'md', 'rust': 'rs', 'javascript': 'js', 'typescript': 'ts', 'shell': 'sh'}
ADD, DEL, GAP = (.1, .55, .22), (.65, .13, .13), (.3, .3, .3)       # an editor washes the line with it
HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$')
FENCE = re.compile(r'^```([\w+-]*)[^\n]*\n(.*?)^```[ \t]*$\n?', re.S | re.M)
HEADERS = ('diff --git ', 'index ', '--- ', '+++ ', 'new file mode', 'deleted file mode', 'old mode', 'new mode',
           'similarity index', 'rename from', 'rename to', 'Binary files ')
NOTES = (('truncated', 'cut short by Hub'), ('reconstructed', 'rebuilt from the command'), ('uncertain', 'may not have run'))

# One line of a change. `kind`: 'add', 'del', 'ctx' or 'hunk' (a jump: `text` is what follows the @@).
# `old`, `new`: its line in the file before and after, None where it has none or Hub gave no numbers.
Row = namedtuple('Row', 'kind old new text')


def language(name):
    """What `draw_editor(language=)` takes for a file name, a path or a fence's word."""
    word = name.rsplit('.', 1)[-1].lower() if '.' in name else name.lower()
    return LANGUAGES.get(word, word if '/' not in word else '')


def parse(diff):
    """A unified diff of one file as `Row`s. Headers are left out; lines before any `@@` (a diff
    Hub rebuilt without positions) count as one hunk without line numbers."""
    rows, old, new, left = [], None, None, [0, 0]
    for line in diff.splitlines():
        if line.startswith('\\ No newline'):
            continue
        if not any(left):           # between hunks: a line of a hunk may start like a header, these cannot
            found = HUNK.match(line)
            if found:
                old, new = int(found[1]), int(found[3])
                left = [int(found[2] or 1), int(found[4] or 1)]
                rows.append(Row('hunk', old, new, found[5]))
                continue
            if line.startswith(HEADERS):
                continue
        kind = {'+': 'add', '-': 'del'}.get(line[:1], 'ctx')
        rows.append(Row(kind, old if kind != 'add' else None, new if kind != 'del' else None, line[1:]))
        if kind != 'add':
            old, left[0] = old and old + 1, max(left[0] - 1, 0)
        if kind != 'del':
            new, left[1] = new and new + 1, max(left[1] - 1, 0)
    return rows


def recorded(rows):
    """Hub's own `rows` ([kind, old line, new line, text, spans, ...], or [kind, text]) as `Row`s."""
    found, old, new = [], None, None
    for row in rows or ():
        kind, rest = row[0], list(row[1:])
        text = next((part for part in rest if isinstance(part, str)), '')        # the first: spans and more may follow it
        lead = next((at for at, part in enumerate(rest) if isinstance(part, str)), len(rest))
        numbers = [part for part in rest[:lead] if isinstance(part, int) and not isinstance(part, bool)]
        if kind == 'hunk':
            match = HUNK.match(text)
            old, new = (int(match[1]), int(match[3])) if match else (numbers + [None, None])[:2]
            found.append(Row('hunk', old, new, match[5] if match else text))
            continue
        if kind not in ('add', 'del', 'ctx'):
            continue
        if len(numbers) == 2:
            old, new = numbers
        elif len(numbers) == 1:
            old, new = (numbers[0], new) if kind == 'del' else (old, numbers[0])
        found.append(Row(kind, old if kind != 'add' else None, new if kind != 'del' else None, text))
        old, new = old and old + (kind != 'add'), new and new + (kind != 'del')
    return found


class Side:
    """One reading of a change as code: `source` (a `Source`, made when first asked for), `numbers`
    (each line's file line, None where it has none) and `marks` (a band on what changed), all three
    for `draw_editor`. `text`, `lines` and `changed` (the lines that carry a band) cost no editor."""

    def __init__(self, change, which):
        take = {'before': ('ctx', 'del'), 'after': ('ctx', 'add'), 'diff': ('ctx', 'add', 'del')}[which]
        lines, numbers, bands = [], [], []
        for row in change.rows:
            if row.kind == 'hunk':
                if lines:           # a jump: the gutter says where to
                    bands.append((len(lines), GAP))
                    lines.append('')
                    numbers.append(None)
            elif row.kind in take:
                if row.kind != 'ctx':
                    bands.append((len(lines), ADD if row.kind == 'add' else DEL))
                lines.append(row.text)
                numbers.append(row.old if which == 'before' else row.new)
        self.change, self.which = change, which
        self.text, self.lines, self.numbers, self.bands = '\n'.join(lines), len(lines), numbers, bands
        self.changed = [line for line, color in bands if color is not GAP]
        self._source = self._marks = None

    @property
    def source(self):
        if self._source is None:
            from meltygui.model.source_model import Source
            self._source = Source(self.text, self.change.filename(self.which))
        return self._source

    @property
    def marks(self):
        if self._marks is None:
            from meltygui.editor.marks import Mark, Marks
            self._marks = {'change': Marks([(line, Mark('band', color=color)) for line, color in self.bands])}
        return self._marks

    def __repr__(self):
        return f'<{self.which} of {self.change.name}: {self.lines} lines>'


class Change:
    """One file of an edit: what Hub recorded of it, and its sides as code.

        name, path              the file as Hub shows it, and as the model named it
        kind                    'add', 'update' or 'delete'
        language                for `draw_editor`
        rows                    the parsed lines (`Row`)
        added, removed          line counts
        truncated, reconstructed, uncertain, basis      what Hub says about the diff (chat-api.md)
        before, after, diff     `Side`s; a new file has no before, a deleted one no after
        notes                   the flags above in words
        first                   the first file line it touches, None when Hub gave no positions
    """

    def __init__(self, raw, chat='', key=''):
        self.raw, self.chat, self.key = raw, chat, key
        self.path = raw.get('path') or raw.get('display_path') or ''
        self.name = raw.get('display_path') or self.path or 'file'
        self.language = language(self.name)
        self.rows = parse(raw['diff']) if raw.get('diff') else recorded(raw.get('rows'))
        self.added = sum(row.kind == 'add' for row in self.rows)
        self.removed = sum(row.kind == 'del' for row in self.rows)
        self.kind = raw.get('kind') or ('add' if not self.removed and self._whole() else 'update')
        self.truncated, self.reconstructed = bool(raw.get('truncated')), bool(raw.get('reconstructed'))
        self.uncertain, self.basis = bool(raw.get('execution_uncertain')), raw.get('line_number_basis') or ''
        self.first = next((row.new or row.old for row in self.rows if row.kind in ('add', 'del') and (row.new or row.old)), None)
        self.text = '\n'.join((self.name, *(row.text for row in self.rows if row.kind != 'hunk')))      # what a search reads
        self.activity = self.when = ''
        self.index = 0              # its place among the conversation's changes
        self._sides = {}

    def _whole(self):
        return bool(self.rows) and all(row.kind in ('add', 'hunk') for row in self.rows)

    def side(self, which):
        """'before', 'after' or 'diff'. A side the change has nothing of is None."""
        if which not in self._sides:
            empty = which == 'before' and self.kind == 'add' or which == 'after' and self.kind == 'delete'
            self._sides[which] = None if empty or not self.rows else Side(self, which)
        return self._sides[which]

    before = property(lambda self: self.side('before'))
    after = property(lambda self: self.side('after'))
    diff = property(lambda self: self.side('diff'))

    def filename(self, which):
        """The name a side's `Source` carries: the file's, under a root that is no folder anywhere."""
        return f"hub-thread:/{self.chat[-12:]}/{which}/{self.name.lstrip('/')}"

    @property
    def notes(self):
        found = [words for flag, words in NOTES if getattr(self, flag)]
        return found + [f'line numbers: {self.basis}'] * bool(self.basis)

    @property
    def summary(self):
        counts = ' '.join(filter(None, (f'+{self.added}' * bool(self.added), f'-{self.removed}' * bool(self.removed))))
        return ', '.join(filter(None, ({'add': 'new file', 'delete': 'deleted'}.get(self.kind, ''), counts, *self.notes)))

    def __repr__(self):
        return f'Change({self.name!r}, {self.summary})'


def changes(activity, chat=''):
    """The `Change`s of an edit activity's raw row (and of a command's parts that edited), in Hub's order."""
    found = [(str(activity.get('id') or ''), file) for file in activity.get('files') or ()]
    for at, part in enumerate(activity.get('command_parts') or ()):
        found += [(f"{activity.get('id')}/{at}", file) for file in part.get('files') or ()]
    return [Change(file, chat, f'{id}#{at}') for at, (id, file) in enumerate(found) if isinstance(file, dict)]


def said(text):
    """A message as what is read and what is code: [('text', str) | ('code', (language, str))]. A
    fenced block is code; everything else stays as it was written."""
    parts, at = [], 0
    for found in FENCE.finditer(text):
        before = text[at:found.start()].strip('\n')
        if before.strip():
            parts.append(('text', before))
        if found[2].strip():
            parts.append(('code', (language(found[1]) or 'text', found[2].rstrip('\n'))))
        at = found.end()
    rest = text[at:].strip('\n')
    if rest.strip():
        parts.append(('text', rest))
    return parts


# One thing to read. `kind`: 'head' (who and when), 'text' (prose), 'code' (a fenced block: `value`
# is (language, `Source`)), 'steps' (what the model did between, in a line), 'change' (`value` is a `Change`).
# `key` is the same through every update; `text` is what a search reads.
Entry = namedtuple('Entry', 'key kind value text mine')


class Thread:
    """A chat's conversation in reading order. `rows`: the `Entry`s, the same list while the
    conversation is the same. `changes`, `files` ({name: [Change]}), `added`, `removed`.
    `find(words)`: the rows that have every word. Reading it asks for the conversation (`Chat._ask`)."""

    def __init__(self, chat):
        self.chat = chat
        self._stamp, self._rows, self._changes, self._files = None, [], [], {}
        self._kept = {}             # key -> (what it was made from, the Change or Source): a Source outlives an update

    def _sync(self):
        chat = self.chat
        chat._ask()
        stamp = chat.version, chat.state
        if stamp != self._stamp:
            self._build()
            self._stamp = stamp

    version = property(lambda self: self._sync() or self._stamp)     # another whenever `rows` is another list
    rows = property(lambda self: self._sync() or self._rows)
    changes = property(lambda self: self._sync() or self._changes)
    files = property(lambda self: self._sync() or self._files)
    added = property(lambda self: sum(change.added for change in self.changes))
    removed = property(lambda self: sum(change.removed for change in self.changes))

    def _keep(self, key, made_from, make):
        held = self._kept.get(key)
        if held is None or held[0] != made_from:
            held = made_from, make()
        self._fresh[key] = held
        return held[1]

    def _build(self):
        from meltygui.model.hub_model import Activity, word
        from meltygui.model.source_model import Source
        chat = self.chat
        entries = sorted((*chat.messages._sync(), *chat.work._sync()),
                         key=lambda entry: (entry.raw.get('timestamp') or '', entry.raw.get('order') or 0))
        rows, found, steps, self._fresh = [], [], [], {}

        def flush():
            if steps:
                labels = ', '.join(dict.fromkeys(step.label for step in steps))
                rows.append(Entry(f'steps/{steps[0].key.id}', 'steps', list(steps), labels, False))
                steps.clear()

        for entry in entries:
            id = entry.key.id
            if entry.__class__ is Activity:
                made = self._keep(f'work/{id}', entry.raw.get('files') or entry.raw.get('command_parts'),
                                  lambda: changes(entry.raw, chat.id))
                if not made:
                    if entry.kind not in ('thinking', 'reasoning'):
                        steps.append(entry)
                    continue
                flush()
                for change in made:
                    change.activity, change.when, change.index = id, entry.when, len(found)
                    found.append(change)
                    rows.append(Entry(f'change/{change.key}', 'change', change, change.text, False))
                continue
            flush()
            who = 'You' if entry.mine else (entry.raw.get('by') or word(chat.model) or 'Reply').capitalize()
            rows.append(Entry(f'head/{id}', 'head', f'{who}    {entry.when}', '', entry.mine))
            for at, (kind, value) in enumerate(said(entry.text) if not entry.mine else [('text', entry.text)] * bool(entry.text.strip())):
                key = f'{kind}/{id}/{at}'
                if kind == 'code':
                    name = f"hub-thread:/{chat.id[-12:]}/said/{id.replace('/', '-')}-{at}.{SUFFIX.get(value[0], value[0])}"
                    source = self._keep(key, value, lambda: (value[0], Source(value[1], name)))
                    rows.append(Entry(key, 'code', source, value[1], False))
                else:
                    rows.append(Entry(key, 'text', value, value, entry.mine))
        flush()
        if chat.state:
            rows.append(Entry('state', 'steps', [], chat.state, False))
        files = {}
        for change in found:
            files.setdefault(change.name, []).append(change)
        self._kept, self._rows, self._changes, self._files = self._fresh, rows, found, files

    def find(self, words):
        """The rows that have every word of `words`, in order: prose, code, and a change by its file's name and its lines."""
        words = words.casefold().split()
        return [row for row in self.rows if row.kind != 'head' and all(word in row.text.casefold() for word in words)]

    def __repr__(self):
        return f'<Thread of {self.chat.key.name!r}: {len(self._rows)} rows, {len(self._changes)} changes>'


def matching(chats, words):
    """The chats that have every word of `words` in their title, project, computer or model, in Hub's order."""
    words = words.casefold().split()
    if not words:
        return list(chats)
    return [chat for chat in chats
            if all(word in f'{chat.title} {chat.project.name} {chat.computer.name} {chat.model}'.casefold() for word in words)]
