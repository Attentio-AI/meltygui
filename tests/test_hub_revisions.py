"""Offline coverage of the two Hub diff formats, indexes and revision navigation."""
from pathlib import Path

from examples.hub_revisions import Sample, _context
from meltygui import Source
from meltygui.model.hub_live import Feed
from meltygui.model.hub_model import Hub
from meltygui.model.hub_revisions import transcript


def parsed(**file):
    activity = dict(id='edit', kind='edit', files=[{'path': 'sub/model.py', **file}])
    return transcript(dict(activities=[activity]))['revisions'][0]


def test_rows_take_precedence_preserve_extra_context_and_line_numbers():
    rev = parsed(rows=[['hunk', 0, 0, '@@ -70,2 +90,2 @@ score', []],
                       ['ctx', 70, 90, 'def score():', [], {}, True],
                       ['del', 71, 0, '    return 1'], ['add', 0, 91, '    return 2']],
                 diff='@@ -7 +8 @@\n-decoy\n+ignored')
    h, = rev.hunks
    assert h.before.numbers == (70, 71) and h.after.numbers == (90, 91)
    assert h.before.changed == h.after.changed == (1,)
    assert h.after.source is h.after.source
    assert type(h.after.source) is Source
    assert h.after.source.text == 'def score():\n    return 2'
    assert h.before.source.text == 'def score():\n    return 1'
    assert h.before.language == 'python'
    assert rev.counts == (1, 1)


def test_unified_hunks_keep_blank_lines_and_header_like_code():
    rev = parsed(diff='--- old\n+++ new\n@@ -7,2 +8,2 @@ f\n \n---a\n+++b\n'
                      '\\ No newline at end of file\n@@ -90 +105 @@\n-b\n+c\n')
    first, second = rev.hunks
    assert first.before.lines == ('', '--a') and first.after.lines == ('', '++b')
    assert first.after.numbers == (8, 9)
    assert second.before.numbers == (90,) and second.after.numbers == (105,)
    assert rev.counts == (2, 2)


def test_missing_added_deleted_and_reconstructed():
    assert not parsed().hunks
    rev = parsed(rows=[['add', 0, 0, 'x']], kind='add', truncated=True, reconstructed=True,
                 line_number_basis='relative', execution_uncertain=True)
    assert rev.hunks[0].after.numbers == (None,)
    assert not rev.hunks[0].before.lines
    assert all(word in rev.note for word in ('relative', 'uncertain', 'truncated', 'reconstructed'))
    deleted = parsed(diff='@@ -23 +22,0 @@\n-x\n', kind='delete')
    assert deleted.hunks[0].before.lines == ('x',) and not deleted.hunks[0].after.lines


def test_no_original_opened_and_no_execution(tmp_path):
    path = tmp_path / 'original.py'
    code = f'open({str(path)!r}, "w")'
    path.write_text('local')
    h, = parsed(path=str(path), diff=f'@@ -1 +1 @@\n-old\n+{code}').hunks
    assert h.after.source.path != str(path)
    assert h.after.source.text == code
    h.after.source.put('edit in memory')
    assert path.read_text() == 'local'


def test_interleave_and_disambiguate_equal_basenames():
    data = transcript(dict(messages=[dict(order=3, role='assistant', text='Finished'),
                                     dict(order=1, role='user', text='Start')],
                           activities=[dict(order=2, id='a', kind='edit',
                                            files=[dict(path='lib/a.rs'), dict(path='test/a.rs')])]))
    assert [r.position for r in data['revisions']] == [1, 1]
    assert [r.number for r in data['revisions']] == [1, 1]
    assert data['text'].index('Start') < data['text'].index('lib/a.rs') < data['text'].index('Finished')


def test_shared_history_search_context_and_live_update(monkeypatch, tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert Feed(10).config == Path.home() / '.config' / 'thermostat-remote'
    sample = Sample(10)
    hub = Hub(_feed=sample)
    chat = hub.chats.find('prism sunlight')[0]
    assert chat is hub.projects['Prism'][0] is hub.chats.where(lambda c: c.starred)[0]
    assert chat.files['prism/light.py'] == (chat.revisions[0], chat.revisions[1], chat.revisions[3])
    assert len(chat.work) == 4
    assert chat.revisions[2].hunks[0].after.numbers == (1, 2, 3)
    before, after = _context(chat, chat.revisions[1])
    assert before[0].role == 'user' and 'clips' in before[1].text and '2.4' in after[0].text
    source = chat.source
    assert 'prism/light.py' in source.text and 'def expose' not in source.text
    sample._publish('', chat._path, transcript(dict(messages=[dict(role='assistant', text='Changed')])))
    assert chat.source is source and 'Changed' in source.text and not chat.revisions
    assert not hub.chats['Moonrise'].messages
    chat.release()
    assert chat._path not in sample.watchers
    hub.close()


def test_find_removed_code_in_second_hunk_and_compare():
    from examples.hub_revisions import _compare
    rev = parsed(diff='@@ -7 +8 @@\n-one\n+two\n@@ -90 +105 @@\n-clamp()\n+lit\n')
    assert rev.match('CLAMP') == 1
    assert rev.match('model.py') == 0
    assert rev.match('not present') is None
    assert _compare(('same', 'old'), ('same', 'new', 'extra')) == ((1,), (1, 2))
