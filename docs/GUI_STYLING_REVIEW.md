# A developer’s review of MeltyGUI styling

**12 December 2026 | Observations and proposals**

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

- **Constants.** `outline=2` works. `radius=8` raises, and the current spelling is `radius=lambda: 8`. I would consider accepting a scalar or four corners as shorthand. Check that the constant and callable forms produce the same corners, including nested outlines.
- **Margins.** A fixed four-tuple works, but returning that tuple from a rule fails because the binding asks for one side at a time. I hit this when indenting nested boxes. The error should name `margin`, say which return shape it needs, and show the fixed-tuple form.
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

## Cost and verification

On the Linux OpenGL test machine, the hardened build's 512-child full redraw averaged **3.94 ms** in the paired run. With 200 unrelated selector rows it averaged **5.79 ms** in the separate table benchmark. The 512-fill effect benchmark measured **0.47 ms** median CPU submission for one shared effect block and **0.92 ms** when every fill sampled the backdrop. The latter took **3.76 ms** through GPU completion. These are different workloads. Subtracting the two redraw numbers would not isolate the cost of selector lookup.

The measurements are a local snapshot from an RTX 4090. To repeat them on a reserved desktop, use the same display, driver, calibration state and frame counts for each comparison. Run from the MeltyGUI checkout.

```sh
.venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 120 --warm 12 --output /tmp/style-redraw.json
.venv/bin/python tests/benchmark_gui_redraw.py --trees 2:512 --hot --tables --frames 45 --warm 8 --output /tmp/style-tables.json
.venv/bin/python tests/benchmark_style_effect.py --frames 60 --warm 8
```

For correctness I would keep the [selector](../tests/test_style_inside.py), [effect](../tests/test_style_effect.py), [dispatch](../tests/test_style_calls.py) and [fault](../tests/test_style_faults.py) suites together. Visual parity alone can miss a shader that fell back, a second body run or an idle frame request. Pair pixel assertions with counters and a return-to-idle check. These observations cover Linux OpenGL. I did not verify the same behavior on macOS.

## Suggested order of work

1. Improve shader and margin error messages. Both failures have a clear place to report the problem and a concrete example to test.
2. Make the winning rule and the owner of a drawn item inspectable. Include the reason for a redraw and the backdrop boundary when relevant.
3. Trial constant corner radii and evaluate whether the simpler spelling improves real examples.
4. Revisit broader rule refresh, effect arithmetic and cross-window glass only with specific use cases and measurements.

The most useful next test is to hand a developer the camera example and ask them to change only Distance, explain why Focus cannot be swapped there, and make a slider animate a lens without rerunning the inspector. If they can do all three without opening the renderer source, the interface is doing its job.
