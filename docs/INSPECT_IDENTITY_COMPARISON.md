# Keeping Inspect on the same drawing

29 December 2026. Sixteen independent implementations of the [identity plan](INSPECT_IDENTITY.md).

**Start from Astra 3 and reuse Astra 8's tuple-key rule.** Astra 8 was the
only original implementation to pass all 36 comparison cases. Astra 3
followed the same dot through a depth change and reversal in 7.93 ms per
drag sample, against 11.81 ms for Astra 8. Its only miss was a drawing
produced under a tuple key. A separate in-memory check closed that gap.

## What decided the recommendation

In [Point Pair](../examples/point_pair.py), orbit the right cloud, inspect
a dot and select `yaw` beside `x`. Move far enough that a different point
sorts in front. Reverse before releasing. The original implementation
followed point 40 after starting on 39. At the end, 39 was still 34.89 px
from its starting position. All 16 prototypes passed this reversal, the
reorder before the first binding and the styled two-bar edit.

The harder case was **a pointer sample arriving in the same frame as the
point's removal**. Nine implementations wrote one more angle, even though
they subsequently refused the old handle. A2 failed to begin that quick
drag. Six kept the camera still. This distinguishes validating a binding
when it is used from waiting for the producing view to verify the selection.
Keep the existing caller scheduler involved when an editing child wakes
ahead of its parent. A popup move alone should still reuse its bindings.

### Isolating the key failure

A3's `Recording.stored` rejects a dictionary key unless it is an integer
or a string. The ordinary `_store_subscript` path has an earlier restriction
through `_constant_key`. I reused A8's `item_key` predicate in private
A3 processes and tested a sorted helper with keys such as `("group", 34)`.

| Key rule | Optimized loop | Ordinary recorder |
| --- | --- | --- |
| Original A3 | Miss | Miss |
| Change only `Recording.stored` | Pass | Miss |
| Change both store checks | Pass | Pass |

With both checks changed, the same 36 comparison cases and 608 existing
checks passed. One timing run gave 7.50 ms per drag sample and 17.50 ms
for the dense redraw. This diagnostic is separate from the independent
entries below. It changes no files in the candidate. Before adoption, use
the native key contract consistently, including integer bounds and the
distinction between a missing key and explicit `None`.

## Results

A1–A8 used GPT-6.3 Astra. F1–F8 used Fable 5.2. Each worked from the
same code in a separate worktree with the full task. Each numbered pair
had the same suggested starting emphasis and freedom to choose a design.
These measurements compare implementations. They cannot establish a model ranking.

Times are median CPU milliseconds. **Pick**, **bind** and **drag** use the
55-point pair. **Dense** is an inspected 880-point redraw. **Wave** is an
inspected 400-segment redraw. **512** is the existing full redraw of one
parent and 512 children with Inspect closed. Lines count net production
changes, excluding tests. A2's alternating pointer samples produced no
measurable angle change, so its drag time is unavailable.

| Build | Of 36 | Lines | Pick | Bind | Drag | Dense | Wave | 512 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 8 | 0 | 2.89 | 12.48 | 7.95 | 22.21 | 2.66 | 4.14 |
| A1 | 34 | +561 | 3.83 | 11.95 | 8.13 | 29.81 | 4.13 | 3.82 |
| A2 | 34 | +514 | 3.98 | 12.11 | n/a | 30.94 | 4.33 | 3.93 |
| A3 | 35 | +622 | 4.06 | 11.83 | 7.93 | 17.89 | 3.00 | 3.99 |
| A4 | 35 | +506 | 5.28 | 13.14 | 8.29 | 31.93 | 4.79 | 3.81 |
| A5 | 35 | +648 | 4.18 | 12.00 | 8.95 | 29.76 | 4.32 | 3.80 |
| A6 | 35 | +504 | 4.75 | 12.73 | 8.37 | 24.46 | 4.04 | 4.04 |
| A7 | 35 | +567 | 6.34 | 12.82 | 8.88 | 28.85 | 4.09 | 4.51 |
| A8 | 36 | +556 | 4.82 | 18.29 | 11.81 | 32.37 | 4.34 | 3.76 |
| F1 | 32 | +495 | 4.22 | 13.21 | 9.10 | 32.31 | 2.86 | 4.25 |
| F2 | 33 | +661 | 3.25 | 15.63 | 9.50 | 30.82 | 2.81 | 4.13 |
| F3 | 32 | +856 | 4.37 | 11.85 | 8.24 | 16.81 | 2.59 | 4.13 |
| F4 | 32 | +560 | 3.51 | 12.16 | 8.49 | 26.17 | 2.73 | 4.06 |
| F5 | 31 | +778 | 3.11 | 12.29 | 8.72 | 26.06 | 2.80 | 4.46 |
| F6 | 32 | +648 | 6.07 | 12.75 | 8.94 | 30.34 | 2.70 | 4.55 |
| F7 | 33 | +595 | 5.24 | 14.82 | 10.52 | 36.94 | 2.69 | 3.92 |
| F8 | 31 | +711 | 5.55 | 12.13 | 8.59 | 23.03 | 2.78 | 4.55 |

Every 512-child median stayed below 8 ms. None of the valid pointer runs
kept the 95th percentile within the 8.33 ms frame budget. A3's drag p95
was 9.48 ms, A8's was 14.46 ms. F3 was fast on dense data but wrote after
removal. Prefer the implementation that preserves the intended owner
before optimizing a smaller timing difference.

## Where the designs differ

All eight Fable prototypes missed the same three additional cases in the
common run. They applied a sample on the removal frame, selected another
point after sorting with tuple keys, and lost an immediate child when two
siblings exchanged positions. The F rows below list further misses.
A missing selection and an edit that reached the wrong owner have different
consequences even when both count as one miss.

| Build | Design choice | Observed limitation | Own tests |
| --- | --- | --- | ---: |
| A1 | Keeps the forwarding record and a verified Source route. | Lost the immediate sibling and could not select the sorted tuple key. | 23 in 1.07 s |
| A2 | Binds while the helper is live, checks uniqueness at return. | Missed tuple keys. The quick drag did not start in the removal case. | 12 in 0.93 s |
| A3 | Watches store sites while picking and reuses the call path in the drawing loop. | Could not select a sorted tuple key. | 19 in 1.07 s |
| A4 | Defers writes while the selected scope can still produce a duplicate. | Could not select a sorted tuple key. | 14 in 1.19 s |
| A5 | Stages the binding and shares destination matching with inverse fill editing. | Applied one pointer sample after removal. | 17 in 1.18 s |
| A6 | Separates the current occurrence from the write destination. Shares the owner check. | Could not select a sorted tuple key. | 15 in 1.17 s |
| A7 | Verifies the selected use and resolves a changed definition against Source. | Could not select a sorted tuple key. | 13 in 1.18 s |
| A8 | Carries typed keys across both store paths and defers edits until matches have been counted. | Passed all 36. The 55-point drag median exceeded 11 ms. | 15 in 1.37 s |
| F1 | Compares instructions to relocate a call after a code change. Smallest production delta. | An old binding could still edit the prior input after a branch changed. | 27 in 1.74 s |
| F2 | Uses a per-pass record of stored results and checks writes against the latest selection. | No additional misses. | 27 in 1.71 s |
| F3 | Records keys during picking and follows call spans through Source edits. Fastest dense median. | An old binding could still edit the prior input after a branch changed. | 19 in 1.99 s |
| F4 | Indexes a container at the drawing site to trace its loop values. Reuses the fill helper in the dropdown. | An old binding could still edit the prior input after a branch changed. | 30 in 1.53 s |
| F5 | Associates stored values with item paths and follows the call through text edits. | A held drag crossed both a changed input and a changed tuple component. | 26 in 1.57 s |
| F6 | Validates a selection across redraws and compares normalized call text. | A held drag crossed tuple components. | 37 in 2.30 s |
| F7 | Checks the executed operand sequence and the destinations still reachable this pass. | No additional misses. | 29 in 1.93 s |
| F8 | Follows keyed items and matches calls by source tokens. | An old binding survived redirection and an edit landed before a late duplicate. | 37 in 1.45 s |

## What to carry forward

1. Use the native view identity to scope the drawing, then retain the
   producer's typed key in the existing recording. Keep the path used to
   find the drawing separate from the current input selected for editing.
2. Use A3's selective store observation as the starting point. Validate
   duplicate matches before committing a sample. Run the same held-input
   check on individual tuple components. F5 and F6 let a held edit of
   component 0 change component 1 from 0.5 to 0.5636.
3. Keep the verified forwarding path shared by picking, argument binding
   and helper returns. A renderer replacement can change which body ran
   while the view keeps its state. For code motion prefer a verified Source
   path over a numbered sibling. A2, A7 and A8 include compilation of source
   text during structural revalidation. Measure that cost separately before
   considering it on the render thread.
4. Keep the [existing ID format](../native/gui_prototype/src/identity.rs),
   solver and public API. The next performance problem is inspected redraws
   on dense data. Even the fastest median took more than two 120 Hz frames.

### Duplication to remove before integration

- A1–A3, A8, F1–F3 and F5–F8 repeat parts of the owner matching in
  [`inspect_fill_model._slot`](../meltygui/model/inspect_fill_model.py).
  The original handles a narrower set of bindings. A4–A7 demonstrate that
  it can be moved to the binding layer and extended. Share one rule for
  owners, keys, local slots, returned values and component paths.
- F1 and F2 recognize calls outside the live-frame or straight-line assumptions
  of [`_Scope.argument` and `_calls`](../meltygui/model/derivatives_model.py).
  F7 also finds argument instructions twice and checks literal values
  separately. Consolidate call boundaries, opcode handling and stale-source
  checks. F8 repeats the UTF-8 position conversion in `_Origins.element`
  because it needs offsets for whole calls. Extract that conversion for both.
- F1, F2, F5 and F7 report separate store recognition overlapping
  [`_row`](../meltygui/model/origin_model.py). Picking needs keys before
  the full recording exists. Share the recognition of each container and key.
  F5 also mirrors argument forwarding from [dispatch](../meltygui/core/runtime/dispatch.py)
  and the fast test for forwarding frames. Keep them in step with dispatch.
- F5's `Site.follow` repeats range shifting from [`_Sites.feed`](../meltygui/model/source_binding_model.py).
  A call can survive a changed literal inside it. Share the splice arithmetic
  and give the enclosing call its own validity check.

## Verification and limits

- Linux, Ryzen 9 7950X, CPython 3.12.3, RTX 4090, hidden GLFW/OpenGL.
  Each implementation ran 25 core cases, 10 additional checks and a
  separate tuple component check. The original passed 8 of 36. Each group
  runs in a fresh process, including GL setup. Together they took 2.35–3.66 s
  per candidate. The 360 agent-authored cases also passed on their own
  respective builds. Their timings are in the table.
- The common existing suite comprised 475 Inspect, style, identity and
  Source checks plus 133 window, event, edit, persistence and Source checks.
  A5 had one intermittent unraisable-exception failure in the recursive
  renderer test. It passed alone and the full 475 passed on repeat.
  All other final entries passed both groups on the first scored run.
  The window tests include simulated child surfaces. A physical multi-window
  gesture, other Python versions and wheel installation were outside the
  common comparison. Separate broader agent runs reported missing optional
  Torch, pytest configuration errors and intermittent editor or Source
  checks. This is focused coverage, with no release claim.
- Timings ran serially twice per implementation in forward and reverse
  order within each group, with four control runs. Each process retained
  three pick and bind samples, 36 changing redraws, 45 active pointer
  samples when available and 160 measured 512-child redraws following 25
  warmups. These are host timings. GPU completion and display latency are
  outside the timing interval. The machine was shared and small differences
  can reflect load.
- The prototype folders are `~/Desktop/melty-id-a1` through `a8` and
  `~/Desktop/melty-id-f1` through `f8`. From any of them run
  `.venv/bin/python examples/point_pair.py`. The comparison archive contains
  the source overlays, scripts, individual outcomes and timing samples.
