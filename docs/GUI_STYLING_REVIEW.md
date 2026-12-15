# MeltyGUI styling review

**15 December 2026 | Relative layout and style composition**

The goal is to redesign an existing UI through styles alone. Our working example is Entry Points embedded in Tile View. **Measured margins work on several real layouts. A general reset followed by level-based formatting is still a design target.**

For runnable examples use the [styling guide](GUI_STYLING.md). See the [decisions](GUI_REQUIREMENTS.md#18-styling), [implementation map](GUI_PROTOTYPE.md#relative-layout), [measurements](#coverage-and-correctness) and [next milestone](#next-milestone). The [earlier review](#authoring-review-from-12-december) covers selectors and effects.

## How far to infer layout

**Stop when the visible behavior is reasonable, predictable and stable over time.** Several hierarchies can explain the same drawing. Exact agreement with the author's structure is useful diagnostic evidence, never a completion criterion. Add complexity only when a real interaction exposes a problem.

1. **Group what should move together.** Start from the unstyled drawing. Use containment, alignment, repetition and spacing to find local groups. When several explanations fit, use a simple convention. Splitting a 12 px gap equally lets either sibling adjust its share without discovering which line of code the author thought of as spacing.
2. **Keep the grouping stable.** Carry the same groups through style layers and slider edits. When content or available space changes, favor existing relationships where the evidence is ambiguous. A row can wrap into two lines. Unaffected rows should keep their style levels.
3. **Check the visible response.** Use measured movement to apply the change where supported and retain native placement where it cannot be verified. A plausible grouping can differ from the reference tree. A button that moves away from its hit target, a stale clip or a jump between identical frames still needs fixing.

For example, adding a third column can legitimately narrow the first two. If their gap still has room, losing its 12 px style adjustment just because the grouping heuristic changed is a [visible failure](#stability-in-real-layouts).

## Local style rules

**Design decision.** A rule should work from the element’s relationship to its immediate surroundings. The same rule should give the same answer for the same local inputs whether the chat is in the Chats list or inside a repository. Leave `current`, `original` and `depth` out of the lambda interface for ordered layers. Existing margin rules can still request `depth` today.

One way to keep level lists local is to pass the remaining stops down the tree. After the parent takes 16 from `[16, 12, 8]`, each child receives `[12, 8]`. The renderer can retain geometry and identities internally without exposing the number of ancestors or the history of a value.

An inferred paragraph should be as styleable as a drawn rectangle, including a background. Let lambdas express how tightly to space items. The treatment of small controls is still open.

### Reset, then format

Start with two paragraphs, each containing two lines. At line origins 0, 20, 62 and 82 px the grouping engine found two paragraphs. At 0, 20, 40 and 60 px it found one, even when given the previous grouping. **Keep membership stable across style layers** so the second layer can still address both paragraphs after the first removes whitespace. Actual application changes can require regrouping.

**Proposed evaluation model.** Resolve the reset and the design in order before applying the combined placement. The API for composing layers is open.

| Local input | Meaning for an additive property |
| --- | --- |
| `parent` | The enclosing element’s resolved value in this layer |
| `delta` | Child minus parent, both at entry to this layer |

Returning `parent + delta` preserves the local difference. With an 18 pt parent and a 12 pt child, raising the parent to 24 pt takes the child to 18 pt because its offset is −6 pt.

Recompute each difference after every layer. If a reset sets both sizes to 16 pt, the next layer starts with a zero offset. Raising the parent to 20 pt now takes the child to 20 pt too.

## Shared space and visual ownership

### A 12 px gap has two local contributions

The agreed convention for ambiguous spacing between siblings is to measure the gap once and give each facing side half. Keep the contributions separate as styles compose.

| Layer | A trailing | B leading | Requested gap |
| --- | ---: | ---: | ---: |
| Enter styling | 6 px | 6 px | 12 px |
| Clear A’s contribution | 0 px | 6 px | 6 px |
| Double B’s contribution | 0 px | 12 px | 12 px |

Splitting the intermediate 6 px again would incorrectly produce 3 + 6 = 9 px. The proposed owner of the physical change is the enclosing layout. It combines the requests once and changes the measurement that actually controls the gap. Here the final gap already matches the measured one.

**Open question.** A 12 px parent inset could be shared padding, centering slack for an 80 px item in 104 px, or extra clickable area. Automatically splitting every inset risks disturbing alignment or removing hit area. Keep that decision separate from the sibling convention.

### What works today

- **Grouping.** The native hierarchy infers groups from paint, alignment and spacing. It uses previous relationships to stabilize ambiguous breaks. Coincident sides share margin stops independently. The usage pie and its wedges can move with the metadata line as a unit.
- **Measurement.** Rust source analysis and the ImGui recorder trace selected arithmetic, guards and cursor advances. The inspector shows signed edge responses. A zero is a measured stationary edge. An unknown response supplies no such evidence.
- **Placement.** Retained views can move siblings, grow wrapping panels and solve both axes. Hosted views recognize some row and column calculations separately. Both paths check fixed allocations before applying signed gaps. The first containment check can reject a placement. It does not repair overflow.
- **Entry Points.** Six margin combinations matched in a 792 px hosted view with synthetic chat data. Adding 10 px to each column gap reduced both flexible lists from 339 to 329 px, kept the 62 px Dock at x = 365 and preserved the outer edges. A simultaneous 6 px bottom margin changed the row advance from 60 to 66 px.

### What the reset would change

Today a margin is an adjustment to authored spacing. With an 8 px gap, a zero-returning lambda left 8 px. Nested level lists requesting −8 and then +5 produced 13 px. A single −3 adjustment produced 5 px. Existing scopes can replace a rule. Explicit ordered composition needs its own defined behavior.

## Coverage and correctness

**15 December 2026.** These checks answer different questions. Visual grouping uses anonymous geometry. The [ImGui gauntlet](DEVELOPMENT.md#the-imgui-layout-gauntlet) exercises real drawing code. The independent Astra review used 140 screens. The repeat below includes 30 more screens with fonts, images, controls and other widgets.

### Grouping

On 1,747 measured layouts, exact group membership scored **0.610 mean F1 per scene** and **0.528 averaged equally across source families**. Document and widget structures are proxies for visual intent. The 19 authored controls and six sequences covering 26 frames scored 1.0. The sequences supply stable IDs. These scores do not measure placement, hit testing or identity recovery.

### Drawing and placement

| Check on 170 screens | Result |
| --- | --- |
| Ordinary hosting | 69 hosted. All 101 using `with imgui.begin_child(...)` failed because the host closed the child twice. |
| Hosting with the harness workaround | 170 hosted. Native margins changed the vertex data on 69 screens. The other 101 stayed unchanged. None used measured placement. |
| Explicit solver | 81 clean traces, 35 screens with adjustments, 17 with sampled targets. No verified placement in 486 requests. The separate control placed 12 of 36 as predicted. |
| Recorder | 161 screens returned counts. Of 221,446 coordinates that moved, 217,565 had unknown responses. Six predictions were wrong, all on screens 162–164. Nine screen readouts failed. |
| Input discovery | 84 clean traces. Two inputs on screen 163 produced wrong replays. |

Tracing where the [solver](../meltygui/core/styling/layout_inverse.py) stopped showed 202 requests with no usable geometry objective and 275 without a usable measurement direction. Only nine reached the numerical fit. The extra 30 screens added no sampled solver requests. The immediate bottleneck is building the equations.

### Failures to reproduce first

- **Recorder.** In [Mixer](../tests/gauntlet/screens/162_mixer_controls.py), [Inspector](../tests/gauntlet/screens/163_inspector_controls.py) and [Colour grading](../tests/gauntlet/screens/164_colour_grading_controls.py), increasing a child width by 1 px moved two coordinates per screen by 1 px where the recorder predicted zero. In Inspector, also vary `STATE["panel_width"]` and `LABEL_WIDTH` independently.
- **Clipping.** Three 40 px cards painted at 36, 26 and 16 px on first draw and reorder. A forced redraw showed all three at 40 px. Placement moved vertices while the local draw clips stayed behind.
- **Reuse.** Switching a Boolean between spacing expressions left a cached height of 168 px after invalidation. A fresh recording gave 186 px. Numeric guards alone do not cover every branch.

## Interaction cost and next steps

### Stability in real layouts

| Reproduction | Observed behavior |
| --- | --- |
| Add a third column in a 420 px view | The first styled gap went from 22 to 10 px and returned to 22 px on removal. The unstyled gap stayed at 10 px. A two-column grouping rule added an implied parent. |
| Pass available width through a helper parameter | A hosted list lost nested spacing. Its scroll range fell from 59 to 19 px. |
| Reveal an Entry Points task by 0.1% | The next repository moved 10.99 px with a 10 px margin and 0.99 px without it. The full margin arrived at once. |
| Decorate two different hosted modules | Both received the later margin. The two style lookups used the same renderer name despite different state IDs. |

### Frame cost

A Linux OpenGL run on an RTX 4090 measured the hidden host over 40 sampled frames per case. These are medians in milliseconds for **one retained view** drawing a list. The view height was capped at 8,192 px. Timing excludes display presentation.

| Submitted rows | Forced redraw | Changing margins | Reversing order |
| ---: | ---: | ---: | ---: |
| 128 | 0.62 | 1.52 | 5.23 |
| 512 | 1.93 | 5.40 | 21.25 |

Margin changes reused the recording. Every reversal rebuilt it. Idle checks executed zero view bodies. The separate 512-child redraw benchmark measured 5.83 ms median and 6.19 ms p95 in the independent review. It exercises a different workload. At 120 fps a complete frame has about 8.33 ms.

## Next milestone

**Recommended test.** Use one unmodified hosted screen with two text-only paragraphs, a painted equivalent, a clickable row and a partially opening child.

**Check a sequence.** Increase a margin in small steps, reverse it and return to the starting value. With room available, the gap should grow and shrink with the edit and return to its starting size. Watch for drift, flicker and unrelated changes of level. Repeat while opening the child and resizing through a line wrap. Allow the wrap itself and check that the layout settles without oscillating.

1. Fix child lifetime, replay accuracy, clips, branch invalidation and guest identity. Require matching pixels, hit targets and scroll extents on first draw, after reordering and on a warm redraw.
2. Give ordinary text and draw-list text stable visual identities. Track paint, allocation, hit bounds and clipping separately. A generated background should follow its paragraph’s clip, create no input target and add no new level.
3. Normalize margins, font family, size and weight. Then style by level. Both paragraphs must remain independently addressable. Remeasure wrapped text and verify continuous motion through opening, reversal and scrolling.
4. Measure the interaction itself, including reorder. Require one body execution at most per frame and no work while idle. Use the same screen to evaluate padding and sizing before broadening widget coverage.

The implementation order is a recommendation. The composition syntax, parent insets and small-control policy remain open. Persistent branch reuse and broader widget support can follow this test.

---

## Authoring review from 12 December

These earlier observations cover the application interface and effect experiments. The [current milestone](#next-milestone) above takes precedence for layout work.

My recommendation is to keep the current authoring model and make it easier to answer two questions while editing an app. **Which rule produced this result? What will make it update?** I would tackle those before extending the effect syntax.

This is a review of the Rust `@gui` implementation from the perspective of someone building against it. The recommendations below are proposals. The [usage guide](GUI_STYLING.md) describes what works today. [GUI_REQUIREMENTS.md](GUI_REQUIREMENTS.md#18-styling) records decisions and open questions.

## What I would keep

**The view can stay ordinary.** In Tile View, I used the same `draw_any` call for six glass treatments and six other surfaces. The dictionary, its editors and the code that writes an edit back into the dictionary stayed the same. Selecting `draw_collection` for the panels and `draw_float`, `draw_bool` and `draw_str` for fields gave me independent control over legibility. When the first bright background washed out the keys, I could darken the label area in one shader without changing any editor.

**The useful unit of reuse is small.** A magnifier needs a centre, a sample position and a zoom. I could reuse the same fragment body at different sizes, drive its zoom from Python and let the renderer supply the backdrop. A second lens worked by drawing another shape. I never had to allocate a texture or coordinate a render pass in application code.

**Matching each property separately is worth preserving.** A rule for floats inside Camera can supply the typeface, and a rule for Distance can override just its weight. This is particularly helpful when the author of a component and the author of the surrounding app make different decisions. A replacement view also keeps the caller's identity and compatible state. The counter in the guide is a small test of why that matters.

**Live editing works best when values have a clear owner.** A named effect declares its parameter types once. The app keeps a setting in `@save`, and a rule reads it. I can move a slider and see a new image without asking a view to draw itself continuously. For intentionally source-backed tuning, `@save(to_code=True)` puts the edited literal where I would otherwise type it.

## Where I had to read the implementation

### 1. A data path, a view call and a fill are three different things

Consider `Camera → Focus → Distance`. A developer looking at the screen sees nested boxes. The collection walks the dictionary, paints several of those boxes itself, and calls an editor for Distance. A selector can use Focus on the way to Distance. A swap for Focus alone has no function to replace. Conversely, a radius rule can see several enclosing fills within a single view call.

This also explains a surprising result with glass. Applying it to the collection changes branch backgrounds. Applying it to the fields alone changes only the editors. A lens drawn over the completed panel can distort the text too. These are three useful effects.

**I would start with an on-demand explanation for one selected item.** Show the data path, the call that drew it, and the fill or text owned by that call. For each property, show the winning row and the reason the next candidate lost. For example, after adding the guide's optional Distance row, I would want to see the following.

> Camera → Focus → Distance is edited by `draw_float`. The row `('Camera', float)` supplies the face. The row `'Distance'` supplies the weight because it ends in a name. The key label is painted by `draw_collection`.

A first version could reconstruct this from the declaration and selector table only on request. I would avoid retaining an explanation for every call on every frame. Verify it against a flattened branch, a swapped view, a string key overridden by `name=`, and two competing rows that win different properties.

[Collection layout](../meltygui/view/common/dict_view.py) and [call matching](../meltygui/core/styling/style_calls.py) show the two sides of this problem.

### 2. The same lambda syntax hides different update costs

A font rule, a block's table rule and a shader value can all read a slider. They are checked at different times. This is the biggest obstacle to predicting whether a live edit will be visible.

| Edit | Current observable result | What I would expose |
| --- | --- | --- |
| Change a setting read by an ordinary font or colour rule | A relevant push, declaration or view run must recheck it. Changing an unrelated global can leave the old answer on screen. | Which call last asked for the rule and what would run it again. |
| Replace a selector table through a block rule | The runtime rechecks the rule on incoming frames and can rerun the body that opened it. | Which row was added, removed or changed. |
| Move a shader value | The pass can replay with new parameters and no view body run. | Whether a value changed and which pass replayed. |
| Change `reach` | The owner runs to rebuild geometry. | That the extra pixels around the fill changed. |
| Read `time` in a live shader | The surface asks for more frames. | Which linked program is keeping the surface awake. |

**Expose why a view ran.** The guide documents the distinction. The next step is to show it in the existing diagnostics. Keep ordinary rules demand-driven until a controlled comparison shows what rechecking every rule would cost. Test one setting bound to a font, a table, a uniform and a reach. Change it with the owner active, with only a sibling active, and with the app idle. Count body runs, compositions and frame requests separately.

[The refresh code](../meltygui/core/styling/relative_style.py) and [tests of changing values](../tests/test_style_effect.py) give a starting point.

### 3. Shader strings lose the editor's help

In the dictionary demo I combined the liquid-glass helpers, a material body and a shared finishing step. The neon material already declared a variable called `edge`. The finishing step declared it again. Only the neon tile failed, and the original fill still appeared. Renaming the second variable fixed it. The compiler reported a line in the assembled shader, leaving me to work back to the Python string.

**Report errors in terms of the shader the developer wrote.** Identify the view or tile, the effect's position in the list, the user-body line and the exact compiler message. Show a short excerpt and make the generated GLSL available on demand. Where a Python string combines multiple fragments, report the assembled body line honestly. Only jump to a Python source location when the mapping is known.

Then consider GLSL highlighting and completion for the names supplied by `effect`. Preserve the short string form and the fallback that keeps the app usable. A good acceptance case is two stages using the same parameter name legally, followed by a redeclaration within one body. Only the bad body should be flagged, and one bad program used by 100 fills should yield one diagnostic per compilation.

[Shader assembly](../meltygui/core/styling/effect.py) and [native compilation](../native/gui_prototype/src/texture.rs) are the two places that need to agree.

### 4. Glass makes render boundaries visible

The rule I want to remember is “sample what was drawn earlier here.” It works for overlapping shapes in one pass. A popup or independently rendered window may have only its own content available. An opaque fallback and an empty backdrop can look very similar.

We found a separate correctness bug while testing. A pane that became glass after promotion to a texture lost its backdrop. Caching an ancestor could do the same thing. The current implementation keeps the path to the shared pass open while a reader needs it. Independent tests covered two readers, one leaving or retiring, and the ancestor becoming cacheable again when the last reader left.

**Show the boundary on inspection.** Identify the nearest pass boundary and whether the linked shader actually reads the backdrop. Include a small example of glass over a pattern in the same view, in a child and in a separate popup. Treat cross-window sampling as a separate design decision. It needs explicit answers about ordering, which pixels are available and the cost of acquiring them.

[Raster selection](../meltygui/core/rendering/retained_gui_prototype.py) and [cache transition cases](../tests/test_style_faults.py) cover the shared-pass behavior.

### 5. Small inconsistencies interrupt experimentation

- **Constants, resolved.** A scalar or four corner offsets now work. `radius=8` adds eight pixels to each written corner. `radius=lambda: 8` sets each radius to eight pixels.
- **Margins, resolved.** The rule now receives four sides together. It may return a scalar, a tuple in left, top, right, bottom order or `None` to skip the element. See [relative rules](GUI_STYLING.md#write-relative-rules).
- **Scope.** A literal `inside` table replaces outer rows. A rule can extend them. `effect` and `base` stop at the directly styled view. I would keep these defaults for now and show how to target one call, a path or every view with `object` side by side.
- **Effect composition.** The current list already covers ordered interior stages and underlays. I would wait on arithmetic for whole effects until a real example needs it. Adding a glow, blending two results and stacking two lenses describe different operations.

## Evidence from the lens experiments

I measured the centres of orange marks in a rendered calibration scene. The original grid spaced them 20 pixels apart. Each lens sampled toward its centre. At the centre of aligned lenses, the magnifications multiply. The geometry bends near the rim, so the same number does not describe every pixel.

| Lenses | Original glass, approximate centre zoom | Calibrated 1.5× lenses | Measured centre spacing, calibrated |
| --- | ---: | ---: | ---: |
| None | 1.00× | 1.00× | 20 px |
| One | 1.22× | 1.50× | 30 px |
| Two | 1.49× | 2.25× | 45 px |
| Three | 1.81× | 3.375× | about 68 px |

Two practical lessons came out of this. First, each pass enlarges pixels already drawn, so letters soften with repeated magnification. If crisp, enlarged text is the goal, render it at a larger font size. Second, a shadow drawn across the entire footprint darkens the backdrop the next lens reads. Restricting it to the outside edge kept the centre bright. The lens clips were experiments. The [guide](GUI_STYLING.md) includes a runnable two-lens version.

## Effect and selector measurements from 12 December

On the Linux OpenGL test machine, the hardened build's 512-child full redraw averaged **3.94 ms** in the paired run. With 200 unrelated selector rows it averaged **5.79 ms** in the separate table benchmark. The 512-fill effect benchmark measured **0.47 ms** median CPU submission for one shared effect block and **0.92 ms** when every fill sampled the backdrop. The latter took **3.76 ms** through GPU completion. These are different workloads. Subtracting the two redraw numbers would not isolate the cost of selector lookup.

The measurements are a local snapshot from an RTX 4090. To repeat them on a reserved desktop, use the same display, driver, calibration state and frame counts for each comparison. Run from the MeltyGUI checkout.

```sh
.venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 120 --warm 12 --output /tmp/style-redraw.json
.venv/bin/python tests/benchmark_gui_redraw.py --trees 2:512 --hot --tables --frames 45 --warm 8 --output /tmp/style-tables.json
.venv/bin/python tests/benchmark_style_effect.py --frames 60 --warm 8
```

For correctness I would keep the [selector](../tests/test_style_inside.py), [effect](../tests/test_style_effect.py), [dispatch](../tests/test_style_calls.py) and [fault](../tests/test_style_faults.py) suites together. Visual parity alone can miss a shader that fell back, a second body run or an idle frame request. Pair pixel assertions with counters and a return-to-idle check. These observations cover Linux OpenGL. I did not verify the same behavior on macOS.

## Remaining authoring questions

1. Map shader errors back to the failing stage and expression.
2. Make the winning rule and the owner of a drawn item inspectable. Include the reason for a redraw and the backdrop boundary when relevant.
3. Revisit broader rule refresh, effect arithmetic and cross-window glass only with specific use cases and measurements.

The most useful next test is to hand a developer the camera example and ask them to change only Distance, explain why Focus cannot be swapped there, and make a slider animate a lens without rerunning the inspector. If they can do all three without opening the renderer source, the interface is doing its job.
