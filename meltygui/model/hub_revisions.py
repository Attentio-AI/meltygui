"""Recorded excerpts only. No file lookups, replay or inferred intervening lines."""
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePath
import re

from meltygui import Source

_HEADER = re.compile(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@')


def _unified(diff):
    active = False
    for line in diff.split('\n'):
        if _HEADER.match(line):
            yield 'hunk', 0, 0, line
            active = True
        elif active and line[:1] in ('+', '-', ' '):
            yield {'+': 'add', '-': 'del', ' ': 'ctx'}[line[0]], 0, 0, line[1:]


@dataclass(frozen=True)
class Excerpt:
    path: str
    lines: tuple
    numbers: tuple
    changed: tuple

    @cached_property
    def source(self):
        # A virtual name keeps both the original path and any traversal out of navigation.
        return Source('\n'.join(self.lines), '/dev/null/' + PurePath(self.path).name)

    @property
    def language(self):
        ext = PurePath(self.path).suffix.lower().lstrip('.')
        return {'py': 'python', 'pyi': 'python', 'rs': 'rust', 'js': 'javascript',
                'ts': 'typescript', 'md': 'markdown'}.get(ext, ext or 'text')


@dataclass(frozen=True)
class Hunk:
    header: str
    before: Excerpt
    after: Excerpt


def _hunks(path, rows):
    old = new = None
    header = ''
    left, right = [], []

    def side(entries):
        return Excerpt(path, tuple(text for text, _, _ in entries),
                       tuple(n for _, n, _ in entries),
                       tuple(i for i, (_, _, changed) in enumerate(entries) if changed))

    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 4:
            continue
        kind, a, b, text = row[:4]
        if not isinstance(text, str):
            continue
        if kind == 'hunk':
            if left or right:
                yield Hunk(header, side(left), side(right))
                left, right = [], []
            header = text
            match = _HEADER.match(text)
            old, new = map(int, match.groups()) if match else (None, None)
            continue
        if kind in ('ctx', 'del'):
            if isinstance(a, int) and a > 0:
                old = a
            left.append((text, old or None, kind == 'del'))
            if old is not None:
                old += 1
        if kind in ('ctx', 'add'):
            if isinstance(b, int) and b > 0:
                new = b
            right.append((text, new or None, kind == 'add'))
            if new is not None:
                new += 1
    if left or right:
        yield Hunk(header, side(left), side(right))


@dataclass(frozen=True)
class Message:
    role: str
    text: str
    timestamp: str
    phase: str
    truncated: bool = False

    @property
    def label(self):
        return 'You' if self.role == 'user' else 'Progress' if self.phase == 'commentary' else 'Assistant'

    @property
    def speech(self):
        return (self.text or '[Attachment]') + ('  [truncated]' if self.truncated else '')


@dataclass(frozen=True)
class Revision:
    key: tuple
    file: str
    path: str
    number: int
    kind: str
    timestamp: str
    note: str
    hunks: tuple
    position: int
    prompt: Message | None

    def match(self, query):
        """First matching hunk, including removed code."""
        term = query.casefold()
        if term in self.path.casefold():
            return 0
        for i, hunk in enumerate(self.hunks):
            if any(term in line.casefold() for side in (hunk.before, hunk.after) for line in side.lines):
                return i
        return None

    @property
    def counts(self):
        return (sum(len(h.after.changed) for h in self.hunks),
                sum(len(h.before.changed) for h in self.hunks))


def _revision(activity, file, slot, number, position, prompt):
    path = file.get('path') or file.get('display_path') or file.get('absolute_path') or '(unnamed)'
    identity = file.get('absolute_path') or path
    hunks = tuple(_hunks(path, file.get('rows') or ()))
    if not hunks:
        hunks = tuple(_hunks(path, _unified(file.get('diff') or '')))
    notes = [name for name in ('truncated', 'reconstructed') if file.get(name)]
    if basis := file.get('line_number_basis'):
        notes.append(f'lines: {basis}')
    if file.get('execution_uncertain'):
        notes.append('execution uncertain')
    if activity.get('status') not in (None, 'completed'):
        notes.append(activity['status'])
    key = (str(activity.get('id') or activity.get('order') or position), identity, slot)
    return Revision(key, identity, path, number, file.get('kind') or 'update',
                    activity.get('timestamp') or '', ', '.join(notes), hunks, position, prompt)


def transcript(answer):
    """Interleave speech and activity on the stream worker. Create Sources lazily in the UI."""
    work = answer.get('activities') or ()
    ordered = sorted([*(answer.get('messages') or ()), *work],
                     key=lambda x: (x.get('timestamp') or '', x.get('order') or 0))
    messages, revisions, text = [], [], []
    files = defaultdict(list)
    prompt = None
    for row in ordered:
        if 'role' in row:
            message = Message(row['role'], row.get('text') or '', row.get('timestamp') or '',
                              row.get('phase') or '', bool(row.get('truncated')))
            messages.append(message)
            text.append(f'## {message.label}    {message.timestamp[11:16]}\n{message.speech}')
            if message.role == 'user':
                prompt = message
        elif row.get('kind') == 'edit' and row.get('files'):
            for slot, file in enumerate(row['files']):
                identity = file.get('absolute_path') or file.get('path') or file.get('display_path') or '(unnamed)'
                history = files[identity]
                rev = _revision(row, file, slot, len(history) + 1, len(messages), prompt)
                history.append(rev)
                revisions.append(rev)
                text.append(f'[{rev.path}   r{rev.number}   {rev.kind}   {rev.note}]')
        elif row.get('label'):
            text.append('- ' + row['label'])
    status = ('Loading…' if answer.get('loading') else 'Earlier history omitted' if
              answer.get('partial') or answer.get('truncated') else '')
    return dict(messages=tuple(messages), work=tuple(work), revisions=tuple(revisions),
                files={k: tuple(v) for k, v in files.items()}, text='\n\n'.join(text), status=status)
