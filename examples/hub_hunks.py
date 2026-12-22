"""Run .venv/bin/python examples/hub_hunks.py, adding --live for Hub's read-only stream."""
from functools import lru_cache
import os
from pathlib import Path
import sys
from textwrap import wrap
from urllib.parse import parse_qs, urlsplit

if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'hunks'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

from meltygui import columns, gui, imgui, os_window, rows
from meltygui.model.hub_live import Feed
from meltygui.model.hub_model import Hub, Message
from meltygui.rust import draw_any, draw_button, draw_editor, draw_str, draw_tab, draw_tabs


class Sample(Feed):
    def start(self, transcript):
        self.transcript = transcript
        chats = [dict(id=key, title=title, project=project, model='Codex', computer='Studio')
                 for key, title, project in [('wind', 'Keep gusts in the forecast', 'Weather'),
                                             ('units', 'Switch to Celsius', 'Weather'),
                                             ('tide', 'Remove the old gauge', 'Harbor'),
                                             ('plan', 'Plan the harbor map', 'Harbor')]]
        self._publish('', self.listing, dict(conversations=chats, stars=['local:wind']))

    def watch(self, owner, path):
        key = parse_qs(urlsplit(path).query)['id'][0]
        if path not in self.latest.data:
            self._publish('', path, self.transcript(sample(key)))


def sample(key):
    messages, activities = [], []

    def say(role, text):
        messages.append(dict(role=role, text=text, order=len(messages) + len(activities)))

    def edit(*files):
        activities.append(dict(kind='edit', files=files, order=len(messages) + len(activities)))

    if key == 'wind':
        say('user', 'The hourly chart smooths away the strongest gusts. Can we keep them visible?')
        say('assistant', 'I’ll keep the average for the line and use the peak for each bar.')
        edit(dict(path='forecast/hourly.py', rows=[
            ['hunk', 0, 0, '@@ -34,5 +34,6 @@', []],
            ['ctx', 34, 34, 'def hourly(samples):'],
            ['ctx', 35, 35, '    for hour, winds in group(samples):'],
            ['ctx', 36, 36, '        mean = sum(winds) / len(winds)'],
            ['del', 37, 0, '        yield hour, mean'],
            ['add', 0, 37, '        peak = max(winds)'],
            ['add', 0, 38, '        yield hour, mean, peak'],
            ['ctx', 38, 39, ''],
            ['hunk', 0, 0, '@@ -86,3 +87,4 @@'],
            ['ctx', 86, 87, 'def plot(series):'],
            ['del', 87, 0, '    for hour, mean in series:'],
            ['add', 0, 88, '    for hour, mean, peak in series:'],
            ['add', 0, 89, '        bar(hour, peak)'],
            ['ctx', 88, 90, '        line(hour, mean)']]))
        say('user', 'What happens with a single reading?')
        edit(dict(path='tests/test_hourly.py', kind='add', diff="""@@ -0,0 +1,5 @@
+def test_single_reading():
+    assert list(hourly([(9, 14)])) == [(9, 14, 14)]
+
+def test_gust():
+    assert list(hourly([(9, 4), (9, 24)])) == [(9, 14, 24)]"""))
        say('assistant', 'The peak meets the average for one reading. Two readings can show a gust.')
    if key == 'units':
        say('user', 'Use Celsius for the weather station.')
        edit(dict(path='station.ts', reconstructed=True, execution_uncertain=True,
                  diff='@@ -8 +8 @@\n-const units = "F";\n+const units = "C";'))
    if key == 'tide':
        say('user', 'Take out the temporary gauge.')
        edit(dict(path='harbor/gauge.py', truncated=True, kind='delete',
                  diff='@@ -1,6 +0,0 @@\n-def gauge(depth):\n-    return int(depth)'))
    if key == 'plan':
        say('user', 'Where should the tide marks go?')
        say('assistant', 'Along the eastern breakwater, just above the waterline.')
    return dict(messages=messages, activities=activities)


MODES = ('Compare', 'Before', 'After', 'Outline')
VIEWS = ('Changes', 'Prose', 'Graph')
FILTERS = ('All', 'Working', 'Starred')
BLUE = (.047, .092, .16, 1.)
SLATE = (.052, .061, .077, 1.)
HEADER = (.085, .103, .138, 1.)
LIMIT = 8


@lru_cache(maxsize=2)
def pages(timeline, query):
    """Keep the speech around each matching patch. Page by patch, independent of message length."""
    result, page, context = [], [], []
    count = 0
    for entry in timeline:
        if isinstance(entry, Message):
            context.append(entry)
            continue
        for n, patch in enumerate(entry.hunks):
            if query.casefold() not in patch.searchable:
                continue
            if count == LIMIT:
                result.append(page)
                page, count = [], 0
            page.extend(context[-2:])
            context.clear()
            page.append((entry, n, patch))
            count += 1
    if not query:
        page.extend(context[:2] if count else context)
    if page:
        result.append(page)
    return result


@gui
def bubble(input_value, width=None, height=None):
    imgui.set_cursor_pos((10, 6))
    imgui.text_unformatted(input_value)


@gui(scroll=True)
def sidebar(input_value, selected='', width=None):
    for i, chat in enumerate(input_value.values()):
        marker = '★ ' if chat.starred else '▶ ' if chat.working else ''
        title = marker + ' '.join(chat.title.split())
        if draw_tab(title, selected=chat.key == selected, key=chat.key, left=0, top=i * 36,
                    width=width - 12, height=34)[0]:
            return True, chat.key
    return False, selected


def show(side, name, height, left, width, query, top=34):
    # Suppress implicit disk/project navigation. The Source still knows its original basename.
    term = query if query in side.text else ''
    draw_editor(side.source, key=(name, int(bool(term))), path='hub://excerpt', editable=False, widgets=False,
                complete=False, language=side.language, line_numbers=side.numbers, marks=side.marks, search=term,
                fold_defaults=False, left=left, top=top, width=width, height=height - 34)


@gui
def card(input_value, mode='Compare', query='', status='', opened=False, width=None, height=None):
    patch = input_value
    before, after = patch.before, patch.after
    add, remove = len(after.changed) if after else 0, len(before.changed) if before else 0
    location, detail = patch.path, patch.heading
    side = after if add else before
    if side and side.changed:
        row = side.changed[0]
        if side.numbers[row]:
            location += f':{side.numbers[row]}'
        if mode == 'Outline':
            detail = side.text.split('\n', row + 1)[row].strip()
    note = '    '.join(s for s in (status if status != 'completed' else '', patch.note, detail) if s)
    if mode == 'Before' and not before:
        note = 'No lines before    ' + note
    elif mode == 'After' and not after:
        note = 'No lines after    ' + note
    imgui.set_cursor_pos((10, 8))
    imgui.text_unformatted(f'{location}     -{remove}  +{add}    {note}')
    pressed = draw_button('Close' if opened else 'Focus', left=width - 78, top=2, width=76, height=29)[0]
    if mode != 'Outline':
        both = before and after and mode == 'Compare'
        stacked = both and width < 820
        span = (width - 4) / 2 if both and not stacked else width
        half = (height - 38) / 2 if stacked else height - 34
        if before and mode != 'After':
            show(before, 'old', half + 34, 0, span, query)
        if after and mode != 'Before':
            show(after, 'new', half + 34, width - span, span, query, 38 + half if stacked else 34)
    return pressed, input_value


@gui(scroll=True)
def thread(input_value, mode='Compare', query='', focus='', width=None, height=None):
    top, span = 0, width - 14
    for i, item in enumerate(input_value):
        if isinstance(item, Message):
            if focus:
                continue
            words = ' '.join(item.text.split()) or '[Attachment]'
            lines = wrap(f'{item.label}     {words}', max(12, int((span - 24) / 9)))
            if len(lines) > 4 or item.truncated:
                lines = lines[:4]
                lines[-1] += '…'
            tall = len(lines) * 21 + 12
            bubble('\n'.join(lines), key=i, top=top, left=0, height=tall, width=span,
                   tint=BLUE if item.role == 'user' else SLATE)
        else:
            activity, n, patch = item
            key = f'{activity.key}/{n}'
            if focus and key != focus:
                continue
            chosen = 'Compare' if focus and mode == 'Outline' else mode
            sides = (patch.before if chosen != 'After' else None, patch.after if chosen != 'Before' else None)
            count = max((len(s.numbers) for s in sides if s), default=0)
            tall = 34
            if focus:
                tall = height
            elif mode != 'Outline' and count:
                body = 6 + min(count, 10) * 23
                tall += 2 * body + 4 if span < 820 and all(sides) else body
            if card(patch, key=key, status=activity.status, mode=chosen, query=query, opened=bool(focus),
                    left=0, top=top, width=span, height=tall, tint=HEADER)[0]:
                return True, '' if focus else key
        top += tall + 8
    return False, focus


@gui
def reader(input_value, mode='Compare', query='', number=0, focus='', draw_state=None, cache=None, width=None):
    chat = input_value
    answer = chat.answer
    if not answer.get('timeline'):
        imgui.text_unformatted(answer.get('error') or ('No messages yet' if 'timeline' in answer else 'Loading…'))
        return
    switched, mode = draw_tabs(mode, options=MODES, width=None, height=34)
    if switched:
        draw_state.mode = mode
    groups = pages(answer['timeline'], query)
    edits = [(i, f'{row[0].key}/{row[1]}') for i, page in enumerate(groups) for row in page if isinstance(row, tuple)]
    if focus and (number, focus) not in edits:
        draw_state.focus = focus = ''
    if edits:
        if width >= 530:
            imgui.same_line()
        if focus:
            position = edits.index((number, focus))
            for label, step in [('Prev edit', -1), ('Next edit', 1)]:
                if draw_button(label, key=label, width=None, height=34)[0]:
                    position = (position + step) % len(edits)
                    number, focus = edits[position]
                    draw_state.number, draw_state.focus = number, focus
                imgui.same_line()
            imgui.text(f'{position + 1}/{len(edits)}')
        elif draw_button('First edit', width=None, height=34)[0]:
            number, focus = edits[0]
            draw_state.number, draw_state.focus = number, focus
            cache.wake_next(cache.current)
    if width >= 775:
        imgui.same_line()
    imgui.text(' Find in changes ')
    imgui.same_line()
    changed, query = draw_str(query, height=34)
    if changed:
        draw_state.query = query
        draw_state.number = number = 0
        draw_state.focus = focus = ''
        groups = pages(answer['timeline'], query)
        cache.wake_next(cache.current)
    if not groups:
        imgui.text('No matching changes')
        return
    number = min(number, len(groups) - 1)
    if len(groups) > 1 and not focus:
        for label, step in [('Previous', -1), ('Next', 1)]:
            if draw_button(label, width=None, key=label)[0]:
                draw_state.number = number = (number + step) % len(groups)
                draw_state.focus = focus = ''
            imgui.same_line()
        imgui.text(f'{number + 1} / {len(groups)}')
    if answer['truncated']:
        imgui.text('Earlier history omitted by Hub')
    page = groups[number]
    pressed, target = thread(page, mode=mode, query=query, focus=focus, key=(number, focus))
    if pressed:
        draw_state.focus = target
        cache.wake_next(cache.current)


if __name__ == '__main__':
    live = '--live' in sys.argv
    hub = Hub() if live else Hub(_feed=Sample(10))

    @lru_cache(maxsize=1)
    def results(query, choice):
        index = hub.chats.find(query) if query else hub.chats
        if choice == 'Starred':
            return index.where(lambda chat: chat.starred)
        if choice == 'Working':
            return index.where(lambda chat: chat.working)
        return index

    @gui
    def browser(input_value, query='', choice='All', draw_state=None):
        changed, choice = draw_tabs(choice, options=FILTERS, height=34)
        if changed:
            draw_state.choice = choice
        imgui.text(' Find chat')
        imgui.same_line()
        typed, query = draw_str(query, height=32)
        if typed:
            draw_state.query = query
        index = results(query, choice)
        chat = index.get(input_value) or index.get(0)
        if not chat:
            imgui.text_unformatted('No matching chats' if hub.chats else hub.status)
            return False, input_value
        clicked, target = sidebar(index, selected=chat.key, key=(query, choice))
        selected = target if clicked else chat.key
        return selected != input_value, selected

    @gui
    def toolbar(input_value, title=''):
        changed, view = draw_tabs(input_value, options=VIEWS, width=None, height=34)
        imgui.same_line()
        imgui.text_unformatted(f'    {"Live" if live else "Sample"}     {hub.status}      {title}')
        return changed, view

    @os_window(name='Hub hunks' if live else 'Hub hunks   /   Sample', app_id='hub-hunks-live' if live else 'hub-hunks',
               width=1300, height=790)
    def app(split: list, view='Changes', selected='', draw_state=None):
        chat = hub.chats.get(selected) or hub.chats.get(0)
        with rows(('top', 'body'), fixed=(42, None), padding=0) as frame:
            with frame.cell('top'):
                title = f'{chat.project_name}    /    {chat.title}' if chat else ''
                changed, view = toolbar(view, title=title)
                if changed:
                    draw_state.view = view
            with frame.cell('body'):
                if view == 'Graph':
                    draw_any(hub, name='graph')
                    return
                with columns(('chats', 'conversation'), sizes=split or (280, None), padding=6) as panes:
                    with panes.cell('chats'):
                        picked, target = browser(selected)
                        if picked:
                            if chat and chat.key != target:
                                chat.release()
                            draw_state.selected = target
                            chat = hub.chats.get(target)
                    with panes.cell('conversation'):
                        if not chat:
                            imgui.text_unformatted(hub.status)
                        elif view == 'Prose':
                            draw_editor(chat.source, key=chat.key, language='markdown', editable=False, path='hub://prose')
                        else:
                            reader(chat, key=chat.key)
                    split[:] = panes.sizes()
