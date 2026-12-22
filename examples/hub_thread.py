"""A Hub chat as a thread you read, with a real editor at every edit.

    .venv/bin/python examples/hub_thread.py            # offline sample: a chat with six edits, open at once
    .venv/bin/python examples/hub_thread.py hub        # start on the real Hub instead (read only, GET alone)

Thread: chats on the left (type to filter), the conversation in the middle, its changes on the
right. Prose is text; every changed file is `draw_editor(Source(text, filename))` where the edit
happened, with the file's line numbers and a band on what changed. Diff, Split, Before and After
switch what every editor shows. A row of Changes, or Previous and Next, goes to that edit. Find
keeps the rows of the thread that have every word. Step (sample) plays the next thing that
happens in the open chat: a question, a new edit, the answer.
Sample and Hub switch between the offline chats and the real ones (`~/.config/thermostat-remote`).
Graph is the comparison: `draw_any(hub)` and nothing else.

Levers: TALL (lines an editor shows before it scrolls itself), PAD, GAP, HEAD, ROW, WIDE.
Nothing is written anywhere but this app's own window state under .essential/thread.
"""
from bisect import bisect_right
import os
from pathlib import Path
import sys

# This window's saved state stays inside the experiment.
if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'thread'
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    for kind in ('CONFIG', 'STATE', 'DATA', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(private / kind.lower())

from meltygui import Hub, columns, gui, imgui, os_window, rows
from meltygui.model.hub_thread import Change, Thread, matching
from meltygui.rust import draw_any, draw_button, draw_editor, draw_str, draw_tab, draw_tabs
from meltygui.view.common.editor_view import font

PLACES = ('Sample', 'Hub')
TABS = ('Thread', 'Graph')
MODES = ('Diff', 'Split', 'Before', 'After')
TALL = 40           # lines of an editor in the thread: a longer text scrolls inside it
PAD = 10.           # around prose
GAP = 8.            # between two rows of the thread
HEAD = 26.          # a change's title line
ROW = 30.           # a row of the chat list and of the changes
WIDE = 920.         # the thread's reading width
DIM = (.62, .64, .68, 1.)
MINE = (.16, .2, .3, 1.)
ADDED, REMOVED = (.35, .95, .5, 1.), (1., .42, .42, 1.)      # the counts in a change's line

hubs = {}


def hub_of(place):
    """The offline sample, or the real Hub: made when first shown, read only."""
    if place not in hubs:
        if place == 'Sample':
            from meltygui.model.hub_sample import Sample
            hubs[place] = Hub(Sample(story=True, delay=.2), cache=False)
        else:
            hubs[place] = Hub(cache=False)
    return hubs[place]


# --- the thread -------------------------------------------------------------------------------------
def sides(change, mode):
    """The sides a change shows in `mode`: one that it has nothing of gives way to the one it has."""
    if mode == 'Split':
        return [side for side in (change.before, change.after) if side is not None]
    whole = {'add': 'after', 'delete': 'before'}.get(change.kind)      # all of it is one side: that side has its line numbers
    side = change.side(whole if whole and mode == 'Diff' else mode.lower()) or change.after or change.before
    return [side] if side is not None else []


def tall(row, mode, width, line, code):
    """The height of a row of the thread at `width`: `line` is the text's line height, `code` the editor's."""
    if row.kind == 'head':
        return line + 16.
    if row.kind == 'steps':
        return line + 6.
    if row.kind == 'text':
        return imgui.calc_text_size(row.value, False, width - 2. * PAD)[1] + 2. * PAD
    if row.kind == 'code':
        return min(row.text.count('\n') + 1, TALL) * code + 4.
    shown = sides(row.value, mode)
    return HEAD + min(max((side.lines for side in shown), default=1), TALL) * code + 4.


class Layout:
    """Where each row of a thread is, for the rows, width and fonts it was measured at."""

    def __init__(self):
        self.stamp, self.rows, self.tops, self.heights, self.spots = None, [], [], [], []
        self.keys, self.end = {}, 0.
        self.go = None              # the caller's last `go`: another is a press that names a change

    def measure(self, stamp, rows, mode, width, line, code):
        if stamp == self.stamp:
            return
        top, tops, heights = GAP, [], []
        for row in rows:
            height = tall(row, mode, width, line, code)
            tops.append(top)
            heights.append(height)
            top += height + (GAP if row.kind in ('code', 'change') else 0.)
        self.stamp, self.rows, self.tops, self.heights = stamp, rows, tops, heights
        self.keys = {row.key: at for at, row in enumerate(rows)}
        self.spots = [(row.value.index, at) for at, row in enumerate(rows) if row.kind == 'change']     # (change, row)
        self.end = top + GAP

    def anchor(self, top, height, at):
        """(key, how far below the viewport's top) of the row to hold still while the rows are measured again:
        the change being read while it is in sight, else the first row in sight."""
        tops, heights = self.tops, self.heights
        seen = [row for row in range(len(tops)) if tops[row] + heights[row] > top and tops[row] < top + height]
        if not seen:
            return None
        row = next((row for change, row in self.spots if change == at and row in seen), seen[0])
        return self.rows[row].key, tops[row] - top

@gui(listen=())
def words(input_value: str, look='', width=0., height=0.):
    """Prose, wrapped. `look`: 'mine' (what the person said), 'dim' (who, when, steps)."""
    if look == 'mine':
        imgui.get_window_draw_list().add_rect_filled(0., 0., width, height, imgui.get_color_u32_rgba(*MINE), 6.)
    imgui.set_cursor_pos((PAD, PAD if look != 'dim' else height - imgui.get_text_line_height() - 3.))
    imgui.push_text_wrap_pos(width - PAD)
    if look == 'dim':
        imgui.text_colored(input_value, *DIM)
    else:
        imgui.text_unformatted(input_value)
    imgui.pop_text_wrap_pos()


@gui(listen=())
def title(input_value: Change, read=False, width=0., height=0.):
    """A change's line: its file, what happened to it, what Hub says about its diff."""
    change = input_value
    if read:
        imgui.get_window_draw_list().add_rect_filled(0., 3., 3., height - 3., imgui.get_color_u32_rgba(*ADDED))
    imgui.set_cursor_pos((PAD, (height - imgui.get_text_line_height()) * .5))
    imgui.text_unformatted(change.name)
    for text, color in ((f'+{change.added}' * bool(change.added), ADDED), (f'-{change.removed}' * bool(change.removed), REMOVED),
                        (', '.join(filter(None, ({'add': 'new file', 'delete': 'deleted'}.get(change.kind, ''), *change.notes,
                                                 f'from line {change.first}' * bool(change.first)))), DIM)):
        if text:
            imgui.same_line(spacing=12.)
            imgui.text_colored(text, *color)


@gui
def changed(input_value: Change, mode='Diff', read=False, find='', width=0., height=0.):
    """One changed file: its line, and its code in real editors."""
    change = input_value
    title(change, read=read, left=0., top=0., width=width, height=HEAD)
    shown = sides(change, mode)
    if not shown:
        return words('Hub recorded no lines for this change.', look='dim', left=0., top=HEAD, width=width, height=height - HEAD)
    share = width / len(shown)
    for at, side in enumerate(shown):
        # `path` ends in no code suffix: the text is a part of a file, so no lint and no project of its own.
        draw_editor(side.source, key=side.which, editable=False, language=change.language, fold_defaults=False, line_numbers=side.numbers,
                    marks=side.marks, search=find, path=side.source.path + '#', left=at * share, top=HEAD,
                    width=share - (GAP if at < len(shown) - 1 else 0.), height=height - HEAD)


@gui(scroll=True, no_save=('layout',))
def reader(input_value: int, layout: Layout, thread: Thread = None, mode='Diff', find='', go=0, width=0., height=0.,
           scroll_offset=(0., 0.), event=None, draw_state=None):
    """The thread. The value is the change being read (-1: none in sight yet): a scroll returns the one in sight.
    Another `go` is a press: the thread goes to the change the value names, also when it was the one being read."""
    event.scrolled()            # asked on every run: a scroll declares the rows that came into sight
    if thread is None:
        return False, input_value
    listed = thread.find(find) if find else thread.rows
    pushed, _, code = font()
    if pushed:
        imgui.pop_font()
    room = min(width - 2. * GAP, WIDE)
    left = max((width - room) * .5, GAP)
    top, stamp = scroll_offset[1], (thread.version, find, mode, room, code)
    held = layout.anchor(top, height, input_value) if layout.stamp not in (None, stamp) else None
    layout.measure(stamp, listed, mode, room, imgui.get_text_line_height(), code)
    tops, heights, spots = layout.tops, layout.heights, layout.spots
    reach = max(layout.end - height, 0.)
    if held is not None and held[0] in layout.keys:
        # Measured again (a mode, a width, a new edit): what was being read stays where it was in sight.
        top = max(min(tops[layout.keys[held[0]]] - held[1], reach), 0.)
    at = input_value
    if go != layout.go and layout.go is not None and spots:
        # A press names a change: go to it, a little of what was said before it in sight.
        row = next((row for change, row in spots if change >= at), spots[-1][1])
        top = max(min(tops[row] - GAP, reach), 0.)
    elif spots:
        # The one being read: the caller's while any of it is in sight, else the first in sight, else the last above.
        seen = [change for change, row in spots if tops[row] + heights[row] > top and tops[row] < top + height]
        above = [change for change, row in spots if tops[row] < top]
        at = at if at in seen else seen[0] if seen else above[-1] if above else -1
    layout.go = go
    if top != scroll_offset[1]:
        draw_state.scroll_offset = (0., top)
    first = max(bisect_right(tops, top) - 1, 0)
    for index in range(first, len(listed)):
        if tops[index] > top + height:
            break
        row, place = listed[index], dict(key=listed[index].key, left=left, top=tops[index], width=room, height=heights[index])
        if row.kind == 'change':
            changed(row.value, mode=mode, read=row.value.index == at, find=find, **place)
        elif row.kind == 'code':
            draw_editor(row.value[1], editable=False, language=row.value[0], line_numbers=False, search=find, path=row.value[1].path + '#', **place)
        else:
            words(row.value if row.kind in ('text', 'head') else row.text,
                  look='mine' if row.mine and row.kind == 'text' else 'dim' if row.kind != 'text' else '', **place)
    if not listed:
        words('Nothing in this chat has those words.' if find else 'No messages yet.', look='dim', key='empty', left=left, top=GAP, width=room, height=40.)
    words('', key='end', left=0., top=max(layout.end - 1., 0.), width=1., height=1.)       # the scroll range
    return at != input_value, at


# --- the lists beside it ----------------------------------------------------------------------------
@gui(scroll=True)
def chat_list(input_value: str, hub: Hub = None, find='', width=0.):
    """Hub's chats, newest first, those that have every word of `find`. The value is the open chat's id."""
    found = matching(hub.chats, find)
    picked = input_value
    for at, chat in enumerate(found):
        mark = '> ' if chat.running else '* ' if chat.unread else ''
        if draw_tab(f'{mark}{chat.title}', selected=chat.id == input_value, key=chat.id, left=0., top=at * ROW, width=width, height=ROW - 2.)[0]:
            picked = chat.id
    if not found:
        words(hub.state or ('No chat has those words.' if find else 'No chats.'), look='dim', key='none', left=0., top=0., width=width, height=60.)
    return picked != input_value, picked


@gui(scroll=True)
def change_list(input_value: int, thread: Thread = None, width=0.):
    """The thread's changes in order. The value is the one being read. Returns (pressed, the one pressed): a press
    on the one being read is a press too, the thread goes back to it."""
    pressed, picked = False, input_value
    for change in thread.changes if thread is not None else ():
        counts = ' '.join(filter(None, (f'+{change.added}' * bool(change.added), f'-{change.removed}' * bool(change.removed))))
        if draw_tab(f"{change.name.rsplit('/', 1)[-1]}  {counts}", selected=change.index == input_value, key=change.key,
                    left=0., top=change.index * ROW, width=width, height=ROW - 2.)[0]:
            pressed, picked = True, change.index
    return pressed, picked


START = 'Hub' if 'hub' in sys.argv[1:] else 'Sample' if 'sample' in sys.argv[1:] else None


@os_window(name='Hub thread', app_id='hub-thread-live' if START == 'Hub' else 'hub-thread', width=1440, height=900)
def main(split: list, tab='Thread', place='Sample', mode='Diff', sample_chat='', hub_chat='',
         chats='', find='', at=-1, go=0, draw_state=None):
    global START
    if START:
        draw_state.place = place = START
        START = None
    hub = hub_of(place)
    with rows(('bar', 'body'), fixed=(40, None), padding=0) as frame:
        threaded = tab == 'Thread'
        # The same cells in every tab and place: a window as narrow as the bar allows stays valid through a switch.
        with frame.cell('bar'), columns(('place', 'tab', 'mode', 'back', 'next', 'step', 'label', 'find'), key='bar', padding=0,
                                        fixed=(130, 140, 250, 84, 56, 56, 68, None)) as bar:
            with bar.cell('place'):
                picked, place = draw_tabs(place, options=PLACES, height=32)
                if picked:
                    draw_state.place, draw_state.at = place, -1
                    hub = hub_of(place)
                    at = -1
            with bar.cell('tab'):
                picked, tab = draw_tabs(tab, options=TABS, height=32)
                if picked:
                    draw_state.tab = tab
            with bar.cell('mode'):
                if threaded:
                    picked, mode = draw_tabs(mode, options=MODES, height=32)
                    if picked:
                        draw_state.mode = mode
            with bar.cell('back'):
                if threaded and draw_button('Previous', height=32)[0]:
                    at, go = max(at - 1, 0), go + 1
                    draw_state.at, draw_state.go = at, go
            with bar.cell('next'):
                if threaded and draw_button('Next', height=32)[0]:
                    at, go = at + 1, go + 1
                    draw_state.at, draw_state.go = at, go
            with bar.cell('step'):
                if place == 'Sample' and draw_button('Step', height=32)[0]:
                    hub.link.tick()
            with bar.cell('label'):
                if threaded:
                    words('Find', look='dim', height=30)
            with bar.cell('find'):
                if threaded:
                    typed, find = draw_str(find, height=32)
                    if typed:
                        draw_state.find = find
        with frame.cell('body'):
            if tab == 'Graph':
                draw_any(hub, name='graph')
                return
            open_chat = sample_chat if place == 'Sample' else hub_chat
            chat = (hub.chats.get(open_chat) if open_chat else None) or hub.chats.get(0)
            thread = chat.thread if chat is not None else None
            with columns(('chats', 'thread', 'changes'), sizes=split or (300, None, 260), padding=0) as panes:
                with panes.cell('chats'), rows(('find', 'list'), fixed=(36, None), key='chats', padding=0) as side:
                    with side.cell('find'), columns(('label', 'field'), fixed=(64, None), key='find', padding=0) as field:
                        with field.cell('label'):
                            words('Chats', look='dim', height=30)
                        with field.cell('field'):
                            typed, chats = draw_str(chats, height=32)
                            if typed:
                                draw_state.chats = chats
                    with side.cell('list'):
                        pressed, opened = chat_list(chat.id if chat is not None else '', hub=hub, find=chats)
                        if pressed:
                            setattr(draw_state, 'sample_chat' if place == 'Sample' else 'hub_chat', opened)
                            draw_state.at = -1
                with panes.cell('thread'), rows(('title', 'read'), fixed=(34, None), key='thread', padding=0) as middle:
                    with middle.cell('title'):
                        if chat is None:
                            words(hub.state or 'No chats.', look='dim', name='state')
                        else:
                            count = len(thread.changes)
                            words(f"{chat.title}    {chat.project.name} on {chat.computer.name}    "
                                  f"{count} change{'s' * (count != 1)} +{thread.added} -{thread.removed}    {chat.state or chat.status}", look='dim', name='title')
                    with middle.cell('read'):
                        moved, read = reader(at, thread=thread, mode=mode, find=find, go=go, key=chat.id if chat is not None else '')
                        if moved:
                            draw_state.at = at = read
                with panes.cell('changes'):
                    pressed, read = change_list(at, thread=thread, key=chat.id if chat is not None else '')
                    if pressed:
                        draw_state.at, draw_state.go = read, go + 1
                split[:] = panes.sizes()
