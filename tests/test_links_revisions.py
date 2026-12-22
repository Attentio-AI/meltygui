"""What relates two revisions of a text (links_revisions_probe.py): where the log, the native differ
and difflib agree, and where each gives a wrong, missing or coarse answer."""
import random

import pytest

import links_revisions_probe as probe
from links_revisions_probe import rebuilds, regions, regions_by_differ, regions_by_lines, regions_within
from meltygui.model.source_file_model import flush, opened
from meltygui.model.source_model import Source

OLD = 'a = 1\nb = 2\nc = 3\nd = 4\n'
BY_TEXT = regions_by_differ, regions_by_lines, regions_within


def edited(*splices, text=OLD):
    source = Source(text, path='')
    for splice in splices:
        source.splice(*splice)
    return source


@pytest.mark.parametrize('splices, found', [
    ([(5, 5, '0'), (6, 6, '0')], [(5, 5, 5, 7)]),                          # typing: one addition
    ([(6, 12, '')], [(6, 12, 6, 6)]),                                      # a line deleted
    ([(4, 5, '9'), (22, 23, '8')], [(4, 5, 4, 5), (22, 23, 22, 23)]),      # apart: two changes
    ([(22, 23, '88'), (4, 5, '')], [(4, 5, 4, 4), (22, 23, 21, 23)]),      # the later edit moves the earlier one
    ([(6, 6, 'xyz'), (4, 8, '')], [(4, 6, 4, 5)]),                         # over the start of an addition
    ([(6, 6, 'xyz'), (6, 9, '')], []),                                     # an addition undone
])
def test_the_log_composes(splices, found):
    source = edited(*splices)
    assert regions(OLD, source.since(0)) == found and rebuilds(OLD, source.text, found)


def test_every_method_rebuilds_the_new_text():
    dice = random.Random(4)
    for _ in range(150):
        text = ''.join(dice.choice('ab\né🙂') for _ in range(dice.randrange(60)))
        source = Source(text, path='')
        for _ in range(dice.randrange(12)):
            low = dice.randint(0, source.native.size)
            high = min(source.native.size, low + dice.choice((0, 0, 1, 7)))
            source.splice(low, high, ''.join(dice.choice('xy\n🙂') for _ in range(dice.choice((0, 1, 5)))))
        new = source.text
        for found in (regions(text, source.since(0)), *(method(text, new) for method in BY_TEXT)):
            assert rebuilds(text, new, found)


def test_the_log_reports_an_undone_deletion():
    source = edited((6, 12, ''), (6, 6, 'b = 2\n'))
    assert source.text == OLD and regions(OLD, source.since(0)) == [(6, 12, 6, 12)]
    assert all(method(OLD, source.text) == [] for method in BY_TEXT)


def test_the_log_ends():
    source = edited()
    probe.many(source)
    assert source.base > 0 and source.since(0) is None and regions(OLD, source.since(0)) is None
    assert all(rebuilds(OLD, source.text, method(OLD, source.text)) for method in BY_TEXT)


def test_the_differ_spans_what_did_not_change():
    source = edited((4, 5, '9'), (22, 23, '8'))
    assert regions_by_differ(OLD, source.text) == [(4, 23, 4, 23)]
    assert len(regions_by_lines(OLD, source.text)) == len(regions_within(OLD, source.text)) == 2


def test_difflib_drops_lines_that_repeat():
    old, new = 'x\n' + '\n' * 300, '\n' * 300
    assert regions_by_lines(old, new) == [(0, 302, 0, 300)]
    assert regions_by_lines(old, new, autojunk=False) == regions_within(old, new) == [(0, 2, 0, 0)]


def test_a_change_from_disk_is_one_splice(tmp_path):
    old, new, entries = probe.from_disk(tmp_path, probe.SAMPLE.read_text())
    assert len(entries()) == 1 and regions(old, entries()) == regions_by_differ(old, new)
    assert len(regions_by_lines(old, new)) == 2


def test_no_log_relates_a_commit(tmp_path):
    path = tmp_path / 'code.py'
    probe.git(tmp_path, 'init', '-q')
    for text in (OLD, OLD.replace('b = 2\n', '')):
        path.write_text(text)
        probe.git(tmp_path, 'add', '.')
        probe.git(tmp_path, 'commit', '-q', '-m', 'code')
    before, now = Source(path, at='HEAD~1').file, Source(path).file
    old, new = before.text, now.text
    assert old == OLD != new and before.head == now.head == 1
    assert now.since(before.head) == [] and not rebuilds(old, new, [])      # "nothing differs"
    assert all(method(old, new) == [(6, 12, 6, 6)] for method in BY_TEXT)


def test_the_launch_text_is_not_always_where_the_live_log_starts(tmp_path):
    found = {name: launch == live for name, (launch, live, _) in probe.launches(tmp_path).items()}
    assert found == {'opened first, then edited': True, 'changed on disk between capture and open': False,
                     'edited before the capture': False, 'CRLF under text=auto': False, 'ignored by git, then edited': False}


def test_an_edit_made_while_the_capture_runs_is_in_the_launch_text(tmp_path, monkeypatch):
    import threading
    from meltygui.model import source_version_model as versions
    edited, git = threading.Event(), versions.git
    monkeypatch.setattr(versions, 'git', lambda *arguments, **how: edited.wait(5) and git(*arguments, **how))
    probe.git(tmp_path, 'init', '-q')
    path = tmp_path / 'code.py'
    path.write_text('A = 1\n')
    file = Source(path).file                # starts the capture
    assert file.text == 'A = 1\n'
    file.splice(4, 5, '2')
    flush()
    edited.set()
    assert Source(path, at='launch').text == 'A = 2\n' and opened(path) is file and len(file.since(1)) == 1
