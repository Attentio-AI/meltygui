# Designing Melty

Imagine using the tool every day for six months. What can you do in two
seconds? What can you discover in thirty?

The person using a Melty app can also shape it. A gesture that takes a little
practice can be worth learning when it replaces a dozen daily edits. The same
goes for a Python interface you can type from memory.

## Start with the interfaces

Sketch what the person does and write the code you wish you could call.
For instance, you want to tune the spacing in a running inspector and see
all its controls respond. Here is the caller in Melty today.

```python
from meltygui import Source, columns, os_window, save, style
from meltygui.rust import draw_any


@save(to_code=True)
class Dusk:
    margin = 2
    background = (0.12, 0.04, 0.18)


dusk = Source(Dusk)


@save
class Camera:
    settings = {"Exposure": 0.5, "Aperture": 2.8}


@os_window
def inspector():
    with columns(("Style", "Camera")) as panes:
        with panes.cell("Style"):
            draw_any(dusk)
        with panes.cell("Camera"), style(Dusk):
            draw_any(Camera.settings, expand=1)
```

Drag the margin. The camera controls move and the inspector stays put.
Look at the literal in `Dusk` after the drag. Now add `font_size = 2`
to the class and run the example again. How many calls did you change?
`draw_any` edits the class's source and `style` reads the same live class.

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

This is why we declined a `with row():` or `with flow():` wrapper that
collects controls before deciding where they go. For example, when a
style enlarges just the labels in `draw_tabs`, the strip can measure a
label in one font and draw it in another. Investigate that mismatch
with the original loop intact. The view author should be able to follow
each call without reasoning about a second layout pass.

Putting the button first is a preference for writing views. A style author works at the
level of the whole arrangement. The style system must work with the view
as written, even if it mixes manual positions, conditional calls and a
field that takes all the space before its button runs. The style author
can choose either visual order without rewriting the view.

## Build the house before painting the mailbox

Build the simplest version that lets someone perform the whole task. For
the inspector, change one field, see every dependent control respond, then
change it back. Try it in a second layout before spending a day perfecting
the spacing of one row. That second layout may change what you think a
margin means.

Write the first version expecting to change your mind. Keep the value in
one place, the rule that interprets it easy to find and the call visible
where it is used. When two real uses want the same behavior, you have
evidence for what to share. See [feature ownership](APPS.md#designing-a-feature).

## Design the tool

The author decides which relationships to keep, exaggerate or replace.
Give them simple, consistent rules for what participates in an edit.
A stack of overlapping cards might be exactly what they were looking for.
Test whether the intended card takes the click, the drag stays active
and the author can reverse it or make another edit. A particular design
can have a minimum gap. The styling tool should let its author change it.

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

These are [design goals for styling](GUI_STYLING_REVIEW.md#local-style-rules).
The [author guide](GUI_STYLING.md) describes what works today.

## What does the limit make possible?

- **Color.** Drag a channel above white, adjust a second channel and come
  back. Keeping the full HDR value lets you explore the highlight again.
- **Layout.** Drag a divider until a pane reaches its minimum. Connected
  edges can carry the motion into the next pane. [Reverse the drag](WINDOW_COLLISION_COLUMNS.md#sticky-reversal)
  and watch the displaced edges retrace their movement.
- **Code.** Tune a literal in a [source-backed class](GUI_VIEW_GUIDE.md#5-state).
  The running control and the Python definition give you two places to edit
  the same value.

### A design exercise

You're dragging a spacing slider. Halfway through its range the cards can
no longer fit. You have a week to make this interaction extraordinary.
What do you build?

Imagine continuing horizontally to ask for more space. Move vertically to
steer how much the panel grows and how much padding the cards give up.
Stop at a surprising arrangement. Could you grab one card to keep its width
while the others yield? Could the slider remember the relationship you just
demonstrated and replay it at a different window size?

These are [experiments to explore](GUI_STYLING_TRIALS.md#how-far-can-one-style-edit-travel).
The design question applies anywhere. Which decisions could the person
make while seeing the consequences?

## Try the next edit

Push the interaction to an extreme. Pause, reverse without releasing, then
stop halfway and combine it with another edit. Can you still reach what
you changed? Does the picture follow your hand? Can you keep the discovery
and return to it tomorrow?

Let the design break without breaking the ability to design. An overlap
may be useful. A control that loses the pointer halfway through a drag
takes away the chance to find out.
