"""Which regions differ between two revisions of one text, three ways.

    .venv/bin/python tests/links_revisions_probe.py

A region is (old low, old high, new low, new high) in characters: an addition (old empty), a
deletion (new empty) or a change. `regions` composes the splices a `Source` logged,
`regions_by_differ` asks Rust for the one span between the common ends, `regions_by_lines` is
difflib, `regions_within` is difflib on that span only.

To measure another edit, add a function to `EDITS`. Tests: tests/test_links_revisions.py.
"""
import os
import statistics
import subprocess
import tempfile
import time
from difflib import SequenceMatcher
from itertools import accumulate
from pathlib import Path

from meltygui.model.source_file_model import flush, opened
from meltygui.model.source_model import LOG, Source
from meltygui.model.source_version_model import capture

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'examples' / 'gui_editor_sample.py'
WORKING = ROOT / 'meltygui' / 'core' / 'rendering' / 'retained_gui_prototype.py'     # differs from HEAD~1


def regions(old_text, entries):
    """The log `entries` made on `old_text` (`Source.since`) as regions. None when the log is gone."""
    if entries is None:
        return None
    found, size = [], len(old_text)
    for _, _, low, gone, came, _ in entries:
        high, delta = low + gone, came - gone
        if high > size:
            raise ValueError('these splices were not made on this text')
        size += delta
        before = [region for region in found if region[3] < low]
        after = [region for region in found if region[2] > high]
        touched = found[len(before):len(found) - len(after)]
        shift = before[-1][1] - before[-1][3] if before else 0      # new to old, in the text between regions
        old_low, old_high = low + shift, high + shift
        if touched:
            first, last = touched[0], touched[-1]
            old_low, old_high = first[0] - max(0, first[2] - low), last[1] + max(0, high - last[3])
            low, high = min(low, first[2]), max(high, last[3])
        high += delta
        if old_low < old_high or low < high:
            before.append((old_low, old_high, low, high))
        found = before + [(a, b, c + delta, d + delta) for a, b, c, d in after]
    return found


def regions_by_differ(old_text, new_text):
    """What `Source.put` splices: one region at most."""
    found = Source(old_text, path='').native.differ(new_text)
    if found is None:
        return []
    low, high, new = found
    return [(low, high, low, low + len(new))]


def regions_by_lines(old_text, new_text, autojunk=True):
    old, new = old_text.splitlines(True), new_text.splitlines(True)
    old_at, new_at = ([0, *accumulate(map(len, lines))] for lines in (old, new))
    return [(old_at[a], old_at[b], new_at[c], new_at[d])
            for kind, a, b, c, d in SequenceMatcher(None, old, new, autojunk).get_opcodes() if kind != 'equal']


def regions_within(old_text, new_text):
    """`regions_by_lines` on the whole lines of the one span that `differ` finds."""
    for low, high, _, new_high in regions_by_differ(old_text, new_text):
        low = old_text.rfind('\n', 0, low) + 1
        tail = old_text.find('\n', high) + 1
        tail = len(old_text) - tail if tail else 0
        inner = regions_by_lines(old_text[low:len(old_text) - tail], new_text[low:len(new_text) - tail])
        return [tuple(at + low for at in region) for region in inner]
    return []


def rebuilds(old_text, new_text, found):
    """Whether `found` is sorted and apart, and `old_text` with its regions replaced is `new_text`."""
    parts, at, size = [], 0, 0
    for old_low, old_high, low, high in found:
        parts.append(old_text[at:old_low])
        size += old_low - at
        if not at <= old_low <= old_high or size != low or high < low:
            return False
        parts.append(new_text[low:high])
        at, size = old_high, high
    return ''.join(parts) + old_text[at:] == new_text


def synthetic(lines=10_000):
    """Functions of ten lines: some lines are unique, some repeat in every function, as in real code."""
    block = ('def step_{0}(low, high):\n    """Step {0} of the run."""\n    total = 0\n    for index in range(low, high):\n'
             '        total += index * {0}\n    if total > {0}:\n        total = {0}\n    return total\n\n\n')
    return ''.join(block.format(index) for index in range(lines // 10))


def line(source, share):
    """(low, high) of the first line with code at or after `share` of the lines."""
    lines = source.text.splitlines(True)
    at = int(len(lines) * share)
    while not lines[at].strip():
        at += 1
    low = sum(map(len, lines[:at]))
    return low, low + len(lines[at])


def typed(source):
    at = line(source, .5)[1] - 1
    for index, letter in enumerate('  # brighter'):
        source.splice(at + index, at + index, letter)


def deleted(source):
    source.splice(*line(source, .5), '')


def apart(source):
    for share in (.05, .9):
        at = line(source, share)[1] - 1
        source.splice(at, at, '  # here')


def typed_undone(source):
    at = line(source, .5)[1] - 1
    source.splice(at, at, '  # here')
    source.splice(at, at + 8, '')


def deleted_undone(source):
    low, high = line(source, .5)
    gone = source.text[low:high]
    source.splice(low, high, '')
    source.splice(low, low, gone)


def overlapping(source):
    low = line(source, .5)[0]
    source.splice(low + 4, low + 10, 'first')
    source.splice(low + 1, low + 6, 'second')
    source.splice(low + 5, low + 12, 'x')


def many(source, count=2_000):
    at = line(source, .5)[1] - 1
    for index in range(count):
        source.splice(at + index, at + index, 'x')


def scattered(source, count=1_000):
    size = source.native.size
    for index in range(count):
        at = (index * 7919) % size
        source.splice(at, at, '#')


EDITS = {'type a word': typed, 'delete a line': deleted, 'two edits far apart': apart, 'type, undo': typed_undone,
         'delete a line, undo': deleted_undone, 'overlapping edits': overlapping, '2,000 letters': many,
         '1,000 scattered': scattered}


def timed(call, times=5):
    """(result, median milliseconds)"""
    took = []
    for _ in range(times):
        start = time.perf_counter()
        result = call()
        took.append((time.perf_counter() - start) * 1e3)
    return result, statistics.median(took)


def compare(old, new, entries):
    """{method: (regions or None, whether they rebuild `new`, share of the text covered, milliseconds)}"""
    methods = {'log': lambda: regions(old, entries()), 'differ': lambda: regions_by_differ(old, new),
               'lines': lambda: regions_by_lines(old, new), 'within': lambda: regions_within(old, new)}
    rows = {}
    for name, method in methods.items():
        found, took = timed(method)
        held = found is not None and rebuilds(old, new, found)
        covered = sum(b - a + d - c for a, b, c, d in found or ()) / max(1, len(old) + len(new))
        rows[name] = found, held, covered, took
    return rows


def until(check, seconds=5.):
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() > end:
            raise TimeoutError
        time.sleep(.001)


def git(folder, *arguments):
    subprocess.run(['git', '-C', str(folder), '-c', 'user.name=test', '-c', 'user.email=test@example.com', *arguments],
                   check=True, capture_output=True, close_fds=False)


def from_disk(folder, text):
    """(old, new, entries) of a file two lines of which another program changed."""
    path = Path(folder) / 'outside.py'
    path.write_text(text)
    file = opened(path)
    old, version = file.text, file.head
    other = Source(text, path='')
    apart(other)
    fresh = path.with_name('outside.tmp')
    fresh.write_text(other.text)
    os.replace(fresh, path)
    until(lambda: file.text == other.text)
    return old, file.text, lambda: file.since(version)


def launches(folder):
    """{case: (launch text, text the live log starts from, error)} in repositories made in `folder`."""
    found = {}

    def repository(name, attributes='', ignored=''):
        root = Path(folder) / name
        root.mkdir()
        git(root, 'init', '-q')
        (root / '.gitattributes').write_text(attributes)
        (root / '.gitignore').write_text(ignored)
        (root / 'other.py').write_text('B = 1\n')
        return root, root / 'code.py'

    def keep(name, live, path):
        launch = Source(path, at='launch').file
        found[name] = launch.text, live, launch.error

    root, path = repository('same')
    path.write_text('A = 1\n')
    file = Source(path).file
    live = file.text
    capture(str(path)).done.wait()
    file.splice(4, 5, '2')
    flush()
    keep('opened first, then edited', live, path)

    root, path = repository('later')
    path.write_text('A = 1\n')
    Source(root / 'other.py')
    capture(str(path)).done.wait()
    path.write_text('A = 2\n')
    keep('changed on disk between capture and open', Source(path).file.text, path)

    root, path = repository('early')
    path.write_text('A = 1\n')
    file = opened(path)
    live = file.text
    file.splice(4, 5, '2')
    flush()
    keep('edited before the capture', live, path)

    root, path = repository('endings', attributes='* text=auto\n')
    path.write_bytes(b'A = 1\r\n')
    file = Source(path).file
    live = file.text
    capture(str(path)).done.wait()
    file.splice(4, 5, '2')
    flush()
    keep('CRLF under text=auto', live, path)

    root, path = repository('ignored', ignored='code.py\n')
    path.write_text('A = 1\n')
    file = Source(path).file
    live = file.text
    capture(str(path)).done.wait()
    file.splice(4, 5, '2')
    flush()
    keep('ignored by git, then edited', live, path)
    return found


def show(title, rows):
    print(title)
    for name, (found, held, covered, took) in rows.items():
        count = 'none' if found is None else len(found)
        print(f'    {name:7} regions {count!s:>5}   rebuilds {held!s:5}   covers {covered:8.3%}   {took:9.3f} ms')


def main():
    for name, text in (('sample', SAMPLE.read_text()), ('10,000 lines', synthetic())):
        for title, edit in EDITS.items():
            source = Source(text, path='')         # a private buffer: the sample on disk stays as it is
            old, version = source.text, source.head
            edit(source)
            show(f'{name}: {title}', compare(old, source.text, lambda: source.since(version)))
            if source.since(version) is None:
                print(f'    the log starts at version {source.base} of {source.head}, LOG {LOG}')
        with tempfile.TemporaryDirectory() as folder:
            show(f'{name}: two changes from disk', compare(*from_disk(folder, text)))
    before, now = Source(WORKING, at='HEAD~1').file, Source(WORKING).file
    show(f'HEAD~1 and {WORKING.name}', compare(before.text, now.text, lambda: now.since(before.head)))
    text, other = synthetic(), Source(synthetic(), path='')
    apart(other)
    new = other.text
    kept = Source(text, path='').native
    print(f'10,000 lines: native.differ alone {timed(lambda: kept.differ(new))[1]:.3f} ms, '
          f'lines without autojunk {timed(lambda: regions_by_lines(text, new, False))[1]:.3f} ms')
    with tempfile.TemporaryDirectory() as folder:
        for name, (launch, live, error) in launches(folder).items():
            print(f'launch, {name}: {launch == live}   launch {launch!r}   live log starts from {live!r}   {error or ""}')


if __name__ == '__main__':
    main()
