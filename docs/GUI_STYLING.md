# Styling MeltyGUI views

**Guide for app authors | 15 December 2026**

This page describes the current interface. Start with an ordinary view.
Apply a style from its caller to change how that view and its contents
look. The [design direction](GUI_STYLING_REVIEW.md#design-direction)
explains why.
The [evidence review](GUI_STYLING_EVIDENCE.md) lists known limits.

**Prefer a [style class](#use-a-class-as-a-live-style) for a look you want to edit.** Give `style_editor` and `style` the same class. One edit reaches every use.

Start with the smallest change that expresses your intent. Use a property to change a look, `inside` to pick calls, `view` to replace a renderer, and `effect` to change how a fill is painted. A view can keep drawing and editing its value the same way under all four.

This guide covers the Rust `@gui` runtime. See [setup](DEVELOPMENT.md#setup) and the [view guide](GUI_VIEW_GUIDE.md) for the host and input model. Effects require the matching native renderer and a `meltygui-imgui` build with `STYLE_EFFECT`. Each numbered example is a complete file. Save them separately and run each with the project's Python, for example `.venv/bin/python camera.py`.

| I want to… | Start with |
| --- | --- |
| Restyle a view I already use | [The camera inspector](#1-style-an-editable-dictionary) |
| Understand which row wins | [Overlapping selectors](#resolve-overlapping-selectors) |
| Find out why two properties affect different elements | [Style levels today](#style-levels-today) |
| See which edges move together | [Inspect an edge derivative](#inspect-an-edge-derivative) |
| Understand a rate, replay or failed placement | [Automatic differentiation for layout](GUI_LAYOUT_AD.md) |
| Understand coupled margins and fixed columns | [Anchoring and shared space](#anchoring-and-shared-space) |
| Substitute a renderer in one place | [The counter](#2-swap-a-view-while-keeping-its-state) |
| Write a shader or sample the backdrop | [Two lenses](#3-paint-two-overlapping-glass-lenses) |
| Understand a stale value or unexpected redraw | [Live edits](#when-a-live-edit-appears) |

## 1. Style an editable dictionary

Save as `camera.py`. Drag **Aperture**, toggle **Tracking**, then collapse and reopen **Camera**. Notice which text gets heavier, which numbers use a different face, and which corners change.

```python
from meltygui import gui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_collection


@save
class Shot:
    data = {
        'Scene': 'Blue hour',
        'Camera': {
            'Aperture': 2.8,
            'Focus': {'Tracking': True, 'Distance': 4.25}
        },
        'Grade': {'Exposure': 0.65}
    }


CAMERA = style(inside={
    draw_collection: style(radius=lambda: 10.0, outline=lambda: 0),
    'Scene': style(weight=300),
    ('Camera', float): style(font='JetBrains Mono', weight=300),
    draw_bool: style(radius=lambda: 12.0)
})


@style(background=lambda parent, delta: (parent + delta + 0.035).clip(0.0, 1.0))
@gui
def inspector(input_value: dict):
    return draw_any(input_value, name='shot', expand=3)


@os_window(name='Camera', width=460, height=310)
def app():
    with CAMERA:
        inspector(Shot.data)
```

`@save` keeps the edits in `Shot.pkl` beside the script. The caller owns the data. The inspector passes through the real `(changed, value)` result, including edits made several levels down. To compare with the default, remove the `with CAMERA` block and the `@style` decorator, keeping the call to `inspector`.

### Follow a call from the dictionary to the screen

**Calls.** `draw_any` chooses a default view for its value. For this dictionary it calls `draw_collection`. That view paints the branch boxes and keys and calls a separate editor for each leaf. A style on `'Scene'` reaches the value “Blue hour”. The key label “Scene” is text the collection draws itself.

**Shapes.** Several boxes can be drawn by one view. A colour or radius rule can see the fill beneath a box. An `inside` selector sees calls and the collection keys leading to those calls. For example, `('Camera', float)` reaches both Aperture and Distance, even with Focus in between. It leaves Exposure alone.

| If you want to change… | Target |
| --- | --- |
| The dictionary's boxes, including branch boxes | `draw_collection` |
| Every boolean editor | `draw_bool` |
| A value under the key Distance | `'Distance'` |
| Floats inside a particular branch | `('Camera', float)` |
| Only one branch's container or renderer | Give that branch a real view call in the composing view. A flattened branch has no call to replace. |

### Choose a scope

| Form | Where it applies |
| --- | --- |
| `@style(...)` above `@gui` or `@os_window` | Every use of that definition. An `inside` table starts inside the decorated view. |
| `with style(...):` | Drawing and view calls in the block. Put the block around the call you want to select. |
| `style(inside={selector: style(...)})` | Calls that match while this table is in force. Each property has its own winner. |
| `look.push()` and `look.pop()` | The same scope when a block is awkward. Pop in reverse order, using `try/finally`. |

Ordinary rules such as `background` and `radius` continue inside child views until overridden, one property at a time. A new radius can coexist with an outer colour rule. **`effect` is local.** A block gives an effect to the fills it draws and the views it calls directly. Those views' own children need their own match. For example, to give every view under a block a dimming effect, use `style(inside={object: style(effect='return color * 0.8;')})`. That selector does not intercept individual draw-list primitives.

### Use a class as a live style

```python
from meltygui import os_window, style
from meltygui.rust import draw_button, style_editor


class EntryStyle:
    radius = 6
    font_size = 2
    margin = (4, 2, 4, 2)


@os_window(name="Style preview")
def preview():
    style_editor(EntryStyle)
    with style(EntryStyle):
        draw_button("Preview", width=180, height=48)
```

Drag a number in the editor. The editor writes the class attribute directly.
Keep the controls outside the block to hold their own appearance steady.
Use plain fields for values you want to drag. Define computed rules in code,
for example `margin = lambda: (0, 0, 0, 0)`. A rule on a class receives the
named style inputs it requests, with no instance or implicit `self`.

`with style(EntryStyle):`, a stored `raised = style(EntryStyle)` and
`@style(EntryStyle)` use the same class attributes.
The class can inherit values and supply rules, effects or an `inside` table.
Only style keywords are read. Explicit keywords win, including zero and
`None` (`style(EntryStyle, margin=None)` leaves margin to the surrounding style).
Reassign a list or mapping to signal an edit. Changing its contents in place
doesn't change the class attribute. CPython 3.12 and later can wake an idle
window on assignment. On 3.11, changes are picked up on the next frame.
Use `@save(to_code=True)` to keep literal edits in the class's source.

### Write relative rules

A rule requests inputs by parameter name. Use `lambda parent, delta: ...` when you need both or `lambda: ...` for a constant. For a fill, `parent` is the styled value beneath it and `delta` is the difference between the two original values. A child written at 0.25 on a parent written at 0.20 has a delta of 0.05. If the parent becomes 0.30, `parent + delta` gives 0.35. Adding another 0.03 at each level compounds as the nesting deepens.

| Property | Example | Details |
| --- | --- | --- |
| `background` | `background=(-0.1, 0, 0.1, -0.2)` | Add to RGBA. Grey and RGB leave alpha unchanged. |
| `radius` | `radius=2`, `radius=(-2, -2, 0, 0)` | Adjust all corners or each clockwise from top left. |
| `outline` | `outline=-0.5` | Thin existing rectangular outlines. Use `outline=lambda: 0` to hide them. |
| `margin` | `margin=(6, -2, 0, -2)` | Add to the left, top, right and bottom spacing. The unstyled margin is zero. |
| `font_size`, `weight`, `font` | `font_size=-2, weight=100, font='DejaVu Sans'` | Shift points and weight. A family name selects a face. |
| `level` | `level=-1` | Move one stop back from the surrounding place. Use `level=lambda: 0` to return to the first stop. |

A number is a signed offset. It applies once in its scope. A nested style adds
another offset. Zero leaves the original value alone. Rules give results directly.

```python
# Written corners of 8, 6 and 4 pixels
style(radius=2)                                           # 10, 8, 6
style(radius=lambda: 2)                                   # 2, 2, 2
style(radius=lambda parent, delta: parent + delta + 2)     # 10, 10, 10
style(radius=[4, 2, 0])                                   # 12, 8, 4

with style(font_size=4):
    draw_header()
    with style(font_size=-2):
        draw_body()                                       # 2 points larger than written
```

Each numeric stop offsets the original at that level. A list can mix offsets and
rules. Signed results survive interpolation and inheritance. At drawing time,
negative radii and outline widths use zero, alpha stays in 0 to 1 and font
lookup uses 4 to 96 points and weights 100 to 900. A view’s raster tint stays sharp.

### Style levels today

A stop is one entry in a style list. Each property advances through its own
eligible elements. A conversation card in Entry Points illustrates why the
hierarchy overlay alone cannot predict every property.

| Property | What advances today |
| --- | --- |
| Background and radius | An authored opaque fill, including a view tint where applicable. An inferred paragraph alone supplies no fill. |
| Outline | An outlined fill. A missing outline consumes no stop. |
| Margin | Views, widgets and qualifying containers, including inferred groups. Coincident sides share a stop. |
| Text | The font context of the view or block and nested opaque fills. A pushed font can keep a written offset. |

For example, the disc and wedges in a usage pie can follow the same metadata
line. Moving the line can move the whole pie without giving each wedge a
separate margin. Giving a text-only group a new background is still planned.

**Background and radius.** Each original opaque fill advances one stop. Siblings share a stop. The last entry repeats.
Use `level=lambda parent: parent + 0.5` on the same style to blend adjacent answers halfway.
For backgrounds, `parent` is the resolved RGBA before compositing. `delta` compares the original colours.
Read components as `parent.r`, `parent.g`, `parent.b`, `parent.a` or unpack them.
A number or RGB operand preserves alpha. Use `parent * (1, 1, 1, 0.8)` to fade.
Changing opacity leaves the hierarchy intact, even at zero.

**Margins and outlines.** Both use the same list and `level` syntax. Each list starts where its property takes effect.

```python
with style(margin=[8, (6, 4, 6, 4), lambda parent: parent / 2],
           outline=[2, 1, 0], level=lambda parent: parent + 0.5):
    draw_any(settings)
```

Negative margins tighten spacing. Between two rows the first item's bottom
margin and the next item's top margin both count. With a 4 px gap,
`margin=-1` leaves 2 px, `margin=-2` closes it and `margin=-4` overlaps by
4 px. For horizontal spacing, `same_line()` uses the right and left margins.

```python
with style(margin=(0, -2, 0, -2)):
    imgui.button('First')
    imgui.button('Second')
```

Painted containers can expand into space beside them. Their contents move
with them. The surrounding viewport still clips drawing and input.

A four-number **list** gives four successive uniform margins. Use a **tuple**
for four sides. A margin rule sees the surrounding margin adjustment as
`parent` and four zeros as `delta`. It cannot read the authored whitespace
between two items. In a supported stack, subtract 8 px from the preceding
bottom margin or 4 px from each facing side to close a known 8 px gap.

**Zero adds no space.** Applied alone, `margin=0` should preserve the
8 px gap. A rule returning zero takes a level. Returning `None` skips it.
There are [known neutral-margin bugs](GUI_STYLING_EVIDENCE.md#neutral-margins),
including a button that captures the wrapping width of a following paragraph.
For an unstyled baseline, omit the style entirely.

Nested style blocks resolve each property separately. Two numeric offsets can
add. An inner list or rule can replace an outer one. In a three-card test,
two nested lists with bottom offsets of −8 and +5 left a 13 px gap where
the author wrote 8 px. One −3 offset gave 5 px. The proposed
[ordered layers](GUI_STYLING_REVIEW.md#relative-values-across-layers) would recompute
each child’s `delta` from the preceding layer’s results. Returning
`parent + delta` would preserve that difference as the parent changes.

The visual hierarchy prototype also applies margins to draw-list cards with text or
images, and to groups inferred from repeated rows, columns and whitespace. These
use `kind='box'`. A group and its parent share a side when their original edges
on that side coincide within one pixel. They receive the margin once. Each side
counts distinct boundaries independently. For instance, three successively
indented boxes flush on the right can take three left stops and one right stop.

Circles, polygons, curves and finished paths can sit alongside an image or text
in a group. Contiguous vector pieces in the same scope and on the same background
share one placement when their bounds touch or overlap. A disc and its sectors can
therefore follow a line of text without each sector taking another margin.
The offline runner accepts `graphic` for the bounds of one such drawing.
In a stack of painted rows, top and bottom margins move later rows. Side by side,
left and right margins move later groups. An outer edge shared with the containing
row stays attached to it. A child window reserves vertical spacing for wide
invisible buttons at the line start, even when their contents are scrolled out.
Fills alone keep their existing rectangle rules. Highlights follow their controls.
Try `style(margin=[0, 3, 2, 0])` on a view drawing rows of cards. The leading zero leaves the view itself alone. The next two stops
adjust the rows and the cards where the grouping finds both. See
`~/Desktop/cleanslate/style_hierarchy_demo.py`. For an embedded application,
`~/Desktop/tile-view/entry_point_wrapped_minimal.py` exposes `EntryStyle`
next to Entry Points. Its live editor writes changes back to that class.

Use `style(hierarchy=True)` to see the painted groups, including at zero margin.
Cyan, amber, pink, green and violet mark increasing depth. Faint edges show the
original bounds wherever an inset changes them. The overlay adds no layout items.
Use `hierarchy=False` in a nested style to hide it there.
To measure grouping separately, pass `tools/visual_hierarchy.py` to the benchmark's
`evaluate.py` and `temporal.py`. The first update adds all items to an empty state.
A changed draw batch is regrouped as a unit. Where the gap is ambiguous, the previous
grouping of neighbours that moved together biases the decision. The native pass
tracks items by ImGui scope and submission order. The offline runner receives stable
IDs. Both use original geometry before insets.

For a selective margin, try `margin=lambda kind: 4.0 if kind == 'box' else None`.
The available kinds are `view` (including ImGui widgets), `box` (a containing
fill or inferred group), `rect` and `line`. A rule returning `None` skips
that element. Descendants try the same stop again. A fractional step skips
the element if either answer skips it. Zero consumes a stop.

The current margin API also accepts `depth`. The proposed
[local rules](GUI_STYLING_REVIEW.md#local-style-rules) leave this argument
out. Use a list to express successive levels without counting ancestors.

Colour rules use extended Rec. 2020 channels with an sRGB transfer curve. Shader calculations use **linear** colour. A 0.5 in one is not the same brightness as a 0.5 in the other.

### Resolve overlapping selectors

A selector can be a view function, a plain Python function, a type, a nonempty string or a `Shaped` pattern from `meltygui.rust`. For example, `Shaped(tuple, (3,), float)` selects three-element tuples of float kind. A tuple of selectors is a path, outermost first. The last step names the target. Steps can have other calls between them.

- A nonempty `name=` takes priority over a string `key=`. A collection supplies the actual keys of the path to a leaf. A literal slash in a key is just a slash.
- Type matching includes subclasses. `object` matches views generally, including those called without a value. A plain function participates when the table names the function itself.
- Resolve **each property separately**. First prefer a path ending in a name, then a longer path, then a more specific final match, then the later row. The current [matcher](../meltygui/core/styling/style_table.py) ranks a matching shape above an exact type, and a view ties an exact type at this step. Prefer unambiguous rows if those ties matter.

For example, add `'Distance': style(weight=lambda: 400)` to the camera table. Distance keeps the path's mono face but takes the name's weight. Aperture keeps both properties of the path.

A literal `inside={...}` **replaces** the surrounding table. `inside={}` clears its rows for that scope. To keep earlier rows, use `inside=lambda parent: parent | {'Distance': style(weight=lambda: 400)}`. The rule receives the surrounding table as a read-only mapping. Returning an existing row unchanged preserves how much of its path matched outside the block. A new row starts matching here. Clearing a table does not undo properties already applied to a surrounding view.

### Measured relative margins

Ordinary relative margins can use a retained view's own measurements.
Run `.venv/bin/python ../cleanslate/relative_layout.py` from MeltyGUI
with the local Python 3.12 builds of the renderer and ImGui binding.

```python
# The view, the panel around the rows, then the individual cards.
with style(margin=[0, 0, (0, 4, 0, 12)]):
    conversations(selected, rows=rows, name="cards", width=480)
```

The native resolver determines which visual edges take each stop. With
10 px of authored space between cards the example gets 26 px between them.
The first top and last bottom count where their edges are distinct from
the panel. Zero consumes a stop and a rule returning None skips it.

The renderer records an eligible body on its first drawing call, checks the
combined changes to paint, hit boxes and wrapping extent, and positions the
recorded geometry before the capture ends. Subsequent draws use the original
spacing helper, field or expression with those offsets. For example, a
40 px card followed by `imgui.dummy(100, 48)` can get 7 px more bottom
margin by reserving 55 px. Neither the card nor its data changes.
A new drawing path needs a fresh recording. This can happen on a subsequent
requested frame without running the body twice in one frame.

**Known limits.** The placement check covers recorded geometry. A local
draw-list clip can stay behind on first paint or reorder. A Boolean branch
change can reuse stale offsets even after invalidation. Compare the first
draw with a fresh recording and a warm redraw when testing a new layout.
See [reproductions](GUI_STYLING_REVIEW.md#failures-to-reproduce-first).

Try `~/Desktop/cleanslate/implicit_layout.py`. Each 40 px card sets the next
cursor position 48 px below its start. The panel separately sums 48 px per
item before drawing. The solver checks both advances together, so changing
the bottom margin also moves the panel bottom and the following view.

The retained plan can follow horizontal and vertical sequences of visual
peers, including columns with rows inside them. It uses a nonempty list or
tuple argument and ordinary source-backed drawing helpers. A range loop can use `rows[i]` to recover
an item from a single sequence argument. A bare integer index has no row
identity. A vertical stack receiving only side insets keeps native placement
from its first draw. A recording that cannot be applied directly requests
a follow-up frame.

ImGui children can also contain lists built inside a view or a
`gui_module` application. The host currently tracks explicit
`imgui.begin_child(...)` and `imgui.end_child()` calls. In a hosted app,
`with imgui.begin_child(...)` can cause a second close. The
[gauntlet](DEVELOPMENT.md#the-imgui-layout-gauntlet) works around this
during measurement. The following example shows the body of an open child.

```python
# Host
with style(margin=[0, (0, 3, 0, 4)]):
    guest(name="list")

# Inside a child window in the hosted app
for row in items:
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    clicked = imgui.invisible_button(row.id, width, 40)
    if imgui.is_item_visible():
        paint(row, x, y, width)
```

The scanner pairs a cursor read with an available-width invisible button
in a loop or a row helper. The example advances an extra 7 px per row.
The leading 3 px takes effect before reading the cursor, so hovering,
clicking, clipping and painting share coordinates. Clipped rows still
advance. If negative margins bring the next row inside the current
button, its top ends the current row's hover and click area. The button
still reports the original size to code that uses it to draw the row.
Separate child windows keep their own cursors and scroll ranges.

A sum or loop accumulation can size a panel painted before its rows.
A local derivative checks whether its bottom follows the total one for one.
Such a panel consumes a margin stop and grows with the rows inside it.
A fixed viewport keeps its size. A centering expression can use a sum of
row contributions or a row count times a stride. Data, event handling and
visibility checks run once in the application. The local plan observes new
allocations each time the view runs, including changes in order or animation.
Unsupported source, ambiguous measurements, tables and inline controls
retain native placement.

### What the solver and inspector share

The [layout relations](../meltygui/core/styling/layout_relations.py) use the
original recording. An element is addressed by its record index. The renderer
groups painted elements within each window. A card can paint its full height,
offer a shorter hit area and reserve extra space with a dummy. Those are
three different observations. None establishes a clip rectangle.

The solver and edge inspector match measurements to the objects that supplied
them. They can ask how a particular edge, width or gap responds to a change.
A measured zero means the value stayed fixed. A missing measurement or a lost
dependency means the response is unknown. A candidate needs a successful
replay at the requested size, even when its local derivative looks right.

For example, when two panels share a fixed width, the retained and hosted
paths first check that each allocation fits the remaining span. They then
apply the signed gaps. This order preserves intentional negative spacing.
An existing overflow gives no evidence for a new containment rule. Native
clip pushes are still outside the recording.

If the solver cannot verify a placement, native margins apply. In a view
with a fixed height and no scrolling, native layout keeps containers in
their original positions if a positive margin would push one past the
bottom. This can make a gap disappear when the view becomes shorter.

### Anchoring and shared space

Consider two flexible lists separated by a fixed-width Dock. Both lists
share the width left after taking out the Dock and the two gaps. If just
the gap before the Dock grows by 20 px, each list gives up 10 px. The
Dock moves 10 px to the right. Its width stays fixed, as do the outer
edges of the two lists.

| Edge | Change per pixel added to the first gap |
| --- | ---: |
| Chats left | 0 |
| Chats right | −0.5 |
| Dock left and right | +0.5 |
| Tasks left | +0.5 |
| Tasks right | 0 |

The fractions come from the drawing's width calculation. If Chats gets a
quarter of the flexible space it gives up 5 px in the same example. If
a minimum width binds, the remaining change has to fit in the other list.

When both gaps grow by 10 px the lists still lose 10 px each, but the
Dock stays centered. In a hosted app, a helper can compute the columns
from a supplied width and return a list of `(key, start, size)` tuples.
For a recognized partition the solver reserves the requested gaps and
uses the recorded calculation to redistribute the remaining span. The
host passes ordinary numbers to the application.

A wrapping panel can move both edges. With a centered panel, an extra
12 px of content moves the top up 6 px and the bottom down 6 px. A panel
pinned at the bottom instead moves its top up 12 px. The solver uses
measured edge responses when the shared sizing calculation is available.

Try `~/Desktop/meltygui/.venv/bin/python ~/Desktop/cleanslate/layout_axes.py`.
Change **Column gap** and **Row gap** together. Set **Left share** to
25% and narrow the window. The left column stops shrinking at 128 px and
the center column stays 88 px wide. The lists stay vertically centered.

```python
with style(margin=[0, 0, (0, 0, across, 0), (0, 0, 0, down)]):
    board(selected, lanes=lanes, share=50, name="board", width=708, height=336)
```

### Inspect an edge derivative

Run `~/Desktop/meltygui/.venv/bin/python ~/Desktop/cleanslate/layout_derivatives.py`.
Click the left edge of the centered **Review** box to select **Focus width**.
Hover the opposite edge. Increasing the width by one pixel would move the
left edge 0.5 px to the left and the right edge 0.5 px to the right. The
center stays put. The preview queries the recording without applying a resize.

Choose a measurement in **Input** or pick an edge to find a measurement
that moves it. Pick the same edge again to cycle through alternatives.
The gold handles mark the selection. Hover another edge to read its signed
rate for the same input. The rate is movement in pixels per unit of input
at the current layout. A heavier stroke means a larger absolute rate.

| Edge | Response to increasing the input |
| --- | --- |
| Teal | Right or down |
| Coral | Left or up |
| Slate | Zero at the current layout |
| Dashed violet | The recording cannot determine the response |

To inspect your own drawing, prepare the drawing function once and pass
its probe to `inspect_layout` in the same view. By default, middle-click
an edge and read the result in a floating window. Left clicks still reach
the drawing. Keep just the returned selection in view state.

```python
from meltygui import gui, inspect_layout
from meltygui.core.styling.layout_basis import prepare

plan = prepare(draw_panel, visual=True)

@gui
def preview(input_value: tuple, event=None, selection=(), draw_state=None):
    probe = plan(input_value)
    draw_state.selection = inspect_layout(probe, event, selection)
    return False, input_value
```

If a helper supplies both the panel measurement and an individual row's
size, the input menu can include a paired offset such as `height [b]`.
Selecting it adds one unit to both measurements of row **b** in the
derivative query. A shared field can also have its own entry that affects
every row. Rows without a short identifier use their paint order.

For a manually seeded `Recorder`, call
`inspect_layout(tape, event, selection, inputs=measurements)` after leaving
the recording context, where `measurements` maps seed names to current
values. Use `labels={record_index: "Title"}` to name a box. A dedicated
preview can use `primary=True` for left-click selection and reserve space
for the controls with `bar=(left, top, width)`.

### Trace a layout measurement experimentally

Run `.venv/bin/python examples/layout_derivatives.py` with the local experimental
ImGui binding. The example submits a half-open row once. One extra pixel of card
height moves the panel bottom and following cursor by half a pixel. Changing only
the reserved space moves the cursor alone. The card's paint can also grow alone.

Inside a drawing view, opt in around the calls of interest. Start with zero
margins. For a retained view, `style(hierarchy=True)` also gives recorded paint
the corresponding visual leaf ID when the hierarchy accepts it.

```python
from meltygui_imgui.layout import Recorder

with Recorder() as tape:
    h = tape.seed("height", 40)
    imgui.invisible_button("row", 120, h)
    imgui.dummy(120, 24)

row, following = tape.forward(height=1)
# row.values == (0, 0, 0, 1), following.values == (0, 1, 0, 1)
```

`tape.records` holds the submitted values. A call to `tape.forward` returns matching
`Record` objects with signed changes. Boxes are left, top, right, bottom. Cursor,
size and available-space reads give pairs. A leaf ID is local to its window and
paint batch. A query can combine several named directions. It never calls a view.
A rate predicts local movement. To check a specific edit, replay the
absolute seed values with `tape.at(...)`. The [joint height and reveal
example](GUI_LAYOUT_AD.md#a-rate-and-a-finite-edit) shows why these two
queries differ even when the same branch stays active.

- Reuse the same seeded value for a shared source. Two equal numbers from
  independent Python calls have no inferred link. Use `tape.unknown(value)` to
  mark an opaque source. Ordinary numbers are constants for this experiment.
- A component of `None` means unknown. `tape.losses` gives record offsets and
  reasons for detected losses. A cast or a tied Python ordering comparison can
  invalidate later observations in the affected direction. Native line heights
  use the directional maximum on a tie. Snapped sizes model whole-pixel steps.
- A numeric condition such as `if gap:` takes the original branch. A replay
  that crosses its guard loses later predictions. If a numeric global also
  reaches an untraced callback, the tracer can lose that direction at the
  read. Earlier independent observations remain usable. A child scrollbar
  change can invalidate available space from its first read in that child.
- Record a fresh submission when the submitted items, clipping, scroll range
  or text wrapping change. Rust declarations, cached children, complex
  widgets, table layout and arbitrary graphics are outside the prototype.
  Use explicit seeds where a measurement enters the body.

### Replay a collapse

The recorder keeps both sides of native line and group maxima and the
minimum-size clamp on a fill. Python arithmetic on seeds supports addition,
subtraction, multiplication, division and absolute value. Use
`tape.maximum(x, y)` and `tape.minimum(x, y)` to keep both choices in Python.
Ordinary comparisons, including those in built-in `max`, run only the chosen
path. A change in their recorded ordering makes later results unknown.
Re-record if an untraced input changes.

```python
with Recorder() as tape:
    with imgui.begin_group():
        imgui.dummy(60, tape.seed("a", 96))
        imgui.same_line()
        imgui.dummy(40, tape.seed("b", 40))
    imgui.dummy(120, 12)

point = tape.at(a=24)              # b stays at 40
group = point.records[2]           # predicted rectangle
down = point.forward(a=1)[3]       # following row stays put
```

`at` takes absolute seed values relative to the original submission. A seed
added to a tracked expression contributes its change from the recorded
value on top of changes to that expression. Replays never accumulate.
`forward` takes signed directions at that point. At a tie, growing either
sibling alone or both together grows the group once. Shrinking just one
leaves it still. Query the joint direction directly at such boundaries.

```python
points = [{"a": a} for a in (16, 40, 64)]
measures = {"height": ((2, 1), (2, 3)), "gap": ((2, 3), (3, 1))}
curves = tape.sweep(points, measures)
# {("height", "a"): (0, 1, 1), ("height", "b"): (1, 1, 0)}
```

Each measure is an ordered pair of (record index, component) endpoints.
Use `None` for a stationary reference. For example, `(None, (2, 3))` tracks
the absolute movement of record 2's bottom edge. The inspector uses this
alongside a span to distinguish translation from resizing when you pick an edge.
The sweep takes the end minus the start and only evaluates their dependencies.
The optional third argument maps direction names to seed weights, for example
`{"close": {"a": -1, "b": -1}}`. By default it queries +1 per seed.
A missing curve was zero at every sampled point. Unknown samples remain
`None`. A constant gap means motion was shared over these probes. It does
not establish a permanent constraint.

The sibling demo in `~/Desktop/cleanslate/layout_replay.py` compares a
recording to live ImGui geometry. Run it with this checkout's Python.
All queries are opt-in and leave placement and hit testing unchanged.

### Find independent layout inputs

Run `.venv/bin/python examples/layout_basis.py` with the experimental binding.
The Cleanslate replay demo uses the same analysis on its first submission.
In an active ImGui window, pass a plain source-backed drawing function.
Keep its body free of application writes. Tracing runs the body once.

```python
from meltygui.core.styling.layout_basis import trace

def pair(a, b):
    with imgui.begin_group():
        imgui.dummy(40, a)
        imgui.same_line()
        imgui.dummy(40, b)

probe = trace(pair, 96, 40)
height = {"height": ((2, 1), (2, 3))}
report = probe.explore({"a": (0, 160)}, height)
# report.steps[0].geometry contains a. The final step contains a and b.
```

The plan uses the Rust lexer behind `Source` to locate statements, reads and
call arguments in a drawing definition. It prepares private tracing and
placement functions from byte spans once per plan. The original functions,
their defaults and decorators stay intact. No Python AST walk runs on a
render or on a source change.

The prototype works backwards from recognized geometry arguments, through
local assignments and controlling conditions. It seeds numeric arguments,
named constants and field reads on the path taken. Use simple drawing
functions with ordinary arithmetic and two-argument numeric min/max.
Plain `trace` keeps inline literals fixed. Visual plans can apply an offset
to the expression using a literal. Simple for loops and generator sums replay
the items that were submitted. Nested definitions, collection
comprehensions and general Python control flow are outside this experiment.

Bounds describe the inputs allowed to move during exploration. Other
discovered inputs still get derivative columns. With no explicit measures
the analysis uses box sizes and relative offsets in submission order.
`probe.tape.at().boundaries()` returns signed operand differences and their
directional derivatives. A key identifies a maximum or a comparison guard in
this recording only. Pass a sequence of (record index, component) endpoints
to restrict the search to their dependencies.

The search tries points just past predicted switches along each bounded
input and the low and high configurations. It keeps up to 12 accepted
configurations by default. A changed Python guard goes in
`report.recapture`. Only a fresh submission can tell what that path draws.
This is a bounded search, so it can miss joint or nonlinear switches.

Each step reports cumulative independent columns for geometry alone and
with decision boundaries included. Rows with unknown or asymmetric
one-sided responses are counted separately and excluded from the linear
fit. QR folds new rows into a small triangular factor. SVD estimates rank
after column normalization, using a relative cutoff of 1e-8. Pivoted QR
selects source names, preferring more localized visual effects on ties.
The full set of inputs stays in `probe.inputs`. A missing column may be
unobserved or redundant over these probes. No live style is changed.

### Follow a measurement across functions

Run `.venv/bin/python examples/layout_calls.py`. The panel measures every
conversation before drawing the cards. Both paths call the same height
helper. Ordinary `trace` follows direct local calls and shares the underlying
height field. A prepared trace reuses the compiled code across submissions.

```python
from meltygui.core.styling.layout_basis import prepare

def key(scope):
    return (scope["task"] if "task" in scope else scope["row"])["id"]

draw = prepare(panel, per_item={tall: key})
probe = draw(rows)  # once inside the drawing view
next_layout = probe.tape.at(**{"tall['b']": 8}).records
```

The extra input is an additive offset at the return of `tall`, in its
units before zoom or clipping. The selector sees the calling function's
locals. Return the same key in each pass over the same item, or `None` to
skip a use. The original height source is still shared. Equal values alone
never identify items. Plain field reads use the owner and field within a
submission. Repeated labels get numeric suffixes local to that recording.

By default `prepare` follows direct, source-backed Python calls in the same
directory, including module attributes and methods on a bound receiver.
Pass `helpers=(...)` to name an explicit set instead. Listed per-item
helpers are always eligible. Other calls run normally and their internals
are not analyzed. Use plain functions without recursion or decorated
dispatch. Re-submit when rows, ordering, or untracked data change.
A plan checks the code identities of its helpers and refreshes a changed
call path. Keep a plan with its owning view and exclude it from saved state.
Querying a completed tape never patches application code or reruns a body.

For the live path, call `draw.place({tall: {"b": 8}}, rows)` instead of
recording. It applies an additive change to the keyed result at each
use, once per call, and returns the original function's result. Unmatched
items keep their values. An empty mapping calls the original function
directly. This path runs ordinary Python and ImGui without a recorder or
rank calculation. To adjust only a bottom margin, choose a spacing helper
that affects allocation and panel size while leaving the painted card alone.
See `~/Desktop/cleanslate/layout_calls.py` for this pattern.

### Infer a placement from a visual group

Run `.venv/bin/python examples/layout_inverse.py`. Prepare a plain drawing
function once, then record an unstyled layout inside an ImGui view. Use
`style(hierarchy=True)` for the retained paint identities. Choose a record
from `probe.tape.records`, such as a card's fill or a text leaf inside it.

```python
plan = prepare(panel, visual=True)
probe = plan(rows)  # unstyled submission
move = probe.solve(target_index, bottom=12)

# On the next requested draw, use the same rows and layout.
if move is not None:
    plan.place(move, rows)
else:
    panel(rows)
```

The solver asks the native visual hierarchy for the containing face.
Use `height` and `width` for size changes and `bottom` and `right` for
trailing space. All four are signed pixel changes. When one measurement
affects both dimensions, request both in the same call.

```python
move = probe.solve(target_index, width=12, height=4, bottom=3)
```

For example, if the drawing computes `height = base + width / 2`, adding
12 px to the width contributes 6 px to the height. To grow the height by
only 4 px the solver can reduce `base` by 2 px. With 3 px of extra bottom
margin the next row then moves down 7 px in a top-anchored stack.

The result lists row-local source offsets in `changes`. For example,
`{"Look.gap": 8}` means to add 8 at that row's reads, leaving the shared
field untouched. Pass the result itself to `place`. Its `records` hold
the predicted geometry. Unsupported components outside the checked edges
can be unknown. The recording includes one extra cursor observation at the end.

The experiment links scalar helper calls and numeric field reads through
shared item objects in arguments and loops. It can follow an item through
a dictionary wrapper. The native hierarchy groups original paint using
retained leaf identities when present and local record indices otherwise.
Groups of linked draw-list text can support spacing. Ordinary `imgui.text`
and `text_wrapped` can use styled metrics but currently record generic items
without the same visual links. A fixed background can stay still.
The solver tries shared measurements first. Visual plans also probe additive
offsets on geometric arguments, local updates and intermediate arithmetic.
The live margin path observes paint and concentrates adjustments on flow
and shared measurements. Equivalent responses need only one offset. The
solver checks signed edge responses, selects a small set of adjustments
using QR decomposition and replays the whole change to check the geometry. If verification fails, the solver
returns `None`. Re-record after changes to data, row order, dimensions, layout
code, or branches. Keep the probe and solution in transient view state
only while that geometry is current. The explicit selector API remains
available for ambiguous identities or unsupported layouts. The demo
`~/Desktop/cleanslate/layout_calls.py` records on initial display, width or
order changes, then uses the selected label to request a placement on
subsequent draws.

## 2. Swap a view while keeping its state

Save as `counter.py`. Press the counter twice, switch to Compact, press again and switch back. The count should read three. The state belongs to the original call's identity. Both renderers declare a field called `count`.

```python
from meltygui import gui, imgui, os_window, save, style


@save
class Options:
    compact = False


@gui(height=None)
def counter(input_value: str, count=0, draw_state=None):
    if imgui.button(input_value):
        draw_state.count = count + 1
    imgui.same_line()
    imgui.text(str(draw_state.count))


@gui(height=None)
def compact_counter(input_value: str, count=0, draw_state=None):
    if imgui.button('+'):
        draw_state.count = count + 1
    imgui.same_line()
    imgui.text(str(draw_state.count))


COMPACT = {counter: style(view=compact_counter)}
SWITCH = style(inside=lambda parent: parent | COMPACT if Options.compact else parent)


@os_window(name='Counter', width=320, height=180)
def app():
    _, Options.compact = imgui.checkbox('Compact', Options.compact)
    with SWITCH:
        counter('Shots', name='shots')
```

Use `view=` on a matching row. Keep the call's `name` or `key` stable, accept its arguments, and keep shared state fields compatible. A renderer editing the input must return the same kind of `(changed, value)` as its predecessor. This example changes only the counter's local state.

Once swapped, the replacement is the ancestor that later selector steps see. A replacement that calls the original can match the swap again. Supply a termination condition or narrow the inner table. This is particularly useful for recursive data.

A row can also name a plain Python function. References taken before the block still see the swap. A plain call forwards its positional and keyword arguments as written to the replacement. The replacement can be any compatible callable. A C function such as an ImGui binding cannot be the selector for a function swap. Plain functions have no retained view state to preserve.

## 3. Paint two overlapping glass lenses

Save as `lenses.py`. The coloured stripes give the lenses something to sample. Drag the slider and compare a stripe outside the lenses, under one, then under both.

```python
from meltygui import effect, imgui, os_window, save, style


@save
class Glass:
    zoom = 1.5


LENS = effect("""
    vec2 center = 0.5 * size;
    vec2 sampleAt = center + (p - center) / zoom;
    float rim = smoothstep(-8.0, 0.0, shape(p));
    vec4 back = behind(sampleAt - normal(p) * rim * 5.0);
    return back + vec4(vec3(0.3 * rim), 0.0);
""", zoom=1.5)

SHADOW = effect("""
    float d = shape(p - vec2(0.0, 4.0));
    float a = 0.4 * (1.0 - smoothstep(-3.0, 12.0, d));
    return vec4(0.0, 0.0, 0.0, a * smoothstep(-1.0, 0.0, shape(p)));
""", reach=18.0)

LOOK = style(effect=[SHADOW, LENS(zoom=lambda: Glass.zoom)])
STRIPES = ((0.12, 0.22, 0.36), (0.05, 0.65, 0.70), (1.0, 0.55, 0.19))


@os_window(name='Lenses', width=540, height=340)
def app(width=None, height=None):
    _, Glass.zoom = imgui.slider_float('Zoom', Glass.zoom, 1.0, 2.0)
    draw = imgui.get_window_draw_list()
    for i in range(int(width / 24) + 1):
        draw.add_rect_filled(i * 24, 44, (i + 1) * 24, height, STRIPES[i % 3])
    with LOOK:
        draw.add_rect_filled(45, 78, 351, 248, (0.5, 0.6, 0.7), 48)
        draw.add_rect_filled(172, 108, 466, 276, (0.5, 0.6, 0.7), 80)
```

**Two fills and a list do different jobs.** Each lens samples the pixels already painted in its pass. The second can magnify the first. Away from their rims, two 1.5× lenses give 2.25× where both sampling paths pass through glass. In this example a stripe is 24 pixels wide. At the default zoom, look for widths of about 36 pixels under one lens and 54 under both. At an edge the shape, sampling position and order all matter.

A list on **one** fill runs its interior effects in order, passing the previous result as `color`. Two stages that both ignore `color` and sample `behind` will read the same backdrop. Effects with `reach` draw underneath the fill first, wherever they appear in the list. In this example the shadow fades out at the inside edge so the glass does not keep magnifying a darkened interior.

### What a fragment can read

Write the body of a GLSL function returning a linear, premultiplied `vec4`. For an ordinary translucent colour, multiply its RGB by its alpha before returning it. Melty supplies the function and uniforms. `return color;` is the identity. For half opacity use `return color * 0.5;` to scale RGB and alpha together. A nonzero RGB contribution with zero alpha adds light.

| Name | Meaning |
| --- | --- |
| `p`, `size` | Pixel position from the top left of this fill and its dimensions, both `vec2`. |
| `color` | Styled fill colour, or the previous interior stage's result. |
| `shape(q)`, `normal(q)` | Signed distance in pixels, negative inside, and the outward direction at a local point. Both follow the rounded corners. |
| `behind(q)`, `behind(q, blur)` | Earlier pixels in this render pass, optionally blurred over a radius in pixels. |
| `mouse`, `time` | Pointer in the same coordinates as `p`, and elapsed seconds. An active `time` uniform keeps frames coming. |

Declare parameters with initial numbers or tuples of two to four numbers. Those fix their GLSL types. Calling the resulting effect creates a variant. For instance, `LENS(zoom=2.0)` gives a fixed zoom and `LENS(zoom=lambda: Glass.zoom)` follows a setting. Put rules on the variant. Avoid GLSL keywords and names supplied by Melty. Each stage has its own parameter names.

For a relative value, `LENS(zoom=lambda parent: 1.0 + (parent - 1.0) * 0.5)` halves the extra zoom at each nested fill under the same effect set in one view. With the example's declaration, the outer fill receives 1.5 and returns 1.25. A contained fill receives 1.25 and returns 1.125. An underlay's `reach` rule receives its declared reach.

`reach` is a geometry setting in pixels. Declare it on the original effect to draw an underlay. Budget room for both blur and offset. An ordinary fill's shadow is clipped to its view. A view's ground can cast into its parent's clip. A list replaces the current effects, and `effect=[]` clears them. The [proposal for a callable `effect=`](GUI_REQUIREMENTS.md#18-styling) is still open. The current API takes a GLSL body, an effect or a list.

To adapt the camera example, paint a patterned backdrop before calling the inspector and add `effect='return mix(behind(p, 8.0), color, 0.3);'` to the `draw_collection` row. Keep a separate style for the editors. Magnifying a box's background leaves the text drawn later crisp. To magnify the text too, draw a lens over the finished inspector in the same pass.

## When a live edit appears

| What changed | When the runtime sees it |
| --- | --- |
| A value read by an ordinary colour, margin or font rule | When the rule comes into force again, for example on a block push or view run. An unrelated global write does not schedule that run. |
| A block's `inside` rule | An active block's table is checked as frames arrive. A changed answer schedules the owning body. A decorator's table rule is checked as its view begins. |
| An effect parameter | The surface checks live values on frames. A changed value can replay the graphics without running the view body. A changed `reach` reruns the view to rebuild geometry. |
| Pointer or clock | Linked shaders that use `mouse` react to pointer changes. An active `time` keeps animating. A comment containing the word “time” has no effect. |

A check on an incoming frame cannot wake an idle application by itself. Keep settings in the model, propagate edits through the normal view return, and use the [invalidation and wake APIs](GUI_VIEW_GUIDE.md#9-what-runs-a-view) for changes from outside the drawing code. Avoid generating shader source from slider values. Reuse one body and vary its parameters.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| A rule hits the wrong thing | Identify the function actually called, its value type and its name. Check for a nearer block with a literal `inside` table. |
| An effect vanishes at a child | Effects stop at the directly styled view. Match the child explicitly. |
| A margin moves a panel but leaves its rows alone | Compare a scalar with a list at the intended [level](#style-levels-today). A child window may move as a unit. Check available height and [supported row calculations](#measured-relative-margins). |
| A small edit changes a different gap | Compare the same edit without styling, then at a larger height. Look for a wrap, a scrollbar or a [change of placement path](GUI_PROTOTYPE.md#relative-layout). |
| Undo looks right but an intermediate state is wrong | Compare the same content, dimensions and style in a fresh view and after the edit. Check the first draw and subsequent draws separately. See [examples](GUI_STYLING_EVIDENCE.md#interaction-and-time). |
| A lens looks clear or blank | Draw a strong pattern first, in the same pass. A separately rasterized root, popup or floating window cannot sample its surroundings in another pass. |
| An effect looks exactly like the unstyled fill | Read the shader diagnostic on stderr. A failed program falls back to the original fill. Try a solid colour such as `return vec4(1.0, 0.0, 0.0, 1.0);` to verify the target. |
| Text becomes hard to read | Check the edited values, branch labels, dim counts and selection over the brightest backdrop. Keep a darker area under text and use less distortion on small fields. |
| A nested field clips | Collection rows allow for the fonts on their open boxes and fields. The column boundary and explicit view sizes still clip content. A custom value renderer can need extra room. |

For more examples see the [selector cases](../tests/test_style_inside.py), [effect cases](../tests/test_style_effect.py) and [interface review](GUI_STYLING_REVIEW.md). In a sibling Tile View checkout, `style_any_demos.py` compares twelve treatments of one editable dictionary. `style_glass_demos.py` and `style_effect_demos.py` let you drag individual panes.
