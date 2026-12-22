"""Recorded Hub shapes only. No local files, credentials or server needed."""
import io
from pathlib import Path

import pytest

from examples.hub_hunks import Sample, pages
from meltygui import Source
from meltygui.model import hub_live
from meltygui.model.hub_model import Hub, Message, _transcript
from meltygui.model.hub_patch import hunks


def test_rich_rows_precede_diff_and_keep_gaps_and_whitespace():
    patch, = hunks(dict(path='/private/check.py', diff='-ignored\n+incorrect', rows=[
        ['hunk', 0, 0, '@@ -41,3 +74,3 @@ def check():', []],
        ['ctx', 41, 74, '    if ok:', [], True, 'extra'],
        ['del', 42, 0, '\treturn False  ', []],
        ['add', 0, 75, '\treturn True', []],
        ['ctx', 45, 78, '', []],
    ]))
    old, new = patch.before, patch.after
    assert old.source.text == '    if ok:\n\treturn False  \n'
    assert new.source.text == '    if ok:\n\treturn True\n'
    assert old.numbers == (41, 42, 45) and new.numbers == (74, 75, 78)
    assert new.changed == old.changed == (1,)
    assert patch.heading == 'def check():'
    assert new.language == 'python' and new.source.path == 'check.py'
    assert old.source is old.source and old.source is not new.source


def test_unified_splits_ranges_ignores_headers_and_handles_marker_text():
    first, second = hunks(dict(path='calc.rs', diff=r"""--- a/calc.rs
+++ b/calc.rs
@@ -8 +10,2 @@
--- old
+++ new
+next
@@ -20,2 +23 @@
 stay
-gone
\ No newline at end of file"""))
    assert first.before.source.text == '-- old' and first.after.source.text == '++ new\nnext'
    assert first.after.numbers == (10, 11) and first.after.language == 'rust'
    assert second.before.numbers == (20, 21) and second.after.numbers == (23,)
    assert second.after.source.text == 'stay' and not second.note


def test_no_real_path_resolution_for_code_or_empty_side(tmp_path):
    path = tmp_path / 'never_open.py'
    add, = hunks(dict(path=str(path), diff=f'@@ -0,0 +1 @@\n+{path}'))
    assert add.before is None and type(add.after.source) is Source
    assert add.after.source.text == str(path)
    add.after.source.put('changed')
    assert not path.exists()
    remove, = hunks(dict(path='a.ts', diff='-code', reconstructed=True, line_number_basis='snippet',
                         execution_uncertain=True, truncated=True))
    assert remove.after is None and remove.before.numbers == (None,)
    assert remove.before.language == 'typescript'
    assert remove.note == 'Reconstructed, snippet, Application unconfirmed, Truncated'
    missing, = hunks({})
    assert not missing.before and not missing.after and 'No code' in missing.note


def test_shared_indexes_and_separate_prose():
    hub = Hub(_feed=Sample(10))
    chat = hub.chats.find('WEATHER studio gust')[0]
    assert hub.projects['Weather'] is chat.project
    assert chat.project.chats[0] is hub.computers['Studio'][0] is chat
    assert hub.chats.where(lambda c: c.starred)[0] is chat
    assert chat.source is chat.source and 'hourly chart' in chat.source.text
    assert 'yield hour' not in chat.source.text
    assert 'yield hour' in chat.work[0].hunks[0].after.source.text
    assert chat.messages[0] is chat.answer['timeline'][0]
    assert len(pages(chat.answer['timeline'], 'PEAK')[0]) == 4
    assert not pages(chat.answer['timeline'], 'absent')
    hub.close()


def test_interleave_and_page_across_activities():
    files = [dict(path=f'{i}.py', diff='+x') for i in range(10)]
    answer = _transcript(dict(messages=[dict(role='assistant', text='Done', timestamp='b', order=1),
                                        dict(role='user', text='Edit', timestamp='a', order=1)],
                              activities=[dict(id='edit', kind='edit', order=2, timestamp='a', files=files)]))
    first, last = pages(answer['timeline'], '')
    assert isinstance(first[0], Message) and first[0].text == 'Edit'
    assert first[-1][2].path == '7.py' and last[0][2].path == '8.py'
    assert last[-1].text == 'Done'


def test_path_search_does_not_move_the_editor(monkeypatch):
    from examples import hub_hunks
    old, = hunks(dict(path='hub_model.py', diff='-# Hub\n+from hub_model import Hub'))
    terms = []
    monkeypatch.setattr(hub_hunks, 'draw_editor', lambda source, **kw: terms.append(kw['search']))
    for query in ('hub_model.py', 'Hub', 'model'):
        hub_hunks.show(old.before, 'old', 120, 0, 400, query)
    assert terms == ['', 'Hub', '']


def test_long_conversation_keeps_adjacent_messages():
    messages = [dict(role='assistant', text=str(i), order=i) for i in range(100)]
    timeline = _transcript(dict(messages=messages, activities=[
        dict(kind='edit', order=100, files=[dict(path='example.py', diff='+x')])]))['timeline']
    page, = pages(timeline, '')
    assert [row.text for row in page if isinstance(row, Message)] == ['98', '99']


def test_only_get_live_and_private_config(monkeypatch, tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    feed = hub_live.Feed(10)
    assert feed.config == Path.home() / '.config' / 'thermostat-remote'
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
            return Reply((f'{feed.listing}\t{{"tag":"abc","conversations":[]}}\n'
                          f'\t{{}}\n{feed.listing}\t{{"unchanged":true}}\n').encode())

        def close(self):
            pass

    monkeypatch.setattr(hub_live, '_connect', lambda config: Connection())
    with pytest.raises(ConnectionError):
        feed._stream({feed.listing: ''})
    [(method, url)] = requests
    assert method == 'GET' and url.startswith('/api/live?')
    assert feed.latest.version == 1
