"""Browse one recorded edit at a time inside its conversation.

.venv/bin/python examples/hub_revisions.py          # offline
.venv/bin/python examples/hub_revisions.py --live   # Hub GET stream

Pin a result, then choose another revision of that file to compare excerpts.
"""
import os
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
import sys
from textwrap import wrap

if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'revisions'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

from meltygui import columns, gui, imgui, os_window, rows
from meltygui.editor.marks import Mark, Marks
from meltygui.model.hub_live import Feed
from meltygui.model.hub_model import Hub
from meltygui.model.hub_revisions import Excerpt
from meltygui.rust import draw_any, draw_button, draw_editor, draw_str, draw_tab, draw_tabs


class Sample(Feed):
    def start(self, transcript):
        from difflib import unified_diff

        self.transcript = transcript
        listing = [dict(id='light', title='Keep the glow in sunlight', project='Prism', model='Codex'),
                   dict(id='guide', title='Exposure shortcuts', project='Prism', model='Opus'),
                   dict(id='draft', title='Moonrise', project='Sky', turn_status='running')]
        self._publish('', self.listing, dict(conversations=listing, stars=['local:light']))
        self.talks = {}
        messages, work = [], []

        def stamp():
            i = len(messages) + len(work)
            return dict(timestamp=f'2026-12-20T09:{10 + i:02}:00Z', order=i)

        def say(text, role='assistant'):
            messages.append(dict(**stamp(), role=role, text=text))

        def edit(path, before, after, **flags):
            patch = unified_diff(before.splitlines(), after.splitlines(), n=8, lineterm='')
            diff = '\n'.join(patch)
            if path == 'prism/light.py':
                diff = diff.replace('@@ -1,', '@@ -42,').replace(' +1,', ' +42,')
            work.append(dict(**stamp(), id=f'e{len(work)}', kind='edit', label='Edited ' + path,
                             files=[dict(path=path, diff=diff, **flags)]))

        head = 'def expose(rgb, stops):\n    """Adjust exposure in linear light."""\n'
        a = head + '    gain = 1 + stops\n    lit = rgb * gain\n    return lit.clamp(0, 1)'
        b = a.replace('1 + stops', '2 ** stops')
        c = b.replace('lit.clamp(0, 1)', 'lit')
        d = head + '    gain = 2.0 ** stops\n    return rgb * gain'
        say('Can one stop double the light? Negative stops should dim it.', 'user')
        edit('prism/light.py', a, b)
        say('One stop now doubles the light. Minus one halves it.')
        say('The sun still goes flat. Keep the bright and negative channels.', 'user')
        say('The last line clips both ends. I’ll keep the full range through exposure.')
        edit('prism/light.py', b, c)
        say('The sunlit reflection now keeps its 2.4 value. Only the display maps it to white.')
        edit('tests/test_light.py', '', 'def test_sun():\n    rgb = tensor([-0.1, 0.4, 1.2])\n'
             '    assert_close(expose(rgb, 1), rgb * 2)', kind='add')
        say('I added a test for both ends of the range.')
        say('Can we simplify the math and keep fractional stops?', 'user')
        edit('prism/light.py', c, d)
        say('The two-line implementation also handles half stops.')
        self.talks['light'] = dict(messages=messages, activities=work)
        messages, work = [], []
        say('Add keyboard shortcuts to the manual.', 'user')
        edit('guide.md', '# Exposure\n', '# Exposure\n\nUse [ and ] to adjust in half stops.', reconstructed=True)
        say('Bracket keys are now documented.')
        self.talks['guide'] = dict(messages=messages, activities=work)

    def watch(self, owner, path):
        from urllib.parse import parse_qs, urlsplit
        release = super().watch(owner, path)
        key = parse_qs(urlsplit(path).query)['id'][0]
        self._publish('', path, self.transcript(self.talks.get(key, {})))
        return release


@gui(scroll=True)
def _list(input_value: str, choices=()):
    if not choices:
        imgui.text('No matches')
    for key, label in choices:
        if draw_tab(label, selected=key == input_value, width=1e8, height=36, key=key)[0]:
            return True, key
    return False, input_value


@gui
def _speech(input_value: tuple, width=0.):
    lines = []
    for m in input_value:
        label = f'{m.label}   {m.timestamp[11:16]}     '
        for line in m.speech.splitlines():
            lines.extend(wrap(label + line, max(24, int(width / 10)), break_on_hyphens=False) or [''])
            label = ''
    draw_editor('\n'.join(lines), language='text', editable=False, line_numbers=False, path='')


@lru_cache(maxsize=1)
def _compare(left, right):
    # Bound the work on the render thread for exceptionally long or repetitive excerpts.
    if len(left) * len(right) > 500_000:
        return (), ()
    a, b = [], []
    for kind, start, end, first, last in SequenceMatcher(None, left, right).get_opcodes():
        if kind != 'equal':
            a.extend(range(start, end))
            b.extend(range(first, last))
    return tuple(a), tuple(b)


@gui
def _pane(input_value: Excerpt, title='', removed=False, changes=None):
    excerpt = input_value
    imgui.text(title)
    if not excerpt.lines:
        imgui.text('No lines on this side')
        return
    color = (1., .22, .16) if removed else (.08, .96, .42)
    changed = excerpt.changed if changes is None else changes
    marks = Marks((i, Mark('band', color=color)) for i in changed)
    draw_editor(excerpt.source, language=excerpt.language, editable=False, fold_defaults=False,
                line_numbers=excerpt.numbers, widgets=False, marks={'edit': marks}, path='')


def _context(chat, rev):
    messages = chat.messages
    prior = messages[rev.position - 1] if rev.position else None
    before = (rev.prompt,) if rev.prompt and rev.prompt is not prior else ()
    if prior:
        before += (prior,)
    return before, messages[rev.position:rev.position + 1]


@gui
def _bar(input_value: str, title=''):
    changed, tab = draw_tabs(input_value, options=('Edits', 'Transcript', 'Chats', 'Hub'), width=None, height=36)
    imgui.same_line()
    imgui.text(title)
    return changed, tab


@gui
def _actions(input_value, rev=None, index=0, pinned=False):
    note = '   ' + rev.note if rev.note else ''
    imgui.text(f'{rev.timestamp[11:16]}    {rev.path}    r{rev.number}    {rev.kind}{note}')
    if not rev.hunks:
        imgui.text('No diff recorded')
        return False, ''
    if len(rev.hunks) > 1:
        if draw_button(f'Hunk {index + 1}/{len(rev.hunks)}   >', width=None, height=32)[0]:
            return True, 'next'
        imgui.same_line()
    pressed = draw_button('Unpin' if pinned else 'Pin result', width=None, height=32)[0]
    imgui.same_line()
    imgui.text(rev.hunks[index].header)
    return pressed, 'pin'


def _bubble(chat, rev, state):
    before, after = _context(chat, rev)
    with rows(('said', 'actions', 'code', 'reply'), key='bubble', fixed=(110, 74, None, 94), padding=5) as bubble:
        with bubble.cell('said'):
            if before:
                _speech(before, key=('prior', *rev.key))
        with bubble.cell('actions'):
            index = min(state.hunk, len(rev.hunks) - 1)
            history = chat.files[rev.file]
            pinned = next((r for r in history if r.key == state.pin and state.anchor < len(r.hunks)), None)
            pressed, action = _actions('', rev=rev, index=index, pinned=bool(pinned))
            if not rev.hunks:
                return
            if pressed and action == 'next':
                state.hunk = index = (index + 1) % len(rev.hunks)
            elif pressed:
                if pinned:
                    state.pin = ()
                    pinned = None
                else:
                    state.pin, state.anchor, state.follow = rev.key, index, rev.file
                    pinned = rev
            hunk = rev.hunks[index]
        with bubble.cell('code'), columns(('left', 'right'), padding=2, key='diff') as panes:
            compare = pinned and (pinned.key != rev.key or state.anchor != index)
            with panes.cell('left'):
                if compare:
                    left = pinned.hunks[state.anchor]
                    removed, added = _compare(left.after.lines, hunk.after.lines)
                    _pane(left.after, f'Pinned r{pinned.number}    {left.header}   {pinned.note}',
                          changes=removed, removed=True, key=('pin', *pinned.key, state.anchor))
                else:
                    _pane(hunk.before, f'Before    -{len(hunk.before.changed)}', removed=True,
                          key=('before', *rev.key, index))
            with panes.cell('right'):
                label = f'Result r{rev.number}' if compare else f'After    +{len(hunk.after.changed)}'
                _pane(hunk.after, label, changes=added if compare else None, key=('after', *rev.key, index))
        with bubble.cell('reply'):
            if after:
                _speech(after, key=('reply', *rev.key))


@gui
def _chats(input_value: str, query='', scope='All', draw_state=None):
    state = draw_state
    imgui.text('Find a title, project, model or computer')
    _, state.query = draw_str(state.query, height=34)
    _, state.scope = draw_tabs(state.scope, options=('All', 'Working', 'Starred'), height=34)
    matches = hub.chats.find(state.query)
    if state.scope == 'Working':
        matches = matches.where(lambda c: c.working)
    if state.scope == 'Starred':
        matches = matches.where(lambda c: c.starred)
    options = tuple((k[:], f'{c.project}    {k}') for k, c in matches.items())
    if not hub.chats:
        imgui.text(hub.status)
        return False, input_value
    return _list(input_value, choices=options, key='chats')


@gui
def _filter(input_value: tuple, tabs=None, title=''):
    follow, query = input_value
    imgui.text(title)
    switched, follow = draw_tabs(follow, options=tabs, height=34)
    imgui.text('Find code')
    imgui.same_line()
    typed, query = draw_str(query, height=32)
    return switched or typed, (follow, query)


def _history(chat, state):
    all_edits = chat.revisions
    current = next((r for r in all_edits if r.key == state.edit), all_edits[-1])
    history = chat.files[current.file]
    tabs = {'All files': '', f'Follow file ({len(history)})': current.file}
    with rows(('filter', 'list'), key='timeline', fixed=(104, None), padding=3) as sidebar:
        with sidebar.cell('filter'):
            count = len(all_edits)
            title = chat.conversation.get('status') or f'{count} edit{"s" if count != 1 else ""} in this chat'
            changed, (follow, query) = _filter((state.follow, state.query), tabs=tabs, title=title)
            if changed:
                if state.follow != follow:
                    state.follow, state.pin = follow, ()
                    state.edit = current.key
                state.query = query
        with sidebar.cell('list'):
            visible = history if state.follow == current.file else all_edits
            matches = {r.key: i for r in visible if (i := r.match(query)) is not None}
            if changed and matches and query:
                state.edit = current.key if current.key in matches else next(iter(matches))
                state.hunk = matches[state.edit]
                current = next(r for r in visible if r.key == state.edit)
            choices = []
            for r in visible:
                if r.key not in matches:
                    continue
                plus, minus = r.counts
                label = f'{r.timestamp[11:16]}    {Path(r.path).name}   r{r.number}    +{plus}  -{minus}'
                choices.append((r.key, label))
            picked, key = _list(current.key, choices=tuple(choices), key=('edits', chat.key, state.follow))
            if picked:
                state.edit, state.hunk = key, matches[key]
                return next(r for r in visible if r.key == key)
    return current


if __name__ == '__main__':
    live = '--live' in sys.argv
    hub = Hub() if live else Hub(_feed=Sample(10))

    @os_window(name='Hub revisions', app_id='hub-revisions-live' if live else 'hub-revisions-sample',
               width=1320, height=780)
    def app(split: list, tab='Chats' if live else 'Edits', chat='' if live else 'local:light',
            query='', follow='', edit=(), pin=(), hunk=0, anchor=0, draw_state=None):
        state = draw_state
        with rows(('tools', 'body'), fixed=(48, None), padding=4) as frame:
            with frame.cell('tools'):
                selected = hub.chats.get(state.chat)
                title = f'{selected.project}    {selected.title[:58]}' if selected else hub.status
                _, state.tab = _bar(tab, title=title + ('    Live' if live else '    Sample'))
            with frame.cell('body'):
                if state.tab == 'Hub':
                    draw_any(hub)
                elif state.tab == 'Chats' or not selected:
                    picked, key = _chats(state.chat)
                    if picked:
                        if selected and selected.key != key:
                            selected.release()
                        state.chat, state.tab, state.query = key, 'Edits', ''
                        state.follow, state.pin, state.edit, state.hunk = '', (), (), 0
                elif state.tab == 'Transcript':
                    draw_editor(selected.source, key=selected.key, language='markdown', editable=False,
                                line_numbers=False, path='')
                else:
                    data = selected.conversation
                    if not selected.revisions:
                        imgui.text(data.get('error') or data.get('status') or
                                   ('No recorded edits' if data else 'Loading…'))
                        if selected.messages:
                            draw_editor(selected.source, key=selected.key, language='markdown',
                                        editable=False, line_numbers=False, path='')
                        return
                    with columns(('history', 'bubble'), sizes=split or (315, 985), padding=4) as panes:
                        with panes.cell('history'):
                            revision = _history(selected, state)
                        with panes.cell('bubble'):
                            _bubble(selected, revision, state)
                        split[:] = panes.sizes()
