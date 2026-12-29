# State injection in `@gui`

**Declare what one view needs to remember as a typed parameter after
`input_value`.** Melty constructs the object when the view first needs it
and passes it back on later runs. Give its methods the current inputs.
A plain Python class with a zero-argument constructor is enough.

In Inspect, three things can change independently. The bar remembers its
gain. The inspector remembers which presentation you chose. The collection
remembers which rows you opened. A new recording can replace the bindings
without changing any of those choices.

## Two bars with the same value

Save this as `bars.py` and run `.venv/bin/python /path/to/bars.py` from
the [checkout](DEVELOPMENT.md#setup).

```python
from meltygui import gui, imgui, os_window


class Level:
    def __init__(self):
        self.gain = 0.5


@gui(height=48, no_save=("level",))
def bar(input_value: float, level: Level):
    width = input_value * level.gain
    imgui.get_window_draw_list().add_rect_filled(
        0, 0, width, 40, (0.12, 0.74, 0.54)
    )


@os_window
def pair():
    bar(200., key="upper")
    bar(200., key="lower")
```

Right-click the lower bar. In **add_rect_filled** open **width** and drag
**level.gain**. At 0.75 the lower bar is 150 pixels wide. The upper bar
stays at 100. Drag back to 0.5 before releasing. Both widths are 100 again.

Each call borrows `200.` and gets its own `Level`. Swap the calls and the
gain follows its key. Change the lower input to `300.` and the same
`Level` supplies the gain for the new width. Passing the same `Level`
explicitly to both calls would share it.

[Identity](GUI_VIEW_GUIDE.md#identity) uses the parent, renderer, then
`key=`, a nonempty `name=` or the ordinal among unnamed calls of that
renderer. For a list that sorts, use the item's stable key. For two
editors of one item, give each editor its own key. Compatible local
state follows a [renderer swap](GUI_STYLING.md#replace-a-renderer).

## Give the inspector its own state

To try a switch between the stack and the flat mapping, insert this
before `@os_window` in the same file.

```python
from meltygui import gui, inspect_gui
from meltygui.rust import draw_any, draw_button, draw_inspect


class Panel:
    def __init__(self):
        self.flat = False


@gui(no_save=("panel",))
def inspect_values(input_value: object, panel: Panel):
    label = "Show stack" if panel.flat else "Show flat list"
    if draw_button(label, key="mode", width=None)[0]:
        panel.flat = not panel.flat

    if panel.flat:
        return draw_any(input_value, key="flat")
    return draw_inspect(input_value)


inspect_gui(inspect_values)
```

Choose **Show flat list**, edit the gain, then choose **Show stack**.
Both presentations edit the same bar. The switch changes `panel.flat`.
Only the value editor reports an edit to the inspected input. Call
`inspect_gui(None)` to restore the default renderer process-wide.

The signature expresses two lifetimes. `panel` belongs to this inspector
identity. `input_value` is the mapping supplied for this run. Keeping
the first mapping on `panel` could direct a later drag to an old owner.
To remember a selected input, keep its path and resolve it against the
current mapping. Handle a missing path when the branch or caller disappears.

The [popup can redraw independently](GUI_PROTOTYPE.md#drawing-inspection)
with its current bindings. When the inspected call runs again, use the
bindings it supplies. Let the collection handle folds and scroll position.

### Reuse the state of the child

For folding alone, the default inspector already calls
`draw_any(value, key="stack")` under its style. The collection gets an
injected `Tree`. The current [stack](../meltygui/model/inspect_stack_model.py)
marks which groups start expanded. [`Tree.flipped`](../meltygui/view/common/dict_view.py)
holds the user's changes to those defaults. New bindings can rebuild
`Rows` while the same `Tree` remembers that the user closed the first group.
Keep measurements only while they still describe the same items at
the same size and style. A row number can change when a branch opens.

`initial={"tree": Tree()}` would construct a tree on every execution of
the Python call. Melty only uses the seed when the slot is empty.
`tree=Tree()` supplies a different live tree on every execution. Omit
the argument to get the collection's own tree. Supply an existing tree
when the caller deliberately owns those folds.

## Which value does the body receive?

For ordinary data arguments, use this order.

1. An explicit caller argument, including `None`, wins while supplied.
2. A local override can come from a prior edit, `initial=` or a restored
   session. Reset removes the override. It leaves the slot initialized.
3. A value set on the view decorator supplies the next fallback.
4. Otherwise Melty uses the injected object or the Python default.

For a plain class write `level: Level`. With `level: Level = None`
the default is `None`. With `level=Level()` Python constructs one default
when it defines the function and shares it across calls. Melty can
construct `DictConversion` classes such as `Tree` even with a `None`
default. A type requiring arguments can bring up a [constructor form](GUI_VIEW_GUIDE.md#state).

`draw_state.level` reads the resolved argument. Mutating `level.gain`
changes that object, including a borrowed one. Assigning
`draw_state.level = other` writes a local override. A supplied `level`
still wins until the caller omits it. Rebinding the Python local
`level = other` lasts for the current execution.

Names such as `event`, `cache`, `canvas` and `draw_state` request framework
services. To follow a sibling, ask for [`return_extras=True`](GUI_VIEW_GUIDE.md#follow-another-view)
and read the returned state handle in the dependent view. Melty tracks
which fields that view reads.

### Who accepts an edit?

A returned `(changed, value)` targets the first parameter of a value
view, conventionally `input_value`. Try these calls in sequence at the
same location under the same parent, one call per frame.

| Call | Result |
| --- | --- |
| `draw_int(key="n")`, edit to 7 | Melty keeps 7 for this view. |
| `draw_int(42, key="n")`, edit to 43 | The caller receives `(True, 43)`. It can accept 43 or keep passing 42. |
| `draw_int(key="n")` again | The local 7 returns. |

A cached child can run ahead of its caller. Melty delivers the edit
and checks the caller's answer on a later run. Check the next accepted
value as well as the immediate return. A mutation of a borrowed object
is already visible through its aliases.

Keep the interaction separate from applying the edit. For example, the
[picker design](GUI_REQUIREMENTS.md#what-belongs-in-a-view) lets injected
state remember the hue of a gray swatch. The picker returns a color.
Only the caller or binding knows whether that edit belongs to a palette
entry, an immutable record or a calculated result. A return pair alone
doesn't tell `@gui` how to rebuild an arbitrary caller object.

## Follow an Inspect edit to its owner

The popup and the inspected view each have their own state. When
editing the lower bar, the relevant `level` belongs to that bar.
A popup's `draw_state` describes the popup. Use the supplied bindings
to reach the bar.

1. [`_bind_native`](../meltygui/core/rendering/gui_prototype.py) resolves
   annotations and builds the parameter plan. [`Renderer`](../native/gui_prototype/src/lib.rs)
   resolves each argument and records its origin for this invocation.
2. [`active` and `_View.resolve`](../meltygui/model/inspect_state_model.py)
   pair the running frames with their view states. A local slot, a caller
   argument and a Source definition can all happen to hold 0.5. Follow
   the recorded owner even when their values agree.
3. [`_recorded`](../meltygui/model/derivatives_model.py) builds the editable
   mapping. For a recorded pick, [`Group`](../meltygui/model/inspect_stack_model.py)
   presents the same bindings under calls and calculations. In this example
   `fields.stack["bar"]["parameters"]["level"] is fields.level`.
   A custom inspector receives the original mapping. A Python local
   called `stack` keeps its name.
4. [`Bindings._assign`](../meltygui/model/source_binding_model.py) routes a
   direct edit or a [calculated result](SOURCE_BINDINGS.md#from-an-edit-to-its-owner).
   [Keyed edits](GUI_VIEW_GUIDE.md#how-draw_any-picks-an-editor) can rebuild
   immutable members up to the first in-place writer or return a new root.
   The next execution reads the actual owner. A held reference must
   still point to the same view and object when the edit lands.

When adding a renderer, pass the original Python value to the control.
Keep the binding alongside it for writeback. If a `Point` editor works
in a dictionary but disappears in Inspect, check the type reaching
[`default_for`](../meltygui/core/rendering/gui_any.py). The lazy
`_Children` adapter can hide the `Point` from type selectors.

For a signature default such as `gain=.5`, **Local** creates an override
for the selected view. Editing **defaults** changes the shared definition
through Source. **Reset** exposes the next fallback. See the
[worked example](SOURCE_BINDINGS.md#runtime-state). An unused input,
a zero slope and a missing write target are [different facts](SOURCE_BINDINGS.md#input-metadata).

## Lifetime and redraws

- **Between frames.** One identity keeps its constructed objects. A hidden
  branch can keep its state after its drawing retires. A retained view
  can read borrowed arguments until retirement. An immediate view can
  read them during its call.
- **Across restarts.** A session can restore serializable state for declared
  views. Use [`DictConversion`](../meltygui/state/editor_state.py) for
  structured state that should survive. Plain objects can be rebuilt.
  `no_save=("level",)` keeps the example's level out of the session.
  It remains visible in Inspect. [App persistence](APPS.md#where-state-lives)
  is a separate choice.
- **After a write.** A plain Python attribute assignment has no automatic
  notification of its own. The input event already runs the current view.
  Return `(True, obj)` for an in-place edit of the primary input. For an
  external mutation, call `cache.invalidate(obj)` on the object passed
  to readers. A worker can [wake the owning node](GUI_VIEW_GUIDE.md#threads-and-slow-work).
  Register cleanup with `cache.on_retire(cache.current, resource.close)`.
  With no input or new data the view can stay idle.

## Checks for a change to Inspect

| Try this | Check this on the next run |
| --- | --- |
| [Supply a value equal to a local edit](../tests/test_inspect_state.py), then remove it | The local edit reappears. Reset exposes the default. The file is unchanged. |
| [Open a calculation and drag back](../tests/test_gui_inspection.py) | The row keeps its key as it moves. The intended owner changes and returns to its starting value. |
| [Replace an object during a held edit](../tests/test_inspect_state.py) | A stale handle cannot overwrite the replacement. |
| [Swap renderers and swap back](../tests/test_style_inside.py) | The two keyed calls keep independent interaction state. |
| [Reopen a session](../tests/test_gui_persistence.py) | Saved choices return. Excluded resources rebuild. Borrowed inputs come from the current caller. |

Run the [edit delivery](../native/gui_prototype/src/retained.rs) and
[state lifetime](GUI_PROTOTYPE.md#state-lifetime) checks from the checkout.

```sh
tests/run -q tests/test_gui_value.py tests/test_gui_edit_delivery.py tests/test_inspect_state.py
```
