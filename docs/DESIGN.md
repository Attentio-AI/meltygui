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
from meltygui import os_window, save, style
from meltygui.rust import draw_any, style_editor


class Look:
    margin = 2


@save
class Camera:
    settings = {"Exposure": 0.5, "Tracking": True}


@os_window
def inspector():
    style_editor(Look)
    with style(Look):
        draw_any(Camera.settings, expand=1)
```

Drag the margin. The editor stays outside the style it changes. Add
`font_size = 2` to `Look`. How many calls did you have to change? Both
the editor and the drawing already use the same class. To keep literal
edits in the class's own source, decorate `Look` with `@save(to_code=True)`.

**Try the next call from memory.** If you know
`changed, enabled = draw_bool(enabled)`, can you write the equivalent for a
float? `changed, gain = draw_float(gain)` keeps the same argument order and
return shape. Put related calls side by side. Which special cases would
someone have to memorize? Revisit those decisions while the code is still
just a few lines of usage.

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
