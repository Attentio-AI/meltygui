"""Hub edits as live Sources: parsing, both sides, local experiments, live identity, the views. Offline."""
import io
import json
import os
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest

from examples.hub_lenses import PRESET, RAISED, Sample, bubble, change, talk
from meltygui import Hub, Source
from meltygui.model import hub_live
from meltygui.model.hub_edits import ROOT, Edit, Line, between, lines, parse
from meltygui.model.hub_model import Message, _transcript
from meltygui.rust import draw_any
from meltygui.view.common.dict_view import Tree

DIFF = '''--- a/x.py
+++ b/x.py
@@ -3,4 +3,5 @@
 keep
-old
+new
+more

 last
\\ No newline at end of file
@@ -40,2 +41,2 @@ def far():
-    a = 1
+    a = 2
     b
'''


@pytest.fixture
def chat():
    hub = Hub(_feed=Sample(10))
    yield hub.chats['Keep the sun above white']
    hub.close()


def test_parse_numbers_each_side_and_marks_the_gap():
    found = parse(DIFF)
    assert found[:4] == [Line('ctx', 3, 3, 'keep'), Line('del', 4, None, 'old'), Line('add', None, 4, 'new'), Line('add', None, 5, 'more')]
    assert found[4:6] == [Line('ctx', 5, 6, ''), Line('ctx', 6, 7, 'last')]
    assert found[6:] == [Line('gap', None, None, ''), Line('del', 40, None, '    a = 1'), Line('add', None, 41, '    a = 2'),
                         Line('ctx', 41, 42, '    b')]


def test_a_fragment_without_a_header_counts_from_one():
    assert parse('-a\n+b\n c') == [Line('del', 1, None, 'a'), Line('add', None, 1, 'b'), Line('ctx', 2, 2, 'c')]
    assert parse('') == []


def test_rows_agree_with_the_diff_and_broken_rows_fall_back_to_it():
    rows = [['hunk', 0, 0, '@@ -3,2 +3,2 @@'], ['ctx', 3, 3, 'keep', []], ['del', 4, 0, 'old'], ['add', 0, 4, 'new'],
            ['hunk', 0, 0, '@@'], ['add', 0, 9, 'far']]
    found = lines({'rows': rows})
    assert found == [Line('ctx', 3, 3, 'keep'), Line('del', 4, None, 'old'), Line('add', None, 4, 'new'),
                     Line('gap', None, None, ''), Line('add', None, 9, 'far')]
    assert lines({'rows': [['add', 'new']], 'diff': '+new'}) == [Line('add', None, 1, 'new')]
    assert lines({}) == []


def test_both_sides_are_the_files_own_lines(chat):
    edit = chat.edits[0]
    assert (edit.path, edit.kind, edit.language, edit.added, edit.removed) == ('examples/glass_preset.py', 'update', 'python', 5, 2)
    for lens, whole in (('Before', PRESET), ('After', RAISED)):
        text, numbers = edit.side(lens)
        file = whole.splitlines()
        assert len(numbers) == text.count('\n') + 1 and None in numbers       # two hunks, a gap
        assert all(file[number - 1] == line for number, line in zip(numbers, text.split('\n')) if number)
    assert len(edit.numbers('Diff')) == len(edit.lines) == edit.diff.text.count('\n') + 1
    assert len(edit.marks('Diff')) == 2 * (edit.added + edit.removed) and len(edit.marks('Before')) == 2 * edit.removed


def test_sources_are_real_and_name_no_local_file(chat):
    edit = chat.edits[0]
    assert type(edit.after) is Source and edit.after is edit.after and edit.after is not edit.before
    assert edit.after.path.startswith(ROOT + '/') and edit.after.path.endswith('/examples/glass_preset.py')
    assert not os.path.exists(ROOT) and not os.path.exists(edit.after.path)
    assert chat.source.path.startswith(ROOT) and '## You' in chat.source.text and '- examples/glass_preset.py' in chat.source.text


def test_an_experiment_shows_in_the_diff_and_is_taken_back(chat):
    edit = chat.edits[0]
    sent, numbers = edit.diff.text, edit.numbers('Diff')
    assert not edit.changed
    assert edit.after['Dusk']['highlight'] == 2.4          # the same Source as keys and values
    edit.after['Dusk']['highlight'] = 3.5
    assert edit.changed and 'highlight = 3.5' in edit.after.text
    assert 'highlight = 3.5' in edit.diff.text and 'highlight = 2.4' not in edit.diff.text
    assert edit.numbers('Diff') == numbers                 # as many lines: each keeps its file line
    edit.after.put(edit.after.text + '\nextra = 1')
    assert len(edit.numbers('Diff')) == edit.diff.text.count('\n') + 1
    assert edit.diff.text.endswith('extra = 1') and edit.numbers('Diff')[-1] is None
    assert edit.before.text == edit.side('Before')[0]      # the other side is never touched
    edit.reset()
    assert not edit.changed and edit.diff.text == sent and edit.numbers('Diff') is numbers
    assert not os.path.exists(edit.after.path)


def test_between_numbers_by_position():
    assert between(['a', 'b'], ['a', 'c', 'd']) == [Line('ctx', 0, 0, 'a'), Line('del', 1, None, 'b'),
                                                    Line('add', None, 1, 'c'), Line('add', None, 2, 'd')]


def test_added_deleted_reconstructed_and_command_files(chat):
    added, deleted, guide = chat.edits[1:4]
    assert added.kind == 'add' and added.whole and added.before.text == '' and added.numbers('After') == list(range(1, 14))
    assert deleted.kind == 'delete' and deleted.after.text == '' and deleted.before.text.startswith('def clip')
    assert guide.reconstructed and guide.basis == 'fragment' and guide.language == 'markdown'
    assert 'reconstructed' in guide.label and 'lines fragment' in guide.label
    cut = dict(change('a.py', 'x = 1\n', 'x = 2\n'), truncated=True, execution_uncertain=True)
    command = dict(id='c', kind='command', timestamp='2026-12-20T10:00:00Z', command_parts=[dict(files=[cut]), dict(files=[{'path': 'read.py'}])])
    [edit] = _transcript(dict(id='t', activities=[command]))['edits']
    assert edit.truncated and edit.uncertain and not edit.whole and 'truncated' in edit.label and 'may not have run' in edit.label


def test_timeline_search_and_identity_through_a_live_update(chat):
    kinds = [type(entry) for entry in chat.timeline]
    assert kinds == [Message, Message, Edit, Edit, Edit, Edit, Message]
    first = chat.edits[0]
    first.after['Dusk']['highlight'] = 9.0
    assert [edit.path for edit in chat.edits.find('rolloff')] == ['examples/glass_preset.py', 'docs/GLASS.md']
    assert not chat.edits.find('nothing like this')
    feed = chat._feed
    feed.updated = True
    feed.show()
    assert chat.edits[0] is first and first.changed        # the experiment outlives the answer
    assert len(chat.edits) == 5 and [type(entry) for entry in chat.timeline][-3:] == [Message, Edit, Message]
    history = chat.edits.group_by('path')['examples/glass_preset.py']
    assert len(history) == 2 and 'highlight = 3.0' in history[1].after.text
    assert list(chat.edits.where(lambda edit: edit.kind == 'delete')) == [chat.edits[2]]


def test_missing_and_empty_conversations():
    hub = Hub(_feed=Sample(10))
    empty = hub.chats['Keep the picker open']
    assert not empty.edits and not empty.timeline and empty.edits.group_by() == {} and empty.source.text.startswith('# Keep')
    answer = _transcript({'activities': [{'kind': 'edit'}, {'kind': 'edit', 'files': [{'path': 'a'}, None]}]})
    assert not answer['edits'] and 'Edits' not in answer['lines']
    hub.close()


def test_stream_only_reads(monkeypatch):
    feed = hub_live.Feed(10)
    topics = {feed.listing: ''}
    requests = []

    class Reply(io.BytesIO):
        status = 200

    class Connection:
        sock = None

        def connect(self):
            pass

        def request(self, method, url):
            requests.append((method, url))

        def getresponse(self):
            return Reply(f'{feed.listing}\t{{"tag":"abc","conversations":[]}}\n\t{{}}\n'.encode())

        def close(self):
            pass

    monkeypatch.setattr(hub_live, '_connect', lambda config: Connection())
    with pytest.raises(ConnectionError):
        feed._stream(topics)
    [(method, url)] = requests
    assert method == 'GET' and urlsplit(url).path == '/api/live'
    assert json.loads(parse_qs(urlsplit(url).query)['topics'][0]) == topics


def test_views_draw_follow_a_live_update_and_settle(chat):
    from editor_host import Host
    host = Host(talk, input_value=chat, width=900, height=700)
    try:
        for _ in range(4):
            host.frame()
        feed = chat._feed
        feed.updated = True
        worker = Thread(target=feed.show)
        worker.start()
        worker.join()
        for _ in range(6):
            host.frame()
        assert len(chat.edits) == 5
        runs = host.cache.executor.runs
        for _ in range(30):
            host.frame()
        assert runs == host.cache.executor.runs             # nothing runs when idle
    finally:
        host.close()


def test_a_bubble_draws_each_lens_and_the_inspector_opens_edits(chat):
    from editor_host import Host
    edit = chat.edits[0]
    for lens in ('Diff', 'Before', 'After'):
        host = Host(bubble, input_value=edit, lens=lens, values=True, width=700, height=600)
        try:
            host.frame()
        finally:
            host.close()
    tree = Tree()
    tree.flipped = [('Chats',), ('Chats', 'local:glass'), ('Chats', 'local:glass', 'Edits')]
    host = Host(draw_any, input_value=chat._hub, tree=tree, width=800, height=600)
    try:
        host.frame()
        host.frame()
        rows = tree.rows.top.open[1].open[0].open[1]
        assert rows.value.__class__.__name__ == '_EditRows' and len(rows.keys) == 4
    finally:
        host.close()
