# Two waves of relative styling experiments

**How much control can I put under my fingertips, and how quickly can I explore it?**

The developer using the tool designs it while it runs. A flick of the mouse should be able to rearrange the whole UI at 120 fps. The existing drawing and its Jacobian give the developer somewhere to start. They discover the design by changing a rule, seeing what happens and changing it again.

**What can I do now that used to be out of reach?** Start an experiment with an edit you wish you could make. It might take changes in dozens of places today. Show how much of it a practiced developer can do in one motion, then how freely they can vary the result. A little learning or setup can be worthwhile when every subsequent edit gets faster.

**Let the design break without breaking the ability to design.** Push an edit through overlap, clipping and major reflow. If an exact solution is unavailable, try a useful, reversible approximation before limiting the edit. A smooth slider that silently stops affecting half the interface has lost coverage. Keep the gesture responsive and the means to revise or undo it within reach. The developer decides which relationships to keep.

**The application is an interface for editing its own construction.** Start at either end of the [live editing loop](#live-editing-loop). Edit code and see the UI change. Right-click the result, follow its contributors back to the source, edit one and see every dependent use respond.

**15 December 2026. Wave one complete. [Wave two](#wave-two) planned.** Keep the original comparisons and give every agent time to invent an interaction. Include [the independent design exercise](#independent-design-exercise) in each launch brief. Lead the review with what the developer can now do.

## Experiment priorities

**The demo to aim for.** Right-click the empty space between two raw ImGui calls. Drag the value behind it and watch a second gap change with it. Repeat with a local edit, undo from the code editor, then move the shared value behind an unannotated helper and do it again. The drawing can stay identical while the route back to the source changes.

Rank the results in this order when deciding what to explore further. The work runs in parallel. [Wave one](#wave-one) has six pairs. [Wave two](#wave-two) has five pairs plus the combined inspector.

| Rank | What to try | How to tell it helped | Where to run it |
| --- | --- | --- | --- |
| 1 | **Generalize `locate`.** Start with a shared color in `@save(to_code=True)`, then try the gap above. Preview the scope from one use to many. | A direct edit and a traced edit land on the same source. Moving it needs no new framework code. An unrelated equal value stays independent. | [Fit](#fit) first, then [Space](#space) and the [combined inspector](#combined-inspector) |
| 2 | **Keep dragging past the first limit.** Compare automatic layout, steering the compromise, opening a limit and [Dangerous mode](#dangerous-mode). | One drag edits a fixed width in code or changes both the value and the minimum as soon as it limits the edit. | [Size](#size), [Fit](#fit) and [Fit × Space](#how-far-can-one-style-edit-travel) |
| 3 | **Follow a value through the UI.** Compare color alone with the same color plus material, typography and light. | Pick the right representation faster after a reorder or a density change. Transfer the rule to another view without restyling its widgets. | [Texture values](#texture-values), [rendering](#texture-rendering), [Type](#type) and [Light](#light) |
| 4 | **Reorganize an unfamiliar tool.** Hide a row, fold others together and force an existing branch open. | Reuse the style on a dictionary and on ordinary calls without editing the views. Remove it and resume work with the original data and branch choices. | [Structure](#structure), [Disclosure](#disclosure) and [Grouping](#grouping) |
| 5 | **Turn a discovery into a dial.** Keep a useful intermediate combination of spacing, type and light. | Edit one relationship independently and reuse the dial on a different caller without reconstructing the look by hand. | [Authoring](#authoring) and [combination checks](#review-and-convergence) |

**Why this order?** The first two experiments ask how much of an app you can reach from one place and how far you can push it. The [earlier solver breakdown](GUI_STYLING_REVIEW.md#drawing-and-placement) found that 477 of 486 requests lacked a usable target or direction. Start by finding an input the developer can actually edit. Use the remaining comparisons to see whether they can still recognize their data, rearrange the tool and keep a discovery. Check [motion and reversal](#review-and-convergence) throughout. Aim for 120 fps and measure input to presentation separately.

**Two ideas to try afterward.** First, teach a selector by picking two examples and excluding a third. Compare with writing the rule and check a fourth item added later. Then try a temporary compact style to find a distant item, release back to reading size and resume there. Compare with an ordinary toggle using the same scrolling behavior.

## Live editing loop

**Generalize `locate`.** In the `@render_func` prototype, `draw_any(draw_state.locate_params)` can put a live dictionary of controls beside a widget. Reads show the resolved values. Writes go back through [`set_anywhere`](../meltygui/core/rendering/parameter_core.py) to the driving source. The [inspector](../meltygui/view/inspection_view.py) lets the developer choose a different source. Each kind of source needed support by hand.

The goal is to offer that same interaction for a result the widget never named, even a gap between two raw ImGui calls. Follow the reads that produced it, use differentiation to show what each input would change and let the developer edit the chosen input in place. A local gesture can change every use of a shared value. [Automatic discovery](GUI_LAYOUT_AD.md#what-the-recorder-keeps) currently covers selected numeric paths.

- **Undo across code and UI has a precedent.** In the `@render_func` prototype, [the draw wrapper](../meltygui/core/core_render.py) reports the originating edit to [`handle_undo`](../meltygui/state/core_undo.py) as the draw function returns. Undo and redo send the restored value through the same return path. The parent writes it back like any other edit, keeping code and UI in sync. In `@gui`, editor commands use the framework stack, but [a direct tree write](NATIVE_EDITOR.md#not-there-yet-1) still counts as an external edit.
- The [Rust editor](NATIVE_EDITOR.md#what-works) offers an inline picker for color literals. [`Source.tree`](NATIVE_EDITOR.md#sourcetree-the-code-as-keys-and-values) exposes code as editable values. `draw_any` can route an RGB float tuple to the ordinary picker.
- [`@save`](GUI_VIEW_GUIDE.md#5-state) gives the developer a class to edit from either side. With `@save(to_code=True)` the class's own code stores its values. A file-backed tree edit can update the live class. Ordinary class edits write back at checkpoint or exit. A private text copy has a separate lifetime.
- The [layout inspector](GUI_STYLING.md#inspect-an-edge-derivative) already relates selected edges to measurements. Completing the round trip from an arbitrary rendered result to its editable source remains open.

**First demonstration.** Use a private example where two ordinary buttons share a style color from a source-backed class. Give a third button the same initial RGB from an independent field. Keep `source = Source(Look)` alive for the comparison. Show `draw_editor(source.file)`, `draw_any(source.tree)` and the buttons together. Keep the buttons free of styling code.

1. **Code to UI.** Edit the tuple in the Rust editor, then edit it through the tree picker. Check the literal, live field and both dependent buttons after each change. The unrelated button stays put. Identify which host applies text edits to the live class. Test file-backed edits separately from a private buffer.
2. **UI to code.** Right-click a button and pick its background. Follow the winning rule, inherited contributions and writable inputs. Select the shared field, change it and watch both buttons. Repeat with a local contribution and watch just one change. Where there is no local owner yet, compare offering a local style override with navigating to the shared definition. Check that right drag still resizes.
3. **A derived value.** Repeat on a gap with two contributing inputs. Use the [Jacobian](GUI_LAYOUT_AD.md#when-two-inputs-look-identical) to show what each would move, including effects on siblings. Compare dragging the chosen input directly with dragging the result and solving for that input. A dependency trace identifies origins. A derivative describes sensitivity. The developer chooses the scope.
4. **An extreme edit.** Push beyond the exact fit, pause without releasing, reverse and keep editing. Compare the best available local change with the exact-only result. Record the requested and achieved change and which other relationships moved. If the mapping is ambiguous or a derivative vanishes, keep the known sources directly editable. Approximate the response while keeping the source target explicit. Equal pixels cannot identify an owner.
5. **Back again.** Change a value from the UI and another in code. Undo both from the UI and redo them from the code editor. Watch the literal, live field and dependent views after each step. Record where the shared history stops today. Checkpoint and reopen. Check unaffected code and return to idle. Try an edit that moves its own control, as in the earlier theming lab work. Keep live feedback independent of file I/O and verify the editor, tree and running value converge.

**Try moving the source without changing the picture.** Have two gaps read the same field and a third read an equal value elsewhere. Move the shared value into a nested dictionary and read it through an unannotated helper. Can you still edit it from either gap, see both respond and leave the third alone, without teaching Melty about the new arrangement? Check where the write landed as well as what moved.

**Who tests it.** A2 and F2 start the [source comparison](#fit) in wave one. The other pairs identify the input behind their edit and the first point where control runs out. In wave two A2 and F2 test the full round trip in the [combined inspector](#combined-inspector). [Space](#space) independently tests a derived gap and [Authoring](#authoring) compares the effort from both directions. Where discovery fails, use a known field as a control and keep exploring. Record the missing link.

### How far can one style edit travel?

**An idea to explore with [Fit](#fit) and [Space](#space).** Could relative styling express what the developer wants to change, and Melty’s collision system work out how far the change can propagate?

Use `draw_tiles` as the reference for how it should feel. In one drag a tile grows, its neighbor shrinks to its minimum and the divider pushes the next column. The [connected edges](WINDOW_COLLISION_COLUMNS.md#core-behavior) can carry that motion through enclosing layouts to the native window and, where supported, the display edge. [Reverse the drag](WINDOW_COLLISION_COLUMNS.md#sticky-reversal) and the displaced edges retrace their movement.

Try increasing the font size inside a nested tile. If the text runs out of room, did we hold a movable edge fixed? Compare fitting inside the original tile with letting its content push outward. Can the developer keep adjusting the same font value through every transition and reverse it all without releasing the mouse? How far a style should reach, including whether it should resize a native window, remains open.

**Try four versions of the same drag in [Fit × Space](#review-and-convergence).** Use three 80 px cards with a shared 75 px minimum in a 300 px panel. Drag both gaps together from 10 to 45 px. At 30 px the panel is full. At 45 px the cards need 30 px more room at their original height. Try a movable parent and a fixed one.

1. **Automatic.** Let connected edges move and compare a reversible approximation with the exact-only response. Keep the requested gap available even if the panel cannot fit it.
2. **Steer the compromise.** Drag horizontally for gap size and vertically to trade card padding against parent growth. At 45 px, even three 75 px cards need 15 px more room.
3. **Edit the limit itself.** With both gaps still set to 45 px, open the shared minimum at the affected edge and lower it to 70 px. The cards and gaps can now fit exactly. Does the layout finish the original request without setting the gap again? Verify the source and other uses, then undo the minimum edit alone. Repeat with the minimum hidden behind a helper. When its origin is unknown, keep the gap editable and record the missing source.
4. **Keep dragging in [Dangerous mode](#dangerous-mode).** In the fixed panel, let the cards compress equally. At a 37.5 px gap they reach 75 px. Keep the same drag going to 45 px. The gap in code grows to 45 while the shared minimum falls to 70. Watch the two source values change together without having to grab the minimum.

Which version lets you discover a useful intermediate layout and get back to it? Pause mid-drag, reverse, release and check hits and clipping. Reopen at a different height. Compare keeping the request and tradeoff with storing the achieved dimensions. The gesture, yield order and persistence policy are open.

### Dangerous mode

**The same gesture that uses the tool can redesign it.** This is the proposed meeting point of [generalized `locate`](#live-editing-loop) and [collision propagation](WINDOW_COLLISION_COLUMNS.md#core-behavior). The legacy `@render_func` window path already uses [`Toggles.dangerous_edit_mode`](../meltygui/core/runtime/toggles.py) to allow [edits to the source of a window position](../meltygui/core/rendering/parameter_core.py). Extending that idea to `@gui` constraints is an experiment.

**Try the same divider twice.** In ordinary mode a column at its minimum can push its opposite edge, its neighbors and the frame. A divider can follow the pointer perfectly while the column stops shrinking. In Dangerous mode watch the actual width and the code beside it. Keep the drag captured as the set of values being edited changes.

| Drag an adjustable column | Width in code | Minimum in code |
| --- | ---: | ---: |
| Press | 160 | 128 |
| Shrink to the limit | 128 | 128 |
| Continue without releasing | 96 | 96 |
| Reverse to 144, still holding | 144 | 128 |

The last row tests one proposed reversal rule. Compute the minimum from the start of the gesture, lowering it only as far as the current width requires. Compare leaving it at 96. Try releasing below the limit, undoing both writes in one step and redoing them from the editor. Check the result after reopening.

**Now start fixed at 160.** The first pixel of the same drag edits the fixed width itself. Release at 96 and verify it stays fixed at 96 when the parent resizes. In [`columns` and `rows`](../meltygui/core/rendering/gui_layout_prototype.py), `sizes` gives starting preferences and `fixed` supplies both bounds. Follow the single authored value through both uses. Repeat on the other axis, through a helper and with two columns sharing a minimum alongside an independent equal one.

Use the existing Size and Fit cases for the comparison, then try it with the combined inspector. Keep live feedback independent of file I/O. Check the source the developer sees, the live values and the saved code. Where several limits bind together, how should the drag choose which ones to edit? If the origin is unknown, keep the best available movement and the known inputs editable. Record where automatic editing stops.

## What should stay recognizable?

**Style can tell you what you’re looking at before you read the label.** In a busy interface, a familiar appearance helps you pick up where you left off. The same item can look at home in several different layouts and still be easy to find. The style author should be able to express that relationship once, while ordinary views keep drawing their content without knowing the visual convention.

Consider a value shown in source code and again as live data in memory. The same color can show that the two belong together. Typeface, weight, size and text color can distinguish data types and help you tell which representation you’re editing.

For example, the source could use monospaced text in a terminal-like panel with square corners. The live data could use San Francisco in a rounded panel with a soft shadow and a specular highlight. The two could share exactly the same palette. The point of the example is to see whether you can tell them apart at a glance. The style author chooses the fonts and materials.

Use the [five design questions](GUI_STYLING_REVIEW.md#design-direction) throughout both waves.

| Quality | Question |
| --- | --- |
| Expressiveness | Can I say which distinction matters without knowing how each view draws it? |
| Predictability | Can I tell which cues will change and which will survive? |
| Continuity | Can I follow the item through the edit, reversal and release? |
| Transferability | Can I reuse the rule in another layout without special cases? |
| Recognizability | Can I find the same thing in a different presentation and tell different things apart in the same presentation? |

**Follow the content through the drawing.** A data path, a view call and a painted rectangle can all have different parents. A single view may draw several meaningful groups. Adding a decorative wrapper may add a painted level without changing what the user is looking at. When a cue changes, identify which of those relationships changed first.

**Ask what each rule contributes.** An author may want to inherit a cue, override it or add another cue while preserving the first. Today [overlapping selectors](GUI_STYLING.md#resolve-overlapping-selectors) choose a winner for each property. Compare applying a contribution once at its source with repeating it at every eligible level. Insert a plain wrapper and check for unintended amplification or loss. These are questions for the existing comparisons, with no new API implied.

## Wave one

**Start the source comparison inside Fit.** Size, Structure, Disclosure and both procedural texture comparisons run alongside it. Keep the original Fit comparison independent of new size overrides. That separates the benefit of a better default from the benefit of explicit wrap or fill.

| Comparison | First attempt | Second attempt | Look here first |
| --- | --- | --- | --- |
| [Size](#size) | A5 Resolve the requested mode first | F9 Resolve the available span first | Change a fixed inspector into a wrapping one and resize its parent |
| [Structure](#structure) | A6 Decorate an identified widget | F10 Describe a group at the parent | Hide one row and fold two others under a single control |
| [Disclosure](#disclosure) | F11 Keep the existing header locked | F12 Replace the affordance while forced | Try to toggle a forced branch, then remove the override |
| [Texture values](#texture-values) | A7 Signed contributions | F13 Bounded coverage | Add 0.4 of SOURCE_CODE twice, then take it away |
| [Texture rendering](#texture-rendering) | F14 Mix finished procedural appearances | F15 Mix material properties before shading | Watch the midpoint of a metal-to-glass sweep |
| [Fit](#fit) | A2 Let content resize its container | F2 Spend available padding first | The bottom of a room card and the tags in a mail row |

This uses **4 Astra and 8 Fable**. All six comparisons can start independently. Structure and Disclosure share a set of user actions. Texture values and Texture rendering share a five-coordinate test strip. Neither pair waits for a partner's implementation.

**The handoff between waves.** Review one ten-second live edit and one ten-second transfer per pair. Retain the most useful range of control, its failure case and the unchanged reference. Include a code-to-UI example and identify the source to reach from the result. Decide which sizing behavior, branch syntax, override behavior and texture interpretation to carry forward. Mark unresolved choices explicitly. No selection is implied by the examples below.

## Wave two

Run the five remaining original pairs on the same reference. Keep their first comparison independent of wave-one changes. Then try the finalists with the selected wave-one versions. A failed prototype cannot block a pair.

| Comparison | First attempt | Second attempt | Look here first |
| --- | --- | --- | --- |
| [Type](#type) | A1 Fractional text metrics | F1 Finer font steps | A price label, then the paragraph over the products |
| [Space](#space) | A3 Adjust the layout's own measurements | F3 Move a sequence in the native layout | The fifth chat and the column beside it |
| [Grouping](#grouping) | A4 Keep the original relationships during an edit | F4 Remember only a local split | One longer label and the untouched rows below it |
| [Light](#light) | F5 Attenuate through parents | F6 Scale by the size of the surface | A calendar cell, an event chip and a meter |
| [Authoring](#authoring) | F7 Explicit lists of stops | F8 Local rules | One density dial across a feed, a form and a dictionary |

This uses **3 Astra and 7 Fable**. Reserve the remaining Astra and Fable seats for A2 and F2 to try the [combined inspector](#combined-inspector) in parallel with wave two. These are follow-ups on the same slots. No extra implementation wave. Keep the original [combination checks](#review-and-convergence) for the end of wave two.

### Independent design exercise

**What did you want to do next while using your prototype? Build that.** Reserve time before you start. Once the matched comparison is recorded, each agent works independently on an unfamiliar screen. Choose an edit the brief never asked for. Try it by hand, follow an unexpected result into a second edit and keep a useful relationship you discover. Change the data or caller and try using it again. Keep the original comparison runnable.

Show the strongest gesture first. Let the reviewer choose the next move. Compare the effort to repeat it on stock and on your build. If the idea failed, show the most interesting attempt and the first point where you lost control. A failed idea is useful evidence.

For an edit that changes visual identity, start by finding the same item after a reorder among equal values in different roles. Compare color alone with the added cue. Record mistakes and time separately from appearance. For motion, repeat the gesture in isolation and report presentation intervals, input latency and the first late frame or dead range when measurable. Label missing measurements.

## Common setup

- Give the worktree a descriptive name and a local `.venv`. Try the main gesture with `.venv/bin/python examples/<name>.py` from its root, without arguments or extra environment variables. Keep the evidence runner separate.
- Give each slot its own MeltyGUI worktree and environment. For a binding change, use a private sibling `meltygui-imgui` and build there. A practical layout is `<slot>/meltygui` beside `<slot>/meltygui-imgui`, with the same unchanged `melty-meta` dependency. Keep a separate unchanged reference. Use the runner's paths where they differ. Keep one base snapshot of each dependency for this round. Reserve different output folders even for two runs of the same screen. Do not let a cached comparison keyed only on the test script stand in for a new build.
- **Check what the runner actually loads from outside the repository.** Record the Python executable, `meltygui.__file__`, `meltygui_imgui.core.__file__` and the resolved `_gui_native` and `_source_native` paths. Check the binding build after header edits. Restart the comparison process for a new native binary. Two different Python paths can still load the same editable extension. [Development setup](DEVELOPMENT.md#the-imgui-binding) describes why. Avoid relinking other projects.
- Use separate processes, session and save directories, font caches and outputs. Use the same starting data, font files, scale, view dimensions, renderer and input sequence. Restore an isolated copy of saved state for each independent run. Keep state between steps of a drag. Leave the shared runner, source-backed settings and the screens untouched.
- Each build should work by switching the selected worktree. Use the same style calls for A1–A4 and F1–F4. F5–F8 compare **caller code**. Give the coordinator a small, separate recipe with the same input dial and a working invocation. Apply it around the unchanged draw call in an isolated copy if the runner only switches trees. Keep those twelve briefs on the current interface. The five new pairs may try the requested interface sketches privately. Use the same intent and control values if syntax differs. Keep the test views unchanged and avoid global substitution or screen-specific rules.
- Record the route. A retained `@gui` body, a direct child, a `gui_module` guest and a plain ImGui reference can take different paths. The [host workaround](DEVELOPMENT.md#the-imgui-layout-gauntlet) for `with imgui.begin_child` is diagnostic. If used, label both sides and check ordinary hosting separately. Use a Melty font manager. A broken host or missing face is an unobserved case.
- When comparing real edits, submit the new style through the caller. Track **requested, resolved, drawn** values separately. Avoid pre-invalidating the guest, measuring by inserting widget calls, or running the body again to discover a layout. Capture only on request. Check live presentation without capture or other timing jobs.

See [the design decisions](GUI_REQUIREMENTS.md#local-style-decisions), [current API](GUI_STYLING.md), [runtime routes](GUI_PROTOTYPE.md#relative-layout) and [studies](GUI_STYLING_EVIDENCE.md). Names below are gauntlet **screen IDs**, independent of the order of the clips. Paths beginning with `binding/` refer to `meltygui-imgui/meltygui_imgui/`. The test files named for each pair are starting points.

## How to run a pair

**Show the most ambitious edit each version makes possible.** The matched cases below give a fair comparison. Also try something the reference makes impractical. Use the result to decide the next edit on the spot. Show both moves and the rule or value that drives them. This is where a new capability can show up even if the matched cases look identical.

Push past an exact fit. Try a reversible approximation before reducing coverage. Compare what the gesture requested with what moved, then reverse it. Record a remaining limit even if the result looks good.

1. **Predict.** State what should change, what must stay put and one observation that would make you abandon the idea. Capture the reference on the current runner. Inspect stock without a style, stock with the closest available edit, and your build with the requested edit. Identify any difference in the requests. Also remove the style on your build.
2. **Explore.** Make the smallest working version on the hard case. Try a restrained and an exaggerated setting. Then vary one decision at a time. Keep one losing example with its reason. Remove the new part once to show it caused the difference. Stop tuning when the next fix would need a special case for this screen.
3. **Reverse.** Drive the control to a named intermediate value from both sides, reverse before reaching the end and compare a fresh start at that value. Capture the first visible frame, the moving result and the settled result. Distinguish a legitimate wrap or column change from flicker, lag or a different final layout. Check the no-op, an empty value, a prior saved state and a repeated unchanged input.
4. **Transfer.** Freeze the candidate before opening the pair's transfer case. Use the same rule and values. Record the first surprise before tuning anything. These are withheld from tuning this round. Many have already appeared in earlier studies. Save a genuinely new caller for the combined design.
   **Recognizability.** Try the same content in a different layout, different content in the same layout, or one extra level around unchanged content. Note the visual cue that survived or the first moment it became misleading.
5. **Invent.** In wave two, each agent tries the [independent design exercise](#independent-design-exercise). Keep this result separate from the frozen transfer.
6. **Handoff.** Lead with the unassigned edit and what prompted it. Give the worktree, example script and gesture. Then show the matched comparison, exact style, transfer, one failure and timing evidence. Identify what the framework discovered, what the demo supplied and what the application had to change. Separate the first divergent frame or value from its likely cause.

A clean negative result is useful. If the intended edit cannot be expressed, show the smallest example of what is missing and the closest honest result. Do not spend the round improving a proxy.

## Size

**Question.** Can I start with somebody else's fixed panel, add 12 px, wrap its contents or fill the remaining space using the same style vocabulary? The unit is a logical pixel on each axis. Use the [existing sizing convention](GUI_VIEW_GUIDE.md#3-place-and-size). These are proposed style calls, not a change to how direct view arguments work.

```python
style(width=0, height=0)                         # Keep both requests, even across a resize
style(width=12, height=-4)                       # Signed offsets
style(width=1e8, height=None)                    # Fill across and wrap down
style(width=lambda parent, delta: parent + delta,
      height=lambda: None)
```

**Compare the same cases.** Omission leaves the surrounding rule in place. An explicit zero offset is neutral. An explicit `None` requests wrap, including when returned by a sizing rule. Use the existing large finite fill range, including `1e8`. Keep width and height independent. Test a literal, a rule, stops, an `inside` selection and a live style class. For a finite rule result try the existing convention of returning a resolved value. Show how returning zero differs from a literal zero offset. In particular, never interpret the fill sentinel as a pixel count or do arithmetic on `None`.

Use a 320 × 200 content area with a child at (40, 20), initially 120 × 36, with a 96 × 24 intrinsic reservation. With no extra insets or minima, expect 120 × 36 at neutral, 132 × 32 at (+12, −4), 96 × 24 at wrap and 280 × 180 at fill. Widen the parent to 400. A filling child should become 360 wide. A fixed child with zero offset stays 120. Exercise the transposed case. Then replace the reservation with wrapping text, add a following button, and try a filling child inside a wrapping parent. Preserve the existing wrap fallback when the parent has no definite span.

### A5 — Resolve the requested mode first

Carry the original fixed, wrap or fill request to the normal layout decision. Give explicit style modes the same behavior as a hand-written view request. Keep a finite offset relative to its source mode as content and room change. Resolve width before taking the resulting line breaks for height. Compare `width=1e8` followed by an inner −12 with `width=None` followed by +12. Look for growth fed back from the previous frame. Reject any design that needs an extra view execution to know the size.

### F9 — Resolve the available span first

Use the finite extent the original request would get in this layout, including the room remaining at its origin. Apply the offset or rule to that span each time its inputs change. Route wrap and fill answers back through normal sizing. Test the same two nested edits as A5. Preserve the original mode at neutral and never use a previous styled extent as a new baseline. Reject stale first draws or a fixed result that stops tracking its parent.

**Decide.** Drag the parent while holding the style still. Then edit only the parent through style. With a 320 px parent and a 120 px child the entering difference is −200. A parent styled to 360 gives 160 under `parent + delta`, while a literal zero offset preserves the child's 120. Repeat with an inset, a minimum, zero room and a nested override removed. Record what the lambda actually saw, which mode survived and the realized rectangle. The example tests a proposed meaning for resolved spans. The user has fixed the zero, wrap and fill conventions. The treatment of offsets on an unbounded span remains open. Transfer to `cleanslate/style_flow_demo.py`, 138 Editor and a child in 169 Smart Home. Report the boundary between a retained view and a hosted child or absolute drawing. Never pin a user's window.

**Start in** `meltygui/core/rendering/gui_size.py`, `retained_gui_prototype.py`, `meltygui/core/styling/relative_style.py` (`style.__init__`, `told`, `_layer`) and `native/gui_prototype/src/declare.rs`. Current styles often discard `None`. Preserve missing versus explicit wrap through matching, caching and removal. Check `tests/test_retained_gui_layout.py` and `tests/test_layout_axes.py`.

## Structure

**Question.** Can I remove a widget from layout or give existing content a new expand/collapse control without editing the original view? Work on the [Camera example](GUI_STYLING.md#1-style-an-editable-dictionary) and on two ordinary named sibling calls. Try both a single widget and a contiguous group. The spellings below compete for the same behavior. They are sketches only.

```python
# Target the existing calls or rows
style(inside={"Exposure": style(hidden=True),
              "Aperture": style(branch="Lens"),
              "Focus": style(branch="Lens")})

# Alternatively, describe the change at the enclosing scope
style(hide=("Exposure",), branches={"Lens": ("Aperture", "Focus")})
```

Use two inspectors with the same labels and different identities. Hide Exposure in one. Make the existing Aperture and Focus rows a single Lens branch, close it, reopen, edit Distance and remove the style. Repeat with one widget alone. Reorder, scroll, reload and insert another row while closed. Also try hiding the whole Camera branch, its last visible child, an active text field and a control with a popup. Distinguish hiding the contents from keeping a collapsed header. Neither hidden content nor an empty gap should take a hit.

### A6 — Decorate an identified widget

Use existing path and name matching. Try single-target injection first. For several targets compare grouping adjacent matching siblings under a local key with a real wrapper around a named subview. Reuse the existing disclosure control. Show how repeated labels, different parents and two copies of the same group stay independent. Reject a solution that needs to fake an input edit, loses the key or label, or depends on scanning text painted after the fact.

### F10 — Describe a group at the parent

Try an explicit ordered set of children selected at their owner. Keep source order, avoid duplicating values and define the visible result when one member is missing, hidden or already a branch. Compare a short parent description with repeating the same decision on every row. Stress a noncontiguous selection. Explain a refusal or ambiguous case rather than silently moving unrelated rows. Reject if every new data item needs a manual rewrite or the original editor loses identity.

**Decide.** Prefer the spelling with which an author can predict the header's position and remove it cleanly. Test named calls separately from flattened dictionary rows. A hidden row loses its label, editor, allocation and navigation. A collapsed branch retains one operable header. Existing data, focus validity, the surviving scroll anchor and the view's return contract matter. Keep user choices by local identity across a reload and separate them from the application value. Test hide winning over an open request and the reverse transition. Transfer to the nested dictionary in `tile-view/theming_lab.py` and an ordinary widget in 170 Project Settings. Name the first unsupported scope. Do not infer arbitrary Python control flow from painted rectangles.

**Start in** `style_table.py`, `style_calls.py` and `relative_style.py` in `meltygui/core/styling/`, `meltygui/view/common/dict_view.py` (`Rows.window`, `Rows.flip`, `branch`, `draw_collection`) and `meltygui/core/rendering/keyed.py`. A collection paints its own labels and branches. Suppressing a leaf call alone leaves a hole. Check `tests/test_gui_any_view.py`, `tests/test_style_inside.py` and `tests/test_style_table.py`.

## Disclosure

**Question.** How should a style keep an existing branch always open or always closed, and what should the user see? Both approaches must work on an existing disclosure without adding a second one. Use a preexisting branch as the stand-in for an injected branch so this comparison can run independently of Structure.

Try a scoped `style(expanded=True)`, `style(expanded=False)` and removal as a provisional interface. Compare against the existing `expand=` initial default. Start with both possible stored choices. While forced, click the header and try the keyboard action. Change a sibling, switch forced direction, remove the style and reopen the window. Test an app changing the underlying choice while the override is active. Keep a distinction between the user's saved choice, what the app asks for and what is displayed.

### F11 — Keep the header locked

Keep the existing label, geometry and open indicator. Use the existing disabled treatment. Force the effective value where the open decision is made. Demonstrate that toggling via mouse, keyboard or a repeated app request cannot escape the forced state. Check whether users still mistake the header for a working button. Reject a one-time default, an invisible click target or a style that overwrites the saved choice.

### F12 — Remove the affordance while forced

Keep a plain section label for a forced-open group and a compact closed summary for a forced-closed group. Compare with removing the forced-open header while retaining its contents. Reuse existing text and layout paths. Verify stable identity, selection, indentation and keyboard order as the affordance returns. Reject if a group becomes impossible to identify, a second control appears or a sibling receives the override.

**Decide.** Compare `draw_collection` with 136 Tasks (`collapsing_header`) and 165 File Explorer (`tree_node`). Transfer to 166 Outliner with Expand all and Collapse all, and 118 Settings. A guest can assign the returned open bit straight back to its model. Trace that assignment, a subsequent external edit and removal. Show both the effective result and the model before and after. If a non-destructive override cannot be offered at that boundary, mark the case unsupported. Preserve balanced tree pushes/pops, leaf behavior, normal selection and unrelated buttons. Blanket suppression of events is a failure.

**Start in** `dict_view.py` (`Tree.flipped`, `Rows.grow`), `meltygui/core/rendering/gui_module.py`, `binding/core.pyx` (`set_next_item_open`, `tree_node`, `collapsing_header`) and `tests/test_gui_module.py`. Include a handwritten Python `if` as a scope boundary.

## Texture values

**Question.** Can texture feel like color with a user-defined number of coordinates? Both candidates use exactly this proposed caller. These names stand for procedural generators. Their visual definitions can evolve independently.

```python
style(
    textures=(METAL, GLASS, SOURCE_CODE, DISK, MEMORY),
    texture=lambda parent, delta: parent + delta + (0, 0, 0.4, 0, 0)
)
```

**Shared contract.** `textures` binds an ordered basis in the current scope. `texture` operates on float coordinates in that basis. Adding plain Python tuples concatenates them. Provide componentwise arithmetic with a tuple operand and an unpackable result so this expression produces five values, including a genuine fifth channel. Exercise one, five and seven dimensions. Keep the signed vector through inheritance and layers. Resolve appearance at the end. Never use a texture coordinate as the background alpha channel.

Use zero for an untextured background. As with color, take the resolved parent in this layer and the child's entering vector minus the entering parent. With a parent of 0.2 metal styled to 0.5 and a child entering at 0.3, the child should get 0.6 metal and another 0.4 SOURCE_CODE. When the additive rule is applied at three successive zero-difference levels, inspect 0.4, 0.8 and 1.2 before mapping to pixels. Subtracting 0.4 should recover 0.8. Distinguish binding the palette once from adding a contribution at each level. Try changing just one named child as well.

Compare (0.8, 0.2) and (1.6, 0.4) on two channels with the rest at zero. Normalizing the second gives the first. Can you still tell how strong the contribution was? Decide whether that strength carries useful information in this example.

### A7 — Signed contributions

Start with the ordinary background and add each weighted difference between a generated appearance and that background in linear light. Compare unrestricted signed contributions with a soft limit at display. Let moving one channel leave the coefficients of all others unchanged. Check cancellation, bright regions, negative values and the amount of still-visible base color. Reject a change to the stored vector just to make the preview look better.

### F13 — Bounded coverage

Keep exactly the same arithmetic until shading. For a visual alternative take positive weights, reserve spare coverage for the ordinary background, and normalize only when their sum exceeds one. Thus (0, 0, 0.4, 0, 0) must look weaker than the full channel. Show what users lose for negative inputs and above total weight one. Reject a sudden jump, normalizing every nonzero input to full strength, or allowing a visual limit to leak into the next layer.

**Decide.** Use the same five plain procedural signals for the first comparison. Test zero, one channel at a time, two at once, a total passing through one, overshoot, cancellation and reversal. Inspect the fifth coordinate alone. Compare two sibling palettes in opposite orders. A simultaneous permutation of bindings and coordinates should preserve the picture. With a different local basis, test mapping shared identities versus resetting the local vector. Never quietly reinterpret a disk as memory. Show a length mismatch, an empty basis, duplicate entries, a missing generator and a corrected edit. Compare a class edit with a direct rule. Transfer from 128 Palette Manager and nested colored cards to 130 Dashboard and the Camera dictionary.

**Start in** `meltygui/core/styling/relative_style.py`, `class_style.py`, `effect.py`, `binding/core.pyx` (`StyleValue`), `binding/relative_style.h` and `native/gui_prototype/src/texture.rs`. Existing style values and individual effect arguments are limited to four components. A look row currently holds 32 floats across arguments. Test a logical vector carried in multiple uniforms before redesigning storage. Record limits and interaction with an existing effect. Check `tests/test_relative_style.py`, `tests/test_style_effect.py` and the binding's `test_relative_style.py`. Coefficient motion should not compile a shader per value.

## Texture rendering

**Question.** At the midpoint of two textures, does the surface look like a convincing material? Test the same paths through the continuous vector space with two different ways to generate the pixels. Use fixed coefficients supplied directly to a private shader fixture. This pair does not need to wait for the new lambda implementation.

| Basis | Procedural cue |
| --- | --- |
| METAL | Fine directional grain and a broad highlight |
| GLASS | Soft translucent color and a narrow analytic rim |
| SOURCE_CODE | Rows of short and long aligned strokes with changing indent |
| DISK | Concentric tracks and occasional sectors |
| MEMORY | Banks of fine rectangular cells with sparse activity |

Generate everything from coordinates, math and deterministic seeds. No images, sampled screenshots, font atlases, source files or live machine data as texture inputs. Keep the backdrop, lighting, seed and scale identical for both candidates. For GLASS, generate the appearance procedurally even when no backdrop is available. Hold text, radius and geometry fixed while mixing. Reserve the all-zero vector for the existing background.

Judge the midpoint twice. Does it look like a convincing material? After seeing the endpoints, can you recognize which two went into it? Record the answers separately. A beautiful mixture can lose the cues that distinguish its ingredients.

### F14 — Blend appearances

Evaluate the contributing procedural appearances at a common sample point and combine them in linear premultiplied color. Use a fixed program with moving weights. Establish a clean reference at each pure endpoint, then look for doubled patterns, contrast loss and a midpoint that looks like a crossfade. Compare cost at one and five active coordinates without compiling per frame.

### F15 — Blend fields before shading

Have each generator contribute common quantities such as relief, roughness and tint. Combine those quantities continuously, then light the surface once. Use the same single-channel targets as F14. Avoid switching functions at the largest weight. Check whether opposing patterns lose all structure or an almost-zero coefficient abruptly changes orientation. Reject visible seams on reversal and any improvement that exists only while moving.

**Decide.** Start with a common strip of five endpoints, then metal → glass, code → memory and a loop through three channels. Use equal positive weights summing to one to isolate rendering from the signed-versus-bounded choice. Show all ten pairwise midpoints and a five-way mixture. Compare native-size text on 126 Calendar and 152 Weather. Transfer to 154 Node Graph and a scrolling card. Move and resize the same object. Compare coordinates attached to the card with a common field shared by adjacent panels, separately from the mixing test. Inspect seams, aliasing at two display scales, legibility, idle and cost. A continuous texture space need not imply a single spatial origin.

**Start in** `meltygui/view/common/texture_view.py` for procedural references and [the existing effect interface](GUI_STYLING.md#what-a-fragment-can-read) for the fixture. Reuse the same generated primitives or equations on both sides. Compare with a neutral background and a simple two-color gradient. Check `tests/test_texture_view.py`, `tests/test_style_effect.py` and `tests/benchmark_style_effect.py`. Keep `draw_texture` working independently.

## Combined inspector

**Can you turn an unfamiliar application into its own design tool?** A2 owns the complete gesture, from picking a result to editing its source and undoing from the editor. F2 independently picks an unfamiliar raw ImGui caller, finds something worth dragging and tries the same build. The lead judges it live. Keep the known examples as controls. No other pair depends on this tree.

Have F2 move the source behind an unannotated helper and introduce a limit without telling A2 where. Repeat the edit. Can you bring the inputs to the pointer, preview the shared effect and change just this use while an equal, unrelated value stays independent? Compare an ordinary divider drag with [Dangerous mode](#dangerous-mode). Keep holding through the first limit. Watch the width and minimum in source, reverse, release and undo. Check persistence separately after reopening.

Record each hint the prototype needed. Wave one found a gap input given a root class and known buttons. Its size demos connected the width to a known minimum by hand. The open question is whether the running tool can discover the limiting source and continue the same gesture. If discovery fails, supply the missing input explicitly and test the rest of the interaction.

**Lead with the live editing loop.** A2 connects the right-click target to the source-backed field, using the shared and independent buttons first. F2 tries the same interaction on another caller, changes the source during a drag and checks for stale targets. Compare known ownership alone with ownership plus measured sensitivity for the two-input gap. Verify both directions and an extreme reversal before judging the combined appearance.

**Try changing scope under the pointer.** Starting at one float in Camera, preview a change to just that call, floats under Camera, then every float. Show which items would change before writing. Compare with typing an `inside` rule. Include a same-named float elsewhere. Insert a field and compare the preview with the actual matches. Try two scopes that overlap without nesting. Selecting the owner of a shared value and creating a selector for several independent values are separate choices.

1. Start with the ordinary Camera dictionary in a fixed-width inspector, an independent second copy and a following button. Verify baseline, an empty style and zero offsets.
2. Fill width and wrap height. Hide Exposure. Close Lens over Aperture and Focus. The following button should move up once and remain clickable. Restore Lens and verify that Distance, focus behavior and independent branch choices survived.
3. Force Focus open, then closed. Resize while closed. Remove the override and inspect the user's choice. A parent forced shut must hide a forced-open descendant until its parent reopens.
4. Sweep SOURCE_CODE from 0 to 0.4 and back, mix metal with glass, scroll and toggle the branch. The texture should not resize the inspector. Resize the inspector again and check the texture stays attached. Repeat with a real font edit using the selected Fit behavior.
   Try the [same-color comparison](#what-should-stay-recognizable) in both inspectors. Swap their positions, collapse and reopen the branch, then change one renderer. Can you still tell which representation you are editing and which value the two share?
5. Remove all styles, then repeat in a different order. Compare visible geometry, scroll position, hits, persisted preferences, idle and frame cost with the reference. Repeat on a new caller. Keep each failure tied to the smallest combination that produces it.

## Type

**Question.** Can a slow drag feel continuous while stopped text stays sharp and lines break in the right place?

**Same input.** Use `font_size=[18 * (k**i - 1) for i in range(4)]` with a uniform family, on the 18 pt reference. The stops are signed offsets. Show the realized level and face. Start with DejaVu Sans. Change to JetBrains Mono, DejaVu Serif and Inter in separate runs. Use a short nonwrapping label, 129 Headphones, 156 Sales Sheet and 134 Notifications. Repeat with a real font push and with the slider edits arriving before the bake finishes.

Sweep `k` from 0.880 to 1.080 in 0.002 steps and back. Pause at 1, reverse near 0.903, then repeat a fast drag with fewer samples. Compare a prewarmed pass and a new size in a normal window. [The recording check](#reading-the-original-videos) explains why to compare the same input on the same submission. A rule like `parent + delta * k` scales the written difference. It is a separate useful control, especially when `delta` is zero.

**Typography as a cue.** After the motion comparison, show the same value in two roles. Hold the wording and palette constant while varying typeface, weight and size one at a time. Then try text color alone and combine typography with surface changes. Swap positions and try a compact view. Which cues still tell you what you would edit? Check that the distinction survives a size sweep and the final font bake.

### A1 — Fractional metrics

Keep the requested size through measurement and baselines. Try deriving fractional advances and line heights from adjacent sizes of the **same face**, reusing baked glyphs or the existing stand-in path. Compare continuous advances alone with continuous advances and line height. Keep glyph positions, wrap, caret and selection on the same measurements. At exact baked sizes compare with stock. Reject if a later bake moves a line, stationary text softens, or moving glyphs drift off the pen.

### F1 — Finer steps

Keep today's native measurement and raster coupling. Try half, quarter and eighth point selection consistently through lookups, memoization and stand-ins. Keep the same cache and bake budget. Find the coarsest step that feels as good as the next one. Check for a second rounding site before concluding that finer steps do nothing. Reject if smaller steps only shift the stutter to the bake, blur the result or grow the atlas without a visible win.

**Decide.** Watch the price and the rightmost number before looking at the wrapping caption. Track repeated unchanged samples, largest baseline or advance step between real wraps, number and location of wraps, motion at release, new faces/sizes and bake time. A real extra line may shift the grid. A stationary price pulsing at unrelated thresholds is a different problem. Transfer to 141 Field Notes and the editor caret. Prefer F1 if indistinguishable. Choose A1 only if its advantage survives a cold drag and release.

**Start in** `fonts.py` (`FontManager.styled_font`, `sized`, `_stand_in`) in `meltygui/core/styling/`, `binding/relative_style.h` (`FontRun`, `Style::text`) and `binding/font_bake.h`. Check `test_font_loading.py`, `test_relative_style.py` and the binding's `test_font_stand_in.py` and `test_style_font.py`.

## Fit

**Question.** When text grows, which rectangles should move? When it shrinks, can a card regain useful space without making controls hard to use?

Use the Type sweep on 169 Smart Home and 121 Inbox. First change only one text stop at a time by ±2 pt to find the actual owner. Then sweep all stops. Smart Home has a fixed room height and a note measured **before** opening its child. Inbox measures tag widths but writes a 16 px height. Separate measuring in a different font from genuinely running out of room. Use 134's quoted text as a contrasting measured block.

**First result from Fit.** Both candidates start with the same private, source-backed example. Compare editing a shared color in the editor, the tree and a live control. For the numeric case, A2 tries to trace a gap back to its input through a plain drawing helper. F2 edits the known input directly and checks which uses respond. Repeat after moving the input. Compare what source each can identify, what it can write and what actually changes. Check the original field separately from the visible change. Both Fit approaches below use the same known input even if discovery fails.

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

Supply the combined inspector with a two-input gap example. Compare a direct source edit and a drag on the resulting gap. Show what changes when the developer keeps the label inset fixed, then lets it move. Record the result beyond the exact range, including any dead travel in the control.

### A3 — Measured placement

Use the existing relations to identify which adjustable advance or partition can realize the requested change. Compare the exact fit with a partial solution that keeps each responsive direction and lets the developer choose which relationship to relax. Try direct manipulation of the driving input when the inverse is inconclusive. Measure how much of each requested change survives. Verify combined changes against the actual drawing. Separate a missing relationship, missing source and failed fit. Unknown motion is unsafe to treat as a fixed edge. Reject if helper extraction loses a working gap, or a label, panel or local clip stays behind.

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

**Question.** How much can I change together, and how easily can I separate those changes again? Make conversations airier without making the timestamp feel like a separate row. Reverse just the spacing change while keeping the new typography.

Use an editable dictionary containing a nested dictionary, text, a number and a Boolean, the retained three-card feed, 59 Form and 29 Chats. Start with no style. Use a single dial `d` from −1 through 0 to 1. On a reference card aim for an 8 px gap becoming 4, 8, 12 px, an 18 pt principal label becoming 16, 18, 20 pt and a secondary label staying 2 pt smaller where the written difference is −2. Keep the text contrast and the card's internal spacing recognizable. The reference targets match strength. Transfer is judged by the relationship.

Try each recipe starting from the source and again from the visible result. Separate the effort to set up the rule from the effort to use it repeatedly. Count the steps to find the right scope, change it, see all affected uses and reverse it. Include a control that restyles itself. Use a direct edit of the underlying field as the reference if the inspector is unavailable.

**Keep an intermediate design.** After the matched comparison, mark a useful combination of spacing, type and light mid-drag, push further and come back. Compare the two endpoints alone with a relative rule passing through all three settings. Edit just the spacing at the midpoint through its source-backed field, then change the base font and try the rule on a fresh caller. Count how many values you have to retune. Use the same live values in code and on screen.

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

**Review each wave.** Allow two minutes of motion for wave one and one minute forty for wave two, plus hands-on review. For each pair, show three synchronized panes in shuffled order with one shared dial. Include the stock styled version. For Light the reference is uniform strength. For Authoring use one flat set of signed offsets calibrated on the reference, plus the two candidate recipes. Keep a plain reference available. Show a ten-second edit on the development case and ten seconds on transfer, then stop. Swap positions on a close call. Use the 30-screen wall to spot common pulses, followed by the live, readable layouts to make the decision.

Ask **what would you miss if you went back to the old version?** Reproduce the strongest edit on the reference. Show the extra steps it takes or the first change you cannot reproduce. Once familiar with each version, how far can you push the design and how quickly can you act on an unexpected result? Record the first loss of control as you reach the source, edit it and reverse. A dramatic or ugly intermediate composition can be intentional.

Ask **which one would you keep dragging, and where did it first surprise you?** Record the choice, tie or neither and the moment.

Ask **what could you still recognize, and what became easy to confuse?** Briefly reduce the grid until labels are hard to read, then return to native size to check the actual interaction. Record this separately from which version looks best.

Then show the caller code. Can the reviewer identify which value to edit, predict the next move and change just that property? A surprise in a transfer case gets a second look. Compare coverage before breaking ties. At equal reach and usability prefer stock on a tie, then the simpler explanation between improvements. Keep a result that only works in one context labeled that way. No pooled score.

**At the end of wave two, reuse the same slots.** Only combine candidates that showed a visible benefit. Use fresh comparison trees. Keep each individual result reproducible. A2 and F2 finish their inspector check before taking the Fit × Space comparison. Each combination has one implementation owner. The lead personally tries the interactions and judges the live design in context. The second agent looks for counterexamples. Start with the reference, each single winner and the combination. If the combination loses, remove one change at a time. Compare these combinations independently before assembling a final candidate.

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

**Finish when** the developer can make sweeping edits on a new caller, reach the intended source from the result, see the change propagate back through the UI and keep editing through reversal and release. Check the range, input and frame cost above. If the evidence is mixed, retain the working behavior and name the smallest remaining design choice. Move only the demonstrated changes into the shared implementation. Leave the comparison machinery outside the app.
