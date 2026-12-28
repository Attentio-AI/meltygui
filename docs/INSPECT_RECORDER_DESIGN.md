# Simplifying the Inspect recorder

27 December 2026. Six independent prototypes, two framework reuse reviews and a lead implementation. The first three rows in the table are controls from the [previous speed experiment](INSPECT_SHADOW_PERFORMANCE.md), timed again in this round.

The [editor settings experiment](INSPECT_EDITOR.md) follows the selected drawing back through a cached color table to its class settings. It also measures the cost of recording the code that runs after the click target.

## Recommendation

**Start with `variants/core` in the experiment kit.** This version uses one checkpoint at the end of an independent loop iteration. It kept the previous winner's speed in both normal views while removing 335 lines and six classes. Relative to the original shadow stack, the optimization now costs 216 additional lines, down from 551. The largest remaining function by branch complexity is the original `Recording.entry`.

The main reason to choose this version is where future changes go. The existing shadow handlers still define how arithmetic works. The loop code decides when to run them. An operation the fast path cannot recognize stays on the normal path. Adding a math function took one registration in the existing math table in a separate process. The resulting edit and derivative were correct.

The recommendation has a cost at higher density. The 6,400-segment waveform took 7.27 ms here, 6.77 ms in the previous winner, and 4.12 ms in the nearby-iteration design. That last version watches the call just before the selected one to recover the preceding point. It ties the picker's call counting to when the recorder changes mode. I would reconsider that tradeoff if very long curves dominate actual use.

## Code and performance

Times are median milliseconds per warm redraw with the inspector open. The final column gives waveform / helix at 16× density. Peak is the highest McCabe score of any function in the measured files. Over 10 counts functions above that score. Lower values suggest fewer independent paths to check. Scores are one indication of maintenance cost.

| Design | Lines | Classes | Peak | Over 10 | Wave | Helix | 16× wave / helix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shadow stack | 921 | 11 | 13 | 2 | 19.03 | 6.02 | 415.21 / 104.67 |
| Focused loops | 1,472 | 18 | 21 | 6 | 1.62 | 1.08 | 6.77 / 4.99 |
| Loop selection | 1,135 | 13 | 20 | 4 | 3.43 | 1.75 | 37.82 / 15.01 |
| Shared checkpoint | **1,137** | 12 | 12 | 1 | 1.59 | 1.05 | 7.27 / 4.09 |
| Drawing site | 1,094 | 12 | 21 | 5 | 1.51 | 1.06 | 9.54 / 5.35 |
| Single checkpoint | 1,104 | 12 | 20 | 5 | 1.77 | 1.06 | 9.53 / 5.07 |
| Nearby iteration | 1,183 | 12 | 15 | 4 | 1.44 | 1.28 | 4.12 / 4.08 |
| Linked assignments | 1,141 | 13 | 14 | 6 | 3.31 | 1.49 | 33.06 / 8.80 |
| Row snapshots | 1,192 | 15 | 14 | 3 | 2.23 | 1.28 | 20.83 / 5.65 |
| Block boundaries | 1,222 | 14 | 14 | 4 | 3.29 | 1.54 | 34.42 / 9.31 |

The smallest candidate, drawing site, saves 43 lines over `core`. Its loop recognizer scores 21 and its dense waveform took 9.54 ms. In `core`, every new or changed function scores at most 10. The extra divisions keep identifying a loop, checking dependencies, recording a row and selecting a call separate.

The count covers the drawing observer, inspection glue, origin recorder and any extra runtime files used by each candidate. Blank lines and comments count. Tests and the common 1,031-line `derivatives_model.py` are excluded. The previous focused design includes `loop_model.py`. The proposed version needs no additional runtime module, build step or public API.

## How the selected design works

A waveform needs the preceding point as well as the current point. A sorted cloud needs the earlier iteration that produced the exact point under the pointer. Both can be answered by remembering the inputs of an iteration and deferring the shadow arithmetic.

1. In `core/rendering/drawing.py`, `Drawing._observe` watches the normal geometry pick. When a target exists, it monitors calls locally in the function that drew it. `_path` and `_follow` match the call chain and count occurrences that emitted geometry. `gui_inspection.py` passes the selected code object and instruction offset to the recorder.
2. In `model/origin_model.py`, `_table` installs a special handler for eligible loops. `_row` recognizes an independent calculation followed by a drawing or a tuple store. `_independent` rejects calculations that read a previous iteration's result before assigning it. A trailing copy can preserve the preceding point. `_Loop.valid` checks the live binding before disabling instruction events.
3. `_Loop.checkpoint` saves the iteration inputs. In a drawing loop the most recent row suffices. For a tuple stored in a dictionary it indexes the actual tuple and its floating-point components by identity. A later read through a sort can find that row. Equal numbers alone do not establish ownership.
4. `_Loop.expand` feeds the saved inputs through the original opcode handlers. `Recording.live` and `note` handle object identity. The unchanged `_Origins` and `_recorded` adapter supplies the usual editable Source mapping.

### Framework reuse review

| Existing component | Decision |
| --- | --- |
| [Runtime dispatch](../meltygui/core/runtime/dispatch.py) | Call `dispatch.layout(code)` for positional, keyword-only and variadic parameter names. This removes duplicate flag and index arithmetic. Keep `dispatch.code` for hotswap-aware function identity. |
| [Error pins](../meltygui/model/error_pin.py) | Adapt the per-code ownership pattern. Use `id(code)` and retain each active code object. Owners share observation until the last closes. Pin callbacks and return-only observation are specific to errors. |
| [Live callers](GUI_PROTOTYPE.md#live-python-callers) | Keep the framework's existing caller scheduling and cache invalidation, including the selected view's bypass of independent native execution. No extra redraw loop. |
| [Source references and expression solving](SOURCE_BINDINGS.md) | Keep literal locations, stale checks, dictionary owners, tuple replacement, differentiation and inverse edits in their existing modules. No additional solver or value wrapper. |
| [Layout tracing](../meltygui/core/styling/layout_trace.py) and [native source layout](../native/source/src/layout.rs) | Useful for locating written expressions. The parser treats a lambda as opaque in partial mode and rejects nested definitions. The [helix](../examples/point_pair.py) has both. Static spans also cannot identify the iteration that produced a sorted object. Keep runtime evidence for these cases. |

### What the other six designs bought

- `sites` and `sparse2` both use a completed iteration and the old handlers. They have the smallest overall footprint. Their selection and recognition logic concentrates more decisions in a single function.
- `plainloop` reconstructs the body at the chosen call and records the nearby iteration. It was fastest on the waveform at both densities.
- `links` defers complete statements and connects their reads to previous writes. It applies more broadly than a loop recognizer but still does work per statement.
- `row` records entered blocks and takes a snapshot of locals for each row. It can resolve a read from an earlier row or a container.
- `blocks2` works at control-flow boundaries. It only changes the origin recorder, leaving the more expensive drawing observer in place.

## What was verified

All seven new candidates matched the reference on the common output comparison. Each made 29 right-click edits, preserved the earlier value after reassignment, passed both mouse drags, and tracked the changing input on 135 frames per drawing. The sorted point's gradient agreed with finite differences within 1.3 × 10⁻⁹. Two additional idle frames caused no extra body runs. The existing three standalone misses and four empty control probes remain.

Three exercises helped distinguish the maintainable designs.

- **One new operation.** `extend.py` registers `math.tanh` with its slope before the derivative module loads. The drawing imports it as `ease`. All candidates obtained the correct derivative of `200 * ease(gain)` and changed only the selected dictionary entry to reach 120 px. The proposed recorder saw 109 events on this 96-row case, versus 2,318 on the reference.
- **Same code, different files.** `ownership.py` armed one recorder with two separately compiled, equal code objects. Only `core` exposed the second function's fields and changed the selected literal in its file. The others omitted those fields. Every design handled the separate case of two recorders sharing one code object and released its monitoring slot.
- **Changing a binding.** `boundary.py` replaces a supported math function with an ordinary Python helper while the popup is open, then restores it. The helper ran only for the three actual rows. The unsupported calculation disappeared and returned when the original function came back. Additional checks covered the previous point and first row, sorted outputs, and replacing live owners under an open popup.

### Measurements and limitations

Linux, Ryzen 9 7950X, RTX 4090, CPython 3.12.15, hidden GLFW/OpenGL test host. These are CPU frame times. Sources were preloaded. Normal runs used 400 signal segments and 55 points. Dense runs used 6,400 and 880. The normal timing and changing-data probes ran in three separate processes per design. Static redraws used 4 warmups and 21 measurements. Changing inputs used 4 warmups and 41 measurements. The table reports the median of each run's median or p95. Opening is the first inspected frame after the pick. It excludes the pick itself.

| Archive folder | Opening wave / helix | Warm p95 wave / helix | Changing wave / helix | Full redraw, 512 children | Focused suite |
| --- | ---: | ---: | ---: | ---: | --- |
| `gold` | 23.98 / 8.42 | 30.76 / 6.75 | 19.01 / 6.12 | 3.27 | 136 passed in 1.20s |
| `oldfocus` | 6.02 / 3.66 | 1.69 / 1.37 | 1.78 / 1.21 | 3.16 | 136 passed in 1.17s |
| `oldsample` | 7.95 / 4.10 | 3.54 / 1.88 | 3.56 / 1.84 | 3.59 | 136 passed in 1.17s |
| `core` | 6.01 / 3.89 | 1.77 / 1.11 | 1.80 / 1.20 | 3.58 | 139 passed, 18 warnings in 1.25s |
| `sites` | 6.09 / 4.25 | 1.62 / 1.37 | 1.71 / 1.20 | 3.11 | 136 passed, 9 warnings in 1.36s |
| `sparse2` | 5.94 / 3.17 | 1.86 / 1.11 | 1.91 / 1.19 | 3.21 | 136 passed, 9 warnings in 1.36s |
| `plainloop` | 6.08 / 4.11 | 1.47 / 1.34 | 1.52 / 1.31 | 3.24 | 136 passed in 1.31s |
| `links` | 7.75 / 3.62 | 3.62 / 1.54 | 3.42 / 1.57 | 3.35 | 147 passed in 1.18s |
| `row` | 6.75 / 3.64 | 2.61 / 1.45 | 2.45 / 1.34 | 3.92 | 137 passed, 7 warnings in 1.12s |
| `blocks2` | 8.09 / 3.65 | 3.89 / 1.57 | 3.59 / 1.64 | 3.26 | 136 passed, 18 warnings in 1.15s |

The density column in the first table uses the first sweep for each design, with 2 warmups and 11 measurements at each size. Two more sweeps of `core` put dense waveform medians between 7.18 and 7.42 ms across all three runs. The 512-child control uses the existing benchmark with the popup closed, 25 warmups and 160 frames. Its timings fluctuate on a shared machine. The measurements do not establish a significant difference in ordinary redraw cost.

The focused suites overlap. The independent tester ran the 10 origin tests on an isolated copy of `core` in 0.41 s. The full focused run for that version emitted 18 native cleanup warnings about objects being dropped on another thread. Similar warnings occurred in earlier experiments. The original Studio cover test retries a host initialization failure. That test-host issue remains open.

The loop shortcut targets CPython 3.12. It assumes independent arithmetic with stable inputs during an iteration. A closure or user-defined operation mutating an apparent invariant is outside the evidence here. Loops with exception tables, unsupported control flow or accumulating assignments generally retain the original cost. Storing many tuple outputs also retains their identities for the current recording. This pass did not measure sustained memory use or establish portability to other interpreter versions.

The companion archive `Inspect-recorder-design-2026-12-27.zip` includes the reference, all overlays, test probes, measurements and the scripts that generate the two CSV tables. Start with `variants/core` and the included README. The shared checkpoint implementation was integrated into MeltyGUI after this comparison. See [right-click inspection](GUI_VIEW_GUIDE.md#right-click-inspection).
