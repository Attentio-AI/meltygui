"""Relative styles: a colour is kept as its offset from the fill it is drawn on.

    from meltygui import os_window, style

    @style(background=[(0.10, 0.12, 0.16), lambda parent, delta: parent + delta + 0.03],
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
  `delta` its own offset from that level as the code wrote it, each `(r, g, b, a)`. `parent + delta`
  draws the app as written.
- `parent` and `delta` do arithmetic channel by channel, with a number, a bare tuple or each other
  (the binding's `StyleValue`): `parent + delta + 0.03`, `(parent + delta) * (1.0, 0.9, 0.8)`.
  `abs(delta)` and `.clip(low, high)` are per channel too. A rule answers RGB or RGBA (a
  `StyleValue`, a tuple or a list; None in it leaves that channel as written), a number for all,
  or None for the colour as written.
- Everything else (text, outlines, lines, see-through fills) keeps its written offset from the
  level it is drawn on.
- A view sits on the fill of its parent that holds it; a popup or a floating window where the view
  that declares it sits; a root view on the window's background, which no rule moves. A view is
  drawn over all its parent draws, so its parent seats it as the parent's run ends (`Levels.settle`).
- A grey value or colour tuple offsets each written fill. A list steps through colours and rules on nested fills.
- `radius(parent, delta)` is the same for corners: a rectangle's corners are four radii (top left,
  top right, bottom right, bottom left, in pixels) and the rule is asked once for the four, with
  the corners of the level it is drawn on and their own offsets from them as written:
  `radius=lambda parent: parent + (4.0, 4.0, 0.0, 0.0)`, or a number for all. An outline or a thin
  fill keeps its written offset from the fill under it, so it follows that fill's shape. The
  window's corners count as 0, and so do a `tint`'s: the raster paints a tint sharp.
- `outline(parent, delta)` is the width of an outline, in pixels: a rectangle's (`add_rect`), and
  ImGui's frame and window borders. `parent` is the width of the outline of the fill it is drawn
  on, as styled (0 where none is), and `delta` its own width as written less that one's, each a
  number: `parent + delta` draws it as written, `parent + delta + 0.5` each outline inside
  another half a pixel wider, `parent + delta * 2` every one twice as wide. An outline that hugs
  its fill is that fill's own, and what is drawn inside the fill measures from it; any other (a
  focus ring) holds nothing. A number offsets each original width.
  A list steps through offsets and rules. `outline=lambda: 0` draws none.
  A wider outline keeps its outer edge where it was written and grows inward, one
  under a pixel is a fainter pixel. Lines, circles and other strokes keep their width, and a
  shape written with no outline gets none.
- `margin` is room in pixels. Give a number, four sides `(left, top, right, bottom)`, a rule
  or a list of these. A rule gets all four sides together as `parent` and four zeros as `delta`.
  It is around every view under the style and around every ImGui widget their bodies
  lay out, so two things that follow each other are two margins and ImGui's own spacing apart.
  A view as large as its content is that much larger, and so pushes what follows it; one that
  fills keeps the margin clear inside the room it was given. Painted groups share coincident
  edges and space successive siblings along their axis. An immediate root has no capture.
  A margin rule says which elements take it by naming `kind`: `'view'` (a view or an ImGui
  widget), `'box'` (a container or inferred group), `'rect'` (a bare painted fill) or `'line'`
  (a thin painted fill), and `depth`, how many margins are around it. It answers
  None for one that takes none: what is on that sees the margin around it, where 0 is a margin of
  no room. A number, and a rule that names no `kind`, are for views and boxes:
  `margin=lambda parent, kind: parent + 4 if kind != 'line' else None`.
- `font_size` is the size of text, in points as the fonts are written (DejaVu 18 is 18 at any UI
  scale): a font is relative to the font around it. `font_size(parent, delta)` returns a size:
  `parent` is the size in force around it, as styled, and `delta` how much larger the code wrote
  this font than the one around it, which is 0 unless the code pushed one. The rule is asked
  as a view begins, as a style block opens, for a pushed font and on opaque fills.
  A fill steps from the one beneath it at draw time without changing layout.
  `font_size=lambda parent, delta: parent + delta - 1` makes nested boxes one point smaller.
  `with style(font_size=lambda parent: parent + 2):` makes the text of a block 2 larger than the
  text around it. A number shifts the font once in its scope.
  A pushed font keeps its written offset. The family stays as written, and its merged icons scale along.
- `weight` is the same for the weight of text, 100 to 900: `weight=lambda parent, delta: parent +
  delta + 100`, or a number. It is drawn with the nearest face the font has (DejaVu: 200, 400,
  700); `parent` is the weight as the rule answered it, so steps add up across nested boxes.
- `font` is the family of text: a name (`font='JetBrains Mono'`), looked up in the shipped fonts,
  then as a file path, then in the system's fonts, and baked on first use. A name with no font
  draws with the family around it. `font(parent, delta)` returns a name: `parent` is the family
  around it, `delta` the family the code wrote. Under a name, a font the code pushes in another
  typeface (a code font) keeps its own.
- A list is the stops: `font=['DejaVu Serif', 'DejaVu Sans']`, `font_size=[14, 4, -2, -5]`,
  `weight=[300, 200, 0]`, heading end first. Text sits at a place on them: 0 where the stops
  are written (the view under the style, the block it opens), and each view or nested fill is one stop
  further, held at the last stop of the longest list (a shorter one holds its last value).
  Between two stops a size and a weight blend, and the family is the nearer one.
- `level` is that place, relative as `font_size` is: `level=lambda parent: parent - 1` is one stop
  toward the heading from the text around it, `level=lambda: 0` the first stop. A rule is asked as a
  view begins and as the block that gives it opens, in place of the step of one; a pushed font
  and a block without `level` keep the place.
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

- A rule's answers are kept, and rules with the same code and the same captured values are one
  rule (`kept`; a captured style counts by what it gives, `alike`), which is what makes a lambda
  written in the body as cheap as a named one. A rule
  lives as long as a style, a pushed row or a view holds it; its answers go with it (`gone`).
- A rule may read what is outside it (a setting, a slider's value): where it comes into force, a
  push or the run of the view under its `@style`, it is asked again for what it has answered
  (`recheck`, once a frame), and when an answer is another one the views drawn with it run again.
  What it read has to run that body: a change no view runs for shows with the next run.

A style can hold a table for the things drawn under it, and a row can swap what draws a thing:

    with style(inside={(list, dict, Dog): BIG,                   # Dogs inside dicts inside lists
                       (draw_tabs, draw_tab): style(view=draw_fancy_tab, font_size=22.0),
                       'age': SMALL, object: style(...)}):
        draw_any(kennel)

- A row is `path: style`. A path names a thing by what it is and what it is in, never by where
  it is: its entries are read outermost first, the last is the thing styled, and anything may lie
  between two of them. An entry is a view or any Python function (no decorator: its code is
  swapped for a dispatcher, core/runtime/dispatch.py), a type (`object`: anything), a name (the
  `name=` of the call, else a `key=` that is a str) or a `Shaped`. One entry alone needs no tuple.
  A thing is a call: of a `@gui` view, with the type of the value it is passed and its name, or
  of a function a row names, which is a thing only for the entries that are that function.
- A row styles the thing and all that is drawn while it runs. For a view that is its own row,
  as a `@style` above it would be (a number offsets its size, a rule is asked once for it); for any
  other function a block written around its call, since what it draws is drawn in its caller's
  body. Rows that name one thing give it each property by itself; a property two of them give is
  the one of the row that ends in a name, then of the longer path, then of the nearer class over
  its base, then of the later row (style_table.py: `rank`).
- A path is met only by what is drawn under the style that holds its table. A dict is the table as
  written: the rows around it do not hold inside. A rule is asked with the table around it
  (`parent`, `{path: style}`) and answers one: `inside=lambda parent: parent | {float: BIG}`. A row
  it hands on has met what it met where it was written; a row it adds has met nothing. The rule
  of a block is asked again once a frame, so a row can come and go with a setting.
- The `inside` of a row is the table for what is in that thing; above a view (`@style(inside=...)`)
  it is the table for what every one of them draws.
- `view=` in a row is what draws the thing in place of the function the code called: a view, or
  anything that can be called, given the same arguments. From there the thing is that view: a row
  for the parts of the one the code called names none of its parts. One `@gui` view in place of
  another keeps the thing's state (they share the fields of the same name). A replacement that
  calls what it replaced is swapped again, like a function that calls itself.
- A view called with a `key` that carries its keys (core/rendering/keyed.py: `KeyPath`, a str with
  the keys from the top) is an item of the value of the view that calls it, found by those keys
  (`draw_collection` keys its rows so, by the string it always did): the values on the way are things it
  is in, each under its key as its name, though no view is called for them. A row styles such a
  value through the views called under it, and cannot swap it: there is no call.

`effect=` draws the fills under a style with a fragment shader (effect.py has the whole of it):

    with style(effect=effect('return vec4(color.rgb * 0.5, color.a);')):     # or the body alone, or a list

- An effect is for the levels a body paints in its block (and for a view's own `tint`), and for
  the view it is given to or called under: not for the views that view calls. `[]` is
  none from there in; `style(inside={object: style(effect=...)})` is everything inside.

Where things are, and how to change them:
- The table: what a path names and which row wins is style_table.py, plain logic with no window.
  How a call is seen, the row or block it is given and the view run in its place is
  style_calls.py. Here a pushed row holds the table in force under it (`over`: `inside`), so a
  view finds its table as it finds its rules (`Levels.table`), called or run alone. A view that
  rows name takes its row for that one call (`Levels.calling`, `called`, taken in `Levels.tell`)
  with no push in its caller. A call that is as it was is finished without being asked, so a body
  that runs under another table, or opens a block with another one, has every call told anew
  (`begin_view`, `Levels.push`). A recorder puts its view's table in force as each run begins
  (`begin_view`). The rules of the blocks in force are asked again in `Levels.reask`.
- Effects: `style(effect=)` is a Look (effect.py). A row holds the one in force (`over`,
  `called`: `effect`), a recorder its view's own (`Capture.look`, told with `relook` as each run
  begins) and the block's while one is open (`Levels.tell_run`, `tell_look`). A view under one is
  styled, as written (`written`). What moves with no body run is `Levels.move`, once a frame.
  A view that reads what is behind it gets no texture of its own (`Levels.behind`).
- What a block costs: `running` finds the surface (the last one first), `Levels.push` takes the
  row of the last run when the very style is pushed again over the same row and table, and the
  binding is told only what the style gives (`style.gives`, `Levels.tell_run`).
- What a surface keeps goes with it: `Levels.release` (RetainedGui.close) drops its rows, a
  recorder holds its Levels weakly, and nothing a table remembers holds the table
  (style_calls.py: `Step`), so a rule goes with the last style, row or view that holds it and
  never waits for the collector.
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
- For draw-list content, visual_hierarchy.h in the binding groups original rectangles and
  visual_paint.h places them. The offline candidate in tools/visual_hierarchy.py calls the
  same Tree::update through the binding. Both retain one prior layout for ambiguous gaps.
- What is a level, and the colour math: relative_style.h of the binding (`STYLE_LEAST`,
  `STYLE_EDGE`, `Style::fill`, `Style::mark`, `Style::turned`). A further rule is a name in
  `PROPERTIES` and a keyword of `style`, found with `Levels.rule` and handed to the binding in
  `begin_view`.
- The width of an outline: `Style::outlined` (and `hugs`, which outline is a fill's own) in
  relative_style.h of the binding, drawn in `ImDrawList::AddRect` (imgui_draw.cpp). Here it is a
  keyword like `radius` (`stroke` reads it), told in `begin_view` (`restyle`) and with a push
  (`tell_run`: `rules`).
- The font: `FontRun` in relative_style.h of the binding, with the hooks in `ImGui::PushFont` and
  `PopFont` (imgui.cpp) and `font_begin` in retained_capture.h. Here `font_size` and `weight` are told
  as each run begins (`refont`), with a push (`Levels.tell_fonts`: `fonts`) and as a block opens
  and closes (`font_open`, `font_close`). The fonts themselves are `FontManager.sized` in
  fonts.py: a size or weight that is not baked is drawn as the font around it for a frame, baked
  before the next one, and every view then runs again (`RetainedGui.flush`). The range of a
  size: `FONT_SMALLEST` and `FONT_LARGEST` in relative_style.h, as `FontManager.styled_font` bakes.
- The family and the place: `FontRun::entered` and `push` in relative_style.h (the step per
  view, the blend, which pushed font keeps its family). Here a name is a family number
  (`faced`, fonts.py: `family`, `lookup`, `_SHIPPED`), a face rule is asked through `facing`,
  and the place a style gives its own text is `place`.
- Left as written: images, and what an immediate root (`use_cache=False`) draws itself. Such a
  root is no view, so it can give its views a rule. A view under no `font_size` or
  `weight` keeps ImGui's font, as before: run alone it is drawn with the default one, not with
  one its caller pushed around it.
"""
import math
import sys
import weakref
from contextvars import ContextVar
from threading import get_ident

from meltygui.core.rendering.gui_prototype import _renderer_name
from meltygui.core.styling import class_style, effect as effects, style_calls, texture as textured
from meltygui.core.styling.class_style import MISSING
from meltygui.core.styling.style_table import EMPTY

# What a style can give, each found by itself (`Levels.rule`): a rule, or the value `style` reads
# it as (`margin` four sides, `outline` a width, `font_size` and `weight` a number or
# stops, `font` a family number or stops of them, `level` a number). One more is its name here,
# its keyword and check in `style`, and where the binding is told it (`recorder`).
PROPERTIES = ('background', 'radius', 'outline', 'margin', 'font_size', 'weight', 'font', 'level', 'hierarchy')
# The font properties that take stops.
STOPPED = ('font_size', 'weight', 'font')
# All a style gives the things under it: those, and what is no rule of a shape or a font (`over`, `joined`).
GIVEN = PROPERTIES + ('inside', 'effect', 'textures', 'texture')
# view name (`_renderer_name`) -> what its `@style` gave: {property: its rule or value, or None}
STYLES = {}
# How many rows were written (`style`). A surface that sees another count runs its views again.
EDITS = [0]


def written(parent, delta):
    """The rule that draws a thing as its code wrote it: the `background` of a styled view that
    was given none."""
    return parent + delta


# The row of a view without a `@style`.
NOTHING = dict.fromkeys(PROPERTIES)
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
LOOSE = ContextVar('loose_styles', default=())
# The row of the immediate root whose body is running, while its font is open (`Levels.enter`):
# what a style pushed there is pushed over.
FONT = 0xFFFFFFFF    # the bits of a view call's `around` that are the font there (Levels.letter)
ROOT = []
DEEPEST = 64            # pushes outside a view before one is taken for a push that is never popped
# How many pushed styles are on, everywhere: 0 costs a view call nothing (RetainedGui's wrapper).
OPEN = [0]
# A weak reference to the Levels `running` found last.
LAST = [lambda: None]
# What of a run a pushed style changes, and so what the binding is told as it is pushed and popped
# (`style.gives`, `Levels.tell_run`): its colour rules, its margin, its fonts, its effects.
COLOURS, MARGINS, FONTS, LOOKS, HIERARCHY = 1, 2, 4, 8, 16


def named(rule):
    """The arguments `rule` is given, as its signature names them, or None without the binding.
    TypeError for a name the binding does not have (meltygui-imgui: `style_arguments`)."""
    arguments = getattr(sys.modules.get('meltygui_imgui'), 'style_arguments', None)
    return None if arguments is None else arguments(rule)


def sides(margin, level=None):
    return _fills(margin, level, _sides)


def _sides(value):
    return _four(value, 'margin', 'sides (left, top, right, bottom)')


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def colour(value, alpha=0.0):
    if number(value):
        return (value, value, value, alpha)
    if isinstance(value, tuple) and len(value) in (3, 4) and all(number(c) for c in value):
        return value if len(value) == 4 else (*value, alpha)
    raise TypeError('style(background=...) takes a grey value, an RGB or RGBA tuple, a rule, or a list of these')


def corners(value):
    return _four(value, 'radius', 'corner radii')


def _four(value, name, parts):
    if number(value):
        value = (value,) * 4
    if isinstance(value, tuple) and len(value) == 4 and all(number(c) for c in value):
        return value
    raise TypeError(f'style({name}=...) takes finite pixel offsets, four {parts}, a rule, or a list of these')


def _arguments(rule):
    names = named(rule)
    if names is None:
        from inspect import signature, Parameter
        names = tuple(p.name for p in signature(rule).parameters.values() if p.default is Parameter.empty)
    return names


def channels(rule, convert):
    """Adapt a stop once, preserving the argument order of an ordinary rule."""
    if not callable(rule):
        return convert(rule)
    rule = kept(rule)
    names = _arguments(rule)
    if names == ('parent', 'delta'):
        return rule
    if any(name not in ('parent', 'delta') for name in names):
        raise TypeError('a style stop takes parent and delta')
    return kept(lambda parent, delta: rule(*[parent if name == 'parent' else delta for name in names]))


def _margin_stop(stop):
    """Only a stop that names kind can give a margin to a bare rectangle or line."""
    if not callable(stop):
        return _sides(stop)
    rule = kept(stop)
    names = _arguments(rule)
    indices = tuple(('parent', 'delta', 'depth', 'kind').index(name) for name in names)

    def answer(parent, delta, depth, kind):
        values = parent, delta, depth, kind
        return rule(*(values[i] for i in indices))

    return kept(answer)


def colours(value, level):
    return _fills(value, level, colour)


def _radius(value, level):
    return _fills(value, level, corners)


def _shift(amount):
    # The binding supplies the actual shape's original components, before any styling.
    rule = kept(lambda _written: _written + amount)
    rule._offset = amount
    return rule


def _fills(value, level, convert):
    """A literal offsets the original value. Only a rule can compound at each level."""
    if callable(value):
        named(value)
        return kept(value)
    if not isinstance(value, list):
        amount = convert(value)
        return amount if convert in (_sides, _width) else _shift(amount)
    if not value:
        name = {corners: 'radius', colour: 'background', _sides: 'margin', _width: 'outline'}[convert]
        raise TypeError(f'{name} needs at least one stop')
    margin = convert is _sides
    stops = tuple(_margin_stop(stop) if margin else channels(stop, convert) for stop in value)
    kinds = tuple(callable(stop) and 'kind' in _arguments(stop) for stop in value) if margin else ()
    return _palette(stops, kinds, level, convert)


def _palette(stops, kinds, level, convert):
    step = channels(level, convert) if callable(level) else None
    last = len(stops) - 1

    def palette(parent, delta, depth, _written, kind=None):
        if step is None:
            at = (level or 0) + depth
        else:
            at = 0
            for _ in range(int(depth)):
                at = step(at, 0)
        at = min(last, max(0, at))
        index = int(at)

        def answer(i):
            stop = stops[i]
            if kinds:
                if kind in ('rect', 'line') and not kinds[i]:
                    return None
                return stop(parent, delta, depth, kind) if callable(stop) else stop
            return stop(parent, delta) if callable(stop) else _written + stop

        low = answer(index)
        if at == index:
            return low

        def components(value):
            if kinds:
                if value is None or (not number(value) and None in value):
                    return None
                return _sides(value if number(value) else tuple(value))
            if value is None:
                return parent + delta
            if convert is _width or convert is float:
                return value
            if not number(value):
                value = tuple(value)
                if None in value:
                    relative = parent + delta
                    value = tuple(relative[i] if c is None else c for i, c in enumerate(value))
            return colour(value, 1.0) if convert is colour else corners(value)

        left, right = components(low), components(answer(index + 1))
        if left is None or right is None:
            return None
        if convert is _width or convert is float:
            return left + (right - left) * (at - index)
        return tuple(a + (b - a) * (at - index) for a, b in zip(left, right))

    palette = kept(palette)
    result = palette
    if kinds:
        # Margins have no written spacing. Only ask about marks when a stop names kind.
        if any(kinds):
            result = kept(lambda parent, delta, depth, kind: palette(parent, delta, depth, 0, kind))
        else:
            result = kept(lambda parent, delta, depth: palette(parent, delta, depth, 0))
        result._margin_stops = True
    if convert is float:
        result._font_stops = len(stops)
    else:
        result._palette = stops, kinds, level, convert
    return result


def _width(outline):
    if not number(outline):
        raise TypeError('style(outline=...) takes finite pixel offsets, a rule, or a list of these')
    return float(outline)


def stroke(outline, level=None):
    return _fills(outline, level, _width)


def scalar(name, value, stops=True):
    """A `font_size`, a `weight` or a `level` as the binding takes it: a rule, a number, or (not a
    `level`) the stops, a tuple of numbers. One out of range is the nearest in range where the
    font is found, as a rule's answer is (meltygui-imgui: FONT_SMALLEST to FONT_LARGEST,
    FONT_LIGHTEST to FONT_HEAVIEST; a place: the stops)."""
    if value is None:
        return None
    if callable(value):
        named(value)
        return kept(value)
    if stops and isinstance(value, (list, tuple)) and value:
        if all(number(stop) for stop in value):
            return tuple(float(stop) for stop in value)
        if all(number(stop) or callable(stop) for stop in value):
            return _palette(tuple(channels(stop, float) for stop in value), (), None, float)
    if not number(value):
        raise TypeError(f'style({name}=...) takes a number{", a list of numbers (the stops)" if stops else ""} '
                        'or a function of the arguments it names (parent, delta)')
    return float(value)


def faced(value):
    """A `font` as the binding takes it: the number of the family a name stands for (fonts.py:
    `family`), a tuple of them for stops, or a rule (`facing`)."""
    if value is None:
        return None
    if callable(value):
        return facing(value)
    from meltygui.core.styling.fonts import family
    if isinstance(value, str) and value:
        return float(family(value))
    if isinstance(value, (list, tuple)) and value and all(isinstance(name, str) and name for name in value):
        return tuple(float(family(name)) for name in value)
    raise TypeError('style(font=...) takes the name of a font, a list of names (the stops) '
                    'or a function of the arguments it names (parent, delta)')


def facing(rule):
    """A `font` rule as the binding asks it. Families go by number there; the rule is given their
    names, `parent` the family around the font and `delta` the family the code wrote, and
    answers a name (None: as written). A name with no font is the family around it."""
    names = named(rule)
    if names is None:
        names = ('parent', 'delta')
    if not set(names) <= {'parent', 'delta'}:
        raise TypeError('style(font=...) takes a function of parent and delta')
    rule = kept(rule)

    def asked(parent, delta):
        from meltygui.core.styling.fonts import family, family_name, missing
        given = {'parent': family_name(int(parent)), 'delta': family_name(int(delta))}
        answer = rule(*[given[name] for name in names])
        if answer is None:
            return None
        if not isinstance(answer, str):
            raise TypeError('a font rule answers the name of a font')
        answer = family(answer)
        return -1.0 if missing(answer) else float(answer)
    return kept(asked)


def found(face):
    """A `font` as the binding is told it now: a name with no font (fonts.py: `missing`) is the
    family around it. Asked where the rules are told, since a lookup answers later."""
    if face is None or callable(face):
        return face
    from meltygui.core.styling.fonts import missing
    if type(face) is tuple:
        return tuple(-1.0 if missing(int(family)) else family for family in face)
    return None if missing(int(face)) else face


def place(font_size, weight, font, level):
    """The place on the stops a style gives the text it comes into force for (the view under
    it, the block it opens): its `level` when that is a number, 0 where it writes stops, else
    None: the rule in force, or the step of one."""
    if level is not None and not callable(level):
        return level
    if type(font_size) is tuple or type(weight) is tuple or type(font) is tuple:
        return 0.0
    if getattr(font_size, '_font_stops', 0) or getattr(weight, '_font_stops', 0):
        return 0.0
    return None


def baked(binding):
    """The binding knows the fonts of the atlas as it is baked now: told before a font rule is
    asked, once per bake (`FontManager.tell`)."""
    from meltygui.core.melty import Melty
    fonts = Melty.font_mgr
    if fonts is not None:
        fonts.tell(binding)


def alike(values):
    """The values a rule holds (its defaults, what it captured), as what tells them apart: a style
    by what it gives (style_calls.py: `check`), anything else itself. A rule of a table that hands
    on a style made for it (`lambda parent: parent | {float: small}`) is the same rule when that
    style gives the same, so a table built anew around it is the table it was."""
    for value in values:
        if value.__class__ is style:
            return tuple([(style, style_calls.check(value, None)) if value.__class__ is style else value for value in values])
    return values


def kept(rule):
    """The one function kept for a rule: a lambda written in a body is another object in every run,
    and it is the same rule when its code, its defaults and what it captured are the same (`alike`),
    and a method when it is bound to the same thing as well. One that holds a value with no hash,
    or is no plain function or method, is itself."""
    try:
        bound, keywords, closure = getattr(rule, '__self__', None), rule.__kwdefaults__, rule.__closure__
        key = (rule.__code__, id(rule.__globals__), alike(rule.__defaults__) if rule.__defaults__ else None,
               alike(tuple([cell.cell_contents for cell in closure])) if closure else (),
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
    """The Levels of the surface whose view is running, or None. The one found last is asked
    first (`LAST`): the blocks of a body all open on one surface, and a walk through SURFACES
    costs each of them a microsecond."""
    levels = LAST[0]()
    thread = get_ident()
    if levels is not None and levels.thread == thread and levels.owner is not None and levels.owner.stack and levels in SURFACES:
        return levels
    for levels in SURFACES:
        if levels.thread == thread and levels.owner.stack:
            LAST[0] = weakref.ref(levels)
            return levels
    return None


def _checked(check, *args):
    """Drop only the bad property when there is a view to show the error in."""
    try:
        return check(*args)
    except Exception as error:
        from meltygui.core.rendering.gui_window_prototype import _render_error
        # A newly invalid property must not take another property's moved window.
        caller = sys._getframe(2)
        field = args[0] if check is scalar else check.__name__
        if not _render_error(style, error, f'{caller.f_code.co_qualname}:{caller.f_lineno}:{field}'):
            raise
        return None


def _hierarchy(value):
    if type(value) is not bool:
        raise TypeError('style(hierarchy=...) takes True or False')
    return value

def _view(view):
    if not callable(view):
        raise TypeError(f'style(view=...) takes what draws the thing: a view, or anything that can be called, not {view!r}')
    return view


class style:
    """Rules for what is drawn: above a view (`@style(...)` over `@gui` or `@os_window`) for that
    view and every view inside it, or around a part of a body (`with style(...):`, or `push()`
    and `pop()`) for what is drawn there and the views called there.
    `style(MyClass)` reads style attributes from the class. Assigning one updates blocks
    and decorated views. Explicit keywords override the class, including None.
    `background(parent, delta)` returns a fill's colour: `parent` is the colour of the fill it is
    drawn on, `delta` its own offset from it as the code wrote it, each `(r, g, b, a)` with arithmetic
    per channel (`parent + delta + 0.03`, `(parent + delta) * (1.0, 0.9, 0.8)`). It answers RGB,
    RGBA or a number for RGB. Scalar and RGB arithmetic preserve alpha.
    `radius` takes pixels, four corners clockwise from top left, a rule or a list like `background`.
    A number adds to each original radius, once per explicit scope.
    `outline(parent, delta)` returns an outline's width in pixels: `parent` the width of the
    outline of the fill it is drawn on, `delta` its own as written less that one's, each a number.
    A number offsets each written width. Zero keeps the width. Lists step by outline.
    A rule takes the arguments it names (`named`): both, one or none of them, in any order.
    `margin` is the room around every view and ImGui widget under the style, in pixels: a number,
    four sides `(left, top, right, bottom)`, a rule on all four sides together or a list of these.
    Negative margins close gaps and can overlap neighbours. A vertical gap includes
    the previous item's bottom margin and the next item's top margin.
    Groups in a draw list share coincident edges. Margins along a sequence space its siblings.
    `hierarchy=True` outlines these groups by depth, with faint bounds before insets.
    `font_size` is the size of text, in points: a font is relative to the font around it. A rule is
    asked with `parent`, the size in force around it, and `delta`, how much larger the code wrote
    this font (0 unless it pushed one): as a view begins, as a block opens, on opaque fills and for each
    `imgui.push_font`. A number shifts the size. A pushed font keeps its written offset.
    `weight` is the same for the weight of text (100 to 900, drawn with the nearest face).
    A size is held to 4 to 96 points and a weight to 100 to 900, written or answered by a rule;
    a rule that answers None leaves the font as written.
    `font` is the family of text: the name of a font (shipped, a file path, or one of the
    system's), or a rule that answers one, with `parent` the family around it and `delta` the
    family the code wrote.
    A list for `font_size`, `weight` or `font` is its stops, heading end first. Text sits at a place
    on them: 0 where the stops are written, one stop further in each nested view or fill, held at the
    last. `level` is that place: a number, or a rule of the place around it (`parent`).
    A background number offsets RGB and keeps alpha. Lists select offsets or rules by fill level.
    `inside` is a table for the things drawn under the style, `{path: style}`: a path names a
    thing by what it is and what it is in (a view or any Python function, a type, a name, a
    `Shaped`, or a tuple of them, outermost first). A dict is the table as written; a rule is
    asked with the table around it (`parent`) and answers one: `lambda parent: parent | {...}`.
    `view` is what draws a thing in place of the function the code called: in a row of a table."""
    __slots__ = PROPERTIES + ('inside', 'effect', 'textures', 'texture', 'view', 'same', 'rules', 'drawn', 'given', 'gives',
                              '_source')

    def __init__(self, source=MISSING, /, *, background=MISSING, radius=MISSING, outline=MISSING,
                 margin=MISSING, font_size=MISSING, weight=MISSING, font=MISSING, level=MISSING,
                 inside=MISSING, effect=MISSING, view=MISSING, hierarchy=MISSING, textures=MISSING, texture=MISSING):
        self._source = None
        if source is not MISSING or (isinstance(inside, dict) and
                                     any(type(item) is style and item._source is not None for item in inside.values())):
            args = locals()
            names = GIVEN + ('view',)
            overrides = {key: args[key] for key in names if args[key] is not MISSING}
            self._source = class_style.Source(source, overrides, names, style)
            return
        self.level = None if level is MISSING or level is None else _checked(scalar, 'level', level, False)
        self.background = None if background is MISSING or background is None else _checked(colours, background, level if self.level is not None else None)
        self.radius = None if radius is MISSING or radius is None else _checked(_radius, radius, self.level)
        self.outline = None if outline is MISSING or outline is None else _checked(stroke, outline, self.level)
        self.margin = None if margin is MISSING or margin is None else _checked(sides, margin, self.level)
        self.hierarchy = None if hierarchy is MISSING or hierarchy is None else _checked(_hierarchy, hierarchy)
        self.font_size = None if font_size is MISSING or font_size is None else _checked(scalar, 'font_size', font_size)
        self.weight = None if weight is MISSING or weight is None else _checked(scalar, 'weight', weight)
        self.font = None if font is MISSING or font is None else _checked(faced, font)
        # A table as written (style_table.py: Table), or a rule of the table around it.
        self.inside = None if inside is MISSING or inside is None else _checked(kept if callable(inside) else style_calls.written, inside)
        self.view = None if view is MISSING or view is None else _checked(_view, view)
        self.effect = None if effect is MISSING or effect is None else _checked(effects.looked, effect)
        # A basis of generators and a vector over it (texture.py): `bound` a tuple of them, `written` its stops.
        self.textures = None if textures is MISSING or textures is None else _checked(textured.bound, textures)
        self.texture = None if texture is MISSING or texture is None else _checked(textured.written, texture)
        self.same = None        # what tells it from another style as a row of a table (style_calls.py: `check`)
        self.told()

    def __getattr__(self, name):
        if name in style.__slots__ and name != '_source' and self._source is not None:
            return getattr(self._source.resolve(), name)
        raise AttributeError(name)

    def told(self):
        """What a push looks at each time, found once: `rules`, the rules it gives (asked again as it
        comes into force, `recheck`), `drawn`, whether it gives anything the binding is told,
        `given`, the properties it gives as (name, value) (`over`), and `gives`, what of a run a
        push of it changes (COLOURS, MARGINS, FONTS, LOOKS: `Levels.tell_run`)."""
        given = [getattr(self, name) for name in PROPERTIES]
        # (No generator: one a style would have the collector run in a loop that makes styles.)
        self.rules = tuple([rule for rule in given if callable(rule)])
        looks = self.effect is not None or self.textures is not None or self.texture is not None
        self.drawn = looks or given.count(None) != len(given)
        self.given = tuple([(name, value) for name, value in zip(PROPERTIES, given) if value is not None])
        self.gives = ((COLOURS if self.background is not None or self.radius is not None or self.outline is not None else 0)
                      | (MARGINS if self.margin is not None else 0)
                      | (HIERARCHY if self.hierarchy is not None else 0)
                      | (FONTS if (self.font_size is not None or self.weight is not None or self.font is not None
                                   or self.level is not None) else 0)
                      | (LOOKS if looks else 0))

    def _row(self):
        row = {name: getattr(self, name) for name in PROPERTIES}
        if self.inside is not None:
            row['inside'] = self.inside
        if self.effect is not None:
            row['effect'] = self.effect
        if self.textures is not None:
            row['textures'] = self.textures
        if self.texture is not None:
            row['texture'] = ((self.texture, self.textures),)
        return row

    def __call__(self, view):
        if not getattr(view, '__gui__', False):
            raise TypeError('@style goes above @gui or @os_window')
        name = _renderer_name(view.__gui_definition__[0])
        STYLES[name] = class_style.Decoration(self._source) if self._source is not None else self._row()
        EDITS[0] += 1
        return view

    def push(self):
        """This style holds from here on, until `pop`, or until the body that is running ends."""
        self.open(running())

    def open(self, levels):
        """`push`, by a caller that knows the surface whose view is running (`levels`; None: none is)."""
        if self._source is not None:
            current = class_style.applied(self._source, levels.owner if levels is not None else style_calls.drawing())
            current.open(levels)
            stack = levels.stacks[levels.owner.stack[-1]] if levels is not None else LOOSE.get()
            stack[-1]['template'] = self
            return
        if self.rules:
            node = levels.owner.stack[-1] if levels is not None else 0
            for rule in self.rules:
                recheck(rule, levels, node)
        if self.texture is not None:
            textured.recheck(self.texture)
        if levels is not None:
            return levels.push(self)
        loose = LOOSE.get()
        if len(loose) >= DEEPEST:
            raise RuntimeError('style.push outside a view, with no pop: nothing ends it there')
        row = over(loose[-1] if loose else NOTHING, self)
        LOOSE.set((*loose, row))
        OPEN[0] += 1
        try:
            self.apply_loose(row)
        except BaseException:
            self.shut(None, False)
            raise

    def apply_loose(self, row):
        late = False
        thread = get_ident()
        for surface in SURFACES:
            if surface.thread != thread:
                continue
            surface.telling.add(0)      # no body to keep the order of: the views called here are told one by one
            late = surface.loose() or late
        if late:
            EDITS[0] += 1
        if lettered(self):
            # No view draws the text of this body: the font is pushed for it, over the root's own.
            binding = sys.modules.get('meltygui_imgui')
            if hasattr(binding, 'open_style_font'):
                ground = ROOT[-1] if ROOT else NOTHING
                baked(binding)
                unroll(binding.open_style_font, self, {name: ground.get(name) if row[name] is None else row[name]
                                                       for name in LETTERS})
                row['opened'] = True

    def pop(self):
        """End this style: the last one pushed that is still on."""
        self.leave(True)

    def leave(self, strict):
        self.shut(running(), strict)

    def shut(self, levels, strict):
        """`pop` (or the end of a block: not `strict`), by a caller that knows the surface as `open` does."""
        stack = LOOSE.get() if levels is None else levels.stacks.get(levels.owner.stack[-1], ())
        if self._source is not None:
            for row in reversed(stack):
                if row.get('template') is self:
                    return row['by'].shut(levels, strict)
            raise RuntimeError('style.pop: this style is not pushed here')
        if not stack or stack[-1]['by'] is not self:
            if not any(row['by'] is self for row in stack):
                raise RuntimeError('style.pop: this style is not pushed here')
            if strict:
                raise RuntimeError('style.pop: a style pushed after this one is still on')
        gave = 0
        while True:
            if levels is None:
                ended, stack = stack[-1], stack[:-1]
                LOOSE.set(stack)
            else:
                ended = stack.pop()
            OPEN[0] -= 1
            gave |= ended['by'].gives
            if ended['opened']:
                if levels is None:
                    sys.modules['meltygui_imgui'].close_style_font()
                else:
                    levels.owner.captures[levels.owner.stack[-1]].font_close()
            style_calls.put(ended['before'])
            if ended['by'] is self:
                break
        if levels is not None and gave:
            levels.tell_run(gave)

    def __enter__(self):
        self.push()
        return self

    def __exit__(self, *error):
        # A body that raised may have left its own pushes on: they end with the block.
        self.leave(False)


# What a font is made of.
LETTERS = ('font_size', 'weight', 'font', 'level')


def lettered(given):
    """A style gives a font: some of LETTERS."""
    return given.font_size is not None or given.weight is not None or given.font is not None or given.level is not None


def unroll(open, pushed, row):
    """A style with a font comes into force (`open`: the binding's open_style_font): the rules
    of `row` hold from here on, and the font here is asked of what `pushed` itself gives."""
    font, level = found(row.get('font')), row.get('level')
    at = place(pushed.font_size, pushed.weight, pushed.font, pushed.level)
    if font is None and level is None and at is None and pushed.font is None:
        # (All a binding before 2.0.19 takes.)
        open(row['font_size'], row['weight'], pushed.font_size is not None, pushed.weight is not None)
    else:
        open(row['font_size'], row['weight'], pushed.font_size is not None, pushed.weight is not None, font,
             level if callable(level) else None, pushed.font is not None, at is None and pushed.level is not None, at)


SHAPES = ('background', 'radius', 'margin', 'outline')


def _plus(a, b):
    if isinstance(a, tuple):
        return tuple(x + y for x, y in zip(a, b))
    return a + b


def _layer(name, outer, inner):
    """Sum explicit offsets once. A rule supplies a result instead of an offset."""
    if outer is None or inner is None:
        return inner if outer is None else outer
    if name not in SHAPES:
        return inner  # FontRun carries font offsets across scopes.
    add = getattr(inner, '_offset', None) if callable(inner) else inner
    base = getattr(outer, '_offset', None) if callable(outer) else outer
    if base is not None and add is not None:
        total = _plus(base, add)
        return total if name in ('margin', 'outline') else _shift(total)
    if add is not None and not (any(add) if isinstance(add, tuple) else add):
        return outer
    # A list selects a new offset at each level. Fold surrounding literals
    # into the stops when the scope opens, never once per shape.
    amount, sequence = (base, inner) if base is not None else (add, outer)
    if amount is not None and hasattr(sequence, '_palette'):
        stops, kinds, level, convert = sequence._palette
        shifted = tuple(stop if callable(stop) else _plus(stop, amount) for stop in stops)
        return _palette(shifted, kinds, level, convert)
    return inner


def over(below, pushed):
    """The row of a pushed style: each property its own, or the one of the push under it. `key`
    is all of them, which tells two rows apart. `called` are the views called under it
    (`Levels.tell`), kept from run to run (`Levels.push`); `opened`: it is a font of its own in
    the run that pushed it (`Levels.push`), which ends with it.
    `inside` is the table in force under it, which it puts in force (style_calls.py: `put`): the
    one around it, or what its own `inside` makes of that one. `before` is the one around it, for
    its end, and `asked` the rule and the table it was asked with, to ask again (`Levels.reask`).
    `under` is the row it was pushed over."""
    row = NOTHING.copy() if below is NOTHING else {name: below[name] for name in PROPERTIES}
    for name, value in pushed.given:
        row[name] = _layer(name, row[name], value)
    around = table = style_calls.TABLE.get()
    if pushed.inside is not None:
        table = style_calls.answer(pushed.inside, around)
        style_calls.put(table)
    row['inside'] = table
    # For the fills of the block and the views called in it, not for what those call (`begin_view`).
    row['effect'] = below.get('effect') if pushed.effect is None else pushed.effect
    _textured(row, below, pushed)
    row['key'] = tuple(row.values())
    row['by'], row['called'], row['opened'] = pushed, set(), False
    row['before'], row['asked'] = around, (pushed.inside, around) if callable(pushed.inside) else None
    row['under'] = below        # (`Levels.push`: the same style over the same row under the same table is the same row)
    return row


def _textured(row, below, given):
    """The basis and the layers of a row (texture.py): `textures` is the basis bound on top (None:
    the one around the body), `texture` each `texture=` on, outermost first, as (stops, the basis
    it was written under or None)."""
    basis, layers = below.get('textures'), below.get('texture') or ()
    if given is not None:
        if given.textures is not None:
            basis = given.textures
        if given.texture is not None:
            layers += ((given.texture, basis),)
    row['textures'], row['texture'] = basis, layers


REPORTED = set()


def _texture_error(error, where):
    """A `texture` that cannot answer is left out, and says so in a window beside the view that is
    running (stderr, once, where there is none)."""
    from meltygui.core.rendering.gui_window_prototype import _render_error
    if not _render_error(style, error, where) and where not in REPORTED:
        REPORTED.add(where)
        sys.stderr.write(f'meltygui: style  {type(error).__name__}: {error}\n')

class Named(dict):
    """The row of a view that rows of a table name (`called`): a dict that takes a weak reference,
    so the table that gave it remembers it without keeping it (style_calls.py: `Step`)."""
    __slots__ = ('__weakref__',)


def called(below, given, table):
    """The row of one view that the rows of a table name (style_calls.py): `given` is the style
    they give it (None: only a table), over the row its call stands in (`below`, or None), and
    `table` is the one in force inside it. It is the view's alone, with no push in the body that
    calls it (`Levels.tell` takes it from `Levels.calling`): `own` says so, and that what it
    gives is the view's as a `@style` above it would be (`begin_view`)."""
    below = below or NOTHING
    if given is None:
        row = Named({name: below.get(name) for name in PROPERTIES})
    else:
        row = Named({name: _layer(name, below.get(name), getattr(given, name)) for name in PROPERTIES})
    row['inside'], row['own'] = table, given or True
    row['effect'] = below.get('effect') if given is None or given.effect is None else given.effect
    _textured(row, below, given)
    row['key'] = tuple(row.values())
    row['by'] = given
    return row


def joined(styles):
    """One style of several, the weakest first: each property from the last that gives it, as the
    rows of a table that name one thing give it. None when they give nothing a block holds."""
    made, given = style.__new__(style), False
    for name in GIVEN:
        value = None
        for one in styles:
            if getattr(one, name) is not None:
                value = getattr(one, name)
        setattr(made, name, value)
        given = given or value is not None
    made.view = made.same = None
    made._source = None
    made.told()
    return made if given else None


class Given:
    """A row read as the style that wrote it (`unroll`)."""
    __slots__ = LETTERS

    def __init__(self, row):
        for name in LETTERS:
            setattr(self, name, row.get(name))


def tell(scope, font_size, weight, on, font, level):
    """Tell a capture the rules of the fonts of the rest of its run (meltygui-imgui: `fonts`).
    A binding before 2.0.19 takes a size and a weight."""
    if font is None and not callable(level):
        scope.fonts(font_size, weight, on)
    else:
        scope.fonts(font_size, weight, on, font, level if callable(level) else None)


def recorder(base):
    """The binding's DrawCapture, told its style as each run begins."""
    cascades = hasattr(base, 'cascaded')    # meltygui-imgui 2.0.14: the fills a view writes take the margin
    rescrolls = hasattr(base, 'rescroll')   # its containers are found where a view that scrolls draws them
    measured = hasattr(getattr(sys.modules.get('meltygui_imgui'), 'core', None), '_layout_commit')
    class Capture(base):
        levels = None       # the Levels of its surface, held weakly and called to read it: a recorder keeps no surface
        node = 0
        name = ''           # the view's row in STYLES
        portal = False      # a popup or a floating window
        rule = None         # the `background` of the nearest @style at or above the view that gives one
        radius = None       # the `radius` of the nearest that gives one
        outline = None      # the `outline` of the nearest that gives one: a rule or a width
        margin = None       # the `margin` of the nearest that gives one: a rule or four sides
        hierarchy = None
        font_size = None    # the `font_size` the binding is told: the rule of the nearest that gives one, the number its
        weight = None       # own @style gives, or None (it keeps the font around it); `weight` the same
        font = None         # the same for its family (`found`), by number
        level = None        # the rule of the place on the stops of the views under it, or None: one stop on
        place = None        # the place of its own text when its @style gives it (`place`)
        fonted = False      # a `font_size`, `weight`, `font` or `level` is in force for it
        refonted = False    # the binding was told one for its runs (`refont`)
        lettered = None     # the rules the run that is drawing was last told (`Levels.tell_fonts`)
        edged = None        # the margin the binding was last told for its runs (`remargin`)
        layout = None       # a measured flow belongs only to this retained view
        scrolling = False   # it scrolls under that margin: says how far as each run begins (`rescroll`)
        spaced = False      # a pushed margin is on in the run that is drawing (`Levels.tell_run`)
        flowing = False     # the graph was told its drawing moved what it laid out (`cascaded`)
        own = ()            # the rules its own @style gives: asked again as each run begins (`recheck`)
        edits = -1          # EDITS when those were found
        seated = False      # its parent has seated it (Levels.seat)
        look = None         # its effects (effect.py: Look): its own @style's, or of the block it is called in
        plain = None        # those without the vector of its levels (texture.py), which `look` draws first
        basis = None        # the generators bound for what it draws, and each `texture=` in force for it,
        entries = ()        # outermost first, as (stops, basis) (`Levels.textured`)
        chain = None        # those as a texture.Chain, or None: its levels hold no vector
        ground = textured.ZERO  # the state of the fill of its parent that holds it (`Levels.reground`)
        asked = ()          # the stops of its own `texture=`: asked again as each run begins (texture.recheck)
        told_own = None     # those as the binding was last told them for its runs (`relook`)
        looking = None      # the look of the levels drawn now, in the run that is drawing (`Levels.tell_look`)
        looks_run = None    # the looks told in its last run, each as it was told: what moves with no body run (`Levels.move`)
        inside = EMPTY      # the table in force for what it draws (`Levels.table`)
        ran = EMPTY         # the one its last run began under
        walked = None       # the rows of the views this run called for items of its value, in order (style_calls.py:
        walks = None        # `walk`), and those of its last run: a call whose row is another one is told anew
        tabled = None       # the rule of its own @style that answered it, and the table it was asked with
        before = None       # the table that was in force as its run began, while it runs

        def begin_view(self, width, height, x, y, label):
            levels = self.levels()
            if levels.classes:
                levels.classes.pop(self.node, None)
            decoration = STYLES.get(self.name)
            if type(decoration) is class_style.Decoration:
                decoration.read(levels, self.node)
            if self.node in levels.fresh:
                levels.close(self.node, False)
            if levels.telling and self.node in levels.telling:
                levels.full.add(self.node)
            if self.edits != EDITS[0]:
                self.radius = levels.rule(self.node, self.name, 'radius')
                if self.radius is not None and not hasattr(levels.owner.imgui, 'STYLE_RADIUS'):
                    raise RuntimeError('@style(radius=...) needs meltygui-imgui 2.0.8: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                self.outline = levels.rule(self.node, self.name, 'outline')
                if self.outline is not None and not hasattr(levels.owner.imgui, 'STYLE_STROKE'):
                    raise RuntimeError('style(outline=...) needs meltygui-imgui 2.0.20: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                self.margin = levels.rule(self.node, self.name, 'margin')
                self.hierarchy = levels.rule(self.node, self.name, 'hierarchy')
                if self.margin is not None and not hasattr(levels.owner.imgui, 'STYLE_CASCADE'):
                    raise RuntimeError('style(margin=...) needs meltygui-imgui 2.0.14: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                row = STYLES.get(self.name) or NOTHING
                self.own = tuple(rule for rule in row.values() if callable(rule))
                # A surrounding block already shifted the font. Only the view's own
                # decorator and table entries apply another offset here.
                named = (levels.pushed.get(self.node) or NOTHING).get('own')
                if named is not None and named is not True:
                    self.own += named.rules
                    row = {**row, **{name: getattr(named, name) for name in LETTERS if row.get(name) is None}}
                # Stops are in force for every view under them, as a rule is.
                font_size, weight, font, level = (levels.rule(self.node, self.name, name) for name in LETTERS)
                self.fonted = font_size is not None or weight is not None or font is not None or level is not None
                if self.fonted and not hasattr(levels.owner.imgui, 'STYLE_FONT'):
                    raise RuntimeError('style(font_size=...) needs meltygui-imgui 2.0.18: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                if ((font is not None or level is not None or type(font_size) is tuple or type(weight) is tuple)
                        and not hasattr(levels.owner.imgui, 'STYLE_FACE')):
                    raise RuntimeError('style(font=...), style(level=...) and stops need meltygui-imgui 2.0.19: install '
                                       'the binding of ~/Desktop/meltygui-imgui into the environment that runs this app')
                self.font_size = (font_size if callable(font_size) or type(font_size) is tuple
                                  or row.get('font_size') is not None else None)
                self.weight = weight if callable(weight) or type(weight) is tuple or row.get('weight') is not None else None
                self.font = found(font if callable(font) or type(font) is tuple or row.get('font') is not None else None)
                self.level = level if callable(level) else None
                # Its own text: where its @style puts it. A style pushed where it is called put
                # the text of that block there, and the view is one stop on.
                self.place = place(row.get('font_size'), row.get('weight'), row.get('font'), row.get('level'))
                self.rule = levels.rule(self.node, self.name, 'background')
                # An effect is for the view it is given to or called under: not found further out.
                look = row.get('effect')
                if look is None:
                    look = (levels.pushed.get(self.node) or NOTHING).get('effect')
                self.look = self.plain = look if look is not None and look.parts else None
                # A vector is for every view under its style, as a colour rule is.
                self.basis, self.entries = levels.textured(self.node, row)
                self.chain = textured.chain(self.basis, self.entries, _texture_error) if self.entries else None
                self.asked = tuple(stops for stops, _ in row.get('texture') or ())
                if named is not None and named is not True and named.texture is not None:
                    self.asked += (named.texture,)
                if self.chain is not None:
                    self.look = textured.look(self.chain, self.ground, self.plain)
                if self.look is not None and not hasattr(levels.owner.imgui, 'STYLE_EFFECT'):
                    raise RuntimeError('style(effect=...) needs meltygui-imgui 2.0.21: install the binding of '
                                       '~/Desktop/meltygui-imgui into the environment that runs this app')
                if self.rule is None and (self.radius is not None or self.outline is not None or self.look is not None
                                          or self.node in levels.blocks and self.node not in levels.spacing):
                    # Under a `radius` or an `outline` alone, colours are relative too, and drawn as written.
                    # So is a view whose body pushes a style: the fills before the push are its levels.
                    self.rule = written
                self.inside = around = levels.around(self.node)
                self.tabled = None
                if row.get('inside') is not None:
                    self.inside = style_calls.answer(row['inside'], around)
                    self.tabled = (row['inside'], around) if callable(row['inside']) else None
                self.edits = EDITS[0]
            for rule in self.own:
                recheck(rule, levels, self.node)
            for stops in self.asked:
                textured.recheck(stops)
            if levels.painting:
                if not self.seated:
                    # Its first run: on the fill its parent has drawn so far. `reground` seats it from there on.
                    self.ground = levels.ground(self)
                self.look = textured.look(self.chain, self.ground, self.plain)
            if self.tabled is not None and style_calls.answer(*self.tabled) is not self.inside:
                # As its other rules, the rule of its table is asked as each run begins: the views
                # inside ran under the table it answered before.
                self.inside = style_calls.answer(*self.tabled)
                for child in tuple(levels.owner.capture_children.get(self.node, ())):
                    levels.again(child)
            if self.inside is not self.ran:
                # Another table than in its last run: the views it calls may be named by other rows, and a
                # call that is as it was is finished without being asked. So each is told anew, once.
                self.ran = self.inside
                levels.telling.add(self.node)
                levels.full.add(self.node)
            if self.walked is not None or self.walks is not None:
                self.walks, self.walked = self.walked, None
            if self.inside is not style_calls.TABLE.get():
                # Its body runs under its own table, wherever it runs from: called, or alone.
                self.before = style_calls.TABLE.get()
                style_calls.put(self.inside)
                levels.live = True
            tint = levels.backdrop(self.node) if self.rule is not None or self.fonted else None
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
            if self.fonted or self.refonted:
                # As a margin rule, a font rule is told as each run begins. A run of this view alone
                # begins with the font its last run inside the view around it found there.
                above = levels.owner.captures.get(levels.owner.graph.parent(self.node))
                if self.fonted:
                    baked(levels.owner.imgui)
                above = above if above.__class__ is levels.kind else None
                if self.font is None and self.level is None and self.place is None:
                    self.refont(self.font_size, self.weight, self.fonted, above)
                else:
                    self.refont(self.font_size, self.weight, self.fonted, above, self.font, self.level, self.place)
                self.refonted = self.fonted
            self.lettered = (self.font_size, self.weight, self.font, self.level) if self.fonted else None
            look = self.look
            if look is not None or self.told_own is not None:
                # Told as each run begins: a reach that is a rule is asked here.
                told = None
                if look is not None:
                    levels.ready(look)
                    told = look.told()
                if told != self.told_own:
                    self.relook(told)
                    self.told_own = told
                self.looks_run = [(look, told)] if look is not None else None
            elif self.looks_run is not None:
                self.looks_run = None
            self.looking = look
            if self.outline is not None:
                self.restyle(self.rule, tint, self.portal, None, self.radius, self.outline)
            elif self.radius is None:
                self.restyle(self.rule, tint, self.portal, None)
            else:
                self.restyle(self.rule, tint, self.portal, None, self.radius)
            base.begin_view(self, width, height, x, y, label)
            if self.hierarchy:
                levels.owner.imgui.core._show_hierarchy(self, True)

            if measured and margin is not None and not self.scrolling:
                return self._draw_layout
            self.layout = None

        def _draw_layout(self, fn, args):
            if self.layout is None or self.layout.code is not fn.__code__:
                if ("app" not in args and "begin_child" not in fn.__code__.co_names
                        and not any(type(v) in (tuple, list) and v for v in args.values())):
                    return fn(**args)
                from meltygui.core.styling.layout_style import Layout
                self.layout = Layout(fn)
            return self.layout.draw(self, fn, args)

        def end(self):
            # (A body that raised ends here, with no `end_view`.)
            if self.before is not None:
                style_calls.put(self.before)
                self.before = None
            base.end(self)

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            levels = self.levels()
            if self.looks_run is not None or self.node in levels.moving or self.node in levels.glass:
                levels.moved(self)
            if levels.painting:
                levels.reground(self)
            if self.node in levels.fresh or self.node in levels.spans or (levels.full and self.node in levels.full):
                levels.close(self.node, True)
            if self.before is not None:
                style_calls.put(self.before)
                self.before = None
            if self.moved:
                levels.settle(self)
            if cascades and self.cascaded != self.flowing:
                # Its containers moved what it laid out, or no longer do: the graph asks this
                # capture where a child is drawn and what is under the pointer (`remap`, `unmap`).
                self.flowing = self.cascaded
                levels.owner.graph.cascade(self.node, self if self.flowing else None)
            if not self.seated:
                levels.seat(self)
            return ended

    return Capture


class Levels:
    """The relative styles of one surface's views (RetainedGui.levels)."""
    __slots__ = ('owner', 'edits', 'kind', 'stacks', 'pushed', 'blocks', 'spacing', 'telling', 'full', 'fresh', 'spans', 'held',
                 'lettered', 'asking', 'calling', 'moving', 'programs', 'live', 'thread', 'glass', 'backdrops', 'demote',
                 'next_trim', 'checked', 'classes', 'changed', 'painting', '__weakref__')

    def __init__(self, owner):
        self.owner = owner
        self.thread = get_ident()
        self.edits = EDITS[0]
        self.classes = {}
        self.changed = set()
        # `refresh` waits: 2 since a view pushed the app's first style, until the next frame begins
        # (RetainedGui._take_later, or `frame` for a host with no input pass).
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
        # The font in force where each view was last called, by the binding's number for it
        # (`style_font`, read by RetainedGui's wrapper, with RetainedGui.atlas above it): a view
        # called under another one runs again (`letter`).
        self.lettered = {}
        # The views whose last run opened a block with a table that a rule answered (`reask`).
        self.asking = set()
        # (the view whose body is running, the row of the one view it is calling now): what the rows of a
        # table give that view, written by style_calls.py around the call and taken in `tell`.
        self.calling = None
        # view -> its recorder, for the views with an effect that moves with no body run (`move`): a
        # value or a reach that is a rule, a body that reads the time or the pointer.
        self.moving = {}
        self.programs = {}      # program number -> source and linked uniform usage
        self.next_trim = 64
        self.checked = set()    # named rules already rechecked by another call this frame
        self.glass = {}         # reader -> optional raster boundaries between it and its pass
        self.backdrops = {}     # boundary -> how many readers still need it open
        self.demote = set()
        # Something is asked once a frame (`refresh`): a rule of a block's table (`asking`), a look that
        # moves (`moving`), or a table a body of this surface put in force and may have left there. The
        # one flag a frame tests in a surface with no table and no effect.
        self.live = False
        # A style of this surface gave a basis or a vector (texture.py): views look for the fill they sit on.
        self.painting = False
        SURFACES.add(self)

    def release(self):
        """The surface is closed (RetainedGui.close): the rows it kept of its views go now, with
        the styles and rules they hold, and it keeps its surface no longer. Nothing of it waits
        for a collection: a surface and its Levels hold each other until here."""
        SURFACES.discard(self)
        class_style.SURFACES.discard(self)
        self.classes.clear()
        self.changed.clear()
        for kept in (self.stacks, self.pushed, self.fresh, self.spans, self.moving, self.lettered,
                     self.blocks, self.spacing, self.telling, self.full, self.asking, self.programs,
                     self.glass, self.backdrops, self.demote):
            kept.clear()
        self.calling = self.owner = None
        self.live = False

    def capture(self, node):
        """The recorder of one view (RetainedGui._capture): the binding's own until an app has a
        style, so an app without one runs the code it always did."""
        owner = self.owner
        if not STYLES and not self.blocks:
            scope = owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        else:
            if self.kind is None:
                if not hasattr(owner.imgui, 'style_arguments'):
                    raise RuntimeError('@style needs meltygui-imgui 2.0.12 (style_arguments): install the binding '
                                       'of ~/Desktop/meltygui-imgui into the environment that runs this app')
                self.kind = recorder(owner.imgui.DrawCapture)
                self.curve()
            scope = self.kind(f'gui-capture-{id(owner)}-{node}')
            scope.levels = weakref.ref(self)
            scope.node = node
            scope.name = _renderer_name(owner.records[node][2])
            scope.portal = bool(owner.graph.is_portal(node))
        around = self.lettered.get(node, 0) & FONT
        if around:
            # Its first run may be one of the view alone (a row that scrolls into sight).
            baked(owner.imgui)
            scope.around(around)
        return scope

    def letter(self, node, around):
        """A view is called under another `around` than at its last call (RetainedGui's wrapper):
        another font (the low bits, `FONT`: the binding's `style_font` there), which its recorder is
        told for the runs of the view alone, or another epoch above them (RetainedGui.atlas). True
        when the view is to run again: it was drawn with the old font, or has not run in this epoch.
        A first call, and the first one whose font is known, have nothing to compare. A view the
        frame's input ran before its caller gave it another font (a slider that moves the size of
        the view it is in) has run in this frame: it runs with the new font in the next."""
        old = self.lettered.get(node)
        self.lettered[node] = around
        owner = self.owner
        if old is None or (old ^ around) & FONT:
            scope = owner.captures.get(node)
            if scope is not None:
                scope.around(around & FONT)
            if old is None:
                return False
            if old & FONT:
                if owner.executor.ran_since(node, owner.since):
                    owner.wake_next(node)
                    return False
                return True
            if old == around & ~FONT:
                return False
        return not owner.executor.ran_since(node, owner.drawn)

    def loose(self):
        """A style is pushed outside any view (`style.push`). In an app with no other style the
        views have the binding's own recorder: those made from here on take a style, and True when
        some were made before, which get one in the next frame (`refresh`, as after `push`)."""
        if STYLES or self.blocks:
            return False
        self.blocks.add(0)
        if not self.owner.captures:
            return False
        self.held = 2
        if self.owner.request_frame:
            self.owner.request_frame()
        return True

    def enter(self):
        """The host's tree begins (RetainedGui.frame). An immediate root is no view: the font its
        `@style` gives is pushed for the text its body draws, and the views called there begin
        with it. True when one was: `leave` ends it."""
        name = self.owner.imgui_input.root
        row = STYLES.get(name) if name else None
        if type(row) is class_style.Decoration:
            row.read(self, 0)
        if row is None or all(row.get(name) is None for name in LETTERS):
            return False
        binding = self.owner.imgui
        if not hasattr(binding, 'open_style_font'):
            return False
        for name in LETTERS:
            if callable(row.get(name)):
                recheck(row[name], self, 0)
        baked(binding)
        unroll(binding.open_style_font, Given(row), row)
        ROOT.append(row)
        return True

    def leave(self):
        ROOT.pop()
        self.owner.imgui.close_style_font()

    def curve(self):
        """Give the binding the curve Melty packs HDR colours on (hdr_color.py)."""
        from meltygui import hdr_color
        self.owner.imgui.set_style_curve(*hdr_color._curve_params())

    def refresh(self, tree=False):
        """Run every view again when a rule was written since they ran (RetainedGui.flush). A
        view recorded before the app had a style is given a recorder that takes one: in the frame
        after the push that asked (`held`), so no view runs twice in the frame that pushed. Under
        a host with a tree (`tree`: RetainedGui._renew asks, `flush` does not) no view is marked:
        True says that each is to run where the tree declares it, where the font around it is known.
        It is asked where the frame's input pass begins, so a view the input runs has the rules as
        edited and a recorder that takes them; an edit after that is the next frame's."""
        owner = self.owner
        if self.classes and owner.hosted is tree and not owner.stack:
            class_style.refresh(self)
        if self.checked and owner.hosted is tree and not owner.stack:
            self.checked.clear()
        if self.live and owner.hosted is tree and not owner.stack:
            if style_calls.TABLE.get() is not EMPTY and not LOOSE.get() and running() is None:
                style_calls.put(EMPTY)      # a frame begins: what a body that raised left in force is over
            if self.asking:
                self.reask()
            if self.moving:
                self.move()
            self.live = bool(self.asking or self.moving)
        if self.edits == EDITS[0] or owner.stack or self.held or owner.hosted is not tree:
            return False
        self.edits = EDITS[0]
        if self.kind is not None:
            owner.imgui.forget_styles()
            self.curve()
        for node in owner.records:
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                owner.executor.forget_capture(node)
                owner.captures.pop(node).close()
            if not tree:
                owner.graph.invalidate_node(node)
        return True

    def rule(self, node, name, kind):
        """The `kind` ('background', 'radius') of the nearest style at or above a view that gives
        one: its own `@style`, then the one pushed where it is called, then its parent's the same
        way. An immediate root is no view: its row is found by the name the surface keeps
        (`ImGuiInput.root`)."""
        owner = self.owner
        pushed = self.pushed
        result = None
        while True:
            rule = (STYLES.get(name) or NOTHING).get(kind)
            if kind in SHAPES:
                result = _layer(kind, rule, result)
                if pushed:
                    result = _layer(kind, (pushed.get(node) or NOTHING).get(kind), result)
                if callable(result) and not hasattr(result, '_offset') and not hasattr(result, '_palette'):
                    return result
            else:
                if rule is None and pushed:
                    rule = (pushed.get(node) or NOTHING).get(kind)
                if rule is not None:
                    return rule
            if not node:
                return result
            node = owner.graph.parent(node)
            name = _renderer_name(owner.records[node][2]) if node else owner.imgui_input.root

    def textured(self, node, row):
        """The generators bound for what a view draws and each `texture=` in force for it, outermost
        first, as (stops, the basis it was written under): its parent's, then those of the block or
        row it is called under, then its own `@style`'s (`row`)."""
        owner = self.owner
        above = owner.captures.get(owner.graph.parent(node)) if node else None
        basis, entries = (above.basis, above.entries) if above.__class__ is self.kind else (None, ())
        for given in (self.pushed.get(node), row):
            layers = given.get('texture') if given else None
            if layers:
                entries += tuple((stops, basis if own is None else own) for stops, own in layers)
            if given and given.get('textures') is not None:
                basis = given['textures']
        if entries or basis is not None:
            self.painting = True
        return basis, entries

    def painted(self, scope, row, plain):
        """The Look of the levels a running view draws under the pushed `row`, with the effects of
        `plain`: the view's own vector, under the layers and the basis the row adds."""
        basis, layers = row.get('textures'), row.get('texture')
        chain = scope.chain
        if layers or basis is not None:
            self.painting = True
            around = scope.basis
            chain = textured.chain(around if basis is None else basis, scope.entries + tuple(
                (stops, around if own is None else own) for stops, own in layers or ()), _texture_error)
        return textured.look(chain, scope.ground, plain)

    def ground(self, scope):
        """The state of the fill a view sits on (texture.py): the last one its parent has drawn
        that holds its corner, else what the parent sits on. A root sits on none."""
        owner = self.owner
        parent = owner.graph.parent(scope.node)
        above = owner.captures.get(parent) if parent else None
        if above.__class__ is not self.kind:
            return textured.ZERO
        (left, top), (x, y) = owner.graph.origin(parent), owner.graph.origin(scope.node)
        table = textured.fills(above) if above.looks_run or above.looking is not None else ()
        return textured.holding(table, x - left + 1.0, y - top + 1.0) or above.ground

    def reground(self, scope):
        """A view's run ended: each view inside sits on the fill that holds it now. One drawn with
        a vector that sat on another state runs again (in the next frame when it has run in this
        one, as `settle`); one drawn with none hands its ground to the views inside it."""
        owner = self.owner
        children = owner.capture_children.get(scope.node)
        if not children:
            return
        captures, origin = owner.captures, owner.graph.origin
        table = textured.fills(scope) if scope.looks_run else ()
        left, top = origin(scope.node)
        pending = []
        for child in children:
            x, y = origin(child)
            pending.append((child, (textured.holding(table, x - left + 1.0, y - top + 1.0) if table else None) or scope.ground))
        while pending:
            node, ground = pending.pop()
            held = captures.get(node)
            if held.__class__ is not self.kind or held.ground is ground:
                continue
            held.ground = ground
            if held.chain is not None or held.looks_run:
                if owner.executor.ran_since(node, owner.since):
                    owner.wake_next(node)
                else:
                    owner.graph.invalidate_node(node)
            else:
                pending.extend((inner, ground) for inner in owner.capture_children.get(node, ()))

    def around(self, node):
        """The table in force where a view is called: the one of the block its call stands in (a
        row holds it, `over`), else the one in force for what the view around it draws."""
        row = self.pushed.get(node) if node else None
        if row is not None and row.get('inside') is not None:
            return row['inside']
        return self.table(self.owner.graph.parent(node)) if node else EMPTY

    def table(self, node):
        """The table in force for what a view draws: the one around it, or what the `inside` of
        its own `@style` makes of that one. 0 is the immediate root."""
        owner, around = self.owner, self.around(node)
        name = _renderer_name(owner.records[node][2]) if node else owner.imgui_input.root
        own = (STYLES.get(name) or NOTHING).get('inside') if name else None
        return around if own is None else style_calls.answer(own, around)

    def reask(self):
        """The rules that answered the tables of the blocks in force are asked again, once a frame
        and before its views run (`refresh`): a rule may read what is outside it, and no view
        runs for that. The body that opened a block whose rule answers another table runs again,
        and tells the views called in the block (`push`)."""
        owner = self.owner
        for node in tuple(self.asking):
            rows = self.spans.get(node, ()) if node in owner.records else ()
            if not any(row.get('asked') for row in rows):
                self.asking.discard(node)
            elif any(row.get('asked') and style_calls.answer(*row['asked']) is not row['inside'] for row in rows):
                owner.graph.invalidate_node(node)

    def ready(self, look):
        """Link each layout once per surface. Hot edits are swept after the finished packets land."""
        for program, _, _ in look.parts:
            if program.number not in self.programs:
                usage = (False, False, False)
                if self.owner.graphics:
                    gpu = self.owner._ensure_gpu()
                    usage = gpu.effect_program(program.number, program.source, program.uniforms)
                self.programs[program.number] = program, usage

    def trim(self):
        for number in self.owner.gpu.trim_effects():
            self.programs.pop(number)
        self.next_trim = len(self.programs) + 64

    def tell_look(self, scope, look):
        """The effects of the levels the running view draws from here on are `look` (None: none):
        those of a block that opened or closed in its body."""
        if look is scope.look:
            scope.looks(own=True)
        elif look is None:
            scope.looks(None)
        else:
            # Told once in a run: a block that opens again (one around each of many fills) hands the
            # binding the telling it has, which it knows by that object.
            for one, told in scope.looks_run or ():
                if one is look:
                    break
            else:
                self.ready(look)
                told = look.told()
                if scope.looks_run is None:
                    scope.looks_run = []
                scope.looks_run.append((look, told))
            scope.looks(told)
        scope.looking = look

    def forget(self, node):
        """A capture left the surface or stopped sampling its surroundings."""
        self.moving.pop(node, None)
        for boundary in self.glass.pop(node, ()):
            self.backdrops[boundary] -= 1
            if not self.backdrops[boundary]:
                del self.backdrops[boundary]
                self.demote.discard(boundary)

    def moved(self, scope):
        """A backdrop reader and its ancestors must share the pass up to a root or portal.
        Keep the path so a retired reader can release it after the graph dropped the node."""
        node = scope.node
        timed = pointed = behind = dynamic = False
        for look, _ in scope.looks_run or ():
            dynamic = dynamic or look.ruled or look.reaches
            for program, _, _ in look.parts:
                clock, pointer, backdrop = self.programs[program.number][1]
                timed |= clock
                pointed |= pointer
                behind |= backdrop
        if behind and node not in self.glass:
            graph = self.owner.graph
            path = self.glass[node] = []
            boundary = node
            while not graph.is_portal(boundary):
                parent = graph.parent(boundary)
                if not parent:
                    break
                path.append(boundary)
                if boundary not in self.backdrops:
                    self.demote.add(boundary)
                self.backdrops[boundary] = self.backdrops.get(boundary, 0) + 1
                boundary = parent
        elif not behind and node in self.glass:
            self.forget(node)
        if timed or pointed or dynamic:
            self.moving[node] = scope, timed, pointed
            self.live = True
        else:
            self.moving.pop(node, None)

    def move(self):
        """Once a frame, before its views run (`refresh`): what an effect reads that no body runs
        for. A reach that is a rule and answers another one runs the view, since it sizes what is
        drawn. A value that is a rule is asked again (the binding's `retone`), and its rows are
        handed to the raster when one moved; a body that reads `mouse` is given the pointer in its
        view; one that reads `time` is drawn again in every frame. Each of those replays the pass
        that holds the view and asks for the next frame, and no view body runs."""
        owner = self.owner
        gpu, pointer = owner.gpu, None
        for node, (scope, timed, pointed) in tuple(self.moving.items()):
            if gpu is None or owner.captures.get(node) is not scope:
                del self.moving[node]
                continue
            again = timed
            ruled = False
            for look, told in scope.looks_run or ():
                if look.reaches and look.told() != told:
                    owner.graph.invalidate_node(node)
                    break
                ruled = ruled or look.ruled
            else:
                if pointed:
                    if pointer is None:
                        pointer = owner.imgui.get_io().mouse_pos
                    x, y = owner._position(node)
                    again = gpu.pointer(node, pointer[0] - owner.origin[0] - x, pointer[1] - owner.origin[1] - y) or again
                rows = scope.retone() if ruled else None
                if rows is not None:
                    gpu.effect_rows(node, rows)
                if again or rows is not None:
                    owner.graph.request_composition(node)
                    if owner.request_frame:
                        owner.request_frame()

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
        if pushed.outline is not None and not hasattr(owner.imgui, 'STYLE_STROKE'):
            raise RuntimeError('style(outline=...) needs meltygui-imgui 2.0.20: install the binding of '
                               '~/Desktop/meltygui-imgui into the environment that runs this app')
        stack = self.stacks.get(node)
        if stack is None:
            stack = self.stacks[node] = []
        below = stack[-1] if stack else NOTHING
        # The same push of the last run, by its place in the body: the views called under that one
        # are called under this one, and told here when its rules are other ones.
        rows = self.fresh.get(node)
        if rows is None:
            rows = self.fresh[node] = []
        last = self.spans.get(node, ())
        old = last[len(rows)] if len(rows) < len(last) and node not in self.full else None
        if (old is not None and old['by'] is pushed and old.get('under') is below and old['before'] is style_calls.TABLE.get()
                and (old['asked'] is None or style_calls.answer(*old['asked']) is old['inside'])):
            # The very style, over the row and under the table it was pushed over in the last run: its row
            # is that one, as it stands (the views called under it, the rows it gave them), with nothing made.
            row = old
            row['opened'] = False
            if pushed.inside is not None:
                style_calls.put(row['inside'])
        else:
            row = over(below, pushed)
            if old is not None:
                row['called'] = called = old['called']
                row['owned'] = old.get('owned')
                if old.get('key') == row['key']:
                    pass
                elif row['owned'] or old.get('inside') is not row['inside']:
                    # Views called under it have rows of their own from a table (`called`), or its table is
                    # another one and they may get some: every view this body calls from here on is told anew.
                    self.telling.add(node)
                    self.full.add(node)
                else:
                    for child in tuple(called):
                        if child in owner.records and child in self.pushed:
                            self.pushed[child] = row
                            self.again(child)
                        else:
                            called.discard(child)
        stack.append(row)
        rows.append(row)
        OPEN[0] += 1
        if pushed.inside is not None:
            self.live = True        # (a body that raises may leave its table in force: `refresh` sees to it)
        try:
            self.apply(scope, node, pushed, row)
        except BaseException:
            rows.pop()
            pushed.shut(self, False)
            raise

    def apply(self, scope, node, pushed, row):
        """Apply the new row while it is on the stack, so a failing rule can unwind it."""
        owner = self.owner
        coloured = pushed.gives & (COLOURS | LOOKS)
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
            self.tell_fonts(scope, row)
        elif pushed.gives:
            self.tell_run(pushed.gives)
        if pushed.gives & FONTS and hasattr(scope, 'font_open'):
            if scope.__class__ is not self.kind:
                # The first push of an app: this run still has the binding's own recorder, which
                # takes the fonts of a block all the same. So the first frame asks for them.
                baked(owner.imgui)
                tell(scope, row['font_size'], row['weight'], True, found(row['font']), row['level'])
            # A font comes into force here: what the block's rule makes of the one around it,
            # at the place the block gives its text.
            at = place(pushed.font_size, pushed.weight, pushed.font, pushed.level)
            if pushed.font is None and pushed.level is None and at is None:
                scope.font_open(pushed.font_size is not None, pushed.weight is not None)
            else:
                scope.font_open(pushed.font_size is not None, pushed.weight is not None, pushed.font is not None,
                                at is None and pushed.level is not None, at)
            row['opened'] = True

    def turn(self, rule, node):
        """A rule answers anew (`recheck`, as it comes into force in `node`; 0: on another surface,
        or outside a view): the views drawn with its old answers run again. Those inside `node` in
        this frame, as its body calls them; the others in the next, since they may have run in this
        one, as has a view inside that the frame's input ran (a slider that moves what the rule reads)."""
        owner = self.owner
        # The views whose body pushed it in their last run, then the views that run with it.
        users = {user for user, rows in self.spans.items()
                 if any(getattr(row['by'], name) is rule for row in rows for name in PROPERTIES)}
        for user, scope in owner.captures.items():
            if scope.__class__ is self.kind and (scope.rule is rule or scope.radius is rule or scope.outline is rule
                                                 or scope.margin is rule
                                                 or scope.font_size is rule or scope.weight is rule
                                                 or scope.font is rule or scope.level is rule):
                users.add(user)
        inside, pending = set(), list(owner.capture_children.get(node, ())) if node else []
        while pending:
            child = pending.pop()
            inside.add(child)
            pending.extend(owner.capture_children.get(child, ()))
        for user in users:
            if user in inside and not owner.executor.ran_since(user, owner.since):
                owner.graph.invalidate_node(user)
            elif user != node and user not in owner.stack and user in owner.records:
                owner.wake_next(user)

    def tell_run(self, what=COLOURS | MARGINS | FONTS | LOOKS | HIERARCHY):
        """Tell the binding the rules of the rest of the running view's run: the push on top, and
        under it what the run began with. `what`: only those a style that was pushed or popped
        gives (`style.gives`), since the others are as the binding was told them."""
        node = self.owner.stack[-1]
        scope = self.owner.captures.get(node)
        if scope.__class__ is self.kind:
            stack = self.stacks.get(node)
            row = stack[-1] if stack else NOTHING
            if what & COLOURS and scope.rule is not None:
                background = _layer('background', scope.rule, row['background'])
                radius = _layer('radius', scope.radius, row['radius'])
                outline = _layer('outline', scope.outline, row['outline'])
                if outline is None:
                    scope.rules(background, radius)
                else:
                    scope.rules(background, radius, outline)
            if what & HIERARCHY:
                visible = scope.hierarchy if row['hierarchy'] is None else row['hierarchy']
                self.owner.imgui.core._show_hierarchy(scope, bool(visible))
            if what & MARGINS and (row['margin'] is not None or scope.spaced):
                # A block can be the first margin in a scrolling view. Its
                # children are in content coordinates, its fills in the viewport.
                if scope.margin is None and not scope.spaced:
                    scrolling = self.owner.graph.is_scrollable(node)
                    if scrolling != scope.scrolling:
                        scope.remargin(None, scrolling)
                        scope.scrolling = scrolling
                    if scrolling:
                        scope.rescroll(*self.owner.graph.state(node).scroll_offset)
                scope.margins(_layer('margin', scope.margin, row['margin']))
                scope.spaced = row['margin'] is not None
            if what & FONTS:
                self.tell_fonts(scope, row)
            if what & LOOKS:
                # The effects of the push on top, or what the run began with; an empty one is none.
                look = row.get('effect')
                look = scope.plain if look is None else look if look.parts else None
                if self.painting or row.get('texture') or row.get('textures') is not None:
                    look = self.painted(scope, row, look)
                if look is not scope.looking:
                    self.tell_look(scope, look)
        elif hasattr(scope, 'fonts'):
            # The binding's own recorder, in the run of the app's first push (`push`): the fonts
            # of the push on top, or as written again.
            stack = self.stacks.get(node)
            row = stack[-1] if stack else NOTHING
            tell(scope, row['font_size'], row['weight'], any(row.get(name) is not None for name in LETTERS),
                 found(row.get('font')), row.get('level'))

    def tell_fonts(self, scope, row):
        """Tell the binding the rules of the fonts that come into force in the rest of the run
        that is drawing, when they are others than it was last told: those of the push on top
        (`row`), and under them what the run began with. A view under no font takes them from
        its first push on, and is as written again when the last is popped."""
        font_size, weight, font, level = row.get('font_size'), row.get('weight'), found(row.get('font')), row.get('level')
        on = scope.fonted or font_size is not None or weight is not None or font is not None or level is not None
        font_size = scope.font_size if font_size is None else font_size
        weight = scope.weight if weight is None else weight
        font = scope.font if font is None else font
        # A place that is a number is the block's own: the views called there are one stop on.
        level = scope.level if level is None else level if callable(level) else None
        told = (font_size, weight, font, level) if on else None
        if told != scope.lettered:
            if told is not None:
                baked(self.owner.imgui)
            tell(scope, font_size, weight, told is not None, font, level)
            scope.lettered = told

    def close(self, node, ended):
        """A view's run begins or has ended: the styles its body left pushed are over. Ended, its
        pushes are kept for the next run to compare with. A body that pushed more or fewer than in
        its last run called views under other pushes than they were told: it runs once more, in the
        next frame, with all it calls told anew."""
        stack = self.stacks.pop(node, None)
        if stack:
            OPEN[0] -= len(stack)
            if ended:
                style_calls.put(stack[0].get('before', EMPTY))      # the tables they put in force end with them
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
            if any(row.get('asked') for row in rows):
                self.asking.add(node)
                self.live = True
        else:
            self.spans.pop(node, None)

    def tell(self, node, parent):
        """A view is called (RetainedGui's wrapper, while a style is pushed anywhere or a view was
        told one): the row on top where it is called is its own from here on. True when that is
        another than it was called under before; the view and all inside it then run again."""
        calling = self.calling
        if calling is not None and calling[0] == parent:
            # The rows of a table name this one view: its row is its own, over the one its call stands in.
            self.calling = None
            row, old = calling[1], self.pushed.get(node)
            if old is row:
                return False
            self.pushed[node] = row
            return False if old is not None and old.get('key') == row['key'] else self.again(node)
        stack = self.stacks.get(parent) if parent else LOOSE.get()
        row = stack[-1] if stack else None
        old = self.pushed.get(node)
        if row is None:
            if old is None:
                return False
            del self.pushed[node]
        else:
            row['called'].add(node)
            self.pushed[node] = row
            if old is not None and old.get('key') == row['key']:
                return False
        return self.again(node)

    def again(self, node):
        """A view is under another style than it ran with: it and all inside it find their rules
        anew and run again. True when that is now, where the tree declares them. A view the
        frame's input ran before the style around it changed (a click in it that picks another
        look) has run in this frame: it and all inside it run in the next (False)."""
        owner = self.owner
        late = owner.executor.ran_since(node, owner.since)
        pending = [node]
        while pending:
            node = pending.pop()
            scope = owner.captures.get(node)
            if scope.__class__ is self.kind:
                scope.edits = -1
            if late:
                owner.wake_next(node)
            else:
                owner.graph.invalidate_node(node)
            pending.extend(owner.capture_children.get(node, ()))
        return not late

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
            background = styled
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


style_calls.RELATIVE = sys.modules[__name__]        # the glue of tables builds rows and blocks with this file
