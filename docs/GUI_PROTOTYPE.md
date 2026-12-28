# How the desktop runtime works

For setup, [build both native extensions](DEVELOPMENT.md#setup).
The historical name `gui_prototype` is still in paths. This is the
desktop engine. Use the [view guide](GUI_VIEW_GUIDE.md) for the public
contract and the [code map](repo-map.md) to locate an implementation.

## One frame

1. A root registered by `@os_window` owns a native surface. Each surface
   has a window, retained graph, input routing and graphics resources.
   The [core map](../meltygui/core/README.md) follows it from import to present.
2. Deliver completed work and input. Flush affected nodes. A call declares
   a child under the active parent. Its identity uses the renderer and
   key, name or ordinal. It survives a value change. Conditional calls
   need names and repeated calls need stable keys.
3. A body that runs gets local bounds, state, events and its value.
   An edit travels back through the call. A cached child can run by
   itself. If it edits, the caller must still receive the result. On the
   next frame confirm the caller's answer, including a declined edit.
   Preserve the editor's handling of late replies during rapid typing.
4. Resolve shared edges. Reuse the unchanged drawing of other views.
   A move alone can replay at another position. A change of available
   width can require reflow. Keep logical layout fractional and snap
   at drawing. Maintain clips, input and scroll transforms together.
5. Present and dispatch requested work. With no input, animation or new
   data, let the host sleep. A wake requests a frame for a reason.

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

On an unclaimed right-button release, [context_menu.click](../meltygui/core/input/context_menu.py) activates only the hit view. [Drawing](../meltygui/core/rendering/drawing.py) matches the emitted triangles and widget bounds to a live call path and occurrence. Empty space selects the view itself. [Inspection](../meltygui/core/rendering/gui_inspection.py) schedules a drawing pass and opens the popup inside that call, or at the view's return.

Each view keeps its own selection and recorder. The frame starts tracing callers before the root runs. The selected view starts tracing its drawing path when that instance runs. Once Inspect binds the selected call, it removes the instruction hooks before drawing the popup. The frame releases any remaining hooks if the call never ran. A right-click inside Inspect follows the same path, even when both levels draw with the same helper. Escape closes the innermost popup.

Moving or resizing Inspect reuses each open popup's bindings. When the gesture pushes a native edge, resized views still draw at their new size. The runtime skips caller and drawing instruction recording during the gesture and refreshes the chain on release if a caller ran. The layout solver wakes owners of raw ImGui content only if their pane edges moved. Editing a field keeps live inspection.

[Recording](../meltygui/model/origin_model.py) tracks the selected code and its callers using local Python monitoring events. On CPython 3.12, independent loops can retain inputs at the end of each iteration. The same opcode handlers expand the requested rows, including tuples recognized by object identity. Other loops use ordinary instruction recording. Replacing or dismissing an inspection, retiring its view or closing its window releases the recorder. See [the design comparison](INSPECT_RECORDER_DESIGN.md).

The recorder follows direct Python helper calls and keeps the selected drawing’s positional and keyword operands. It traces both sides of a limit, follows numeric module and class attributes, and recognizes namedtuple fields kept by a guarded cache update. A skipped assignment links the new inputs only to the compared attribute. See [editor settings](INSPECT_EDITOR.md) for the experiments and [Source bindings](SOURCE_BINDINGS.md#inspecting-a-drawing) for editing behavior.

When Inspect asks, the [native renderer](../native/gui_prototype/src/lib.rs)
provides the active invocations, their entry arguments and where each
parameter came from. [Runtime state bindings](../meltygui/model/inspect_state_model.py)
pair those calls with the Python stack, including immediate views. They use
the same state for edits, reset and inverse calculations. Saving is
independent of discovery. See [runtime state](SOURCE_BINDINGS.md#runtime-state).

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

A view call carries an ordered [style context](../meltygui/core/styling/relative_style.py).
Cached children keep the intermediate results needed for a solo redraw.
The native binding applies spacing when it places items. A child row can
advance less than its painted height, leaving an overlap. A press outside
a floating window reaches the view with the caller's current arguments.

Use [prepare](../meltygui/core/styling/layout_basis.py) for explicit
measurement, [inverse layout](../meltygui/core/styling/layout_inverse.py)
to solve a requested change, and `inspect_layout` to explore its inputs.
A recording describes one execution. A branch change, reorder, wrap or
new clip can invalidate it. Ordinary styling never requests this solve.

`gui_module(path)` hosts an ordinary ImGui app. The wrapper owns window
and frame integration. The app's own windows become regions of the
view, its fonts are adapted and a surrounding style can adjust them.
Check both hosted and ordinary paths when changing text, margins,
scrolling or pointer capture. See [module tests](../tests/test_gui_module.py).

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
