# Runtime state in Inspect

Proposed implementation for MeltyGUI, 27 December 2026. The [decision](GUI_REQUIREMENTS.md#inputs-identity-and-edits) covers visibility and editing. The interaction and implementation below are proposals.

## Start with two views

Open [Point Pair](../examples/point_pair.py). Orbit the right cloud, then right-click a point. Drag `yaw` in Inspect. The right cloud should rotate from its current angle. The left cloud and the Python default should stay put. An inverse edit to the point’s position through `yaw` should move that same live value.

Inspect the right cloud again. Find its current angle, the default in the function signature, and the transient `points` and `nearest` fields. Clear just the local angle to follow the default again. A change to the default in Source should affect every cloud that still uses it.

This interaction should work with the example as written. Keep `draw_inspect(input_value)`, `draw_any(input_value)` and `fields = derivatives()`. A custom inspector can still read and assign `fields.yaw`.

## What appears

Start with the selected operation’s arguments and calculations. Include every parameter received by the selected view, even when unused on this branch, overwritten later, omitted, empty, or supplied through `**kwargs`. Keep the remaining state and callers expandable using the existing collection rows. A click on empty space starts at the view itself. A click inside a drawing helper keeps the enclosing view’s inputs.

Keep short names for the current values. Qualify collisions with the owning view or object path. When two places can be edited independently, show both destinations. For example, `yaw` can show the effective value with its owner, and a separate `default` entry can reach the signature. Offer a per-view edit on a default-backed argument so one cloud can diverge without changing the file. Show a way to clear that local edit. A supplied argument still wins while present. Expose any masked local state under its own name.

Use the same controls for the same Python values. Keep a collapsed object inexpensive even when it holds a large collection or tensor. Show a missing value as distinct from an explicit `None`. Use the declared type or an existing default to create a value when possible.

## Where an edit goes

| Input | Edit destination |
| --- | --- |
| Caller argument, including a value passed through a helper | Follow the actual caller expression or live owner. Use the existing returned-edit path for a borrowed primary value when the caller handles it. |
| Signature, decorator or call-site literal | Edit the defining Source occurrence. Keep the current class and module writeback behavior. |
| State supplied by `initial=`, restored from a session or assigned through `draw_state` | Edit the selected identity’s slot. Clearing an override resumes normal resolution. Initialization remains a one-time seed. |
| Injected state, nested object, mapping, list or tuple | Follow the field or key to its owner. Mutate mutable values in place. Rebuild immutable members through the nearest writable parent. |
| Layout, event or other runtime input | Keep the value visible. Route edits to the owning placement, constraint, state field or contributing input. For a pure measurement with no controllable input, show its observed value and make the missing edit path apparent. |

Keep existing persistence. Session fields still round-trip, `no_save` fields remain editable during the run, and source edits still go to the file. Transient input and framework context should be available on demand without recursively opening the renderer, executing a callback or copying a tensor. If a value is regenerated every frame, expose the input that regenerates it.

## Why ownership matters

In a retained view I tried a default of `0.5`, a local edit of `0.6` and a caller passing `0.5`. The body saw `0.5`. Removing the caller value brought back `0.6`. A separate `no_save` field was live throughout and absent from the saved overrides. Deleting the local gain left the cached body asleep until I invalidated that view. Its next run used the default again.

A row therefore needs the owner of this particular read, the value used by this calculation and a way to apply the edit. The calculation can keep its original inputs for the duration of the call. The next call must read the owner again. An unresolved immutable argument stays visible. A temporary override would need a real place in argument resolution to affect the drawing. Writing a spare copy into the popup would only change the displayed number.

## Implementation order

1. **Resolve ownership at the call.** [NativeState and Renderer](../native/gui_prototype/src/lib.rs) already resolve explicit arguments, local overrides, owned objects and defaults. Give Inspect a private, on-demand way to ask which supplied a parameter for this invocation. Use the active view identity and window, including for immediate calls and recursive uses of one function. Record entry arguments before reassignment. Avoid using equality, the function name, or the existence of a literal as evidence of ownership.
2. **Enumerate before tracing.** In [gui_inspection.py](../meltygui/core/rendering/gui_inspection.py), anchor the selection to the actual invocation. In [derivatives_model.py](../meltygui/model/derivatives_model.py), share the input inventory between the recorded and straight-line paths. Replace the `save_state()` check in `_Scope.omitted` and the fallback search in `_Origins.received`. A save omits transient fields. `as_dict()` shows effective values but cannot distinguish the winning input from a hidden override. Keep rows present when tracing cannot explain the arithmetic.
3. **Bind live values once.** Extend [Bindings](../meltygui/model/source_binding_model.py) with live reads and writes keyed by owner and field or key. The current `_AttributeRef.value` returns its captured original. Re-read the active owner for the next invocation. Use [Keyed](../meltygui/core/rendering/keyed.py) and the existing collection editor for nested values, with a local adapter for ordinary typed state. Expand on demand, terminate cycles, and preserve aliases. Different fields with equal values stay independent.
4. **Connect the calculation.** In [origin_model.py](../meltygui/model/origin_model.py), carry those same bindings through parameter reads, `draw_state`, attributes, subscripts and helper calls. One numeric owner gets one derivative even through several aliases. Direct and inverse edits share the same write. Keep the chosen input fixed during a gesture. Evaluate candidates in memory against the values from that call, then apply the accepted edit once.
5. **Deliver and release.** Use the existing state setter or delete operation, object invalidation and [reader scheduling](GUI_PROTOTYPE.md#reads-between-views). Wake the owner and affected readers for the next frame, including after reset. Re-resolve a replaced object or retired identity before another write. Release inspection references on close. Keep normal calls free of inspection work and an untouched popup idle.

## How to verify it

- Start with two keyed clouds, including equal values. Exercise a local edit, a supplied argument, removal of that argument, reset, and an independent source edit. Verify the owner, the next drawing and the file after each step.
- Cover cached and immediate calls, helpers, nested views, floating windows, OS roots and external callers. Compare the popup with `derivatives()` where both have the same live scope.
- In [the derivative view tests](../tests/test_derivative_views.py), replace expectations of missing rows for supplied and restored inputs with checks that the rows exist and leave an equal signature default intact. Cover nested mutable state, shared references, empty values, cycles, tuple replacement, transient state, and a held edit across replacement and hotswap.
- Reuse the [persistence](../tests/test_gui_persistence.py), [identity](../tests/test_gui_identity.py) and [input delivery](../tests/test_gui_edit_delivery.py) cases. Check a previous session and a fresh run. Confirm one body run per frame, zero idle work, no retained frames after dismissal and the before/after 512-view benchmark.

The first implementation should prove the two-cloud interaction end to end. It exercises the hardest distinction in a small example. The same Python name can refer to a local edit today and a shared definition after reset.
