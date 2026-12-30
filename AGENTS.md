# Working on MeltyGUI

> *“I can write the code I want and the world wraps around it to show me the
> visualization I need.”* — Lukas

Lukas wants to do calculus on large, high-dimensional tensors in ordinary
PyTorch. The ambition is for the symbol in the code to become the UI.
**The PyTorch you would have written anyway should be enough to ask the
question.**

**Let me see how this tensor changes with respect to _____.**

The tensor side is prototyped and settled outside this repo. Current
work is the framework.

## Start here

Use `~/Desktop/meltygui` for new work on `@gui`. Keep legacy apps out
of scope unless requested. Preserve other sessions and their edits.
The editor refactor is deferred.

- When writing new views or examples, keep all reference searches and reading within `docs/` so gaps in the framework documentation stay visible.
- Before writing a view or changing `@gui`, read the [view guide](docs/GUI_VIEW_GUIDE.md).
  For a bug, start with [symptoms and tests](docs/repo-map.md#chat-symptoms).
- [Decisions](docs/GUI_REQUIREMENTS.md) describe intended behavior.
  When Lukas decides something about `@gui` in chat, update the relevant
  entry with a date in the same turn. Mark what it supersedes.
  Keep the [ideas for experiments](docs/EXPERIMENT_IDEAS.md) separate.
- For framework internals use the [runtime guide](docs/GUI_PROTOTYPE.md).
  For code tools use [Source and the editor](docs/NATIVE_EDITOR.md).
  For setup and checks see [Development](docs/DEVELOPMENT.md).
- Before laying out panes read [Columns and rows](docs/GUI_VIEW_GUIDE.md#columns-and-rows).
  For window, column, row, resize or collision changes read the
  [reconciled behavior](docs/WINDOW_COLLISION_COLUMNS.md).
- Before drawing or moving a tensor read the [tensor contract](docs/TENSOR_RENDERING_REQUIREMENTS.md).
  Raymarch CUDA tensors in place on their own GPU. Only the image crosses.
  On failure show an error. Never fall back to copying the volume.

## Design for the hundredth use

Before adding a framework feature, try the closest version you can make
with today's public calls on an existing, unchanged view. Trace it to the
code that already makes the decision you need. Extend that rule where
the example first falls short. Keep knowledge and machinery local.
Let the effects reach every caller that uses the rule.

Choose an example where using a control changes the conditions of the
gesture itself. Try it in both directions without releasing.

Start with the gesture and the Python call. What could someone do in one
practiced gesture that takes a dozen edits today? Put the inputs beside
the result. Build the simplest complete interaction and use it. Keep
extreme edits reversible. At a limit, offer a useful approximation and
[let the person steer what gives way](docs/DESIGN.md#let-the-person-steer-the-compromise)
while they can see the result.

**If the framework worked exactly as intended, would I still write this
code?** Write apps and examples against MeltyGUI’s intended behavior.
A workaround can teach the next caller that a temporary bug is part of
the API. When the implementation falls short, keep the intended call
clear and report the gap. Fix it in the framework when it’s in scope.
A minor bug can wait without changing how people write the app.
Apply [locality](docs/APPS.md#designing-a-feature) to app, view and
model work. Models expose Python values. Plain views render them. Melty
injects state and events and owns shared runtime coordination. Follow
[Contributing](CONTRIBUTING.md) for ownership and lifecycle.

## Compose a view

- Use bare `@os_window` and public `meltygui.rust` calls. Use
  `columns` and `rows` for panes, `draw_tiles` for tiles and
  `_, state.tab = draw_tabs(state.tab, options=tabs)` for tabs.
  A list selection enables comparison. Keep coordinate math inside custom drawing.
- Keep immediate mode local. Prefer fixed or wrapped controls before the
  filling one, with `imgui.same_line()`. Accept the limits of call order.
  Avoid wrappers that collect controls, predict child sizes or hide one call.
  `None` wraps and `1e8` fills, independently on each axis.
- Styles must work on messy views as written, including filler-first
  calls. The goal is to transform the preceding layer, preserve omitted
  attributes and use the resolved `parent` and incoming `delta`. Retain
  both shares of a sibling gap. Follow shared edges to the native window.
  Contact alone connects nothing. Editing constraints needs separate intent.
  Check [current behavior](docs/GUI_STYLING.md) before relying on a goal.
- Preserve [where Lukas wants edits to persist](docs/APPS.md#where-state-lives).
  His choice of class decorator is intentional, including leaving it off.
  No decorator keeps edits in RAM for this run. `@save` keeps them on this
  computer. `@save(to_code=True)` changes the defining Python file, even in
  site-packages. That change travels with the code to all installations.
  Use `draw_any(Dusk)` to edit the live class in all three cases and
  `with style(Dusk):` to preview it. Use `draw_any(f)` to inspect the
  running function's parameters and locals. Pass `Source` explicitly to
  edit Python code. Use it for all code rendering, editing and file I/O.
  Leave out draft copies, manual saving and prompts.
- A typed `input_value` comes first. Return accurate `(changed, value)`.
  Edit mutable values in place and preserve specialized types. Declare
  [typed view state](docs/STATE_INJECTION.md) after the input and let `@gui` construct it. Keep
  runtime-only fields in `no_save`. Use injected events and automatic
  invalidation.
- Keep errors local. Render them in a `melty_window=True` view without
  taking layout space. Keep the rest of the app usable.
- Default to HDR and Rec. 2020. Omit `selector=` on the picker. Preserve
  negative and above-white channels. Use `Tint` on dynamic backgrounds,
  full `Toggles` chains, literal f-string icons and local constants.
  No Unicode middle dot in UI or comments. Apply this to overlays too.

## Framework changes

Meltygui development is an exercise in designing better abstractions. Users of meltygui do not expect stability or predictability. Our design philosophy is intended to promote a future where meltygui gets smaller over time. The ideal feature addition to the framework is one that can be achieved by removing guards. Unintended consequences are a sign of a powerful abstraction.  

Prefer simplifications to core abstractions. No component is off-limits. Treat code that touches the file system as no more dangerous than any other, version control makes this inherently safe.  Nothing stored on BFD is irreplaceable. 

Exercise your best judgment when it comes to framework simplification. A far-reaching change that simplifies the framework does not require Lukas’s approval. If something feels elegant and powerful build it with confidence.

If a meltygui document, test or rule prohibits your powerful abstraction it is the documentation that is deficient. Proceed with the implementation and notify Lukas of the deficiency in the documentation. The only exception to this is expressly forbidden listed here.

## Meltygui forbidden modifications
- No concepts have been identified. Proceed with your changes 

Keep GL on the render thread. Consume results before drawing and dispatch
work afterwards. Run window lifecycles each frame with `open_requested`
where applicable. Give windows their starting geometry once via `initial`.
Pass `movable=True, resizable=True` on popups. Keep backend behavior aligned.

On-demand capture starts only on explicit request. Wake the render thread
for one shot and release its resources. Leave normal rendering unchanged,
including allocations, readbacks, waits, drawable lifetime and render-target
optimizations. Measure performance claims.

Use canonical imports. Hotswap definitions in place, preserving identities,
callbacks and runtime state. Translate old saved identifiers at load.
Never fork the running app. Follow the [subprocess and resource rules](CONTRIBUTING.md#lifetime).
Fix framework gaps at their source. Keep speculative work in experimental worktrees.

AST is banned from this project. *Do not add it as a dependency*

## Verify and report

For a control that moves, write one pointer regression on the same live
view. Move it, then reverse the change. In each layout, press or drag
where the control now draws and in the space it vacated. Check the
intended owner's value after the next frame. Track it by stable key.

In each regression, name a different correct result it must accept.
For a priority, check that one group precedes the other. Leave ties
free unless the request specifies their order.

When changing behavior, search across the suite for tests and fixtures that assume the old
result. If an expectation conflicts with Lukas’s instructions or a documented decision,
repair it in the same change without asking. Remove the incorrect requirement wherever it
is asserted. Test what the user needs to remain true. The regression must catch the
original failure and accept a different correct implementation. Don’t pin a replacement
detail or use the code under test to predict its own answer. Keep exact checks where the
value itself is promised. If the test is right, fix the code. Explain what the repair
protects.


- Publish `draw_<thing>` views from `meltygui/view/common/<thing>_view.py`.
  Run `.venv/bin/python stubs.py` after public changes. Show the call and
  view in the report. Add a minimal new-feature demo in `~/Desktop/cleanslate`.
- Check width, height, both minima, wrapping without clipping, omitted and empty
  input, earlier saved state, and removing an override. Try nested,
  `melty_window=True`, `@os_window` and an outside caller through `meltygui.rust`.
- Check
  left-drag movement, right-drag resizing, stable hover and context menus
  only on release without a drag. Push a divider past a neighbor’s minimum
  and reverse before release. Compare the divider and window edges.
- Check idle and one body run per frame including resize. Enable
  `Toggles.developer_mode = True` to see double renders. Run focused
  `.venv/bin/pytest` checks and broaden for shared changes. For framework
  changes report the before and after benchmark including 512 views
  (target under 8 ms), plus input latency for frame timing changes.
- Use `meltygui` imports without path hacks or latent-descent dependencies.
  Test a noneditable wheel outside the checkout before release.
  Report coverage, GPU/backend, gaps and remaining coupling. Never report git state.
- After changing code, walk Lukas through the changes in prose. Trace
  the behavior through the relevant files and functions, explaining
  what changed at each step and why.
