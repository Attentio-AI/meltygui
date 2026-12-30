# Relative styles

Style the preview. Keep its controls outside so you can undo any edit.
[Change one call in an imported app](#select-calls) or try a live preset.

```python
from meltygui import columns, os_window, save, style
from meltygui.rust import draw_any


@save(to_code=True)
class Dusk:
    radius = 3
    font_size = 2.0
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

Drag `radius` through zero. Increase `font_size` until labels clip, then
move the divider. Add `outline = 1.0` to `Dusk` and run again. Both panes
pick it up. `@save(to_code=True)` writes preset edits at checkpoint or exit.

## Choose a scope

| Scope | Applies to |
| --- | --- |
| `@style(...)` above `@gui` or `@os_window` | Every use of that definition. An `inside` table starts inside the view. |
| `with style(...):` | Drawing and calls inside the block, including `os_window=True` |
| [`style(inside={selector: style(...)})`](#select-calls) | Matching calls, one winner per property |
| `look.push()` and `look.pop()` | Same as a block. Pop in reverse order in `finally`. |

The caller’s style applies first. A decorated view can set
`radius=lambda: 4` inside `style(radius=10)`. Omitted properties,
including [effects](#effects), carry through. `style(Dusk)` uses Python
attribute lookup, so subclasses can override individual fields.

```python
from meltygui import effects


class Prism(Dusk):
    radius = 55
    effect = effects.glass


def preview():
    with style(Prism):
        draw_any(Camera.settings)
```

`Prism.radius` replaces the inherited offset and adds 55 to the written
radius. `lambda: 55` fixes it at 55. `style(Prism, radius=0)` overrides
both classes. Delete `Prism.radius` to follow `Dusk` again.

`draw_any(Prism)` also shows inherited fields. Editing one creates an
override. To persist it with `@save`, declare it in the subclass. Edit
`Dusk` for all presets still inheriting it. Assignments referring to an
external function or type open as expressions. Use `style_editor(Prism)`
for direct attribute editing or [Source](NATIVE_EDITOR.md#what-gets-written)
for code.

Editing a list of stops in place takes effect next frame. Reassign
mappings. Outside the UI, reassign the list to [wake its readers](#when-a-live-edit-appears)
on CPython 3.12+.

## Write relative rules

A number adds once. A callable returns the result. A list sets successive
stops. For three nested corners written as 8, 6 and 4 px, try these rules.

```python
style(radius=2)                                          # 10, 8, 6
style(radius=lambda: 2)                                  #  2, 2, 2
style(radius=lambda parent, delta: parent + delta + 2)    # 10, 10, 10
style(radius=[4, 2, 0])                                  # 12, 8, 4
```

`parent` is the surface beneath this one **after** the layer acts.
`delta` is the child minus its parent **before** that layer. One rule
like `background=lambda parent, delta: parent + delta * 0.5` halves
every nested contrast in scope. [Work through two layers](#what-one-layer-keeps).

Use comparisons to change individual components.

```python
style(decoration=lambda parent, delta: min(0.2, parent + delta))
style(radius=lambda parent, delta: max(0, parent + delta))
style(background=lambda parent, delta: parent if delta < 0 else parent + delta)
```

Ordering comparisons (`<`, `<=`, `>`, `>=`, `min`, `max`) on a whole
value rerun the rule with floats per RGB channel, corner or margin side.
RGB preserves alpha. Each stop decides independently. Keep rules pure
because the code before the comparison runs more than once.

For one decision across a color compare `parent.r`. Indexing,
`.clip(high=0.2)`, equality and explicit RGBA returns work on whole values.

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

Interpolation keeps signs. Drawing floors radii and outline widths at
zero and bounds alpha to 0–1. Font lookup uses 4–96 points and weights
100–900. Several weights can share the nearest face.

Use a float in an editable preset so the control drags through fractions.
`style(font_size=0.125)` adds an eighth of a point and
`style(font_size=lambda: 18.375)` sets an exact size. Layout and wrapping
use fractional advances immediately. On a 3× horizontal atlas the renderer
places each letter on a third of a physical pixel and aligns lines to pixel
rows. During a drag, a font within one physical pixel of the requested
height keeps its native bitmap. Larger jumps use a scaled grayscale
preview. The exact size bakes in the background after a pause.

In [Style Studio](../tools/style_studio.py) open **Studio** or **Dusk**
then **background**. In `tone`, +1 stop doubles light and −1 halves
it. Saturation scales distance from neutral at equal luminance (−1
grayscale, +1 twice as far). Both preserve alpha and the original swatch.

### Font color

```python
style(font_color=(0.5, 0.5, 0.5))                # 0.5 above each background
style(font_color=-0.4)                           # 0.4 below it
style(font_color=lambda: (0.9, 0.7, 0.2))        # one color everywhere
style(font_color=lambda parent, delta: parent + delta * 0.8)
```

Text at 0.6 on a 0.2 button has `delta = 0.4`. If hover lifts the
background to 0.6, `parent + delta` gives 1.0. Remove hover to restore
both. Omitting `font_color` or returning `None` keeps this difference.
A constant fixes text for one layer. Later layers can still move it
with the fill. Lists step with nested fills.

Use the same extended Rec. 2020 channels as `background`. Gray and RGB
preserve opacity. A fourth component offsets it. Rules can return RGBA.
The opaque fill or tint is measured before effects. Dynamic contrast
can still adjust the display. In Style Studio edit **Dusk** → **font_color**.
Delete the assignment to inherit again.

## Decoration

```python
with style(decoration=lambda: (0.82, 0.48, 0.58)):
    left, right = columns(2)
    with left:
        draw_any(settings)
    with right:
        draw_tiles(tiles)
```

Disclosure triangles, row dividers and tile grips turn pink. For the
column fills wrap `columns(2)` in `with style(background=lambda: (0.12, 0.18, 0.24)):`.

Marks include open strokes, filled triangles, translucent fills and
rectangles under 4 px on either axis. Numbers and tuples offset the
mark. RGB preserves opacity changes on hover. RGBA can change opacity.
`parent + delta` preserves the mark’s relationship to its fill. Lists
follow fill depth. Closed outlines keep their color difference from the
fill. `outline` sets rectangular border width. Text and glyphs use
`font_color`. [Follow one HDR color](HDR_PORTABILITY.md).

## Levels and margins

Siblings share a stop. The last repeats. Background and radius step
with opaque fills, outlines with outlines, text with font scopes and
nested fills. A hosted font can keep its own offset.

A flush outer edge starts at zero. Siblings split existing spacing.

```text
                     left item    facing sides    right item
written       edge 0    [ A ]       2 + 2 = 4        [ B ]
margin=4      edge 4    [ A ]       6 + 6 = 12       [ B ]
lambda: 4     edge 4    [ A ]       4 + 4 = 8        [ B ]
```

Try −1, −2, −4, then zero. The gap shrinks to 2 px, closes, overlaps by
4 px and returns to 4 px. In the overlap the later sibling takes the
[press](../tests/test_style_flow_intervals.py). A filling field drawn
before its button keeps the space it took. A margin can move it past
the clip. [Call order](GUI_VIEW_GUIDE.md#controls-on-one-line) still matters.

- **Groups.** Wrapping one item in a view, ImGui group or `push_id`/`pop_id`
  keeps its outer margin. Add a sibling inside and `margin=[4, 1]` adds
  4 around the group and 1 to each inner share. A tuple gives left,
  top, right, bottom. A wrapped parent includes trailing space.
- **Collections.** `draw_any` and `draw_collection` start a scope per open
  branch. `[5, (6, 0, 0, 0)]` starts 5 px in and adds 6 on the left per
  level. Append `0` to stop after one inset. Rows keep first-level vertical
  spacing for scrolling. `draw_any_nested` still works.
- **Placement.** With `margin=10` a 100 × 40 view at `left=20, top=20`
  starts at (30, 30). Its overlay at (0, 0) shares that origin. Adding
  `margin=3` inside moves the overlay to (33, 33). The hit area follows.
  `initial` and later edits stay local. Add 1 to `state.left` to move
  1 px. Read [`here`](GUI_VIEW_GUIDE.md#follow-another-view) for the placed box.
- **Custom drawing.** Draw from the layout position. Margins leave raw
  coordinates alone. `margin=lambda kind: 4 if kind == "box" else None`
  selects boxes. Kinds are `view`, `box`, `rect` and `line`. A zero stop
  participates. `None` skips. Rules can also ask for `depth`.

### What one layer keeps

Layer A lifts a parent and keeps the gap. Layer B holds that parent
fixed and doubles the incoming `delta` for the child. Removing B restores column A.

| Parent → child | Written | A only | A then B | Remove A, keep B |
| --- | --- | --- | --- | --- |
| Fill → inset | 0.20 → 0.25 | 0.30 → 0.35 | 0.30 → 0.40 | 0.20 → 0.30 |
| Heading → caption (pt) | 24 → 16 | 26 → 18 | 26 → 10 | 24 → 8 |

Local ImGui spacing sets a new gap. Cursor jumps, explicit spacers and
earlier centering math can escape [layout measurement](GUI_PROTOTYPE.md#relative-layout).
A wider label can push a pane through [shared edges](WINDOW_COLLISION_COLUMNS.md#connected-edges)
when its minimum reflects the label. Touching edges alone carry nothing.
Editing a shared minimum is a separate choice.

## Select calls

Save this as `preview.py` at the repository root. Run
`.venv/bin/python preview.py`. [To-do](../examples/gui_todo.py) opens with
brighter text fields. `embedded_imports()` keeps its saved tasks untouched.

```python
from meltygui import embedded_imports, os_window, style
from meltygui.rust import draw_str

with embedded_imports():
    from examples.gui_todo import Todo, task, todo

look = {draw_str: style(background=0.25)}


@os_window
def preview():
    with style(inside=look):
        todo()
```

Change the key to `(task, draw_str)` and rerun. Only the task titles
stay bright. The Add field returns to normal. Try `look = {}` to remove
the rule.

### Replace a renderer

Replace the `look = …` line with this. Toggle the first task under **All**.
Checking it turns the dropdown into rounded tabs. Pick **Done**, then
uncheck the task. The dropdown returns with **Done** still selected.

```python
from meltygui.rust import draw_dropdown, draw_tabs


def filters(value, *, choices, **kwargs):
    return draw_tabs(value, options=choices, **kwargs)


done = style(view=filters, font_size=2, radius=8)


def look(parent):
    first = next(iter(Todo.items.values()), None)
    return parent | {draw_dropdown: done} if first and first["done"] else parent
```

`filters` adapts `choices=` to `options=` and returns the same pair.
Drop `view=filters` to change just the look. Swapping two `@gui` views
preserves the original identity, compatible state and desktop window.
Further selectors see the replacement. If it calls the original, clear
the swap around that call to avoid recursion.

A selector can turn a whole branch into one editor. Given a dictionary of
`Camera` objects, each with two `Point` fields, try either rule.

```python
with style(inside={Point: style(view=pad)}):
    draw_any(cameras, expand=3)

with style(inside={(Camera, "position"): style(view=pad)}):
    draw_any(cameras, expand=3)
```

The first shows both points as pads. The second leaves the target as
coordinates. A pad can use `@gui(height=128)` or `@gui(height=None)` to
wrap its drawing. Return `(changed, point)` for the [usual writeback](GUI_VIEW_GUIDE.md#how-draw_any-picks-an-editor).
Remove the rule to see the edited coordinates with their previous folds.

### Which calls match?

`style(inside={(draw_tabs, draw_tab): style(radius=4)})` adds 4 px to tabs
inside a strip. Import both from `meltygui.rust`. [Trace one tab](GUI_PROTOTYPE.md#follow-a-style-rule).

- Paths run outermost first and can skip calls. The last step is the target.
  Match a view, Python function, type (including subclasses), nonempty
  string or `Shaped` pattern such as `Shaped(tuple, (3,), float)`.
  `object` matches even a view called without a value.
- `name=` wins over a string `key=`. Collections supply actual path keys,
  including literal slashes. Replacing a leaf preserves its row and label.
  Branches match before flattening, including keys of closed branches.
- For each property prefer a final name, longer path, more specific
  match, then later row. Shape beats exact type. View and exact type tie.
- A literal table replaces outer rows. `{}` clears them, retaining changes
  already applied. A function receives the read-only outer mapping.
  `parent | {...}` extends it. Unchanged rows keep their progress through
  a path. New ones start here. [When it updates](#when-a-live-edit-appears).

## Effects

In [Style Studio](../tools/style_studio.py) choose a sample and look on
the right. Shift-click another look to layer it. Toggle **Background**.
On the left expand **Glass** → **effect** and drag **blur**. The preview
updates immediately. `@save(to_code=True)` writes to `tools/style_studio.py`
at checkpoint or exit.

Use [built-ins](../meltygui/effects.py) directly or override keywords.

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

Effects cover opaque rectangular fills and view tints. Replace an
inherited effect or clear it locally with `effect=[]`. Interior stages
run in order. A stage with `reach=` draws underneath. Clips still apply.

Floating views, popups and their children can sample lower windows and
pixels beyond their edges. Try dragging Frost over Prism in [Glass](../tools/glass.py).
**HDR loupe** stripes mark pixels above reference white. Without automatic
caching each view sees only its own earlier pixels. A separate native
window can’t sample other windows or the desktop.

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
