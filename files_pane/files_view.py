"""The file browser of the coding workspace: a project's tree, filtered by typing.

    from files_pane import draw_files

    changed, path = draw_files(selected, root=folder, opened=open_paths)

`selected` is the absolute path of the chosen file or None; `path` is the file the person opened
with a click or Enter. `opened` marks the files open in the editor (a dot in front of the name, and
one behind a closed folder that holds one). A new `selected` is revealed: its folders open and it
scrolls into sight.

Click the pane, then type: the tree becomes the files whose path holds those letters, best first.
Up and Down move, Enter opens (and leaves the filter, showing the file in the tree), Escape leaves
the filter, Backspace takes a letter back. In the tree, Left and Right close and open folders,
Enter opens a file or folder, Page Up and Down, Home and End jump. The wheel scrolls; the thumb
on the right drags. Folders open, the filter, the cursor and the scroll are saved per view.
In the filter the open files come first. A right click copies the path of the row under it.

The listing is tree.py's, shared by every view of a folder. A body draws only the rows in sight.
Levers: the sizes and colours below.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input.context_menu import context_menu
from meltygui.core.rendering.gui_prototype import gui
from meltygui.editor.keys import printable
from meltygui.view.common.value_view import PAD, SLATE, look, row

from files_pane.tree import listing, marks, search

INDENT = 14.            # one level of depth
ARROW = 4.              # half the size of a folder's arrow
DOT = 2.5               # radius of the dot of an open file
BAR = 5.                # width of the scroll thumb
GRAB = 12.              # how far from the right edge a press takes the thumb
WHEEL = 3               # rows per wheel notch
PAGE = 0.9              # share of the shown rows a page key moves
INLINE = 5000           # a listing up to this many files is searched in the body, a larger one on the worker
HOVER = (1., 1., 1., .05)
CURSOR = (1., 1., 1., .28)
THUMB = (1., 1., 1., .18)
MATCH = (.98, .80, .25, 1.)     # the letters a filter matched

_worker = ThreadPoolExecutor(1, thread_name_prefix='files search')


class Pane:
    """What a view keeps while it runs: the listing it reads, its rows and the search in flight."""

    def __init__(self):
        self.tree = None
        self.node = None
        self.rows = []              # (rel, depth, folder) of the tree
        self.listed = []            # the rows last drawn: the tree's or the matches
        self.where = {}             # rel -> its index in rows
        self.made = None            # what rows were made from
        self.found = []             # the best matches of `searched`
        self.count = 0              # and how many there are
        self.searched = None        # (files, query) the matches are of
        self.asked = None           # (files, query) the worker is on
        self.pick = 0               # the cursor among the matches
        self.offset = 0.            # the scroll of the matches
        self.follow = False         # bring the cursor into sight after this run's edits
        self.dragging = False       # the thumb is held
        self.marked = None          # (root, opened) `lit` and `holds` are of
        self.lit = frozenset()      # rel of each open file
        self.holds = frozenset()    # rel of each folder holding an open file
        self.version = 0            # bumped when a folder opens or closes
        self.pointed = None         # the row under the pointer when it was last over the pane: a menu's row

    def visit(self, root, cache):
        node = cache.current
        tree = listing(root) if root else None
        if tree is not self.tree or node != self.node:
            if self.tree is not None:
                self.tree.leave(cache, self.node)
            if tree is not None:
                tree.read(cache, node)
            if node != self.node:
                cache.on_retire(node, lambda: self.tree and self.tree.leave(cache, node))
            self.tree, self.node, self.made, self.searched = tree, node, None, None
        return tree

    def tree_rows(self, expanded):
        tree = self.tree
        key = (tree.generation, self.version)
        if self.made != key:
            rows, dirs = [], tree.dirs

            def add(rel, depth):
                subs, files = dirs.get(rel, ((), ()))
                for name in subs:
                    child = f'{rel}/{name}' if rel else name
                    rows.append((child, depth, True))
                    if child in expanded:
                        add(child, depth + 1)
                for name in files:
                    rows.append((f'{rel}/{name}' if rel else name, depth, False))
            add('', 0)
            self.rows, self.made = rows, key
            self.where = {item[0]: i for i, item in enumerate(rows)}
        return self.rows

    def matches(self, query, cache):
        """The best matches of `query`, and whether they are of an earlier query or listing."""
        files = self.tree.files
        same = lambda had: had is not None and had[0] is files and had[1] == query     # never compare listings
        if not same(self.searched):
            if len(files) <= INLINE:
                (self.found, self.count), self.searched = search(files, query), (files, query)
            elif not same(self.asked):
                want, node = (files, query), self.node
                self.asked = want

                def done(future):
                    result = future.result()
                    if result is not None and self.asked is want:
                        (self.found, self.count), self.searched, self.asked = result, want, None
                        cache.wake(node)
                _worker.submit(search, files, query, lambda: self.asked is want).add_done_callback(done)
        return self.found, not same(self.searched)

    def mark(self, root, opened):
        if self.marked != (root, opened):
            lit, holds = set(), set()
            for path in opened or ():
                rel = inside(root, path)
                if rel:
                    lit.add(rel)
                    while '/' in rel:
                        rel = rel.rpartition('/')[0]
                        holds.add(rel)
            self.lit, self.holds, self.marked = frozenset(lit), frozenset(holds), (root, opened)


def inside(root, path):
    """`path` relative to `root` with '/' separators, or None when it is not under it."""
    if not path or not root:
        return None
    rel = os.path.relpath(os.path.abspath(path), root)
    return None if rel == '.' or rel.startswith('..') else rel.replace(os.sep, '/')


def reveal(rel, expanded):
    """Open the folders above `rel`. True when one opened."""
    opened = False
    while '/' in rel:
        rel = rel.rpartition('/')[0]
        if rel not in expanded:
            expanded.add(rel)
            opened = True
    return opened


def copy_path(pane):
    if pane.pointed and pane.tree:
        imgui.set_clipboard_text(os.path.join(pane.tree.root, *pane.pointed.split('/')))


def copy_relative(pane):
    if pane.pointed:
        imgui.set_clipboard_text(pane.pointed)


@context_menu({'Copy path': copy_path, 'Copy relative path': copy_relative})
@gui(no_save=('pane',))
def draw_files(input_value: str = None, root: str = None, opened: tuple = (), *, folds: dict, pane: Pane,
               query: str = '', cursor: str = '', offset: float = 0., revealed: str = '',
               width=0., height=0., event=None, cache=None, draw_state=None):
    """A project's files: click or Enter opens one. Type to filter. Returns (changed, path)."""
    # Input. Everything is asked on every run: asking subscribes.
    pressed, typed = event.keys(), event.text()
    down, held = event.left_mouse_down(), event.is_left_mouse_held()
    drag, wheel = event.left_mouse_drag(), event.mouse_wheel()
    event.mouse_moved()
    over, focused = event.is_hovered(), event.is_focused()

    line = row()
    head = line + 4.
    room = max(height - head, 0.)
    tree = pane.visit(root, cache)
    expanded = folds.setdefault(tree.root, set()) if tree else set()
    pane.mark(tree.root if tree else None, opened)
    picked = None
    was = query

    # A new selection from the caller is shown in the tree.
    chosen = inside(tree.root, input_value) if tree else None
    if input_value != revealed:
        draw_state.revealed = input_value
        if chosen:
            if reveal(chosen, expanded):
                pane.version += 1
            cursor, pane.follow = chosen, True

    def shown():
        if tree is None or tree.missing:
            return [], False
        if query:
            found, stale = pane.matches(query, cache)
            lit = [rel for rel in found if rel in pane.lit]       # open files lead: two letters switch to one
            rest = [rel for rel in found if rel not in pane.lit] if lit else found
            return [(rel, 0, False) for rel in lit + rest], stale
        return pane.tree_rows(expanded), False

    def toggle(rel):
        expanded.symmetric_difference_update((rel,))
        pane.version += 1

    rows, stale = shown()

    def index():
        return min(pane.pick, len(rows) - 1) if query else pane.where.get(cursor, -1) if rows else -1

    # The keyboard.
    for key, mods in pressed:
        if printable(key, mods):
            continue
        at = index()
        page = max(int(room / line * PAGE), 1)
        step = {glfw.KEY_UP: -1, glfw.KEY_DOWN: 1, glfw.KEY_PAGE_UP: -page, glfw.KEY_PAGE_DOWN: page,
                glfw.KEY_HOME: -len(rows), glfw.KEY_END: len(rows)}.get(key)
        if step is not None and rows:
            at = min(max(at + step if at >= 0 else 0, 0), len(rows) - 1)
            if query:
                pane.pick = at
            else:
                cursor = rows[at][0]
            pane.follow = True
        elif key == glfw.KEY_BACKSPACE:
            query = query[:-1]
        elif key == glfw.KEY_ESCAPE:
            query = ''
        elif key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER) and at >= 0:
            rel, _, folder = rows[at]
            if folder:
                toggle(rel)
            else:
                picked = rel
        elif key in (glfw.KEY_LEFT, glfw.KEY_RIGHT) and not query and at >= 0:
            rel, depth, folder = rows[at]
            if key == glfw.KEY_RIGHT and folder:
                if rel not in expanded:
                    toggle(rel)
                elif at + 1 < len(rows) and rows[at + 1][1] > depth:
                    cursor = rows[at + 1][0]
            elif key == glfw.KEY_LEFT:
                if folder and rel in expanded:
                    toggle(rel)
                elif '/' in rel:
                    cursor = rel.rpartition('/')[0]
            pane.follow = True
        if query != was or key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER, glfw.KEY_LEFT, glfw.KEY_RIGHT):
            rows, stale = shown()
    if typed:
        query += typed.replace('\n', '')
    if query != was:
        pane.pick, pane.offset = 0, 0.
        rows, stale = shown()

    # The pointer.
    top = pane.offset if query else offset
    total = len(rows) * line
    reach = min(height, head + max(total - top, 0.))
    event.reach(0., 0., width, reach)
    if down and over:
        if total > room and event.x >= width - GRAB and event.y >= head:
            pane.dragging = True
        elif event.y >= head:
            at = int((event.y - head + top) // line)
            if 0 <= at < len(rows):
                rel, _, folder = rows[at]
                if query:
                    pane.pick = at
                else:
                    cursor = rel
                if folder:
                    toggle(rel)
                    rows, stale = shown()
                else:
                    picked = rel
    if not held:
        pane.dragging = False
    if drag and pane.dragging and room > 0:
        top += event.dy * total / room
    if wheel:
        top -= wheel * WHEEL * line

    # Opening a file from the filter leaves it and shows the file in the tree.
    if picked is not None and query:
        query, cursor = '', picked
        if reveal(picked, expanded):
            pane.version += 1
        rows, stale = shown()
        top, total, pane.follow = offset, len(rows) * line, True

    if picked is not None:
        chosen = picked

    # Keep the cursor in sight when the keyboard or a reveal moved it, and the scroll in range.
    at = index()
    if pane.follow and at >= 0:
        top = min(max(top, (at + 1) * line - room), at * line)
    pane.follow = False
    top = min(max(top, 0.), max(total - room, 0.))
    if query:
        pane.offset = top
    elif top != offset:
        draw_state.offset = top
    if query != draw_state.query:
        draw_state.query = query
    if cursor != draw_state.cursor:
        draw_state.cursor = cursor

    # Drawing.
    imgui.dummy(width, height)
    table = look(SLATE)
    text = tuple(imgui.get_style_color_vec_4(imgui.COLOR_TEXT))
    dim = (*text[:3], text[3] * .45)
    ink = imgui.get_window_draw_list()
    rise = (line - imgui.get_text_line_height()) * .5
    ink.push_clip_rect(0., 0., width, height, True)
    if query:
        ink.add_text(PAD, rise, text, query)
        if focused:
            x = PAD + imgui.calc_text_size(query).x + 1.
            ink.add_rect_filled(x, 3., x + 1.5, line - 3., table.caret)
    elif focused:
        ink.add_text(PAD, rise, dim, 'type to filter')
    elif tree is not None:
        ink.add_text(PAD, rise, (*text[:3], text[3] * .7), os.path.basename(tree.root))
    status = ('listing' if tree is not None and not tree.settled.is_set() else
              f'{pane.count}' + ('+' if stale else '') if query else '')
    if status:
        ink.add_text(width - PAD - imgui.calc_text_size(status).x, rise, dim, status)
    ink.add_line(0., head - 2., width, head - 2., table.outline, 1.)
    ink.pop_clip_rect()

    ink.push_clip_rect(0., head, width, height, True)
    if not rows:
        empty = ('No folder' if tree is None else f'No folder at {tree.root}' if tree.missing else
                 'No file matches' if query and not stale else '' if not tree.settled.is_set() else
                 'Empty folder' if not query else '')
        ink.add_text(PAD, head + rise, dim, empty)
    pane.listed = rows
    hover = int((event.y - head + top) // line) if over and event.y >= head and not pane.dragging else -1
    if over:
        pane.pointed = rows[hover][0] if 0 <= hover < len(rows) else None
    mine = index()
    first = int(top // line)
    for i in range(first, min(len(rows), first + int(room // line) + 2)):
        rel, depth, folder = rows[i]
        y = head + i * line - top
        if rel == chosen:
            ink.add_rect_filled(0., y, width, y + line, table.select)
        elif i == hover:
            ink.add_rect_filled(0., y, width, y + line, HOVER)
        if i == mine and focused and rel != chosen:
            ink.add_rect(.5, y + .5, width - .5, y + line - .5, CURSOR, 3.)
        x = PAD + depth * INDENT
        middle = y + line * .5
        if folder:
            if rel in expanded:
                ink.add_triangle_filled(x, middle - ARROW * .5, x + 2 * ARROW, middle - ARROW * .5,
                                        x + ARROW, middle + ARROW * .75, dim)
            else:
                ink.add_triangle_filled(x + ARROW * .5, middle - ARROW, x + ARROW * .5, middle + ARROW,
                                        x + ARROW * 1.75, middle, dim)
        elif rel in pane.lit:
            ink.add_circle_filled(x + ARROW, middle, DOT, table.caret)
        x += INDENT
        name = rel.rpartition('/')[2]
        ink.add_text(x, y + rise, text, name)
        if query:
            parent = rel.rpartition('/')[0]
            places = marks(rel, query)
            start = len(rel) - len(name)
            for place in places:
                if place >= start:
                    left = x + imgui.calc_text_size(name[:place - start]).x
                    ink.add_text(left, y + rise, MATCH, name[place - start])
            if parent:
                ink.add_text(x + imgui.calc_text_size(name).x + 2 * PAD, y + rise, dim, parent)
        elif folder and rel not in expanded and rel in pane.holds:
            ink.add_circle_filled(x + imgui.calc_text_size(name).x + PAD + DOT, middle, DOT * .8, dim)
    if total > room:
        thumb = max(room * room / total, line)
        y = head + (room - thumb) * top / max(total - room, 1.)
        ink.add_rect_filled(width - BAR - 1., y, width - 1., y + thumb,
                            CURSOR if pane.dragging else THUMB, BAR * .5)
    ink.pop_clip_rect()

    if picked is None:
        return False, input_value
    path = os.path.join(tree.root, *picked.split('/'))
    return path != input_value, path
