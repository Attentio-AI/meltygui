"""What Apply would change: the attached lines and a reply's block merged into one text, each
row marked kept, gone or new, for a read-only `draw_editor` (`marks=`, `line_numbers=`)."""
import difflib
from functools import lru_cache

from meltygui.editor.marks import Mark, Marks

GONE = (.42, .12, .13)          # band colours: the editor paints them under the text as they are
NEW = (.10, .34, .17)


class Diff:
    """`text` one row per line, `numbers` the file line each row will have (None: a gone row),
    `marks` {'diff': Marks} of bands on the gone and new rows (their lines count rows from 0), `rows`."""
    __slots__ = ('text', 'numbers', 'marks', 'rows', 'gone', 'new')


@lru_cache(maxsize=64)
def diff(old, new, first=1):
    """The rows of `old` (file lines from `first`) turning into `new`. Cached: the same
    objects for the same texts, so an editor showing them runs only when they change."""
    before, after = old.split('\n'), new.rstrip('\n').split('\n')
    rows, numbers, bands = [], [], []
    line, gone, added = first, 0, 0
    for tag, a, b, c, d in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag == 'equal':
            for text in after[c:d]:
                rows.append(text)
                numbers.append(line)
                line += 1
            continue
        for text in before[a:b]:
            bands.append((len(rows), GONE))
            rows.append(text)
            numbers.append(None)
            gone += 1
        for text in after[c:d]:
            bands.append((len(rows), NEW))
            rows.append(text)
            numbers.append(line)
            line += 1
            added += 1
    found = Diff()
    found.text, found.numbers, found.rows = '\n'.join(rows), tuple(numbers), len(rows)
    found.marks = {'diff': Marks([(row, Mark('band', color=color)) for row, color in bands])}     # rows from 0
    found.gone, found.new = gone, added
    return found
