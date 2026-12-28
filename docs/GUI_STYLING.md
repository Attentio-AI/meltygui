# Relative styles

Apply a look around a call. Keep its controls outside the scope so you
can always edit the result. Dragging a field updates `Dusk` immediately.
Its `@save(to_code=True)` decorator writes the literal at checkpoint or exit.

```python
from meltygui import columns, os_window, save, style
from meltygui.rust import draw_any


@save(to_code=True)
class Dusk:
    radius = 3
    font_size = 2
    background = (0.04, 0.08, 0.16)


@save
class Camera:
    settings = {"Exposure": 0.5, "Aperture": 2.8, "Tracking": True}


@os_window
def studio():
    controls, preview = columns(2)
    with controls:
        draw_any(Dusk)
    with preview, style(Dusk):
        draw_any(Camera.settings, expand=1)
```

Drag `radius` through zero, then change `font_size`. At a large offset,
a narrow pane can clip the labels. Drag the divider back to give them
room. Edit a camera field.
The preview and the preset are independent. Add `outline = 1.0` to
`Dusk` and run again. Neither the inspector nor the preview call changes.

## Choose a scope

| Form | Where it applies |
| --- | --- |
| `@style(...)` above `@gui` or `@os_window` | Every use of that definition. An `inside` table starts inside the decorated view. |
| `with style(...):` | Drawing and view calls in the block, including calls with `os_window=True`. Put the block around the call you want to select. |
| `style(inside={selector: style(...)})` | Calls that match while this table is in force. Each property has its own winner. |
| `look.push()` and `look.pop()` | The same scope when a block is awkward. Pop in reverse order, using `try/finally`. |

A decorated view's style takes effect inside its caller's style.
For instance, a local `radius=lambda: 4` sets the radius to 4 inside
`style(radius=10)`. Put `@style` above `@gui`. Each property, including
[effects](#effects), continues down the hierarchy until changed.

`style(Dusk)` reads supported class fields using Python attribute lookup.
A subclass can replace selected fields while keeping the rest live.

```python
from meltygui import effects


class Prism(Dusk):
    radius = 55
    effect = effects.glass


def preview():
    with style(Prism):
        draw_any(Camera.settings)
```

Here `Prism.radius` replaces the offset from `Dusk`. It adds 55 to the
written radius. Use `radius = lambda: 55` for a fixed radius.
An explicit keyword such as `style(Prism, radius=0)` wins over both
classes. Delete `Prism.radius` to follow `Dusk.radius` again.

`draw_any(Prism)` shows inherited fields alongside Prism's own fields.
Editing an inherited value there creates an override on Prism. Edit
`Dusk` to change the value for every preset that still inherits it.
To keep an override with `@save`, declare the field in the subclass body.
An assignment to an external function or type appears as its written
expression. The inspector edits the assignment without expanding the
referenced definition.

Editing a class's list of stops in place takes effect on the next frame.
From outside the UI, reassign the list to [wake an idle window](#when-a-live-edit-appears)
on CPython 3.12 or later. Reassign mappings when changing them.

`style_editor(Look)` is also available for direct class-attribute editing.
Use [Source](NATIVE_EDITOR.md#what-gets-written) for the code-backed inspector.

## Write relative rules

A number adds an offset once in its scope. A callable supplies a result.
A list supplies successive stops. For corners written as 8, 6 and 4 px:

```python
style(radius=2)                                          # 10, 8, 6
style(radius=lambda: 2)                                  #  2, 2, 2
style(radius=lambda parent, delta: parent + delta + 2)    # 10, 10, 10
style(radius=[4, 2, 0])                                  # 12, 8, 4
```

For a fill, `parent` is the fill beneath it after the current layer.
`delta` is the difference between the two fills as they entered this layer. A child at 0.25 on a parent at
0.20 has a delta of 0.05. If the parent becomes 0.30, `parent + delta`
gives 0.35. Returning a constant discards that relationship.

Use Python comparisons to work on one component at a time.

```python
style(decoration=lambda parent, delta: min(0.2, parent + delta))
style(radius=lambda parent, delta: max(0, parent + delta))
style(background=lambda parent, delta: parent if delta < 0 else parent + delta)
```

An ordering comparison (`<`, `<=`, `>`, `>=`, including `min` and `max`)
on the whole value runs the rule again with floats for each RGB channel,
corner or margin side. RGB comparisons preserve opacity. Keep rules free
of side effects since the part before the comparison also runs on the
whole value. Each stop in a list chooses independently.

For one decision about the entire color, compare a channel such as
`parent.r`. Indexing, `.clip(high=0.2)`, equality and explicit RGBA
returns still work on whole values.

| Property | Meaning in this engine |
| --- | --- |
| `background` | Adjust opaque fills. A grey or RGB offset preserves alpha. Rules use extended Rec. 2020 channels with an sRGB transfer curve. Keep the [HDR range](HDR_PORTABILITY.md). |
| `decoration` | Adjust open strokes, filled triangles and other marks. Numbers and tuples offset their own color. |
| `font_color` | Pin text to a signed offset from its styled background. A number offsets RGB equally. A tuple supplies individual channels. |
| `radius` | One adjustment or a tuple of four corners clockwise from top left |
| `outline` | Width of an existing rectangular outline. `lambda: 0` hides it. |
| `margin` | Uniform adjustment or a tuple of left, top, right and bottom |
| `font_size`, `weight` | Signed offsets. `font_size=2` adds 2 points and `font_size=lambda: 18` sets 18. |
| `font` | A family name such as `"JetBrains Mono"`, or a list of families |
| `level` | Offset or transform the position on the stops, e.g. `lambda parent: parent + 0.5` |

Keep signed results through interpolation. At draw time negative radii
and outline widths reach zero, alpha is bounded to 0–1, and font lookup
uses 4–96 points and weights 100–900. The nearest available face may
serve several weights.

In [Style Studio](../tools/style_studio.py), expand **Studio** or
**Dusk**, then **background**. The `tone` rule takes brightness in stops
(+1 doubles the light, −1 halves it). Saturation scales the distance
from neutral gray at the same luminance (−1 is grayscale, +1 doubles it).
Both preserve alpha and the original background swatch.

### Font color

```python
style(font_color=(0.5, 0.5, 0.5))                # 0.5 above each background
style(font_color=-0.4)                           # 0.4 below it
style(font_color=lambda: (0.9, 0.7, 0.2))        # one color everywhere
style(font_color=lambda parent, delta: parent + delta * 0.8)
```

Each layer measures `delta` between the text and its opaque fill or tint
as they enter that layer. It resolves the background, then passes that
result as `parent` to the text rule. For example, take a button with text
at 0.6 on a background of 0.2. If a hover layer raises the background to
0.6, `parent + delta` gives 0.6 + 0.4 = 1.0. Removing the hover layer
restores the original pair.

Omitting `font_color` or returning `None` keeps the incoming difference.
A constant rule sets the text color at its own layer. Later layers can
still move it with the fill. Lists step with nested fills.

Colors use the same extended Rec. 2020 channels as `background`. A gray
or RGB offset preserves text opacity. A fourth component offsets opacity.
Rules can return RGBA. The fill is measured before effects such as glass.
The optional dynamic contrast adjustment still runs at display time.

In Style Studio, open **Dusk** and edit **font_color**. Remove the
assignment in Python to inherit the previous rule.

## Decoration

```python
with style(decoration=lambda: (0.82, 0.48, 0.58)):
    left, right = columns(2)
    with left:
        draw_any(settings)
    with right:
        draw_tiles(tiles)
```

This makes disclosure triangles and tile grips pink. Row dividers
also use `decoration`. To color the rectangles behind the columns,
put `with style(background=lambda: (0.12, 0.18, 0.24)):` around the
`columns(2)` call. Drag the gap between them to resize.

Thin rectangles (under 4 px on either axis), open strokes, filled
triangles and translucent fills are marks. Closed outlines keep their
color difference from the fill beneath them. `outline` controls the width
of rectangular borders. Text and glyph icons use `font_color`.
A number or tuple adds to the incoming mark color. RGB offsets and
rules returning RGB keep opacity, including the difference between idle
and hovered grips. Supply RGBA to change opacity too.
A rule receives the resolved fill under the mark as `parent` and
the incoming difference as `delta`. Returning `parent + delta` keeps
the default. A list follows the depth of the surrounding fills.

## Levels and margins

Sibling fills use the same stop. The last stop repeats. Each property
advances on its own participants. Background and radius follow opaque
fills. Outlines need an outline. Text follows font scopes and nested fills.
A font pushed by a hosted app can retain its own offset.

Margins follow layout. With `style(margin=4)`, two buttons with a
4 px gap start 4 px inside the block and have 12 px between them.
Wrapping each button in a view, an ImGui group or a `push_id` / `pop_id`
pair keeps those distances. The outer margin stays outside. Adding a
second control inside a wrapper creates a new sibling gap.

A **list** supplies successive stops. For example, `margin=[4, 1]`
adds 4 px around a group and 1 px on each facing side of the items
inside. A four-number **tuple** gives left, top, right and bottom.
A flush outer edge starts at zero. Only siblings split existing spacing.
With a 4 px gap, `margin=lambda: 4` gives a 4 px outer margin and an
8 px gap. A numeric stop adds to each incoming share. A callable
returns the new share and can use the resolved `parent` and incoming
`delta` to compound through the hierarchy.

`draw_any` and `draw_collection` give each open branch its own layout
scope. With `margin=[5, (6, 0, 0, 0)]` the collection starts 5 px in
and each level of rows adds 6 px on the left. Siblings line up again
when a branch ends. Use `[5, (6, 0, 0, 0), 0]` to stop after the first
inset. Top and bottom spacing follow the first row level so the whole
tree keeps a common row height for scrolling. Earlier `draw_any_nested`
calls continue to work.

A new margin moves explicitly positioned content once. For example,
`left=20, top=20, width=100, height=40` under `margin=10` draws a
100 × 40 control at (30, 30). An overlay at (0, 0) inside it starts
at that same point. An additional `style(margin=3)` around the overlay
moves it to (33, 33). Sibling gaps still use both facing sides.

A position supplied through `initial` or a later state edit moves like
one supplied directly. The state keeps local coordinates so adding one
to `state.left` moves the view one pixel. Use `here` to follow its
placed rectangle from another view. The hit area moves with it. A wrapped
parent measures the space after the control too. A filling view keeps
the room it had before the margin moved it. At the edge of a fixed
parent, content can clip or scroll.

Draw a custom widget from its layout position. Ordinary margins leave
draw-list coordinates alone, including when using a list of stops.
To target drawing explicitly, select a painted kind and skip `view`.

With a 4 px gap, adjusting both facing sides by −1 leaves 2 px. At −2
they touch. At −4 the items overlap by 4 px. Compare with the style
removed. A zero stop participates and a rule returning `None` skips
an element. To select boxes use `margin=lambda kind: 4 if kind == "box" else None`.
The current kinds are `view`, `box`, `rect` and `line`. Margin rules also
accept `depth`. Prefer lists for successive levels.

### What one layer keeps

Each layer receives the result of the previous one. A 24 pt heading and
16 pt caption are 8 pt apart. If a second layer lifts the heading to 26
and keeps the difference, the caption becomes 18. A local offset of zero
keeps it there. Removing the lift restores 24 and 16.

For regular item spacing, each facing side starts with half of the gap.
A local ImGui spacing change supplies a new gap. Explicit spacers and
cursor moves can produce whitespace that a rule cannot measure this way.
The caller's earlier calculations, such as the starting position of a
centered stack, keep their original values. Use [explicit layout
measurement](GUI_PROTOTYPE.md#relative-layout) to explore those relationships.

## Select calls

For example, with `draw_tab` and `draw_tabs` imported from `meltygui.rust`:

```python
with style(inside={(draw_tabs, draw_tab): style(radius=4)}):
    _, state.preset = draw_tabs(state.preset, options=presets)
```

A selector can be a view function, a plain Python function, a type, a nonempty string or a `Shaped` pattern from `meltygui.rust`. For example, `Shaped(tuple, (3,), float)` selects three-element tuples of float kind. A tuple of selectors is a path, outermost first. The last step names the target. Steps can have other calls between them.

- A nonempty `name=` takes priority over a string `key=`. A collection supplies the actual keys of the path to a leaf. A literal slash in a key is just a slash.
- Type matching includes subclasses. `object` matches views generally, including those called without a value. A plain function participates when the table names the function itself.
- Resolve **each property separately**. First prefer a path ending in a name, then a longer path, then a more specific final match, then the later row. The current [matcher](../meltygui/core/styling/style_table.py) ranks a matching shape above an exact type, and a view ties an exact type at this step. Prefer unambiguous rows if those ties matter.

A literal `inside={...}` **replaces** the surrounding table. `inside={}` clears its rows for that scope. To keep earlier rows, use `inside=lambda parent: parent | {'Distance': style(weight=lambda: 400)}`. The rule receives the surrounding table as a read-only mapping. Returning an existing row unchanged preserves how much of its path matched outside the block. A new row starts matching here. Clearing a table does not undo properties already applied to a surrounding view.

A collection supplies the data path to a leaf. A flattened branch may
have no separate view call to replace. Use `view=` on a matching row for
a renderer swap. Preserve the call's key, compatible state fields,
arguments and return contract. Subsequent steps see the replacement.
Swapping one `@gui` view for another keeps an `os_window=True` call in its desktop window.
If it calls the original, narrow the inner table to avoid recursive swaps.
A plain Python function can be selected by function identity. A native
ImGui function cannot.

## Effects

[Style Studio](../tools/style_studio.py) keeps its presets and preview
in one file. Choose a sample and look using the two tab strips in the
right column. Shift-click another look to layer it. Toggle **Background**
below the tabs to see the sample with or without the pattern. Expand **Glass**
and **effect** on the left and drag **blur**. The preview uses the new
effect immediately. The preset's `@save(to_code=True)` writes the argument
back to `tools/style_studio.py` at checkpoint or exit.

Use a [built-in effect](../meltygui/effects.py) as it is or call it with
keyword overrides. This draws a glass panel with a shadow over earlier content.

```python
from meltygui import effects, imgui, style

with style(effect=[effects.shadow, effects.glass(blur=12)]):
    imgui.get_window_draw_list().add_rect_filled(20, 20, 240, 140, (0.6, 0.7, 0.9), 18)
```

You can also import each effect directly from `meltygui.effects`.

| Effect and defaults | What it draws |
| --- | --- |
| `glass(blur=8, frost=0.1, bend=16, bevel=24, zoom=1, shine=0.3)` | Zooms the backdrop about the center and mixes in the fill color by `frost`. The rim refracts by `bend` pixels over a `bevel`-pixel band. Set `bevel=0` to remove the rim and its shine. |
| `shadow(offset=(0, 6), blur=12, strength=0.35, tint=(0, 0, 0), reach=32)` | Draws a tinted shadow under the fill. Increase `reach` for large offsets and blur. Set `blur=0` for a hard edge. |
| `blur(radius=8)` | Blurs earlier pixels inside the fill by a radius in pixels. Text drawn afterward stays sharp. |

A `melty_window=True` view or popup can sample retained content underneath
it, including lower windows and pixels beyond its own edges. This also
works for an effect inside a child view. In [Glass](../tools/glass.py),
drag Frost over Prism, then turn on **HDR loupe** and move the pointer
across the overlap. Stripes mark pixels brighter than reference white.
With automatic caching off, each view sees only its own earlier pixels.
An `os_window=True` surface cannot sample the desktop or other native windows.

Effects apply to opaque rectangular fills and view tints throughout the
styled subtree. A nested style can replace the inherited effect or clear
it with `effect=[]`. Leaving that scope restores the outer effect.
Interior stages in a list run in order. An effect declared
with `reach=` draws underneath. A view's own clip still matters.

### Custom effects

A GLSL body returns a **linear premultiplied** color. For half opacity use
`style(effect="return color * 0.5;")`.

| Name | Meaning |
| --- | --- |
| `p`, `size` | Pixel position from the top left of this fill and its dimensions, both `vec2`. |
| `color` | Styled fill colour, or the previous interior stage's result. |
| `shape(q)`, `normal(q)` | Signed distance in pixels, negative inside, and the outward direction at a local point. Both follow the rounded corners. |
| `behind(q)`, `behind(q, blur)` | Earlier pixels in this render pass, optionally blurred over a radius in pixels. |
| `mouse`, `time` | Pointer in the same coordinates as `p`, and elapsed seconds. An active `time` uniform keeps frames coming. |

Declare fixed GLSL parameter types with numbers or tuples on
`meltygui.effect`. Supply values or live rules on a variant, e.g.
`lens(zoom=lambda: settings.zoom)`. Reuse the shader source while
dragging. A lens can only sample earlier pixels in its own pass.

## When a live edit appears

| What changed | When the runtime sees it |
| --- | --- |
| A local literal edited in a static style method | The views using that rule redraw with the updated function. |
| A value read by an ordinary colour, margin or font rule | When the rule comes into force again, for example on a block push or view run. An unrelated global write does not schedule that run. |
| A block's `inside` rule | An active block's table is checked as frames arrive. A changed answer schedules the owning body. A decorator's table rule is checked as its view begins. |
| An effect parameter | The surface checks live values on frames. A changed value can replay the graphics without running the view body. A changed `reach` reruns the view to rebuild geometry. |
| Pointer or clock | Linked shaders that use `mouse` react to pointer changes. An active `time` keeps animating. A comment containing the word “time” has no effect. |

Checks on incoming frames cannot wake an idle app by themselves.
Use ordinary edit returns and [wake readers](GUI_PROTOTYPE.md#results-from-other-threads)
for outside changes. A class assignment can wake its users on CPython
3.12 and later. On 3.11 the next frame picks it up.
