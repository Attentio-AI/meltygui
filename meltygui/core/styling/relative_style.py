"""Relative styles: a colour is kept as its offset from the background it is drawn on.

    from meltygui import os_window, style

    @style(background=lambda parent, delta: parent + delta + 0.03)
    @os_window
    def app():
        ...

`@style` goes above `@os_window` or `@gui` and holds for that view and every view inside it, up to a
`@style` further in. No view is written for it: the colours a view draws are read back from its draw
list, turned into offsets, and written again from where the rule puts its background.

- A view that paints a background is a level: a `tint`, or a fill that covers the view and is the
  first thing it draws. A view that paints none sits on its parent's level. A popup or a floating
  window sits where the view that declares it sits.
- `background(parent, delta)` is called per channel (red, green, blue: sRGB, 0 to 1). `parent` is
  the background the level sits on, as styled. `delta` is what the view's code asked for: its own
  background minus the one around it. `parent + delta` draws the app as written.
- Everything else a view draws (fills, outlines, text, ImGui widgets) keeps its offset from its
  level's background.

Where things are, and how to change them:
- `STYLES`: view name -> its rule. `EDITS` counts the rows written; a surface that sees another
  count runs its views again (`Levels.refresh`), which is how an edited rule shows.
- `Levels`: what one surface (a RetainedGui) keeps. `capture` makes the recorder of a view, whose
  `end_view` / `buffers` hand the finished draw lists to `restyle` before Rust copies them.
- `resolve`: a view's level from its parent's. `backdrop`: the background a view paints.
  `recolor`: the write back into the vertices. A further rule (a text colour, a font size) is a
  keyword of `style`, read where `resolve` reads `rule`.
- Left as written: colours outside 0 to 1 (wide and HDR ones are packed without the SDR bit),
  images, and what an immediate root (`use_cache=False`) draws itself.
"""
import ctypes
import struct

from meltygui.core.rendering.gui_prototype import _renderer_name
from meltygui.core.rendering.gui_size import UNBOUNDED

# view name (`_renderer_name`) -> background(parent, delta)
STYLES = {}
# How many rows were written (`style`). A surface that sees another count runs its views again.
EDITS = [0]

# Levers.
EDGE = 1.0              # pixels a fill may stop short of its view's edges and still be its background
HEAD = 256              # vertices of a draw list that are searched for that fill
STILL = 0.5 / 255.0     # a level that moved less than this, on every channel, writes nothing

# The memory of a draw list (Dear ImGui 1.82, as native/gui_prototype/src/texture.rs reads it).
VERTEX = 20                                     # bytes of a vertex: x, y, u, v as floats, then the packed colour
FIRST = struct.Struct('<4fI4fI4fI')             # three vertices
CLIP = struct.Struct('<4f')                     # a command starts with its clip rectangle
COMMAND = struct.Struct('<Q3I')                 # then, at byte 16: texture, vertex offset, index offset, index count
KINDS = []                                      # the numpy layout of a vertex, made on first use
MOVES = {}                                      # steps per channel -> the byte tables that move by them


def style(*, background):
    """Give the view below, and every view inside it, a rule for its backgrounds.
    `background(parent, delta)` returns one channel of a level's background: `parent` is that
    channel of the background it sits on, `delta` its own offset from it as the code wrote it."""
    if not callable(background):
        raise TypeError('@style(background=...) takes a function of (parent, delta)')

    def register(view):
        if not getattr(view, '__gui__', False):
            raise TypeError('@style goes above @gui or @os_window')
        STYLES[_renderer_name(view.__gui_definition__[0])] = background
        EDITS[0] += 1
        return view
    return register


def recorder(base):
    """The binding's DrawCapture, handing its draw lists to `restyle` as a run ends. A view that
    owns a live widget ends later than `end_view`: its lists are owed until `buffers`."""
    class Capture(base):
        levels = None       # the Levels of its surface
        node = 0
        name = ''           # the view's row in STYLES
        own = None          # the background the view painted in its last run, as written
        under = None        # the level it was resolved on
        level = None        # (authored, styled, rule): what its drawing and its children sit on
        seen = (-1, -1)     # Levels.moves and EDITS when `level` was resolved: no level has changed since
        shift = None        # styled minus authored, or None while that is nothing
        owed = False

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            if STYLES:
                if ended[3] is None:
                    self.owed = True
                else:
                    restyle(self, ended[3])
            return ended

        def buffers(self):
            listed = base.buffers(self)
            if self.owed:
                self.owed = False
                restyle(self, listed)
            return listed

    return Capture


class Levels:
    """The levels of one surface's views (RetainedGui.levels)."""
    __slots__ = ('owner', 'edits', 'base', 'kind', 'moves')

    def __init__(self, owner):
        self.owner = owner
        self.edits = EDITS[0]
        self.base = None        # the surface's own level: the window's background, as it is
        self.kind = None        # the recorder class, made with the first capture: the binding loads late
        self.moves = 0          # counts the levels that changed: a view resolved at this count has its level still

    def capture(self, node):
        """The recorder of one view (RetainedGui._capture): the binding's own until an app has a
        style, so an app without one runs the code it always did."""
        owner = self.owner
        if not STYLES:
            return owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        if self.kind is None:
            self.kind = recorder(owner.imgui.DrawCapture)
        scope = self.kind(f'gui-capture-{id(owner)}-{node}')
        scope.levels = self
        scope.node = node
        scope.name = _renderer_name(owner.records[node][2])
        return scope

    def refresh(self):
        """Run every view again when a rule was written since they ran (RetainedGui.flush). A
        view recorded before the app had a style is given a recorder that restyles."""
        owner = self.owner
        if self.edits == EDITS[0] or owner.stack:
            return
        self.edits = EDITS[0]
        for node in owner.records:
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                owner.executor.forget_capture(node)
                owner.captures.pop(node).close()
            owner.graph.invalidate_node(node)

    def tint(self, background):
        """A view's `tint`, moved with its level (RetainedGui._background, as the view's run ends)."""
        owner = self.owner
        scope = owner.captures.get(owner.stack[-1])
        if scope is None or scope.__class__ is not self.kind or scope.shift is None:
            return background
        moved = tuple(min(1.0, max(0.0, channel + step)) for channel, step in zip(background, scope.shift))
        return moved + (background[3],)

    def surface(self):
        """The level under the root views: the window's background, which no rule moves."""
        owner = self.owner
        imgui = owner.imgui
        color = imgui.get_style_color_vec_4(imgui.COLOR_WINDOW_BACKGROUND)
        written = (color[0], color[1], color[2])
        rule = STYLES.get(owner.imgui_input.root)
        base = self.base
        if base is None or base[0] != written or base[2] is not rule:
            base = self.base = (written, written, rule)
            self.moves += 1
        return base

    def ground(self, node):
        """The level the children of `node` sit on. 0 is the surface."""
        owner = self.owner
        if not node:
            return self.surface()
        scope = owner.captures.get(node)
        if scope is None or scope.__class__ is not self.kind:
            return self.ground(owner.graph.parent(node))
        if scope.level is None and node in owner.stack:
            # In its first run: its background is what it had drawn when its first child asked.
            return resolve(self, scope, backdrop(owner, node, owner.imgui.DrawCapture.buffers(scope)))
        if scope.seen == (self.moves, EDITS[0]):
            return scope.level
        # What it last painted. A view that paints another background now runs its children again (`restyle`).
        return resolve(self, scope, scope.own)

    def below(self, node):
        """The level `node` sits on: its parent's. A popup or a floating window is drawn over the
        view that declares it, not on it: it sits where that view sits, under that view's rule."""
        owner = self.owner
        parent = owner.graph.parent(node)
        if not parent or not owner.graph.is_portal(node):
            return self.ground(parent)
        under = self.ground(owner.graph.parent(parent))
        rule = STYLES.get(_renderer_name(owner.records[parent][2]), under[2])
        if rule is under[2]:
            return under
        return (under[0], under[1], rule)


def resolve(levels, scope, own, under=None):
    """The level a view's own drawing and its children sit on: (authored, styled, rule). `own` is
    the background the view paints, as written, or None; `under` the level it sits on."""
    if under is None:
        under = levels.below(scope.node)
    level = scope.level
    if level is None or scope.own != own or scope.seen[1] != EDITS[0] or scope.under != under:
        rule = STYLES.get(scope.name, under[2])
        if rule is None or own is None:
            if rule is under[2]:
                level = under
            else:
                level = (under[0], under[1], rule)
        else:
            styled = tuple(min(1.0, max(0.0, float(rule(parent, written - around))))
                           for parent, written, around in zip(under[1], own, under[0]))
            level = (own, styled, rule)
        if level != scope.level:
            levels.moves += 1
        scope.under = under
        scope.own = own
        scope.level = level
    scope.seen = (levels.moves, EDITS[0])
    return level


def restyle(scope, listed):
    """Write one finished run's colours from where its level now stands. `listed` is what
    DrawCapture.buffers gives: the addresses of the view's draw lists, changed in place."""
    levels = scope.levels
    owner = levels.owner
    before = scope.level
    under = levels.below(scope.node)
    ruled = STYLES.get(scope.name, under[2]) is not None
    level = resolve(levels, scope, backdrop(owner, scope.node, listed) if ruled else None, under)
    shift = tuple(styled - authored for styled, authored in zip(level[1], level[0]))
    if max(shift) < STILL and min(shift) > -STILL:
        scope.shift = None
    else:
        scope.shift = shift
        recolor(owner.imgui, listed, shift)
    if before is not None and level != before:
        # The views inside were drawn on the level this one had: they run again on the new one.
        for child in owner.capture_children.get(scope.node, ()):
            held = owner.captures.get(child)
            if held is not None and getattr(held, 'under', None) is not None and held.under != levels.below(child):
                owner.graph.invalidate_node(child)


def backdrop(owner, node, listed):
    """The background a view paints, as its code wrote it: its `tint`, else the fill it opens with
    when that covers the view. None for a view that paints none, or a see-through one."""
    state = owner.states.get(node)
    call = owner.invocations.get(node)
    tint = call[1].get('tint') if call is not None else None
    if state is not None:
        tint = state.get('tint', tint)
    if tint is not None and (len(tint) == 3 or tint[3] >= 1.0):
        return (float(tint[0]), float(tint[1]), float(tint[2]))
    if not listed:
        return None
    commands_at, command_count, vertices_at, vertex_count, _, _ = listed[0]
    if vertex_count < 4 or not command_count:
        return None
    # A fill starts opaque, at the atlas's white pixel, and its third vertex is opaque too: a sharp
    # rectangle is four such corners, a feathered shape alternates opaque and clear. Text and
    # images are elsewhere in the atlas; an outline starts clear, or has two clear vertices next.
    x, y, u, v, color, _, _, _, _, second, far, low, _, _, third = FIRST.unpack_from(memory(vertices_at, 3 * VERTEX))
    white = owner.imgui.get_font_tex_uv_white_pixel()
    if color >> 24 != 0xFF or third != color or (second ^ color) & 0xFFFFFF or u != white[0] or v != white[1]:
        return None
    # The view is the first command's clip: (0, 0, width, height). A height that wraps is unbounded here.
    left, top, right, bottom = CLIP.unpack_from(memory(commands_at, 16))
    if x > left + EDGE:
        return None
    if second != color:
        # Feathered, so rounded: its box is that of the run of its colour at the white pixel.
        import numpy
        if not KINDS:
            KINDS.append(numpy.dtype([('x', '<f4'), ('y', '<f4'), ('u', '<f4'), ('v', '<f4'), ('color', '<u4')]))
        count = min(vertex_count, HEAD)
        head = numpy.frombuffer(memory(vertices_at, count * VERTEX), KINDS[0])
        same = ((head['color'] & 0xFFFFFF) == (color & 0xFFFFFF)) & (head['u'] == u)
        if not same.all():
            count = int(same.argmin())
        across, down = head['x'][:count], head['y'][:count]
        y, far, low = float(down.min()), float(across.max()), float(down.max())
    # A sharp rectangle's first and third corners are opposite ones.
    if y > top + EDGE or far < right - EDGE:
        return None
    if bottom - top < UNBOUNDED and low < bottom - EDGE:
        return None
    return ((color & 0xFF) / 255.0, (color >> 8 & 0xFF) / 255.0, (color >> 16 & 0xFF) / 255.0)


def recolor(imgui, listed, shift):
    """Move every colour of the draw lists by `shift` (a step per channel, in sRGB), in place. A
    colour is moved when it is packed as plain sRGB bytes (the SDR bit, hdr_color.py) and drawn
    with the font atlas: shapes and text. Alpha stays."""
    import numpy
    steps = tuple(int(round(channel * 255.0)) for channel in shift)
    tables = MOVES.get(steps)
    if tables is None:
        if len(MOVES) > 256:
            MOVES.clear()
        ramp = numpy.arange(256, dtype=numpy.int16)
        tables = MOVES[steps] = [numpy.clip(ramp + step, 0, 255).astype(numpy.uint8) for step in steps]
    atlas = id(imgui.get_io().fonts.texture_id)
    for commands_at, command_count, vertices_at, vertex_count, indices_at, index_count in listed:
        if not vertex_count:
            continue
        colors = numpy.frombuffer(memory(vertices_at, vertex_count * VERTEX),
                                  numpy.uint8).reshape(-1, VERTEX)[:, 16:]
        # The top byte is the SDR bit over 7 bits of alpha: 1 to 127 is a wide colour, left as
        # written. (0 is the clear edge of a feather; it shows nothing and may move.)
        kept = (colors[:, 3] - 1).view(numpy.int8) >= 0
        for at in range(command_count):
            # An image's corners are white: what is not drawn with the atlas stays.
            texture, first, start, count = COMMAND.unpack_from(memory(commands_at + at * 56 + 16, 24))
            if texture != atlas and count:
                indices = numpy.frombuffer(memory(indices_at + start * 4, count * 4), numpy.uint32)
                kept[indices + first] = True
        if kept.any():
            moved = ~kept
            for channel, table in enumerate(tables):
                column = colors[:, channel]
                column[moved] = table[column[moved]]
        elif steps[0] == steps[1] == steps[2]:
            colors[:, :3] = tables[0][colors[:, :3]]
        else:
            for channel, table in enumerate(tables):
                colors[:, channel] = table[colors[:, channel]]


def memory(address, size):
    """`size` bytes at `address`, to read and write in place."""
    return (ctypes.c_ubyte * size).from_address(address)
