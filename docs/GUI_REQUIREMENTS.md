# Decisions for `@gui`

This page records Lukas's intent. Use the [view guide](GUI_VIEW_GUIDE.md)
and [style guide](GUI_STYLING.md) for calls that work now. Newer decisions
replace older ones on the same question. The [experiment list](EXPERIMENT_IDEAS.md)
contains open questions. A promising prototype alone does not settle them.

## What belongs in a view

- **2026-12-29** — Keep the [color picker](HDR_PORTABILITY.md#picker)
  stateless. Draw from the inputs for this frame and return `(changed, color)`.
  Melty supplies interaction state across frames. The caller or framework
  applies the edit to its owner. This clarifies the December 29 keyed edit
  decision and supersedes making the picker mutate or rebuild the caller's
  container.
- **2026-12-28** — Shift-click a tab to compare [pages](GUI_VIEW_GUIDE.md#tabs)
  in resizable columns. A plain click shows just that page. This supersedes
  the single-page limit in the earlier December 28 decision and keeps the
  same `with tabs(...)` call.
- **2026-12-28** — Use `with` for [tab pages](GUI_VIEW_GUIDE.md#tabs),
  as for panes. Reuse the tab strip directly. A nested `@gui` just to
  remember the selection adds render work. This extends the December 17
  selection decision and supersedes the extra wrapper view for pages.

- **2026-12-28** — Consolidate the Hub experiments in MeltyGUI.
  Use [Hub](HUB.md) as the entry point for live chats, projects and
  computers. Show recorded code changes inline as Source objects.
  This supersedes keeping the six December 20 prototypes separate.

- **2026-12-27** — Build the file browser as a plain `@gui` view.
  Its Favorites sidebar reads the bookmarks shared by Nautilus and Nemo.
  Click a file or folder once to select it. This supersedes file-only
  selection. Double-click a folder to enter it. Favorites still navigate
  with one click.
  This extends the 15 December decision to start with the caller and
  the 17 December decision to use the existing view engine.
- **2026-12-27** — Start `columns()` and `rows()` at the current cursor.
  A heading or menu above the split keeps its space, including during a
  divider drag. This extends the pane flow decision below and supersedes
  always starting a split at the enclosing view's origin.
- **2026-12-27** — Draw controls directly in a column or row in call order.
  New lines return to the pane's left edge. Wrapped controls take their
  measured size and filling views take the space left in the pane.
  This extends the 22 December pane decision and supersedes assigning
  the entire pane to every child.
- **2026-12-23** — [Write client code for where MeltyGUI is going](DESIGN.md#start-with-the-interfaces).
  A source-backed control edits the author's Python file directly. Use the
  desired call to expose gaps in the framework. App code need not supply
  private copies, recovery or comparison tools before using it.
  This extends the 15 December decision to start with the caller.
- **2026-12-22** — Draw tile content directly in its layout cell and keep
  split and join gestures on the corners. This supersedes the separate
  retained pane and three grip views per tile. A divider drag should run
  only the views whose size changes.
- **2026-12-22** — Unpack or iterate over [columns and rows](GUI_VIEW_GUIDE.md#columns-and-rows).
  Use numbers for starting sizes and `...` to share remaining space.
  Remember dragged sizes unless the caller supplies them. Keep ordinary
  view widths and heights on the views themselves. This supersedes the
  separate sizing helper from the layout experiments.

- **2026-12-17** — When an exact edit is out of reach, let the person
  [steer the compromise](DESIGN.md#let-the-person-steer-the-compromise)
  and reverse it during the same gesture. The spacing slider illustrates
  one way to do this.
- **2026-12-17** — Essential is the base for new desktop work. `@gui` is
  the only desktop view engine. We retired `@render_func` and its bridge.
  Migration of individual views is still in progress. The legacy
  [`draw_voxels` view](TENSOR_RENDERING_REQUIREMENTS.md#implementation-status)
  has not been migrated. Keep old comparisons runnable in their own environments.
- **2026-12-15** — Start with the gesture and the caller. Put each thing
  at the [smallest scope that uses it](APPS.md#designing-a-feature).
  Use bare `@os_window` for a simple root. Its function name is its title.
- **2026-12-19** — A view call can use `os_window=True` to open a separate
  desktop window on demand. This supersedes the restriction to startup
  roots for native windows. Keep `melty_window=True` for in-app windows.
  The calling view owns the window and receives its edits on the next run.
- **2026-12-20** — Moving a call to `os_window=True` keeps its arguments
  (including `name`) and enclosing styles. Omitted inputs return their
  resolved value once drawn. A desktop close request wakes the caller
  after its callback. This extends the December 19 decision and supersedes limiting
  shared object invalidation to one surface within a window tree.
- **2026-12-21** — A [window](GUI_VIEW_GUIDE.md#windows-and-popups) is an
  ordinary immediate-mode `@gui` call. Melty can render it separately from
  the inline hierarchy and out of order. The framework tracks inputs and
  routes results back to the caller. Test the view inline first and fix
  window-specific bugs in the framework. This extends the December 19–20
  decisions and preserves the desktop window's next-run edit delivery.
- **2026-12-20** — Swapping one `@gui` renderer for another with `style(view=...)`
  keeps the original call's identity, compatible state and desktop window.
  This extends the desktop style decision above and supersedes separate
  state for swaps between cached and immediate views.
- **2026-12-17** — Keep [immediate mode local](DESIGN.md#keep-immediate-mode-local).
  A later call cannot ask an earlier one to leave room. Prefer fixed or
  wrapped controls before a filling control on one line. We declined
  `with row():` and `with flow():` wrappers that would collect calls for
  placement. Accept limits in complex branches. Style authors can change
  the visual order independently of how a view was written.
- **2026-12-15** — Each axis wraps with `None` or fills with `1e8`.
  Place ordinary controls through their public calls. Melty owns pane
  and tile dividers. Use local coordinates for custom drawing.
- **2026-12-24** — Keep error windows plain. Use the normal popup background,
  text and controls. This supersedes the first inspector's colored edge,
  header, chevron and source underline.
- **2026-12-24** — Use the public `draw_error` by default. Applications
  can replace the contents with `meltygui.on_error(draw_custom_error)`.
  Publish `draw_frame` for reuse in custom renderers. This extends the
  December 12 local failure decision and supersedes the text-only display.
- **2026-12-12** — Keep drawing after a local failure wherever possible.
  A local floating error view uses `melty_window=True` and takes no layout
  space. An invalid style property leaves its inherited value in effect
  while the rest of the scope continues.

## Inputs, identity and edits

- **2026-12-30** — Use the key Python actually yielded, including after
  `next(rows)`. Keep the same selection when saving the iterator in a
  local or wrapping dictionary keys in `list` or `reversed`. A bound
  method and a class default retain the path to the instance that supplied
  the read. This extends the dictionary and read-path decision below and
  supersedes inferring a dictionary key from the loop's position.

- **2026-12-30** — Follow the dictionary entry through unpacking and
  `zip`, even when a counter moves after a reorder. Preserve each read
  path to a shared value and reject a detached path, including through a
  tuple or callable. A [named edit](SOURCE_BINDINGS.md#editing-the-return-value)
  works when the function returns that input directly. This extends the
  December 29 ordinary-call decision and supersedes identifying an entry
  by loop target spelling or a read by its destination alone.

- **2026-12-29** — Use the [same bindings](SOURCE_BINDINGS.md#editing-the-return-value)
  for an ordinary Python call and an inspected drawing. `derivatives(f, *args, **kwargs)`
  runs the call once. Edit its return through a named input without running
  it again. Keep `derivatives()` for the current scope. A gesture stays
  with its original owners, including intermediate containers and tuple
  components. Refresh the calculation for an edit while letting the popup
  redraw independently. This implements the December 29 ordinary-call
  decision and supersedes the proposed separate `record` context manager.

- **2026-12-29** — Keep common editing behavior in the framework.
  A view can present or return a value without knowing where it will be
  written. The [bindings](SOURCE_BINDINGS.md#following-a-result) own that
  decision, including during a drag and when a style replaces a renderer.
  This extends the December 29 stateless picker and keyed item decisions.
  It supersedes keeping the rule for recognizing an edit destination
  specific to one editor or one kind of styled result.

- **2026-12-29** — Let the layout move to accommodate the edit. When
  the pointer crosses an XY pad’s edge, keep the point under the pointer
  and extend the pad in that direction. The existing [collision system](WINDOW_COLLISION_COLUMNS.md#connected-edges)
  carries the push through enclosing views as far as the native window.
  The old edge keeps its coordinate. If it marked +1, dragging past it
  can select +1.2. Releasing there leaves +1.2 under the pointer.
  This extends the December 28 nested resize decision to value drags
  and supersedes the XY demo’s automatic rescaling on release.

- **2026-12-29** — Follow the selected use through a [completed call](INSPECT_CALLS.md)
  or a view option consumed outside the Python body. Keep the foreground
  selection and let **Behind** reach the earlier drawing under it. A
  uniquely keyed item keeps its selection across reorder and loses it
  on removal. This extends the minimum target decision and supersedes
  using the occurrence alone when the iteration has a stable key.
  Include corner radii, outline width and fractional font size alongside
  resolved colors. Color samples show the value being edited.
- **2026-12-29** — Give Inspect one [minimum target size](INSPECT_PLAN.md#minimum-target-size)
  across the framework. Enlarge small rectangles automatically for
  inspection, including individual letters. Favor the innermost drawing
  over its enclosing background so its callers remain available below
  it in Inspect. This supersedes requiring a direct hit on a small
  drawing in the December 27 picking decision. Keep the view under the
  pointer, existing right-click handlers and menus in charge of routing.

- **2026-12-29** — Let Inspect mirror the [call stack, code and nested
  values](DESIGN.md#follow-a-drawing-back-to-the-view) behind the selection.
  Start with the selected call open, followed by its callers in stack
  order. Expand a calculation by its label and edit the result beside
  it. This supersedes the December 27 flat default presentation.
  Make the depth of the hierarchy visible. A [relative style rule](DESIGN.md#what-a-rule-sees)
  can express each parent-child relationship without knowing the absolute
  depth of the call. Keep all the inputs available. This extends the
  December 27 visibility decision. Custom inspectors keep the editable
  mapping.

- **2026-12-29** — Keep [resize gestures reversible](WINDOW_COLLISION_COLUMNS.md#sticky-reversal)
  when neighboring panes change. Keep the pressed edge and count the
  hand's travel once, including through a chain of pushes and pulls.
  Custom dividers settle on `finish()` like built-in ones on release.
  Restore a returning divider by view, split and pane keys. Fit its
  position within the current enclosing edges. This extends the December
  28 resize decisions and supersedes both resetting on a changed limit
  and treating a returning divider as new. [Clipping a row](WINDOW_COLLISION_COLUMNS.md#gestures)
  keeps the pressed divider active even if the list skips drawing it.
  This supersedes handing that drag to the enclosing pane.
- **2026-12-29** — Use one rule for [keyed edits](GUI_VIEW_GUIDE.md#how-draw_any-picks-an-editor)
  in collections and Inspect. An edit returns the same owner after mutation
  or a replacement that travels up to the first writable owner or the caller.
  This extends the December 18 return rule to nested values and supersedes
  treating only plain tuples as replaceable in ordinary collections.

- **2026-12-29** — A developer should be able to use and test Inspect's
  calculation and editing machinery through `derivatives()` without
  opening a popup. This extends the December 26 scope decision and
  supersedes treating the same shape of returned mapping as sufficient
  for the December 27 inspection view. Keep live edits so the next
  execution agrees with the edited code. See the [implementation
  proposal](INSPECT_PLAN.md) for the remaining gaps.

- **2026-12-28** — A style edit through Inspect must reach the running
  rule and its helpers on the next draw. Use the same live constant
  bindings as other Python calls. Reverse a drag to restore its starting
  result, including a scalar offset. Grabbing a signed HDR color at
  its marker preserves the components outside the visible gamut.
  This extends live edits and supersedes the prototype's rule-only
  replacement and clipping a signed value on the first press.

- **2026-12-28** — When editing a background through a shared style,
  minimize changes to the other backgrounds. Keep the outer fill fixed
  when changing the inner one and vice versa whenever the rule allows.
  Preserve the function's written shape. Adjust only existing inputs,
  even when extra coefficients could make a target reachable. This extends
  the resolved color decision below and supersedes judging an inverse
  edit by the selected color alone or expanding the rule to improve the fit.

- **2026-12-28** — Surface resolved colors as ordinary editable RGB or
  RGBA values through Inspect, including direct draw-list calls such as
  `add_rect`. The regular tuple editor supplies the swatch and picker.
  This extends the December 27 tuple decision and supersedes the
  prototype's dedicated background panel and picker controls.


- **2026-12-28** — Edits from Inspect and `derivatives()` should reach
  the next execution without recompiling Python. Update verified function
  defaults, decorator inputs, captured cells and individual constant
  loads. Preserve the active inspection and existing state and Source
  ownership. This extends the 27 December live class decision and
  supersedes waiting for a reload after a literal edit when the running
  function can accept the change.

- **2026-12-28** — Resize nested columns and rows like tiles. Dragging
  an inner divider past a minimum pushes the next pane on that side,
  then the window. Reverse the same drag to restore them. This extends
  the [window rules](WINDOW_COLLISION_COLUMNS.md#connected-edges) and
  supersedes connecting a nested fill directly to the window when
  ordinary views sit between the splits.

- **2026-12-28** — Keep a right-drag resize going as panes appear or
  disappear. Keep each pressed edge while it exists, then follow the
  same side of the enclosing pane or window. This extends the December
  16 [window rules](WINDOW_COLLISION_COLUMNS.md#gestures) and supersedes
  ending a resize whenever the layout changes.

- **2026-12-28** — Keep the source of a parsed value when it travels
  through analysis, stored results and drawing helpers. Inspect can edit
  the [original tuple](SOURCE_BINDINGS.md#inspecting-a-drawing) from a
  definition or a use, including a resolved import. This extends the
  December 27 ownership decision and supersedes treating the RGB of
  a definition tint as three read-only observations.

- **2026-12-28** — A `with style(...)` block asks for Inspect inside
  `style.__exit__`, while the style and its caller are live. Keep the
  view's inputs and locals alongside the style's parameters. This
  supersedes waiting until the enclosing view returns for that
  background inspection. A picked drawing still takes precedence.

- **2026-12-28** — Right-clicking `print` in `draw_editor` should show
  the purple picker for the syntax color that drew it. Inspect should
  find the setting through the ordinary Python drawing code, without
  the editor naming an inspection target. Stop at the live palette
  entry and let its owner handle persistence. This extends the 27
  December path and tuple decisions and supersedes the proposal to
  [trace the palette initializer](INSPECT_EDITOR.md#where-the-palette-edit-belongs).
- **2026-12-28** — An unresolved step in a drawing makes only its
  possible inputs uncertain. A confirmed use of the same input takes
  precedence. On empty space, show which inputs the view read this run.
  This clarifies the input metadata decision below and supersedes
  marking all unmatched rows **Unknown** after one missing step.
- **2026-12-27** — Label unused inputs and uncertain dependencies in
  Inspect without hiding them or changing how they edit. Usage belongs
  to the selected drawing, including the conditions controlling it.
  A zero derivative still counts as a dependency. Expose [metadata](SOURCE_BINDINGS.md#input-metadata)
  alongside ordinary values for custom inspectors. This extends the
  runtime state decision below and supersedes showing every input
  with no indication of which drawing uses it.
- **2026-12-27** — Show all inputs to the inspected drawing and view,
  including runtime state. Edit live state through the same controls
  as source values. Keep the owner’s existing persistence rules.
  This extends the input visibility decision below and supersedes
  using a source binding, derivative or saved-state entry as a condition
  for appearing in Inspect. See the [implementation plan](INSPECT_RUNTIME_STATE.md).

- **2026-12-27** — Inspect and `derivatives()` include booleans and
  strings. Edit a switch or text directly through its owner, including
  source-defined settings such as `Toggles.developer_mode` and
  `Toggles.HDR.output`. Use the existing Boolean and string controls.
  This supersedes the numeric-only restriction on editable inputs.
  Only numbers participate in the arithmetic solver.
- **2026-12-27** — Editing a source-defined class constant through Inspect
  writes through [Source](NATIVE_EDITOR.md#what-gets-written) to its
  defining file and updates the live class. For example, dragging
  `Toggles.TextEditor.scope_guide_thickness` edits `toggles.py` without
  requiring `@save`. This supersedes the class settings decision below
  on persistence in Inspect. Ordinary `draw_any(Toggles)` edits still
  follow the class’s save policy.
- **2026-12-27** — [Keep the inputs available](DESIGN.md#keep-the-inputs-available).
  Inspect includes the selected call’s numeric arguments, inline constants,
  helper inputs, omitted defaults, limits and exponents. Keep a dependency
  when a layout converts an integer to a float or a clamp changes which
  input wins. A known value can be inspected while its derivative or
  edit destination is unknown. This supersedes the 27 December rule
  that differentiation alone determines membership and the restriction
  to class settings for inputs written directly in a drawing.

- **2026-12-27** — Inspect follows numeric settings on ordinary classes,
  including a setting passed directly to a drawing or through a cached
  editor color table. Edit the live class under its existing save policy.
  If an intervening call could have replaced the owner, standalone
  `derivatives()` leaves the earlier read out. This extends the named
  input decision below and supersedes treating class fields as fixed
  operands.
- **2026-12-27** — Follow the path that ran when a drawing opens Inspect.
  Keep the source of a value through branches, reassignment and sorting.
  Independent loop iterations can keep their inputs until needed. This
  extends the live-call decision below and supersedes discarding all
  local calculations at the first jump in an inspected drawing.
- **2026-12-27** — Inspection belongs to the view under the pointer.
  Right-clicking inside Inspect can inspect that view in turn. Closing
  the child leaves the parent's inspection live. This extends the
  ordinary child decision and supersedes the single selection per window.
- **2026-12-27** — Inspect the live drawing function even when it belongs
  to MeltyGUI itself. This supersedes the prototype's rule of skipping
  framework functions to reach an application caller.
- **2026-12-27** — A right-click anywhere in a `@gui` view's bounds can
  inspect the view itself, including its background and empty space.
  A drawing under the pointer takes precedence. Existing menus and
  explicit right-click handlers still own their clicks. This extends
  the live-call decision and supersedes requiring an ImGui drawing at
  the pointer.
- **2026-12-27** — Register an ordinary inspection view with
  `meltygui.inspect_gui(draw_inspect)`. It receives the editable mapping
  that `derivatives()` would return at the drawing call. The default view
  calls `draw_any(input_value)`. This supersedes the prototype's fixed
  display of stack frames and read-only locals and extends the live
  inspection decision below.
- **2026-12-27** — Inspect exposes numeric tuples as Python tuples.
  Each component follows its own inputs through indexing, unpacking
  and calls. Use the existing color picker for RGB and RGBA. When
  several components share an input, fit them together and preserve
  the calculation. This extends the Source path decision below and
  supersedes limiting discovery to scalar fields.
- **2026-12-27** — Inspect follows a named number through its Source
  path, including a dictionary key used by a caller. Equal numbers
  stay independent. A dictionary supplied as live state keeps its
  existing owner. This extends the inspection decision below and
  supersedes identifying a named number by its position and value.
- **2026-12-27** — Inspect returns a dictionary-like result. A named
  input in the caller can be edited by that name. This supersedes the
  26 December proposal to return the original expression. The later
  input visibility and runtime state decisions above supersede the
  initial restrictions to differentiated values and Source-only edits.
- **2026-12-26** — Asking for a width of 200 changes the input that
  produces `width`. If `width` is 300 and `right = width + 12`, those
  numbers remain 300 and 312 for this call. The next frame evaluates
  the same expressions and gets 200 and 212.
  This extends the next-frame rule to inverse edits and supersedes
  the idea of updating existing numeric objects in place.
- **2026-12-26** — [Edit a result through a chosen input](DESIGN.md#edit-a-result-through-a-chosen-input).
  Let the inspector evaluate this call's values and derivatives at
  candidate inputs without rerunning the drawing or applying trial
  edits. The person chooses which input changes and drags in units
  of the result. Generating symbolic derivative code can wait.
- **2026-12-26** — The first use for differentiation in the inspector
  is a slider that moves the result linearly. For `width = 400 * gain ** 2`,
  equal slider steps should take the bar from 100 to 120 to 140 pixels
  and back. The corresponding changes in `gain` differ in size. This
  extends the [drag example](DESIGN.md#inspect-a-drawing-while-it-runs)
  and supersedes treating a slider on the input alone as sufficient.
- **2026-12-26** — A function should return automatic differentiation
  results for the current Python scope, independently of how inspection
  opens. Include the function's inputs and constants wherever practical.
  In the [bar example](DESIGN.md#inspect-a-drawing-while-it-runs),
  `width = 200 * gain`. At `gain = 0.5`, the slope of `width` is 200
  with respect to `gain` and 0.5 with respect to the literal 200.
  This supersedes limiting the question to one predetermined control.
- **2026-12-26** — The inspector remains an ordinary child of the
  drawing operation for as long as it is open. Interacting with a
  control runs the drawing code with its callers on the Python stack,
  including through `melty_window=True`. The control edits the value
  now and the drawing shows the change on the next frame. Finish the
  current call once. Ideally, reuse the drawing when its appearance
  is unchanged. An open inspector alone does no work. This extends
  the opening decision below and supersedes the earlier open timing
  question in the [drag example](DESIGN.md#inspect-a-drawing-while-it-runs).
- **2026-12-26** — For automatic view controls, the drawing operation
  under the pointer requests inspection while its callers are still on
  the Python stack. MeltyGUI can route the click, schedule a redraw and
  manage the popup. This supersedes opening the inspector from the window
  after looking up the enclosing view. See the [two bars and the
  breakpoint](DESIGN.md#inspect-a-drawing-while-it-runs).

- **2026-12-27** — Follow another view by reading the fields of its
  `return_extras=True` handle. Use `handle.here` for its box in the
  reader’s coordinates. Supply `on_scroll=` on the call to coordinate
  vertical scrolling. This supersedes the explicit `cache.watch` step
  of the 22 December [Pair](DIFF_PAIR.md) decision. Keep
  `draw_diff(before, after)` and its replaceable marker.

- **2026-12-27** — Add up wheel movement on each axis between frames.
  Scroll views and `on_scroll` use 80 logical pixels per wheel unit,
  including sideways scrolling in the editor. This supersedes the
  40-pixel step and keeping only the last event. Keep the system wheel
  multiplier and deliver raw steps to controls that ask for them.

- **2026-11-06 to 2026-11-17** — Identity comes from the parent, view and
  stable key, name or ordinal. Avoid deriving it from the input or source
  line. Read caller values through the framework. Preserve live values
  across hotswaps and saved state through renames. Keep each view's state
  independent even when several views render the same model.
- **2026-12-27** — When a collection changes shape, keep compatible
  expansion state and drop incompatible paths. For example, replacing a
  function with a tuple keeps the field open and forgets its former
  `parameters` and `locals`. This clarifies the November state decision.
- **2026-12-15** — Have `@gui` inject typed local state. Initialize objects
  once and give their methods the latest inputs. Let empty inputs work.
- **2026-12-16 to 2026-12-17** — Return edits directly and let the framework
  confirm them without a manual wake. Preserve continuous typing. If
  a press commits a field, Reset replaces the result and +1 adjusts the
  committed result. With no field edit, use the caller's value.
- **2026-12-18** — Borrow every supplied data argument from the call.
  When the caller omits a parameter, view state supplies it. The first
  parameter is the target of a returned edit. For an omitted value this
  is the same write as `draw_state.option = value` for `option`. For a
  supplied value the caller receives the edit. This supersedes treating
  arguments differently by position for storage and persistence. See the
  [current behavior](GUI_VIEW_GUIDE.md#state).
- **2026-12-17** — Use `options=` in new selection interfaces. A list
  selection means multiple, including an empty list. Keep selection
  inline in `draw_tabs`. Only the background changes on selection.
  See the [published calls](GUI_VIEW_GUIDE.md#public-views) for the
  existing dropdown's spelling. Text and list widget trials remain open.
- **2026-11-12 to 2026-12-16** — Preserve empty-space movement, right-drag
  resize and release-only context menus. Movable child windows and popups
  keep user geometry. [Window rules](WINDOW_COLLISION_COLUMNS.md) govern
  shared edges, containment, reversal and backend limits.

## State and source

- **2026-12-28** — Use `colors = save({...}, to_code=True)` for the
  editor's syntax palette. A module dictionary can also use `save({...})`
  to stay on this computer. Both remain ordinary dictionaries.
  This extends the December 23 persistence decision and supersedes
  requiring a class solely to save a dictionary.

- **2026-12-18** — Most `@gui` views should need no cache of their own.
  [LiveDict](APPS.md#share-a-computed-result) owns the data and shares
  computed answers. Reading a key subscribes the view. Writing through
  the mapping invalidates affected reads automatically. `LiveDict` and
  `computed` supersede the prototype names `Folder` and `files`.
- **2026-12-18** — Invalidation follows a mutable object passed directly
  to a view in any data argument, including `options=`. This supersedes
  tracking only the primary input. An in-place edit returned by another
  view and an explicit `cache.invalidate(obj)` reach the same consumers.
  Replacing or dropping an argument ends that dependency unless the
  view still receives the object elsewhere.
- **2026-12-23** — Preserve the author's [choice of persistence](APPS.md#where-state-lives)
  for class fields. No decorator means this run in RAM. `@save` means
  this computer. `@save(to_code=True)` means all installations because
  the edit changes the code. Use `draw_any(Dusk)` for the live class
  in all three cases. This clarifies the 9 December decision and supersedes the
  17 December recommendation to save every preset in source.
- **2026-12-09** — An app's state is a class with no instance. `@save`
  keeps values between runs. `@save(to_code=True)` makes the defining
  source the store for tunable constants, including in installed packages.
- **2026-12-15 to 2026-12-17** — One `Source` owns the document, all file
  I/O and the tree. Use `draw_editor(source)` and `draw_any(source)`.
  Direct indexing and held branches must update cached readers. This
  supersedes requiring `source.tree`. The tree is still available.
- **2026-12-28** — Browse [history](NATIVE_EDITOR.md#browse-history) from
  the same Source used for editing. Each revision is a read-only Source
  with commit metadata. Filter a function or class to changes to that
  definition. This extends the December 15–17 Source decision and
  supersedes having to supply a known Git revision for every comparison.
- **2026-12-27** — `draw_any` should show an RGBA `background` as a color
  chip that opens the picker with alpha. This supersedes RGB-only
  detection for color tuples.
- **2026-12-24** — Show class assignments as `Source(cls)` does, including
  inline lambda text and calls inside containers. Keep the class's save
  policy. This supersedes the separate lambda layout for class fields
  and the limitation to calls at the root of an assignment. Inspecting
  the function itself still shows its parameters and expression.
- **2026-12-24** — Use the `Source` tree for class inspection. A field
  assigned a call expands to its written arguments, including positional
  arguments and nested calls. Editing an argument rebuilds the live field
  under the class's existing save policy. This supersedes the 23 December
  requirement to pass a `Source` explicitly to edit call arguments.
- **2026-12-24** — `draw_any` shows a lambda directly or under its class
  field with `parameters` and an editable `expression`. Keep edits on the
  running function. For lambdas this supersedes the 23 December
  `parameters` and `locals` layout.
- **2026-12-23** — `draw_any(f)` shows a Python function as `parameters`
  and `locals`, like `Source(f)`. A static method in a class opens the
  same way. Edits change the running function in memory and leave its
  Python file alone. This extends live class editing to static methods.
  Use `draw_function(f)` explicitly for the button that calls it.
- **2026-12-24** — Include inherited fields when inspecting a class with
  `draw_any`, including classes nested in a collection. Show each field
  once using Python's lookup order. This supersedes listing only the
  class's own fields in the 23 December inspector.
- **2026-12-23** — `draw_any(StylePresets)` edits live class attributes
  with or without a decorator. The edited row supplies the attribute
  name. Return the original class. Only `@save` determines persistence.
  This supersedes the earlier 23 December automatic `Source` lookup
  and the 17 December requirement to construct a `Source` for class
  editing. Pass a `Source` explicitly to edit Python expressions.
- **2026-12-17** — For a preset inspector make one saved source class
  per look. Create `Source(Dusk)` once for `draw_any`. Apply `style(Dusk)`
  around the preview. Adding a field should supply its own editor.
- **2026-11-11 to 2026-12-10** — Share text and undo across editors.
  Keep selection, folding and scrolling local. Anchor markers to statements.
  Let an editor navigate into another file without requiring the app to
  manage windows. Keep analysis and I/O off the render thread.

## Runtime

- **2026-12-30** — Judge recorder complexity by how often a new way of
  writing ordinary Python forces us to change existing rules. A larger
  mechanism can be worthwhile if it remains stable. Aim to [follow an
  edit through combinations of supported operations](INSPECT_PROVENANCE.md)
  without new rules for each combination. This extends the earlier
  December 30 decision and supersedes using handwritten line count alone
  to judge simplification. The proposed implementation is still open.

- **2026-12-30** — For Inspect and `derivatives()`, prioritize correct edits
  and fewer handwritten rules. Keep the feature set on stock Python.
  [Deriving instruction rules from CPython](INSPECT_INSTRUCTIONS.md) is the
  next approach to try. This supersedes pursuing a custom interpreter or
  faster recording as the next goal. The December 29 editing behavior stands.

- **2026-12-29** — Give the person using Inspect the experience of
  editing inside the selected call. The drawing and popup can run
  independently. This clarifies the December 27 popup decision and
  supersedes the December 26 requirement for the original Python
  frames to be present on every drag. Keep explicit requests for
  [live callers](GUI_VIEW_GUIDE.md#live-python-callers).

- **2026-12-28** — Move or resize Inspect through a native window
  edge using the current bindings at every open level. Keep drawing
  the app at its new size. Refresh affected inspections on release.
  This extends the resize decision below and supersedes tracing
  callers on every frame of an edge push.

- **2026-12-28** — Resize Inspect with its current bindings. Record
  the selected view and its callers up to the chosen drawing. Release
  the hooks before painting the popup and keep edits live. This extends
  the 27 December popup decision and supersedes replaying the caller
  chain for a resize alone under `derivatives()`.
- **2026-12-27** — Let the Inspect popup redraw without requesting
  live callers. This supersedes the popup’s automatic request on every
  interaction in the 26 December decision. The inspected drawing and
  views that request live callers still keep them.
- **2026-12-27** — Support [live Python callers](GUI_VIEW_GUIDE.md#live-python-callers)
  for inspection through cached views and nested Melty windows.
  This extends the 26 December inspector decision and supersedes
  independent redraw for the requested path only. Keep unrelated
  siblings cached. A wake after the call site waits for the next frame.

- **2026-12-24** — Use `cache.invalidate_node(node)` on the render thread
  to request one view. Run it this frame if it has yet to run, otherwise
  next frame. This extends the 17 December once-per-frame decision and
  supersedes checking execution history at each invalidation site.
  An explicit `wake_next` still asks for the next frame. Workers use `wake`.

- **Platform scope.** Desktop `@gui` uses the OpenGL host. The [iOS host](../meltygui/platforms/ios/README.md)
  still runs plain ImGui. A Metal port of the retained path is open.

- **2026-11-07 to 2026-12-17** — Preserve immediate returns, independent
  redraw and automatic cache selection. No work without input or new
  data. No view body twice in a frame, including launch, resize and
  accepted edits. Enable `Toggles.developer_mode` to check the red marker.
  Keep input close to presentation, adapting to refresh rate and load.
- **2026-11-12 to 2026-12-12** — A hosted ImGui app should run as written.
  Respect its own fonts, regions, input and idle behavior. Surrounding
  styles can adjust the result.
- **2026-09-18** — Follow the [tensor contract](TENSOR_RENDERING_REQUIREMENTS.md).
  Keep both renderers viable. Raymarch on the tensor's GPU. Transport
  only the resulting image. An unsupported path reports a local failure.
- **2026-12-22** — On native Wayland, allow 4.5 ms for the compositor at
  120 Hz and increase that margin after two recent misses. Draw immediately
  when the next free refresh is tight. This supersedes the 3.5 ms margin,
  three-miss threshold and deferring a tight frame by another refresh.
- **2026-12-22** — Color the title bar's `Present` reading red when the
  window's latest presentation missed its target refresh. This replaces
  the fixed text color for that reading on a pacing miss.
- **2026-12-22** — Desktop title bars show ImGui's average frame rate as
  `fps`, excluding idle gaps while waiting for input. On Wayland, use the
  frame callback to recognize short pauses between movements. This replaces
  relying on a 50 ms cutoff alone. Keep the render-time estimate as `potential`.
- **2026-12-19** — Show Hyprland's change counts and relaunch action in
  custom desktop title bars. Use the session service for updates. Other
  desktops incur no change monitoring or extra frame requests.
- **2026-12-17** — Load fonts asynchronously. Font loading must not add
  to app launch time. This replaces the font decisions of 2026-12-07 and
  2026-12-09.

## Color and styling

- **2026-12-29** — Style font sizes change continuously. Keep fractional
  sizes and character advances through layout, wrapping and input. Preserve
  LCD coverage and hinting by placing native glyphs on the subpixel grid.
  Use nearby glyphs during a drag and bake the exact size asynchronously
  after a pause. This supersedes half-point lookup and whole-pixel
  advances and keeps the December 17 asynchronous loading decision.

- **2026-12-29** — Resolve the [renderer of a nested value](GUI_STYLING.md#replace-a-renderer)
  before deciding whether to flatten it into a collection. A replacement
  gets its own height and sends edits to the same owner. Removing the rule
  restores compatible expansion state. This extends the December 28 nested
  layout decision and supersedes limiting replacements to collection leaves.

- **2026-12-29** — Inspect should let people edit the result of a
  style rule through the inputs that produced it. Background color
  was the first example. This generalizes the December 28 resolved
  color decision and supersedes treating backgrounds as the full scope
  of that interaction. See [current support](SOURCE_BINDINGS.md#inspecting-a-styled-fill).

- **2026-12-28** — Keep view colors on the live drawing stack so
  [Inspect](GUI_VIEW_GUIDE.md#right-click-inspection) can reach the tuple
  behind a drawing. This supersedes the November 12 value controls'
  shared `look(tint)` table and its cache.

- **2026-12-28** — Make nested layout the default for `draw_any` once it
  preserves the existing editors and matches their performance. A left
  margin follows each open collection. This supersedes the earlier
  December 28 decision to reserve nesting for `draw_any_nested`.

- **2026-12-28** — Move a run of content once per margin layer. An
  explicitly positioned child shares its parent's local coordinates.
  A new layer can move it again. Keep the facing sides of sibling gaps
  and the perimeter of a layout that measures its own rows. Apply the
  translation after resolving each axis from the call, saved edits,
  `initial` or the definition. Keep authored positions local. This
  supersedes applying the full inherited margin on every explicit
  placement in the December 27 decisions.

- **2026-12-27** — Allow relative rules to use Python `min`, `max` and
  ordered comparisons on individual RGB channels, corners and margin
  sides. Preserve opacity when operating on RGB. This supersedes requiring
  a vector operation for every comparison. Rules can still use the full
  value to combine channels or set alpha.

- **2026-12-27** — Margins move explicitly placed views and their hit
  areas while preserving their size. This supersedes the proposed
  reduction of width and height inside an allocation. A flush edge
  starts at zero and only siblings divide an existing gap. Use the
  same placement for numbers, lists and rules. This extends the
  earlier December 27 scope decision and supersedes inferring painted
  boxes from a list of stops. A rule can still select boxes explicitly.

- **2026-12-27** — Apply a relative margin once around a run of content
  and on both facing sides of a sibling gap. A view, ImGui group or
  ID scope inherits the space already placed by its caller. Wrapping a
  button in all three leaves its position unchanged. This supersedes
  charging the inherited margin again inside each view and inferring
  ordinary widget spacing from painted rectangles.

- **2026-12-28** — Draw a background rectangle behind each column.
  Drag the gap between columns to resize them. This supersedes the
  December 27 foreground divider and decoration decisions for columns.
  Row dividers and tile grips remain foreground marks.
- **2026-12-27** — Exclude closed outlines from `decoration`. Their color
  follows the underlying fill. This supersedes treating all strokes as
  decoration in the earlier December 27 decision below.
- **2026-12-27** — Give marks their own `decoration` color rule, with the
  same offsets, functions and stops as `background`. It covers disclosure
  triangles, pane dividers and tile grips. This supersedes always keeping
  their original color difference from the fill. Omitting the rule keeps
  that behavior.
- **2026-12-27** — Draw dividers and tile overlays in the foreground of
  the view that declared them. They follow the same rules as ordinary
  drawing in that view. This supersedes drawing them outside the view’s
  style and keeps the December 22 rule for reusing panes during a drag.

- **2026-12-24** — Inherit effects through nested views like other style
  properties. An inner effect replaces the inherited one. `effect=[]`
  clears it for that scope. This supersedes limiting effects to the
  block and its directly called views.

- **2026-12-24** — Open the [MeltyGUI color picker](HDR_PORTABILITY.md#picker)
  from inline tuple and hex swatches in the code editor. Round picked
  tuple channels to at most three decimal places, about 10 bits from
  zero to one. This supersedes the editor’s separate channel sliders
  and full-precision tuple output.

- **2026-12-22** — `font_color` measures an offset from the resolved
  opaque background under the text. A scalar or RGB tuple pins that
  difference, even on nested fills. This supersedes always preserving
  the written difference for explicitly styled text.
- **2026-12-22** — Resolve text color in the same order as background
  color. Measure `delta` before the layer changes either color. Use that
  layer’s new background as `parent`. Omitting `font_color` and returning
  `parent + delta` both preserve the incoming difference. This supersedes
  using the final background for every text rule.

- **2026-12-01 to 2026-12-15** — Default to [HDR and Rec. 2020](HDR_PORTABILITY.md).
  Keep float tuples and the full signed range. Preserve values above white
  through editing and saving.
- **2026-12-14** — A number is a signed offset, replacing the earlier
  absolute-size interpretation. A rule returns its result. Negative margins
  can cross zero into overlap. Keep the frontmost item interactive.
- **2026-12-15 to 2026-12-16** — The [target for layers](DESIGN.md#what-a-rule-sees)
  is to transform the preceding result. An omitted property persists.
  A view's decorator acts inside its caller's style. For an additive rule
  expose the newly resolved `parent` and the incoming `delta`. Do not
  require the original value, current value or absolute depth. Halve an
  ambiguous sibling gap once and retain both contributions across layers.
- **2026-12-16** — Follow connected edges through to the native window.
  Contact alone creates no shared constraint. Editing that constraint is
  separate intent. Try a reversible approximation at a real boundary.
  Automatic differentiation is for modifying views. Keep it separate
  from ordinary styling in new designs.
- **2026-12-20** — Keep ordinary styling local. Each layer transforms the
  previous result. Preserve the solver for explicit layout work. This
  supersedes automatic inverse placement during ordinary styling. Margins
  can move a row and its hit area without changing a total the caller has
  already calculated. See [relative layout](GUI_PROTOTYPE.md#relative-layout).
- **2026-12-03 to 2026-12-15** — Keep procedural backgrounds cheap to draw
  and easy to call. `draw_texture` is available. Mixing materials as
  coordinates remains an experiment.
- **2026-12-20** — Provide a small library of three common effects in
  `meltygui.effects`. Use `glass`, `shadow` and `blur` with `style` as they
  are or call them with keyword overrides. Keep `meltygui.effect` for
  custom effects. See [Effects](GUI_STYLING.md#effects).
- **2026-12-20** — Adopt Stack for `melty_window=True` and popups. This
  supersedes the experimental status of floating glass. With automatic
  caching, `behind` samples the retained app in stacking order, including
  content outside the floating window. Separate desktop windows remain
  independent.
- **2026-12-23** — Keep Style Studio in one file with a module-level
  `@os_window`. The left column only inspects `Source(StylePresets)`.
  Keep the look and sample tabs in the preview column. Omit code tabs and
  Gallery. This supersedes the 20 December Studio layout, layer controls
  and Gallery decisions.
- **2026-12-23** — Bring the patterned background back as a saved toggle
  in Style Studio’s preview column, independent of the look and sample.
