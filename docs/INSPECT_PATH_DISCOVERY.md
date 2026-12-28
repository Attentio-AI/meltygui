# Following the Python path behind Inspect

Experiment on 27 December 2026. Four Fable 5.2 and four GPT-6.3 Astra agents each built a different prototype from the same `meltygui-inspect-geometry` starting point. Each agent tested a distinct design, so model effects cannot be separated from design choices. The prototypes are isolated from the running application.

The [speed comparison](INSPECT_SHADOW_PERFORMANCE.md) follows up with ten
prototypes that preserve the shadow stack's measured behavior. It includes
changing inputs, larger drawings and first-frame timings.
## What worked

**The strongest evidence came from the point cloud.** Right-clicking a circle in [Point Pair](../examples/point_pair.py) originally returned an empty mapping. The shadow stack followed point 40 from the projection loop into a dictionary, through a depth sort, and back out of the drawing loop. It found how that point moves with yaw. This is harder than recovering the default arguments of the drawing function.

| Change per radian of yaw | Inspect | Central difference from two renders |
| --- | ---: | ---: |
| Horizontal position, px | −92.326467505 | −92.326467504 |
| Vertical position, px | 2.021300545 | 2.021300544 |
| Depth | −0.103195370479 | −0.103195370482 |

The probe picked the frontmost point of `helix(0)` in a 500 × 360 view. It checked the selected coordinates, evaluated their gradients by the original yaw binding, then redrew the same point at yaw 0.32 ± 0.00001. The largest absolute difference was about 1.25 × 10⁻⁹. The gradient here is local to the selected point. Visibility and draw order can change under larger edits.

**My recommendation is to prototype a combination next.** Use backward slices to keep provable fields on the first ordinary Python call. For right-click Inspect, record the branches taken by the selected code during the scheduled drawing pass. Retain a distinct definition for each write that a result depends on. Use the shadow stack as the reference for following values through containers. Its per-instruction cost makes it expensive to run on every drag frame. The combination has yet to be measured.

## Why the baseline drops fields

The planner in [derivatives_model.py](../meltygui/model/derivatives_model.py) scans bytecode in address order. At the first jump or jump target, `_plan` clears its operand stack and sets `stores` to `None`. It stops collecting local definitions for the rest of the scope. A single untaken guard can therefore hide independent assignments on either side. The differentiator never receives those expressions.

There are two different kinds of missing information. A guard that returns early can leave only one possible definition at a drawing. Static analysis can often prove that. If two live branches assign the same number from different places, the final value alone cannot identify its owner. A condition can also be overwritten, or evaluating it again could repeat an input event. For those cases the drawing pass can supply the missing evidence.

## Common comparison

An edit scored only when it reached the intended source literal or live dictionary entry. The runner compared disposable source text or the values of both channels. A visible row alone earned no credit. Each column counts cases. The last column is a separate check outside the 32.

| Approach | Agent | View edits / 8 | Path edits / 21 | Direct / 3 | Total / 32 | Earlier value after reassignment |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Baseline | — | 1 | 1 | 0 | **2** | Omitted |
| Shadow stack | Fable | 8 | 21 | 0 | **29** | Yes |
| Value versions | Astra | 8 | 18 | 0 | **26** | Yes |
| Branch edges | Fable | 8 | 16 | 0 | **24** | Yes |
| Basic blocks | Astra | 8 | 15 | 0 | **23** | Omitted |
| Local writes | Fable | 6 | 16 | 0 | **22** | Yes |
| Hybrid | Astra | 6 | 15 | 1 | **22** | Omitted |
| Guarded paths | Astra | 6 | 10 | 2 | **18** | Omitted |
| Backward slices | Fable | 4 | 11 | 3 | **18** | Omitted |

- **View edits** included the [Style Studio cover](../examples/style_studio.py) unchanged and with an early return before or after its locals, the stock [float label](../meltygui/view/common/value_view.py), helix yaw, [waveform gain](../examples/scroll_call.py) and [scroll track inset](../examples/linked_scroll.py) at 360 and 560 px. The track used a small stand-in for its alignment data. The waveform used a literal input tuple. These eight edits exercise five views.
- **Path edits** included both sides of equal-valued branches, an overwritten flag, a second equal local, conditional expressions, short circuits, an opaque predicate, repeated calls, reassignment, loop accumulation, a changing dictionary key, and changing the branch with the popup open. The opaque predicate ran once per drawing body in every variant.
- **Direct calls** used ordinary `derivatives()` without a preceding click. They tested equal literals behind a guard, a calculation with an early return, and alternating flags that select equal dictionary entries. A first call with missing fields failed the case.
- **Earlier value** computed `span` from the left gain and then rebound `gain` to the equally valued right entry. Editing `span` had to change the left entry. Four variants succeeded. The others omitted the result.

The comparison found no wrong-owner writes in the scored cases. This only covers the specified inputs. In particular, it does not settle changes to a calculation after an outside source edit, ownership of temporary containers, or the behavior of large edits that cross branches.

### What the scores leave out

The button, tab, Boolean control and dropdown **still returned empty mappings** at the four additional click locations in every prototype. These are separate visibility probes. Each popup opened. Inputs such as measured text, style attributes, globals and framework-provided geometry still need meaningful origins. Treating a field as a fixed input can preserve other derivatives, but cannot make that field editable.

The normal mouse path was tested separately. All eight variants let a drag of the selected span change it from 50 to 55 px, moving the right gain from 0.5 to 0.55 and keeping the left at 0.5. Seven also let the stock number label update its caller's literal from 2.5 to 2.75. Backward slices left that label empty. The file checks verified the saved text. A file-backed edit becomes visible in the drawing when the changed definition runs.

### What each approach contributes

| Archive folder under `variants/` | How it recovers the calculation | Limit exposed by the comparison |
| --- | --- | --- |
| `stack` | Mirrors the operand stack of selected functions. Tracks fresh objects through containers by identity, propagates known math operations and treats some unknown operands as fixed. | Only variant to pass both short circuits and the dynamic dictionary key. Expensive on long paths. Untraced calls still use the old planner. |
| `versions` | Captures executed instruction offsets and associates reads with individual writes. Caches the decoded plan. | Covers the accumulator and both dictionary ternaries. The trace has a 16,384-instruction budget and cannot recover earlier contents of mutable mappings. |
| `edges` | Records branch and jump destinations. Reconstructs the instruction path without rerunning the drawing. Carries earlier definitions through loop updates. | Covers both scroll insets but misses the dictionary ternaries. A first direct call arms a watch for later calls. |
| `blocks` | Precomputes basic blocks. Records line entries and supplements them with branch destinations for hidden entries. | Finds both scroll insets. Misses the previous value and loop accumulator. Declines functions with exception tables. |
| `locals` | Records executed stores and the writes read by each expression. Disables other instruction callbacks after their first visit. | Recovers the earlier gain and accumulated value. A store alone gives too little information about some conditional expressions. |
| `hybrid` | Resolves simple definitions statically. Watches the latest stores only for ambiguous code. | Can keep an independent calculation on a first call. Loses earlier values consumed before a later assignment. |
| `paths` | Intersects possible routes, evaluating supported stable scalar guards and known framework event snapshots. | Works without a recorder for two direct cases. Opaque predicates and overwritten guards remain ambiguous. |
| `slices` | Works backward from a read, ruling out impossible definitions and rejecting stale operands. | Best first-call coverage. Unknown event methods still hide the float value and cloud defaults. |

These variants also differ in binding support. For instance, [draw_float](../meltygui/view/common/value_view.py) passes lambdas to `number`. Preserving the earlier arguments across `MAKE_FUNCTION` and locating them in Source mattered independently of which branch ran. The scores measure the complete prototypes, so differences cannot all be attributed to the tracing mechanism.

## Cost and verification

The table reports milliseconds on CPython 3.12.15, Ryzen 9 7950X, NVIDIA RTX 4090, Linux GLFW/OpenGL. Cover and float show medians. Helix, waveform and full redraw show median / p95.

| Approach | Guarded cover | Float label | Helix | Waveform | 512 children, full redraw |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0.52 | 0.60 | 0.82 / 0.84 | 1.95 / 1.97 | 3.34 / 4.86 |
| Shadow stack | 0.80 | 0.82 | 6.17 / 7.26 | 18.74 / 29.33 | 3.35 / 3.69 |
| Value versions | 0.64 | 0.68 | 1.56 / 1.58 | 4.23 / 4.50 | 3.33 / 4.23 |
| Branch edges | 0.64 | 0.67 | 0.95 / 0.98 | 2.61 / 3.15 | 3.48 / 4.71 |
| Basic blocks | 0.62 | 0.63 | 0.96 / 0.97 | 2.93 / 2.95 | 3.17 / 3.41 |
| Local writes | 0.86 | 1.10 | 2.21 / 2.38 | 4.92 / 5.16 | 3.55 / 4.68 |
| Hybrid | 0.64 | 0.67 | 1.11 / 1.17 | 2.73 / 2.96 | 3.55 / 4.29 |
| Guarded paths | 0.62 | 0.62 | 0.85 / 0.88 | 2.00 / 2.06 | 3.16 / 4.02 |
| Backward slices | 0.62 | 0.54 | 0.85 / 1.02 | 2.05 / 2.13 | 3.59 / 4.87 |

The first four columns include the open popup and the fields it actually displayed. The hidden host invalidated the target and ran a frame, discarding four warmups and measuring 21 redraws. The baseline did much less work and often displayed nothing. The separate 512-child benchmark used 25 warmups and 160 frames with no inspector, checking body counts, checksums and pixels. It measures CPU submission. Small differences between serial runs on a shared machine are inconclusive. Two extra idle frames per hosted case produced no additional body runs.

In a separate lifetime probe, the branch-edge recorder released its monitoring slot on Escape. Calling `derivatives()` directly returned an empty mapping on the first call and retained a slot. The second call correctly edited the selected equal literal. An unowned watch expires after 256 unread calls to that function, so a function never called again can retain the slot. Explicit release cleared it. The other variants left no monitoring slot occupied at the end of the comparison.

Focused checks included the inspector, live callers, drawing selection, derivative views, Source bindings, context menus and each variant's tests. Counts overlap across variants.

| Approach | Focused run |
| --- | ---: |
| Shadow stack | 136 passed in 1.08s |
| Value versions | 137 passed in 1.05s |
| Branch edges | 141 passed in 1.02s |
| Basic blocks | 136 passed in 1.05s |
| Local writes | 141 passed in 1.00s |
| Hybrid | 135 passed in 1.12s |
| Guarded paths | 138 passed in 1.14s |
| Backward slices | 142 passed in 1.02s |

Test order matters. The first full Studio cover after the context-menu tests can fail with `retained child requires one framework image quad` before Inspect runs. The same failure reproduced on the original implementation. Backward slices and local writes passed with their cases first. The shadow-stack cover test retries a failed host initialization. The common comparison extracted the cover function into disposable modules and used no such retry.

The input to discovery was warm Source data. Cold file loading, a visible desktop session, other Python versions, packaging and tensor workloads were outside this comparison. No public API was added to the main project.

## Reproduction

The companion archive `Inspect-path-discovery-2026-12-27.zip` contains the shared baseline, eight source overlays, their tests, the comparison scripts, a case matrix and raw measurements. Use the included README to run one variant in a fresh directory. The scripts target the experimental right-click inspector. Current behavior of explicit bindings is described in [Source bindings](SOURCE_BINDINGS.md).
