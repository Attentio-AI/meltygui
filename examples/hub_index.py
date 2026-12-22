"""Run .venv/bin/python examples/hub_index.py [--sample].

Open Chats, then a title. Next update in the sample moves and renames a chat
and adds a message. Try the same chat under Projects, Computers or Models.
"""
from functools import lru_cache
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit

from meltygui import Hub, imgui, os_window
from meltygui.model.hub_live import Feed
from meltygui.rust import draw_any, draw_button, draw_str, draw_tabs


class Sample(Feed):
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

    def watch(self, owner, path):
        super().watch(owner, path)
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
        self._publish('', path, self.transcript(dict(messages=messages)))


if __name__ == '__main__':
    sample = Sample(100) if '--sample' in sys.argv else None
    hub = Hub(_feed=sample) if sample else Hub()
    # Hub has resolved the normal config location. Keep every app file in this worktree.
    private = Path(__file__).resolve().parents[1] / '.essential' / 'hub-index'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

    tabs = ('Hub', 'Working', 'Starred', 'Models')

    @lru_cache(maxsize=1)
    def selection(tab, query):
        chats = hub.chats.find(query) if query else hub.chats
        if tab == 'Working':
            return chats.where(lambda chat: chat.working)
        if tab == 'Starred':
            return chats.where(lambda chat: chat.starred)
        if tab == 'Models':
            return chats.group_by('model')
        return chats if query else hub

    @os_window(name='Hub index', app_id='hub-index-sample' if sample else 'hub-index', width=1040, height=720)
    def app(tab='Hub', query='', draw_state=None, cache=None):
        switched, tab = draw_tabs(tab, options=tabs, width=None, height=34)
        if switched:
            draw_state.tab = tab
        if sample:
            sample.read()
            imgui.same_line()
            if draw_button('Undo update' if sample.updated else 'Next update', width=None, height=34)[0]:
                sample.updated = not sample.updated
                sample.show()
        imgui.same_line()
        if query:
            clear, _ = draw_button('Clear', key='clear', width=64, height=34)
        else:
            imgui.text('  Find  ')
            clear = False
        imgui.same_line()
        typed, query = draw_str('' if clear else query, key='search', height=34)
        if clear or typed:
            draw_state.query = query = '' if clear else query
            if clear:
                cache.wake_next(cache.current)
        results = selection(tab, query)
        if results is not hub and not results:
            imgui.text(f'No matches    {hub.status}')
        else:
            draw_any(results, key='Find' if query and tab == 'Hub' else tab)
