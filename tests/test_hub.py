"""Hub's read-only inspector and stream protocol, without a network connection."""
import io
import json
import pickle
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest

from meltygui import Hub, gui
from meltygui.model import hub_live
from meltygui.model.hub_edits import Line, lines, parse
from meltygui.model.hub_model import _transcript
from meltygui.rust import draw_any, draw_chat
from meltygui.view.common.chat_view import _list
from meltygui.view.common.dict_view import Rows, Tree
from editor_host import Host


class Sample(hub_live.Feed):
    """An in-memory Hub with a repeatable change, no connection or saved data."""
    def start(self, transcript):
        self.transcript = transcript
        self.updated = False
        self.show()

    def show(self):
        local = dict(project='MeltyGUI', computer='Studio', source_id='local', model='Opus')
        mini = dict(project='Garden', computer='Mini', source_id='mini', model='Codex')
        light = dict(local, id='glass', title='Light through glass' if not self.updated else 'Glass in sunlight',
                     turn_status='completed' if self.updated else 'running')
        beds = dict(mini, id='beds', title='Where to plant basil')
        rows = [light, beds] if self.updated else [beds, light]
        rows += [dict(local, id='shape', title='Resizing the timeline', model='Codex'),
                 dict(mini, id='rain', title='A rain gauge for the greenhouse'),
                 dict(local, id='picker', title='Keep the picker open')]
        self._publish('', self.listing, dict(conversations=rows, total=len(rows),
                                             stars=['mini:beds'], computers=[
                                                 dict(id='local', name='Studio'), dict(id='mini', name='Mini')]))
        for path in self.watchers:
            if path != self.listing:
                self.conversation(path)

    def watch(self, path):
        super().watch(path)
        if path not in self.latest.data:
            self.conversation(path)

    def conversation(self, path):
        key = parse_qs(urlsplit(path).query)['id'][0]
        texts = {
            'beds': ['Where would you plant basil?',
                     'Use the sunny edge of the south bed. Leave enough room to reach the tomatoes behind it.'],
            'glass': ['Can I keep highlights above white?', 'Yes. Keep the scene in linear Rec. 2020.',
                      'What happens in sunlight?'],
            'shape': ['Can we resize the timeline?', 'Drag its right edge. The playhead stays on the same frame.'],
            'rain': ['How much rain fell last week?', 'The gauge collected 1.3 inches.'],
            'picker': [],
        }[key]
        if key == 'glass' and self.updated:
            texts.append('The sunlit reflection reaches 2.4. Turn the exposure down to see its shape.')
        messages = [dict(role='assistant' if n % 2 else 'user', text=text,
                         timestamp=f'2026-12-20T10:3{n}:00Z') for n, text in enumerate(texts)]
        activities = []
        if key == 'glass':
            for i in range(2):
                file = dict(path='glass.py', diff=f'@@ -7 +7 @@\n-gain = {i}.0\n+gain = {i + 1}.0')
                activities.append(dict(kind='edit', files=[file], id=str(i), timestamp=f'2026-12-20T10:3{i}:01Z'))
        data = dict(id=key, messages=messages, activities=activities)
        self._publish('', path, self.transcript(data, self.latest.data.get(path)))


def test_config_is_independent_of_desktop(monkeypatch, tmp_path):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert hub_live.Feed(10).config == Path.home() / '.config' / 'thermostat-remote'


def test_same_project_path_on_two_computers():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    row = dict(project='Garden', project_root='/src/garden', id='a')
    studio = dict(row, source_id='local', computer='Studio')
    mini = dict(row, source_id='mini', computer='Mini')
    feed._publish('', feed.listing, dict(conversations=[studio, mini]))
    assert len(hub.projects) == 2
    assert len(set(map(str, hub.projects))) == 2
    held = hub.projects['mini:/src/garden']
    assert list(held.chats) == ['mini:a']
    assert hub.computers['Mini'].projects['Garden'] is held
    assert hub.chats['mini:a'].project is held
    with pytest.raises(KeyError, match='Ambiguous'):
        hub.projects['Garden']
    feed._publish('', feed.listing, dict(conversations=[mini]))
    assert hub.projects['Garden'] is held


def test_open_chat_moves_and_restores_by_identity():
    sample = Sample(10)
    hub = Hub(_feed=sample)
    rows = Rows(hub, 1, ())
    rows.flip(1)
    assert len(sample.watchers) == 1
    rows.flip(3)
    chat = hub.chats['Light through glass']
    assert len(sample.watchers) == 2
    saved = pickle.dumps(rows.flipped)
    assert b'Light through glass' not in saved
    sample.updated = True
    sample.show()
    rows.top = rows.check(rows.top)
    assert rows.top.open[1].open[0].value is chat
    rows = Rows(hub, 1, pickle.loads(saved))
    assert rows.top.open[1].open[0].value is chat
    assert chat.title == 'Glass in sunlight'
    rows.flip(2)
    assert len(sample.watchers) <= 2


def test_live_projections_and_messages():
    sample = Sample(10)
    hub = Hub(_feed=sample)
    working = hub.chats.where(lambda c: c.working)
    sunlight = hub.chats.find('sunlight OPUS')
    assert not sunlight
    models = working.group_by('model')
    opus = models['Opus']
    chat = opus[0]
    assert hub.projects['MeltyGUI'].chats[0] is hub.computers['Studio'].chats[0] is chat
    assert chat.computer is hub.projects['MeltyGUI'].computer
    assert chat is hub.running[0]
    assert chat.messages[-1].role == 'user'
    sample.updated = True
    sample.show()
    assert not working and not models and not opus
    assert sunlight[0] is chat
    assert hub.chats[0] is chat
    assert '2.4' in chat.messages[-1].text
    sample.updated = False
    sample.show()
    assert opus[0] is chat


def test_duplicate_names_and_missing_fields():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    feed._publish('', feed.listing, {'conversations': [{'id': 'a'}, {'id': 'a', 'source_id': 'b'}]})
    assert hub.chats['local:a'] is not hub.chats['b:a']
    with pytest.raises(KeyError, match='Ambiguous'):
        hub.chats['Untitled']
    assert len(hub.projects['local:No project'].chats) == 1
    feed._publish('', feed.listing, {})
    assert not hub.chats


def test_python_projection_and_iteration_finish_on_their_starting_list():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    original = list(hub.chats)
    entries = iter(hub.chats.items())
    values = iter(hub.chats.values())
    first = next(entries)
    assert next(values) is first[1]

    def select(chat):
        if chat is first[1]:
            feed._publish('', feed.listing, {})
        return chat.title != 'Untitled'

    selected = hub.chats.where(select)
    assert list(selected) == original
    assert [key for key, _ in entries] == original[1:]
    assert [chat.key for chat in values] == original[1:]
    assert not selected


def test_snapshot_stays_consistent_if_a_chat_disappears_mid_draw():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    seen = []

    @gui
    def read(input_value):
        rows = Rows(input_value.chats, 1, ())
        key = rows.top.keys[0]
        if not seen:
            reply = {'conversations': [dict(id='new', title='New chat')]}
            worker = Thread(target=feed._publish, args=('', feed.listing, reply))
            worker.start()
            worker.join()
        seen.append((rows.top.keys.changed(), rows.top.item(key), input_value.status))

    first = hub.chats[0]
    host = Host(read, input_value=hub, width=800, height=450)
    try:
        host.frame()
        host.frame()
        assert seen == [(False, first, '5 of 5 chats'), (False, hub.chats['New chat'], '1 of 1 chats')]
    finally:
        host.close()


def test_inspector_wakes_and_settles():
    feed = Sample(10)
    hub = Hub(_feed=feed)
    tree = Tree()
    tree.flipped = [('Chats',), ('Chats', 'local:glass')]
    host = Host(draw_any, input_value=hub, tree=tree, width=800, height=450)
    try:
        host.frame()
        chat = tree.rows.top.open[1].open[1].value
        feed.updated = True
        worker = Thread(target=feed.show)
        worker.start()
        worker.join()
        host.frame()
        assert tree.rows.top.open[1].open[0].value is chat
        host.frame()
        runs = host.cache.executor.runs
        for _ in range(30):
            host.frame()
        assert runs == host.cache.executor.runs
    finally:
        host.close()


def test_stream_only_reads_and_ignores_heartbeats(monkeypatch):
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
            return Reply((f'{feed.listing}\t{{"tag":"abc","conversations":[]}}\n'
                          f'\t{{}}\n{feed.listing}\t{{"unchanged":true}}\n').encode())

        def close(self):
            pass

    monkeypatch.setattr(hub_live, '_connect', lambda config: Connection())
    with pytest.raises(ConnectionError):
        feed._stream(topics)
    [(method, url)] = requests
    assert method == 'GET' and urlsplit(url).path == '/api/live'
    assert json.loads(parse_qs(urlsplit(url).query)['topics'][0]) == topics
    assert feed.tags == {feed.listing: 'abc'} and feed.latest.version == 1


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


def test_edits_are_local_to_the_hub_and_survive_a_reply():
    feed = Sample(10)
    hub = Hub(_feed=feed).wait()
    chat = hub.chats['local:glass'].wait()
    first, last = chat.files['glass.py']
    assert chat.edits.find('gain 2.0') == (last,)
    assert chat.timeline[1] is first is chat.turns[0].edits[0] is chat.work[0].edits[0]
    assert first.hunks[0].before.text == 'gain = 0.0'
    assert first.hunks[0].after.text == 'gain = 1.0'
    assert first.numbers('Diff') == [7, 7]
    assert first.before.fixed and not first.after.fixed
    assert len(chat.turns) == 2
    transcript, diff = chat.source, first.diff
    first.after['gain'] = 5.5
    assert first.changed and '5.5' in diff.text
    second = Hub(_feed=Sample(10))
    assert second.chats['local:glass'].edits[0].after['gain'] == 1.
    feed.updated = True
    feed.show()
    assert first is chat.edits[0] and first.after['gain'] == 5.5
    assert chat.source is transcript and '2.4' in transcript.text and '2.4' in chat.reply
    first.reset()
    assert not first.changed and '5.5' not in diff.text and '1.0' in diff.text
    assert last.after['gain'] == 2.
    hub.close()
    second.close()


def test_patch_from_command_and_added_file_are_scratch_sources(tmp_path):
    path = tmp_path / 'new.py'
    file = dict(path=str(path), kind='add', diff='+a = 1\n+b = 2')
    command = dict(kind='command', command_parts=[dict(files=[file])])
    edit, = _transcript(dict(activities=[command]))['edits']
    assert edit.before.text == ''
    edit.after['b'] = 4
    assert '4' in edit.diff.text
    assert not path.exists()


def test_empty_loading_and_truncated_conversations():
    feed = Sample(10)
    chat = Hub(_feed=feed).chats['local:picker']
    assert not chat.messages and not chat.state
    for state in ('loading', 'truncated'):
        feed._publish('', chat._path, _transcript({state: True}))
        assert chat.state and not chat.edits


def test_recent_chat_still_loads_after_the_live_topic_limit():
    feed = hub_live.Feed(30)
    for i in range(32):
        feed.watch(str(i))
    assert feed.listing in feed.watchers and '31' in feed.watchers
    assert len(feed.watchers) <= 24
    feed.watch('0')
    assert '0' in feed.watchers and len(feed.watchers) <= 24
    feed.close()


def test_click_follows_chat_after_reorder_and_reversal():
    """Use the drawn positions, allowing different row heights."""
    feed = Sample(10)
    hub = Hub(_feed=feed)
    host = Host(_list, input_value='', items=tuple(hub.chats.values()), width=420., height=360., left=0., top=0.)
    try:
        for updated in (False, True, False):
            feed.updated = updated
            feed.show()
            host.frame(items=tuple(hub.chats.values()))
            host.frame()
            boxes = sorted((host.cache.graph.rect(n) for n, row in host.cache.records.items()
                            if row[2].__name__ == '_entry'), key=lambda rect: rect[1])
            for at in (0, 1):
                x, y, w, h = boxes[at]
                host.click(x + w / 2, y + h / 2)
                host.frame()
                glass = (at == 0) == updated
                assert host.arguments['input_value'] == ('local:glass' if glass else 'mini:beds')
    finally:
        host.close()


@pytest.mark.parametrize('lens', ['Diff', 'Split', 'Values'])
@pytest.mark.parametrize('drag', ['window', 'sidebar', 'expand', 'native'])
def test_right_drag_crosses_both_chat_layout_changes_and_reverses(lens, drag, monkeypatch):
    """Allow any initial proportions. Even returning panes must recover their own widths."""
    from test_gui_collision_layout import attach_native
    hub = Hub(_feed=Sample(10))
    chat = hub.chats['local:glass'].wait()
    native = None

    def show():
        width, height = (b - a for a, b in native.last) if native else (start, 610.)
        draw_chat(hub, selected=chat.key, browsing=False, left=0., top=0., width=width, height=height)

    start = 950 if drag == 'expand' else 1100
    host = Host(show)
    cache = host.cache
    # Cases can press the same pixel in the shared ImGui context.
    monkeypatch.setattr(host.io, 'mouse_double_click_time', 0.)

    def panes():
        return {(cache.uniques[l.owner], l.identity[1:], l.keys): l.sizes()
                for l in cache.geometry.layouts.values()}

    try:
        native = attach_native(cache, start, 610)
        change = next(n for n, record in cache.records.items() if record[2].__name__ == '_change')
        cache.states[change].lens = lens
        host.frame()
        original = panes()
        bounds = native.last
        host.io.mouse_down[1] = True
        widths = (start, 1040, 1100, 1030, start) if drag == 'expand' else (
            start, 1040, 1030, 1000, 960, 700, 660, 580, 750, 1000, 1040, start)
        for width in widths:
            travel = start - width
            if drag == 'native':
                delta = width + 100 - native.last[0][1]
                native.observe((native.last, ((0, 1200), (0, 900)), 'feed', 1, (((1, delta),), ())))
                point = (-100, -100)
            elif drag == 'sidebar':
                point = (240 + travel, 225)
            else:
                point = (width - 20, 350 + travel // 10)
            host.frame(point)
            current = panes()
            host.frame(point)
            assert panes() == current
            assert native.last[0] == (bounds[0] if drag == 'sidebar' else (100, 100 + width))
            if drag in ('window', 'expand'):
                assert native.last[1] == (100, 710 + travel // 10)
            if width == 580:
                assert len(current) < len(original)
            if drag == 'expand' and width == 1100:
                assert len(current) > len(original)
        assert panes() == original
        host.io.mouse_down[1] = False
        host.frame(point)
        host.frame((900, 300))
        assert native.last == bounds
        assert panes() == original
    finally:
        host.io.mouse_down[1] = False
        host.close()
        hub.close()


@pytest.mark.parametrize('lens', ['Split', 'Values'])
@pytest.mark.parametrize('release_hidden', [False, True])
def test_resize_keeps_the_pressed_edit_when_it_leaves_the_viewport(lens, release_hidden, monkeypatch):
    """Other edits may come and go. Track this edit even if its row moves."""
    from test_gui_collision_layout import attach_native

    hub = Hub(_feed=Sample(10))
    chat = hub.chats['local:glass'].wait()
    native = None

    @gui
    def conversations():
        draw_chat(hub, selected=chat.key, browsing=False)

    def show():
        width, height = (b - a for a, b in native.last) if native else (1100., 610.)
        conversations(left=0., top=0., width=width, height=height)

    host = Host(show)
    cache = host.cache
    monkeypatch.setattr(host.io, 'mouse_double_click_time', 0.)

    def edits():
        return {cache.invocations[n][0].id: n for n, r in cache.records.items() if r[2].__name__ == '_change'}

    def split():
        node = edits()[key]
        return next(l for l in cache.geometry.layouts.values()
                    if l.axis == 0 and cache.geometry.descendant(l.owner, node))

    try:
        native = attach_native(cache, 1100, 610)
        host.frame()
        rows = edits()
        key = max(rows, key=lambda k: cache.position(rows[k])[1])
        cache.states[rows[key]].lens = lens
        host.frame()
        layout = split()
        before = layout._sizes()
        changes = next(l for l in cache.geometry.layouts.values()
                       if cache.records[l.owner][2].__name__ == '_conversation')
        widths = changes._sizes()
        x, y = cache.position(layout.owner)
        x += before[0] * .7
        y += 24 if lens == 'Split' else 72
        shrink = 610 - cache.position(rows[key])[1] + 50
        host.io.mouse_down[1] = True
        host.frame((x, y))
        # Compress the left editor and push Chats before the row goes out of sight.
        host.frame((x - before[0], y - 30))
        for dx in (25, 60, 60):
            host.frame((x + dx, y - shrink))
            assert native.last == ((100, 1200), (100, 710 - shrink))
            assert changes._sizes() == widths
        if release_hidden:
            host.io.mouse_down[1] = False
            host.frame((x + 65, y - shrink))
            host.frame()
            assert key not in edits()
            native.observe((((100, 1200), (100, 710)), ((0, 1200), (0, 900)), 'feed', 1, ((), ())))
            host.frame()
            assert split()._sizes()[0] == pytest.approx(before[0] + 65)
        else:
            host.frame((x + 60, y))
            assert split()._sizes()[0] == pytest.approx(before[0] + 60)
            host.frame((x, y))
            assert split()._sizes() == pytest.approx(before)
            host.io.mouse_down[1] = False
            host.frame((x, y))
            assert split()._sizes() == pytest.approx(before)
        assert changes._sizes() == widths
        host.frame()
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
    finally:
        host.io.mouse_down[1] = False
        host.close()
        hub.close()


def test_thread_split_pushes_chats_and_changes_before_the_window():
    """Allow different initial split ratios and sidebar sizes. Check the order of motion."""
    from test_gui_collision_layout import attach_native
    hub = Hub(_feed=Sample(10))
    chat = hub.chats['local:glass'].wait()
    native = None

    def show():
        width = native.last[0][1] - native.last[0][0] if native else 1080.
        draw_chat(hub, selected=chat.key, browsing=False, left=0., top=0., width=width, height=610.)

    host = Host(show)
    cache = host.cache
    try:
        native = attach_native(cache, 1080, 610)
        change = next(n for n, record in cache.records.items() if record[2].__name__ == '_change')
        cache.states[change].lens = 'Split'
        host.frame()
        layouts = {cache.records[l.owner][2].__name__: l for l in cache.geometry.layouts.values()}
        chats, changes, split = (layouts[name] for name in ('draw_chat', '_conversation', 'draw_diff'))
        left, _, right = split.sizes()
        x, y = cache.position(split.owner)
        x += left * .7
        y += 30
        window = native.last
        widths = chats.sizes()[0], changes.sizes()[-1]
        host.io.mouse_down[1] = True
        host.frame((x, y))
        for side, direction, span in ((0, -1, left), (1, 1, right)):
            slack = span - split.minima[side * 2]
            room = widths[side] - (chats.minima[0] if side == 0 else changes.minima[-1])
            for travel in (slack + room / 2, slack + room + 10, slack + room / 2, 0):
                host.frame((x + direction * travel, y))
                now = chats.sizes()[0], changes.sizes()[-1]
                assert now[1-side] == widths[1-side]
                if travel > slack + room:
                    assert direction * (native.last[0][side] - window[0][side]) > 0
                elif travel:
                    assert now[side] < widths[side] and native.last == window
                else:
                    assert now == widths and native.last == window
                    assert split.sizes()[::2] == [left, right]
        host.io.mouse_down[1] = False
        host.frame((x, y))
        assert native.last == window
    finally:
        host.io.mouse_down[1] = False
        host.close()
        hub.close()


@pytest.mark.parametrize('width,height', [(1080., 610.), (390., 440.), (None, None)])
def test_public_browser_renders_only_visible_edits_and_settles(width, height):
    feed = Sample(10)
    hub = Hub(_feed=feed)
    chat = hub.chats['local:glass'].wait()
    host = Host(draw_chat, input_value=hub, selected=chat.key, browsing=False, width=width, height=height)
    try:
        for _ in range(4):
            host.frame()
        assert chat.edits[0].diff.sessions
        runs = host.cache.executor.runs
        for _ in range(5):
            host.frame()
        assert host.cache.executor.runs == runs
        feed.updated = True
        feed.show()
        host.frame()
        assert chat.edits[0].diff.sessions
        host.frame(input_value=chat, melty_window=True, initial={'width': 560, 'height': 500})
        host.frame(input_value=None, melty_window=False)
    finally:
        host.close()
