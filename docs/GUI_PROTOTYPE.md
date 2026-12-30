# How the desktop runtime works

The desktop engine still uses the name `gui_prototype` in paths.
[Build](DEVELOPMENT.md#setup) | [Public calls](GUI_VIEW_GUIDE.md) | [Code map](repo-map.md)

## One frame

1. An `@os_window` root owns a native surface, retained graph, input
   router and graphics resources. [Import to present](../meltygui/core/README.md).
2. Deliver results and input. Flush affected nodes. Each call declares
   a child by [identity](GUI_VIEW_GUIDE.md#identity).
3. A running body receives local bounds, state, events and value. Even
   a child running alone must deliver its edit to the caller. Confirm
   the answer next frame, including rejection. Typing can outrun replies.
4. Resolve shared edges. A move can replay a capture. A width change can
   require reflow. Keep layout fractional, snap at drawing and transform
   clips, input and scrolling together.
5. Present, dispatch work and sleep until input, animation or new data.

### Reads between views

During each retained body, [reads.rs](../native/gui_prototype/src/reads.rs)
records the other view states it reads. Each successful run replaces
the prior dependencies. A relative box depends on movement along both
paths to their common ancestor. After layout, `RetainedGui._follow`
schedules the readers whose values or boxes changed through the same
scheduler as other wakes. Use `_peek` for internal placement reads
that should stay out of a body’s dependencies.

### Live Python callers

[`cache.with_callers()`](GUI_VIEW_GUIDE.md#live-python-callers) registers
the current drawing for later wakes. In [RetainedGui](../meltygui/core/rendering/retained_gui_prototype.py),
`flush` holds independent runs on that path. Before declaring roots,
`frame` calls `_prepare_callers` to mark the ancestors of each affected
view. Ordinary Python calls then put the drawing and its helpers on the
stack. Window composition stays independent of call order.

If the call site has passed, the final flush requests the next frame.
Registering during a solo run cannot bring back frames that have already
returned. An immediate view shares its nearest retained caller’s scope,
or the whole surface at an immediate root. A separate `os_window=True`
has its own stack. See [drag and wake tests](../tests/test_live_callers.py).

### Drawing inspection

[`context_menu.click`](../meltygui/core/input/context_menu.py) routes an
unclaimed right release to the hit view. [Drawing](../meltygui/core/rendering/drawing.py)
maps triangles and widget bounds to a call path and occurrence. During
the initial pick, rectangular pairs of triangles and widget bounds share
a [minimum size](GUI_VIEW_GUIDE.md#right-click-inspection). A nearby
foreground rectangle wins over an enclosing fill. A direct hit on a
neighbor wins over the extra area. Empty space selects the view.
[Inspection](../meltygui/core/rendering/gui_inspection.py)
opens a popup there on the next drawing pass.

Follow a dot in [Point Pair](../examples/point_pair.py) through these steps.

1. [Dispatch](../meltygui/core/runtime/dispatch.py) identifies the written
   caller and the body that ran. Drawing, recording and derivatives follow
   the same verified forwarding steps, even after a style block exits.
2. [Recording](../meltygui/model/origin_model.py) follows the dictionary key
   through the iterator and any unpacking. The initial pick reads the loop
   header and its local assignments without running the iterator. Binding
   uses the key Python stored in this row. For `items()`, `_bind_row`
   links the value to that key after unpacking. A prior `next()` needs no
   special handling. For a sort, the stored tuple and its components lead
   back to the key. These object references last one pass.
3. [Drawing](../meltygui/core/rendering/drawing.py) matches the operation,
   call path, emitting view and item. Each layer binds while its helper is
   live. Once all selected layers bind, stop recording arithmetic.
   Keep watching stores in active and newly called helpers until the
   view returns. A later duplicate cancels that layer's edit.
4. [Selection](../meltygui/model/selection_model.py) checks the current
   owner. [Bindings](../meltygui/model/source_binding_model.py) and styled
   fill preservation share `_slot`, including component paths. A
   [CallSite](../meltygui/model/inspect_call_model.py) uses Source and
   the executing operands to reconcile a structural edit.

See [identity regressions](../tests/test_inspect_identity.py) and
[what happens when an input changes](SOURCE_BINDINGS.md#following-a-result).

Each view keeps its own selection and [recorder](../meltygui/model/origin_model.py).
Caller tracing starts before the root. Drawing tracing starts with the
selected instance. Binding removes hooks before the popup draws. Frame
end removes any left over. Nested inspections repeat this even through
the same helper. Escape closes the innermost. Retirement, dismissal,
replacement or closing releases the recorder.

[The stack](../meltygui/model/inspect_stack_model.py) keeps the locations
and shared bindings after recording. The last store of each local places
it under the editor’s scope guides. Opening a calculation asks for its
immediate operands. Collection rows handle folding, scrolling and edits.

Moving or resizing Inspect reuses bindings. Resized views still draw.
Raw ImGui owners wake only for moved pane edges. If a caller ran,
refresh the trace on release. Folding a branch and repainting the popup
reuse the bindings. A write from an independent reader requests a fresh
execution. When the selected result is available, the binding follows
the steps to the row and checks its destination before applying the edit.
Custom inspectors use the same path.

Local Python monitoring follows helpers, positional and keyword operands,
both sides of limits and numeric module and class attributes. A guarded
cache update can retain namedtuple fields. A skipped assignment links
new inputs only to the compared attribute. On CPython 3.12 independent
loops can retain inputs per iteration. The same opcode handlers expand
rows and recognize tuples by identity. Other loops record instructions.
The [instruction audit](INSPECT_INSTRUCTIONS.md) describes how the recorder
and late scope inspection share CPython's local instruction rules and
arithmetic. See [recorder comparisons](INSPECT_RECORDER_DESIGN.md) and
[editor experiments](INSPECT_EDITOR.md).

[Native calls](../native/gui_prototype/src/lib.rs) supply entry arguments
and their origins. [State bindings](../meltygui/model/inspect_state_model.py)
pair them with Python frames, including immediate views. Edits, reset and
inverse calculations share that [state](SOURCE_BINDINGS.md#runtime-state).
Saving is independent.

## State lifetime

The [native host](../native/gui_prototype/README.md) keeps one state
per identity. Its fixed core and declared parameters describe the
view. A passed value wins while present. Omitted values can live in the
view. Persistent geometry and selection can outlive a capture. Retire
drawing resources when the owner disappears. A hidden tab or branch
keeps its state for the session. A save keeps only the views declared
when it is written. The containing window stores [divider positions](GUI_VIEW_GUIDE.md#divider-positions)
by view and layout identity, so a hidden tab can recover its splits after
a restart.

Use `initial=` once on floating windows. A live argument overrides saved
geometry. Returning to ordinary flow must clear the floating placement.
Inside a scroll viewport the wheel changes the offset. Reuse visible
captures and draw newly exposed rows. A wheel event consumed by a
scroller should leave its surroundings alone.

## Replay and calibration

A retained node can replay a drawing packet with its neighbors or use
a texture boundary. The automatic policy estimates the costs of drawing,
reusing and compositing. Callers should be able to ignore those choices.
Do not force the entire tree live to repair one missed dependency.

A floating window or popup that reads [the backdrop](GUI_STYLING.md#effects)
shares the presentation pass with lower layers. `RetainedGui._stack`
captures their placement and chrome as node zero, outside the view graph.
Ordinary windows keep their textures. Moving a lens replays the scene
without calling its view body. The last reader leaving restores direct
presentation.

[Calibration](../meltygui/core/rendering/gui_calibration.py) supplies
local cost snapshots. It can observe allocation, transitions, upload,
clear, resolve and composite. CPU submission and GPU elapsed time are
separate clocks. Do not sum them to predict latency. Keep probes off
the startup path. Do not force GL completion, block on a timer query or
create a continuous redraw loop for calibration.

## Results from other threads

Capture the node while drawing. A Python worker can publish a result
and call `cache.wake(node)`. For shared models, call `readers.note()`
in the getter and `readers.wake()` when the result changes. This wakes
the view that read the model, including a cached caller that passed its
value to a child. See [Readers](../meltygui/core/rendering/gui_readers.py).

For a native worker get `handle, token = cache.waker(node)` on the
render thread. The worker calls the handle with that token. The
[wake queue](../native/gui_prototype/src/wake.rs) rouses the window
system and the frame loop drains it. Keep slow Python work in small
pieces that yield between frames. Keep GL and cleanup on the owner
thread. Release handles on retirement and close.

## Relative layout

A child can advance less than its painted height. In an overlap, check
[paint order and hits](../tests/test_style_flow_intervals.py) together.
A press outside a floating window uses the caller’s current arguments.

[`prepare`](../meltygui/core/styling/layout_basis.py) measures explicit
layout. [Inverse layout](../meltygui/core/styling/layout_inverse.py) solves
a requested change. `inspect_layout` shows inputs. Branches, reordering,
wrap or clips can invalidate a recording. Ordinary styles skip the solve.

### Follow a style rule

Take [`(draw_tabs, draw_tab): style(radius=4)`](GUI_STYLING.md#which-calls-match).
An **Open** tab gets rounder. An **Open** button beside it stays unchanged.

1. [`Calls.call`](../meltygui/core/styling/relative_style.py) passes each
   call through `stepped` to `Context.step`. In [the table](../meltygui/core/styling/style_table.py),
   `Table.within` advances the path inside `draw_tabs`. `Table.ending`
   finds the completed row at `draw_tab`. Captions alone never match this path.
2. `rank` orders rows weakest first. `joined` takes the last supplied
   value per property. A general `draw_tab: style(radius=1, weight=100)`
   still supplies weight. The longer path wins radius.
3. With `view=`, `Context.step` also matches the replacement.
   `drawer` keeps the original identity for a [swap between views](../tests/test_style_inside.py).
   The same arguments go in and the caller still expects `(pressed, label)`.
   Remove the swap to recover the original renderer.
4. A cached child keeps the context for a solo run. `Styles.refresh`
   rechecks active block tables through `Asked.layer` on incoming frames.
   A changed answer invalidates the owner. [Decorator rules](../tests/test_style_calls.py)
   run as their view begins. An unrelated write needs a [wake](#results-from-other-threads).

### From radius to a pixel

`_radius` uses `_fills` to prepare an offset, callable or list of stops.
`paint_layers` passes `Context.fills` to `DrawCapture.layers` in the
[ImGui binding](DEVELOPMENT.md#the-imgui-binding). In `relative_style.h`,
`Style::fold` combines layers at each painted corner. An 8 px corner
plus 4 becomes 12. Spacing uses the Python `fold` during placement.
Both reuse matching and layer order. A new property needs a consumer
where its geometry or pixels are decided.

| Drawing | What the selector reaches |
| --- | --- |
| Stock button | Python view call. The binding styles its painted shapes. |
| Draw-list mark | Enclosing Python call. Native drawing functions have no selector. Use [decoration](GUI_STYLING.md#decoration). |
| Collection item | [`Node.resolve`](../meltygui/view/common/dict_view.py) advances the style path before flattening. Open branches pass their context down. [`KeyPath`](../meltygui/core/rendering/keyed.py) carries a leaf’s selection into the original call. Tall editors add only their measured excess to the scroll range. |
| [`gui_module(path)`](../tests/test_gui_module.py) | The wrapper hosts ImGui windows as regions and adapts fonts. Styles reach native paint and spacing. The app’s own coordinate math stays intact. |

## Frame pacing

Read input near the flip. On native Wayland the backend can wait before
sampling input, then schedule a late start from the display period,
estimated drawing time and a guard that can shrink again after a slow
frame. An internal compositor draw is a different endpoint from a panel
flip. Record the refresh rate, backend, presentation feedback, scene and
device. The 120 Hz target gives 8.33 ms per frame. Check latency over a
session as well as during a burst. See [measurements](DEVELOPMENT.md#measure-the-workload).

On native Wayland run `.venv/bin/python tools/frame_pacing.py` for a
20-second trace, or add `--plain` to disable late starts. The trace counts
frames that missed their target. **Asked** and **handed** give the time
from the compositor callback and buffer swap to the following refresh.

Use `--calibrate` to sweep fixed guards. A miss here means the display
skipped one refresh between consecutive frames. **Off grid** measures
how far presentation intervals stray from whole refresh periods. The
optional seconds argument sets the length of a trace or each calibration
step. Compare an idle pointer with a moving one.
