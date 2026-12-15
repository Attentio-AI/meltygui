# Twelve experiments in relative styling

**15 December 2026. Proposed work for four Astra 6.3 and eight Fable 5.2 agents.**

The test is whether someone can take an existing interface, predict the effect of a small edit, drag through it, stop anywhere and keep working. Use the same caller in different worktrees. Start with **six comparisons**. Each gets the current build and two independent attempts. The current build can win.

| Question | First attempt | Second attempt | Look here first |
| --- | --- | --- | --- |
| [Type](#type) | A1 Fractional text metrics | F1 Finer font steps | A price label, then the paragraph over the products |
| [Fit](#fit) | A2 Let content resize its container | F2 Spend available padding first | The bottom of a room card and the tags in a mail row |
| [Space](#space) | A3 Adjust the layout's own measurements | F3 Move a sequence in the native layout | The fifth chat and the column beside it |
| [Grouping](#grouping) | A4 Keep the original relationships during an edit | F4 Remember only a local split | One longer label and the untouched rows below it |
| [Light](#light) | F5 Attenuate through parents | F6 Scale by the size of the surface | A calendar cell, an event chip and a meter |
| [Authoring](#authoring) | F7 Explicit lists of stops | F8 Local rules | One density dial across a feed, a form and a dictionary |

A1–A4 are Astra. F1–F8 are Fable. The first four pairs contrast a change that crosses subsystem boundaries with a smaller alternative. The last two test how far an author can already get with ordinary style code. **All twelve can start together.** No agent needs a sibling's work. Compare designs, never model scores.

**First thing to try live.** Open Smart Home at its original size. Sweep the [type factor](#type) down, up and back. Stop halfway, toggle Power and drag the room slider. Then try the same edit on Inbox and a nested dictionary. A version that looks smooth but loses a word, a click or a relationship has told us where to look next.

**Where to start.** Get all six comparisons moving. Watch [Fit](#fit) and [Space](#space) first. Better typography exposes both problems, and neither can be judged from a still. [Review and convergence](#review-and-convergence) describes what to combine and what to discard.

## Common setup

- Give each slot its own MeltyGUI worktree and environment. For a binding change, use a private sibling `meltygui-imgui` and build there. A practical layout is `<slot>/meltygui` beside `<slot>/meltygui-imgui`, with the same unchanged `melty-meta` dependency. Keep a separate unchanged reference. Use the runner's paths where they differ. Keep one base snapshot of each dependency for this round. Reserve different output folders even for two runs of the same screen. Do not let a cached comparison keyed only on the test script stand in for a new build.
- **Check what the runner actually loads from outside the repository.** Record the Python executable, `meltygui.__file__`, `meltygui_imgui.core.__file__` and the resolved `_gui_native` and `_source_native` paths. Check the binding build after header edits. Restart the comparison process for a new native binary. Two different Python paths can still load the same editable extension. [Development setup](DEVELOPMENT.md#the-imgui-binding) describes why. Avoid relinking other projects.
- Use separate processes, session and save directories, font caches and outputs. Use the same starting data, font files, scale, view dimensions, renderer and input sequence. Restore an isolated copy of saved state for each independent run. Keep state between steps of a drag. Leave the shared runner, source-backed settings and the screens untouched.
- Each build should work by switching the selected worktree. Use the same style calls for A1–A4 and F1–F4. F5–F8 compare **caller code**. Give the coordinator a small, separate recipe with the same input dial and a working invocation. Apply it around the unchanged draw call in an isolated copy if the runner only switches trees. No hidden global substitution, new public arguments, screen-specific detection or view edits.
- Record the route. A retained `@gui` body, a direct child, a `gui_module` guest and a plain ImGui reference can take different paths. The [host workaround](DEVELOPMENT.md#the-imgui-layout-gauntlet) for `with imgui.begin_child` is diagnostic. If used, label both sides and check ordinary hosting separately. Use a Melty font manager. A broken host or missing face is an unobserved case.
- When comparing real edits, submit the new style through the caller. Track **requested, resolved, drawn** values separately. Avoid pre-invalidating the guest, measuring by inserting widget calls, or running the body again to discover a layout. Capture only on request. Check live presentation without capture or other timing jobs.

See [the design decisions](GUI_REQUIREMENTS.md#local-style-decisions), [current API](GUI_STYLING.md), [runtime routes](GUI_PROTOTYPE.md#relative-layout) and [studies](GUI_STYLING_EVIDENCE.md). Names below are gauntlet **screen IDs**, independent of the order of the clips. Paths beginning with `binding/` refer to `meltygui-imgui/meltygui_imgui/`. The test files named for each pair are starting points.

## How to run a pair

1. **Predict.** State what should change, what must stay put and one observation that would make you abandon the idea. Capture the reference on the current runner. Inspect stock without a style, stock with the requested edit, and your build with the identical edit. Also remove the style on your build.
2. **Explore.** Make the smallest working version on the hard case. Try a restrained and an exaggerated setting. Then vary one decision at a time. Keep one losing example with its reason. Remove the new part once to show it caused the difference. Stop tuning when the next fix would need a special case for this screen.
3. **Reverse.** Drive the control to a named intermediate value from both sides, reverse before reaching the end and compare a fresh start at that value. Capture the first visible frame, the moving result and the settled result. Distinguish a legitimate wrap or column change from flicker, lag or a different final layout. Check the no-op, an empty value, a prior saved state and a repeated unchanged input.
4. **Transfer.** Freeze the candidate before opening the pair's transfer case. Use the same rule and values. Record the first surprise before tuning anything. These are withheld from tuning this round. Many have already appeared in earlier studies. Save a genuinely new caller for the combined design.
5. **Handoff.** Leave one comparison build per slot. Supply the runner target, build and launch instructions, exact style, settings tried, what won and what failed. Include one short, time-aligned comparison or a reproducible live gesture, one revealing failure, a transfer result and input/performance evidence. Give the first divergent frame or value and the likely cause separately. Keep any unsupported paths explicit.

A clean negative result is useful. If the intended edit cannot be expressed, show the smallest example of what is missing and the closest honest result. Do not spend the round improving a proxy.

## Type

**Question.** Can a slow drag feel continuous while stopped text stays sharp and lines break in the right place?

**Same input.** Use `font_size=[18 * (k**i - 1) for i in range(4)]` with a uniform family, on the 18 pt reference. The stops are signed offsets. Show the realized level and face. Start with DejaVu Sans. Change to JetBrains Mono, DejaVu Serif and Inter in separate runs. Use a short nonwrapping label, 129 Headphones, 156 Sales Sheet and 134 Notifications. Repeat with a real font push and with the slider edits arriving before the bake finishes.

Sweep `k` from 0.880 to 1.080 in 0.002 steps and back. Pause at 1, reverse near 0.903, then repeat a fast drag with fewer samples. Compare a prewarmed pass and a new size in a normal window. [The recording check](#reading-the-original-videos) explains why to compare the same input on the same submission. A rule like `parent + delta * k` scales the written difference. It is a separate useful control, especially when `delta` is zero.

### A1 — Fractional metrics

Keep the requested size through measurement and baselines. Try deriving fractional advances and line heights from adjacent sizes of the **same face**, reusing baked glyphs or the existing stand-in path. Compare continuous advances alone with continuous advances and line height. Keep glyph positions, wrap, caret and selection on the same measurements. At exact baked sizes compare with stock. Reject if a later bake moves a line, stationary text softens, or moving glyphs drift off the pen.

### F1 — Finer steps

Keep today's native measurement and raster coupling. Try half, quarter and eighth point selection consistently through lookups, memoization and stand-ins. Keep the same cache and bake budget. Find the coarsest step that feels as good as the next one. Check for a second rounding site before concluding that finer steps do nothing. Reject if smaller steps only shift the stutter to the bake, blur the result or grow the atlas without a visible win.

**Decide.** Watch the price and the rightmost number before looking at the wrapping caption. Track repeated unchanged samples, largest baseline or advance step between real wraps, number and location of wraps, motion at release, new faces/sizes and bake time. A real extra line may shift the grid. A stationary price pulsing at unrelated thresholds is a different problem. Transfer to 141 Field Notes and the editor caret. Prefer F1 if indistinguishable. Choose A1 only if its advantage survives a cold drag and release.

**Start in** `fonts.py` (`FontManager.styled_font`, `sized`, `_stand_in`) in `meltygui/core/styling/`, `binding/relative_style.h` (`FontRun`, `Style::text`) and `binding/font_bake.h`. Check `test_font_loading.py`, `test_relative_style.py` and the binding's `test_font_stand_in.py` and `test_style_font.py`.

## Fit

**Question.** When text grows, which rectangles should move? When it shrinks, can a card regain useful space without making controls hard to use?

Use the Type sweep on 169 Smart Home and 121 Inbox. First change only one text stop at a time by ±2 pt to find the actual owner. Then sweep all stops. Smart Home has a fixed room height and a note measured **before** opening its child. Inbox measures tag widths but writes a 16 px height. Separate measuring in a different font from genuinely running out of room. Use 134's quoted text as a contrasting measured block.

### A2 — Content sets the required space

Estimate the difference between original and styled content requirements, retaining the original insets. Apply it once to a wrapping or demonstrably content-sized box, then to the next row, enclosing panel, clip, scroll range and hit area. Compare height growth only with growth and shrinkage. Check the prepainted panel and the label drawn before its fill. Preserve hard viewport dimensions, explicit fixed sizes and the anchor. A fixed room card is a limit case. If growth is unsupported there, show it. Reject a fix that changes paint alone or adds line growth twice.

### F2 — Keep the footprint and use slack

Start with the opposite design. Keep the outer allocation, reduce unused padding before consuming a gap and give slack back on reversal. Compare centering the text with holding its original leading inset until room runs out. Keep labels readable at the requested size, protect actual hit area and retain native clipping at a hard limit. No silent font shrink or universal minimum button size. Reject if the contents feel detached, baseline alignment breaks or a nested control becomes harder to hit.

**Decide.** Compare the last line of the note, whitespace below the room slider, both tags and the next message. Click Power, drag the slider, select the row near its lower edge and try the previous hit location. Measure surplus and missing room separately. Transfer to 123 Team and a nested `draw_any` dictionary. A split decision is possible, with growth for wrapping parents and local slack for fixed ones.

**Start in** `binding/relative_style.h` (`Style::text`, `wrap`), `binding/retained_capture.h` (`cascade_flow`, `layout_commit`) and `binding/visual_paint.h`. Check the binding's `test_style_font.py`, `test_style_cascade.py` and Melty's `test_layout_styles.py` and `test_gui_any_view.py`.

## Space

**Question.** Can I add room between conversations while the time and usage graphic stay with each row? Keep the level and requested pixel offsets identical across the pair.

Start with the three 40 px cards in `tests/test_layout_styles.py` (`feed`, 8 px gap) and 29 Chats at 335 × 480, then 335 × 314. Give the row's trailing side −9, −8, −4, 0, 4, 5, 10 px and reverse. Use `margin=[0, 0, (0, 0, 0, b)]` on `feed` and `[0, (0, 0, 0, b)]` on 29. Confirm the target before adjusting the algorithm. At +4, two internal gaps put row three 8 px farther down if space permits. At −9 the original 8 px gap becomes a 1 px overlap. Check the frontmost hit on an interactive row.

Reproduce the 303 → 302 → 303 board from study 20 at +16 across and +6 down. In the original reduction a one-pixel squeeze lost both overrides. Repeat at 420 px with a column removed and replaced. Test the enclosed board directly, since the demo window has a larger minimum. Compare with the same content and widths unstyled.

### A3 — Measured placement

Use the existing relations to identify which adjustable advance or partition can realize the requested change. Replace whole-layout rejection with independently verified changes where the evidence permits. Compare preserving a feasible axis with limiting only the failing request to the room available. Verify combined changes against the actual drawing. Separate a missing relationship, missing source and failed fit. Unknown motion is unsafe to treat as a fixed edge. Reject if helper extraction loses a working gap, or a label, panel or local clip stays behind.

### F3 — Native sequence placement

Try an inexpensive convention on the original visual neighbors. Give the enclosing sequence responsibility for the advance once. Keep the requested leading and trailing amounts separate. Compare distributing a shortage over positive additions with using only the remaining room at each gap in order. Preserve authored spacing at zero and intentional negative overlap. Apply the same motion to input and scroll geometry. Reject if adding one pixel reverses the previous edit, moving a distant sibling changes the first few gaps for no reason, or cursor and paint both charge the same gap.

**Decide.** Favor the simpler rule wherever the results feel equivalent. Keep measured placement only for a concrete interaction it improves. Check a fixed 88 px dock, unequal shares and a centered stack. On the positive control in `tests/test_layout_styles.py`, also compare a row helper with the same calculation inline. Transfer to 59 Form and 106 Invoice. Wheel to the balance with a positive list margin. Its visible indices and final cursor use an explicit pitch, so a paint-only win can lose data. Require an honest limit where the app owns virtualization.

**Start in** `layout_style.py` (`Layout._solution`, `_joint`), `layout_axes.py` (`Budget`), `layout_children.py` and `layout_relations.py` under `meltygui/core/styling/`, `binding/visual_paint.h` (`resolve`, `measure`, `apply`) and `binding/retained_capture.h`. Check `test_layout_styles.py`, `test_layout_axes.py`, `test_layout_relations.py` and the binding's `test_style_margin.py`.

## Grouping

**Question.** What should a style remember when the visual clues that revealed the grouping change?

Use `cleanslate/style_hierarchy_demo.py` on an isolated copy and the four text lines in `tests/test_visual_hierarchy.py`. Start at y = 0, 20, 48, 68. Translate all by one pixel and undo. Widen one line by one glyph and undo. Move the second pair to 46, 66, then to 40, 60. Reverse the experiment. Keep a borderline break when approached from the split state and permit the true merge. Record the **boundary that changed**, the style stop and the displayed displacement of an untouched item. A different invisible tree is a diagnostic.

Repeat with drawn cards and text-only rows, tint faded to transparent through styling, author removing the fill, an inserted row and a reorder. These are distinct changes. Use `margin=[0, 3, 2, 0]` as a marker. Distinguish a shift of the chosen level from a change in how its spacing was applied. Repeat with the hierarchy overlay off. Keep margin groups and actual font or effect participants distinct in the evidence.

### A4 — Keep relationships through a style edit

Try carrying the reference grouping and side ownership for the duration of a style-only edit, keyed by stable local identity. Compare holding the whole affected sequence with releasing only the part that genuinely wraps, changes content or gains a neighbor. Use existing pre-style observations. Never redraw the application to manufacture a reference. Reject if a moved item inherits a previous occupant's level, a resize cannot reflow, or the result needs an extra reset on release.

### F4 — Remember the split

Try remembering only whether these neighboring bands split on this axis at this level. Compare current immediate-owner bias, no memory as a diagnostic and memory of that split. Start with the current tolerance. Halve or double it only if a specific near-boundary edit needs it. No identity by screen coordinates alone. Reject if rigid translation introduces a break, the small-gap control loses its useful memory, or a genuine merge sticks.

**Decide.** Prefer the least history that keeps unrelated items still. Compare a fresh draw outside the ambiguous band. Inside it, name any deliberate difference and when it expires. Transfer to 125 Photos. With the stock 120 px tile and 12 px gap, try `region_width` 545 → 546 → 545, the four-column boundary. The columns may change. Each caption should follow its photo. Also try 135 Chat with a new row and the usage pie in Entry Points.

**Start in** `binding/visual_hierarchy.h` (`Partition::memory`, `sections`, `Tree::update`), `binding/visual_paint.h` and `tools/visual_hierarchy.py`. Check `test_visual_hierarchy.py` and the binding's `test_style_cascade.py`. The offline tool is given identities. Repeat with identities from actual capture.

## Light

**Question.** Can the same material give a panel depth and leave its small details legible?

Compare with the existing flat and uniform-effect versions. Use 130 Dashboard, 126 Calendar and 162 Mixer. Hold type, corner radius, geometry, reach, colors and animation phase fixed for the first comparison. Sweep just shadow opacity, then just glow. Match the visible strength on one reference card before comparing the smaller surfaces. Record a large surface inside a large surface and two different-sized surfaces at the same level. These cases distinguish ancestry from size.

### F5 — Attenuate through parents

Use existing effect variant rules, starting with `strength=lambda parent: parent * decay`. Try decay 1, 0.75 and 0.5. The first invocation sees the declared value, so compensate for the first multiplication on the reference surface. Compare attenuating intensity alone with attenuating blur or offset too. Check the same component at the top level, inside one more fill and across an actual view boundary. Reject if ordinary nesting makes the reference card disappear or input state stops being visible.

### F6 — Attenuate by surface size

Use the shader's existing `size`, `p` and `shape`. Compare a constant radius with a smooth cap tied to the shorter side, starting at 10%, 20% and 35%. Compare shrinking spread alone with attenuating brightness as spread shrinks. Keep the maximum reach fixed and sufficient. Reject a pop as a control crosses a size, a dominant glowing scrollbar, or disappearing detail on a large card. Avoid classifying controls by name.

**Decide.** Read an event, a day number, the mixer value and an active toggle. Do the cards still feel raised? Does every event look like a separate button? Compare at native size and in the grid. Transfer to 169 Smart Home, 157 Build Matrix and an ordinary `draw_any` inspector. Try a layered shadow, edge and sheen only after the single-effect pass. Check the transparent background and a light one. Measure whether a uniform-only edit runs the view body or compiles another program.

**Start in** [the effect contract](GUI_STYLING.md#what-a-fragment-can-read), `meltygui/core/styling/effect.py`, `tests/test_style_effect.py` and `tests/benchmark_style_effect.py`. Keep the recipe outside the guest. No change to the renderer is needed to try these two ideas.

## Authoring

**Question.** Which version can I understand, edit and reuse with the fewest exceptions? Have a designer make conversations airier without making the timestamp feel like a separate row. Reverse just the spacing change while keeping the new typography.

Use an editable dictionary containing a nested dictionary, text, a number and a Boolean, the retained three-card feed, 59 Form and 29 Chats. Start with no style. Use a single dial `d` from −1 through 0 to 1. On a reference card aim for an 8 px gap becoming 4, 8, 12 px, an 18 pt principal label becoming 16, 18, 20 pt and a secondary label staying 2 pt smaller where the written difference is −2. Keep the text contrast and the card's internal spacing recognizable. The reference targets match strength. Transfer is judged by the relationship.

### F7 — Explicit stops

Use the existing list syntax with a small palette of signed offsets. Try two versus four stops. Try a repeated final stop versus a skipped element. Supply the whole mapping in one place, including the neutral case. Try an extra wrapper, an omitted fill, and moving the same content into a child window. Reject if an unrelated wrapper forces renumbering the whole design. Report where the intended data path, actual view and painted box disagree.

### F8 — Local transformations

Use small local functions with `parent` and `delta` where supported. Try preserving written differences versus proportionally changing them. Control compounding by comparing a single outer shift with repeated inner adjustments. Never read hidden ancestry or the screen name. Ask for the same relative result on two different written gaps. Record which values the rules actually receive. Reject if local rules need a special case per layout, keep amplifying in deeper views or cannot undo one property independently.

**Decide.** Exchange the recipes after the first pass. Predict the change, make it, then try a second edit blind to the implementation. Count exceptions, selectors, caller edits and times the author needs to inspect the drawing code. Transfer the unchanged recipe to 118 Settings and the same conversation inside a repository. Prefer a shorter predictable expression only if it achieves the intended contrast and spacing.

**An important limit.** Current margin rules get adjustments and a zero `delta`. Keep the numeric dial working. Record the inability to scale unknown authored gaps as a result. In a separate paper or private value test use the [12 px shared gap](GUI_STYLING_REVIEW.md#a-12-px-gap-has-two-local-contributions). Keep 6+6 → 0+6 → 0+12 through successive layers. Also test 0+6 → 0+9, so an inert implementation cannot pass. Recompute local differences at each layer. Compare preserving an offset with scaling an incoming value when the parent also changes. No new lambda inputs or layer syntax are assumed.

**Start in** [the working API](GUI_STYLING.md#write-relative-rules), `meltygui/core/styling/relative_style.py`, `tests/test_relative_style.py` and `tests/test_style_inside.py`. Try existing calls in `tile-view/theming_lab.py` and `cleanslate/style_level_demo.py` on isolated data.

## Reading the original videos

Use the first 20 seconds of `MeltyGUI-Type-grid.mp4` and `MeltyGUI-Effects-grid.mp4` for orientation. The next five chapters enlarge six screens each. These 60 fps offscreen recordings show what to investigate. The type reel used preloaded sizes and the effects reel used native OpenGL. Recreate each comparison with the same renderer on both sides.

| Reel and time | What to inspect | Discriminating control |
| --- | --- | --- |
| Type 00:21–00:23 | Smart Home note, Inbox labels, Notifications quote | Fixed-height card vs text measured before entering the box |
| Type 00:41.9 and 01:41.7 | Headphones product grid and Sales Sheet table shift | Shorten only the introductory text in a diagnostic state. Does the shift disappear when it stays on one line? |
| Effects 00:38 and 01:18 | Calendar chips compete with cells, Dashboard cards remain distinct | Compare equal outer strength on different-size siblings and nested equals |
| Effects 00:50 and 01:30 | Photo Library scrollbar and Mixer meters both light up | Keep the useful light on a meter while reducing distraction elsewhere |

**Timing calibration.** In the original type overview, crop away the controls, reduce the 3360 × 2160 grid to 840 × 540 grayscale and take the mean absolute pixel difference between consecutive frames. For each 210-frame face segment, use its 100 transitions from local frame 60 to 160. The seven largest changes end at 73, 87, 101, 115, 128, 142 and 156 for **all four faces**. They account for 80.7–82.7% of that image change. First-level half-point selection crosses at 72, 86, 100, 114, 127, 141 and 155.

A separate Linux OSMesa capture check on 156 and 169 held the same caller, warmed DejaVu Sans and changed only whether it invalidated the guest before each host frame. At local sample 72 the caller requested 16.272 pt. With forced invalidation the first-level resolver still saw 16.236 and saw 16.272 one sample later. Without it the resolver saw 16.272 immediately. Mark cache hits separately. This explains the timing of the recorded comparison on those two cases. It does not establish live input latency. Split out **delay**, **size selection** and **reflow** before tuning any of them. Fewer changed pixels alone could reward a frozen UI.

## Review and convergence

**First review, about two minutes of motion.** For each pair, show three synchronized panes in shuffled order with one shared dial. Include the stock styled version. For Light the reference is uniform strength. For Authoring use one flat set of signed offsets calibrated on the reference, plus the two candidate recipes. Keep a plain reference available. Show a ten-second edit on the development case and ten seconds on transfer, then stop. Swap positions on a close call. Use the 30-screen wall to spot common pulses, followed by the live, readable layouts to make the decision.

Ask **which one would you keep dragging, and where did it first surprise you?** Record the choice, tie or neither and the moment. Then show the caller code. Can the reviewer identify which value to edit, predict the next move and change just that property? Separate this answer from visual preference. A surprise in a transfer case gets a second look. Prefer stock on a tie with stock, then the simpler explanation on a tie between improvements. Keep a result that only works in one context labeled that way. No pooled score.

**Second pass, reuse the same slots.** Only combine candidates that showed a visible benefit. Use fresh comparison trees. Keep each first-round result reproducible. Each combination has one implementation owner. The lead personally tries the interactions and judges the live design in context. The second agent looks for counterexamples. Start with the reference, each single winner and the combination. If the combination loses, remove one change at a time. Compare these combinations independently before assembling a final candidate.

| Owner | Combine or challenge | Give it a reason to fail |
| --- | --- | --- |
| A1 with F1 checking | Type × Fit | Drag through a wrap in both directions, change face mid-edit and release while an atlas bake is outstanding. Inspect the same word, caret, clip and following control. |
| A2 with F2 checking | Fit × Space | Grow a tag and open the next gap together, reorder at a nonzero scroll offset, then shrink. Look for double growth, an unmoved hit target or a stranded last row. |
| A3 with F3 checking | Space × Grouping | Wrap a conversation inside Entry Points. Try the same row in the chat list and a repository at 0, 0.1%, 0.5%, 12.5%, 50% and 100% open, then reverse. Change a column gap during reveal. Compare a fixed 10 px to 10 px multiplied by the revealed fraction. Subtract unstyled motion at the same fraction. Follow the pie, clip and next row. |
| A4 with F4 checking | Grouping × Light | Remove a fill, add a wrapper, reorder and restore. Check whether a visually unchanged sibling inherits a different effect. Keep the small control policy unchanged unless explicitly chosen. |
| F5 with F6 checking | Winning material on the winning density recipe | Take it from a dark inspector to a light page, then an embedded app. Check outline, text contrast, hover and focus. Turn the effect off without moving content. |
| F7 and F8 independently | Author the same new design on the finalists | Exchange worktrees and try a previously unused screen. Start with the same brief. Log each exception needed and the first edit that requires reading the renderer. |

**Checks before adopting a combination.**

- **Neutral and reversible.** At 400 px try a button immediately followed by wrapped text and then a 2 px separation. Compare plain, empty style, zero margin, a zero-returning rule and a skip rule alone. A zero consumes a stop, a skip does not. Geometry should come back. Check −3 → +2 → −3 against fresh at +2 as well as the endpoints.
- **State and interaction.** Toggle a Boolean spacing branch, insert a child and reverse the list while styled. Compare first paint, reused placement and a fresh recording. Look for stale local clips. Test the visible click, the old position, a point beyond the clip, caret and selection, overlap, scrolling and the surrounding window's move and resize gestures. Include 160 with and without a scrollbar and 139 as a plain feedback control. Record whether a cycle occurs before styling.
- **Transfer.** Include a retained view, a hosted loop, a nested `draw_any`, a Melty child window, a top-level OS window and the external caller. Use isolated sample data for Entry Points. Test first load, missing data, reopening and switching back. Repeat on the original 30, then screen the larger [gauntlet](DEVELOPMENT.md#the-imgui-layout-gauntlet) once on the shortlist for new crashes and failures. Inspect changes visually. Count host failures separately.
- **Cost.** Compare before and after on the same quiet device. Use `.venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600` for framework changes. Report the 512-child redraw against the project's under-8-ms target. Separately time cold entry, warm scrub, release, reorder and input to presentation in a real window. Record median and p95, long frames, atlas growth, body executions and return to idle. The 120 fps budget is 8.33 ms for the entire frame. Offline capture and the CPU submission benchmark each answer different questions.

**Finish when** the reviewer can get the intended change on a new caller with an understandable rule, prefers the live result through reversal and release, and the usable range survives the checks above. If the evidence is mixed, retain the working behavior and name the smallest remaining design choice. Move only the demonstrated changes into the shared implementation. Leave the comparison machinery outside the app.
