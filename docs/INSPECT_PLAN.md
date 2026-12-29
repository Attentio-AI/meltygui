# One calculation behind derivatives() and Inspect

Implementation proposal, 29 December 2026. The [decisions](GUI_REQUIREMENTS.md#inputs-identity-and-edits)
describe the intended behavior. [Source bindings](SOURCE_BINDINGS.md) describes what works today.

**Make the first regression reproducible in a Python file without a window.**
Inspect should choose a drawing and show the same editable calculation a developer
can ask for directly. The window system can schedule those calls independently.

## Start with two equal gains

In this proposal `record(mixer)` asks for the execution history before
the first call. Both that spelling and `fields.gradient` are suggestions.
Existing `derivatives()` calls keep working.

```python
from meltygui import derivatives, record


def bar(gain):
    width = gain * 200.
    return derivatives()


def mixer(levels, right):
    if right:
        gain = levels["right"]
    else:
        gain = levels["left"]
    return bar(gain)


levels = {"left": .5, "right": .5}
with record(mixer):
    fields = mixer(levels, True)

assert fields.gradient("width")["gain"] == 200
fields.width = 120
assert levels == {"left": .5, "right": .6}
fields.width = 100
assert levels == {"left": .5, "right": .5}
```

I ran this calculation on CPython 3.12 using the existing private
`Recording.arm` and `Expression.gradient`. The unrecorded call returned no fields.
Starting the recorder at `mixer` gave the expected slope and edits, and
left the file unchanged. Naming `bar` in a style selector and leaving the block made
`gain` read-only even with recording enabled. That isolates the first bug
from the renderer.

## 1. Preserve the caller through styling

[Dispatch](../meltygui/core/runtime/dispatch.py) installs a forwarding
function that can outlive the style block. [Style selection](../meltygui/core/styling/relative_style.py)
can also choose a replacement. Have these two report which function
actually ran and how the arguments reached it. Use that information in
both [caller discovery](../meltygui/model/derivatives_model.py)
and [Recording.receive](../meltygui/model/origin_model.py). Follow real
replacements into the code that ran. Skip only verified forwarding steps.

Run the same width edit before, inside and after `style(inside={bar: ...})`.
Check the dictionary, the shared literal, both rendered widths and reversal.
In a pointer test today, dragging the second bar to 107 changed `200.` to
`214.0` after styling and widened both bars. Choosing the shared multiplier
explicitly should still allow that edit. Keep imported aliases working.

## 2. Give derivatives() one way to build its answer

Both entry points already reach `_derivatives(frame)`. The split happens
there. `_scan` builds its own calculation from bytecode. With an active
recording, `_recorded` follows the executed instructions. Both eventually
use [Bindings](../meltygui/model/source_binding_model.py).

- Expose the scoped recording used above. Let Inspect select the target
  and supply drawing arguments. Query the same bindings and gradients
  through the public calls with the popup closed. Compare the common
  inputs, slopes and edits on a helper, equal branches, reassignment and
  a sorted loop. A drawing can also have results such as its styled color.
- Use one set of instruction handlers to describe inputs and arithmetic.
  An executed path supplies actual reads. A late request can supply only
  facts still provable from the frame and code. Both should create the
  same `Site`, `Arg` and `Calc` nodes for the same computation. Route
  them through `_Origins` and one expression builder. Retain Source
  checks for stale definitions and the native view's argument precedence.
- Start with the existing recorder. Its operand stack carries information
  that Python locals have lost, including earlier values of reassigned
  names. [Earlier trials](INSPECT_PATH_DISCOVERY.md#common-comparison)
  show which cases a smaller implementation would have to match.
- Retire `_Calculation`, `_combine` and the second arithmetic and binding
  logic in `_Scope` as those cases pass. Keep the [loop optimization](INSPECT_RECORDER_DESIGN.md)
  only as a way to reduce recording work. Adding a supported operation
  should require one definition for both entry points. Keep the same
  conservative behavior on Python 3.11 or when monitoring is unavailable.

**The timing constraint matters.** After an opaque branch has run, two
identical numbers can hide different owners. A bare first call should give
every provable input immediately. For `draw_any(derivatives())`, request one
follow-up frame only if history is missing and recording can supply it.
For one-shot Python, start recording at the caller as above.
Never replay application code to recover an event. Release hooks on return,
exception or dismissal. Keep unobserved code free of recording work.

## 3. Keep the selection attached to the thing being edited

[Drawing](../meltygui/core/rendering/drawing.py) picks geometry and then
counts calls along a path. Reordering two bars in one loop switched an open
popup from B to A. Use the occurrence to find the first hit. When the
view or data supplies a stable key, follow that key on subsequent draws.
Recompute its dependencies each time, including a newly chosen branch.
A disappearing item must never transfer a drag to its neighbor. For
indistinguishable unkeyed items, leave the ambiguity visible and require
a fresh pick if the target becomes uncertain. The open question is how
much identity we can recover for an anonymous drawing after a sort.

Check a reorder, removal, reversal and two identical values. Repeat in a
floating window and a nested inspector. Keep independent popup redraws.

## 4. Make a new keyword a real edit to the call

Changing `blur=4.` is an ordinary [live literal edit](../meltygui/model/inspect_literal_model.py).
Adding `blur` to `glass()` changes the call itself. Let Source own that
operation for any call with an omitted keyword. A bare `effects.glass`
also needs a call on its first edit.

**Proposed exception to the December 28 no-recompile decision.** For a
structural change only, prepare the edited enclosing definition once using
the [function editor's replacement logic](../meltygui/model/function_model.py).
Validate the Source revision, target and closure before applying either
change. Install through `dispatch.recode` without executing the module,
decorators or defaults.
Rebind the selection and other affected calls from their Source locations.
Subsequent drag samples edit the new literal. Keep ordinary value changes
free of compilation.

In a disposable function returning two glass effects, that route changed
`(4, 4)` to `(13.7, 4)` in memory and on a fresh run. Both call offsets
moved. The remaining proof is an uninterrupted live drag, including
nested functions, another open popup and an external edit. Remove
`effect._edits`, `_preview` and both constructor checks once that works.
Moving the table elsewhere would preserve the same problem.

## 5. Let styling supply the resolved properties

In the sibling `meltygui-imgui` project, `relative_style.h` already keeps
per-layer results for fill colors, corner radii and outline widths in
`Level`. In `core.pyx`, `_paint_level` exports only the color trail.
Start with **background and radius on the same rectangle**.

Have the existing style evaluation report the property, winning declaration,
parent, incoming value and applied stages on demand. Keep the declaration
distinct from a cached layer, since equal styles can come from different
places. Use the existing `Recording.capture` and `_Origins.connect` to join
rule calls to these inputs. Keep color conversion in the color adapter.
Use the ordinary solver to fit the selected result first and then minimize
changes to other observed results. Keep style-specific code out of
`origin_model._invoke` by recording the call arguments and letting the
style engine connect them when it uses the rule.

Replace the background-specific traversal in [inspect_fill_model.py](../meltygui/model/inspect_fill_model.py)
as radius comes through the same path. Check an offset and a callable
under `with style`, `@style` and `inside`. In the test host, `background=.1`
was editable in a block and read-only on the decorator. Keep the written
drawing argument separate. Allow selection of a contributing layer when
the inner layer alone cannot reach the target. Check signed HDR reversal,
shared rules across windows, four independent corners and clamping.

Use outline width as the next check. It should need only its
actual style observations and value representation. It should add no
property branch to Inspect, the recorder or the solver.

## Review each change independently

Show the Python call, the owner it changed and the code removed. Keep each
working example usable throughout. Check one body run per frame, no work
at idle, the dense waveform and sorted point cloud, and the [512-view
redraw benchmark](DEVELOPMENT.md#measure-the-workload) before and after.
Track opening time and drag latency separately. Keep the existing window
scheduler and the separate layout experiment outside this refactor.
