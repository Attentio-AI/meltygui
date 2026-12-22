"""Edit: one file of a Hub edit activity (chat-api.md, Activities) as live Sources.

    edit = chat.edits[0]
    draw_editor(edit.diff, line_numbers=edit.numbers('Diff'), marks={'diff': edit.marks('Diff')}, editable=False)
    draw_editor(edit.after, line_numbers=edit.numbers('After'))    # a local experiment: only this buffer changes
    draw_any(edit.after)                                           # the same code as keys and values
    edit.after['gain'] = 0.75                                      # ... written like a dict
    edit.changed, edit.reset()                                     # and taken back

`before` and `after` are the two sides of what Hub sent: the hunks, not the whole file, with a blank
line between two hunks. `numbers` gives each buffer line its file line. `diff` is both sides as one
text, and follows `after`: once it is edited the diff is of the experiment (`between`).

Nothing here reads or writes a file. A Source is named under `ROOT`, where no folder can be, so no
editor lookup can reach a local original of the same name.

Levers: `ROOT`, `LANGUAGES`, `ADD` and `DEL` (the wash of a changed line), `parse` (unified text),
`lines` (Hub's rows).
"""
import difflib
import re
import weakref
import zlib
from collections import namedtuple
from pathlib import PurePosixPath

ROOT = '/dev/null/hub'              # nothing can exist under it: the name of an edit's Source is only a name
LANGUAGES = {'.py': 'python', '.pyi': 'python', '.pyw': 'python', '.md': 'markdown', '.rs': 'rust', '.js': 'javascript',
             '.ts': 'typescript', '.json': 'json', '.toml': 'toml', '.yaml': 'yaml', '.yml': 'yaml', '.sh': 'shell',
             '.swift': 'swift', '.html': 'html', '.css': 'css', '.c': 'c', '.h': 'c', '.cpp': 'cpp', '.glsl': 'glsl'}
ADD, DEL = (.1, .55, .22), (.7, .12, .12)       # Rec. 2020: the band behind an added and a removed line
LENSES = ('Diff', 'Before', 'After')

# One line of a change. `kind`: 'ctx', 'add', 'del', or 'gap' between two hunks. `old`, `new`: its
# file line on each side (from 1), None where it has none or Hub knew none.
Line = namedtuple('Line', 'kind old new text')
HUNK = re.compile(r'@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@')
_held = weakref.WeakValueDictionary()           # an Edit is the same object through every later answer


def parse(diff):
    """The lines of a unified diff. Without a hunk header (a reconstructed fragment) lines count from 1."""
    found, old, new, numbered = [], 1, 1, True
    for text in diff.splitlines():
        head = HUNK.match(text)
        if head:
            if found:
                found.append(Line('gap', None, None, ''))
            old, new = int(head[1]), int(head[2])
        elif text.startswith(('--- ', '+++ ', 'diff ', 'index ', '\\ ')) and (not found or text[0] == '\\'):
            continue
        elif text.startswith('+'):
            found.append(Line('add', None, new, text[1:]))
            new += 1
        elif text.startswith('-'):
            found.append(Line('del', old, None, text[1:]))
            old += 1
        else:
            found.append(Line('ctx', old, new, text[1:]))
            old, new = old + 1, new + 1
    return found


def lines(file):
    """A file's change: Hub's `rows` ([kind, old line, new line, text, ...]) where they are
    whole, else its unified `diff`."""
    rows = file.get('rows') or ()
    if rows and all(isinstance(row, (list, tuple)) and len(row) >= 4 and isinstance(row[3], str) for row in rows):
        found = []
        for kind, old, new, text, *_ in rows:
            if kind == 'hunk':
                if found:
                    found.append(Line('gap', None, None, ''))
            elif kind in ('ctx', 'add', 'del'):
                found.append(Line(kind, (old or None) if kind != 'add' else None, (new or None) if kind != 'del' else None, text))
        return found
    return parse(file.get('diff') or '')


def between(before, after):
    """The change from one list of text lines to another, as `Line`s numbered by position (from 0)."""
    found = []
    for kind, low, high, start, end in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if kind == 'equal':
            found += [Line('ctx', low + at, start + at, before[low + at]) for at in range(high - low)]
            continue
        found += [Line('del', at, None, before[at]) for at in range(low, high)]
        found += [Line('add', None, at, after[at]) for at in range(start, end)]
    return found


def language(path):
    return LANGUAGES.get(PurePosixPath(path).suffix.lower(), 'text')


class Edit:
    """One file of one edit, where it happened in the conversation.

        path, kind ('add', 'update', 'delete'), language, added, removed, when, label, whole
        truncated       Hub cut the diff short
        reconstructed   rebuilt from the tool's input, not read from disk: line numbers may be the fragment's own
        basis           Hub's `line_number_basis`, when it gave one
        uncertain       Hub is not sure the edit ran
        lines           the change as Hub sent it (`Line`)
        before, after, diff, source(lens), numbers(lens), marks(lens), changed, reset()
    """

    @classmethod
    def of(cls, chat, activity, at, file):
        """The Edit of file `at` of an activity: the one made for it before while someone holds it."""
        id = f"{chat}/{activity.get('id') or activity.get('timestamp')}/{at}/{zlib.crc32((file.get('diff') or repr(file.get('rows'))).encode()):x}"
        found = _held.get(id)
        if found is None:
            found = _held[id] = cls(id, activity, file)
        return found

    def __init__(self, id, activity, file):
        self.id = id
        self.path = file.get('display_path') or file.get('path') or 'untitled'
        self.kind = file.get('kind') or 'update'
        self.truncated, self.reconstructed = bool(file.get('truncated')), bool(file.get('reconstructed'))
        self.basis, self.uncertain = file.get('line_number_basis') or '', bool(file.get('execution_uncertain'))
        self.when, self.order = activity.get('timestamp') or '', activity.get('order') or 0
        self.status = activity.get('status') or ''
        self.lines = lines(file)
        self.added = sum(line.kind == 'add' for line in self.lines)
        self.removed = sum(line.kind == 'del' for line in self.lines)
        self.language = language(self.path)
        self.whole = self.kind == 'add' and not self.truncated      # `after` is the file, not a part of it
        self.name = f'{ROOT}/{zlib.crc32(id.encode()):08x}/{self.path.lstrip("/")}'
        self._sides = {}            # lens -> (text, numbers) as Hub sent it
        self._sources = {}          # lens -> Source, made by the first read (render thread)
        self._shown = None          # (after's version, numbers, marks) of `diff` while it is of an experiment
        self._marks = {}

    @property
    def label(self):
        notes = [f'+{self.added}'] * bool(self.added) + [f'-{self.removed}'] * bool(self.removed)
        notes += ['truncated'] * self.truncated + ['reconstructed'] * self.reconstructed
        notes += [f'lines {self.basis}'] * bool(self.basis) + ['may not have run'] * self.uncertain
        return f"{self.path}    {self.kind}  {'  '.join(notes)}"

    def side(self, lens):
        """(text, numbers) of a lens as Hub sent it. Diff numbers a line by its new side, a removed one by its old."""
        found = self._sides.get(lens)
        if found is None:
            skip = {'Before': 'add', 'After': 'del'}.get(lens)
            kept = [line for line in self.lines if line.kind != skip]
            numbers = [line.old if lens == 'Before' or line.kind == 'del' else line.new for line in kept]
            found = self._sides[lens] = '\n'.join(line.text for line in kept), numbers
        return found

    def source(self, lens):
        """The Source of 'Diff', 'Before' or 'After': the same one on every read."""
        found = self._sources.get(lens)
        if found is None:
            from meltygui.model.source_model import Source
            found = self._sources[lens] = Source(self.side(lens)[0], self.name)
        if lens == 'Diff':
            self._follow(found)
        return found

    before = property(lambda self: self.source('Before'))
    after = property(lambda self: self.source('After'))
    diff = property(lambda self: self.source('Diff'))

    @property
    def changed(self):
        """Whether `after` is no longer what Hub sent: a local experiment."""
        found = self._sources.get('After')
        return found is not None and found.head > 0 and found.text != self.side('After')[0]

    def reset(self):
        """Take the experiment back: `after` is what Hub sent again."""
        if 'After' in self._sources:
            self.after.put(self.side('After')[0])

    def _follow(self, diff):
        """Keep `diff` the change from `before` to `after` as it is now."""
        after = self._sources.get('After')
        head = after.head if after is not None else 0
        if (self._shown[0] if self._shown else 0) == head:
            return
        if not self.changed:
            self._shown = None
            diff.put(self.side('Diff')[0])
            return
        now = after.text.split('\n')
        old, new = self.side('Before')[1], self.side('After')[1]
        lines = between(self.side('Before')[0].split('\n'), now)
        diff.put('\n'.join(line.text for line in lines))
        # With as many lines as Hub sent, each keeps its file line. Otherwise an experiment's new lines have none.
        if len(now) == len(new):
            numbers = [old[line.old] if line.kind == 'del' else new[line.new] for line in lines]
        else:
            numbers = [None if line.kind == 'add' else old[line.old] for line in lines]
        self._shown = head, numbers, self._wash(lines, diff.head)

    def numbers(self, lens):
        """Each buffer line's file line, for `draw_editor(line_numbers=)`. The same list while it holds."""
        if lens == 'Diff' and self.diff is not None and self._shown:
            return self._shown[1]
        return self.side(lens)[1]

    def marks(self, lens):
        """The washes of added and removed lines, for `draw_editor(marks={'diff': ...})`."""
        if lens == 'Diff' and self.diff is not None and self._shown:
            return self._shown[2]
        found = self._marks.get(lens)
        if found is None:
            skip = {'Before': 'add', 'After': 'del'}.get(lens)
            found = self._marks[lens] = self._wash([line for line in self.lines if line.kind != skip], 0)
        return found

    @staticmethod
    def _wash(lines, version):
        from meltygui.editor.marks import Mark, Marks
        found = []
        for at, line in enumerate(lines):
            color = ADD if line.kind == 'add' else DEL if line.kind == 'del' else None
            if color:
                found += [(at, Mark('band', color=color)), (at, Mark('bar', color=color))]
        return Marks(found, version)

    def __repr__(self):
        return f'Edit({self.label!r})'


class Edits(tuple):
    """Edits in the order they were made. `find`, `where` and `group_by` give what holds now: ask
    again after the conversation moved on (`chat.edits` is another tuple then)."""

    def where(self, predicate):
        return Edits(edit for edit in self if predicate(edit))

    def find(self, text):
        """Every word is in the path, the kind or a changed line."""
        words = text.casefold().split()

        def matches(edit):
            body = '\n'.join([edit.path, edit.kind, *(line.text for line in edit.lines if line.kind in ('add', 'del'))]).casefold()
            return all(word in body for word in words)

        return self.where(matches)

    def group_by(self, field='path'):
        """{value: Edits}: by 'path', a file's history through the conversation."""
        found = {}
        for edit in self:
            found.setdefault(getattr(edit, field), []).append(edit)
        return {key: Edits(edits) for key, edits in found.items()}
