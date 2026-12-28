# Faster Inspect with the shadow stack as reference

27 December 2026. This follows the [path discovery comparison](INSPECT_PATH_DISCOVERY.md). Eight agents built independent variants, four using Fable 5.2 and four using GPT-6.3 Astra. The lead built two more. All started with the same shadow stack. These are experiments. The application's normal Inspect behavior is unchanged.

The [recorder design comparison](INSPECT_RECORDER_DESIGN.md) revisits this
recommendation with seven simpler implementations and two reviews of
existing framework code.
## Recommendation

**Use focused loops as the starting point for integration.** In the [waveform](../examples/scroll_call.py), an inspected redraw fell from 18.75 to 1.67 ms. In the [sorted helix](../examples/point_pair.py), it fell from 5.99 to 1.06 ms. The median stayed under 8 ms on both examples at 16 times the original sample count. The reference behavior survived all the checks below.

There is still a cost. With the popup closed, the same prototype took 0.21 and 0.17 ms respectively. With it open, the first drawing after the pick took 5.93 and 3.99 ms. The fastest warmed waveform was **path replay** at 1.33 ms, but it spent 30.41 ms on that first drawing and 91.50 ms on the dense helix.

I would keep **sparse replay** as a second candidate. It handles more general control flow without recognizing a whole loop in advance. It was close on the two normal drawings. Its main limit was the dense waveform.

## What made the difference

The reference processed 20,589 instruction callbacks for one 400 px waveform redraw. The user needed the values behind one selected segment. Most intermediate points had already been replaced by the time Python drew it.

The focused prototype changes three parts of that path, all in the archive's `variants/focus/meltygui/` folder.

1. `core/rendering/gui_inspection.py` passes the picked code object and instruction offset to the recorder. The opening pass still finds the drawing using geometry. On subsequent redraws, `Drawing._observe` in `core/rendering/drawing.py` monitors calls locally in that function. It checks the live caller chain, counts calls that emitted geometry and runs the popup at the selected occurrence.
2. In `model/loop_model.py`, `plan` groups supported stretches of arithmetic in inner loops. `_Latest` retains the inputs needed for the current and previous points. `_Producer` records the identity of a tuple and its components after the actual container write. That lets a point survive the second loop's depth sort. Equal coordinates alone cannot identify an owner.
3. In `model/origin_model.py`, the recorder disables redundant events. A read expands the needed calculations through the reference arithmetic handlers. Other instructions use the existing shadow interpreter. The inspector still receives editable [Source bindings](SOURCE_BINDINGS.md) from the live drawing. No drawing is called a second time to discover the calculation.

The fast path is deliberately narrow. It targets CPython 3.12. It leaves functions with exception tables and unrecognized loop shapes on ordinary recording. Reordered calls can still change the selected ordinal. An earlier value in a mutable object cannot always be recovered from its current contents. The independent-loop optimization assumes the inputs it treats as invariant stay stable for that loop. A separate user-defined operation with side effects can violate that assumption.

## Results

Times are milliseconds on a Ryzen 9 7950X with an RTX 4090, Linux, CPython 3.12.15 and the hidden GLFW/OpenGL host. The warmed columns show median / p95. The opening columns show the median first inspected frame after the pick, measured separately with changing inputs. These are CPU frame timings. They exclude display scanout.

| Approach | Built by | Wave warm | Helix warm | Wave opening | Helix opening |
| --- | --- | ---: | ---: | ---: | ---: |
| Shadow stack | Control | 18.75 / 29.94 | 5.99 / 6.48 | 24.14 | 9.43 |
| Focused loops | Lead | 1.67 / 1.87 | 1.06 / 1.40 | 5.93 | 3.99 |
| Path replay | Fable | 1.33 / 1.52 | 4.34 / 4.78 | 30.41 | 10.11 |
| Sparse replay | Fable | 1.91 / 2.77 | 1.20 / 1.89 | 6.40 | 3.58 |
| Demand slice | Fable | 2.38 / 2.70 | 1.44 / 1.56 | 7.72 | 3.58 |
| Loop selection | Astra | 3.37 / 3.48 | 1.73 / 1.77 | 8.06 | 4.29 |
| Store history | Astra | 4.32 / 4.61 | 1.82 / 1.93 | 9.35 | 4.86 |
| Deferred assignments | Lead | 6.08 / 6.30 | 2.13 / 2.36 | 10.78 | 4.69 |
| Fused operators | Fable | 6.91 / 7.51 | 3.03 / 3.61 | 16.69 | 12.61 |
| Specialization | Astra | 7.41 / 19.49 | 2.71 / 3.01 | 13.56 | 5.51 |
| Native recorder | Astra | 8.72 / 22.01 | 3.50 / 4.60 | 13.53 | 6.12 |
| Earlier inspector | Control | 1.98 / 2.12 | 0.81 / 0.87 | 6.31 | 2.20 |

The earlier inspector is a cost comparison. It made only two of the original edits and did not expose the selected point's coordinates. The ten new variants and the reference each made all 29 right-click edits. The approach and model varied together, so these measurements compare implementations.

### More samples at the same canvas size

One additional run per listed approach. The three medians in each cell correspond to 1×, 4× and 16× density. The wave has 400, 1,600 and 6,400 signal segments. The helix has 55, 220 and 880 points. All displayed fields agreed with the reference at each density.

| Approach | Wave, ms | Helix, ms |
| --- | ---: | ---: |
| Shadow stack | 19.02 / 84.61 / 444.16 | 5.93 / 22.95 / 105.14 |
| Focused loops | 1.69 / 2.65 / 6.62 | 1.09 / 1.67 / 6.12 |
| Path replay | 1.40 / 2.47 / 7.83 | 4.31 / 15.64 / 91.50 |
| Sparse replay | 1.99 / 5.01 / 17.49 | 1.25 / 2.15 / 6.74 |
| Demand slice | 2.40 / 5.62 / 21.01 | 1.50 / 2.83 / 9.93 |
| Loop selection | 3.50 / 10.81 / 38.77 | 1.73 / 4.16 / 15.84 |

### What each experiment tried

| Folder | Implementation and tradeoff |
| --- | --- |
| `focus` | Follows the selected native call, combines independent loop operations and expands the required rows by identity. Narrower coverage of Python loop shapes keeps common drawing work small. |
| `tape` | Defers balanced sequences of assignments and carries previous versions when a name is reused. It still visits more stores and observes calls throughout the drawing. |
| `arena` | Sparse replay records locals at branches, repeated stores and container writes. It reconstructs the stretches needed for the selected result. Globals and some container reads can change before replay. |
| `trace` | Records a whole execution, then watches branch decisions and only the blocks needed on the last matching path. A different path can cost another whole run and temporarily hide fields. |
| `slice` | Saves locals on entry to each visited block. Walks backward from the selected values, then applies the existing handlers to just those visits. The block analysis has to stay aligned with the handlers. |
| `fusion` | Generates a Python function for a block from recorder templates and binds operands to local slots. Compilation has a first-use cost. It assumes ordinary arithmetic has no hidden mutations. |
| `stores` | Groups numeric assignments and indexes escaped results by identity. Keeps ordinary tracing for unsupported operations. |
| `sample` | Snapshots independent iterations and resolves the selected output after sorting. Keeps a snapshot per producing iteration until the recorder resets. |
| `specialize` | Compiles the recorder with Cython and groups consecutive loads. It reduces median cost but the waveform tail still exceeds the frame budget. |
| `native` | Uses a CPython extension for predecoded instruction dispatch and delegates uncommon operations to Python. Still constructs much of the reference graph on each redraw. |

## How closely the prototypes match

- The same 36 cases and one supplemental previous-value case ran against every implementation. The comparison checked names, values, the exact changed source or live owner, the branch switch, idle body counts, predicate calls and cleanup. The three standalone `derivatives()` misses and the four empty control probes from the first experiment remain. No variant was credited for hiding a row to get faster.
- Separate mouse drags changed the stock float from 2.5 to 2.75 and a calculated span from 50 to 55 px. Only the selected channel's gain moved, from 0.5 to 0.55.
- The helix gradient matched independent renders at yaw ±0.00001 around 0.32. The largest absolute error in horizontal position, vertical position or depth per radian was about 1.25 × 10⁻⁹.
- Each variant followed changing gain and the frontmost point across 135 frames per drawing. Additional checks changed the cloud's data in place, reopened on another point, replaced equal-valued dictionary owners and followed a recurrence through 30 iterations. The independent tester checked the focused prototype's previous and current point in a four-row drawing with changing branches and offsets.
- The comparison used preloaded Source documents. Cold file loading, debugger coexistence, sustained memory use, other Python versions and arbitrary PyTorch workloads remain open. In particular, a profiling hook interfered with instruction recording in a diagnostic run. The timings above used no profiler.

### Reproduction and checks

The companion archive `Inspect-shadow-speed-2026-12-27.zip` contains the original shadow stack under `gold/`, ten source overlays, the comparison and summary scripts, and the measurements. The README gives setup and run commands. No new public name or runtime dependency was added to the main application.

The changing columns below report median redraws with input changes on every frame. The 512-child control is a full redraw with Inspect closed, median / p95, using 25 warmups and 160 frames with pixel, checksum and body-count checks. The test suites overlap. The earlier inspector row has no separate test count in this round.

| Folder | Wave changing | Helix changing | 512 children | Focused suite |
| --- | ---: | ---: | ---: | --- |
| `gold` | 19.82 | 6.26 | 3.47 / 4.68 | 136 passed in 1.05s |
| `focus` | 1.77 | 1.24 | 3.38 / 4.67 | 136 passed in 0.98s |
| `trace` | 1.53 | 4.59 | 3.26 / 4.03 | 139 passed in 1.32s |
| `arena` | 2.13 | 1.37 | 3.33 / 3.60 | 148 passed, 18 warnings in 1.15s |
| `slice` | 2.58 | 1.62 | 3.73 / 5.12 | 143 passed, 9 warnings in 1.10s |
| `sample` | 3.60 | 1.83 | 3.22 / 3.84 | 136 passed in 1.30s |
| `stores` | 4.52 | 1.96 | 3.17 / 3.62 | 136 passed, 18 warnings in 1.27s |
| `tape` | 6.26 | 2.25 | 3.40 / 4.21 | 136 passed in 1.28s |
| `fusion` | 6.99 | 3.13 | 3.29 / 4.18 | 138 passed, 9 warnings in 1.23s |
| `specialize` | 7.86 | 2.89 | 3.35 / 4.31 | 136 passed in 1.28s |
| `native` | 8.80 | 3.55 | 3.25 / 3.52 | 136 passed in 1.30s |
| `plain` | 2.09 | 0.82 | 3.17 / 3.51 | — |

Each warmed cell aggregates three separate processes. Static runs used 4 warmup frames and 21 measured redraws. Changing runs used 4 warmups and 41 measured redraws. The report takes the median of the three medians and of the three p95s. The density sweep used 2 warmups and 11 measured frames per size. Small differences on the shared machine are inconclusive.

The order of the GL tests matters. Running the origin tests before live-caller tests caused four scroll pixel assertions to fail on both the reference and the variants checked that way. The comparison order in the README passed. Some runs also reported native cross-thread cleanup warnings. The reference cover test retries an initial host failure. These test-host issues remain unresolved. The standalone comparison scripts use a disposable copy of the cover function and no retry.
