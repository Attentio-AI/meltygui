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

- An opaque filled rectangle is a level, and so is a view's `tint`. Its colour is
  `background(parent, delta)`: `parent` is the colour of the level it is drawn on, as styled, and
  `delta` its own offset from that level as the code wrote it, each `(r, g, b)`. `parent + delta`
  draws the app as written.
- `parent` and `delta` do arithmetic channel by channel, with a number, a bare tuple or each other
  (the binding's `StyleValue`): `parent + delta + 0.03`, `(parent + delta) * (1.0, 0.9, 0.8)`.
  `abs(delta)` and `.clip(low, high)` are per channel too. A rule answers three channels (a
  `StyleValue`, a tuple or a list; None in it leaves that channel as written), a number for all,
  or None for the colour as written.
- Everything else (text, outlines, lines, see-through fills) keeps its written offset from the
  level it is drawn on.
- A view sits on the fill of its parent that holds it; a popup or a floating window where the view
  that declares it sits; a root view on the window's background, which no rule moves. A view is
  drawn over all its parent draws, so its parent seats it as the parent's run ends (`Levels.settle`).
- `base` is the one colour that is not relative: the view below `@style` is painted with it, in
  place of what it sits on, and everything follows by its offset. A Melty colour, `(r, g, b)`.
- `radius(parent, delta)` is the same for corners: a rectangle's corners are four radii (top left,
  top right, bottom right, bottom left, in pixels) and the rule is asked once for the four, with
  the corners of the level it is drawn on and their own offsets from them as written:
  `radius=lambda parent: parent + (4.0, 4.0, 0.0, 0.0)`, or a number for all. An outline or a thin
  fill keeps its written offset from the fill under it, so it follows that fill's shape. The
  window's corners count as 0, and so do a `tint`'s: the raster paints a tint sharp.
- `margin` is room, in pixels: a number, four sides `(left, top, right, bottom)`, or a rule asked
  for each side, with `parent` the margin of the view around it (`delta` is 0: no code writes a
  margin). It is around every view under the style and around every ImGui widget their bodies
  lay out, so two things that follow each other are two margins and ImGui's own spacing apart.
  A view as large as its content is that much larger, and so pushes what follows it; one that
  fills keeps the margin clear inside the room it was given. Not given one: what an immediate
  root lays out itself, and what a body draws with the draw list at a place of its own choosing.
  A margin rule says which elements take it by naming `kind`: `'view'` (a view or an ImGui
  widget), `'box'` (a fill the body painted that holds one), `'rect'` (a painted fill that holds
  none) or `'line'` (a thin painted fill), and `depth`, how many margins are around it. It answers
  None for one that takes none: what is on that sees the margin around it, where 0 is a margin of
  no room. A number, and a rule that names no `kind`, are for views and boxes:
  `margin=lambda parent, kind: parent + 4 if kind != 'line' else None`.
- Each property is found by itself: a `@style` further in that gives only `radius` keeps the
  `background` of the one around it.
- A rule is given the arguments its signature names, in any order: `lambda parent, delta: ...`,
  `lambda parent: ...`, `lambda: 4.0`. A name that is none of them is a `TypeError` where the
  style is written (`named`).
- Channels are extended Rec. 2020: Rec. 2020 primaries, the sRGB curve, no ceiling. A colour that
  ends above white is drawn as an HDR colour; only black is a floor.

A style can also hold for a part of a view's body, pushed and popped by hand:

    RAISED = style(background=lambda parent, delta: parent + delta + 0.08)

    @gui
    def draw_panel(input_value: dict):
        with RAISED:                        # or: with style(background=lambda parent, delta: ...):
            imgui.button('lighter')         # what the body draws in the block
            draw_any(input_value)           # and every view called in it

        RAISED.push()                       # the same, where a block does not fit the code
        imgui.button('lighter')
        RAISED.pop()

- A pushed style is the nearest one for what is drawn until it is popped: for the shapes of the
  body, and for the views called there as a `@style` above them would be. Each property by itself,
  as above. It is no level: the fills drawn before it stay what things sit on.
- Pushes nest and are popped last first. One still on when the body ends, ends with it.
- A pushed `base` is for the views called there, each painted with it as under a `@style` of
  its own, at any depth: a style with a base inside a style with another is how looks nest. The
  shapes of the body itself have no rectangle to paint and stay on the fills they are drawn on.
- A rule's answers are kept, and rules with the same code and the same captured values are one
  rule (`kept`), which is what makes a lambda written in the body as cheap as a named one. A rule
  lives as long as a style, a pushed row or a view holds it; its answers go with it (`gone`).
- A rule may read what is outside it (a setting, a slider's value): where it comes into force, a
  push or the run of the view under its `@style`, it is asked again for what it has answered
  (`recheck`, once a frame), and when an answer is another one the views drawn with it run again.
  What it read has to run that body: a change no view runs for shows with the next run.

Where things are, and how to change them:
- `STYLES`: view name -> what its `@style` gave, by keyword. `EDITS` counts the rows written; a
  surface that sees another count runs its views again (`Levels.refresh`), which is how an edited
  rule shows.
- Pushed styles: `style.push` / `style.pop` find the surface whose view is running (`running`) and
  keep the open ones per view (`Levels.stacks`); the binding is told the rules of the rest of the
  run (`DrawCapture.rules`). A view called meanwhile is told them as it is declared (`Levels.tell`,
  from the view wrapper of RetainedGui) and finds them in `Levels.rule` after its own `@style`.
  An unchanged child call never reaches that wrapper, so a body's pushes are kept in order per
  run (`Levels.fresh`, last run in `Levels.spans`) with the views called under each (`called`):
  a push whose rules differ from the same push of the last run tells them itself (`Levels.push`),
  and a body whose number of pushes changed runs once more in full (`Levels.telling`).
  Outside any view (an immediate root) they wait in `LOOSE` for the views called there.
- `Levels`: what one surface (a RetainedGui) keeps. `capture` makes the recorder of a view: its
  `begin_view` tells the binding the rule and the tint of the run, its `end_view` runs the views
  inside again when the fills they sit on changed.
- Who takes a margin: `Style::room` in relative_style.h of the binding; the kinds: `_style_kinds`
  in its core.pyx.
- The arguments a rule can name: `STYLE_ARGUMENTS` in relative_style.h of the binding. One line
  there adds one, for every rule, and nothing here changes (`named` asks the binding).
- The margin: retained_capture.h of the binding (`margin_enter` for a view, `lay` for the items
  of a body, `paint` for the tint of a view that keeps a margin clear inside its rectangle) and
  `ImGui::ItemSize` / `ImGui::SameLine` in imgui.cpp. Here it is a keyword like the others
  (`sides` reads it), told in `begin_view` (`remargin`) and with a push (`tell_run`: `margins`).
- The margin of the fills a body paints itself: `cascade` in retained_capture.h. A fill that
  holds an item is a container: inset, and what is drawn on it moves with it. A view whose run
  drew some is told to the graph (`end_view`: `RetainedGraph.cascade`), which asks the capture
  where a child is drawn (`remap`) and what is under the pointer (`unmap`, `RetainedGraph.local`).
  A view that scrolls says how far as each run begins (`rescroll`): its children are laid out
  where they scroll, its fills painted where they are drawn.
- What is a level, and the colour math: relative_style.h of the binding (`STYLE_LEAST`,
  `STYLE_EDGE`, `Style::fill`, `Style::mark`, `Style::turned`). A further rule (a font size) is a
  keyword of `style`, found with `Levels.rule` and handed to the binding in `begin_view`.
- Left as written: images, and what an immediate root (`use_cache=False`) draws itself. Such a
  root is no view, so it can give its views a rule but not a `base`.
"""
import sys
import weakref

from meltygui.core.rendering.gui_prototype import _renderer_name

# view name (`_renderer_name`) -> {'background': rule, 'radius': rule, 'base': colour, 'margin': rule or four sides}, each or None
STYLES = {}
# How many rows were written (`style`). A surface that sees another count runs its views again.
EDITS = [0]


def written(parent, delta):
    """The rule that draws a thing as its code wrote it: the `background` of a styled view that
    was given none."""
    return parent + delta


# The row of a view without a `@style`.
NOTHING = {'background': None, 'radius': None, 'base': None, 'margin': None}
# What the raster is given for the tint of a view that paints it itself (`Levels.tint`).
CLEAR = (0.0, 0.0, 0.0, 0.0)
# What tells two rules apart (`kept`) -> the one function that is asked for all that are the same.
# It holds no rule: one goes when the last style, pushed row or view that held it does (`gone`).
RULES = weakref.WeakValueDictionary()
# The addresses of the rules whose end is told to the binding (`gone`).
WATCHED = set()
# The rules that take no weak reference: held for good, so that no other rule gets their address.
PINNED = {}
# The Levels of every surface: the one whose view is running takes a pushed style (`running`).
SURFACES = weakref.WeakSet()
# The styles pushed outside any view (the body of an immediate root), for the views called there.
LOOSE = []
DEEPEST = 64            # pushes outside a view before one is taken for a push that is never popped
# How many pushed styles are on, everywhere: 0 costs a view call nothing (RetainedGui's wrapper).
OPEN = [0]


def named(rule):
    """The arguments `rule` is given, as its signature names them, or None without the binding.
    TypeError for a name the binding does not have (meltygui-imgui: `style_arguments`)."""
    arguments = getattr(sys.modules.get('meltygui_imgui'), 'style_arguments', None)
    return None if arguments is None else arguments(rule)


def sides(margin):
    """A margin as the binding takes it: a rule, or four sides in pixels (left, top, right,
    bottom). A number is all four."""
    if margin is None:
        return None
    if callable(margin):
        named(margin)
        return kept(margin)
    try:
        four = (float(margin),) * 4 if isinstance(margin, (int, float)) else tuple(float(side) for side in margin)
    except (TypeError, ValueError):
        four = ()
    if len(four) != 4 or not all(0.0 <= side < float('inf') for side in four):
        raise TypeError('style(margin=...) takes pixels, four sides of them (left, top, right, bottom) '
                        'or a function of the arguments it names (parent, kind, depth)')
    return four


def kept(rule):
    """The one function kept for a rule: a lambda written in a body is another object in every run,
    and it is the same rule when its code, its defaults and what it captured are the same, and a
    method when it is bound to the same thing as well. One that holds a value with no hash, or is
    no plain function or method, is itself."""
    try:
        bound, keywords = getattr(rule, '__self__', None), rule.__kwdefaults__
        key = (rule.__code__, rule.__defaults__, tuple(cell.cell_contents for cell in rule.__closure__ or ()),
               None if bound is None else id(bound), tuple(keywords.items()) if keywords else None)
        same = RULES.get(key)
    except (AttributeError, TypeError, ValueError):
        key = same = None
    if same is not None:
        return same
    address = id(rule)
    if address not in WATCHED and address not in PINNED:
        try:
            weakref.finalize(rule, gone, address).atexit = False
            WATCHED.add(address)
        except TypeError:
            PINNED[address] = rule
    if key is not None:
        RULES[key] = rule
    return rule


def gone(address):
    """The rule at `address` was freed. The binding keeps answers by that address, and the next
    rule made may get it: its answers are dropped (meltygui-imgui: `forget_style`)."""
    WATCHED.discard(address)
    forget = getattr(sys.modules.get('meltygui_imgui'), 'forget_style', None)
    if forget is not None:
        forget(address)


def recheck(rule, levels, node):
    """A rule comes into force in `node` of `levels` (None: outside a view). It may read what is
    outside it, so the binding asks it again for all it has answered, once a frame; when an answer
    is another one, the views drawn with the old ones run again (`Levels.turn`)."""
    binding = sys.modules.get('meltygui_imgui')
    changed = getattr(binding, 'style_changed', None)
    if changed is not None and changed(rule):
        for surface in SURFACES:
            surface.turn(rule, node if surface is levels else 0)


def running():
    """The Levels of the surface whose view is running, or None."""
    for levels in SURFACES:
        if levels.owner.stack:
            return levels
    return None


class style:
    """Rules for what is drawn: above a view (`@style(...)` over `@gui` or `@os_window`) for that
    view and every view inside it, or around a part of a body (`with style(...):`, or `push()`
    and `pop()`) for what is drawn there and the views called there.
    `background(parent, delta)` returns a fill's colour: `parent` is the colour of the fill it is
    drawn on, `delta` its own offset from it as the code wrote it, each `(r, g, b)` with arithmetic
    per channel (`parent + delta + 0.03`, `(parent + delta) * (1.0, 0.9, 0.8)`). It answers three
    channels or a number for all.
    `radius(parent, delta)` returns a fill's four corner radii the same way, in pixels.
    A rule takes the arguments it names (`named`): both, one or none of them, in any order.
    `margin` is the room around every view and ImGui widget under the style, in pixels: a number,
    four sides `(left, top, right, bottom)`, or a rule asked for each side with `parent` the
    margin of the view around it.
    `base`, `(r, g, b)`, is the colour the view is painted with, in place of what it sits on:
    above a view only."""
    __slots__ = ('background', 'base', 'radius', 'margin')

    def __init__(self, *, background=None, base=None, radius=None, margin=None):
        for name, rule in (('background', background), ('radius', radius)):
            if rule is not None and not callable(rule):
                raise TypeError(f'style({name}=...) takes a function of the arguments it names (parent, delta)')
            if rule is not None:
                named(rule)
        if base is not None and len(base) != 3:
            raise TypeError('style(base=...) takes a colour, (r, g, b)')
        self.background = background if background is None else kept(background)
        self.radius = radius if radius is None else kept(radius)
        self.base = base
        self.margin = sides(margin)

    def __call__(self, view):
        if not getattr(view, '__gui__', False):
            raise TypeError('@style goes above @gui or @os_window')
        STYLES[_renderer_name(view.__gui_definition__[0])] = {
            'background': self.background, 'radius': self.radius, 'base': self.base, 'margin': self.margin}
        EDITS[0] += 1
        return view

    def push(self):
        """This style holds from here on, until `pop`, or until the body that is running ends."""
        levels = running()
        for rule in (self.background, self.radius, self.margin):
            if callable(rule):
                recheck(rule, levels, levels.owner.stack[-1] if levels is not None else 0)
        if levels is not None:
            return levels.push(self)
        if len(LOOSE) >= DEEPEST:
            raise RuntimeError('style.push outside a view, with no pop: nothing ends it there')
        LOOSE.append(over(LOOSE[-1] if LOOSE else NOTHING, self))
        OPEN[0] += 1
        for surface in SURFACES:
            surface.telling.add(0)      # no body to keep the order of: the views called here are told one by one

    def pop(self):
        """End this style: the last one pushed that is still on."""
        self.leave(True)

    def leave(self, strict):
        levels = running()
        stack = LOOSE if levels is None else levels.stacks.get(levels.owner.stack[-1], ())
        if not any(row['by'] is self for row in stack):
            raise RuntimeError('style.pop: this style is not pushed here')
        if strict and stack[-1]['by'] is not self:
            raise RuntimeError('style.pop: a style pushed after this one is still on')
        while True:
            ended = stack.pop()
            OPEN[0] -= 1
            if ended['by'] is self:
                break
        if levels is not None:
            levels.tell_run()

    def __enter__(self):
        self.push()
        return self

    def __exit__(self, *error):
        # A body that raised may have left its own pushes on: they end with the block.
        self.leave(False)


def over(below, pushed):
    """The row of a pushed style: each property its own, or the one of the push under it. `called`
    are the views called under it (`Levels.tell`), kept from run to run (`Levels.push`)."""
    return {'background': pushed.background or below['background'], 'radius': pushed.radius or below['radius'],
            'base': pushed.base or below['base'], 'margin': below['margin'] if pushed.margin is None else pushed.margin,
            'by': pushed, 'called': set()}


def recorder(base):
    """The binding's DrawCapture, told its style as each run begins."""
    cascades = hasattr(base, 'cascaded')    # meltygui-imgui 2.0.14: the fills a view writes take the margin
    rescrolls = hasattr(base, 'rescroll')   # its containers are found where a view that scrolls draws them
    class Capture(base):
        levels = None       # the Levels of its surface
        node = 0
        name = ''           # the view's row in STYLES
        portal = False      # a popup or a floating window
        rule = None         # the `background` of the nearest @style at or above the view that gives one
        radius = None       # the `radius` of the nearest that gives one
        margin = None       # the `margin` of the nearest that gives one: a rule or four sides
        edged = None        # the margin the binding was last told for its runs (`remargin`)
        scrolling = False   # it scrolls under that margin: says how far as each run begins (`rescroll`)
        spaced = False      # a pushed margin is on in the run that is drawing (`Levels.tell_run`)
        flowing = False     # the graph was told its drawing moved what it laid out (`cascaded`)
        ground = None       # the base its own @style gives it
        own = ()            # the rules its own @style gives: asked again as each run begins (`recheck`)
        edits = -1          # EDITS when those were found
        seated = False      # its parent has seated it (Levels.seat)

        def begin_view(self, width, height, x, y, label):
            levels = self.levels
            if self.node in levels.fresh:
                levels.close(self.node, False)
            if levels.telling and self.node in levels.telling:
                levels.full.add(self.node)
            if self.edits != EDITS[0]:
                self.radius = levels.rule(self.node, self.name, 'radius')
                if self.radius is not None and not hasattr(levels.owner.imgui, 'STYLE_RADIUS'):
                    raise RuntimeError('@style(radius=...) needs meltygui-imgui 2.0.8: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                self.margin = levels.rule(self.node, self.name, 'margin')
                if self.margin is not None and not hasattr(levels.owner.imgui, 'STYLE_CASCADE'):
                    raise RuntimeError('style(margin=...) needs meltygui-imgui 2.0.14: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                row = STYLES.get(self.name) or NOTHING
                # Its own, or the one pushed where it is called: a base is for the view under it alone.
                self.ground = row['base'] or (levels.pushed.get(self.node) or NOTHING)['base']
                self.own = tuple(rule for rule in (row['background'], row['radius'], row['margin']) if callable(rule))
                self.rule = levels.rule(self.node, self.name, 'background')
                if self.rule is None and (self.radius is not None or self.node in levels.blocks and self.node not in levels.spacing
                                          or levels.rule(self.node, self.name, 'base') is not None):
                    # Under a `radius` or a `base` alone, colours are relative too, and drawn as written.
                    # So is a view whose body pushes a style: the fills before the push are its levels.
                    self.rule = written
                self.edits = EDITS[0]
            for rule in self.own:
                recheck(rule, levels, self.node)
            tint = levels.backdrop(self.node) if self.rule is not None else None
            margin = self.margin
            if callable(margin) or margin != self.edged:
                # A rule's code can be replaced in place: told as each run begins. A view that
                # scrolls has room for the margins of its containers past its height.
                self.scrolling = margin is not None and levels.owner.graph.is_scrollable(self.node)
                self.remargin(margin, self.scrolling)
            if margin is not None:
                if rescrolls and self.scrolling:
                    self.rescroll(*levels.owner.graph.state(self.node).scroll_offset)
                # The view around this one may have run without it, and this one may run alone: a
                # rule is asked with that view's margin as it is now, and the pointer is read
                # through the containers that view drew.
                above = levels.owner.captures.get(levels.owner.graph.parent(self.node))
                if above.__class__ is levels.kind:
                    self.surround(above)
            self.edged = margin
            self.spaced = False
            if self.radius is None:
                self.restyle(self.rule, tint, self.portal, self.ground)
            else:
                self.restyle(self.rule, tint, self.portal, self.ground, self.radius)
            base.begin_view(self, width, height, x, y, label)

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            levels = self.levels
            if self.node in levels.fresh or self.node in levels.spans:
                levels.close(self.node, True)
            if self.moved:
                self.levels.settle(self)
            if cascades and self.cascaded != self.flowing:
                # Its containers moved what it laid out, or no longer do: the graph asks this
                # capture where a child is drawn and what is under the pointer (`remap`, `unmap`).
                self.flowing = self.cascaded
                levels.owner.graph.cascade(self.node, self if self.flowing else None)
            if not self.seated:
                self.levels.seat(self)
            return ended

    return Capture


class Levels:
    """The relative styles of one surface's views (RetainedGui.levels)."""
    __slots__ = ('owner', 'edits', 'kind', 'stacks', 'pushed', 'blocks', 'spacing', 'telling', 'full', 'fresh', 'spans', 'held', '__weakref__')

    def __init__(self, owner):
        self.owner = owner
        self.edits = EDITS[0]
        # `refresh` waits: 2 since a view pushed the app's first style, 1 from the next frame's input pass
        # (RetainedGui._take_later) until that frame's tree makes the recorders (RetainedGui.frame).
        self.held = 0
        self.kind = None        # the recorder class, made with the first capture: the binding loads late
        self.stacks = {}        # running view -> the rows of the styles pushed in its body (`over`), last on top
        self.pushed = {}        # view -> the row that was on top where it was called
        self.blocks = set()     # views whose body pushed a style under no @style: styled, as written
        self.spacing = set()    # those of them that pushed only margins: no colour of theirs is styled
        # A view called under a pushed style is told it in RetainedGui's wrapper (`tell`), which an
        # unchanged call does not reach: it is finished natively. So the pushes of a body are kept
        # in order, each with the views called under it, and a push that has other rules than the
        # same one of the last run tells those views itself (`push`).
        self.fresh = {}         # running view -> the rows it has pushed in this run, in order
        self.spans = {}         # view -> the rows of its last finished run
        # Where that order cannot be relied on (a body pushed more or fewer styles than in its last
        # run, or pushes outside any view: 0), the views called there take the whole wrapper for a run.
        self.telling = set()
        self.full = set()       # the views of `telling` whose run began so: all they call is told anew
        SURFACES.add(self)

    def capture(self, node):
        """The recorder of one view (RetainedGui._capture): the binding's own until an app has a
        style, so an app without one runs the code it always did."""
        owner = self.owner
        if not STYLES and not self.blocks:
            return owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        if self.kind is None:
            if not hasattr(owner.imgui, 'style_arguments'):
                raise RuntimeError('@style needs meltygui-imgui 2.0.12 (style_arguments): install the binding '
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
        view recorded before the app had a style is given a recorder that takes one: in the frame
        after the push that asked (`held`), so no view runs twice in the frame that pushed."""
        owner = self.owner
        if self.edits == EDITS[0] or owner.stack or self.held:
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
        """The `kind` ('background', 'radius') of the nearest style at or above a view that gives
        one: its own `@style`, then the one pushed where it is called, then its parent's the same
        way. An immediate root is no view: its row is found by the name the surface keeps
        (`ImGuiInput.root`)."""
        owner = self.owner
        pushed = self.pushed
        while True:
            rule = (STYLES.get(name) or NOTHING)[kind]
            if rule is None and pushed:
                rule = (pushed.get(node) or NOTHING)[kind]
            if rule is not None:
                return rule
            if not node:
                return None
            node = owner.graph.parent(node)
            name = _renderer_name(owner.records[node][2]) if node else owner.imgui_input.root

    def push(self, pushed):
        """`style.push` in the body of the view that is running: the rest of its run is drawn with
        it. A view that is not styled yet (no `@style` above it, or an app with none at all) is,
        from its next run: that one comes in the next frame."""
        owner = self.owner
        node = owner.stack[-1]
        scope = owner.captures.get(node)
        if scope.__class__ is self.kind and scope.rule is not None and not hasattr(scope, 'rules'):
            raise RuntimeError('a pushed style needs meltygui-imgui 2.0.9 (DrawCapture.rules): install the binding '
                               'of ~/Desktop/meltygui-imgui into the environment that runs this app')
        stack = self.stacks.setdefault(node, [])
        row = over(stack[-1] if stack else NOTHING, pushed)
        stack.append(row)
        # The same push of the last run, by its place in the body: the views called under that one
        # are called under this one, and told here when its rules are other ones.
        rows = self.fresh.setdefault(node, [])
        last = self.spans.get(node, ())
        if node not in self.full and len(rows) < len(last):
            old = last[len(rows)]
            row['called'] = called = old['called']
            if (old['background'] is not row['background'] or old['radius'] is not row['radius']
                    or old['margin'] != row['margin'] or old['base'] != row['base']):
                for child in tuple(called):
                    if child in owner.records and child in self.pushed:
                        self.pushed[child] = row
                        self.again(child)
                    else:
                        called.discard(child)
        rows.append(row)
        OPEN[0] += 1
        coloured = pushed.background is not None or pushed.radius is not None
        if scope.__class__ is not self.kind:
            # No view of this app has a recorder that takes a style: all get one (`refresh`).
            if not coloured and node not in self.blocks:
                self.spacing.add(node)
            self.blocks.add(node)
            EDITS[0] += 1
            self.held = 2
            owner.wake_next(node)
        elif scope.rule is None and coloured:
            self.blocks.add(node)
            self.spacing.discard(node)
            scope.edits = -1
            owner.wake_next(node)
        else:
            self.tell_run()

    def turn(self, rule, node):
        """A rule answers anew (`recheck`, as it comes into force in `node`; 0: on another surface,
        or outside a view): the views drawn with its old answers run again. Those inside `node` in
        this frame, as its body calls them; the others in the next, since they may have run in this one."""
        owner = self.owner
        # The views whose body pushed it in their last run, then the views that run with it.
        users = {user for user, rows in self.spans.items()
                 if any(row['by'].background is rule or row['by'].radius is rule or row['by'].margin is rule for row in rows)}
        for user, scope in owner.captures.items():
            if scope.__class__ is self.kind and (scope.rule is rule or scope.radius is rule or scope.margin is rule):
                users.add(user)
        inside, pending = set(), list(owner.capture_children.get(node, ())) if node else []
        while pending:
            child = pending.pop()
            inside.add(child)
            pending.extend(owner.capture_children.get(child, ()))
        for user in users:
            if user in inside:
                owner.graph.invalidate_node(user)
            elif user != node and user not in owner.stack and user in owner.records:
                owner.wake_next(user)

    def tell_run(self):
        """Tell the binding the rules of the rest of the running view's run: the push on top, and
        under it what the run began with."""
        node = self.owner.stack[-1]
        scope = self.owner.captures.get(node)
        if scope.__class__ is self.kind:
            stack = self.stacks.get(node)
            row = stack[-1] if stack else NOTHING
            if scope.rule is not None:
                scope.rules(row['background'] or scope.rule, row['radius'] or scope.radius)
            if row['margin'] is not None or scope.spaced:
                scope.margins(scope.margin if row['margin'] is None else row['margin'])
                scope.spaced = row['margin'] is not None

    def close(self, node, ended):
        """A view's run begins or has ended: the styles its body left pushed are over. Ended, its
        pushes are kept for the next run to compare with. A body that pushed more or fewer than in
        its last run called views under other pushes than they were told: it runs once more, in the
        next frame, with all it calls told anew."""
        stack = self.stacks.pop(node, None)
        if stack:
            OPEN[0] -= len(stack)
        rows = self.fresh.pop(node, ())
        if not ended:
            return
        if node in self.full:
            self.full.discard(node)
            self.telling.discard(node)
        elif len(rows) != len(self.spans.get(node, ())):
            self.telling.add(node)
            self.owner.wake_next(node)
        if rows:
            self.spans[node] = rows
        else:
            self.spans.pop(node, None)

    def tell(self, node, parent):
        """A view is called (RetainedGui's wrapper, while a style is pushed anywhere or a view was
        told one): the row on top where it is called is its own from here on. True when that is
        another than it was called under before; the view and all inside it then run again."""
        stack = self.stacks.get(parent) if parent else LOOSE
        row = stack[-1] if stack else None
        old = self.pushed.get(node)
        if row is None:
            if old is None:
                return False
            del self.pushed[node]
        else:
            row['called'].add(node)
            self.pushed[node] = row
            if (old is not None and old['background'] is row['background'] and old['radius'] is row['radius']
                    and old['margin'] == row['margin'] and old['base'] == row['base']):
                return False
        self.again(node)
        return True

    def again(self, node):
        """A view is under another style than it ran with: it and all inside it find their rules
        anew and run again."""
        owner = self.owner
        pending = [node]
        while pending:
            node = pending.pop()
            scope = owner.captures.get(node)
            if scope.__class__ is self.kind:
                scope.edits = -1
            owner.graph.invalidate_node(node)
            pending.extend(owner.capture_children.get(node, ()))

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
        if not (styled is None or len(background) > 3 and background[3] < 1.0):
            background = (styled[0], styled[1], styled[2], 1.0)
        if scope.__class__ is self.kind and background[3] > 0.0:
            # A view that keeps a margin clear inside its rectangle paints its tint itself, inside
            # it: the raster would paint the whole rectangle.
            asked = (owner.invocations.get(owner.stack[-1]) or (None, NOTHING))[1]
            if scope.paint(background, asked.get('width', 0.0) is None, asked.get('height', 0.0) is None):
                return CLEAR
        return background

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
