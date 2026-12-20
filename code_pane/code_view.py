"""The code pane: tabs of open files over one native editor.

    changed, Workspace.code = draw_code(Workspace.code)    # {'files': [abs paths], 'active': path | None}, edited in place
    open_file(Workspace.code, path, line=None, column=0)    # open or activate a tab; a 1-based line moves the caret there
    close_file(Workspace.code, path)
    ctx = context(Workspace.code)                           # Context(path, first, last, text, span) shown, or None
    apply(Workspace.code, ctx, text)                        # text in place of ctx, one undo step; False when ctx is stale

Each file is one `Source(Path(path))`: it owns the text and writes every edit to disk. Each file
keeps its own `EditorState` (caret, folds, viewport) and scroll in the pane's saved state, so a tab
switch and a restart come back where they were. One editor view shows the active file; switching
hands it the next file's state. A bar in the gutter marks the lines `context` hands the chat.
`context` subscribes its caller, so a cached view that reads it runs again when it changes.
Levers: `CLOSE` (the close glyph), `SHOWN` (the bar's shape), `Desk.context` (what the chat gets).
"""
import os
import weakref
from functools import lru_cache
from pathlib import Path

from meltygui import Source, gui
from meltygui import imgui
from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_readers import Readers
from meltygui.core.windowing.glfw_utils import request_render
from meltygui.editor.marks import Mark, Marks
from meltygui.model.source_file_model import opened
from meltygui.model.spell_model import Spelling
from meltygui.rust import draw_button, draw_editor, draw_tabs
from meltygui.state.editor_state import EditorState

CLOSE = f''          # Font Awesome xmark: closes the active tab
HINT = 'Click a file to open it here'     # the empty pane's one line, at INSET in FAINT (as the chat's hint)
INSET = 10.
FAINT = (.56, .59, .66, 1.)
SHOWN = 'bar'              # how the lines `context` hands the chat are marked: a gutter shape of editor_view.SHAPES
PYTHON = ('.py', '.pyi', '.pyw')


class Caret(EditorState):
    """A file's editor state that tells the readers of `context` when the editor moves its caret or selection."""

    def __setattr__(self, name, value):
        moved = name in ('caret', 'anchor') and self.__dict__.get(name, value) != value
        object.__setattr__(self, name, value)
        if moved and self.__dict__.get('_desk') is not None:
            self._desk.feed()


class Later(Readers):
    """Readers woken inside a frame run in the next one. For the pane: what the editor's own run sets off (its
    caret, its edits) must not run the pane, and so the editor in it, a second time in that frame."""
    __slots__ = ()

    def wake(self):
        window = _window.get()
        running = window.cache if window is not None and window.cache.stack else None
        for key, held in list(self.found.items()):
            cache, node = held(), key[1]
            if cache is None or node not in cache.records:
                self.found.pop(key, None)
            elif cache is running:
                cache.wake_next(node)
            else:
                cache.wake(node)
        request_render()


class Tabs(DictConversion):
    """What the pane keeps per open file between switches and runs."""

    def __init__(self):
        super().__init__()
        self.states = {}       # path -> Caret
        self.scroll = {}       # path -> the editor's vertical scroll when its tab was left


class Live:
    """Runtime only: the Sources held for the editor, the captions, the editor's scroll pane."""

    def __init__(self):
        self.sources = {}      # path -> Source(Path(path)), held so the editor sees one object per file
        self.captions = ((), {})
        self.shown = None      # the path the editor showed last run
        self.pane = None       # the editor's scroll child state, shared by every tab (one editor identity)
        self.code = None
        self.on_open = None
        self.spelling = {}     # path -> the file's Spelling model, whose marks the editor would show by itself
        self.marks = (None, None)   # ((context, spelling marks), the editor's `marks`)


class Context:
    """The active file and the lines the chat should see: the selection, else the enclosing def or class."""
    __slots__ = ('path', 'first', 'last', 'text', 'span')

    def __init__(self, path, first, last, text, span):
        self.path, self.first, self.last, self.text = path, first, last, text
        self.span = span       # (low, high) character offsets of `text` in the file, what `apply` replaces

    def __repr__(self):
        return f'Context({os.path.basename(self.path)}:{self.first}-{self.last}, {len(self.text)} chars)'


class Desk:
    """What travels with one code dict between its callers: who reads it, a jump on its way, the last context.
    It is a model on the active file (`Source.models`): an edit, a load or a reading of it runs `feed`."""
    __slots__ = ('code', 'readers', 'watchers', 'marking', 'jump', 'path', 'state', 'file', 'held', 'cache',
                 '__weakref__')

    def __init__(self, code):
        self.code = code
        self.readers = Readers()       # the panes drawing the dict: `open_file` runs them
        self.watchers = Readers()      # the views reading `context`: a caret move, an edit or a tab switch runs them
        self.marking = Later()         # the panes marking the context's lines: the same, from the next frame
        self.jump = None       # (path, line, column) waiting for its editor
        self.path = None       # the file the pane showed last, its Caret and its text (`File`)
        self.state = None
        self.file = None
        self.held = (None, None)
        self.cache = None      # the cache the pane last ran in (weak): what `touched` tells between frames

    def show(self, path=None, state=None, file=None):
        """The pane shows `path` (None: nothing): the readers of `context` hear of a change."""
        if path == self.path and state is self.state and file is self.file:
            return
        if self.file is not None:
            self.file.models.discard(self)
        if file is not None:
            file.models.add(self)
        self.path, self.state, self.file = path, state, file
        self.watchers.wake()

    def feed(self):
        """The active file's text arrived, changed or was read (any thread), or its caret moved."""
        self.watchers.wake()
        self.marking.wake()
        if self.jump is not None:
            self.readers.wake()        # the jump waits for the text

    def context(self):
        """`context` without subscribing the caller."""
        path, state, file = self.path, self.state, self.file      # what the pane shows, which an open or close leads
        if path is None:
            return None
        if not file.loaded:
            return None            # its arrival runs the readers again (`feed`)
        text = file.native
        key = (path, state, file, state.caret, state.anchor, file.head, file.version)
        if self.held[0] == key:
            return self.held[1]
        size = text.size
        low, high = sorted((min(state.caret, size), min(state.anchor, size)))
        if low != high:
            (first, _), (last, column) = text.place(low), text.place(high)
            if column == 0 and last > first:
                last -= 1          # a selection of whole lines ends at the start of the next
            found = Context(path, first + 1, last + 1, text.slice(low, high), (low, high))
        else:
            line = text.place(low)[0]
            # The innermost def or class around the caret, as of the last reading; else the caret's line.
            around = [(start, end) for _, _, start, end, _, _ in file.defs if start <= line <= end]
            first, last = max(around) if around else (line, line)
            last = min(last, text.lines - 1)
            end = text.start(last + 1) - 1 if last + 1 < text.lines else text.size
            found = Context(path, first + 1, last + 1, '\n'.join(text.texts(first, last - first + 1)),
                            (text.start(first), end))
        self.held = (key, found)
        return found


DESKS = {}


def desk(code):
    found = DESKS.get(id(code))
    if found is None or found.code is not code:
        found = DESKS[id(code)] = Desk(code)
    return found


@lru_cache(maxsize=512)
def real(path):
    return os.path.realpath(path)


def open_file(code, path, line=None, column=0):
    """Open `path` in a tab (or activate its tab) and, with `line` (1-based), put the caret there and scroll to it."""
    path = os.path.abspath(os.path.expanduser(str(path)))
    files = code.setdefault('files', [])
    found = next((name for name in files if real(name) == real(path)), None)
    if found is None:
        files.append(path)
        found = path
    code['active'] = found
    held = desk(code)
    if line is not None:
        held.jump = (found, int(line), int(column))
    touched(code)


def close_file(code, path):
    """Close a tab. The active one passes to its right neighbour, else its left."""
    files = code.get('files') or []
    if path not in files:
        return
    at = files.index(path)
    files.remove(path)
    if code.get('active') == path:
        code['active'] = files[min(at, len(files) - 1)] if files else None
    touched(code)


def touched(code):
    """The dict and its files list changed in place: the pane and every view holding either run again."""
    held = desk(code)
    held.readers.wake()
    window = _window.get()
    cache = window.cache if window is not None else held.cache and held.cache()
    if cache is not None:
        cache.invalidate(code)
        cache.invalidate(code['files'])


def captions(files):
    """{caption: path}: the file name, with its folder where two open files share a name."""
    names = [os.path.basename(path) for path in files]
    shown = {}
    for path, name in zip(files, names):
        if names.count(name) > 1:
            name = f'{os.path.basename(os.path.dirname(path))}/{name}'
        shown[name if name not in shown else path] = path
    return shown


@gui(no_save=('live',))
def draw_code(input_value: dict, tabs: Tabs, live: Live, width=0., height=0., cache=None):
    """Tabs of the files in `input_value['files']` over an editor on `input_value['active']`. Returns (changed, dict)."""
    code = input_value
    held = desk(code)
    held.readers.note()
    if held.cache is None or held.cache() is not cache:
        held.cache = weakref.ref(cache)
    files = code.get('files') or []
    active = code.get('active')
    changed = False
    if active not in files and (files or active is not None):
        code['active'] = active = files[-1] if files else None
        changed = True
    # Forget the files whose tabs closed.
    for gone in [path for path in tabs.states if path not in files]:
        del tabs.states[gone]
        tabs.scroll.pop(gone, None)
        live.sources.pop(gone, None)
        live.spelling.pop(real(gone), None)
    if not files:
        held.show()
        imgui.get_window_draw_list().add_text(INSET, INSET, FAINT, HINT)
        return changed, code
    if live.captions[0] != tuple(files):
        live.captions = (tuple(files), captions(files))
    picked, chosen = draw_tabs(active, options=live.captions[1], width=None)
    imgui.same_line()
    closed, _ = draw_button(CLOSE, width=None)
    if closed:
        close_file(code, active)
        return True, code
    if picked and chosen != active:
        code['active'] = active = chosen
        changed = True
    if live.code is not code:
        live.code, live.on_open = code, lambda path, line, column: open_file(code, path, line, column)
    source = live.sources.get(active)
    if source is None:
        source = live.sources[active] = Source(Path(active))
    state = tabs.states.get(active)
    if state is None:
        state = tabs.states[active] = Caret()
    state._desk = held
    if live.shown != active:
        # One editor shows every file: leave the old file's scroll with it and give the pane the new one's.
        left = tabs.states.get(live.shown)
        if left is not None and left.editor is not None and left.editor.pane is not None:
            tabs.scroll[live.shown] = left.editor.pane.scroll_offset[1]
        if live.pane is not None:
            live.pane.scroll_offset = (0., tabs.scroll.get(active, 0.))
            if state.editor is not None:
                state.editor.pane = live.pane
        live.shown = active
    held.show(active, state, source.file)
    held.marking.note()
    draw_editor(source, name='editor', state=state, language='python' if active.endswith(PYTHON) else None,
                on_open=live.on_open, marks=marks(live, source.file, held.context()))
    ed = state.editor
    if ed is not None and ed.pane is not None:
        live.pane = ed.pane
    jump = held.jump
    # A jump waits for the text: its arrival runs this view again (`Desk.feed`).
    if jump is not None and jump[0] == active and ed is not None and not ed.standin:
        held.jump = None
        state.pane.jump(jump[1], column=jump[2])
        state.pane.focus()
    return changed, code


def marks(live, file, found):
    """The editor's `marks`: its own spelling, and a bar beside the lines the chat is handed. Reading both
    subscribes the pane: a caret move or a spelling pass runs it again. The same dict while neither changed."""
    spelling = live.spelling.get(file.path)
    if spelling is None:
        spelling = next((model for model in file.each(file.models) if type(model) is Spelling), None) or Spelling(file)
        live.spelling[file.path] = spelling
    key = (found, spelling.marks)
    if live.marks[0] != key:
        lines = range(found.first - 1, found.last) if found is not None else ()
        live.marks = (key, {'spelling': key[1], 'context': Marks([(line, Mark(SHOWN)) for line in lines])})
    return live.marks[1]


def context(code):
    """The active file and selection for the chat, or None. The same object while nothing changed."""
    held = desk(code)
    held.watchers.note()
    return held.context()


def apply(code, ctx, text):
    """Put `text` in place of `ctx.text` on lines `ctx.first .. ctx.last` of `ctx.path`: a `Context` or any copy
    of one with those fields (the chat's, rebuilt from a saved message). It is still current while those lines
    hold the text, as a whole or once inside them. The file opens on the change, which is one undo step there.
    Returns the text replaced, or False when the lines no longer hold it."""
    file = opened(ctx.path)
    if not file.loaded:
        file.ready()               # outside a frame this waits for the file; in one it takes what is there
        if not file.loaded:
            return False
    native, old = file.native, ctx.text
    first, last = ctx.first - 1, ctx.last - 1
    if not 0 <= first <= last < native.lines:
        return False
    low = native.start(first)
    region = native.slice(low, native.start(last + 1) if last + 1 < native.lines else native.size)
    if old in (region, region[:-1]):
        at = 0
    else:
        at = region.find(old)
        if at < 0 or not old or region.find(old, at + 1) >= 0:
            return False           # gone, or there more than once: which one is unclear
    low += at
    high = low + len(old)
    held = desk(code)
    # The editor on the file makes the edit, so Ctrl+Z takes it back: the pane's, else any other session on it.
    ed = held.state.editor if held.file is file and held.state is not None else None
    if ed is None or ed.standin or ed.closed:
        ed = next((found for found in file.each() if not found.standin and not found.closed), None)
    if ed is None:
        file.splice(low, high, text)
        open_file(code, ctx.path, line=ctx.first)
        return old
    # As the editor's own undo replays a step between runs (`Editor.replay`): splice, follow, show.
    ed.step = None
    ed.doc.replace(low, high, text)
    ed.sync()
    ed.landing = (low, low + len(text), True)
    ed.handle.select(ed.doc.caret, ed.doc.anchor)     # runs the editor for it
    if held.path is None or real(held.path) != real(file.path):
        open_file(code, ctx.path)
    return old
