# Relative styles

Apply a look around a call. Keep its controls outside the scope so you
can always edit the result. This example writes preset edits into its own
Python file. Try it in a scratch script.

```python
from meltygui import Source, columns, os_window, save, style
from meltygui.rust import draw_any


@save(to_code=True)
class Dusk:
    radius = 3
    font_size = 2
    background = (0.04, 0.08, 0.16)


dusk = Source(Dusk)


@save
class Camera:
    settings = {"Exposure": 0.5, "Aperture": 2.8, "Tracking": True}


@os_window
def studio():
    with columns(("look", "preview")) as panes:
        with panes.cell("look"):
            draw_any(dusk)
        with panes.cell("preview"), style(Dusk):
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
`style(radius=10)`. Put `@style` above `@gui`. Each ordinary property
continues down the hierarchy until changed. Effects have
[local scope](#effects).

`style(Dusk)` reads supported class fields, including inherited ones.
Explicit keywords win. Reassign a list or mapping when changing it.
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

| Property | Meaning in this engine |
| --- | --- |
| `background` | Adjust opaque fills. A grey or RGB offset preserves alpha. Rules use extended Rec. 2020 channels with an sRGB transfer curve. Keep the [HDR range](HDR_PORTABILITY.md). |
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

In [Style Studio](../examples/style_studio.py), open **fill** on Base or
Overlay. Both adjustments start at zero. **brightness** is in stops
(+1 doubles the light, −1 halves it). **saturation** scales the distance
from neutral gray at the same luminance (−1 is grayscale, +1 doubles it).
The adjustments preserve alpha and the original background swatch.
Offset adjusts each fill once. Relative builds on its adjusted parent.

## Levels and margins

Sibling fills use the same stop. The last stop repeats. Each property
advances on its own participants. Background and radius follow opaque
fills. Outlines need an outline. Text follows font scopes and nested fills.
A font pushed by a hosted app can retain its own offset.

Margins can also follow widgets and inferred groups. Use
`style(hierarchy=True)` to inspect them. Coincident sides can share a
stop. A group inferred from text alone need not have a background to tint.
A four-number **list** is four stops. A four-number **tuple** is four sides.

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

In [Style Studio](../examples/style_studio.py), choose Glass, Frost,
Prism, Blur or Shadow from the same preset tabs as Dusk and Layered.
Open **glass** on Base or Overlay to switch it on and tune the lens.
**effects** holds shadow, backdrop blur, gloss and rim. Shadow blur
softens the shadow alone. A zero reach fits the shadow automatically.

**Gallery** is a preview alongside Cards, Form, Tree and Entry Points.
Its swatches edit the selected layer. Drag the sample over the pattern,
try **Solo** or reorder the effects with **First** and **Last**.
Shadow always draws underneath. **Bypass** shows the unstyled view.

Parameter edits update the preset in `.essential/style-studio/style_presets.py`.
Use **Shaders** to edit Studio’s copy of the GLSL in `effects.py`, then
press **Run edits**. The values in each preset override shader defaults.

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
works for an effect inside a child view. Try dragging one [glass window](../examples/glass_windows.py)
over the other, or move the pointer around the [HDR loupe](../examples/glass_loupe.py).
With automatic caching off, each view sees only its own earlier pixels.
An `os_window=True` surface cannot sample the desktop or other native windows.

Effects apply to opaque rectangular fills and view tints in the block
and directly called views. Match descendants explicitly. `effect=[]`
clears effects. Interior stages in a list run in order. An effect declared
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

## Links

**Experiment in the `links-style-fable` worktree.** `link=` joins the places
on screen that show one thing, or compares two views. Run
`.venv/bin/python examples/links_style.py`. The ribbons are placed in every
frame from where each view is at that moment. No view body runs for them.

```python
from meltygui import Source, columns, links, os_window, style
from meltygui.rust import draw_editor

old, new = Source("before.py"), Source("after.py")


@os_window
def review():
    with style(link=links.diff):
        with columns(("before", "after")) as panes:
            with panes.cell("before"):
                draw_editor(old)
            with panes.cell("after"):
                draw_editor(new)
```

| Value | What is joined |
| --- | --- |
| no `link` anywhere | A part under the pointer, or at the caret, to the other places that show that part. `draw_editor(source)` beside `draw_any(source)` needs nothing. |
| `links.same` or `True` | The same. A view that tells nothing of its parts is also joined whole to the other views of its value. |
| `links.same(show="always")` | Every part in sight. |
| `links.diff` | Views of different things of one kind, pairwise from left to right. Texts are compared by line and keyed values by key. |
| `links.none` or `False` | Nothing drawn in this scope, as an end or a start. |

`link` follows the [scope rules](#choose-a-scope) of every property: a
block, a decorator, a row of `inside` and a class read by `style(Look)`,
where it can be a word (`"same"`, `"always"`, `"diff"`, `"none"`).
`color=` gives a variant its own ribbon colour. `group=` tells two
comparisons in one body apart.

**What counts as the same thing.** An object and the keys that lead to a
part of it, never an equal value. Two fields holding `12` are two things.

- A row of `draw_any(source)` is the literal at its key path in the text.
- A dict, list or dataclass is itself. Its rows are its keys.
- A number has no identity, so the call says what it is.
  `draw_int(input_value["height"])` in a view shows the item `height` of
  that view's value. `draw_float(Knobs.gain)` shows the field of the class,
  and its literal once a `Source(Knobs)` exists. Only a first argument
  written with literal keys on the view's own value or a global is read.
  A local alias or a computed key gives nothing.

A closed branch or a fold stands in for what it hides. An end that is
scrolled away leaves the view through an arrow at that edge.

**Without code.** A middle click on a part follows its link: an end that
is out of sight is unfolded, opened and scrolled to. With every end in
sight the link is pinned, and the next click lets it go. A middle drag
from one view to another joins the two: the same thing part by part, two
things of a kind compared. The same drag parts them. Pins and joins are
kept with the session.

**A view of your own** that paints the parts of its value itself tells
where they are in its body, as the editor and `draw_collection` do. See
`meters` in [the example](../examples/links_style.py).

```python
cache.links.put(cache.current, links.Places(value, where=where, at=at))
```

`where(path)` answers `(x0, y0, x1, y1, exact)` in the view's own
coordinates as it is drawn now, and `at(x, y)` the path at a point.

**Limits.** Ribbons stay inside one desktop window. A place under a
floating window gets none. A comparison of more than 6000 changed lines
is one block. Three or more compared views are joined pairwise.

## When a live edit appears

| What changed | When the runtime sees it |
| --- | --- |
| A value read by an ordinary colour, margin or font rule | When the rule comes into force again, for example on a block push or view run. An unrelated global write does not schedule that run. |
| A block's `inside` rule | An active block's table is checked as frames arrive. A changed answer schedules the owning body. A decorator's table rule is checked as its view begins. |
| An effect parameter | The surface checks live values on frames. A changed value can replay the graphics without running the view body. A changed `reach` reruns the view to rebuild geometry. |
| Pointer or clock | Linked shaders that use `mouse` react to pointer changes. An active `time` keeps animating. A comment containing the word “time” has no effect. |

Checks on incoming frames cannot wake an idle app by themselves.
Use ordinary edit returns and [wake readers](GUI_PROTOTYPE.md#results-from-other-threads)
for outside changes. A class assignment can wake its users on CPython
3.12 and later. On 3.11 the next frame picks it up.
