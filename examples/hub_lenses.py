"""Code changes in a chat as live Sources, inline where they happened.

    .venv/bin/python examples/hub_lenses.py          # the offline sample; press Live for the real Hub (GET only)
    .venv/bin/python examples/hub_lenses.py live     # start on the real Hub

Lenses: pick a chat on the left. Its prose is text, and every file an edit touched is a bubble with
`draw_editor` on a real `Source(text, filename)`: Diff, Before and After, numbered by the file's lines.
After is yours to edit: type, or press Values and drag a number in `draw_any(edit.after)`. Diff then
shows your experiment against Before, and Reset takes it back. Nothing is written anywhere.
Changes hides the prose, Files groups a file's edits through the conversation, and the field filters
edits by path or changed text. Next update (sample) adds a message and an edit while you watch.
Hub is the comparison: `draw_any(hub)` alone. A chat's Edits row opens each change as keys and values.
Text is the conversation as one `draw_editor(chat.source)`.
"""
import difflib
import os
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Keep this experiment's sessions inside its worktree. Hub's own setup is read from the real home (model/hub_live.py).
if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'lenses'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

from meltygui import Hub, columns, gui, imgui, os_window, rows
from meltygui.model.hub_edits import LENSES, Edit
from meltygui.model.hub_live import Feed
from meltygui.model.hub_model import Chat, Message
from meltygui.rust import draw_any, draw_button, draw_editor, draw_str, draw_tabs

TABS = ('Lenses', 'Hub', 'Text')
PLACES = ('Sample', 'Live')
SHOWS = ('Conversation', 'Changes', 'Files')
BAR = 34.           # height of a row of controls
TALLEST = 420.      # a bubble's editor wraps its text up to this, then scrolls
VALUES = 150.       # height of a bubble's keys and values
NONE = ()

# --- the offline sample -----------------------------------------------------
PRESET = '''"""Glass presets: light through a window."""
from meltygui import save

SUN = 5600.0


@save(to_code=True)
class Dusk:
    """Evening light through a window."""
    tint = (1.0, 0.62, 0.38)
    highlight = 1.0
    blur = 12.0
    shadow = True


@save(to_code=True)
class Noon:
    tint = (1.0, 1.0, 0.96)
    highlight = 1.0
    blur = 4.0
    shadow = False


def exposure(preset, stops=0.0):
    """The scale that brings a preset's highlight to display white."""
    return 2.0 ** stops / preset.highlight


def shade(color, preset):
    scale = exposure(preset)
    return tuple(min(channel * scale, 1.0) for channel in color)
'''
RAISED = PRESET.replace('''    highlight = 1.0
    blur = 12.0''', '''    highlight = 2.4
    rolloff = 0.35
    blur = 12.0''').replace('''    scale = exposure(preset)
    return tuple(min(channel * scale, 1.0) for channel in color)''', '''    scale = exposure(preset)
    knee = getattr(preset, 'rolloff', 0.0)
    # Above white stays above white: the display decides what to do with it.
    return tuple(channel * scale / (1.0 + knee * max(channel * scale - 1.0, 0.0)) for channel in color)''')
BRIGHTER = RAISED.replace('highlight = 2.4', 'highlight = 3.0').replace('rolloff = 0.35', 'rolloff = 0.5')
TEST = '''from examples.glass_preset import Dusk, shade

WHITE = (1.0, 1.0, 1.0)
SUNLIT = (3.0, 2.8, 2.5)


def test_sunlit_glass_stays_above_white():
    red, green, blue = shade(SUNLIT, Dusk)
    assert red > 1.0 and red > green > blue


def test_white_is_dimmer_than_the_highlight():
    assert max(shade(WHITE, Dusk)) < 1.0
'''
GUIDE = '''# Glass

A preset names the light behind a pane.

- `tint` is the color of the light, in linear Rec. 2020.
- `highlight` is the brightest value the pane shows.
- `blur` is the radius of the backdrop blur.
'''
GUIDED = GUIDE.replace('`highlight` is the brightest value the pane shows.',
                       '`highlight` is the brightest value the pane shows. 1.0 is display white, the sun is higher.\n'
                       '- `rolloff` bends values above white toward it. 0 keeps them linear.')
OLD = '''def clip(color):
    """Clamp a color to display white."""
    return tuple(min(channel, 1.0) for channel in color)
'''


def unified(before, after, path):
    return ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), f'a/{path}', f'b/{path}'))


def table(diff):
    """Hub's rows of a unified diff: [kind, old line, new line, text]."""
    from meltygui.model.hub_edits import parse
    found = [['hunk', 0, 0, '@@']]
    for line in parse(diff):
        found.append(['hunk', 0, 0, '@@'] if line.kind == 'gap' else [line.kind, line.old or 0, line.new or 0, line.text])
    return found


def change(path, before, after, kind='update', **more):
    return dict(path=path, display_path=path, kind=kind, diff=unified(before, after, path), truncated=False, **more)


class Sample(Feed):
    """An in-memory Hub with a repeatable change: no connection, no saved data."""
    def start(self, transcript):
        self.transcript = transcript
        self.updated = False
        self.show()

    def show(self):
        local = dict(project='MeltyGUI', computer='Studio', source_id='local', model='Fable')
        mini = dict(project='Garden', computer='Mini', source_id='mini', model='Codex')
        light = dict(local, id='glass', title='Keep the sun above white', turn_status='completed' if self.updated else 'running')
        rows = [light, dict(mini, id='beds', title='Where to plant basil'),
                dict(local, id='shape', title='Resizing the timeline', model='Codex'),
                dict(local, id='picker', title='Keep the picker open')]
        self._publish('', self.listing, dict(conversations=rows, total=len(rows), stars=['local:glass'], computers=[
            dict(id='local', name='Studio'), dict(id='mini', name='Mini')]))
        for path in list(self.watchers):
            if path != self.listing:
                self.conversation(path)

    def watch(self, owner, path):
        super().watch(owner, path)
        if path not in self.latest.data:
            self.conversation(path)

    def conversation(self, path):
        key = parse_qs(urlsplit(path).query)['id'][0]
        said, did = [], []

        def stamp():
            return f'2026-12-20T10:{30 + len(said) + len(did):02d}:00Z', len(said) + len(did)

        def say(role, text, phase=''):
            at, order = stamp()
            said.append(dict(role=role, text=text, timestamp=at, order=order, phase=phase))

        def edit(*files):
            at, order = stamp()
            did.append(dict(id=f'edit-{order}', kind='edit', label=f'Edited {len(files)} file' + 's' * (len(files) > 1),
                            status='completed', timestamp=at, order=order, files=list(files)))

        if key == 'glass':
            say('user', 'The glass highlight clips at white. Can the Dusk preset keep the sun above 1.0?')
            say('assistant', 'The preset caps `highlight` at 1.0 and `shade` clamps every channel. '
                             'I will raise the ceiling and bend values above white instead of cutting them.', 'commentary')
            preset = change('examples/glass_preset.py', PRESET, RAISED)
            edit(dict(preset, rows=table(preset['diff'])))
            edit(change('tests/test_glass_preset.py', '', TEST, 'add'),
                 change('examples/glass_clip.py', OLD, '', 'delete'))
            guide = change('docs/GLASS.md', GUIDE, GUIDED, reconstructed=True, line_number_basis='fragment')
            guide['diff'] = guide['diff'].split('\n', 3)[3]         # rebuilt from the tool's input: no header, no file lines
            edit(guide)
            say('assistant', 'Dusk now reaches 2.4 with a soft knee, and `shade` no longer clamps. '
                             'The old `clip` helper is gone and a test holds the sunlit pane above white.')
            if self.updated:
                say('user', 'Brighter. Try 3.0 with a firmer knee.')
                edit(change('examples/glass_preset.py', RAISED, BRIGHTER))
                say('assistant', 'Dusk is at 3.0 with a rolloff of 0.5.')
        elif key == 'beds':
            say('user', 'Where would you plant basil?')
            say('assistant', 'Use the sunny edge of the south bed. Leave room to reach the tomatoes behind it.')
        elif key == 'shape':
            say('user', 'Can we resize the timeline?')
            edit(change('timeline.py', 'WIDTH = 640\nHEIGHT = 120\n', 'WIDTH = 640\nHEIGHT = 120\nRESIZABLE = True\n'))
            say('assistant', 'Drag its right edge. The playhead stays on the same frame.')
        self._publish('', path, self.transcript(dict(id=key, messages=said, activities=did)))


# --- the views --------------------------------------------------------------
@gui(height=None)
def say(input_value: Message, width=0.):
    """Prose: who said it and when, then the words."""
    imgui.dummy(1., 6.)
    imgui.text_disabled(f'{input_value.who}    {input_value.timestamp[11:16]}')
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value.text or '[Attachment]')
    finally:
        imgui.pop_text_wrap_pos()


@gui(height=None)
def bubble(input_value: Edit, lens='Diff', values=False, draw_state=None, cache=None):
    """One changed file: its lenses, then the code of the one picked."""
    edit = input_value
    imgui.dummy(1., 6.)
    picked, lens = draw_tabs(lens, options=LENSES, width=None, height=BAR)
    if picked:
        draw_state.lens = lens
    if lens == 'After':
        imgui.same_line()
        if draw_button('Values', key='values', width=None, height=BAR)[0]:
            draw_state.values = values = not values
    if edit.changed:
        imgui.same_line()
        if draw_button('Reset', key='reset', width=None, height=BAR)[0]:
            edit.reset()
            cache.wake_next(cache.current)      # the button goes with the experiment
    imgui.same_line()
    imgui.text(('yours    ' if edit.changed else '') + edit.label)
    if lens == 'After' and values:
        draw_any(edit.after, name='values', expand=2, height=VALUES)
    # A fragment's names are bound outside it: only a whole new file is linted.
    draw_editor(edit.source(lens), name=lens, editable=lens == 'After', language=edit.language,
                errors=None if edit.whole and lens == 'After' else NONE, line_numbers=edit.numbers(lens), marks={'diff': edit.marks(lens)}, height=None, max_height=TALLEST)


@gui(scroll=True)
def talk(input_value: Chat, show='Conversation', find=''):
    """A conversation top to bottom: prose as text, each change as a bubble where it happened."""
    chat = input_value
    edits = chat.edits.find(find) if find else chat.edits
    if chat.state:
        imgui.text_disabled(chat.state)
    if show == 'Files':
        for path, history in edits.group_by('path').items():
            imgui.text_disabled(f'{path}    {len(history)} edit' + 's' * (len(history) > 1))
            for edit in history:
                bubble(edit, key=edit.id)
        return
    kept = set(edits)
    for at, entry in enumerate(chat.timeline):
        if entry.__class__ is Message:
            if show == 'Conversation' and not find:
                say(entry, key=('say', at))
        elif entry in kept:
            bubble(entry, key=entry.id)
    if not kept and (find or show != 'Conversation') and not chat.state:
        imgui.text_disabled('No changes match' if find else 'No changes in this chat')


@gui(scroll=True)
def listing(input_value: str = '', index=None):
    """The chats of an index as rows. Returns (pressed, key) of the one picked."""
    picked = None
    for key, chat in index.items():
        mark = '>  ' if key == input_value else '    '
        if draw_button(f'{mark}{key}    {chat.project}', key=key[:], height=BAR)[0]:
            picked = key[:]
    if not index:
        imgui.text_disabled(index._hub.status)
    return picked is not None, picked if picked is not None else input_value


hubs = {}


def hub_of(place):
    """The sample, or the real Hub: asked only once Live is picked."""
    if place not in hubs:
        hubs[place] = Hub(_feed=Sample(100)) if place == 'Sample' else Hub()
    return hubs[place]


@lru_cache(maxsize=2)
def found(place, query):
    chats = hub_of(place).chats
    return chats.find(query) if query else chats


if __name__ == '__main__':
    START = 'Live' if 'live' in sys.argv[1:] else 'Sample' if 'sample' in sys.argv[1:] else None

    @os_window(name='Hub lenses', app_id='hub-lenses-live' if START == 'Live' else 'hub-lenses', width=1320, height=860)
    def app(split: list, tab='Lenses', place='Sample', query='', chat='', show='Conversation', find='', draw_state=None):
        global START
        if START:
            draw_state.place = place = START
            START = None
        hub = hub_of(place)
        sample = hub._feed if place == 'Sample' else None
        with rows(('bar', 'body'), fixed=(BAR + 8, None), padding=0) as frame:
            # A cell holds one view: each control of a bar has its own.
            with frame.cell('bar'), columns(('tabs', 'place', 'update', 'label', 'query'), key='bar', padding=0,
                                            fixed=(210, 150, 130 if sample else 0, 70, None)) as bar:
                with bar.cell('tabs'):
                    picked, tab = draw_tabs(tab, options=TABS, height=BAR)
                    if picked:
                        draw_state.tab = tab
                with bar.cell('place'):
                    picked, place = draw_tabs(place, options=PLACES, key='place', height=BAR)
                    if picked:
                        draw_state.place = place
                with bar.cell('update'):
                    if sample:
                        sample.read()
                        if draw_button('Undo update' if sample.updated else 'Next update', key='update', height=BAR)[0]:
                            sample.updated = not sample.updated
                            sample.show()
                with bar.cell('label'):
                    imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + 8.)
                    imgui.text('  Chats')
                with bar.cell('query'):
                    typed, query = draw_str(query, key='query', height=BAR)
                    if typed:
                        draw_state.query = query
            with frame.cell('body'):
                if tab == 'Hub':
                    draw_any(hub, key=place)
                    return
                index = found(place, query)
                with columns(('chats', 'talk'), sizes=split or (308, None), padding=0) as panes:
                    with panes.cell('chats'):
                        pressed, chat = listing(chat, index=index, key=place)
                        if pressed:
                            draw_state.chat = chat
                    with panes.cell('talk'):
                        reading = index.get(chat) or next(iter(index.values()), None)
                        if reading is None:
                            imgui.text_disabled(hub.status)
                        elif tab == 'Text':
                            draw_editor(reading.source, key=reading.key[:], editable=False, language='markdown')
                        else:
                            with rows(('head', 'talk'), fixed=(BAR + 8, None), key='read', padding=0) as read:
                                with read.cell('head'), columns(('show', 'label', 'find'), fixed=(300, 90, None), key='head', padding=0) as head:
                                    with head.cell('show'):
                                        picked, show = draw_tabs(show, options=SHOWS, key='show', height=BAR)
                                        if picked:
                                            draw_state.show = show
                                    with head.cell('label'):
                                        imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + 8.)
                                        imgui.text('  Changes')
                                    with head.cell('find'):
                                        typed, find = draw_str(find, key='find', height=BAR)
                                        if typed:
                                            draw_state.find = find
                                with read.cell('talk'):
                                    talk(reading, show=show, find=find, key=reading.key[:])
                    split[:] = panes.sizes()
