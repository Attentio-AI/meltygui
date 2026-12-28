"""Browse Hub conversations and inspect recorded changes in the same editors as local code."""
import re
from bisect import bisect_right
from contextlib import nullcontext
from functools import cached_property

from meltygui import Hub, Source, columns, gui, imgui, rows
from meltygui.core.input import mouse_cursor
from meltygui.model.hub_edits import Edit, language
from meltygui.model.hub_model import Chat, Message, local_time
from meltygui.rust import (
    draw_any,
    draw_button,
    draw_diff,
    draw_dropdown,
    draw_editor,
    draw_str,
    draw_tabs,
)
from meltygui.view.common.history_view import _fit
from meltygui.view.common.value_view import PAD, ROUND

MODES = ('Thread', 'Files', 'Source', 'Inspect')
LENSES = ('Diff', 'Split', 'Before', 'After', 'Values')
FENCE = re.compile(r'^```([\w+-]*)[^\n]*\n(.*?)^```[ \t]*$\n?', re.S | re.M)
GAP = 8.
BAR = 30.


@gui(cursor=mouse_cursor.HAND)
def _entry(input_value: str, detail='', selected=False, event=None, width=0., height=0.):
    title_color = (.66578434, .99905338, 1.30455, 1.)
    detail_color = (.418625, .699125, .95625, .78)
    ink = imgui.get_window_draw_list()
    hot = event.is_hovered()
    if hot or selected:
        fill = (.19734667, .40742667, .6, .4) if selected else (.026244, .037908, .0486, 1.)
        ink.add_rect_filled(0., 0., width, height, fill, ROUND)
    ink.add_text(PAD, PAD, title_color, _fit(input_value, width - PAD * 2))
    ink.add_text(PAD, PAD + imgui.get_text_line_height() + 2, detail_color, _fit(detail, width - PAD * 2))
    return event.left_mouse_clicked(), input_value


@gui(scroll=True)
def _list(input_value: str, items, event, height, scroll_offset=(0., 0.)):
    event.scrolled()
    if not items:
        return False, input_value
    pitch = imgui.get_text_line_height() * 2 + 2 * PAD + 6
    first = max(0, int(scroll_offset[1] // pitch))
    last = len(items) - 1
    stop = min(last, first + int(height // pitch) + 2)
    picked = None
    for i in (*range(first, stop), last):
        item = items[i]
        if isinstance(item, Chat):
            key = item.key
            title = ('★  ' if item.starred else '') + ' '.join(item.title.split())
            detail = ('Running    ' if item.running else '') + f'{item.project.name}    {item.computer.name}    {item.model}'
        else:
            key = item.id
            title = item.display_path.rsplit('/', 1)[-1]
            detail = f'{local_time(item.when)}    +{item.added}  -{item.removed}    {item.display_path}'
        if _entry(title, detail=detail, selected=key == input_value, key=key, top=i * pitch, height=pitch - 2)[0]:
            picked = key
    return picked is not None, picked or input_value


@gui
def _change(input_value: Edit, lens='Diff', find='', width=0., draw_state=None):
    edit = input_value
    if lens not in LENSES:
        lens = 'Diff'
    imgui.text_disabled(_fit(edit.label, width))
    if edit.changed:
        if draw_button('Reset', name='reset', width=None, height=BAR)[0]:
            edit.reset()
        imgui.same_line()
    if width < 365:
        picked, lens = draw_dropdown(lens, choices=LENSES, height=BAR)
    else:
        picked, lens = draw_tabs(lens, options=LENSES, height=BAR)
    if picked:
        draw_state.lens = lens
    if lens == 'Values':
        if width < 480:
            draw_any(edit.after, expand=2)
        else:
            values, code = columns(1, 2, mins=(130, 180), padding=0)
            with values:
                draw_any(edit.after, expand=2)
            with code:
                draw_editor(edit.after, language=edit.language, search=find, fold_defaults=False)
    elif lens == 'Split':
        draw_diff(edit.before, edit.after)
    else:
        marks = edit.marks(lens)
        draw_editor(edit.source(lens), name=lens, editable=lens == 'After', language=edit.language, search=find,
                    line_numbers=edit.numbers(lens), marks={'diff': marks} if marks else None, fold_defaults=False)


class Block:
    """A piece of the conversation. Only visible code blocks need an editor."""
    def __init__(self, key, kind, text, value=None):
        self.key, self.kind, self.text, self.value = key, kind, text, value

    @cached_property
    def source(self):
        source = Source(self.text, '/dev/null/hub/message')
        source.fixed = True
        return source

    def height(self, width, line):
        if self.kind == 'heading':
            return line + GAP * 2
        if self.kind == 'edit':
            return BAR + line + 2 * GAP + min(18, max(6, len(self.value.lines))) * (line + 3)
        if self.kind == 'code':
            return min(18, self.text.count('\n') + 1) * (line + 3) + GAP
        return imgui.calc_text_size(self.text, False, max(width - 2 * GAP, 1.))[1] + 2 * GAP


def _blocks(timeline, find):
    words = find.casefold().split()
    for entry in timeline:
        if isinstance(entry, Edit):
            if words and not all(word in entry.search for word in words):
                continue
            yield Block(entry.id, 'edit', entry.label, entry)
        elif isinstance(entry, Message):
            text = entry.text or '[Attachment]'
            if words and not all(word in text.casefold() for word in words):
                continue
            key = f'{entry.role}/{entry.timestamp}/{entry.order}'
            yield Block(key, 'heading', f'{entry.who}    {local_time(entry.timestamp)}')
            kind = 'mine' if entry.role == 'user' else 'text'
            start = 0
            for match in FENCE.finditer(text):
                if part := text[start:match.start()].strip():
                    yield Block((key, start), kind, part)
                label = match[1].lower()
                syntax = language('.' + label)
                yield Block((key, match.start(), 'code'), 'code', match[2].rstrip('\n'),
                            label if syntax == 'text' and label else syntax)
                start = match.end()
            if part := text[start:].strip():
                yield Block((key, start), kind, part)


class Layout:
    def __init__(self):
        self.timeline = self.size = self.go = None
        self.blocks = self.tops = ()
        self.end = 0.

    def measure(self, timeline, find, width, top, height, go):
        line = imgui.get_text_line_height()
        size = (find, width, line)
        if self.timeline is not timeline or self.size != size:
            old = max(0, bisect_right(self.tops, top) - 1)
            anchor = self.blocks[old].key if self.blocks and self.size[0] == find else None
            offset = top - self.tops[old] if anchor is not None else 0.
            if self.size and self.size[0] != find:
                top = 0.
            self.blocks = list(_blocks(timeline, find))
            self.tops, self.end = [], GAP
            for block in self.blocks:
                self.tops.append(self.end)
                if block.key == anchor:
                    top = self.end + offset
                self.end += block.height(width, line) + GAP
            self.size, self.timeline = size, timeline
        if self.go is not None and self.go != go and go:
            for block, y in zip(self.blocks, self.tops):
                if block.key == go[0]:
                    top = y - GAP
                    break
        self.go = go
        return max(0., min(top, self.end - height))


@gui(listen=())
def _words(input_value: str, kind='', width=0., height=0.):
    if kind == 'mine':
        ink = imgui.get_window_draw_list()
        ink.add_rect_filled(0., 0., width, height, (.19734667, .40742667, .6, .4), ROUND)
    imgui.set_cursor_pos((GAP, GAP))
    if kind == 'heading':
        imgui.text_disabled(input_value)
    else:
        imgui.push_text_wrap_pos(width - GAP)
        imgui.text_unformatted(input_value)
        imgui.pop_text_wrap_pos()


@gui(scroll=True, no_save=('layout',))
def _thread(input_value: Chat, layout: Layout, find='', go=(), width=0., height=0., event=None,
            scroll_offset=(0., 0.), draw_state=None):
    event.scrolled()
    room = max(1., min(width - 2 * GAP, 960.))
    left = (width - room) * .5
    top = layout.measure(input_value.timeline, find, room, scroll_offset[1], height, go)
    if top != scroll_offset[1]:
        draw_state.scroll_offset = (0., top)
    for i in range(max(bisect_right(layout.tops, top) - 1, 0), len(layout.blocks)):
        block, y = layout.blocks[i], layout.tops[i]
        if y > top + height:
            break
        end = layout.tops[i + 1] if i + 1 < len(layout.tops) else layout.end
        place = dict(key=block.key, top=y, height=end - y - GAP)
        if block.kind == 'edit':
            _change(block.value, find=find, left=0., **place)
        elif block.kind == 'code':
            draw_editor(block.source, editable=False, language=block.value, line_numbers=False,
                        search=find, fold_defaults=False, left=0., **place)
        else:
            _words(block.text, kind=block.kind, left=left, width=room, **place)
    if not layout.blocks:
        _words('No matches' if find else 'No messages yet', kind='heading', height=40.)
    _words('', key='end', left=0., top=max(layout.end - 1., 0.), width=1., height=1.)


@gui
def _files(input_value: Chat, find='', selected='', pinned='', hunk=0, width=0., draw_state=None):
    edits = input_value.edits
    if find:
        edits = edits.find(find)
    if not edits:
        imgui.text_disabled('No matching changes' if find else 'No recorded changes')
        return
    edit = next((e for e in edits if e.id == selected), edits[0])
    history = input_value.files[edit.path]
    earlier = next((e for e in history if e.id == pinned), None)
    if width < 480:
        choices = {f'{i + 1}  {e.display_path}': e.id for i, e in enumerate(edits)}
        pick, selected = draw_dropdown(edit.id, choices=choices)
        panel = nullcontext()
    else:
        changes, panel = columns(230, ..., mins=(125, 245))
        with changes:
            pick, selected = _list(edit.id, items=edits)
    if pick:
        draw_state.selected = selected
        draw_state.hunk = hunk = 0
        edit = next(e for e in edits if e.id == selected)
        history = input_value.files[edit.path]
        earlier = next((e for e in history if e.id == pinned), None)
    with panel:
        if len(history) > 1:
            if draw_button('Unpin' if earlier else 'Pin result', width=None)[0]:
                earlier = None if earlier else edit
                draw_state.pinned = earlier.id if earlier else ''
            imgui.same_line()
            caption = f'Revision {history.index(edit) + 1} of {len(history)}'
            if earlier:
                caption += f'    Pinned {history.index(earlier) + 1}'
            imgui.text_disabled(caption)
        if earlier and earlier is not edit:
            imgui.text_disabled('Recorded excerpts    ' + edit.display_path)
            draw_diff(earlier.after, edit.after, key=(earlier.id, edit.id))
            return
        if len(edit.hunks) > 1:
            options = {'All changes': 0}
            for i, part in enumerate(edit.hunks, 1):
                line = part.lines[0]
                options[f'Hunk {i}    Line {line.new or line.old or "?"}'] = i
            if hunk not in options.values():
                hunk = 0
            _, hunk = draw_dropdown(hunk, choices=options)
            draw_state.hunk = hunk
            if hunk:
                part = edit.hunks[hunk - 1]
                draw_diff(part.before, part.after, key=(edit.id, hunk))
                return
        _change(edit, find=find, key=edit.id)


@gui
def _conversation(input_value: Chat, mode='Thread', find='', go=(), width=0., draw_state=None):
    chat = input_value
    imgui.text_unformatted(_fit(chat.title, width))
    if width < 315:
        _, mode = draw_dropdown(mode, choices=MODES)
        draw_state.mode = mode
    else:
        _, mode = draw_tabs(mode, options=MODES)
        draw_state.mode = mode
    if chat.state:
        imgui.text_disabled(chat.state)
        if not chat.timeline:
            return
    if mode == 'Inspect':
        draw_any(chat, expand=1)
        return
    imgui.text_disabled('Find')
    imgui.same_line()
    _, find = draw_str(find)
    draw_state.find = find
    if mode == 'Source':
        draw_editor(chat.source, editable=False, language='markdown', search=find, line_numbers=False)
    elif mode == 'Files':
        _files(chat, find=find)
    else:
        edits = chat.edits.find(find) if find else chat.edits
        if edits and width >= 740:
            main, changes = columns(..., 200, mins=(380, 130), padding=0)
            with changes:
                imgui.text_disabled(f'Changes    {len(edits)}')
                picked, key = _list(go[0] if go else '', items=edits)
                if picked:
                    draw_state.go = go = (key, go[1] + 1 if go else 1)
        else:
            main = nullcontext()
        with main:
            _thread(chat, find=find, go=go)


@gui(no_save=('input_value',))
def draw_chat(input_value: Hub | Chat = None, selected='', query='', browsing=True,
              draw_state=None, canvas=None, width=0.):
    """Browse a Hub or show a single Chat. Editing an excerpt changes only its in-memory Source."""
    if not isinstance(input_value, (Hub, Chat)):
        imgui.text_disabled('No chat selected')
        return
    with rows(1, mins=420, padding=0)[0] if canvas.height is None else nullcontext():
        if isinstance(input_value, Chat):
            _conversation(input_value, key=input_value.key)
            return
        hub = input_value
        compact = width < 680 and canvas.width is not None
        if compact:
            if draw_button('Conversation' if browsing else 'Chats', width=None)[0]:
                draw_state.browsing = browsing = not browsing
            sidebar = main = nullcontext()
        else:
            sidebar, main = columns(285, ..., mins=(174, 250) if canvas.width is not None else (260, 540))
        chat = hub.chats.get(selected) if selected else None
        if not compact or browsing:
            with sidebar as size:
                imgui.text_disabled(_fit(hub.status, size[0]) if size else hub.status)
                imgui.text_disabled('Search')
                imgui.same_line()
                _, query = draw_str(query)
                draw_state.query = query
                found = hub.chats.find(query) if query else hub.chats
                if found:
                    if chat is None:
                        chat = found[0]
                        draw_state.selected = chat.key
                    picked, key = _list(chat.key, items=tuple(found.values()), key='chats')
                    if picked:
                        chat = hub.chats[key]
                        draw_state.selected = key
                        draw_state.browsing = False
                elif query:
                    imgui.text_disabled('No matching chats')
        if not compact or not browsing:
            with main:
                if chat is None and hub.chats:
                    chat = hub.chats[0]
                if chat is not None:
                    _conversation(chat, key=chat.key)
                else:
                    imgui.text_disabled(hub.status)
