# How small can relative styling be?

**16 December 2026 | Proposed comparison, before implementation**

Take a conversation from a dense overview to a spacious reading view in one drag. Keep each speaker close to their message. Reverse halfway through a wrap, stop, make the speaker labels more prominent and keep reading. Try the same rules on an unfamiliar application.

Can we deliver more of that interaction with fewer moving parts? Run three independent versions of MeltyGUI against one set of Python callers in `~/Desktop/relative-styles`. Keep today's framework as a fourth, unchanged control. Choose what to carry forward after using all four. Integration is a separate decision.

- [What each build owes the developer](#what-each-build-owes-the-developer)
- [One application repository](#one-application-repository)
- [Three independent briefs](#three-independent-briefs)
- [How to run the comparison](#how-to-run-the-comparison)
- [How to choose](#how-to-choose)

## What each build owes the developer

The developer can write ordinary Python and ImGui drawing code, then change the design from its caller. A view needs no knowledge of the style experiment. Keep the current [caller interface](GUI_STYLING.md) where it expresses the same intent. Use [local style decisions](GUI_REQUIREMENTS.md#local-style-decisions) to distinguish agreed behavior from historical prototypes.

### Four questions to keep separate

| Responsibility | What should work independently? | Evidence to bring back |
| --- | --- | --- |
| Relative styling | Given the drawing and its local relationships, select what changes and resolve the requested values. | Show one element entering and leaving two layers. A color change should work without solving a layout. |
| Layout understanding and placement | Find what moves together, spend available room and keep drawing, input, clips and scroll extent aligned. | Show one requested gap and what appeared at three widths. Explain where the first compromise occurred. |
| Differentiation and source discovery | Find which input was read and, where useful, measure what modifying it moves. | Compare a direct input, a helper and an equal independent value. Identify unknowns. A slope alone cannot establish ownership. |
| Live editing | Let an ordinary editor change the chosen value and observe the other uses, including after reopening. | Show the field, its literal and both dependent results. Distinguish a direct edit from one found by tracing. |

These are responsibilities to evaluate separately. Each implementation can choose its own data structures, boundaries and execution order. Use the existing rendering, state, editor and input facilities wherever they help. Framework and binding internals may change in the private trees. Account for work moved across those boundaries.

**Initial scope.** Every candidate attempts the same styling and layout behaviors. Use a known writable source for live editing. Measure what extra control source discovery or differentiation buys on the same cases. General right-click inspection, combined undo across editors, new material systems, forced disclosure and editing constraints in code remain separate experiments. Keep their prototypes out of the starting builds. The earlier [feature comparisons](GUI_STYLING_TRIALS.md) remain available for later transfer.

### Define the expected behavior before reading the results

The lead prepares a short table of inputs and visible outcomes in `relative-styles`. Label each row **keep**, **agreed change**, or **open question**. Record stock separately. Keep failed examples available, including those where stock is wrong.

| Case | Expected observation |
| --- | --- |
| Keep ordinary use | A decorator, a block and an equivalent push/pop restore the enclosing style. A live class updates all its uses. A cold child and a cached child see the same scope, including after inserting, moving or removing a block. |
| Keep relative properties | Written radii 8, 6, 4 become 10, 8, 6 under a numeric +2 and 2, 2, 2 under a constant rule. Check signed offsets, tuples, lists and fractional stops where supported. Exercise background, radius, outline, margin, font family, size, weight and level. Preserve wide gamut, values above white and alpha. |
| Keep selection and substitution | Target by name, type, call and path. Combine two winners for different properties. Swap a view and swap back with its state intact. Include a plain Python helper and a nested collection. Check that a neighboring instance stays independent. |
| Keep rendering behavior | Test a local effect, an effect reading its backdrop, an invalid rule corrected in place and the existing hierarchy overlay. Record any shared implementation reused. |
| Neutral means neutral | Compare no style, an empty style, zero offsets and a skipped margin. The button followed immediately by wrapped text must keep the plain wrap, bounding box and clickable area. Repeat with 2 px separation. A zero stop consumes a level and a skipped stop does not. |
| Agreed change to layers | At layer entry compute child minus parent. With 18 and 12 pt, raising the parent to 24 while preserving the difference gives 18 for the child. For a second example, finish the first layer with parent 24 and child 16. In the next layer, raising that parent to 26 should give 18 for the child. The new difference is −8. |
| Agreed change to spacing | Split a 12 px sibling gap into 6 + 6. Clear the first side, then double the other. Observe 6 + 6 → 0 + 6 → 0 + 12, with physical gaps 12 → 6 → 12. Apply the combined change once. Check both axes. |
| Agreed change to grouping | Apply a background to a paragraph inferred from text as well as to an explicitly painted rectangle. Compare which level receives the next stop. |
| Open questions | How should parent insets, partially revealed items and fixed containers respond? Which approximation keeps the next edit available? Show alternatives where the answer matters. |

Keep local rules expressible with `parent` and `delta`. Leave `original`, `current` and absolute depth out of new layer semantics. Track existing margin rules using `kind` or `depth` separately for compatibility. For ordered layers the lead chooses one provisional caller spelling for all three after sketching the examples. Distinguish it from today's nested scopes, which can replace a rule. If stock cannot express the case, mark that explicitly. Avoid a compatibility wrapper that implements the behavior in the caller.

## One application repository

**All new framework usage belongs in `relative-styles`.** One person owns the shared caller code. The three teams change their own framework, binding and focused internal tests. Keep application examples, user-facing reproductions, external behavior tests and new demo gestures in the caller repository. This replaces the usual per-worktree demo for this comparison.

### Prepare the callers once

Start with the seven scripts present on 16 December. The older Beat Map, Set Order and Show Bill entries in the caller README no longer have scripts. Record the exact available set at kickoff. Run the original apps unchanged first. Then make the smallest shared additions needed for the gestures below. Keep plain launch available and put each control outside the area it edits.

| Caller under `relative-styles/examples/` | What to do | What to watch |
| --- | --- | --- |
| `agent_workspace.py` | Split a conversation into two tiles, change density in one, narrow it through a wrap and reverse. Switch sessions. | Speaker and message stay together, both copies remain usable, the last message is reachable and scroll state stays local. |
| `palette_lab.py` | Change a project color, regroup by kind, adjust the strength and select the same task again. | Identity, custom fills, text, selection outline, hover and HDR survive the move. |
| `settings_diff.py` | Grow one profile's text. Filter differences, edit Workers, copy it across and drag the divider back past its minimum. | The correct row disappears, labels and copy targets still agree and both window edges behave through reversal. |
| `file_browser.py` | Filter a fixed sample directory to empty, clear the filter, scroll to the last file and open it. | Loading and empty cases recover. Visible indices, highlight, hit and preview agree despite fixed row arithmetic. |
| `code_editor.py` | Resize the outline, rename a symbol in the private sample and follow it. | Glyphs, caret, selection, navigation and undo agree after size changes. |
| `track_mixer.py` | Solo a channel, drag pan and compare the meters at two widths. | Painted controls, input and fixed allocations stay aligned. |
| `log_viewer.py` | Filter, scroll to a match and inspect lines around it while resizing. | Check wrapped lines, visible rows and end reachability. |

Use the first three for daily work. Hold back the precise transfer gestures on the other four until each implementation has a runnable checkpoint. Preserve the older [evidence](GUI_STYLING_EVIDENCE.md) as a source of small counterexamples.

**Proposed additions in that same repo**

- `examples/style_relationships.py` puts the small numerical cases above beside a live `style_editor(Look)` and a plain reference. Use `@save(to_code=True)` for tunable literals. Give two uses one field and a third an equal independent field. Switch between identical-looking conditional calls, reorder keyed children and move a spacing expression through a helper. Check the actual write and which uses follow.
- `examples/style_hosted.py` applies the same look to the two ordinary ImGui apps through `gui_module`. Keep those programs unchanged. A standalone run is a reference for their own behavior. The log viewer declares upstream `imgui` in its script metadata and the mixer imports `meltygui_imgui`. Run standalone controls in separate processes. Verify hosting on stock before scoring a difference. If hosting fails, retain the failure and exercise a small ordinary ImGui body in the same caller repo.
- For the three main apps, reuse their existing views and put the look around calls at the composition site. The shared caller should remain useful for designing with stock after the experiment. Keep scenario inputs and assertions beside the apps. Avoid per-candidate switches, imports of candidate internals and hand-corrected geometry.

### Point the caller at a build

Use one frozen revision of `relative-styles` and private, byte-identical working copies for stock and each candidate. The copy is for writes such as source-backed literals and pickles. All new usage is authored once in the caller repo. An amendment to the common case goes to all four, including a new stock run. Keep each original run reproducible.

Use sibling directories under `~/Desktop`. Each row below is a matching set. A stock snapshot protects the control from other live development.

| Run | Framework | Native binding | Caller copy |
| --- | --- | --- | --- |
| Control | `meltygui-style-stock` | `meltygui-imgui-style-stock` | `relative-styles-stock` |
| R1 | `meltygui-style-subtract` | `meltygui-imgui-style-subtract` | `relative-styles-subtract` |
| R2 | `meltygui-style-rebuild` | `meltygui-imgui-style-rebuild` | `relative-styles-rebuild` |
| R3 | `meltygui-style-minimal` | `meltygui-imgui-style-minimal` | `relative-styles-minimal` |

1. Record the framework and binding revisions together. Start each pair from those exact sources. Use Python 3.12, matching dependencies and release builds. Give each framework its own `.venv`. Build its Rust GUI host and Source extension and its matching binding using the [development instructions](DEVELOPMENT.md#the-imgui-binding).
2. Give each caller copy a local `.venv` pointing at the corresponding framework and binding via editable installs. Explicitly select both paths. The framework's default uv source points to `../meltygui-imgui`, which would silently share the native build. Leave the main caller's environment, dependency files, shared desktop defaults and other checkouts alone. Avoid the global linking script.
3. From the caller directory, check the resolved files for `meltygui`, `meltygui_imgui.core`, `meltygui.core.rendering._gui_native` and `meltygui.model._source_native`. Check again from each framework's benchmark interpreter. Reject a mismatched run. Rebuild and start a fresh process after native edits.
4. Select the matching caller directory in Hub using its local interpreter, or run the same command below in each directory. No application flags, import tricks or wrapper required. Confirm the task loads the same files before trusting a Hub run.
5. The comparison session supplies private XDG state, config, cache and data directories. Give each run its own session, settings, font cache and disposable source. Start from empty state and separately from the same stock-saved state. Preserve state through the gesture and reopen. Use fresh copies for independent runs. Never copy personal pickles or write to real documents.

For example, to try R2 with the existing conversation app after setup, run

```sh
cd ~/Desktop/relative-styles-rebuild
.venv/bin/python examples/agent_workspace.py
```

To compare R1, R3 or stock, switch caller directories and run the identical Python command. Keep the caller revision visible in the run notes alongside the interpreter and resolved imports.

## Three independent briefs

Give each lead the common behaviors, caller snapshot, baseline observations and their own brief. Give them equal time to reach a working interaction. Reserve the last quarter for independent exploration and comparison. For R2 and R3, write down the intended Python, data flow and first failure case before studying the old styling implementation. Read the required framework guides. Record anything reused once integration begins. No exchange of candidate designs before the first comparison.

### R1 — Simplify the existing system

**Question.** How much of the behavior we value survives deleting the mechanisms we suspect are redundant?

Start from running stock. Trace a changed style through a cached child and a changed margin through a hosted list. For each mechanism identify a specific interaction that would suffer without it. Turn it off in the private tree and play that interaction. Keep a checkpoint before each significant removal.

- Try removing specialized child recognition, then automatic measurement, separately. Compare both with ordinary native placement. Include the case where a helper replaces a width expression. Check the clip and final reachable row.
- Try simplifying how a cached child learns that a block changed. Exercise conditional blocks, two blocks that exchange children while their count stays fixed, and a live class edit with no parent input change.
- Separate optional analysis and inspection from everyday drawing. Retain useful independent tools. Count a relocation as a relocation.

Bring back a removal log. For each deletion show the smallest input that lost control, the simpler substitute if one was needed and the cost of restoring that capability. Preserve the strongest working version.

### R2 — Rebuild from the interface

**Question.** What would we build if we knew the desired behavior on day one?

Start with one ordinary caller and two style layers. Write down what the author can predict before specifying the representation. Build a new path for resolving and carrying styles through cached views. Take the same edit all the way through to pixels and a click before extending it.

- Work out what a child needs when it draws independently. Try making a change of styling context as ordinary as a change of another declared input, or find a simpler design. Demonstrate adding and removing a scope around an unchanged child.
- Extend the same design to a named selection, replacement, live field, relative font and custom paint. Identify which properties can share composition and which genuinely need different treatment.
- Connect the 12 px gap to real placement. Compare a direct child with a hosted one. Show what survives with source analysis unavailable, then add measurement where it buys a visible improvement.

Use existing low-level facilities freely. At review trace the new path with the previous high-level resolver disconnected. List any old paths still handling a case. Keep the explanation short enough to follow one edit by hand.

### R3 — Find the smallest useful implementation

**Question.** How far can a few local rules take a developer before deeper understanding pays for itself?

Start with what the framework already observes during a normal draw. Try the first version without Python source analysis, inverse solving or an extra application execution. Apply a signed edit, make it reversible and test it on the second app immediately.

- Find the widest range a simple approximation can cover. Show a failure in ordinary use before adding a mechanism. See whether the same change helps a second app.
- Try extremes. Close a gap through zero, overlap two rows and change a second property while partly reversed. Keep the editor reachable and test the frontmost control. Track any part of the UI that quietly stops responding.
- Where a measurement would help, compare the smallest extra observation with the simpler version. Keep both runs available. Record any advantage in latency, clarity or ability to predict the result.

R3 attempts the same cases as R1 and R2. Expose unsupported behavior and price the next improvement. A smaller implementation that loses useful controls identifies a tradeoff.

### Independent discovery

After saving the matched version, each lead uses it to design something they would keep. Ask **“What do I wish I could do next?”** Try building that. Follow an unexpected intermediate result into a second edit. Reuse it on another app. Keep any new caller code in a separate experimental worktree of `relative-styles` and make it available to the other candidates afterward. Show the original comparison and the discovery separately, including any interesting failure.

## How to run the comparison

| Stage | Lead responsibility | Exit evidence |
| --- | --- | --- |
| 0. Establish stock | Finalize the common caller and expected outcomes, run stock, classify existing tests and select one unannounced extension. | Reproducible app inputs, working launches, screenshots, known failures and timings. |
| 1. Work independently | R1, R2 and R3 each complete the conversation gesture, one cached child, the paired gap and a live write. | One uninterrupted edit and reverse per build, one observed loss of control, one short explanation of how it works. |
| 2. Broaden | Run the common cases and the three main apps. Try the four transfer cases before making transfer-specific changes. | First-attempt results, then improved results with the cost of each generalization. |
| 3. Challenge | Give all three the same extension. Then run the independent discovery exercise. | Before and after behavior, implementation changes and any new caller effort. |
| 4. Compare | The lead tries every build on a reserved desktop, in rotating order with the same data and dimensions. Run timing comparisons serially on a quiet device. | Per-behavior results, maintenance costs and a recommendation for each responsibility. |

**The extension.** Before starting, the lead privately picks a small property or interaction absent from today's API and prepares one caller in `relative-styles`. Give everyone the same Python and observable result after stage 2. Choose something that crosses a cached boundary, composes with another rule and can be removed. Record elapsed implementation time, number of independent decisions, files and language boundaries touched, state added, tests required and the first regression. Keep this a comparison exercise. It establishes no new public API.

**Existing tests.** Start with [relative styles](../tests/test_relative_style.py), [selectors](../tests/test_style_inside.py), [effects](../tests/test_style_effect.py), [errors](../tests/test_style_faults.py), [margins](../tests/test_layout_styles.py) and matching binding tests. Run unchanged public behavior checks on every build. Mark implementation-specific assertions separately, preserving their behavioral purpose in the shared caller where useful. Keep known failures visible, including the recursive substitution test if reproducible. Record missing, skipped and changed expectations explicitly.

**One repeatable gesture.** Start wide, narrow until a line wraps, go one pixel beyond that width and reverse before release. At each width compare plain, neutral, positive and negative spacing. Return to the same intermediate setting from both directions and compare a fresh draw. Click a moved item at the new and previous locations, reach the last row, reorder and repeat. Try nested, floating and top-level placements. Check right-click versus right-drag, divider motion, focus, idle and reopening. For a failed case, record the requested value, resolved value, actual geometry, source written if any and the first point they diverge.

**Performance.** Run the same existing benchmark from each framework tree before and after its changes. Use separate output paths per run. Repeat with `--tables` and a different filename to measure active selection independently.

```sh
.venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600 --output results/redraw.json
```

Report median, p95 and frames at or over 8 ms for full, parent-only and unchanged work. The 512-child full redraw target is under 8 ms. Check cold start, warm scrub, reversal, reorder, release, body counts per frame and return to idle in actual apps. Measure input to presentation separately where available. Record backend, hardware, refresh rate and missing coverage. The full 120 Hz frame budget is 8.33 ms. A forced redraw measures only part of it. Keep recordings and profiling off during timing runs.

## How to choose

Begin review with the applications. Give the reviewer the next edit. Ask what they would miss going back to stock and where they first lost control. Then inspect the implementation.

1. **Protect the developer's work.** A wrong source write, unreachable edit, mismatched click, lost state or failure to reverse needs a clear reproduction and resolution before adoption. A useful approximation can be a win.
2. **Compare equal capabilities.** For every case record exact, useful approximation, unchanged, broken or untested. Include the observed difference and first failing input. Compare both the original supported range and newly reachable designs.
3. **Count what remains.** List distinct placement routes, caches, invalidation rules, function rewrites, cross-language interfaces and property-specific exceptions. Report retained, added and removed code by language, including changes outside styling. Separate tools, generated sources, tests and caller code. Identify reused machinery and its maintenance cost. A moved function or a hidden fallback still counts.
4. **Make a decision per responsibility.** Keep stock on a tie. Prefer the simplest version that preserves the useful range, transfers to unfamiliar code and fits the frame budget. If a combination looks better, test it against its individual parts in a fresh worktree before recommending it. A complete rewrite is one possible outcome.

Each lead leaves a runnable build, exact caller directory and script, first gesture to try, imports, timing data, before/after evidence, a list of removed and retained mechanisms and the strongest counterexample. The final review names the smallest next decision for each unresolved behavior. Leave production integration for a separate request.
