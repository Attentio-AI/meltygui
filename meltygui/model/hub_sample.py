"""Sample: an offline Hub for `Hub(Sample())`. Made up chats behind the same GET answers
(chat-api.md), and edits of its own to follow live. Nothing here reaches a real Hub.

    hub = Hub(Sample())                 # the list, conversations, one that Hub refuses, one that runs
    sample = hub.link
    sample.send(chat.id, 'And now?')    # the fixture's own edits: a message, the model's work, its reply, a title
    sample.tick()                       # the next step of a scripted afternoon; Sample(live=3.) takes one every 3 s
    Sample(delay=.5)                    # a conversation takes that long to arrive: 'loading' is seen
    Sample(story=True)                  # the newest chat is one with real edits (STORY); `tick` goes on with it (LATER)

Levers: COMPUTERS, PROJECTS, TITLES, ASKS, STEPS, REPLIES (the made up content), `tick` (the script),
CLOCK and the texts after it, STORY, LATER (the chat with edits; `edited` makes an edit's file row).
"""
import difflib
import hashlib
import json
import queue
import random
import threading
import time
from urllib.parse import parse_qsl, urlsplit

from meltygui.model.hub_model import HubError

BASE = 1797700000.                   # the sample's own clock starts here and moves a minute an edit
MINI = 'c0ffee00c0ffee00c0ffee00c0ffee00'
COMPUTERS = [{'id': 'local', 'name': 'BFD', 'kind': 'local', 'icon': 'linux', 'tint': '', 'loaded': True},
             {'id': MINI, 'name': 'Mac Mini', 'kind': 'ssh', 'icon': 'apple', 'tint': '#88aaff', 'loaded': True}]
PROJECTS = [('local', 'meltygui', '/home/me/Desktop/meltygui', [.80, .80, .80]), ('local', 'thermostat', '/home/me/Desktop/thermostat', [1.2, .55, .2]),
            ('local', 'entry-points', '/home/me/Desktop/entry-points', [.3, .8, 1.3]), (MINI, 'meltygui', '/Users/me/Desktop/meltygui', [.80, .80, .80]),
            ('local', 'cleanslate', '/home/me/Desktop/cleanslate', [.5, 1.1, .5]), (MINI, 'dock', '/Users/me/Desktop/dock', [1.1, .4, .9])]
MODELS = [('claude', 'fable', 'high'), ('claude', 'opus', 'medium'), ('codex', 'gpt-6-luna', 'low'), ('ollama', 'vllm/qwen4:35b-a3b-fp8', '')]
TITLES = ['Relative font changes at runtime', 'Hub chats as live Python objects', 'Keep the divider under the pointer past a minimum',
          'Why does the dock repaint when idle', 'Raymarch the volume on its own GPU', 'Chat list falls behind after a restart',
          'Rename a preset from the tree', 'Owned by another profile', 'Rec. 2020 picker clips above white',
          'A title that goes on for much longer than a row has room for, as a Codex chat whose first prompt became its name does',
          'Scroll thumb jumps when a branch opens', 'Split editor loses its caret on hotswap', 'Relative font changes at runtime',
          'Export tiles as a layout literal', 'Fold ranges for nested blocks', 'Thumbnail grants after restart', 'Wheel build outside the checkout',
          'Bolt for automation chats']
ASKS = ['Can you look into this? It happens every time I resize the window.', 'Try it in the sample first, then tell me what you would do next.',
        'Shorter please, and keep the old behaviour runnable.', 'That works. What about the empty case?', 'Add a focused test and run it.']
STEPS = [('command', 'Ran 1 command', '.venv/bin/pytest -q tests/test_gui_any_view.py'), ('read', 'Read 2 files', 'meltygui/view/common/dict_view.py'),
         ('search', 'Searched', "rg -n 'keyed_as' meltygui"), ('edit', 'Edited 1 file', 'meltygui/model/hub_model.py'), ('thinking', 'Thought', '')]
REPLIES = ['The cause is in how the row is measured: the pitch follows the font in force, but the cached node kept the old one.\n\n'
           '- `pitch()` now reads the font each run\n- the scroll range uses the same value\n\nTests pass (14, 0.8 s).',
           'Done. The change is one line in `Rows.check`:\n\n```python\nif node.keys.changed():\n    return self.grow(value, node.path, node.name, node.parent)\n```\n\n'
           'I kept the old path runnable behind `expand=1`.',
           'Nothing draws for an empty value now, and the first run shows the saved state.\n\nNot verified: the Mac build.',
           'I tried three approaches. The second is the one I would keep: it costs nothing while the branch is closed.']


# --- a chat with edits: the code it changes, as (before, after) texts the diffs are made from ---------
CLOCK = '''"""The dock's clock: the time as a label, redrawn when it changes."""
import time

from dock.poller import Poller
from dock.widgets import label

FORMAT = '%H:%M:%S'
INTERVAL = 0.05          # seconds between two looks at the time


class Clock:
    def __init__(self, zone=None):
        self.zone = zone
        self.shown = ''
        self.poller = Poller(INTERVAL, self.tick)

    def text(self, now=None):
        return time.strftime(FORMAT, time.localtime(now))

    def tick(self):
        """Called by the poller: repaint whenever it runs."""
        self.shown = self.text()
        return True

    def draw(self, canvas):
        label(canvas, self.shown, align='right')


def width(canvas, text):
    """Room the label needs, so the dock does not jump as digits change."""
    return max(canvas.measure(digit) for digit in '0123456789') * len(text)


def install(dock):
    clock = Clock()
    dock.add(clock, width=width(dock.canvas, clock.text()))
    clock.poller.start()
    return clock
'''
WOKEN = (CLOCK.replace('from dock.poller import Poller\n', '').replace("INTERVAL = 0.05          # seconds between two looks at the time\n", '')
         .replace('def __init__(self, zone=None):', 'def __init__(self, zone=None, wake=None):')
         .replace('self.poller = Poller(INTERVAL, self.tick)', 'self.wake = wake')
         .replace('''    def tick(self):
        """Called by the poller: repaint whenever it runs."""
        self.shown = self.text()
        return True
''', '''    def tick(self, now=None):
        """Repaint only when the label changed. Returns the seconds until it can change again."""
        text = self.text(now)
        changed, self.shown = text != self.shown, text
        if changed and self.wake:
            self.wake()
        return 1. - (now or time.time()) % 1.
''').replace('clock = Clock()', 'clock = Clock(wake=dock.repaint)').replace('clock.poller.start()', 'dock.after(clock.tick(), clock.tick)'))
MINUTES = WOKEN.replace("'%H:%M:%S'", "'%H:%M'").replace('return 1. - (now or time.time()) % 1.', 'return 60. - (now or time.time()) % 60.')
ZONED = MINUTES.replace('        return time.strftime(FORMAT, time.localtime(now))', '''        if self.zone == '':
            return ''                   # no zone chosen yet: nothing to show, and no room taken
        return time.strftime(FORMAT, time.localtime(now))''')
TEST = '''from dock.clock import Clock


def test_the_clock_wakes_only_when_its_label_changes():
    woken = []
    clock = Clock(wake=lambda: woken.append(clock.shown))
    assert 0. < clock.tick(1000.25) <= 1.
    clock.tick(1000.75)
    assert len(woken) == 1
    clock.tick(1001.)
    assert len(woken) == 2
'''
POLLER = '''"""Call a function every `interval` seconds on the dock's thread."""
import threading


class Poller:
    def __init__(self, interval, call):
        self.interval, self.call = interval, call
        self.timer = None

    def start(self):
        self.timer = threading.Timer(self.interval, self.run)
        self.timer.start()

    def run(self):
        if self.call():
            self.start()
'''
NOTES = '# Changes\n\n## Unreleased\n\n- Zones: pick a city by name\n\n## 0.4\n\n- First release with the clock\n'
ZONES = 'ZONES = {\n' + ''.join(f"    'city-{at:03d}': {at % 24 - 11},\n" for at in range(300)) + '}\n'
ROOT = '/Users/me/Desktop/dock'


def edited(path, before, after, cut=0, **more):
    """A file row of an edit activity (chat-api.md, Activities): the unified diff of two texts and Hub's rows of
    it. `cut`: only that many lines of the diff are kept, as Hub cuts a long one (`truncated`)."""
    diff = list(difflib.unified_diff(before.splitlines(), after.splitlines(), f'a/{path}', f'b/{path}', lineterm=''))
    diff = diff[:cut] if cut else diff
    rows = [['hunk', line] if line.startswith('@@') else [{'+': 'add', '-': 'del'}.get(line[:1], 'ctx'), line[1:]] for line in diff[2:]]
    return {'path': path, 'display_path': path, 'absolute_path': f'{ROOT}/{path}', 'kind': 'update' if before and after else 'add' if after else 'delete',
            'diff': '\n'.join(diff), 'rows': rows, 'truncated': bool(cut), 'tint': [1.1, .4, .9], 'background': [.25, .09, .2], **more}


# What is said and done in the chat with edits, oldest first: ('user' | 'assistant', text), (kind, label, description)
# for a step, ('edit', [file rows]).
STORY = [
    ('user', 'The dock repaints all the time, even when nothing on it changes. Find out why and fix it.'),
    ('search', 'Searched', "rg -n 'repaint|Poller' dock"),
    ('read', 'Read 2 files', 'dock/clock.py'),
    ('assistant', 'The clock asks for a repaint twenty times a second whether or not its label changed. I will let it wake the dock itself.'),
    ('edit', [edited('dock/clock.py', CLOCK, WOKEN)]),
    ('edit', [edited('tests/test_clock.py', '', TEST)]),
    ('command', 'Ran 1 command', '.venv/bin/pytest -q tests/test_clock.py'),
    ('assistant', 'The clock was the cause. `Poller` ran `tick` every 50 ms and `tick` always answered `True`, so the dock repainted 20 times a second.\n\n'
                  'Now the clock compares the label and says when it can next change:\n\n'
                  '```python\nchanged, self.shown = text != self.shown, text\nif changed and self.wake:\n    self.wake()\nreturn 1. - (now or time.time()) % 1.\n```\n\n'
                  'One new test passes (0.02 s). Idle, the dock now repaints once a second, for the seconds in the label.'),
    ('user', 'Good. Nothing else uses the poller, so drop it, and note the fix.'),
    ('search', 'Searched', "rg -n 'poller' dock tests"),
    ('edit', [edited('dock/poller.py', POLLER, ''), edited('CHANGELOG.md', NOTES, NOTES.replace('by name\n', 'by name\n- The dock no longer repaints while idle\n'))]),
    ('assistant', 'Removed `dock/poller.py` and added a line to the changelog.'),
    ('user', 'It still wakes every second. I do not need seconds, and add the zone table while you are there.'),
    ('edit', [edited('dock/clock.py', WOKEN, MINUTES, reconstructed=True, line_number_basis='estimated'),
              edited('dock/zones.py', '', ZONES, cut=40)]),
    ('command', 'Ran 1 command', '.venv/bin/pytest -q'),
    ('assistant', 'The label is hours and minutes now, so the dock wakes once a minute.\n\n'
                  'The first edit ran through a shell command, so Hub rebuilt its diff. `dock/zones.py` is long and Hub shows its first lines.\n\n'
                  'Not verified: the Mac build.'),
]
# What `tick` goes on with, a step at a time, before the scripted afternoon.
LATER = [
    ('user', 'What does the clock show before a zone is chosen?'),
    ('read', 'Read 1 file', 'dock/clock.py'),
    ('edit', [edited('dock/clock.py', MINUTES, ZONED)]),
    ('assistant', 'Nothing, and it takes no room: an empty zone gives an empty label.'),
]


def stamp(at):
    return time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(at)) + f'.{int(at * 1000) % 1000:03d}Z'


class Sample:
    name = None                         # nothing of it is kept on disk

    def __init__(self, chats=36, live=0., delay=0., story=False):
        self.lock = threading.RLock()
        self.delay, self.live = delay, live
        self.rows, self.talks, self.stars, self.reads = {}, {}, [], {}
        self.clock, self.made, self.step = BASE, 0, 0
        self.feeds, self.asked = set(), []      # the streams on it; every path it was asked for
        self.stop = threading.Event()
        for at in range(chats):
            self.add(at)
        self.story, self.later = None, list(LATER) if story else []
        if story:
            self.tell(chats)
        if live:
            threading.Thread(target=self.run, daemon=True, name='hub sample').start()

    # --- the made up chats ------------------------------------------------
    def add(self, at, project=None):
        source, project, root, tint = PROJECTS[(at * at + at // 3) % len(PROJECTS) if project is None else project]
        backend, model, effort = MODELS[at % len(MODELS)]
        title = TITLES[at % len(TITLES)] + (f' ({at // len(TITLES) + 1})' if at >= len(TITLES) else '')
        id, asked = f'{at:08x}-0000-4000-8000-{at:012x}', BASE - 60. - at * 2700. - at * at * 40.
        turn = 'running' if at == 0 else 'failed' if at == 3 else 'completed'
        row = {'source_id': source, 'computer': next(c['name'] for c in COMPUTERS if c['id'] == source), 'stale': False, 'id': id, 'title': title,
               'backend': backend, 'model': model, 'effort': effort, 'speed': 'default', 'project': project, 'project_root': root, 'icon': '',
               'tint': tint, 'background': [v * .23 for v in tint], 'sub': None, 'thumbnails': [], 'created_at': asked - 900., 'last_user_message_at': asked,
               'updated_at': asked + 40., 'token_usage': {'used': 20000 + at * 9100 % 300000, 'limit': 367000, 'limit_kind': 'compact'},
               'turn_status': turn, 'turn_id': f'turn-{at}', 'turn_phase': 'Thinking…' if at == 0 else '', 'turn_error': 'Usage limit reached' if at == 3 else '',
               'completed_turn': '' if at == 0 else f'turn-{at}', 'queued_messages': [], 'agents_working': False, 'tasks_waiting': at == 4, 'editable': True}
        key = f'{source}:{id}'
        self.rows[key] = row
        if at in (2, 9):
            self.stars.append(key)
        self.reads[key] = 'earlier' if at in (1, 5) else row['completed_turn']
        return key

    def talk(self, key):
        """The conversation of a chat, made when it is first asked for."""
        talk = self.talks.get(key)
        if talk is None:
            row = self.rows[key]
            seed = int(row['id'][:8], 16)
            pick = random.Random(seed)
            talk = self.talks[key] = {'messages': [], 'activities': [], 'order': 0}
            turns = 1 + seed % 5
            at = row['last_user_message_at'] - (turns - 1) * 600.
            for turn in range(turns):
                self.say(talk, 'user', pick.choice(ASKS), at)
                for step in range(1 + pick.randrange(3)):
                    self.did(talk, *pick.choice(STEPS), at + 5. + step * 4.)
                if turn < turns - 1 or row['turn_status'] == 'completed':
                    self.say(talk, 'assistant', pick.choice(REPLIES), at + 30.)
                at += 600.
        return talk

    def tell(self, at):
        """The chat with edits (STORY): the newest, its turn over."""
        key = self.story = self.add(at, 5)
        start = BASE - 20. - 40. * len(STORY)
        self.rows[key].update(title='The dock repaints when idle', created_at=start - 60., last_user_message_at=BASE - 30., updated_at=BASE - 20.,
                              turn_status='completed', completed_turn='told', tasks_waiting=False)
        self.reads[key] = 'told'
        talk = self.talks[key] = {'messages': [], 'activities': [], 'order': 0}
        for step, entry in enumerate(STORY):
            self.act(talk, entry, start + 40. * step)

    def act(self, talk, entry, at):
        """One entry of STORY or LATER into a conversation."""
        if entry[0] in ('user', 'assistant'):
            self.say(talk, *entry, at)
        elif entry[0] == 'edit':
            self.did(talk, 'edit', f'Edited {len(entry[1])} file' + 's' * (len(entry[1]) > 1), ', '.join(file['path'] for file in entry[1]), at)
            talk['activities'][-1]['files'] = entry[1]
        else:
            self.did(talk, *entry, at)

    def say(self, talk, role, text, at):
        talk['order'] += 1
        talk['messages'].append({'role': role, 'text': text, 'timestamp': stamp(at), 'order': talk['order']})

    def did(self, talk, kind, label, description, at, status='completed'):
        talk['order'] += 1
        talk['activities'].append({'id': f"call-{talk['order']}", 'kind': kind, 'label': label, 'description': description, 'status': status,
                                   'count': 1, 'timestamp': stamp(at), 'order': talk['order']})

    # --- what Hub answers -------------------------------------------------
    def get(self, path, wait=15.):
        url = urlsplit(path)
        query = dict(parse_qsl(url.query, keep_blank_values=True))
        with self.lock:
            self.asked.append(path)
            if url.path == '/api/chat':
                body = self.listing(query)
            elif url.path == '/api/chat/conversation':
                body = self.conversation(query)
            else:
                raise HubError('Not found', 404)
            return json.loads(json.dumps(body))

    def listing(self, query):
        rows = sorted(self.rows.values(), key=lambda row: (-row['last_user_message_at'], row['source_id'], row['id']))
        if query.get('source'):
            rows = [row for row in rows if row['source_id'] == query['source']]
        return {'conversations': rows[:int(query.get('limit') or 100)], 'total': len(rows), 'computers': COMPUTERS, 'user': 'sample',
                'reads': self.reads, 'seen': {}, 'stars': self.stars, 'archived': [], 'filter': ''}

    def conversation(self, query):
        key = f"{query.get('source')}:{query.get('id')}"
        row = self.rows.get(key)
        if row is None or row['title'] == 'Owned by another profile':
            raise HubError('Conversation unavailable for this account.', 403)
        talk = self.talk(key)
        messages, activities = talk['messages'], talk['activities']
        if 'tail' in query:
            messages, activities = messages[-2:], activities[-3:]
        return {'id': row['id'], 'messages': messages, 'activities': activities, 'truncated': False, **({'partial': True} if 'tail' in query else {}),
                'token_usage': row['token_usage'], 'model': row['model'], 'effort': row['effort'], 'turn_status': row['turn_status'],
                'turn_phase': row['turn_phase'], 'editable': True}

    def stream(self, topics):
        return Feed(self, topics)

    # --- the fixture's own edits ------------------------------------------
    def changed(self):
        for feed in list(self.feeds):
            for path in feed.tags:
                feed.queue.put(path)

    def tock(self):
        self.clock += 60.
        return self.clock

    def send(self, key, text):
        """The person says `text` in the chat `key` ('source:id'): it runs, and is the newest."""
        with self.lock:
            row, at = self.rows[key], self.tock()
            self.say(self.talk(key), 'user', text, at)
            row.update(last_user_message_at=at, updated_at=at, turn_status='running', turn_phase='Thinking…', turn_error='', completed_turn='')
        self.changed()

    def work(self, key, kind='command', label='Ran 1 command', description='.venv/bin/pytest -q'):
        with self.lock:
            row, at = self.rows[key], self.tock()
            self.did(self.talk(key), kind, label, description, at)
            row.update(updated_at=at, turn_phase=f'$ {description}' if kind == 'command' else label)
        self.changed()

    def reply(self, key, text):
        """The model answers and its turn is over: unread until a read mark says otherwise."""
        with self.lock:
            row, at = self.rows[key], self.tock()
            self.say(self.talk(key), 'assistant', text, at)
            self.made += 1
            self.reads.setdefault(key, 'earlier')
            row.update(updated_at=at, turn_status='completed', turn_phase='', completed_turn=f'made-{self.made}')
        self.changed()

    def rename(self, key, title):
        with self.lock:
            self.rows[key]['title'] = title
        self.changed()

    def start(self, text, project=0):
        """A new chat, not named yet, with `text` as its first message. Returns its key."""
        with self.lock:
            key = self.add(len(self.rows), project)
            self.rows[key].update(title='', turn_status='', completed_turn='', tasks_waiting=False)
            self.reads.pop(key, None)
            self.talks[key] = {'messages': [], 'activities': [], 'order': 0}
        self.send(key, text)
        return key

    def tick(self):
        """The next step of a scripted afternoon: a new chat is asked something, is named, works, answers;
        then an older chat is asked again and answers."""
        if self.later:                      # the chat with edits goes on first
            with self.lock:
                entry, row, at = self.later.pop(0), self.rows[self.story], self.tock()
                self.act(self.talk(self.story), entry, at)
                if entry[0] == 'user':
                    row.update(last_user_message_at=at, updated_at=at, turn_status='running', turn_phase='Thinking…', completed_turn='')
                elif entry[0] == 'assistant':
                    row.update(updated_at=at, turn_status='completed', turn_phase='', completed_turn=f'later-{len(self.later)}')
                else:
                    row.update(updated_at=at, turn_phase=entry[1] if entry[0] != 'edit' else 'Editing')
            return self.changed()
        with self.lock:
            step, self.step = self.step % 6, self.step + 1
            newest = min(self.rows, key=lambda key: -self.rows[key]['last_user_message_at'])
            older = sorted(self.rows, key=lambda key: -self.rows[key]['last_user_message_at'])[min(5, len(self.rows) - 1)]
        if step == 0:
            self.start(ASKS[self.step % len(ASKS)], self.step % len(PROJECTS))
        elif step == 1:
            self.rename(newest, f'Sample chat {self.step // 6 + 1}: {TITLES[self.step % len(TITLES)].lower()}')
        elif step == 2:
            self.work(newest, *STEPS[self.step % 4])
        elif step == 3:
            self.reply(newest, REPLIES[self.step % len(REPLIES)])
        elif step == 4:
            self.send(older, ASKS[self.step % len(ASKS)])
        else:
            self.reply(newest, REPLIES[self.step % len(REPLIES)])

    def run(self):
        while not self.stop.wait(self.live):
            if self.feeds:
                self.tick()


class Feed:
    """One stream on the sample: the answers of its topics, then each again when it changed."""

    def __init__(self, sample, topics):
        self.sample, self.tags, self.first = sample, dict(topics), set(topics)
        self.queue, self.closed = queue.SimpleQueue(), threading.Event()
        for path in topics:
            self.queue.put(path)
        sample.feeds.add(self)

    def __iter__(self):
        sample = self.sample
        while True:
            path = self.queue.get()
            if path is None or self.closed.is_set():
                return
            first = path in self.first
            self.first.discard(path)
            try:
                body = sample.get(path)
            except HubError as problem:
                if first:
                    yield path, {'error': str(problem), 'status': problem.status}
                continue
            tag = hashlib.md5(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
            if tag == self.tags[path]:
                if first:
                    yield path, {'unchanged': True}
                continue
            if first and sample.delay and '/conversation' in path:      # still being fetched from its computer
                yield path, {'tag': 'loading', 'id': body['id'], 'messages': [], 'activities': [], 'loading': True}
                if self.closed.wait(sample.delay):
                    return
            self.tags[path] = tag
            yield path, {'tag': tag, **body}

    def close(self):
        self.sample.feeds.discard(self)
        self.closed.set()
        self.queue.put(None)
