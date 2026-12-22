"""`Thread` and `Change` (model/hub_thread.py): Hub's edit rows parsed into real `Source`s, on made up
diffs and on the offline `Sample(story=True)`. Nothing reaches a real Hub or a file, nothing waits on a timer."""
import os

import pytest

from meltygui import Hub, Source
from meltygui.model.hub_sample import CLOCK, MINUTES, ROOT, WOKEN, Sample, edited
from meltygui.model.hub_thread import ADD, DEL, GAP, Change, Row, changes, language, matching, parse, recorded, said

DIFF = '''diff --git a/pkg/mod.py b/pkg/mod.py
index 1111111..2222222 100644
--- a/pkg/mod.py
+++ b/pkg/mod.py
@@ -1,4 +1,4 @@
 import os
-import sys
+import json
 
 --- a rule, not a header
@@ -20,3 +20,4 @@ def later():
     pass
+    return 1
 
 # end
\\ No newline at end of file
'''


@pytest.fixture
def hub():
    made = Hub(Sample(story=True), cache=False).wait()
    yield made
    made.close()


def test_a_unified_diff_is_rows_with_both_files_line_numbers():
    rows = parse(DIFF)
    assert [row.kind for row in rows] == ['hunk', 'ctx', 'del', 'add', 'ctx', 'ctx', 'hunk', 'ctx', 'add', 'ctx', 'ctx']
    assert rows[2] == Row('del', 2, None, 'import sys') and rows[3] == Row('add', None, 2, 'import json')
    assert rows[5] == Row('ctx', 4, 4, '--- a rule, not a header')        # inside a hunk a line may start like a header
    assert rows[6] == Row('hunk', 20, 20, 'def later():') and rows[8] == Row('add', None, 21, '    return 1')
    assert rows[-1] == Row('ctx', 22, 23, '# end')


def test_a_diff_without_positions_and_hubs_own_rows_still_read():
    rows = parse('--- a/x.sh\n+++ b/x.sh\n-old\n+new\n same')
    assert rows == [Row('del', None, None, 'old'), Row('add', None, None, 'new'), Row('ctx', None, None, 'same')]
    assert recorded([['hunk', '@@ -3,2 +3,2 @@ top'], ['ctx', 'a'], ['del', 'b'], ['add', 'c']]) == [
        Row('hunk', 3, 3, 'top'), Row('ctx', 3, 3, 'a'), Row('del', 4, None, 'b'), Row('add', None, 4, 'c')]
    assert recorded([['add', 7, 'x'], ['ctx', 8, 9, 'y'], ['meta', 'skipped']]) == [Row('add', None, 7, 'x'), Row('ctx', 8, 9, 'y')]
    # As Hub sends them: numbers, the text, its spans, and more after those.
    assert recorded([['hunk', 0, 0, '@@ -49,7 +49,7 @@', []], ['ctx', 49, 49, 'same', [[0, 4, 'k']], 'extra', 3], ['del', 50, 0, 'old', []],
                     ['add', 0, 50, 'new', []]]) == [Row('hunk', 49, 49, ''), Row('ctx', 49, 49, 'same'), Row('del', 50, None, 'old'), Row('add', None, 50, 'new')]
    assert Change({'path': 'x.py', 'rows': [['add', 'only rows']]}).after.text == 'only rows'
    assert Change({'path': 'x.py'}).diff is None and Change({'path': 'x.py'}).summary == ''


def test_a_change_is_before_after_and_diff_as_sources():
    change = Change(edited('dock/clock.py', CLOCK, WOKEN), chat='local:abc')
    assert (change.kind, change.language, change.added, change.removed, change.first) == ('update', 'python', 11, 10, 4)
    before, after, diff = change.before, change.after, change.diff
    old, new = CLOCK.splitlines(), WOKEN.splitlines()
    # Every line a side shows is the file's line at the number beside it.
    assert all(old[number - 1] == line for number, line in zip(before.numbers, before.text.split('\n')) if number)
    assert all(new[number - 1] == line for number, line in zip(after.numbers, after.text.split('\n')) if number)
    assert [new[after.numbers[line] - 1] for line in after.changed][:2] == ['    def __init__(self, zone=None, wake=None):', '        self.wake = wake']
    assert len(after.changed) == 11 and len(before.changed) == 10 and len(diff.changed) == 21
    assert {color for _, color in diff.bands} == {ADD, DEL, GAP} and None in diff.numbers
    gap = next(line for line, color in after.bands if color is GAP)
    assert after.numbers[gap] is None and after.numbers[gap + 1] > after.numbers[gap - 1] + 1      # a jump between two hunks
    # Real, separate Sources, made once: text in memory under a name that is no file anywhere.
    assert type(after.source) is Source and after.source is change.after.source is not before.source
    assert after.source.text == after.text and after.source.path.endswith('/after/dock/clock.py')
    assert not os.path.exists(after.source.path) and ROOT not in after.source.path
    assert len(after.marks['change']) == len(after.bands) and after.marks is after.marks


def test_new_deleted_cut_and_rebuilt_files():
    new, gone = Change(edited('a/new.rs', '', 'fn main() {}\n')), Change(edited('a/old.md', '# Old\n\ntext\n', ''))
    assert new.kind == 'add' and new.before is None and new.after.numbers == [1] and new.language == 'rust'
    assert gone.kind == 'delete' and gone.after is None and gone.before.numbers == [1, 2, 3] and gone.summary == 'deleted, -3'
    cut = Change(edited('big.py', '', 'x = 1\n' * 500, cut=40))
    assert cut.truncated and cut.added == 37 and cut.summary == 'new file, +37, cut short by Hub'
    rebuilt = Change(edited('dock/clock.py', WOKEN, MINUTES, reconstructed=True, line_number_basis='estimated', execution_uncertain=True))
    assert rebuilt.notes == ['rebuilt from the command', 'may not have run', 'line numbers: estimated']


def test_a_command_that_edited_gives_changes_too():
    found = changes({'id': 'call-1', 'kind': 'command', 'command_parts': [{}, {'files': [edited('a.py', 'a\n', 'b\n')]}]})
    assert [change.key for change in found] == ['call-1/1#0'] and found[0].after.text == 'b'


def test_a_reply_is_prose_and_code():
    parts = said('Before.\n\n```python\nx = 1\ny = 2\n```\n\nBetween `inline`.\n```\nplain\n```\nAfter.')
    assert parts == [('text', 'Before.'), ('code', ('python', 'x = 1\ny = 2')), ('text', 'Between `inline`.'),
                     ('code', ('text', 'plain')), ('text', 'After.')]
    assert said('') == [] and said('No code.') == [('text', 'No code.')]
    assert (language('a/b.PY'), language('README.md'), language('Makefile'), language('py')) == ('python', 'markdown', 'makefile', 'python')


def test_the_thread_reads_in_order_with_its_changes_where_they_happened(hub):
    chat = hub.chats[0].wait()
    thread = chat.thread
    assert chat.title == 'The dock repaints when idle' and thread is chat.thread
    kinds = [row.kind for row in thread.rows]
    assert kinds[:7] == ['head', 'text', 'steps', 'head', 'text', 'change', 'change'] and kinds.count('code') == 1
    assert [change.name for change in thread.changes] == ['dock/clock.py', 'tests/test_clock.py', 'dock/poller.py', 'CHANGELOG.md',
                                                           'dock/clock.py', 'dock/zones.py']
    assert [change.index for change in thread.changes] == list(range(6)) and (thread.added, thread.removed) == (62, 28)
    assert thread.files['dock/clock.py'] == [thread.changes[0], thread.changes[4]]
    edit = next(step for step in chat.work if step.kind == 'edit')
    assert edit.changes == [thread.changes[0]] and edit.changes[0].after.source is thread.changes[0].after.source
    code = next(row for row in thread.rows if row.kind == 'code')
    assert code.value[0] == 'python' and type(code.value[1]) is Source and code.value[1].text.startswith('changed, self.shown')
    assert 'draw_any' not in chat._names() and chat._names()[-2:] == ['messages', 'work']      # what draw_any(hub) shows is as it was


def test_the_thread_follows_the_conversation_and_keeps_its_sources(hub):
    chat = hub.chats[0].wait()
    thread = chat.thread
    rows, held, source = thread.rows, thread.changes[0], thread.changes[0].after.source
    assert thread.rows is rows                  # the same list while nothing changed
    for _ in range(3):                          # a question, a read, an edit
        hub.link.tick()
    hub.wait(lambda: len(chat.work._sync()) == 11)
    assert thread.rows is not rows and len(thread.changes) == 7
    assert thread.changes[0] is held and held.after.source is source
    assert thread.changes[-1].name == 'dock/clock.py' and "if self.zone == '':" in thread.changes[-1].after.text


def test_find_reads_prose_code_and_changed_lines(hub):
    chat = hub.chats[0].wait()
    found = chat.thread.find('dock.after')
    assert [row.kind for row in found] == ['change'] and found[0].value is chat.thread.changes[0]
    assert {row.kind for row in chat.thread.find('WAKE')} == {'text', 'code', 'change'}
    assert [row.value.name for row in chat.thread.find('zones.py') if row.kind == 'change'] == ['dock/zones.py']
    assert chat.thread.find('no such words') == []
    assert [chat.title for chat in matching(hub.chats, 'dock mini REPAINTS')] == ['The dock repaints when idle']
    assert matching(hub.chats, '') == list(hub.chats) and matching(hub.chats, 'zzz') == []


def test_a_chat_without_edits_and_one_hub_refuses(hub):
    plain = hub.chats[1].wait()
    assert plain.thread.changes == [] and plain.thread.files == {} and plain.thread.rows[0].kind == 'head'
    refused = hub.chats['Owned by another profile'].wait()
    assert [(row.kind, row.text) for row in refused.thread.rows] == [('steps', 'Conversation unavailable for this account.')]
