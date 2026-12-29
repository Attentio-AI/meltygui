# Designing Melty

> “I can write the code I want and the world wraps around it to show me the
> visualization I need.” — Lukas

Imagine tuning a parameter in a PyTorch expression and seeing where its
derivative changes sign in a volume. Which values would you want to keep
in view as you move? How much extra Python should you need to write?
That question motivates Melty. The [tensor contract](TENSOR_RENDERING_REQUIREMENTS.md)
describes what the renderer has to preserve.

Now picture the hundredth use. What can you do in two
seconds? What can you discover in thirty?

The person using a Melty app can also shape it. A gesture that takes a little
practice can be worth learning when it replaces a dozen daily edits. The same
goes for a Python interface you can type from memory.

## Start with the interfaces

**Write MeltyGUI client code anticipating how the framework will work.
Write it like you believe in where MeltyGUI is going.**

Start with the gesture and write the Python you want to use. If that
call falls short, it tells us what to improve in the framework.

In Style Studio, the person dragging a control is the author of the
Python file. Dragging a margin is another way of typing a number into
that file. Git already keeps its history. Better undo and comparison
tools can grow out of using the inspector. The app can edit the source
directly today.

Tune a camera tool as you use it. You want everyone to get the new
spacing, this computer to remember the viewfinder zoom, and the next
session to start with a fresh exposure.

```python
from meltygui import columns, os_window, save, style
from meltygui.rust import draw_any


@save(to_code=True)
class Dusk:
    margin = 2
    background = (0.12, 0.04, 0.18)


@save
class Viewfinder:
    zoom = 1.0


class Camera:
    exposure = 0.5
    aperture = 2.8


@os_window
def inspector():
    controls, finder, camera = columns(3, mins=290)
    with controls:
        draw_any(Dusk)
    with finder, style(Dusk):
        draw_any(Viewfinder)
    with camera, style(Dusk):
        draw_any(Camera)
```

Set margin to 6, zoom to 2 and exposure to 0.8. Close the app and
run it again. Each `draw_any` edits a live class. The decorator tells
you [where the edit persists](APPS.md#where-state-lives).

- **All installations** get the new margin because `@save(to_code=True)`
  writes `margin = 6` into the Python file. The edit travels with the code.
- **This computer** remembers zoom 2 because `@save` writes `Viewfinder.pkl`
  beside the script.
- **This run** keeps exposure 0.8 in RAM. With no decorator, `Camera`
  starts at 0.5 again on the next launch.

**Try the next call from memory.** If you know
`changed, enabled = draw_bool(enabled)`, can you write the equivalent for a
float? `changed, gain = draw_float(gain)` keeps the same argument order and
return shape. Put related calls side by side. Which special cases would
someone have to memorize? Revisit those decisions while the code is still
just a few lines of usage.

### Keep immediate mode local

Read a view from top to bottom. Each call can use the results of the calls
above it. A [wrapped button followed by a field](GUI_VIEW_GUIDE.md#controls-on-one-line)
leaves the field exactly the space that remains. A later call cannot ask
an earlier one to leave room. We accept that limitation. If the field runs
first, its return value might even decide whether the button exists.

A wrapper such as `with row():` or `with flow():` that collects calls and
then decides their placement would change this mental model. We declined
that approach. When a style changes only a tab label, for example, a
branch in the parent can measure text in a different font. Complex
branches can have limits. Keep the original loop usable.

Putting the button first is a preference for writing views. A style author works at the
level of the whole arrangement. The style system must work with the view
as written, even if it mixes manual positions, conditional calls and a
field that takes all the space before its button runs. The style author
can choose either visual order without rewriting the view.

### Keep the inputs available

In Danger Mode the person dragging a control is designing the program.
Silently hiding useful inputs because changing them might be risky is
**behavioral misalignment and a violation of Melty’s design principles**.
This includes “safety first” choices that discard a constant, a default,
a helper argument or a limit before the person can use it.

Take `width = max(64, requested)`. At 90 pixels the derivative with
respect to 64 is zero. Drag through 64 and that same number becomes
the one you need. Keep both inputs throughout the gesture. The same
applies to an inline radius, a shared scale and a parameter the caller
left out. Moving a calculation into a helper should preserve the edit.

Discover what contributed to the drawing first. Then ask what slope
is known and where a change can go. A missing derivative, a zero slope
and a measurement with no writable owner are three different answers.
Keep the value visible when only part of that information is available.
Let the person steer the edit through the inputs Melty can reach.

### Inspect a drawing while it runs

Try [Linked points](../examples/point_pair.py). Right-click a point and
drag its yaw. Inspect follows the drawing's callers automatically.
[Live callers](../tools/inspection/live_callers.py) demonstrates the separate
[manual request](GUI_VIEW_GUIDE.md#live-python-callers) for custom controls.

Imagine right-clicking the lower of two identical bars. The author wrote
ordinary Python. Both gains are 0.5, so both widths are 100.

```python
def bar(draw, y, gain):
    width = 200 * gain
    draw.add_rect_filled(10, y, 10 + width, y + 12, (0.2, 0.7, 0.8))

def mixer(draw, levels):
    bar(draw, 10, levels["left"])
    bar(draw, 30, levels["right"])
```

**Put a breakpoint where the drawing asks to open the inspection menu.**
It should stop while the second rectangle is being drawn. Look up the
Python stack. In `bar`, you can see `y = 30`, `gain = 0.5` and
`width = 100`. In `mixer`, you are at the call that reads `levels["right"]`.
The live call tells you which calculation you pointed at even though
the widths are equal.

Think of the drawing operation asking “Was I right-clicked?” and, if so,
requesting the menu right there. The author adds nothing to either
function. MeltyGUI can deliver the event, wake cached drawing code, place
the popup and keep it open. Once the drawing returns, looking up the
enclosing view alone loses the distinction between the two calls.

**Now drag the lower bar's gain.** The inspector should feel like a child
of that drawing operation throughout the gesture, even when the mixer is
a floating Melty window. You can think of the calls this way.

```text
app()
    mixer()
        bar()
            add_rect_filled()
                draw_inspector()
                    draw_float()
                        mouse_drag()
```

A breakpoint in the drag handler can show only the popup's part of
that chain. The [runtime](GUI_REQUIREMENTS.md#runtime) can schedule the
popup independently. Its binding still leads to `levels["right"]`.

Changing that gain from 0.5 to 0.6 leaves the width already computed
by `bar` at 100 pixels. On the next draw, `mixer` reads 0.6 and `bar`
draws 120 pixels. Drag back to 0.5 and the next draw shows 100 again.
The upper bar stays at 100 throughout.

### Follow a drawing back to the view

In `theming_lab.py`, right-click the wash behind
`class SomeEnum` in tile 11. The editor is showing the lab's source.
The line that drew the wash lives in [`paint`](../meltygui/view/common/editor_view.py#L388).

```python
dl.add_rect_filled(x, y0, width, y1, tone(tint and tint.color, look.block, look.scope))
```

Start with that call open. Give each caller one foldable row, nearest
first, all at the same indentation. Reserve nesting for the code and
values inside a call. In this example the four calls to `place` follow
the tile splits. One fold can hold the four invocations in order.

```text
v dl.add_rect_filled        editor_view.py:388
    x                       49
    y0                      48
    width                   571.742
    y1                      120
    col                     [swatch]
    styled color            [swatch]
> paint                     editor_view.py
> block                     editor_view.py
> pane                      editor_view.py
> draw_editor               editor_view.py
> main_view                 theming_lab.py   tile 11
> pane                      tiles_view.py
> place (4)                 tiles_view.py
> draw_tiles                tiles_view.py
> theme                     theming_lab.py
```

Open the label to reveal where a calculated value came from. Leave the
control free for the usual drag or picker. If several arguments read
the same setting, each path edits the same binding.

- Open `paint` to see its active blocks, with parameters in signature order
  and locals in source order. The label on `x` reveals `x = left + indent * cw` inside
  the active iteration of `for ... in rows.guides(head, tail)`.
  Follow `left` to `left = gutter - ed.scroll_x` above that loop.
  Keep `scroll_x` under `ed`. The `text` left over from a previous loop
  stays with that loop. Keep **Unused** and **Unknown** on the values
  they describe.
- Pick the same wash behind `TestData`. The same call now uses the
  class tint and `Toggles.TextEditor.def_block_alpha`. Follow `col`
  to those inputs. Follow `styled color` to the enclosing
  `with style(StyleInputs)` in `theme`, with `shadow` and `glass`
  in the order written. Both swatches remain ordinary color controls.
- Open `main_view` at `draw_editor(module_source)`. The neighboring
  `draw_any(TestData.test_dict, ...)` is a sibling. Inspecting its
  color should lead to `TestData.test_dict["color"]` in that same tile.

Keep the call and source location with each binding while
[`_recorded`](../meltygui/model/derivatives_model.py) still knows the
invocation. Keep the entry argument distinct from a reassigned local.
Use the recorded call path and view keys for identity. Two functions
can both be called `pane`, and several tiles can run the same function.

Start with the stack and the call arguments. Give
[`draw_inspect`](../meltygui/view/common/inspect_view.py) a nested view
of those same bindings. Let `draw_any` own folding and editing. Size
the popup from the initially visible rows. On empty space start at the
selected view. When a location is missing, keep the value in its known
frame. Try the [two bars](GUI_VIEW_GUIDE.md#right-click-inspection) to
follow two calculations without leaving the result.

### Edit a result through a chosen input

Right-click the lower bar and ask for 120 pixels. Choose whether to
change its gain or the scale shared by both bars. In either case the
slider measures pixels. Equal movements of the slider should move
the bar's edge equal distances.

#### What the inspector receives

The two calls to `bar` share a definition. How can you change just the
lower bar? Follow its `gain` argument back to `levels["right"]` in
`mixer`. The upper bar reads `levels["left"]`, even when both are 0.5.

The [inspector](GUI_REQUIREMENTS.md#inputs-identity-and-edits) receives
a mapping of live inputs and calculations. A known value stays visible
even when its derivative or edit destination is unknown. You can edit
a caller's input by name. A source edit goes through
[`Source`](NATIVE_EDITOR.md#read-and-edit-properties) and a runtime edit
goes to the object or view that owns the value.

Give the same two bars a nonlinear width and calculate the right edge.

```python
width = 400 * gain ** 2
right = start + width
```

You can ask how `width` changes with `gain`, then how `right` changes
with `width`. A local can be the result of one question and the input
to the next. Include arguments, named constants and individual numeric
literals where practical. Two occurrences of `400` can be edited
separately. Two uses of the same `scale` definition share that edit.

The same query should work in ordinary Python without a window.
Click handling is independent of how the calculation is inspected.

#### How the slider uses the calculation

Start both gains at 0.5. Each bar is 100 pixels wide. Try the same
drag twice. First change only `levels["right"]`. Then start over and
change only the shared literal `400`.

| Requested width | Right gain at fixed coefficient | Shared coefficient at fixed gain |
| ---: | ---: | ---: |
| 100 px | 0.50000 | 400 |
| 120 px | 0.54772 | 480 |
| 140 px | 0.59161 | 560 |

Through the right gain, the upper bar stays at 100 pixels. Through the
shared coefficient, both bars move together. Reverse the drag to 100
and the chosen input should return to its starting value.

At gain 0.5 the slope is 400 pixels per unit of gain. A 20-pixel move
suggests adding `20 / 400` to the gain. That gives 0.55, which produces
121 pixels. The inspector needs to ask **what would the width and slope
be at this candidate gain?** It can then refine the estimate using the
same expression. The slope at the start of the drag alone is insufficient.

Try candidates without changing the model, writing source or running the
drawing again. Apply the chosen edit through its existing owner and
[keep its persistence policy](NATIVE_EDITOR.md#what-gets-written).
The next frame draws the result. The slider can work with numerical
answers alone. Generating source for the derivative or finding a
symbolic inverse can wait.

Keep an unknown derivative distinct from a known zero. At zero gain
the slope vanishes, yet increasing the gain still widens the bar.
How to handle that point and choose between two possible gains remains
[open for experiment](EXPERIMENT_IDEAS.md#edit-a-running-design).

## Build the house before painting the mailbox

Build the simplest version that lets someone perform the whole task. For
the style inspector, change one field, see every dependent control respond, then
change it back. Try it in a second layout before spending a day perfecting
the spacing of one row. That second layout may change what you think a
margin means.

Write the first version expecting to change your mind. Keep the value in
one place, the rule that interprets it easy to find and the call visible
where it is used. When two real uses want the same behavior, you have
evidence for what to share. See [feature ownership](APPS.md#designing-a-feature).

## What a relative style should preserve

These are design goals. See [relative styles](GUI_STYLING.md) for the
behavior of the current engine.

### What a rule sees

Each style layer receives a design, changes it and passes the result
inward. An omitted attribute keeps what that scope received. If an outer
style replaced every background with one color, changing the radius
inside it leaves that color alone. The original differences may be gone.
Removing the outer style lets the original differences flow in again.

For an additive rule, `parent` is the surrounding value resolved in this
layer. `delta` is child minus parent as both entered this layer. Returning
`parent + delta` keeps their relationship. If a layer changes a pair from
30 and 20 to 28 and 25, the next layer inherits a difference of −3.
An unchanged local relationship deserves the same treatment wherever
it occurs. A different surface behind a card can legitimately change
its final color. Keep the rule local, without asking it to reconstruct
the original design or count ancestors.

### How far an edit travels

A label needs only its local inputs to ask for more room. Its row can
grow, push the next pane and move the edge of the native window. Let
the change travel as far as the connected layout permits. At a physical
limit such as the display edge, keep the request editable and try a
useful approximation. Reverse the drag and check the displaced edges
as well as the label. Moving an edge and editing the code that defines
a shared minimum are separate choices.

A 12 px gap between siblings is measured once. Each sibling starts with
6 px. Remove the first share and double the second. The gap is still
12 px. Now clear the second share. If the result is zero, the system
remembered the relationship through the edit.

## Let the person steer the compromise

When an edit hits a limit, keep the gesture alive. If several results
could work, let the person choose what gives way. Can they hold the
requested value steady, try a different balance and reverse course
before releasing?

### A design exercise

You're dragging a spacing slider. Halfway through its range the cards can
no longer fit. You have a week to make this interaction extraordinary.
What do you build?

Imagine continuing horizontally to ask for more space. Move vertically to
steer how much the panel grows and how much padding the cards give up.
Stop at a surprising arrangement. Could you grab one card to keep its width
while the others yield? Could the slider remember the relationship you just
demonstrated and replay it at a different window size?

## Try the next edit

Push the interaction to an extreme. Pause, reverse without releasing, then
stop halfway and combine it with another edit. Can you still reach what
you changed? Does the picture follow your hand? Can you keep the discovery
and return to it tomorrow?

Let the design break without breaking the ability to design. An overlap
may be useful. A control that loses the pointer halfway through a drag
takes away the chance to find out.
