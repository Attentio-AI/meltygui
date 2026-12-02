"""Relative styles: a colour is kept as its offset from the fill it is drawn on.

    from meltygui import os_window, style

    @style(background=lambda parent, delta: parent + delta + 0.03, base=(0.10, 0.12, 0.16),
           radius=lambda parent, delta: parent + delta + 2.0)
    @os_window
    def app():
        ...

`@style` goes above `@os_window` or `@gui` and holds for that view and every view inside it, up to a
`@style` further in. No view is written for it: the binding styles each shape as it is drawn
(meltygui-imgui: relative_style.h, the hooks in imgui_draw.cpp), for Melty's views and ImGui's own
widgets alike.

- An opaque filled rectangle is a level, and so is a view's `tint`. Each channel of its colour is
  `background(parent, delta)`: `parent` is the level it is drawn on, as styled, and `delta` its own
  offset from that level as the code wrote it. `parent + delta` draws the app as written.
- Everything else (text, outlines, lines, see-through fills) keeps its written offset from the
  level it is drawn on.
- A view sits on the fill of its parent that holds it; a popup or a floating window where the view
  that declares it sits; a root view on the window's background, which no rule moves. A view is
  drawn over all its parent draws, so its parent seats it as the parent's run ends (`Levels.settle`).
- `base` is the one colour that is not relative: the view below `@style` is painted with it, in
  place of what it sits on, and everything follows by its offset. A Melty colour, `(r, g, b)`.
- `radius(parent, delta)` is the same for corners: a rectangle's corners are four radii (top left,
  top right, bottom right, bottom left, in pixels) and the rule is called for each, with that
  corner of the level it is drawn on and its own offset from it as written. An outline or a thin
  fill keeps its written offset from the fill under it, so it follows that fill's shape. The
  window's corners count as 0, and so do a `tint`'s: the raster paints a tint sharp.
- Each property is found by itself: a `@style` further in that gives only `radius` keeps the
  `background` of the one around it.
- Channels are extended Rec. 2020: Rec. 2020 primaries, the sRGB curve, no ceiling. A colour that
  ends above white is drawn as an HDR colour; only black is a floor.

Where things are, and how to change them:
- `STYLES`: view name -> what its `@style` gave, by keyword. `EDITS` counts the rows written; a
  surface that sees another count runs its views again (`Levels.refresh`), which is how an edited
  rule shows.
- `Levels`: what one surface (a RetainedGui) keeps. `capture` makes the recorder of a view: its
  `begin_view` tells the binding the rule and the tint of the run, its `end_view` runs the views
  inside again when the fills they sit on changed.
- What is a level, and the colour math: relative_style.h of the binding (`STYLE_LEAST`,
  `STYLE_EDGE`, `Style::fill`, `Style::mark`, `Style::turned`). A further rule (a font size) is a
  keyword of `style`, found with `Levels.rule` and handed to the binding in `begin_view`.
- Left as written: images, and what an immediate root (`use_cache=False`) draws itself. Such a
  root is no view, so it can give its views a rule but not a `base`.
"""
from meltygui.core.rendering.gui_prototype import _renderer_name

# view name (`_renderer_name`) -> {'background': rule, 'radius': rule, 'base': colour}, each or None
STYLES = {}
# How many rows were written (`style`). A surface that sees another count runs its views again.
EDITS = [0]


def written(parent, delta):
    """The rule that draws a thing as its code wrote it: the `background` of a styled view that
    was given none."""
    return parent + delta


def style(*, background=None, base=None, radius=None):
    """Give the view below, and every view inside it, rules for what it draws.
    `background(parent, delta)` returns one channel of a fill's colour: `parent` is that channel
    of the fill it is drawn on, `delta` its own offset from it as the code wrote it.
    `radius(parent, delta)` returns one corner's radius of a fill, the same way, in pixels.
    `base`, `(r, g, b)`, is the colour the view is painted with, in place of what it sits on."""
    for name, rule in (('background', background), ('radius', radius)):
        if rule is not None and not callable(rule):
            raise TypeError(f'@style({name}=...) takes a function of (parent, delta)')
    if base is not None and len(base) != 3:
        raise TypeError('@style(base=...) takes a colour, (r, g, b)')

    def register(view):
        if not getattr(view, '__gui__', False):
            raise TypeError('@style goes above @gui or @os_window')
        STYLES[_renderer_name(view.__gui_definition__[0])] = {'background': background, 'radius': radius, 'base': base}
        EDITS[0] += 1
        return view
    return register


# The row of a view without a `@style`.
NOTHING = {'background': None, 'radius': None, 'base': None}


def recorder(base):
    """The binding's DrawCapture, told its style as each run begins."""
    class Capture(base):
        levels = None       # the Levels of its surface
        node = 0
        name = ''           # the view's row in STYLES
        portal = False      # a popup or a floating window
        rule = None         # the `background` of the nearest @style at or above the view that gives one
        radius = None       # the `radius` of the nearest that gives one
        ground = None       # the base its own @style gives it
        edits = -1          # EDITS when those were found
        seated = False      # its parent has seated it (Levels.seat)

        def begin_view(self, width, height, x, y, label):
            levels = self.levels
            if self.edits != EDITS[0]:
                self.radius = levels.rule(self.node, self.name, 'radius')
                if self.radius is not None and not hasattr(levels.owner.imgui, 'STYLE_RADIUS'):
                    raise RuntimeError('@style(radius=...) needs meltygui-imgui 2.0.8: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                self.ground = (STYLES.get(self.name) or NOTHING)['base']
                self.rule = levels.rule(self.node, self.name, 'background')
                if self.rule is None and (self.radius is not None or levels.rule(self.node, self.name, 'base') is not None):
                    # Under a `radius` or a `base` alone, colours are relative too, and drawn as written.
                    self.rule = written
                self.edits = EDITS[0]
            tint = levels.backdrop(self.node) if self.rule is not None else None
            if self.radius is None:
                self.restyle(self.rule, tint, self.portal, self.ground)
            else:
                self.restyle(self.rule, tint, self.portal, self.ground, self.radius)
            base.begin_view(self, width, height, x, y, label)

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            if self.moved:
                self.levels.settle(self)
            if not self.seated:
                self.levels.seat(self)
            return ended

    return Capture


class Levels:
    """The relative styles of one surface's views (RetainedGui.levels)."""
    __slots__ = ('owner', 'edits', 'kind')

    def __init__(self, owner):
        self.owner = owner
        self.edits = EDITS[0]
        self.kind = None        # the recorder class, made with the first capture: the binding loads late

    def capture(self, node):
        """The recorder of one view (RetainedGui._capture): the binding's own until an app has a
        style, so an app without one runs the code it always did."""
        owner = self.owner
        if not STYLES:
            return owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        if self.kind is None:
            if not hasattr(owner.imgui.DrawCapture, 'restyle'):
                raise RuntimeError('@style needs meltygui-imgui 2.0.7 (DrawCapture.restyle): install the binding '
                                   'of ~/Desktop/meltygui-imgui into the environment that runs this app')
            self.kind = recorder(owner.imgui.DrawCapture)
            self.curve()
        scope = self.kind(f'gui-capture-{id(owner)}-{node}')
        scope.levels = self
        scope.node = node
        scope.name = _renderer_name(owner.records[node][2])
        scope.portal = bool(owner.graph.is_portal(node))
        return scope

    def curve(self):
        """Give the binding the curve Melty packs HDR colours on (hdr_color.py)."""
        from meltygui import hdr_color
        self.owner.imgui.set_style_curve(*hdr_color._curve_params())

    def refresh(self):
        """Run every view again when a rule was written since they ran (RetainedGui.flush). A
        view recorded before the app had a style is given a recorder that takes one."""
        owner = self.owner
        if self.edits == EDITS[0] or owner.stack:
            return
        self.edits = EDITS[0]
        if self.kind is not None:
            owner.imgui.forget_styles()
            self.curve()
        for node in owner.records:
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                owner.executor.forget_capture(node)
                owner.captures.pop(node).close()
            owner.graph.invalidate_node(node)

    def rule(self, node, name, kind):
        """The `kind` ('background', 'radius') of the nearest `@style` at or above a view that
        gives one. An immediate root is no view: its row is found by the name the surface keeps
        (`ImGuiInput.root`)."""
        owner = self.owner
        while True:
            rule = (STYLES.get(name) or NOTHING)[kind]
            if rule is not None:
                return rule
            if not node:
                return None
            node = owner.graph.parent(node)
            name = _renderer_name(owner.records[node][2]) if node else owner.imgui_input.root

    def backdrop(self, node):
        """A view's own opaque background as its code wrote it (its `tint`), or None: its first level."""
        owner = self.owner
        state = owner.states.get(node)
        call = owner.invocations.get(node)
        tint = call[1].get('tint') if call is not None else None
        if state is not None:
            tint = state.get('tint', tint)
        if tint is not None and (len(tint) == 3 or tint[3] >= 1.0):
            return tint
        return None

    def tint(self, background):
        """A view's `tint` as its run styled it (RetainedGui._background, as the run ends): an
        extended sRGB colour, as bright and as wide as the rule made it."""
        owner = self.owner
        scope = owner.captures.get(owner.stack[-1])
        styled = scope.tint if scope.__class__ is self.kind else None
        if styled is None or len(background) > 3 and background[3] < 1.0:
            return background
        return (styled[0], styled[1], styled[2], 1.0)

    def seat(self, scope):
        """A view's first run is done. Inside its parent's run it took the fill drawn so far, and that
        run's `settle` seats it. Alone (mounted after its parent ran, as a list that grows runs the
        rows it culled) it took the window's background: the parent's last run seats it here, and it
        runs again in the next frame."""
        scope.seated = True
        owner = self.owner
        parent = owner.graph.parent(scope.node)
        if not parent or parent in owner.stack:
            return
        held = owner.captures.get(parent)
        if held.__class__ is self.kind:
            (left, top), (x, y) = owner.graph.origin(parent), owner.graph.origin(scope.node)
            if held.seat(scope, x - left, y - top):
                owner.wake_next(scope.node)

    def settle(self, scope):
        """A view drew other fills than in its last run: each view inside is seated on the fill
        that holds it now, and one that was styled on another level runs again. A view is drawn
        over all its parent draws, so its level is known only here, as the parent ends. One that
        has run in this frame already (it was drawn before the box around it) runs in the next."""
        owner = self.owner
        origin = owner.graph.origin
        left, top = origin(scope.node)
        for child in owner.capture_children.get(scope.node, ()):
            held = owner.captures.get(child)
            if held.__class__ is self.kind:
                x, y = origin(child)
                seated = scope.seat(held, x - left, y - top)
                if seated == 1:
                    owner.graph.invalidate_node(child)
                elif seated == 2:
                    owner.wake_next(child)
