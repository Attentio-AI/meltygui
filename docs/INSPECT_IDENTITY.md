# Keep an edit on the selected drawing

Implementation plan, 29 December 2026. This covers [caller identity and drawing
selection](INSPECT_PLAN.md) under the existing [Inspect decisions](GUI_REQUIREMENTS.md#inputs-identity-and-edits).

See the [comparison of 16 implementations](INSPECT_IDENTITY_COMPARISON.md)
for observed failures, timings and the separate tuple-key experiment.

Orbit the right cloud in [Point Pair](../examples/point_pair.py). Inspect a dot,
choose `yaw` beside `x` and drag until another dot passes in front. Reverse
before releasing. The same dot should follow the horizontal motion both ways.
The other camera and the popup should stay put.

**Keep the path to the selected use. Resolve its calculation again when the
view runs.** Every dot shares the camera's `yaw`. That tells us where to write
an angle, but it cannot tell us which dot the person grabbed.

Start with forwarding, then carry item keys through the sort. Both changes
use the same logical call path. Keep the solver, public style API and native
view ID format unchanged.

## Evidence from the current runtime

These probes used CPython 3.12 and the hidden OpenGL [view host](../tests/editor_host.py).
They drove the existing Inspect bindings programmatically after picking a drawing.

- With a 780 by 390 pair and a 24 px orbit in the right pane, the recorder
  found the result stored under `points[39]`. The drawing had no loop key.
  Requesting 32 px more `x` through `yaw` moved 39 correctly, then Inspect
  followed 40. Returning to the starting `x` left 39 displaced by 34.89 px.
- Changing depth order between hit testing and the first binding opened on
  40 instead of 39. Removing 39 closed the popup, yet an earlier binding
  for its `x` could still write the camera angle.
- In the two-bar demo (`cleanslate/inspect_stack.py`), adding
  `style(inside={bar: style(radius=1)})` changed the recorded route from
  `bars → bar` to `bars → bar → call → bar`. After clearing the table it
  was `bars → bar → bar`. Both longer routes lost the writable `gain`.
  The lower bar's loop key also changed its frame index from 1 to 3 to 2.

## What to reuse

| Question | What identifies it | How long to keep it |
| --- | --- | --- |
| Which view? | The surface and the emitting invocation's [native unique ID](../native/gui_prototype/src/identity.rs). Use the active state for immediate views, even when a retained ancestor owns the capture. | Check that this instance is still live. Keep the existing ID format and saved state. |
| Which drawing? | Logical calls within the view, drawing operation and typed item path, such as the `points` slot and integer key `39`. | Follow the item across redraws. A second use of the same item at another call site is a different drawing. |
| Which input may change? | The selected argument's current [binding](SOURCE_BINDINGS.md#from-an-edit-to-its-owner) to a caller, state slot, object member or Source reference. | Refresh the calculation each run. A held gesture may continue only through the same verified destination. |

[View IDs](GUI_VIEW_GUIDE.md#identity) scope anonymous counts by parent and
renderer. Keys and names occupy separate spaces and consume no anonymous
positions. Keep that distinction for drawings. Reuse the enclosing ID without
registering a view or allocating saved state for each primitive. Keep a
keyed loop's existing identity when it is unambiguous. Distinguish integer
`39`, string `"39"` and the 39th anonymous occurrence.

[Source branches](../meltygui/model/tree_model.py) keep their path and refresh
the current node. [Source references](../meltygui/model/source_binding_model.py)
follow verified edits and reject ambiguous replacements. In a probe, a held
`levels["right"]` followed two equal gains through a reorder and rejected a
rename. Inserting a third `draw()` before two calls renumbered `draw()#1`.
A numbered site alone cannot prove continuity across a structural edit.

## Implementation order

### 1. Make forwarding transparent

Start with the [two equal gains](INSPECT_PLAN.md#start-with-two-equal-gains).
Use [dispatch.Record](../meltygui/core/runtime/dispatch.py) and the target
already chosen by [Calls.call](../meltygui/core/styling/relative_style.py)
to describe one logical invocation. Preserve the original call site, the
actual callee and the mapping of supplied arguments to parameters. Recognize
only forwarding steps that Melty can verify, including the fast path left
installed after a style exits. Keep real user helpers and replacements visible.

Share this mapping across [caller discovery](../meltygui/model/derivatives_model.py),
[helper recording](../meltygui/model/origin_model.py) and
[Drawing._path](../meltygui/core/rendering/drawing.py). Check both directions.
`_invoke` must arm the executed body, `Recording.receive` must bind its inputs,
and `Recording.switch` must return the result to the correct caller. Keep the
physical code locations for monitoring. Compare selections by the logical
calls. A renderer swap keeps the enclosing view ID and revalidates the drawing
against the body that actually ran.

**Pass when** the lower bar's right edge in `inspect_stack.py` goes from
212 to 252 px and back through `gain` before, during and after styling.
Only the lower gain moves from
0.5 to 0.6 and back. Explicitly selecting the shared coefficient still
moves both bars. Cover aliases, keyword arguments, recursion and a helper
that returns its result before drawing.

### 2. Carry the producer's key to the hit

In Point Pair, `points[key] = ...` already supplies the missing key.
The next loop consumes `sorted(points.values(), ...)` and unpacks only
`x`, `y` and `depth`. Reading `key` from the frame here would give every
dot the **last** key from the first loop.

Extend the [recorder](../meltygui/model/origin_model.py) at the dictionary
store. Both `_Loop.checkpoint` and the ordinary path through `_store_subscript`
and `Recording.settle` should associate a fresh result with the producing
slot and its typed key. Keep that path alongside the row in the existing
`Recording.objects` table. Have `Recording.live` preserve it when expanding
the row. Carry it through unpacking and helper calls. Use object identity
only to connect a result within that execution.
Discard ambiguous associations, including a shared component that belongs
to multiple rows. Never match by equal coordinates or the nearest dot.

[Inspection.run](../meltygui/core/rendering/gui_inspection.py) currently
arms the selected path after the pick. Collect the minimum key evidence
during the pick itself. Start with the existing recorder scoped to the hit
view, allowing eligible store checkpoints before the drawing site is known.
Attach the item path to the spans that [Drawing.select](../meltygui/core/rendering/drawing.py)
already considers. Build full bindings only for the selection. Release
temporary objects and frames at the end of the pass. A key discovered
only on the next pass cannot prove which item occupied the earlier position.

**Pass when** a depth reorder between the pick and the first binding still
opens on the original key. Repeat with the loop optimization disabled.
The example stays unchanged.

### 3. Follow the item and validate each write

On a redraw, match the item before expanding its calculation. Keep the
popup's identity independent of current paint order. Track the foreground
and **Behind** separately. Retain ordinal selection for stable anonymous
calls. Never fall back from a missing key to its old position.

A duplicate can appear after the first match. Today `Drawing._show` stops
observation there. For repeated sites where uniqueness is still open, keep
counting matches through the enclosing scope and withhold the edit until
one match is established. If an anonymous reorder is ambiguous, require
a fresh pick. Preserve the normal live caller return boundary.
If verification cannot finish in time, leave that edit unavailable.
Never replay the view to validate the candidate.

Keep the chosen output and input with the live selection. Extend the existing
[owner checks](../meltygui/model/inspect_state_model.py) and
[Bindings._assign](../meltygui/model/source_binding_model.py) so removal,
replacement, dismissal or a changed destination stops a stale write even
when the camera still exists. Rebind a changed branch for the next edit.
A disappearing choice in the [input dropdown](../meltygui/view/common/dict_view.py)
must never switch a held drag to **Auto**. Independent Source references
keep their own lifetime.

**Pass when** the full outward and return drag follows the original key.
Remove it mid-drag, then try the old calculation again. Neither the camera
nor a neighbor may change. Closing the popup or leaving it read-only are
both acceptable.

### 4. Reconcile code changes through Source

Keep exact code identity and instruction offsets as a lookup within one
code version. Reuse [literal replacement](../meltygui/model/inspect_literal_model.py)
for verified constant edits. Across a structural change, use the existing
[scope](../meltygui/model/source_scope_model.py) and
[statement paths](../meltygui/model/source_model.py) to find candidates.
Use `_Scope.argument` and `_Sites.refresh` to verify the current call and
operand where applicable. Only reconnect when the running definition
agrees with that revision. Let a pending Source reading wake the
selection. If a repeated site, changed argument or replaced owner cannot be
resolved uniquely, stop the edit and allow a fresh pick.

**Pass when** widening a literal and moving an unrelated statement preserve
the intended edit. Inserting an indistinguishable call or redirecting an
argument to an equal-valued sibling cannot transfer it.

## Verification

- Extend [origin paths](../tests/test_origin_paths.py), [Inspect results](../tests/test_inspect_results.py)
  and [Inspect state](../tests/test_inspect_state.py). Derive the expected
  point from the example's keyed data before the gesture. Check that key
  after the next frame and after reversal. The probe's point numbers and
  the recorder's internal representation can vary.
- Exercise one real pointer drag on the live view across the sort and back.
  Re-grab at the new position and check the vacated position. Cover two
  views of one model, cached and immediate calls, floating and separate
  windows, a nested inspector and a late duplicate. Keep existing
  [view identity](../tests/test_gui_identity.py), [Source](../tests/test_source_bindings.py)
  and [call-site](../tests/test_derivatives_plan.py) checks.
- Compare pick time, first binding and active drag separately on the sorted
  cloud and dense waveform. Compare the [512-view redraw](DEVELOPMENT.md#measure-the-workload)
  before and after with Inspect closed. Check one body run per frame, idle
  sleep and cleanup on close or error. Keep ordinary drawing free of
  recording work. When tracing is unavailable, expose only proven bindings.
