"""Browse file or definition history and open the selected change in the shared diff editor."""
import os
from contextlib import nullcontext

from meltygui import columns, gui, imgui, rows
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_any import is_default_for
from meltygui.model.source_history_model import Commit, History
from meltygui.model.source_model import Source
from meltygui.model.source_scope_model import Scope
from meltygui.rust import draw_button, draw_diff, draw_str, draw_tab, draw_tabs
from meltygui.view.common.diff_view import Alignment
from meltygui.view.common.value_view import PAD, ROUND

MODES = ('Commit', 'Compare with disk', 'Message')
GROUPS = ('Branches', 'Tags', 'Worktrees')


class Changes(Alignment):
    """Open a new comparison at the first relevant change without disturbing later scrolling."""
    def __init__(self):
        super().__init__()
        self.revision = None
        self.blank = Source('', 'empty.py')
        self.blank.fixed = True

    def follow(self, sources, panes, boxes, cache):
        first = self.stamp is None
        fresh = first or any(source is not row[0] for source, row in zip(sources, self.stamp))
        if not super().follow(sources, panes, boxes, cache):
            return False
        if fresh and (not first or not any(self.targets)):
            side = int(sources[1] is self.revision.file)
            scope = self.revision._span
            row = None
            for start, _, kind, _, lines in self.blocks:
                if kind == 'equal':
                    continue
                if row is None:
                    row = start
                low, high = lines[side]
                if scope and low <= scope[1] and high >= scope[0]:
                    row = start + max(0, scope[0] - low)
                    break
            self.place = (row or 0) - 3
            self(0.)
        return True


def _fit(text, width):
    if imgui.calc_text_size(text).x <= width:
        return text
    lo, hi = 0, len(text)
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if imgui.calc_text_size(text[:mid] + '…').x <= width:
            lo = mid
        else:
            hi = mid
    return text[:lo] + '…'


@gui(cursor=mouse_cursor.HAND)
def _entry(input_value: Commit, selected=False, event=None, width=0., height=0.):
    commit = input_value
    title_color = (.66578434, .99905338, 1.30455, 1.)
    detail_color = (.418625, .699125, .95625, .78)
    ink = imgui.get_window_draw_list()
    hot = event.is_hovered()
    if hot or selected:
        fill = (.19734667, .40742667, .6, .4) if selected else (.026244, .037908, .0486, 1.)
        ink.add_rect_filled(0., 0., width, height, fill, ROUND)
    line = imgui.get_text_line_height()
    subject = commit.message.partition('\n')[0] or '(no message)'
    details = f'{commit.id[:7]}   {commit.date:%Y-%m-%d}   {commit.author}'
    ink.add_text(PAD, PAD, title_color, _fit(subject, width - PAD * 2))
    ink.add_text(PAD, PAD + line + 2, detail_color, _fit(details, width - PAD * 2))
    return event.left_mouse_clicked(), commit


@gui(scroll=True)
def _list(input_value: str, entries, height, event, scroll_offset=(0., 0.)):
    event.scrolled()
    commits = isinstance(entries[0], Scope)
    pitch = imgui.get_text_line_height() * (2 if commits else 1) + 2 * PAD + 4
    first = max(0, int(scroll_offset[1] // pitch))
    last = len(entries) - 1
    stop = min(last, first + int(height // pitch) + 2)
    picked = input_value
    for i in (*range(first, stop), last):
        item = entries[i]
        if commits:
            pressed, _ = _entry(item.commit, key=item.at, selected=item.at == input_value,
                                top=i * pitch, height=pitch - 2)
            if pressed:
                picked = item.at
        else:
            pressed, _ = draw_tab(item, key=item, selected=item == input_value, width=1e8,
                                  top=i * pitch, height=pitch - 2)
            if pressed:
                picked = item
    return picked != input_value, picked


@gui
def _names(input_value: tuple, source, group='Branches', search='', draw_state=None):
    if draw_button('  Back', width=None)[0]:
        return True, input_value
    imgui.same_line()
    if draw_button(str(source.at or 'HEAD'))[0]:
        return True, ('', '')
    moved, group = draw_tabs(group, options=GROUPS)
    draw_state.group = group
    if moved:
        search = ''
    imgui.text('')
    imgui.same_line()
    _, search = draw_str(search)
    draw_state.search = search
    names = getattr(source, group.lower())
    query = search.casefold()
    entries = tuple(name for name in names if query in name.casefold())
    if not entries:
        imgui.text_wrapped(source.history.error or 'No matches')
        return
    current = input_value[1] if input_value[0] == group else ''
    picked, name = _list(current, entries=entries, key=(group, search))
    if picked:
        return True, (group, name)


@gui(height=None)
def _message(input_value: Commit):
    imgui.text_wrapped(f'{input_value.author}    {input_value.date:%Y-%m-%d %H:%M %z}')
    imgui.text_wrapped(input_value.id)
    imgui.spacing()
    imgui.text_wrapped(input_value.message)


@gui(scroll=True)
def _details(input_value: Commit):
    _message(input_value)


@is_default_for(History)
@gui(no_save=('changes',))
def draw_history(input_value: History | Scope = None, *, changes: Changes, location=('', ''), selected='',
                 mode='Commit', browsing=False, draw_state=None, canvas=None):
    """Browse a Source's commits. Pick a branch, tag or worktree and compare a change with its parent or disk.
    A function or class lists changes to that definition. The diff shows the containing file.
    """
    if not isinstance(input_value, (History, Scope)):
        imgui.text('No source selected')
        return
    history = input_value if isinstance(input_value, History) else input_value.history
    source = history.source
    if not history.root:
        imgui.text('Outside a Git repository')
        return
    with rows(1, mins=420, padding=0)[0] if canvas.height is None else nullcontext():
        sidebar, main = columns(1, 3, mins=(140, 220) if canvas.width is not None else (320, 500))
        revision = None
        with sidebar:
            if draw_button('', width=None)[0]:
                if location and location[0] == 'Worktrees':
                    target = source.worktrees.get(location[1])
                    if target is not None and target.history is not history:
                        target.history.refresh()
                history.refresh()
            imgui.same_line()
            if not isinstance(location, tuple) or len(location) != 2 or location[0] not in ('', *GROUPS):
                draw_state.location = location = ('', '')
            caption = location[1] or str(source.at or 'HEAD')
            if draw_button(f'  {caption}  ', name='branches')[0]:
                draw_state.browsing = browsing = not browsing
            if browsing:
                picked, name = _names(location, source=source)
                if picked:
                    if location != name:
                        draw_state.location = location = name
                        draw_state.selected = selected = ''
                    draw_state.browsing = browsing = False
            group, key = location
            if group:
                refs = history._refs.get()
                if refs is None:
                    imgui.text_wrapped(history.error or 'Loading…')
                    return
                target = getattr(refs, group.lower()).get(key)
                if target is None:
                    draw_state.location = location = ('', '')
                else:
                    history = target.history
            if history.loading:
                imgui.text('Loading history…')
            elif not history:
                imgui.text_wrapped(history.error or 'No commits for this source')
            else:
                revisions = history[:]
                revision = next((r for r in revisions if r.at == selected), revisions[0])
                if not browsing:
                    changed, picked = _list(revision.at, entries=revisions, key=(source.path, source.key_path, location))
                    if changed:
                        draw_state.selected = picked
                        revision = next(r for r in revisions if r.at == picked)
        with main as (width, _):
            if revision is None:
                return
            _, mode = draw_tabs(mode, options=MODES, width=None)
            draw_state.mode = mode
            commit = revision.commit
            if mode == 'Message':
                _details(commit, key=commit.id)
                return
            disk = mode == 'Compare with disk'
            label = '.'.join(source.key_path) or os.path.basename(source.path)
            parent = commit.parents[0] if commit.parents and revision._old else ''
            pair = f'{revision.at[:7]} → Disk' if disk else f'{parent[:7] or "New file"} → {revision.at[:7]}'
            title = f'{label}    {pair}'
            if imgui.get_item_rect_max().x + imgui.calc_text_size(title).x + PAD * 2 < width:
                imgui.same_line()
            imgui.text_wrapped(title)
            imgui.text_wrapped(commit.message.partition('\n')[0] or '(no message)')
            changes.revision = revision
            if disk:
                live = history.source if location[0] == 'Worktrees' else source
                after = live._revision(None).file
                loaded, head = after.loaded, after.head
                draw_diff(revision.file, after, alignment=changes)
                return loaded and head != after.head, input_value
            before = revision._revision(parent).file if parent else changes.blank
            draw_diff(before, revision.file, alignment=changes)
