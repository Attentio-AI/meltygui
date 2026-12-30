# How much of Inspect belongs to the runtime?

29 December 2026. Sixteen independent GPT-6.3 Astra prototypes started from the same integrated Inspect implementation. Each got the same behavior brief and chose its own architecture. The numbers below identify this round only.

**Use 06 to define the behavior and 12 as the starting point for a smaller implementation.** All sixteen could edit a completed Python calculation without a window. The most revealing difference was whether the same edit stayed safe when a parent object changed.

## One edit, two answers

In ordinary Python, a helper multiplied a gain by 40 and its caller added 1. The gain came from `settings['inner']['shared']['gain']`. All sixteen moved the answer from 21 to 31 and back by changing the gain from 0.5 to 0.75 and back. The helper ran once. Prototype 06 made the chosen input explicit with an experimental extension of the existing API.

```python
fields = derivatives(predict, settings)
fields.assign('return', 31., through='gain')
```

Next I replaced `settings['inner']` with a shallow copy. Its child and the number inside it remained identical. I treated replacement of any owner on the selected path as ending the old edit. That is a conservative choice for aliases. A fresh press or a new call must still work.

**12 gave different answers for the same path.** Its popup stopped the drag at 0.53. A caller holding the previous calculation could still write 0.75. In `inspect_state_model.py`, `_Children.address` keeps every parent. In `source_binding_model.py`, `_ItemRef.value` walks back to the final owner and checks only that object. The two paths can disagree. Ten prototypes protected the popup while still accepting the old calculation. Only 06, 11, 13 and 16 protected both paths. Of those, only 06 also passed the full 3.12 interaction set.

## Where the complexity belongs

- **Execution identifies the occurrence.** In 12, `occurrence_model.Pass` collects evidence for the selected use and for the drawing behind it. `origin_model.Recording.observe_stores` keeps watching stores after expensive arithmetic tracing stops. A first match remains provisional until the producer returns. The renderer can then ask for a unique result. Changing the local name or paint order no longer decides which item is selected.
- **Bindings own the write.** Keep 12's `Selection` close to `Bindings`. Extend the existing live reference with 13's parent check. A nested row and a return value should consume that same check. Keep the selected occurrence separate from the input to change. All the dots in Point Pair can share one camera.
- **The scheduler orders work.** A fold reads a completed calculation. A real change needs current evidence before writing. In 12, `Inspection.input` still infers editing from drags, text and keys. In 06, `Selection.defer` can request a new calculation for a proposed write. That is the part of 06 worth studying before making the popup thinner. 06 still consults the collection view for the chosen input. Keep the authority to accept a write in bindings.
- **Decode a Python instruction once.** In 12, the loop reader, recorder, derivatives and call-site reader separately interpret fused local operations. The existing recorder's handlers act on a live stack. The other consumers need static instructions with their original offsets. Prototype 15's `logical()` lets them share one description. This avoids having to keep four interpretations in sync.

Prototype 12 shrank `drawing.py`, `gui_inspection.py`, `inspect_state_model.py` and `inspect_view.py` by 152 lines combined. Its total runtime still grew by 145 lines. Every prototype grew the framework. That distinction matters when judging how much complexity actually went away.

## What the real renderer exposed

All variants, including the original, missed the drawing on CPython 3.13.12. The popup fell back to `draw_cloud`. The Cython 3.2.4 binding exposes a Cython function where `Drawing._before` expects a method descriptor. A substitute drawing sink skips that boundary entirely.

In a separate process I changed the type recognized by that check to the actual type of `_DrawList.add_circle_filled`. All 16 then passed the programmatic reversal, pointer reversal and reorder before binding. The original still missed all three. A production fix needs to recognize both binding forms safely. The diagnostic only exercised this drawing method on 3.13.

**A small combination worked in isolation.** I ran 12 with 13's `_ItemRef.__init__`, `_parents` and `value`, plus the method-type diagnostic on 3.13. It passed all 50 common cases, the four extra ownership cases, 630 existing tests and all 12 local checks for that prototype. Its 512-child redraw was 4.04 ms. Dragging took 8.51 ms median and 10.37 ms p95. Dense redraw took 19.27 ms. This leaves performance work for a 120 Hz drag and still leaves two places checking owner paths. This combination is separate from the independent results.

## Independent results

The 50 common cases comprise 36 earlier identity cases, 11 review cases on 3.12.3 and three real Point Pair cases on 3.13.12. The **Plain** column adds three separate checks for editing and reversal, replacing a leaf owner, and replacing a parent while sharing the leaf. **Parent** is a fourth check using a custom inspector with `draw_any`. A held edit should stop and a fresh press should succeed. “Followed” means the drag continued through the replaced parent.

| Build | Of 50 | Plain | Parent | Net runtime lines | 512 | Drag | Drag p95 | Dense |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Original | 36 | n/a | followed | 0 | 3.59 | 7.35 | 22.82 | 17.27 |
| 01 | 46 | 2/3 | stopped | +218 | 3.68 | 8.38 | 10.49 | 18.95 |
| 02 | 45 | 2/3 | stopped | +240 | 3.91 | 8.80 | 10.98 | 18.47 |
| 03 | 46 | 2/3 | stopped | +256 | 3.57 | 8.12 | 9.53 | 18.39 |
| 04 | 47 | 2/3 | followed | +153 | 3.68 | 8.17 | 11.41 | 18.64 |
| 05 | 46 | 2/3 | stopped | +241 | 3.87 | 7.87 | 9.67 | 16.96 |
| 06 | 47 | 3/3 | stopped | +342 | 4.54 | 8.23 | 10.04 | 18.92 |
| 07 | 47 | 2/3 | followed | +220 | 3.92 | 7.72 | 9.18 | 18.23 |
| 08 | 47 | 2/3 | stopped | +314 | 3.91 | 8.45 | 10.24 | 18.75 |
| 09 | 45 | 2/3 | stopped | +275 | 3.75 | 8.72 | 10.70 | 19.13 |
| 10 | 46 | 2/3 | stopped | +205 | 4.45 | 8.05 | 9.85 | 18.18 |
| 11 | 46 | 3/3 | stopped | +239 | 3.83 | 8.04 | 9.95 | 19.02 |
| 12 | 47 | 2/3 | stopped | +145 | 3.89 | 8.01 | 9.32 | 18.56 |
| 13 | 46 | 3/3 | stopped | +266 | 3.54 | 7.80 | 10.65 | 16.87 |
| 14 | 45 | 2/3 | stopped | +250 | 4.07 | 8.29 | 10.33 | 18.75 |
| 15 | 47 | 2/3 | stopped | +190 | 4.01 | 8.21 | 10.05 | 19.43 |
| 16 | 46 | 3/3 | stopped | +241 | 3.51 | n/a | n/a | 17.64 |

All 16 tracked the renamed integer key, tuple keys and the intended later batch. All brought application body runs from one on popup invalidation and two on fold expansion to zero. Six passed all 47 cases on 3.12. Nine others failed to start the quick drag before the removal. For 02, the input menu was unavailable in that case. Its fresh press after owner replacement also failed. The tuple check on 09 and 14 stopped at the input menu. These incomplete gestures provide no evidence of a wrong write. 16 produced no sustained motion in the timing run.

## Measurement and reproduction

The control and each prototype passed the same 497 focused tests and 133 supporting tests. The agents' 227 additional checks passed in their respective trees. Each local suite took 0.69–1.09 s in pytest. Per tree, the review harness took 0.99–1.18 s including startup, the 3.13 cases 0.97–1.28 s, the plain checks 0.23–0.27 s and the held-parent check 0.73–0.96 s. The initial runs for 07 and the combination reported pytest warnings. Both reruns passed with no warnings reported.

Times are CPU milliseconds on Linux with an RTX 4090 and hidden OpenGL windows. Independent entries pool two passes in opposite order. The combination ran separately. The 512 column is the median of 320 full redraws with one parent and 512 children, Inspect closed. Drag uses 90 moving pointer samples on the 55-point pair. Dense uses 72 inspected redraws of 880 points. Short runs and occasional long frames limit fine rankings. These timings exclude GPU completion. Other backends and a full 3.13 suite remain untested.

The isolated prototypes live in `~/Desktop/melty-live-01` through `melty-live-16`. Run `.venv/bin/python examples/point_pair.py` inside one. Inspect a dot on the right, choose `yaw` beside `x`, drag until the depth order changes and reverse before release. The harness lives in `melty-live-control/comparison`. The accompanying archive contains the source overlays, diffs, scripts, raw samples and case-by-case results. No experimental runtime is loaded by the regular app.
