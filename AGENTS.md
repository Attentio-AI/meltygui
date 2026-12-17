# MeltyGUI: contribution essentials

## What Melty is for

> *“I can write the code I want and the world wraps around it to show me the
> visualization I need.”* — Lukas

Lukas wants to do calculus on large, high-dimensional tensors in ordinary
PyTorch. The ambition behind `draw_voxels`, `draw_any` and `draw_editor` is
for the symbol in the code to become the UI. **The PyTorch you would have
written anyway should be enough to ask the question.** Melty takes care
of getting the right values into view.

Relative styling is one place we practice this. We explore how a property
changes as we move through the view hierarchy. Now finish the thought with
your own best idea.

**Let me see how this tensor changes with respect to _____.**

## How we design Melty

**Design for the hundredth use.** The person using a tool can also shape it.
What could they do in one practiced gesture that takes a dozen edits today?
Bring the inputs beside the result. Make it easy to stop halfway, try another
edit and reverse course. Let the design break without breaking the ability
to design. When an exact answer is out of reach, try a useful approximation.
What new capability would make that limit interesting?

**Start with the interfaces.** Sketch the gesture and write the Python you
want to call before implementing it. Make the call easy to remember. Someone
who knows one view should be able to guess the next one's name, arguments
and return value. Try writing it from memory.

**Build the house before painting the mailbox.** Get the whole interaction
working in its simplest form, then use it to decide what deserves refinement.
Expect to revise the code. Keep each choice close to what it affects so the
next idea is cheap to try.

Each layer transforms the preceding result. Omitted attributes persist. Additive rules receive only the newly resolved `parent` and incoming `delta` (child minus parent). Halve ambiguous sibling gaps once, retaining both shares. Push shared layout edges up to the containing native window. Contact alone connects nothing. Editing shared constraints requires separate intent.

See [Designing Melty](docs/DESIGN.md) for worked examples and a design exercise.

## Building with Melty

**Use Melty’s built-in behavior when composing a UI.** Choose the existing
component that owns the interaction, even if the brief only describes how it
looks. In `@gui`, use `meltygui.columns` and `meltygui.rows` for panes and
`meltygui.rust.draw_tiles` for tiles. Let Melty handle placement, resizing
and dividers. Keep coordinate math inside custom drawing.
Before laying out panes, read [Columns and rows](docs/GUI_VIEW_GUIDE.md#columns-and-rows).
Declare the inner layout directly in its parent cell whenever possible.
If a scroller or wrapper separates them, keep the outer layout flush
(`padding=0`), put spacing inside the panes and call `anchor()` in the
separately placed layout owner. Verify one continuous drag from the
starting position past a neighbor’s minimum and back. Compare both the
divider and the window edges before release.

**Size each `@gui` axis independently.**
`width=None` or `height=None` wraps contents.
`width=1e8` or `height=1e8` fills the remaining parent space.
For a full-width row that wraps its height, use `width=1e8, height=None`.

**When writing `@gui` views**, prefer fixed-width and wrapped controls first
on a line, followed by the control that fills the remaining width. See the
[button and field example](docs/GUI_VIEW_GUIDE.md#controls-on-one-line).

**When working on styles**, keep the system independent of these authoring
conventions. Styles must work on messy views as written, including views
that put the filling control first. Styles are free to arrange controls in
either order.

**Default to HDR and Rec. 2020.** Call `draw_color` or `draw_color_picker`
without `selector=` to keep the full HDR picker. Preserve negative RGB
channels and values above 1.0 in Melty's extended sRGB tuples.

**Models expose stateful systems as Python values; plain views render them;
`@gui` injects view state and events. Melty owns shared runtime state.**
These rules reduce boilerplate and maximize reuse of views and models.
Full design: [CONTRIBUTING.md](CONTRIBUTING.md). Existing code is not always the
intended pattern; see [known gaps](docs/ARCHITECTURE_DEBT.md).

For bug reports, start with [Chat symptoms](docs/repo-map.md#chat-symptoms) to find the code and focused test.

**All development is on `@gui`.** Use `~/Desktop/meltygui` as the base for
new work. See [continuing an experiment](docs/ESSENTIAL.md#continuing-an-experiment)
for the widget and styling comparisons. Legacy apps are out of scope unless
Lukas asks for one explicitly.

**`@save` is what the framework is built around** (2026-12-09). Lukas: "It's
meant to feel like python and lisp had a gui baby." An app's state is a class
with no instance: `@save` keeps its attributes between runs in a pickle beside
its module, and `@save(to_code=True)` keeps them in the class's own source.
For a constant you tune while the app runs, use `@save(to_code=True)`.
A change in the UI writes the literal where it stands. An edit in the
source hotswaps into the live class. The code and the data it holds are
one thing, edited from either side.

**A `draw_any` inspector for settings or style presets.** Give each preset
its own `@save(to_code=True)` class. Create `dusk = Source(Dusk)` once.
Call `draw_any(dusk)` in the inspector.
Wrap the preview in `with style(Dusk):`. The [same fields](docs/DESIGN.md#start-with-the-interfaces)
drive both. Adding a field to the class adds its control.

`to_code` "is meant as an alternative to editing code in a text editor. It's
inherently unsafe and meant to be": it writes where the class's source is, a
wheel's site-packages included, and is not to be made safer. The
contract is in `meltygui/core/runtime/app_save.py`, the use in
`docs/GUI_VIEW_GUIDE.md` section 5.

**Rust `@gui`.** Use `@os_window` for native windows and
`meltygui.rust` for views such as `draw_editor` and `draw_any`.
Before writing a view or changing `@gui` code read, in `docs/`:
`GUI_VIEW_GUIDE.md` (how to build a view; its worked example is
`examples/gui_todo.py`), `GUI_REQUIREMENTS.md` (what Lukas decided, and these
rules restated for `@gui`), `GUI_PROTOTYPE.md` (how it works) and
`NATIVE_EDITOR.md` (the editor and `Source`). Most `@gui` views are public:
named `draw_<thing>` in `meltygui/view/common/<thing>_view.py`, published by running
`stubs.py` (it writes `VIEWS` in `meltygui/rust.py` and the IDE stubs) and used as
`meltygui.rust.draw_thing`.
**`@gui` views live in `meltygui/view/common/`**: the defaults (`@is_default_for` above
`@gui`, what `draw_any` draws a value with) and the common widgets (button, dropdown,
context menu, editor, tiles), as `common/<thing>_view.py`.
When Lukas decides something about `@gui` in chat, add a dated line to
`GUI_REQUIREMENTS.md` in the same turn.

## Composing views

- Let `@gui` create and inject each view's state object. Give a plain class a
  zero-argument constructor and declare it after the input, e.g.
  `def sidebar(input_value: tuple, directory: Directory):`.
  Omit the argument at the call site. A default of `None` disables construction
  for a plain class. Pass changing inputs to methods on the same object.
  Use `no_save=("directory",)` for runtime-only state. Keep shared app data in `@save`.

- Use `meltygui.Source` for all code rendering and editing. For a file, pass
  `Source(path)` directly to `draw_editor`. Source owns all code file I/O.
  Keep specs and apps within its capabilities. Leave out manual loading,
  saving, draft copies and unsaved-change prompts.
- For [tabs](docs/GUI_VIEW_GUIDE.md#tabs) that switch views or presets, use
  `_, state.tab = draw_tabs(state.tab, options=tabs)` from `meltygui.rust`.
  Pass a list as the selection to compare several tabs.
- Call public views directly. For a toolbar use `draw_button("Open", width=None)`
  and `imgui.same_line()`. Keep styling around the calls. Avoid local wrappers
  that measure labels, move a shared cursor or hide a single view call.

## Ownership

- `view/common/<feature>_view.py`: local, plain render functions, never view classes or
  hidden global host/cache/focus lookups. Parent/sibling coordination over a
  repeatable local data shape is allowed, such as noncolliding dimension pickers.
  Walking to an app/root model couples the view to that app's schema. Judge reuse
  and caller boilerplate, not traversal syntax alone.
- `model/<feature>_model.py`: adapters and operations that hide stateful I/O behind
  dictionaries, primitives or renderable types. A value proxy can own its resources.
- `state/<feature>_state.py`: explicit state and helpers. Inject per-view
  `DictConversion` instances; initialize fields in `__init__`.
- `core/`: shared injection, dispatch, conversion, caches, events, windowing and
  resource/lifecycle coordination. Complexity or GPU use alone does not make code core.
  Use its [responsibility folders](meltygui/core/README.md), such as `input/` for events.

Features need only relevant files; reuse across features. Demos belong in examples,
never library dependencies. Fix ownership, not just filenames; avoid catch-all modules.

## Render contract

- Across `@gui`, show errors in a local `@gui` view with `melty_window=True` so they take no layout space. Keep the app running. Recover at the failing operation when possible so the rest of the view keeps rendering and the user can correct the input in place.

Never use the Unicode middle dot (U+00B7) in UI text, including labels, buttons,
menus, and status messages. Separate details with spacing, parentheses, or clear wording.

- First parameter: typed `input_value`. Return accurate `(changed, value)`; mutate
  mutable input in place, preserving identity and specialized types. Layout/style
  belongs in signatures or decorators.
- Inject events; never poll imgui input inside cached render functions. Use
  automatic invalidation. No ad-hoc `DrawState` fields; framework-wide additions
  require Lukas's confirmation. Share model data, keep view-local state independent.
- Use Melty windows/controls, draw-list primitives and `draw_state` geometry.
  Tint renderers; keep local constants near the top. Shared settings use full
  `Toggles` chains, no namespace aliases or `getattr` fallbacks. Use `Tint` on dynamic
  backgrounds, literal f-string icons, descriptive names and how-to-change comments.
  These style rules also cover overlays.

## Runtime and changes

- On-demand features such as screenshots must do capture work only after an explicit request. Do not add per-frame allocations, copies/readbacks, GPU waits, drawable retention, polling, or permanently relax render-target optimizations for an occasional action. Schedule one-shot work on the owning render thread, wake it if idle, and release capture resources afterwards. Verify the normal rendering path is unchanged; do not claim performance impact is negligible without measurement.

- Consume background results before drawing; dispatch work afterwards. Call window
  lifecycles every frame with `open_requested`; both backends must behave alike.
- A window's starting place and size is `initial={'left':, 'top':, 'width':, 'height':}`
  (applied once; user geometry persists). A passed `left=` / `top=` / `width=` / `height=`
  applies on every frame it is passed and pins the window: never size a window with them.
  Child windows and popups are movable and resizable by default: a popup starts from `initial=` too
  and passes `movable=True, resizable=True` (the framework makes a popup fixed without them).
  `@gui` raises on `window_pos`. `@os_window` needs no arguments: the title is the function's name and
  the user's size is kept. `name=`, `app_id=` and a first-launch `width=` / `height=` are options, rarely wanted.
- Make resource ownership/cleanup explicit. GL stays on the render thread;
  `ShaderRegistry` is not thread safe. Detect staleness via mtime, generations or
  identity, never whole-file hashes/comparisons.
- Subprocesses: full-path executable, `close_fds=False`, no `cwd`, `preexec_fn` or
  `start_new_session`; follow existing `posix_spawn` patterns, never fork the app.
- Hotswap every definition in place, preserving identities, callbacks and runtime
  state while applying source edits. Use canonical imports and update affected
  `@gui` callers together, without legacy aliases or shims.
  Saved identifiers translate on load; source navigation follows actual imports.
- Report and fix framework gaps instead of hiding them with global lookups,
  disabled caches, per-frame invalidation or restart requirements.

For window, column/row, resize or collision changes, read the [reconciled behavior rules](docs/WINDOW_COLLISION_COLUMNS.md). Historical reviews and stale source comments do not override them.

For anything that draws or moves a tensor, read the [tensor rendering requirements](docs/TENSOR_RENDERING_REQUIREMENTS.md): a CUDA tensor is raymarched in place on its own GPU (80 GB at 120 fps), only the image crosses, and a failure is an error, never a copy.

## Designing a feature

Locality: each thing lives next to what it belongs to, at the smallest scope that
holds all of its users (code, state, UI, lifetime). A feature starts as one file in the app that
uses it and grows structure only when a second user appears. The full rule is in
[docs/APPS.md](docs/APPS.md#designing-a-feature); apply it to any new view, model or app work.

## New `@gui` views and framework features

The global "New features" rules apply. In this project they mean:

- **Sizing contract.** Every view supports [width and height](docs/GUI_VIEW_GUIDE.md#width-and-height)
  plus `min_width` and `min_height`. Nothing clips when wrapped.
- **Contexts to check:** a nested view, `melty_window=True`, `@os_window`, and a caller outside this checkout
  (`~/Desktop/cleanslate` or `~/Desktop/tile-view`) through `meltygui.rust.draw_thing`. Run `stubs.py` so the
  IDE sees it.
- **Degenerate values.** The view draws without crashing when called with no value (state injection), an empty
  value such as `()` or `{}`, and a view whose saved `draw_state` predates the change. Removing a parameter
  such as `melty_window=True` returns the view to its default.
- **Window input.** Left drag on empty space moves the window (a child window or popup too), right drag resizes, the context menu opens on
  right mouse up only when there was no drag, and hover does not flicker during a resize.
- **Idle and double render.** With no input the view does not invalidate, and no view body runs twice in a
  frame (the red double render mark must not show, also during window resize).
- **Numbers.** A framework change reports the `@gui` benchmark before and after, including the 512 view worst
  case (target under 8 ms) and input latency when frame timing is touched.
- **Nothing hidden.** No new parameter, mechanism, guide rule or framework check without Lukas asking for it.
  The report lists every public name it added. `GUI_VIEW_GUIDE.md` holds only what Lukas decided.
- **Show the usage.** The report includes a minimal snippet, caller side and view side, and a new feature gets
  a minimal demo in `~/Desktop/cleanslate`.

## Verification

**Explore the interaction.** Push an edit past the first limit, reverse
mid-gesture, then stop somewhere interesting and change something else.
Where did you first lose control? What do you wish you could do next?
Keep speculative implementations in experimental worktrees.

Preserve unrelated work/sessions; the editor refactor is deferred. Run focused
`.venv/bin/pytest` checks, broadening for shared changes. Verify UI on a reserved
agent desktop with separate session/save paths; follow `/home/lukas/AGENTS.md`.
Report GPU/backend coverage and remaining coupling; never report git state ("not committed"). Test a noneditable wheel outside
the checkout before release. Import through `meltygui`, without sys.path hacks or
latent-descent dependencies. [Setup/checks](docs/DEVELOPMENT.md).

## Change summaries

After completing a bug fix or feature addition, include a concise Python
pseudocode summary of the changes in the final response. Use a fenced `python`
code block to show the key behavior or control flow, with brief comments explaining
what changed; for bug fixes, make the corrected behavior clear. Keep the summary
focused on the actual changes and identify it as pseudocode, not runnable code.
