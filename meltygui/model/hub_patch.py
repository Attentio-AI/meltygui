"""Read individual Hub edit excerpts. Never resolve a path or apply a patch."""
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePath
import re

from meltygui import Source
from meltygui.editor.marks import Mark, Marks


HEADER = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
LANGUAGES = {'py': 'python', 'pyi': 'python', 'pyw': 'python', 'js': 'javascript', 'ts': 'typescript',
             'rs': 'rust', 'md': 'markdown', 'sh': 'bash', 'cc': 'cpp', 'h': 'c'}


@dataclass(frozen=True)
class Side:
    filename: str
    text: str
    numbers: tuple
    changed: tuple
    added: bool

    @cached_property
    def source(self):
        return Source(self.text, self.filename)

    @cached_property
    def marks(self):
        color = (.12, 1., .56) if self.added else (1., .18, .16)
        return {'patch': Marks((i, Mark('band', color=color)) for i in self.changed)}

    @cached_property
    def language(self):
        extension = PurePath(self.filename).suffix[1:].lower()
        return LANGUAGES.get(extension, extension or 'text')


@dataclass(frozen=True)
class Hunk:
    path: str
    heading: str
    before: Side | None
    after: Side | None
    note: str

    @cached_property
    def searchable(self):
        return '\n'.join([self.path, self.heading] + [s.text for s in (self.before, self.after) if s]).casefold()


def _unified(diff):
    inside = False
    for line in diff.split('\n'):
        line = line.removesuffix('\r')
        if line.startswith('@@'):
            inside = True
            yield 'hunk', 0, 0, line
        elif line.startswith('diff --git '):
            inside = False
        elif line and line[0] in ' +-' and (inside or not line.startswith(('+++ ', '--- '))):
            yield {' ': 'ctx', '+': 'add', '-': 'del'}[line[0]], 0, 0, line[1:]


def _side(filename, rows, start, added):
    text, numbers, changed = [], [], []
    for kind, old, new, line in rows:
        if kind == ('del' if added else 'add'):
            continue
        if kind != 'ctx':
            changed.append(len(text))
        start = (new if added else old) or start
        numbers.append(start or None)
        text.append(line)
        if start:
            start += 1
    if text:
        return Side(filename, '\n'.join(text), tuple(numbers), tuple(changed), added)


def hunks(file):
    path = file.get('display_path') or file.get('path') or file.get('absolute_path') or 'Unknown file'
    filename = PurePath(file.get('path') or path).name or 'snippet'
    notes = []
    if file.get('reconstructed'):
        notes.append('Reconstructed')
    if file.get('line_number_basis'):
        notes.append(str(file['line_number_basis']))
    if file.get('execution_uncertain'):
        notes.append('Application unconfirmed')
    if file.get('truncated'):
        notes.append('Truncated')
    rows = [r[:4] for r in file.get('rows') or () if len(r) >= 4 and r[0] in ('hunk', 'ctx', 'del', 'add')]
    if not any(r[0] in ('add', 'del') for r in rows) and file.get('diff'):
        rows = list(_unified(file['diff']))
    header, body = '', []
    for kind, old, new, line in [*rows, ('hunk', 0, 0, '')]:
        if kind != 'hunk':
            body.append((kind, old, new, line))
            continue
        if body:
            match = HEADER.match(header)
            a, b = (int(match[1]), int(match[3])) if match else (None, None)
            before = _side(filename, body, a, False)
            after = _side(filename, body, b, True)
            label = notes.copy()
            if match:
                counts = tuple(len(s.numbers) if s else 0 for s in (before, after))
                if counts != (int(match[2] or 1), int(match[4] or 1)) and not file.get('truncated'):
                    label.append('Partial')
            yield Hunk(path, header[match.end():].strip() if match else header, before, after, ', '.join(label))
        header, body = line, []
    if not any(r[0] != 'hunk' for r in rows):
        yield Hunk(path, '', None, None, ', '.join(notes + ['No code supplied']))
