# MeltyGUI styling review

**15 December 2026 | Relative layout and style composition**

## Design direction

[Designing Melty](DESIGN.md) describes the goals across the project.
For styling, try writing the rule from memory and then changing it while
watching the layout respond.

**Design for the developer who uses this tool every day.** The person
writing the style is also the person navigating the result. They can
invent their own visual conventions, apply them across an application
with a few rules and change their mind as they work. Favor a control
that turns a long sequence of edits into one quick gesture, even when
it takes practice to learn.

**Let the design break without breaking the ability to design.** Push an
edit to extremes, see it immediately and change direction. Try a useful
approximation before limiting the range. The [live editing loop](GUI_STYLING_TRIALS.md#live-editing-loop)
works toward making the code and the running UI two ways to edit the
same thing.

**The app supplies the starting layout. The style author does the design.**
The original example was a heading that stays two points larger than its
subheading as the typography changes. The same idea applies to a label's
contrast against its background and the space between two rows. A useful
style can preserve a relationship, exaggerate it or replace it.

**What becomes practical to try?** Often you discover the design while
editing. In the [test layouts](DEVELOPMENT.md#the-imgui-layout-gauntlet),
try giving conversations more breathing room while keeping timestamps
close to their messages. Then go further. Can you move from a dense
overview to a spacious reading view in one gesture, stop at an interesting
point and change just the relationship that caught your eye? Try the
same rule in another app.

First judge the range of designs you can reach and the effort of moving
between them. A surprising result can be worth keeping. Improve
predictability by helping the developer see and steer the change.
Keep the full range available.

- **Expressiveness.** Which changes can I combine or control independently without knowing how the app draws a row?
- **Predictability.** Can I tell which gaps will grow and which will stay tight?
- **Continuity.** Do the rows move smoothly throughout the edit and return to their starting positions?
- **Transferability.** Does the same rule give a similar result in another layout without special cases?
- **Recognizability.** Can I still find the same item in another view and distinguish it from a similar item here?

The [two-wave plan](GUI_STYLING_TRIALS.md#what-should-stay-recognizable) explores how
typography, color, texture and shape can carry different parts of that information.
A shared color can express a relationship while the typeface tells you which
representation you are editing.

Keep the heuristics simple. Use differentiation to explain surprising motion
or improve an edit. Prefer an approximation that feels right and keeps the
UI usable over extra complexity that only improves a numerical score.

| Question | Where to look |
| --- | --- |
| What did Lukas decide? | [Current decisions](GUI_REQUIREMENTS.md#local-style-decisions) and the dated history in [section 18](GUI_REQUIREMENTS.md#18-styling) |
| What can an application do now? | [Working API](GUI_STYLING.md) and [levels by property](GUI_STYLING.md#style-levels-today) |
| How does placement work? | [Runtime paths](GUI_PROTOTYPE.md#relative-layout) and [measurement examples](GUI_STYLING.md#measured-relative-margins) |
| What did we verify? | [24 studies and cross-checks](GUI_STYLING_EVIDENCE.md) and [reproduction](DEVELOPMENT.md#reproducing-the-styling-studies) |
| How do we tell what pushes what? | [Automatic differentiation, replay and inverse placement](GUI_LAYOUT_AD.md) |
| Where does the prototype stop? | [Current capabilities and readouts](GUI_STYLING_EXPERIMENTS.md#where-we-are) |
| What is still a proposal? | [Next milestone and open decisions](#next-milestone) and [experiment sequence](GUI_STYLING_EXPERIMENTS.md#proposed-sequence) |

### How the design evolved

- **30 November–1 December.** An ordinary ImGui app and a Melty view
  should both be styleable from outside. The view draws normally. Draw-list
  interception was the first technique explored.
- **9–14 December.** Keep styling knowledge out of views and `draw_any`.
  The later decision allows a view to observe styled measurements so text
  can reflow, provided the layout settles. Numeric values are signed offsets.
  A rule supplies its result. Overlap can be deliberate.
- **14 December.** In Entry Points embedded in Tile View, the usage pie
  should travel with its metadata line. A margin on a conversation should
  move its siblings. Those are separate questions about grouping and
  movement. Measurement and automatic differentiation explore the second.
- **15 December.** Use simple local rules. Preserve useful structure when a
  style removes the visual clues that revealed it. Aim for a general working
  sequence before accumulating special cases. The 24 studies improved the
  examples and controls. They did not select a replacement algorithm.

### Trace one edit

In an isolated Entry Points experiment a chat was halfway open. Adding
1 px to its full height moved the painted bottom by 1 px, the enclosing
panel bottom by 0.5 px and the next cursor position by 0.5 px. Moving only
the reserved space left the paint behind. One rectangle cannot describe
all those responses. The experiment used extracted calculations and a
stand-in painter. How a margin should enter during reveal remains open.

| Responsibility | Question to ask when a style behaves unexpectedly |
| --- | --- |
| Visual hierarchy | Which pieces belong together, and which sides coincide? |
| Measurement | Which inputs move those edges, siblings, clips and scroll limits? |
| Relative styling | What change did the local rule request for each relationship? |
| Placement | Given the actual space and constraints, what changed in drawing, allocation and input? |
| Time | Which relationships stayed stable during an edit and on redraw? |

These questions help locate the first discrepancy. They do not prescribe
five passes or a new API. A data path, a view call and a painted group
can refer to different things. See the [selector review](#authoring-review-from-12-december).

## How far to infer layout

**Infer enough to make the requested change possible and controllable.** Several hierarchies can explain the same drawing. Exact agreement with the author's structure is useful diagnostic evidence, never a completion criterion. Add complexity only when a real interaction exposes a problem.

1. **Group what should move together.** Start from the unstyled drawing. Use containment, alignment, repetition and spacing to find local groups. When several explanations fit, use a simple convention. Splitting a 12 px gap equally lets either sibling adjust its share without discovering which line of code the author thought of as spacing.
2. **Keep the grouping stable.** Carry the same groups through style layers and slider edits. When content or available space changes, favor existing relationships where the evidence is ambiguous. A row can wrap into two lines. Unaffected rows should keep their style levels.
3. **Check the visible response.** Use measured movement where it helps. If the prototype falls back to native placement, check how much of the requested change still takes effect. Record any lost transformation as a coverage gap. A plausible grouping can differ from the reference tree. A button that moves away from its hit target, a stale clip or a jump between identical frames still needs fixing.

For example, adding a third column can legitimately narrow the first two. If their gap still has room, losing its 12 px style adjustment just because the grouping heuristic changed is a [visible failure](#stability-in-real-layouts).

## Local style rules

**Design decision.** A rule should work from the element’s relationship to its immediate surroundings. The same rule should give the same answer for the same local inputs whether the chat is in the Chats list or inside a repository. Leave `current`, `original` and `depth` out of the lambda interface for ordered layers. Existing margin rules can still request `depth` today.

One way to keep level lists local is to pass the remaining stops down the tree. After the parent takes 16 from `[16, 12, 8]`, each child receives `[12, 8]`. The renderer can retain geometry and identities internally without exposing the number of ancestors or the history of a value.

An inferred paragraph should be as styleable as a drawn rectangle, including a background. Let lambdas express how tightly to space items. The treatment of small controls is still open.

### Relative values across layers

Today a numeric zero adds no margin. A zero-valued stop consumes a level
while `None` skips participation. Both should preserve authored spacing
when applied alone. See [known exceptions](GUI_STYLING_EVIDENCE.md#neutral-margins).

**Agreed local semantics.** Each layer works from the previous layer’s
results. The renderer may keep the original geometry internally to locate
items and validate constraints. The rule needs only its
local relationship for an additive property. The syntax for stacking
layers and the proposal to apply their combined placement once remain open.

| Local input | Meaning for an additive property |
| --- | --- |
| `parent` | The enclosing element’s resolved value in this layer |
| `delta` | Child minus parent, both at entry to this layer |

Returning `parent + delta` preserves the local difference. With an 18 pt parent and a 12 pt child, raising the parent to 24 pt takes the child to 18 pt because its offset is −6 pt.

Each subsequent layer computes the difference from the values it receives.
If the first layer instead sets the pair to 24 and 16, the second sees
−8. Moving the parent to 26 with the same relative rule gives 18.
Leaving font size out of the second layer keeps 24 and 16. A local rule
can replace a relationship completely. A later layer may have no way
to recover it from its inputs.

**Test the transformation.** Compare the same local inputs in two
contexts, then deliberately change the surroundings. Check both the
value the author requested and the visible response. A rule that changes
only radius should preserve the incoming background, even if an earlier
rule replaced it. A test can pin the exact appearance of a chosen style.
Leave the author free to choose another one. See [Design the tool](DESIGN.md#design-the-tool).

## Shared space and visual ownership

### A 12 px gap has two local contributions

The agreed convention for ambiguous spacing between siblings is to measure the gap once and give each facing side half. Keep the contributions separate as styles compose.

| Layer | A trailing | B leading | Requested gap |
| --- | ---: | ---: | ---: |
| Enter styling | 6 px | 6 px | 12 px |
| Clear A’s contribution | 0 px | 6 px | 6 px |
| Double B’s contribution | 0 px | 12 px | 12 px |

Check the intermediate contributions too. A style that never runs would
also start and end at 12 px. Splitting the intermediate 6 px again would
incorrectly produce 3 + 6 = 9 px. The proposed owner of the physical change is the enclosing layout. It combines the requests once and changes the measurement that actually controls the gap. Here the final gap already matches the measured one.

**Open question.** A 12 px parent inset could be shared padding, centering slack for an 80 px item in 104 px, or extra clickable area. Automatically splitting every inset risks disturbing alignment or removing hit area. Keep that decision separate from the sibling convention.

### What works today

**The missing link is a reliable way to carry one local design request
through an ordinary layout.** We can observe a relationship, find a source
that moves it in selected cases and verify a candidate against a recording.
The current margin rules still operate on adjustments. The [worked example](GUI_LAYOUT_AD.md) follows
a height change through each step.

- **Grouping.** The native hierarchy infers groups from paint, alignment and spacing. It uses previous relationships to stabilize ambiguous breaks. Coincident sides share margin stops independently. The usage pie and its wedges can move with the metadata line as a unit.
- **Measurement.** Rust source analysis and the ImGui recorder trace selected arithmetic, guards and cursor advances. The inspector shows signed edge responses. A zero is a measured stationary edge. An unknown response supplies no such evidence.
- **Placement.** Retained views can move siblings, grow wrapping panels and solve both axes. Hosted views recognize some row and column calculations separately. Both paths check fixed allocations before applying signed gaps. The first containment check can reject a placement. It does not repair overflow.
- **Entry Points.** Six margin combinations matched in a 792 px hosted view with synthetic chat data. Adding 10 px to each column gap reduced both flexible lists from 339 to 329 px, kept the 62 px Dock at x = 365 and preserved the outer edges. A simultaneous 6 px bottom margin changed the row advance from 60 to 66 px.

### Current margin adjustments

Today a margin is an adjustment to authored spacing. With an 8 px gap, a zero-returning lambda left 8 px. Nested level lists requesting −8 and then +5 produced 13 px. A single −3 adjustment produced 5 px. Existing scopes can replace a rule. Explicit ordered composition needs its own defined behavior.

## Coverage and correctness

**Latest evidence, 15 December.** The [192-screen audit](GUI_STYLING_EVIDENCE.md#the-192-screen-audit)
has 183 comparable screens after exclusions. The list margin changed 97
and left 86 unchanged. No final submission on those screens registered
measured placement. The positive control did. The audit exercises the
hosted path. See [what the runs measured](GUI_STYLING_EVIDENCE.md#what-the-runs-measured)
before comparing numbers from different studies.

**Earlier baseline, same date.** The independent review used 140 screens.
The repeat below added 30. It predates the 22 application ports. Keep the
explicit solver requests and recorder results separate from hosted styling.

### Grouping

On 1,747 measured layouts, exact group membership scored **0.610 mean F1 per scene** and **0.528 averaged equally across source families**. Document and widget structures are proxies for visual intent. The 19 authored controls and six sequences covering 26 frames scored 1.0. The sequences supply stable IDs. These scores do not measure placement, hit testing or identity recovery.

### Drawing and placement

The table below preserves the original 170-screen baseline. A later
[192-screen recorder, finder and solver run](GUI_STYLING_EXPERIMENTS.md#three-separate-readouts)
added the ports. It found two more incorrect coordinate predictions on
screen 191. The sampled solver requests were unchanged.

| Check on 170 screens | Result |
| --- | --- |
| Ordinary hosting | 69 hosted. All 101 using `with imgui.begin_child(...)` failed because the host closed the child twice. |
| Hosting with the harness workaround | 170 hosted. Native margins changed the vertex data on 69 screens. The other 101 stayed unchanged. None used measured placement. |
| Explicit solver | 81 clean traces, 35 screens with adjustments, 17 with sampled targets. No verified placement in 486 requests. The separate control placed 12 of 36 as predicted. |
| Recorder | 161 screens returned counts. Of 221,446 coordinates that moved, 217,565 had unknown responses. Six predictions were wrong, all on screens 162–164. Nine screen readouts failed. |
| Input discovery | 84 clean traces. Two inputs on screen 163 produced wrong replays. |

Tracing where the [solver](../meltygui/core/styling/layout_inverse.py) stopped showed 202 requests with no usable geometry objective and 275 without a usable measurement direction. Only nine reached the numerical fit. The extra 30 screens added no sampled solver requests. The immediate bottleneck is building the equations.

### Failures to reproduce first

These are early reproductions. Later [interaction and reversal controls](GUI_STYLING_EVIDENCE.md#interaction-and-time)
separate settled errors, temporary changes and native feedback.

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

Follow the [experiment priorities](GUI_STYLING_TRIALS.md#experiment-priorities).
Start with a shared color. Change it in code, then right-click a styled
button and edit the same source. Extend that interaction to a derived
gap. Move its input behind a helper and repeat with the same picture.
Check the actual write and the other uses. Then keep dragging past the
first layout limit. Compare pushing the enclosing layout with
[Dangerous mode](GUI_STYLING_TRIALS.md#dangerous-mode), where the same
drag starts editing the limiting value in code too. Use the
[experiment sequence](GUI_STYLING_EXPERIMENTS.md#proposed-sequence)
to investigate unexpected behavior. For example, the [four child widths](GUI_STYLING_EXPERIMENTS.md#1-can-we-trust-the-measurement)
show where both the rate and finite replay missed real motion.

**Layout diagnostic.** Change one conversation gap in a retained view and
an embedded ImGui app. Check the requested gap, the position of the next
row, its visible clip and hit area, and whether the last row is reachable.
Compare with each view’s plain layout. Repeat the edit during a conversation
reveal in Entry Points and measure input-to-display latency in a real window.

**Still open.** Layer syntax, who physically applies a shared gap, how
to treat parent insets and small controls, how margins enter during reveal,
and which approximations give the developer the most control when a
request cannot fit. Compare measurement and placement alternatives on
the same cases. The proposed test order is a recommendation.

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
