"""Forced disclosure (styling trial F12): a style keeps a branch open or closed and takes its toggle away.

    with style(expanded=True):                              # every disclosure drawn in the block
        draw_any(camera)
        if imgui.tree_node('Lens'): ...
    style(inside={'Lens': style(expanded=False)})           # one, by its key or its label

While a style holds, the branch is drawn without its chevron or arrow and nothing toggles it: a forced
open group keeps a plain label (`OPEN`), a forced closed one a compact summary (`SUMMARY`). What the user
chose is never written: a dict's `Tree.flipped` and ImGui's own tree storage are as they were when the
style goes, and the toggle comes back where it was.

Who decides, nearest first: the rows of the table in force that end at the disclosure (a dict's branch
is the item under its key, style_calls.py: `item`; a tree node or header is a `Disclosure` named by its
label), then the block (`block`: a style pushed in the running body, the view's own row, the views
around it). A row forces the disclosure it names, never what is inside it; a block every one drawn in it.

ImGui's side uses flags ImGui has: a forced node is a `TREE_NODE_LEAF` (no arrow, no toggle, the storage
neither read nor written), a closed one also `NO_TREE_PUSH_ON_OPEN` and answered False, so pushes and
pops stay balanced. A node the guest wrote as a leaf is left alone.

A guest that owns the bit (`set_next_item_open(model.open)`, then `model.open = tree_node(...)`) is
handed an `Echo`: it reads as the forced bit and carries what the guest last asked for itself (`kept`).
Passed back to `set_next_item_open` it is told from an edit of the guest's own (a plain bool), and when
the style is gone it gives ImGui `kept`, which the guest then stores: its model is as it was. The limit:
while forced, the model holds the forced bit (an int that is no bool), and a guest that saves it then,
or copies it through `bool()`, keeps the forced value.

Levers: `OPEN` and `SUMMARY` below; the calls that are wrapped: `use`.
"""
import sys

from meltygui.core.styling import style_calls
from meltygui.core.styling.style_table import EMPTY

OPEN = ['label']        # a forced open group's header: 'label' (a plain section label) or 'none' (its contents alone)
SUMMARY = ['count']     # a forced closed dict's summary: 'count' ("3 items") or 'keys' (the first of its keys)
KEYS = 4                # how many keys a 'keys' summary names
USED = [False]          # a style gave `expanded` somewhere: nothing here is asked before that
ASKED = [None]          # (is_open, condition) of the last `set_next_item_open`, until the item it is for
ECHOES = {}             # (forced, kept) -> the one Echo of them
WRAPPED = ('set_next_item_open', 'tree_node', 'collapsing_header')


class Disclosure:
    """What a tree node or a collapsing header is to a table (`style(inside=...)`): a thing of this
    type, named by its label up to `##`."""


NODE = Disclosure()


class Echo(int):
    """The open bit a guest is handed while its disclosure is forced: the forced bit to read, and
    `kept`, what the guest asked for before the style held or wrote itself since."""

    def __new__(cls, forced, kept):
        made = int.__new__(cls, bool(forced))
        made.kept = bool(kept)
        return made

    def __getnewargs__(self):
        return bool(self), self.kept

    def __repr__(self):
        return repr(bool(self))


def checked(value):
    """`style(expanded=...)`: True or False. The first one wraps the binding's calls (`use`)."""
    if type(value) is not bool:
        raise TypeError('style(expanded=...) takes True (kept open) or False (kept closed)')
    use()
    return value


def use():
    """A style gives `expanded`: from here on the binding's three calls are these for a view's body.
    A hosted app has them from its start (gui_module.py: `Imgui`), since its module keeps the names it
    asked for; until here they pass straight on. `meltygui_imgui.core` keeps its own."""
    binding = sys.modules.get('meltygui_imgui')
    if USED[0] or binding is None:
        return
    USED[0] = True
    for name in WRAPPED:
        setattr(binding, name, globals()[name])


def lever(name, value):
    """Set `OPEN` or `SUMMARY` while an app runs: every view then runs again, as after an edited rule."""
    globals()[name][0] = value
    style_calls.RELATIVE.EDITS[0] += 1


def block():
    """`expanded` of the nearest style around the code that is running, or None: one pushed in this
    body, the row of the view (its `@style`, what it was called under), then the views around it."""
    relative = style_calls.RELATIVE
    levels = relative.running()
    if levels is None:
        loose = relative.LOOSE.get()
        return loose[-1]['expanded'] if loose else None
    owner = levels.owner
    node = owner.stack[-1]
    stack = levels.stacks.get(node)
    if stack and stack[-1]['expanded'] is not None:
        return stack[-1]['expanded']
    return levels.rule(node, relative._renderer_name(owner.records[node][2]), 'expanded')


def forces():
    """What decides the branches of a collection whose body is running: (the table in force, the
    block's `expanded`, the header lever), or None when nothing forces any. A collection keeps it
    to see when its rows are to be found anew."""
    if not USED[0]:
        return None
    table, around = style_calls.TABLE.get(), block()
    return None if table is EMPTY and around is None else (table, around, OPEN[0])


def forced(label):
    """Whether the tree node or header `label` is forced where the code is running: True, False or None."""
    table = style_calls.TABLE.get()
    if table is not EMPTY:
        given = style_calls.item(table, NODE, label.split('##', 1)[0])[0]
        if given is not None and given.expanded is not None:
            return given.expanded
    return block()


def answer(state, asked):
    """What a guest is handed for a forced disclosure: the bit, as an `Echo` when it asked for one
    of its own on every frame (it owns the bit, and may store what it is handed)."""
    if asked is None or asked[1] not in (0, 1):         # (1: ImGuiCond_Always)
        return state
    ask = asked[0]
    key = state, ask.kept if ask.__class__ is Echo else bool(ask)
    echo = ECHOES.get(key)
    if echo is None:
        echo = ECHOES[key] = Echo(*key)
    return echo


def shown(core, call, flags, state, *args):
    """Draw a forced node through ImGui's own path, as a leaf: no hover fill (a selected one keeps
    its own), and the text of a closed one dim."""
    selected = core.get_style_color_vec_4(core.COLOR_HEADER) if flags & core.TREE_NODE_SELECTED else (0., 0., 0., 0.)
    core.push_style_color(core.COLOR_HEADER_HOVERED, *selected)
    core.push_style_color(core.COLOR_HEADER_ACTIVE, *selected)
    if not state:
        core.push_style_color(core.COLOR_TEXT, *core.get_style_color_vec_4(core.COLOR_TEXT_DISABLED))
    try:
        return call(*args, flags | core.TREE_NODE_LEAF)
    finally:
        core.pop_style_color(2 if state else 3)


def hidden(core, call, *args):
    """Submit a node that is not drawn and takes no room or pointer: its id and tree push stay."""
    x, y = core.get_cursor_pos()
    core.push_clip_rect(0., 0., 0., 0., False)
    try:
        return call(*args)
    finally:
        core.pop_clip_rect()
        core.set_cursor_pos((x, y))


def set_next_item_open(is_open, condition=0):
    """The binding's, seen: an `Echo` handed back is the guest's stored bit, and ImGui is given what it kept."""
    if not USED[0]:
        return sys.modules['meltygui_imgui'].core.set_next_item_open(is_open, condition)
    ASKED[0] = is_open, condition
    sys.modules['meltygui_imgui'].core.set_next_item_open(is_open.kept if is_open.__class__ is Echo else is_open, condition)


def tree_node(text, flags=0):
    """The binding's, unless a style forces this node."""
    core = sys.modules['meltygui_imgui'].core
    if not USED[0]:
        return core.tree_node(text, flags)
    asked, ASKED[0] = ASKED[0], None
    state = None if flags & core.TREE_NODE_LEAF else forced(text)
    if state is None:
        return core.tree_node(text, flags)
    if not state:
        shown(core, core.tree_node, (flags | core.TREE_NODE_NO_TREE_PUSH_ON_OPEN) & ~core.TREE_NODE_BULLET, False, text)
    elif OPEN[0] == 'none':
        hidden(core, core.tree_node, text, flags | core.TREE_NODE_LEAF)
    else:
        shown(core, core.tree_node, flags, True, text)
    return answer(state, asked)


def collapsing_header(text, visible=None, flags=0):
    """The binding's, unless a style forces this header: then a plain label (open) or a dim one a
    text line high (closed), drawn as an unframed leaf under the header's id."""
    core = sys.modules['meltygui_imgui'].core
    if not USED[0]:
        return core.collapsing_header(text, visible, flags)
    asked, ASKED[0] = ASKED[0], None
    state = None if flags & core.TREE_NODE_LEAF or visible is False else forced(text)
    if state is None:
        return core.collapsing_header(text, visible, flags)
    if visible is not None:
        # A header that can be closed keeps its frame and its close button: only the arrow goes.
        visible = shown(core, core.collapsing_header, flags, state, text, visible)[1]
    elif state and OPEN[0] == 'none':
        pass
    else:
        # The label where the header's was: a frame's text is one padding further in than a node's.
        plain = core.TREE_NODE_NO_TREE_PUSH_ON_OPEN | core.TREE_NODE_SPAN_AVAILABLE_WIDTH | (core.TREE_NODE_FRAME_PADDING if state else 0)
        inset = core.get_style().frame_padding.x
        core.indent(inset)
        try:
            shown(core, core.tree_node, (flags & ~core.TREE_NODE_FRAMED) | plain, state, text)
        finally:
            core.unindent(inset)
    return answer(state, asked), visible
