# Rust `@gui`: requirements and design decisions

2026-12-17 (Lukas)  Keep [immediate mode local](DESIGN.md#keep-immediate-mode-local). We accept that a call cannot see future siblings. Leave whole-group rearrangement to styles. The proposed `with row():` and `with flow():` wrappers would move that responsibility into the view.

2026-12-17 (Lukas)  Keep selection inline in `draw_tabs` so the press and its effect are readable together.

2026-12-17 (Lukas)  Publish [`draw_tabs`](GUI_VIEW_GUIDE.md#tabs) in MeltyGUI. Show selection through the tab background alone. Keep the label color unchanged and omit the underline.

2026-12-17 (Lukas)  For a [`draw_any` inspector for style presets](DESIGN.md#start-with-the-interfaces), give each preset its own `@save(to_code=True)` class. Create `dusk = Source(Dusk)` once, call `draw_any(dusk)` and apply `style(Dusk)` to the preview.

2026-12-17 (Lukas)  Adopt [Essential](ESSENTIAL.md) for ongoing `@gui` work. Carry forward current experiments with their comparisons intact. Leave legacy apps for a separate decision.

2026-12-17 (Lukas)  When a [button press finishes a field edit](GUI_VIEW_GUIDE.md#controls-on-one-line), a replacement such as Reset wins. A step such as +1 adjusts the value just committed. If the field reports no edit, use the caller’s value as the starting point.

2026-12-17 (Lukas)  Prefer [immediate-mode composition within a view](DESIGN.md#keep-immediate-mode-local). On [one line](GUI_VIEW_GUIDE.md#controls-on-one-line), put fixed-width and wrapped elements first and the filling element last. This authoring preference places [no restriction on styles](#local-style-decisions).

2026-12-17 (Lukas)  Save [guidance for missing keys](EXPERIMENT_IDEAS.md#let-the-running-app-point-out-a-missing-key) for a future experiment. Explore using automatic differentiation to trace ambiguous calls in a running view and guide the author to a direct source edit.

2026-12-17 (Lukas)  The [widget trials](GUI_WIDGET_WAVE_ONE.md) measure how reliably agents independently produce working views that read like the reference examples. Observe failures without coaching or revising the submissions. Improve the global instructions, MeltyGUI docs and tools between runs. Defer library integration for now.

2026-12-17 (Lukas)  Keep double render diagnostics for framework work. Client apps run quietly by default. Enable the red outline and label with `Toggles.developer_mode = True`.

2026-12-17 (Lukas)  [Use Source directly](NATIVE_EDITOR.md#sourcetree-the-code-as-keys-and-values) for recursive dictionary access and `draw_any(source)`. Keep `.tree` available. Edits from code, held branches and the property view should reach cached readers without the caller managing invalidation.

2026-12-17 (Lukas)  Prefer `options=` for the available values across [selection views](GUI_WIDGET_INTERFACES.md#picking-a-value). This supersedes the December 16 spelling `choices=`. The first argument remains the selection, with a list for multiple selections.

2026-12-17 (Lukas)  Include `draw_text` and `draw_list` in the widget library plan. Compare [simple list calls and variants that accept a child item renderer](GUI_WIDGET_INTERFACES.md#list-interface-experiments) before settling the interface.

2026-12-17 (Lukas)  Have the framework refresh the [reference radio group and tabs](GUI_WIDGET_INTERFACES.md#three-reference-designs) after edits so their bodies need no cache parameter or scheduled wake. Preserve continuous typing in `draw_editor`.

2026-12-16 (Lukas)  The [radio group](GUI_WIDGET_INTERFACES.md#three-reference-designs) should work as a loop over buttons that returns the selected value. When the caller accepts the edit, the marker should move without another pointer event or an explicit `cache.wake_next` in the view.

2026-12-16 (Lukas)  Review [reference designs](GUI_WIDGET_INTERFACES.md#three-reference-designs) for radio buttons, tabs and the menu bar before the implementation wave. Build the widget playground on `draw_tiles` with editable inputs, independent sizing, relative styles, nested and floating instances, empty and extreme values, live returns and implementation source.

2026-12-16 (Lukas)  Use the [shared parameter vocabulary](GUI_WIDGET_INTERFACES.md#parameter-vocabulary) when designing widget interfaces. The same name carries the same meaning across views.

2026-12-16 (Lukas)  In [views that support multiple selection](GUI_WIDGET_INTERFACES.md#single-and-multiple-selection), passing a list as `input_value` selects that mode, even for an empty list. The available values are independent of the selection mode.

2026-12-16 (Lukas)  Design the [widget interfaces](GUI_WIDGET_INTERFACES.md) before comparing implementations. Build reusable views in layers so authors can compose them from memory and style their parts.

2026-12-16 (Lukas)  Separate relative styling, layout understanding and placement, differentiation and source discovery, and live editing in the [three implementation comparisons](GUI_STYLING_REIMPLEMENTATION.md). Put all additional framework usage in `~/Desktop/relative-styles` and point the same callers at each experimental worktree.

2026-12-15 (Lukas)  Apply the [design principles](DESIGN.md) across Melty. Design for practiced use and reversible exploration. Start with the interfaces. Write the caller first and make the API easy to remember. “Build the house before painting the mailbox” and expect to iterate on the code.

2026-12-15 (Lukas)  HDR and Rec. 2020 are the default for color choices, including palettes. Keep the default HDR picker and preserve the full range when editing, displaying and saving colors.

2026-12-15 (Lukas)  Make [width and height](GUI_VIEW_GUIDE.md#width-and-height) easy to find. `width=None` and `height=None` wrap contents. `width=1e8` and `height=1e8` fill the parent. Each axis works independently.

2026-12-15 (Lukas)  Let `@gui` initialize and inject view-local state objects. Declare the typed parameter and update the object as inputs change. Avoid constructing it in the view and assigning it to `draw_state`.

2026-12-15 (Lukas)  Use `Source` for all code rendering and editing. Limit code file I/O to what `Source` provides. Leave manual load and save workflows out of editor specs and apps.

2026-12-15 (Lukas)  Always use `Source` when loading and editing code. Keep ordinary view calls visible at the point of use. Avoid wrappers around controls such as `draw_button`.

2026-12-15 (Lukas)  Use bare `@os_window` for simple apps. Seeing the root function name as the window title helps locate its code.

2026-12-15 (Lukas)  Prefer a class for an editable style. Pass the same class to `meltygui.rust.style_editor(SomeStyle)` and `with style(SomeStyle):`. Reuse the ordinary value editors.

2026-12-12 (Lukas)  Render diagnostics in local `@gui` views with `melty_window=True` so showing and clearing errors leaves the layout unchanged.

2026-12-12 (Lukas)  Across `@gui`, including styling, render errors where they occur and keep the program running. Keep rendering the rest of the view whenever possible. A bad style property leaves the surrounding style in effect for that property.

What Lukas asked for and decided for the Rust `@gui` runtime, and the Melty
principles restated for it. Compiled by Claude on 2026-11-13 from his Claude
Code and Codex chats (2026-10-09 to 2026-11-13), the bug tracker, and
[CONTRIBUTING.md](../CONTRIBUTING.md), [AGENTS.md](../AGENTS.md) and
[APPS.md](APPS.md). **Not yet reviewed by Lukas.**

How to read it:

- A date in brackets is the local day he said it. Text in quotes is his, with
  spelling corrected. A rule with no quote is my summary of an exchange.
- "Approved" means an assistant proposed it and he agreed.
- This file says what is wanted and why. How it is built, and what works today,
  is in [GUI_PROTOTYPE.md](GUI_PROTOTYPE.md), [NATIVE_EDITOR.md](NATIVE_EDITOR.md)
  and [FRAME_PACING.md](FRAME_PACING.md). Rules for writing a view are in
  [GUI_VIEW_GUIDE.md](GUI_VIEW_GUIDE.md).
- The conversations are listed at the end.
- **Keeping it current** (agreed 11-13): when Lukas decides something about
  `@gui` in chat, the agent in that chat adds a dated line here in the same
  turn.

## 1. What `@gui` is

- **A Rust implementation of `@render_func`, built beside it.** `@render_func`
  stays intact. `@gui` has its own native draw state, identity, size
  calculation and cache. The reason: "Core render is really slow, and there's
  no real opportunity to optimize it. It's death by a thousand little things."
  (10-09)
- **The idea of a view is unchanged**: "transform ordinary immediate mode draw
  instructions into a reusable view by wrapping them in a python function",
  with "a flexible forgiving interface externally to users of the view, and a
  simple local scope to the draw commands". (11-12)
- **The destination is a code editor that is all `@gui`.** Views are ported one
  at a time against a working editor. A native view inside the legacy tree and
  a legacy view called from a native body both exist for that; the goal is
  everything native. (11-10)
- **The interface need not match `@render_func`.** Where it differs the legacy
  view is rewritten; `@gui` does not grow compatibility for it: "I don't want
  to weigh @gui down with legacy bloat." `draw_text` was reimplemented
  (`draw_editor`) for that reason: "the relative coordinates of @gui are a big
  win, don't want to move backwards with abs_left and top." (11-10, 11-11)
- **New views are built beside the legacy ones**, which keep working. (11-11)
- **The interface is not final**: "The interface design for melty is still
  open." The worktree is path finding; no interface is committed. (11-10, 11-12)
- **Merged back on 11-13**: `rust-editor-pathfinding` into
  `melty-rust-prototype`, so `~/Desktop/meltygui` carries the runtime that
  new projects install.
- **All development has shifted to `@gui`; `@render_func` is deprecated**
  (2026-11-25): "Assume all future chats are referring to @gui unless
  otherwise specified." The legacy code still exists, but nothing new is built
  on it. `AGENTS.md` opens with this rule.

## 2. Performance

| Requirement | Said |
| --- | --- |
| 120 fps, 8.33 ms, for every interaction. Nothing blocks the render thread or the launch. | standing rule |
| Worst case, every view on screen redrawing: 500 views at 120 fps. "Goal is to have freedom to use @gui even for small views." | 11-10 |
| Thousands of views should be usable, such as a text editor where each word is an `@gui`. "The more we can shave off the more use cases we unlock." | 11-10 |
| The measure is overhead per view against the same drawing as raw calls, with all views visible (no culling) as the worst case. | 11-07 |
| Scrolling deeply nested content is cheap: cost follows what is visible and what changed, not the size of the tree. | 11-06 |
| `draw_any` routes with near zero overhead and draws large structures at a high frame rate. | 11-07, 11-12 |
| The editor holds its frame time at 10,000 lines and beyond: "More text didn't meaningfully degrade render performance... that needs to be core to the design." | 11-11 |
| A module view (`gui_module`) costs nothing over an `@gui` function. | 11-12 |
| Frame times are even. A slow one-off frame costs more than its milliseconds (section 13). | 11-12 |
| Calibration and persistence never slow the launch; the state file stays small. | 11-06, 11-07 |
| A framework change comes with benchmarks before and after: "we need before and after benchmarks to ensure there are no performance regressions." | 11-12 |

On 11-10 he judged the per-view cost good enough to start porting ("Meltygui
rust is finally fast enough"). Current numbers:
[GUI_REDRAW_FAST_PATHS.md](GUI_REDRAW_FAST_PATHS.md).

## 3. The public interface

| Decision | Said |
| --- | --- |
| `@os_window` is `@gui` plus an OS window: one decorator to remember, not two. | 10-09 |
| `input_value` is optional in a view's signature; returning `None` means unchanged. "That's an old friction point with meltygui." | 10-09 |
| `input_value` is to have no special meaning to the framework: "Other parameter names are fully general, and you can almost replace input_value with a custom name now." Worked down case by case; one counter under both names, to see what still differs: [examples/gui_value_name.py](../examples/gui_value_name.py). | 11-16 |
| State injection is to work for a view's value too, to cut the boilerplate of prototyping a view: "start with injected state during the prototyping phase, and then add pass our own state later on." | 11-16 |
| A returned `(True, value)` stands in for a write to the first parameter's state: "the return value being a standin for draw_state.first_arg = new_val. That's conceptually clean in my head." Writing it by hand stays: "draw_state.input_value_one = 3 should still work and be an alternative to return value." | 11-16 |
| Positional arguments bind to the parameters in order: "draw_thing(input_value_one, input_value_two) just work with the return value being the only difference in behavior." | 11-16 |
| Invalidation is not part of that work: no change to it "unless it can be done without a performance impact." | 11-16 |
| A returned edit writes the state only when no value was passed: "Return writes only when no value passed." A passed value's edit is the caller's (the model would otherwise be held and pickled with the session). | 11-16 |
| Next, not part of this: values a caller passes are no longer saved with the session ("3 sounds like a good idea regardless, we can handle that next though, keep this update targeted"), and, as a step of its own run against the apps, a view that was passed nothing is no longer tracked under `None`. | 11-16 |
| `draw_state` holds every parameter, passed or not: "Values are always held on draw_state including when the caller passes those values." It "should cover all passed argument, make the first value as non special as possible. First value is special only in that the return can write to it." Raised by context-menu actions that read the view they are on (section 9). This takes back the holding half of the 11-16 row above ("the model would otherwise be held and pickled"); the saving half waits: "Final persistence can be put on hold as well, will work on that later." | 11-17 |
| The state must not keep a passed value alive: the reference holding is a "big issue for tensor type objects". "Make draw_state.input_value do a getattr and pull the value from the stack. That way the value is scope to the stack and has a natural deference every frame." For a cached view, which is not on the stack between its runs, the read goes to the cache's record of the view, which is pruned as a window is: "draw_view(melty_window=True) draws a window and that window lives longer than the single frame. Not calling draw_view prunes the window. This issue has a similar feel to it." Approved: "go ahead with the readthrough rework." | 11-17 |
| Built to the two rows above on 2026-11-17 (by Claude; **Lukas has not reviewed it**; a first build of the same day copied the passed value into the state's slot and is gone). `draw_state.<name>` reads every parameter; a passed value is read through and never copied. `NativeState.value` is its slot (told by `RetainedGraph.lend` when the node is made, and by every run) and `borrowed` (lib.rs) finds it on the runtime's stack while the view's body runs (`Frame.value`), else in the graph node's `input` (retained.rs, through a weak pointer): what the caller last passed, or the view's edit until the caller has answered it. The state adds no reference, nothing is released on retire, and what is saved is as it was. An immediate view's passed value reads while its body runs and raises `AttributeError` otherwise. Passed keyword arguments are still copied to their slots and saved, as before. Measured against the same tree without any of this (8 alternating runs each, headless, median and range): an immediate call passed an int 1031 (1008 to 1050) to 1032 (1017 to 1079) ns, passed an object 1022 to 1026 ns; a retained child that reruns 3660 (3587 to 3785) to 3739 (3656 to 3880) ns; declaring an unchanged child 1230 to 1221 ns. A body that reads its passed value: 1438 ns a call. (A first read-through build lent the value to the state around the body, two more state borrows a run, and cost an immediate call about 50 ns; the stack carries it now.) Which objects stay alive is the same as before the change in every case probed (a retired view, a value replaced, an immediate view no longer called). Open: a passed keyword argument is kept alive by the state of a view that is gone (as before; the persistence work); a view scrolled out of view keeps the value of its last run in the graph and hands it back to its caller (`d10832fa4c06`, found on the way, not caused by this). Reviewed by a second agent with no part in the work, as asked ("Have another fresh fable 5.2 subagnet review your work after completion"): no leak, crash or change to what is saved; four findings, all taken up. A view declared but not yet run (scrolled out of view) now reads its passed value; a source edit that moves the value to another parameter is followed (`reconfigure`); the error of an immediate view at rest names the attribute; the missing tests are written. Decided while building, his to overrule: a cached view that is gone reads its own value again (it raised in the first read-through build; before all of this it read its own), and a write while a value is passed is kept underneath and shows once the caller passes nothing, the read giving the caller's meanwhile. After those fixes, against a baseline that predates some of the other sizing edits to the same crate (so indicative only): immediate call 1029 to 1011 ns, retained rerun 3686 to 3708 ns, an unchanged child 1224 to 1223 ns, creating a child 14826 (13462 to 17130) to 14981 (13625 to 15724) ns, which now includes one call that ties the state to its node. Tests: [test_gui_value.py](../tests/test_gui_value.py). | 2026-11-17 |
| Built to the 11-16 rows on 2026-11-16 (by Claude; **Lukas has not reviewed it**). The first parameter is the value under any name; a value passed by name is the same value as one passed by position (tracked by the cache alike); a first parameter the framework fills (`FILLED`, gui_prototype.py) is not a value. Nothing passed is `ABSENT` (`inspect.Parameter.empty`), not None, and the value then resolves in the loop every parameter resolves in (`invoke`, lib.rs): state, decorator default, injected `DictConversion`, signature default, None. A view that owns its value has no held edit and nothing to settle, and runs once more after its edit to show it (`_propagate`). Decided while building, his to overrule: a value without a default is None when nothing is passed (it raised for any name but `input_value`); a view without a value parameter still drops a value passed by position, as before. Measured against the commit before (alternating runs, headless): declaring an unchanged child 1644 to 1276 ns (2000 children; the gain is a scan of the children that a parent's commit no longer makes when they are the same), immediate tree 627 to 609 us, retained full redraw 999 to 1003 us (341 views), an unchanged frame the same; a `str` value passed by name now costs what one passed by position does (1680 to 2045 ns), since both are tracked as paths. How to use it: [guide, sections 2 and 5](GUI_VIEW_GUIDE.md#2-the-contract-of-a-view); tests: [test_gui_value.py](../tests/test_gui_value.py). | 2026-11-16 |
| A value that is passed nothing and has no default is built by its type, not None: "The framework passed none for required val which is not ideal. I'd like to use the default constructor for the type instead." It is built once and then held: "the constructor only needs to run" once. This overrules "a value without a default is None when nothing is passed" in the row above. | 11-17 |
| That holds for every parameter, not only the value: "Lets do every parameter. That fits cleanly into the framework." A parameter without a type is None: "None for parameters without types sounds correct, do that." | 11-17 |
| "A constructor that needs arguments should call draw_function on the constructor", an `@gui` function: "draw_function exists as a render function already, we need an @gui version. Its a pretty simple idea, and should be really clean to implement with @gui. you call draw_any with a dict of the parameters of the function, then draw_button with a button that executes the function. I'd like draw_function to be a public reusable function at meltygui.rust.draw_function". | 11-17 |
| Built to the three rows above on 2026-11-17 (by Claude; **Lukas has not reviewed it**). A parameter without a default takes its annotation as the factory an injected `DictConversion` already used (`compile_plan`, gui_prototype.py), so it is built once per view and resolves where that did: after the state and the decorator default. `meltygui.rust.draw_function` ([function_view.py](../meltygui/view/common/function_view.py)) is `draw_any` of a dict of the function's parameters, which the view keeps as its state, and `draw_button`. A view with a parameter whose type needs arguments shows it in its own place until the button has built one, which is then the view's state (`asking`). Decided while building, his to overrule: `object`, `Any`, a union, an abstract class and a protocol build nothing and are None, like no type; a name the framework fills is not built; a held value that is no instance of the annotation any more (the annotation was edited, or the session saved an object it cannot pickle as None) is built again, so a plain class is built, or asked for, again at each launch; whether a type needs arguments is read from its signature (`np.ndarray` does, and is asked for), a C type that shows none is taken to need nothing, and a type that then raises when called with nothing fails the call with a `TypeError` naming the view and the parameter; the call of a view that is still asking returns `(False, None)`; `draw_function` calls in its own run (no thread), returns `(True, function)` in the run of a call that returned, keeps what it returned as its `result` state and shows an exception under the button; it is not registered with `draw_any` for functions. Measured against the tree before (8 alternating runs each, headless, median and range): an immediate call passed an int 1048 (1014 to 1122) to 1026 (1008 to 1087) ns, passed nothing 1073 to 1071 ns, with an injected `DictConversion` 1071 to 1069 ns, a typed parameter that is now built 1073 to 1071 ns; a retained frame of 2000 children, best frame per child, unchanged 2278 (2202 to 2821) to 2252 (2186 to 2478) ns, all rerunning 3806 to 3732 ns. Run on a reserved desktop (native Wayland, OpenGL): [examples/gui_function.py](../examples/gui_function.py) drew both forms, called the function, built the object, and after a relaunch had the counter's edit and asked for the object again. How to use it: [guide, sections 5 and 12](GUI_VIEW_GUIDE.md#5-state); tests: [test_gui_value.py](../tests/test_gui_value.py), [test_function_view.py](../tests/test_function_view.py). | 2026-11-17 |
| Callers and definitions can both make up arguments: "I really love having flexibility on both the function caller side and on the function def side to make up new arguments without breaking the interface points." No list of known framework fields; every field is equally fast. | 10-09 |
| `left` and `top` are the one way to place a view, relative to the parent's content. `window_pos` is gone. | 11-07 |
| `name=` tells repeated calls apart (section 5). | 11-06 |
| Whether a view is cached is not the caller's concern (section 8). | 11-07 |
| Short imports: `meltygui.gui`, `meltygui.os_window`, `meltygui.imgui`. "imports clunky, @ tags clunky." | 10-09, 11-05 |
| Every `@render_func` is exported on `meltygui` automatically; no list to maintain. | 11-05 |
| The new draw functions live in `meltygui.rust` (`draw_any`, `is_default_for`, the value views). | 11-07, 11-12 |
| `@gui` stays small. A feature that can be its own decorator is one: `@is_default_for` is not a `@gui` argument. "I want to avoid overloading @gui with functionality." | 11-07 |
| View functions are Python. Rust is the machinery under them. | 11-07 |
| "The vast majority of @gui views should be public": named `draw_<thing>`, published by a row in `EXPORTS` of `meltygui/rust.py`, used as `meltygui.rust.draw_thing`. An app keeps its root, its model and what only it needs. | 11-13 |
| Code is not terse: readable steps over clever one-liners (the gallery's `flipped ^= ...` input loop was "hideous"). Floats are written `0.0`, not `0.` or `.5`. No trailing commas. | 11-13 |
| The input event API will change: "flexible, intuitive and easy to remember", close to `event.is_hovered()`, `event.left_mouse_up()`. | 11-13 |
| Built to that row on 2026-11-13 (by Claude; **Lukas has not reviewed it**): a view takes one `event` parameter and asks it (`event.left_mouse_down()`, `event.left_mouse_clicked()`, `event.left_mouse_drag()`, `event.is_hovered()`, `event.keys()`, `event.text()`, `event.is_focused()`; the same for `right_` and `middle_`). Asking is subscribing: there is no list of events, a view runs for what its body has asked about, and asking about the left button is what takes the left drag from the window. `listen=` keeps one value, `()`, for a view that only paints. `view_events` as input and `cache.imgui_input.reach` are gone (`event.reach`). Vocabulary: [event.py](../meltygui/core/input/event.py); how to use it: [guide, section 6](GUI_VIEW_GUIDE.md#6-input). | 2026-11-13 |
| A view's file imports through the package, never a neighbour by its bare file name, so the view can be imported from anywhere. The first guide test produced views that could not: "import issue is concerning". | 11-13 |
| A hosted app's imports are managed for it: a package the host lacks is found in the `.venv` of the app's project (`gui_module.adopt`). "Should be able to auto manage imports." | 11-16 |
| `gui_module` must run a complex legacy app, the code editor, unmodified and with the bridge off: "That wrapper should be powerful enough to run the codeeditor unmodified. Code editor runs on its own, so it should be able to run inside the @gui wrapper. That's what I mean by a stress test of the module wrapper." `MELTY_RUST` stays off by default: defaulting it on was tried and taken back the same day, since under the bridge a right drag in the Rust tile view resizes the OS window instead of the tiles. ImGui state leaking between the hosted app and the host waits: "just want to get it rendering". | 11-16 |
| The Desktop's detected entry points are the wrapper's test set: "try embedding more entry point detected tasks into tiles like how we did for code editor ... Goal is to get them running well in the module wrapper with no changes to the apps themselves." | 11-16 |
| Each instance of a hosted module has a scope of its own for injected state: "I'd like the wrapper to create a local scope for each instance, mirroring how draw_state is unique for each instance. This should feel clean and natural within the framework." A legacy root's identity is under its hosting view's (`unique_name`), so its draw states and injected state objects are per instance. | 11-16 |
| A floating window is `melty_window=True`; a temporary one is `popup=` (section 9). | 11-11, 11-12 |
| A view given no width or height fills its parent: "Lets set the defaults to be None for width and height, default to filling the parent for views that don't specify." Superseded the same day in its spelling by the next row (the default is FILL, None is wrap). | 11-16 |
| Fill and wrap are spelled the same on both axes: nothing passed is fill, `None` is wrap ("I like passing none for its simplicity and compatibility, no imports needed"), a number is pixels. The fill override is "any negative number. Best practice for a fill override with be draw_view(width=-1, height=-1)", with public constants `meltygui.FILL = -1` and "for completeness" `meltygui.WRAP = None`: "the constants need not be used, but can be if so desired." Built by Claude, **Lukas has not reviewed it**: a wrapped width is measured like a wrapped height and is at most the room a fill would have; its body is told that room as `width`; a filling view inside a wrapping parent wraps; a window or popup that fills is 300 by 100 (`UNSIZED`). | 11-16 |
| The fill override is a very large number, not a negative one: a view whose computed size shrinks below zero must not jump to filling its parent ("That's not good"). "replace FILL=-1 with any large number. width=1e8 means fill the parent"; that a view which really is very large then fills instead is "a reasonable tradeoff for having an easy to type no import necessary interface." Built by Claude, **Lukas has not reviewed it**: `meltygui.FILL = 1e8`, any number from 1e6 up fills (`FILL_FROM`), a negative size is floored as before, and a width between 8192 and 1e6 still raises. | 11-17 |
| A body's `width` and `height` are always numbers, the space it has to draw in ("the view implementation not having to know or think about what the parent wants in terms of auto sizing. Just use width directly"), and a `canvas` parameter "holds the actually passed width/height parameter values". A height that is naturally unbounded is given as a large value: "it encourages the view to behave in a way that is natural for scrolling elements without making the view think about scrolling enabled or disabled state." Built by Claude, **Lukas has not reviewed it**: on a wrapping axis the number is the parent's room, 8192 (`UNBOUNDED`) where nothing bounds a height; `canvas` is read only; `draw_editor(height=None)` is as high as its text up to that room; content taller than 8192 is cut at `max_height` instead of raising. | 11-17 |
| A window's size follows what the call passes, "for width and height independently": nothing passed, "window is re sizable"; a number, "I would expect fixed height, variable width" (it used to snap back to the number while still letting a drag resize it); `None`, "I would expect resize not to work, instead window always fits its contents"; `1e8`, the window fills "the remainder of the display ... Bottom of window becomes fixed to the edge of the display", which "involves the collision system, I'd rather not handle it yet. Just keep in mind." He wants the same for OS windows ("os windows too actually"). Built by Claude for Melty windows, **Lukas has not reviewed it**: only a size on the call pins (a decorator size stays the starting size, as the existing windows and tests use it); a wrapping window is laid out in its parent's size. A fixed or wrapping axis takes part in collision like a span at its minimum: "the fixed heights and widths should not block the collision system from doing its thing. Min height and min width still allow the resize to push the edges of the window around ... This should work the exact same way" (a first version ignored the drag on such an axis; now it moves the opposite edge). **Not built**: the fill case, and OS windows, where `width=` / `height=` on `@os_window` are the starting size by the 11-13 row above ("static width and height is wrong"). | 11-17 |
| A size passed on the call wins over what the view's state holds: an existing window that was moved while its height was a number, then declared with `height=None`, did not grow past the old number until it was renamed ("this is a passed value not overriding the held state problem"). Built by Claude, **Lukas has not reviewed it**: on a wrapping axis nothing held pins the view, in its state or in the `width` / `height` its body is given (`RetainedGui.gui`, where `caller` is built). | 11-17 |
| A root window is given a smallest size (`min_width`, `min_height`), not a static one: "static width and height is wrong." | 11-13 |
| `@os_window` is written with no arguments. The title is the function's name: "Function name is fine and preferable in most cases." "Fix width and height is rarely wanted for a root window." `name=`, `app_id=` and `width=` / `height=` are mentioned as options, never in the recommended form (every example used to pass them, so models wrote them into every app). | 12-10 |
| View sizing is "more robust and resistant to crashes": a width of zero or less, or a negative height, computed by a caller does not raise (task-runner's `status` crashed the app in a narrow window). Built by Claude, **Lukas has not reviewed how**: the view is drawn 1 px wide or with no height (`_fit_size`); non-finite sizes and widths over 8192 still raise. | 11-13 |
| A window has an absolute minimum size of 1 by 1 px, "so that this can't happen": `examples/gui_todo.py` raised `size must be finite and nonnegative` once the compositor made its window lower than the title bar (and again at every launch, from the saved size). The root's size is floored where it is handed out (`surface_frame.py` `Melty.root_fill`, `gui_window_prototype.py` `draw`, `gui_native_collision.py` `commit`), a Melty window's in its solver cell (`GuiGeometry.window`). A declared `min_width` / `min_height` above 1 still applies. | 11-15 |
| The title bar's height is never in app code. "I don't like sprinkling strip everywhere": a title bar wrapper "that leaves the inner view clean". The host puts the root's space under the bar (`title_bar` in `gui_window_prototype.py`): `top=0` is below it, `height` is what is left. | 11-13 |
| A `@gui` window has a title bar of its own, off the `@render_func` pass: "create a @gui title bar that's light weight and tidy. Titlebar doesn't actually need to use @gui, make it as light weight as possible, pure imgui is fine. Try to keep the code clean, and maintain both wayland and glfw window support. Draw buttons directly to draw list with rects." It is one call a frame (`draw` in [gui_titlebar.py](../meltygui/core/windowing/gui_titlebar.py)): the buttons are rects and glyphs on the window's draw list, hit with pointer maths, and the fps readout is on the same list, so a `@gui` window has no overlay render pass for it. The platform side (decoration and geometry sync, the desktop's button layout, WM move and resize) is `titlebar.py`'s, called as it is; `@render_func` windows keep the old bar. | 12-10 |
| "I want all @gui functions to automatically be visible as part of the external interface", and "meltygui.view should be visible". A module-level `@gui` function named `draw_<thing>` is published as `meltygui.rust.draw_thing` with no hand-written row; `meltygui.view.<module>` loads on request. The IDE completes from generated stubs (`.pyi`): "it doesn't need to run all the time", one file at the repository root, `stubs.py`, regenerates them and the `VIEWS` table of `meltygui/rust.py`. | 11-16 |
| "I would like @gui functions to have better parameter hints in intellj and other IDEs (only testing intellj)", and "I'd like it to include the framework parameters as well". Built by Claude, **Lukas has not reviewed it, and it was not looked at in IntelliJ**: `stubs.py` writes each published view into `meltygui/rust.pyi` as a `def` with its own parameters and then the 20 names a call carries for the framework (`FRAMEWORK` in `stubs.py`: `FILLED` of gui_prototype.py without the 7 a body is injected with and the 2 a call rejects), with the view's docstring. Decided while building, his to overrule: a parameter after the view's first framework name is shown by name only; the return type is a plain `tuple` (`return_extras=True` returns three); Go to Declaration from `meltygui.rust.draw_x` now lands on the stub, not the view's source; a `@gui` function that is not published (an app's own, or a view imported from its module) has the hints it had before. | 11-18 |
| The parameter popup keeps the types: "You can put the types back, more info the better". Its one wrapped line "sucks", and IntelliJ has no setting for it, so the layout is a plugin's: "Lets make a intellj plugin instead. We have one in meltymeta, could add features to that." Built by Claude in `~/Desktop/melty-meta/intellij-plugin` (`hints/CallHints.java`, Melty File Tints 1.3.0; its README has the rules): a long Python signature is shown as the positional parameters in wrapped rows, then the by-name ones (for a view, `FRAMEWORK`) in four columns, types dimmed, the one being typed bold. It reads only the signature, so it knows nothing of meltygui. Seen in an isolated IntelliJ 2023.2 on a copy of `rust.pyi`; **Lukas has not reviewed it**. | 11-18 |

## 4. How every view behaves

- **Like an immediate mode widget.** A view shows what its caller passes,
  whether it is cached, drawn directly or deferred, in an OS window or a Melty
  window. It may hold an edit for smooth rendering but returns to the caller's
  value "within a few frames". "It's a much clearer mental model when you can
  trust the view to behave like an immediate mode widget." (11-11)
- **Returned values keep Python call semantics.** `(changed, value)` reaches
  the caller at the call site; an accurate `changed` is what invalidates.
  (10-09, CONTRIBUTING)
- **A passed value wins.** A named value is state held by the view; when the
  caller passes it, the passed value overrides the state on every frame it is
  passed. (11-12)
- **One ImGui context.** A context per cached view was removed: "renderfunc
  never had that... it was added without my knowledge." (11-07)
- **ImGui widgets are supported, and the framework's own views do not use
  them.** "The guideline is to support imgui widgets, but not use them in the
  framework's @gui views." `meltygui.imgui` calls are allowed anywhere; for a
  pure `@gui` view he prefers the input events (`listen=` when he said it,
  the `event` parameter since 2026-11-13). (10-09, 11-12, 11-13)
- **A dropdown in a framework view is a `popup=` view**, not an ImGui combo:
  "Use the @gui popup system that's integrated." That a combo's list does not
  work in a cached view is a bug that will be fixed (`c3582148b768`); the
  wider failure of windows ImGui owns (child windows, popups, tooltips) is
  filed with low priority (`fb94b9e2eed2`). (11-13)
- **Sharp pixels.** Layout stays fractional and positions snap when drawn: no
  fuzzy text, no title that jiggles as a window moves. (10-09)
- **Sub pixel text hinting**, as the Python renderer has, for ImGui text and
  the editor. Asked for on 11-12; the assistant reported it done that day
  (`Toggles.Fonts.subpixel`).
- **Text on the subpixels at every size.** "I shouldn't see the font subpixel
  alignment shift when I adjust the font size. It needs to always align with
  the sub pixels. Even when font is a whole number it still doesn't look
  right." (12-10) Built by Claude the same day in the binding's hint pass
  (`meltygui-imgui/meltygui_imgui/font_bake.h`, `hint_font`): every stem on
  whole subpixels at every size, and room in the atlas for every hinted glyph.
- **A new font size bakes after a pause.** "font change takes a lonnng time
  when I interactively scrub through fonts. The realtime display works fine,
  high fps, but it takes a long time to chug through the font atlas imports.
  It should really wait for a break in the input changes to load the font
  atlas, or something like that." (12-10) Built by Claude the same day
  (`meltygui/core/styling/fonts.py`, `FontManager.BAKE_AFTER` and `dispatch`):
  a frame with a new size after a quiet spell bakes at once; frames of new
  sizes that follow within 0.3 s stand in until none was new for 0.3 s.
  Before each bake every view runs once and asks for its fonts anew, and the
  bake keeps what that frame asked for, so a scrub leaves no size it passed in
  the atlas. A scrub had baked every size it passed, which filled the atlas
  past its 3x rungs; text from a lower rung now draws grey instead of smeared
  stripes.
- **No text brightness clamp.** `@gui` officially supports very bright text:
  "No text clamp, new @gui to officially support very bright text." The
  `@render_func` renderer caps glyph pixels at `Toggles.HDR.text_max_stops`
  (`melty_clamp_text`); the Rust raster has no such cap and is not to get
  one. (2026-11-18)

## 5. Identity

- **Never from the input.** "It should not rely on any information about the
  rendered input_value": not its type, contents, address or hash. (11-06)
- **Parent, renderer, then a discriminator**: `key=`, else a nonempty `name=`,
  else the occurrence among unnamed calls to that renderer in the parent's run.
  Named and keyed calls do not consume occurrences. (11-06)
- **Why the name**: "It has a natural harmony with the way most views are laid
  out. If you have two draw_ints chances are you need to name them to tell them
  apart." Occurrence is the fallback only, because under a condition "I don't
  want failure to call a function to shift the IDs of later calls." (11-06)
- **Two calls to one view in one body must work.** (11-06)
- **128 bit ids, no collision detection.** (11-06)
- **Rejected**: finding the call site from the caller's frame or source line.
  Not fast enough. (11-06)

## 6. State and persistence

- **One state object per view, with a small fixed core.** The rest is the
  view's declared parameters and injected `DictConversion` objects. The old
  `DrawState` grew organically; this one does not. (11-06)
- **Persistence is the original `draw_state` design**: "take the object and
  persist it to disk, explicitly excluding parameters." No snapshots, no second
  store. (11-06) For the app's own state he decided otherwise on 2026-11-14:
  a pickle per `@save` class, below.
- **Pruned at launch, never in a session.** What was not rendered when the app
  closed is not kept: "Anything not rendered is naturally pruned, keeping the
  app state file small and launch time fast." A view hidden and shown again in
  one session keeps its state: "Draw_states and state objects should only be
  pruned when the app is closed and then opened." (11-06) Confirmed on 11-13
  as working as designed, also where it keeps a state for every row a long
  list ever showed (`9bc55a3503c3`): not an issue "until it becomes a
  bottleneck in real world use".
- **Geometry is ordinary state.** "There should be no copying of data around,
  and there should be no functions like move window. Width, height and position
  should be no different than any other function parameter." (11-06)
- **Precedence**: caller argument, then authored or `initial` state, then the
  decorator default, then the signature default. (11-06, approved)
- **His test case**: a Melty window's size and position survive hide and show,
  and an app restart. (11-06)
- **An app's own state is a `@save` class**, the annotation of GUI Gym
  (`gui-gym/persistence.py`): it "feels cleaner than dictconversion. I'd like
  to adopt it for meltygui and make it the standard for app persistence."
  The class is the state and its attributes are the fields. The guide had
  `persisted(...)` and an injected `DictConversion` side by side, and an app
  used the first where the second would have done ("I see the gap now").
  (2026-11-14)
- **A pickle per `@save` class, beside the module that defines it.** "I want
  a pickle per store. That's better adherence to the locality rule."
  ([APPS.md](APPS.md#designing-a-feature): each thing lives next to what it
  belongs to.) This is the exception to "no second store" above: the views'
  state stays in the session, the app's own state is not in it. The first
  build of the same day put the class into the session; that is gone.
  (2026-11-14)
- **`@save(to_code=True)` writes the class back into its source through the
  Rust parser**: GUI Gym "has functionality to write back to a save file or
  write back to python source. This component should be modified to use the
  rust based syntax parsing instead of the python. We should already have
  rust parsing that we can reuse." (2026-11-14)
- **`@save` is what the framework is built around, and every agent is to know it**
  (2026-12-09). "I designed that little api and the entire framework orbits around it. It's
  meant to feel like python and lisp had a gui baby. Let's update the project documentation,
  this and what it represents should be immediately known by all agents." It is in AGENTS.md
  (CLAUDE.md).
- Built to those three rows on 2026-11-14 (by Claude; **Lukas has not
  reviewed it**): `meltygui.save`
  ([app_save.py](../meltygui/core/runtime/app_save.py)).
  - The file is `<Class>.pkl` beside the module (`Tiles.pkl` next to
    `main.py`); `@save('name.pkl')` names it. Plain `pickle` of
    {field: value}, written whole or not at all at exit and at
    `meltygui.checkpoint()`, and only when its bytes changed.
  - It is read where the class is decorated, as in GUI Gym. Measured on a
    copy of tile-view (2026-11-14, 25 fresh processes): 0.66 ms in the
    decorator, of which 0.62 ms is the first `import pickle` of the process
    and 0.03 ms the read and unpickle of its 200 byte file; 0.02 ms when
    there is no file yet. To the first frame, 15 launches each in turn:
    272 ms with `@save`, 271 ms with a plain class, a difference inside the
    spread of either (257 to 294 ms).
  - To code, `Source.tree` finds the class and the assignment and an
    assignment to it splices the literal (`native/source/src/tree.rs`,
    nothing added to it); `compile` judges the result before the file is
    replaced.
  - Decided while building, his to overrule: a pickle that does not load is
    moved aside and the app starts from its defaults (the session's rule;
    GUI Gym raises); no `flush` / `flush_async` (nothing in meltygui saves in
    the middle of a run; `checkpoint()` saves everything now);
    `persisted(...)` and injected `DictConversion` view state keep working
    and are no longer taught for app state.
  - Open: whether an app's `*.pkl` belongs in its `.gitignore` (GUI Gym's
    does; tile-view's and the Hub templates' do not list it); where the
    pickle goes when the module's folder cannot be written (an iOS bundle).
- **Code written back is wrapped and indented**: of tile-view's tree saved
  with `to_code`, "The tree line gets long very quickly, I'd like the code
  to do a better job with indentation ... generally for code formatting not
  just this particular case." (2026-11-15) Built the same day: `wrap`
  (`model/tree_model.py`) lays out every list, tuple, dict and set that
  `Tree.put` or `@save(to_code=True)` writes. Inside `WIDTH` (120) it stays
  on its line; else its items go one `TAB` deeper, short ones sharing lines,
  one that holds lists or dicts of its own on lines of its own.
  - **Changed 2026-11-25**, to a layout he wrote out as "easier to read
    indentation": in a value that does not fit its line, only numbers and
    texts share a line; a tuple, an Enum member, an object and a dict each
    have a line of their own; a dict under a key is opened a key a line even
    when it would fit. Decided while building, his to overrule: every last
    item keeps its comma (his sample had it on the outer dict only); a dict
    that is an item of a list (a tree's cell, `{'id': 1}`) stays on its line
    while it fits and holds no list or dict.
  - **A write keeps the layout** (2026-11-25): "lets just preserve the
    layout. Use my formatting for when new code is generated and needs a
    default layout." Built the same day (`places` in `app_save.py`): only
    the smallest places that changed are spliced, so line breaks, comments
    and the quotes of a text stay. Decided while building, his to overrule:
    a list or dict whose items changed is written anew on its line while it
    fits there; once it does not, the whole field gets the default layout
    (its comments go); a line a longer value pushes past `WIDTH` is left.
  - How to use it: [guide, section 5](GUI_VIEW_GUIDE.md#5-state).
- **A `to_code` field that holds an expression is still saved; the save
  swaps the type in the code.** Of a dict holding `SomeEnum.OTHER_STATE`,
  which `draw_any` edits as an int and whose whole dict was then left
  unsaved: "the way to handle this would be for the save handler to swap
  types in the code. to_code is supposed to be dangerous, failing to
  serialize is worse because we lose all the other app state." (2026-11-25)
  Built the same day (`started`, `kept` in
  [app_save.py](../meltygui/core/runtime/app_save.py)): at the write the
  file's text of the field is evaluated where the class stands; when it
  still gives the start value the field is written. Decided while building,
  his to overrule: an expression whose own value did not change stays in
  the code (only a changed one becomes its literal, said on stderr); a
  file edited while the app ran is still left as it is.
- **"To code needs to support Enum."** (2026-11-25) A member is a `to_code`
  value, written by name: `Mode.FAST` (`spelled`). Decided while building,
  his to overrule: before a field is written its literal is evaluated where
  the class stands, and a member the file has no name for (`modes.Mode`,
  a combined `Flag`) leaves the field as it is, said on stderr, rather than
  writing a file that fails at the next launch.
- **`to_code` handles dataclass objects**: "the values should be written
  back to the constructor inline." (2026-11-25) Built the same day
  (`inline` in `app_save.py`): each argument is written where the call has
  it, by place or by name as it stands; a field the call left to its
  default is added by name once it changed. Decided while building, his to
  overrule: an object the file has no call for (appended to a list, built
  with `*args`) is written whole with every constructor field by name; a
  field with `init=False` is not saved; a long call is not wrapped over
  lines.
- **An enum has a default view: `draw_enum`, in `common`.** "Can you build
  me the quintessential draw_enum @gui ... `@is_default_for(Enum)` ... `for
  state in SomeEnum: imgui.same_line()` ... Put it in common" (2026-11-25).
  Built the same day ([enum_view.py](../meltygui/view/common/enum_view.py)):
  the members side by side in one box, the current one lit, a press picks.
  Decided while building, his to overrule: `IntEnum`, `StrEnum` and
  `IntFlag` are registered too, since their members are ints and strs first
  and were drawn, and edited into, plain numbers and texts (the dict of the
  bullet above); a `Flag` is a set, each member in it lit and flipped by a
  press; members that do not fit the width are a `draw_dropdown` (the legacy
  view switched at more than four members); labels are the names made
  readable, `FAST_MODE` as 'Fast mode' (as the legacy view did; `label`).

## 7. Geometry and scrolling

- **Positions are relative; absolute ones are queries.** "The position
  attributes on draw_state should be relative not absolute. The absolute
  position of a view should be recomputable as needed without drawing the view
  graph... mid frame relative to different parents." (11-06)
- **`left=5` means 5 from the parent's content origin** on that axis. An axis
  that is not given follows the flow. (11-07)
- **`left=None` / `top=None` on the call follow the flow**, over a position
  the view holds. Lukas expected `left=0, top=0` to be the flow position and
  positions to be relative to it; shown what that would break he kept the
  coordinates: "Got it don't want that. Lets instead go with left=None,
  top=None to mean view positioned with the flow, keep the current view
  coordinate system relative to parent." (11-17, built by Claude, not reviewed
  by him: not passing an axis still leaves the held position standing; a view
  that stops being a window also loses its layout frame.)
- **A move does not run a body**: the cached output is placed again. (11-07,
  approved)
- **Scroll containers use the cache.** Scrolling was "one of the slowest parts"
  of `@render_func`; here it changes composition and visibility only. (11-06)
- Relative coordinates and container scrolling were prototyped first as "the
  biggest risks for the project". (11-06)

## 8. Caching and invalidation

- **The user never chooses.** "My only requirement on the cache vs not cache
  is that the user doesn't have to think about it." No API for it. (11-07)
- **Chosen from cost.** Compare what a view costs to draw with what it costs
  to cache and take the lower. A cheap view never pays for a texture; a view
  whose single shader is heavy (ray marching) ends up cached. (11-07)
- **Calibrated per machine at runtime**, since RAM and GPUs differ: now and
  then, in the background, never at launch. Kept apart from the rest of the
  code: "build it in a way where it just works, can use the computed constants
  in the framework without having to think about all the environmental details
  and state." (11-07)
- **One switch**: `Toggles.Rust.auto_cache`. (11-07)
- **No hashing.** A view is dirty because it returned `changed=True` or because
  `cache.invalidate(thing)` named an object, path, draw state or id tied to it.
  "As a rule melty does not hash values to invalidate." (10-09)
- **Any view redraws without its parents.** In the old cache "you can't draw
  the parent without also drawing the grandparent"; here an invalidated view
  runs alone. (10-09)
- **Windows and the cache are one system**, by draw list replay. A window
  declared under a condition goes away because its declaring parent runs
  again, not because the window's own call is replayed (the old leak). (10-09)
- **A cached view runs again by itself while its widgets need it.**
  ([guide, rule 2](GUI_VIEW_GUIDE.md))

## 9. Windows, gestures, focus and popups

- **The collision and column system works in full under `@gui`**, "mainly
  for my sanity, not having it breaks muscle memory." It "has
  historically been one of the most brittle parts of melty", so it was built
  early. Collisions are solved once: the root window was a defect while both
  Python and Rust adjusted it. Rules:
  [WINDOW_COLLISION_COLUMNS.md](WINDOW_COLLISION_COLUMNS.md). (10-09)
- **Default gestures on every Melty and OS window**: left drag moves, right
  drag resizes. (11-12)
- **The OS window's left-drag move has no distance threshold**: the first
  pointer motion of a press the window owns moves it, however slow or short;
  a press that never moves stays a click. View drags keep the input handler's
  2 px. Lever: `_MOVE_THRESHOLD` in
  [titlebar.py](../meltygui/core/windowing/titlebar.py). (2026-11-24)
- **A view overrides the left drag only for a gesture of its own, over that
  part only.** Text selection replaces moving the window over the text; the
  empty space below the last line still moves it. A container does not take
  the pointer over its whole box to catch presses on a few rows: this was "the
  biggest miss" in the first `draw_any`. (11-12)
- **Nothing overrides the right drag.** "Right click drag should be robust and
  always work to resize windows/columns/etc." (11-11)
- **A right drag resizes by the corner nearest the press** (2026-11-25), the
  rule of Lukas's Hyprland compositor, which he wants as "the universal behavior". Each
  axis is decided on its own at the press: within the band of the cell's left
  / top edge the drag moves that edge, anywhere else the right / bottom one.
  The band is `min(400 px, 30% of the cell's span)`. An axis with no row or
  column under the pointer uses its Melty window, else the OS window, as the
  cell. Double-right still takes top/left from anywhere. Levers: `BAND` and
  `BAND_SHARE` in
  [gui_layout_prototype.py](../meltygui/core/rendering/gui_layout_prototype.py).
  Built the same day for `@gui` and for the host's OS-window resize where no
  `@gui` layout or Melty window is under the pointer (`_corner`, titlebar.py;
  `@render_func` apps share that path). `@render_func`'s own columns, rows and
  Melty windows keep bottom/right from anywhere.
  Rule: [WINDOW_COLLISION_COLUMNS.md](WINDOW_COLLISION_COLUMNS.md#gestures).
- **A right click acts on release**, because a right press may be the start of
  a resize. (11-13)
- **Window movement stays locked to the pointer**, without a frame of lag.
  (10-09, 11-12)
- **Temporary popups are first class.** "A way to do temporary
  melty_window=True melty windows in a clean way without lots of boilerplate
  state management", with a focus system "that interacts with the text focus
  naturally and feels like a first class component of melty". The result is
  `popup=<open event>` and `cache.focus`; no view keeps an open flag.
  (11-12, approved)
- **Child windows and popups are movable and resizable by default**
  (2026-12-10): "update the meltygui guidance to make re sizable and movable
  child windows and popups the default". Their start is `initial=`; a passed
  `left` / `top` / `width` / `height` pins them and is the exception. Written
  into the guidance (CLAUDE.md, GUI_VIEW_GUIDE.md sections 3 and 7). Not
  built: the framework still declares a popup fixed unless the call passes
  `movable=True, resizable=True`, and the existing popups still pin their
  place and size; the Ctrl+B peek (`peek`, editor_view.py) is the one that
  follows it.
- **Context menus are an interface point of their own**, not part of `@gui`:
  "Render func biggest problem was that we overloaded it with too much
  functionality." Adding one is to be natural, with no "performance impact or
  code complexity impact on views that don't have one". Proposed spelling,
  not settled: `@context_menu({"Label": callable})` above `@gui`. Nested
  views are covered, which `@render_func` lacked: a right click shows the
  inner view's options, a separator, then the outer view's. The design is
  being brainstormed; nothing is built. (11-17)
  - The direction "seems reasonable": the decorator only registers the items
    for the view function, a right click walks from the hit view up its
    parents, and the menu is an `@gui` popup view. (11-17)
  - The menu view, `draw_context_menu`, owns the injection of an action's
    arguments: "it would be reasonable for the draw_context_menu @gui
    function to own the argument injection. For menu lambdas with no
    arguments, just call them. Argument names are auto matched to the local
    scope in the view function." So `def delete_item(my_input, draw_state)`
    is given the clicked view's `my_input` and `draw_state`. (11-17)
  - An action reaching the view around it
    (`draw_state.parent.input_value.pop(my_input)`) needs two things. The
    state reading a value its caller passed: decided and built on 11-17
    (section 3). `draw_state.parent`, which `@gui` does not have (the parent
    is in the cache by node, `graph.parent`): "Lets do the parent addition on
    its own later." (11-17)
  - Built on his word "That sounds fine. Lets implement it", to the defaults
    put to him: the options are a dict; of a menu and a view that uses the
    right click itself the nearer takes it; the walk goes to the root; no
    Inspect row; after a pick the option's view and its parents run again; of
    immediate views only a window's root has a menu. And his one change: "find
    a way to attach the popup to the correct node in the graph." (11-17)
  - Built to those rows on 2026-11-17 (by Claude; **Lukas has not reviewed
    it**). `meltygui.context_menu` ([context_menu.py](../meltygui/core/input/context_menu.py));
    how to use it is section 7 of the guide, how it works
    [GUI_PROTOTYPE.md](GUI_PROTOTYPE.md#context-menus), the example
    [examples/gui_context_menu.py](../examples/gui_context_menu.py).
    - The popup is a child of the innermost view that has options: that view
      is run again, and a step after its body declares the menu with `popup=`.
      Only an immediate root's menu has no view; the surface declares it.
    - The one addition to the core is `AFTER` (gui_prototype.py): a step
      after a view's body, for the views that have a row. A view without a
      menu is bound and run as before; an app without one pays a truth test a
      frame. Measured for views without a menu (16 alternating headless runs,
      median): an immediate call 1011 to 1030 ns (ranges 993 to 1057 and 1001
      to 1097), a retained rerun 3828 to 3806 ns, an unchanged child 1255 to
      1257 ns, creating one 14668 to 14602 ns. The per-frame tests were not
      measured.
    - Decided while building, his to overrule: `MENUS` and `AFTER` are by
      view name, so a source edit's options are read by live views; the menu
      view is `meltygui.rust.draw_context_menu`, while `meltygui.draw_context_menu`
      stays the `@render_func` inspector; a right click elsewhere while a menu
      is open opens it there, and one inside the open menu does nothing; an
      option that raises is printed and the menu closes; the hovered row is
      drawn in the selection colour of `look` (its `on` did not show).
    - Seen on an agent desktop (native Wayland, OpenGL): the example's three
      sections with their lines at the pointer, the hovered row, a pick by
      pointer (`Upper case`, `Delete`) and by the arrows and Enter, Escape,
      the root's menu over empty space, a note in the scrolled list, and a
      menu at the bottom edge moved up to stay on the surface. A right drag
      and a press outside were checked by the tests only.
    - Open: an immediate view other than the root has no menu, and the
      root's options are given `cache` only; a decorator taken off by a
      source edit leaves its options until restart; closing a menu opened
      inside a popup that takes no keys closes that popup too, a defect of
      the popup rules found on the way (`52bf7426ee1f`).
- **Pointer shapes**: the text cursor stays through a selection drag; the
  editor's gutter shows the pointing hand. (11-11, 11-12)
- **Tiles are `meltygui.rust.draw_tiles`**, a reusable view that works like
  the `@render_func` tile manager, modeled on Blender's. A join can be turned
  round: once it is started, dragging back over the tile the drag began in
  joins in the opposite direction, "that's how it works in blender". Joining
  only a neighbouring tile of the same split, and a new tile being a copy,
  are Blender's behaviour too, not defects. (11-14)
- **The tiles need no cell around them.** Their caller places them like any
  view; an edge of theirs "within 100px of the window edge" collides with it
  automatically (`anchor` in gui_layout_prototype.py). (11-14)
- **A tile picks its view.** `draw_tiles` takes "a list of @gui functions, and
  then display[s] them as a dropdown selector in each tile. That tile will
  then invoke its selected view function." The list is `views=`, which
  replaces `tile=`; the pick is kept in the tile's dict as the function's
  name. (11-15)
- **No margin for pushing the window.** "If I remember correctly, we have a
  100 pixel margin for pushing on parent edges. Lets start by removing that."
  `anchor` takes no reach (this replaces "within 100px" above). (11-17)
- **A placed view is constrained to its parent, and the solve finds what has
  to move.** "I'd like the rules implemented as written. With a fixed sized
  view, growing the size of the inner tile should actually pull the left edge
  of the tile view, and that edge should pull the left os window edge ... The
  guiding principal of the collision system is that when the user request
  that something move, like the right edge of the tile window, we do what we
  can to make that happen without violating any of the constraints specified
  by the view layout. In this case, the size and position of the tile view is
  constrained relative to its parent. To move the right edge we must move the
  parents left edge. Moving the parents left edge should be automatically
  discovered by the collision solve." `anchor` gives the view a fixed gap to
  its window's near edge and a fixed span; a view that ends on the window's
  far edge is tied to that edge instead (it fills). The rule is in
  WINDOW_COLLISION_COLUMNS.md, "Views placed in a window". (11-17)
- **Wrapping is part of the collision solve.** "This case is instructive.
  draw_tiles(width=None, height=1e8). In this case height is the default fill
  behavior, width is wrap contents. Wrapping contents for a tile view means
  the minimum width the collision solving can find. I would like wrapping to
  fit elegantly into the collision tiling system." A wrapping axis of a view
  with rows or columns is solved to its cells' minimums as its layout closes
  (`GuiGeometry.wrap` / `shrink`), which is also the size the view is measured
  at; it then holds like a number. A tile can be split along it: the view
  grows by the new tile. Open: a wrapping tile view runs again on every frame
  its window's width changes, and the left edge pointer feedback (agent seat)
  was left alone as no obvious, clean fix was found. (11-17)
- **The solver does not author a placed view's rectangle.** Lukas saw the OS
  window fly off screen after changing `left` / `top` / `width` between runs
  ("usually going from left=100 and top=100, then removing the parameters ...
  The issues go away when I reset the draw_state"). Cause, from the session
  of a stuck app: the collision solver placed the tile view with
  `graph.allocate`, which authors `left`, `top`, `width` and `height`; the
  session saved them, and authored fields outrank the flow position and the
  fill size once the call no longer passes them (left 100 and width 500 held
  against a call that asked to fill). A view `anchor` constrains is now
  written without authoring (`GuiGeometry.put`), and an authored rectangle
  from an older session is dropped the first time the view is anchored
  (`disown`). A window keeps authoring: its geometry is the user's. (11-17)
- **`draw_tiles` takes any dict.** "Have the tiles add id as necessary and not
  force the user to know how they work. Make sure a blank dict works by
  default. Simple nested dict structures should work by default as well.
  Assume horizontal splits if none provided. You can update the dict but it
  should not be required to memorize a specific dict schema to call the
  function." `{}` is one tile and `{'cells': [{}, {'cells': [{}, {}]}]}` a
  tree; `mend` writes the ids, axes and a blank tile for an empty split into
  the dict. A split with no axis is 'x' (side by side) at the root and the
  other axis than its parent's below, or nesting would mean nothing. The ids
  stay in the dict: a tile's position changes with every split and join, so it
  cannot key the tile's view state. (11-17)
- **`apply` places only the cells that changed.** "Lets make apply only look
  at cells whoes edges moved to start": writing the solved rectangles to the
  views (`GuiGeometry.apply`) ran once per executed body over every cell of
  the window, 11.4 ms of a 20.3 ms frame with 51 tiles. It now visits a cell
  when one of its edges or its owner's origin moved, it was bound anew, or the
  committed view is it or its layout's owner. (11-15)
- **A divider drag does not run `draw_tiles`.** "Lets optimize draw_tiles
  next... with the view guide in mind": it ran on every frame of a drag
  because a layout nested in a cell made the outer one count as hand drawn.
  Nested layouts no longer do. An owner that keeps its cells' sizes asks
  `layout.sizes()` and runs once when the drag ends (`GuiGeometry.settle`);
  an owner that does not ask still never runs for a drag. (11-15)
- **A split or join drag runs the dragged grip, not every grip.** "Lets
  optimize split and join next": a grip took the shared hand as its value, so
  one grip's edit ran all of them, and `draw_tiles`, on every frame. The hand
  is a model with `Readers` now: the dragged grip moves the divider or aims
  the join itself and wakes `draw_tiles` only for what needs the tree. (11-15)
- **Developer mode marks views that run twice in a frame.** "Let's make it
  loud. Let's draw red rects around views that double rendered so it's
  immediately visible in the screenshots", with "a little red tag in the top
  right corner that says double render in small text". The executor counts
  runs per frame (`Executor.end_frame`), `RetainedGui.present` draws the mark
  for `DOUBLE_HOLD` seconds (levers: `DOUBLE_*` in
  `retained_gui_prototype.py`). Counting includes layout waves and stays on
  even when the marks are hidden. (11-15, updated 12-17)
- **A resize drag runs a view once a frame**, the first two fixes the mark
  led to ("can you fix the module double render now"). `wake_next` is served
  after the host's tree has run, only for a view nothing else ran
  (`RetainedGui.frame`); and while the layout drags an edge or a window, the
  pointer's moves run no view (`ImGuiInput.process`): presses and releases
  still do. (11-15)
- **A window resize runs the root once**: "when the size of the root window
  changes it triggers a double render." `draw_tiles` wrote the rescaled split
  sizes and reported an edit, and a reported edit ran the caller once more in
  the same frame. Fixed by the next line; `draw_tiles` reports the sizes as
  before. (11-15)
- **A reported edit does not run the caller a second time, and the guide has
  no drawing order rule.** Of "input first, then children, then drawing":
  "That's a bad rule and I never requested it. It should not be in the guide
  and it certainly should not be enforced by the framework." The refresh of
  the caller after a child's edit ("One signalled refresh", in
  `retained_gui_prototype.py` and `declare.rs`) is removed, and rule 4 is out
  of `GUI_VIEW_GUIDE.md`. A caller runs once for an edit; what it drew from
  the value before the child's call shows the edit on its next run.
  `draw_collection` opens a pressed branch within the one run. (11-16)
- **A right drag that resizes the OS window runs the root once.** "We are
  still having a double render problem ... right click drag resize of the
  main.py in melty-search, just the template project." The pointer moves with
  the drag, so the input pass ran the root at the old size and the host's
  declaration ran it again at the new one; the earlier fix held the pointer's
  moves back only for the layout's own drags. A frame whose window size
  differs from the last (`_GuiWindow.draw`, `resizing`) now holds them back
  the same way (`ImGuiInput.process`). (11-16)
- **An app's first style block runs no view twice at launch.** "Can you look
  into the double render on launch? This is theming_lab.py": an app with no
  `@style` whose view opens `with style(...)` had every view marked in its
  first frame. The block asks for recorders that take a style
  (`Levels.push`), and the same frame's flush made them by running every
  view again. They are made as the next frame's tree runs now
  (`Levels.held`, released in `RetainedGui.frame`), at that frame's size.
  (12-07)
- **A layout opened in less room than it was saved in is a window resize.**
  "This should be treated as a window resize during runtime ... we just need
  a collision solve at launch to correct for the size change." `declare` no
  longer raises `unsatisfied layout span` for that: the short layout pushes
  its far edge, then its near one, against the cells around it, and what the
  window cannot give grows the owner's frame past its rectangle, as shrinking
  a window under its layout's minimum does. (11-15)
- **The worst case, many views changing width at once, is to be efficient in
  the framework itself.** "This is a stress test of the collision system
  itself, to get good performance here the code needs to be really
  efficient." Measured on 93 tiles, 49 resized a frame (199 bodies): 14.5 ms
  a frame before, 12.1 ms after these, in interleaved runs. `apply` ends at
  once when no edge moved and reuses a cell's rectangle; a flush tests each
  dirty view hidden in a scroll view on its own, where it walked every
  visible view of the window (also on idle frames); a declaration outside a
  layout cell finishes natively in an app that has cells; the title bar's
  backend check is kept for 2 s. Open: a declaration whose size alone changed
  still resolves in Python (about 3 ms of the frame). (11-15)
- **A list of parameters is exempt from a new declaration.** "Rather than hard
  coding this for left and top lets maintain a list of parameters exempt from
  re-declaration." `PLACED` in retained_gui_prototype.py (`left`, `top`,
  `width`, `height`, `scroll_offset`, `content_offset`): a call that differs
  from the remembered one only in their values is placed again by `_settle`,
  the one function that decides a view's rectangle, also for a first
  declaration. Nothing public changes. Measured: 276 of 283 declarations a
  frame take it in the 93 tile resize, for about 0.3 ms of a 12.5 ms frame;
  the estimate of 3 ms above was wrong, most of that is what follows the
  resolution and still runs. (11-15)

## 10. `draw_any` and `draw_collection`

- **Two pieces for the user**: `@is_default_for(...)`, which takes types, names
  and shapes, and `draw_any`, which is called like any view and routes by type,
  recursively. (11-12)
- **Its own decorator**, so it is "less entangled with the core system". (11-12)
- **Source tuples are Python tuples** (2026-12-12). Cache them per source reading so
  `draw_any` can select the usual shaped views. Editing a tuple row replaces the tuple
  in its parent, or returns the replacement to the caller at the top level.
- **A tuple of three floats is a colour**: `draw_any` draws it with
  `draw_color` (the chip that opens the picker), by his
  `@is_default_for(Shaped(tuple, (3,), float))` on it: "I would expect the
  color picker to render". This overrules "`draw_color` is not registered
  with `draw_any` for tuples" in section 17. A registration only runs when
  its module is imported, so color_picker_view.py is in `BUILT_IN`
  (gui_any.py), which `draw_any` imports at its first call. A list, four
  floats (with alpha) and ints are still a collection. (11-25)
- **The default views are in one folder**, `meltygui/view/common/`, so he can
  find them: the ones "with @is_default_for configured" are "the main views
  that I know about and will use frequently". Moved there as they were
  (`value_view.py`, `dict_view.py`, `color_picker_view.py`), "not a major code
  refactor, just grouping it all in one spot". New default views are added
  there: "over time we will replace all the core functionality of
  @render_func and then at some point clear out all the old code". (11-25)
- **The common widgets are in that folder too**: "let's move all the common
  widgets like buttons into that directory as well". Moved: `button_view.py`,
  `choice_view.py`, `context_menu_view.py`, `function_view.py`,
  `tiles_view.py`, `editor_view.py` and its `icon_picker_view.py` (the last
  three by Claude's reading of "common widgets"; his to overrule). Every
  `@gui` view is now in `meltygui/view/common/`, and `meltygui/view/` holds
  only `@render_func` views. (11-25)
- **Rust routes, Python draws.** The value views (`draw_int`, `draw_float`,
  `draw_bool`, `draw_str`) are small Python `@gui` functions. (11-07)
- **`draw_collection` draws anything keyed.** It began as dicts only, then:
  "Anything that looks like a dict should be renderable with draw_collection."
  (11-12)
- **`draw_collection` has a plain background**: one black rectangle with a
  dark grey outline, exactly the view's box, square corners, no conditions,
  for every instance (`BACK`, `EDGE` in dict_view.py). (11-25)
- **Child dicts get the same rect.** "If draw_collection is drawing them
  serially then it should draw the rects as well": every dict among the rows,
  open or closed, is boxed around its own row and its open rows. (11-25)
- **Nested dicts may use any keys; rows never collide.** "Nested dicts are
  allowed to do whatever they want key wise, key collisions are not
  acceptable." A row's identity is its keys from the top (`named` in
  dict_view.py; a key that is no str or int adds its hash, so two keys that
  print alike stay apart). An edit that returns another value runs no other
  view: only one made in place reaches the views of the same object
  (`_propagate` in retained_gui_prototype.py), so equal numbers or texts in
  other rows, or in a second collection of the same dict, are not run. (11-25)
- **Code is such a value.** `draw_editor(source)` and `draw_any(source)`
  show the same source, and an edit in either appears in the other.
  `draw_any(source.tree)` also works. (11-12, updated 12-17)
- **Its views follow the gesture rule** of section 9. (11-12)

## 11. The editor and `Source`

- **Feature parity with `draw_text`**, built as a prototype to iterate on.
  Cosmetics such as glow and shadows wait; styling that carries meaning, such
  as symbol tints, does not. (11-11)
- **Required**: inline widgets, inline tints for objects, scopes, debugger
  support, error messages, live values, scope expand and collapse, code
  suggestions, import handling. (11-11)
- **Order**: architecture first, then features by how siloed they are, small
  refinements last. "It's useful to keep the code as small as possible for as
  long as possible." (11-11)
- **Inline widgets should be cheap to add**: they "use more code than they
  should, could be annotated functions like @gui mapped to types." (11-11)
- **One undo stack, the framework's.** "I really don't want two undo
  systems." (11-11)
- **Input**: new event types are fine "as long as they feel natural to the
  framework. Don't invent a new input handler." (11-11)
- **`Source` is Rust**: the text and what is derived from it. "Analyzing in
  python is slow and runs into GIL issues. Parsing usage and errors has
  historically been the slowest thing in melty." Rust is an accepted
  dependency; wheels for iOS, macOS and Windows are to be checked. (11-11)
- **Our own parser stays possible.** Where strict correctness is not needed,
  "home built parsers can be dramatically faster." (11-11)
- **`Source` is the standard value for a code file**; `str` is for small
  fields. (11-11)
- **Nothing is keyed by line number**: breakpoints and errors hold a statement
  key and survive inserted lines. (11-11, bug `1e417233ac0a`)
- **Several editors on one source.** "I have lots of multi editor workflows I
  need to support." (11-11)
- **`Source` takes what the code belongs to, and does its own file io**
  (wanted, not built; design under review first): `Source(Toggles)`,
  `Source(sample_function)` and `Source(a_module)` beside `Source(text, path)`,
  and `draw_any(source)` draws it. "This is an expansion of scope for source,
  as the constructor will now have to delegate the file io required." It is
  the step toward the Melty code editor in `@gui`: several source trees,
  saving and loading, conflict resolution, git history. (2026-11-17)
- **That usage code is the bar for every code feature**: it "is very
  intuitive and easy for me to remember, the end goal of this design is to
  make interfacing with code feel like that for all features in the code
  editor." The design is being done again for code file io; nothing is
  settled yet. (2026-11-17)
- **Two buckets of requirements, kept apart**: those "driven by how I want
  the interface to work and the mental model encouraged by the framework", and
  those "driven by performance constraints". (2026-11-17)
- **Pending saves are a performance workaround, not wanted UX.** "The entire
  pendingsave feature exists entirely because file io is slow, not because I
  like the UX of working with pending saves. In a perfect world where flash
  storage is as fast as ram there is no pending save. We have one code string
  object and editing that edits the file on disk." (2026-11-17)
- **Virtual files are under consideration** (an idea, not decided): file io
  and when to save happen in a layer the framework is wrapped in, so "the
  framework can stay pristine". His condition: files are read on the render
  thread with "performance on par with a direct read from a python str".
  (2026-11-17)
- **Versions of code the interface must make natural to read** (his list,
  "non exhaustive"): the code on disk at a path; the code at a specific
  worktree, and there at a specified git commit; the code being executed
  (disk diverges from the running app through changes on disk or through
  hotswaps, and this version "stays in sync with the code post hotswap"); the
  initial code at launch time. (2026-11-17)
- **The model is one object that is the file on disk.** "From the model side,
  I want the simplicity of one object that is the file on disk. Set the value,
  and done." Waiting for typing to rest is the view's business: it "can live
  inside the @gui render function for the text". (2026-11-17)
- **The launch version is not made by reading every file at launch**:
  "Reading every file on launch is not what we want." His first idea, open to
  a better one: "record the git hash and the current diff at launch. That
  give you everything you need to retrieve the original launch state the code
  and is cheap in nearly all cases." (2026-11-17)
- **Launch capture as a git tree, and a prototype to be built.** To Claude's
  variant (the working state stored as a git tree with its objects outside the
  repo, read like a commit; a file whose ctime is older than the launch is read
  from disk; the shared in-RAM text is the view's working buffer and the file
  object is what it sets): "That seems reasonable. Let move forward with a
  prototype implementation." It goes on the main meltygui repo, "in a way where
  I can test it side by side with the existing source object". The end goal is
  the usage code with the tree drawn: `draw_any(toggles_source.tree)`,
  `draw_any(function_source.tree)`, `draw_any(module_source.tree)` (this
  replaces `draw_any(source)` in the row of the same day above).
  (2026-11-17)
- **Built to the 2026-11-17 rows above** (by Claude; **Lukas has not reviewed
  it**). `Source(thing)` beside `Source(text, path)`, which is unchanged: a first
  argument that is no str gives a `Scope` (model/source_scope_model.py), a
  handle on the one text of its file (`File`, model/source_file_model.py) and
  the key path of the class, function or module in its tree. One Rust thread
  without the interpreter (native/source/src/file.rs) loads the file, writes
  the whole text behind every edit (temp name, rename, no fsync) and takes the
  changes of other programs from inotify as one splice. No save, no dirty flag,
  no pending text, no timer. `examples/gui_source.py` is the usage code
  verbatim; `examples/gui_source_side_by_side.py` shows both forms on one
  scratch file. How it works and what is missing:
  [native editor](NATIVE_EDITOR.md#sourcething-the-code-is-the-file).
  Decided while building, his to overrule:
  - `Source(thing)` returns a `Scope`, which is no `Source`; `scope.file` is the
    whole file's `Source` for `draw_editor`, `scope.text` the definition's
    lines (settable).
  - The owner of path to text is a module table (`source_file_model.FILES`),
    not `Melty.files`: importing `core.melty` where `Source(Toggles)` stands
    costs 14 ms on the main thread before the first frame.
  - The constructor reads nothing. A view draws an empty tree until the io
    thread woke the frame loop with the text; code outside a frame that asks
    for `.tree` or `.text` waits for it.
  - The file wins: an edit made on a text the file has left behind is dropped
    when the file's change arrives, with no conflict shown.
  - A write to a version that is not the file is ignored; to a statement's key
    (`tree['Knobs'] = 1`) it raises `TypeError`.
  - Versions are spelled `at=`: `Source(Toggles, at='launch')`,
    `at='HEAD~1'`, `at='disk'` (the default). One word to rename, in
    `Scope.__init__`.
  - The launch state is captured when the first `Source(thing)` of a repository
    is made (at import for the usage code), not by the app's boot; files over
    1 MB that differ from the index are left out.
  - A decorated function is the function it wraps, a property its getter, a
    name defined twice its last definition; something without a Python file
    raises `TypeError`.
  - The compiled copies in `__pycache__` are removed after every write.
  - Every edit is one write of the whole file, as fast as the disk takes them:
    a drag in a file of 8.5 MB writes 1 GB a second. A pause between writes
    in the io layer would bound it; none is built.

  Measured (medians; details in the native editor document): reading a line 112
  to 124 ns against 57 to 64 ns for a `str` slice and 114 to 130 ns for a
  `Source`; a one character edit 6.3 to 6.4 us on the render thread at any
  size (`Source`: 5.6 to 5.7 us; a `str`: 3.2 us to 0.65 ms); the file written
  0.10, 0.24 and 3.0 ms later at 1,000, 10,000 and 100,000 lines. Frames while
  a value is dragged in `draw_any(source.tree)`, a real window on a reserved
  desktop, the render thread's time a frame: at 1,000 lines median 3.3 and 4.2
  ms, worst 7.2 and 6.3 ms, none of 702 over 8.33 ms (`Source(text)`: median
  3.4, one of 381 over, 9.4 ms); at 100,000 lines median 3.3 to 3.9 ms and 15
  of 1,665 frames over 8.33 ms in four runs, worst 10.7 ms (`Source(text)`: 2 of
  638 in two runs, worst 10.1 ms). Whether the writer causes the difference at
  100,000 lines is not attributed. Launch of the usage code, first frame
  presented, interleaved: 295 to 318 ms (median 304, six launches) against 273
  to 329 ms (median 303, seven) for the same file without the three sources;
  the three constructors take 1.1 to 1.4 ms of it on the main thread. The
  launch capture takes 116 to 119 ms on its thread in this repository and
  writes 440 KB to a temp folder.
  Found on the way: the verbatim usage code shows only its first tree, since a
  view without a size fills its parent (three plain dicts do the same); fixed
  in `Source`: a store panic, a reading thread that died on a long non-ASCII
  token, `Already borrowed`, an older reading replacing a newer one, and a scan
  of every key for one that is missing (3.4 ms to 0.8 us among 100,000 names).
  **Not built**: the code being executed (`at='running'` raises: nothing keeps
  the text a module was compiled from, and no hotswap runs in an `@os_window`
  app), a class's file in another worktree, a conflict view, closing a file.
  The legacy stack (`PendingSave`, the roster, `@save(to_code=True)`) does not
  know about it. Tests: [test_source_file.py](../tests/test_source_file.py),
  [test_source_scope.py](../tests/test_source_scope.py),
  [test_source_version.py](../tests/test_source_version.py),
  [test_source_file_view.py](../tests/test_source_file_view.py). (2026-11-17)
- **A str that names a file is that file.** `Source('~/desktop/file.py')`:
  "make its best effort to turn it into a path", and "have it fail
  gracefully". Built the same day (`named`, model/source_scope_model.py): a str
  passed alone; `~`, `$VARS`, a relative name and the case of a part are
  resolved; nothing raises. Claude's reading of "gracefully", not his words: a
  path with no file is said on stderr and is created by its first edit, as a
  `Path` is; a str that is no path stays a text. (2026-11-24)
- **Cross file symbols**: one roster per project, owned by Melty's shared
  runtime and injected. Python says which files belong and pushes current
  text; a Rust thread reads and indexes. (11-11, approved)
- **A tint comes from the nearest decorator** when decorators are stacked.
  (11-11, approved)
- **No visible stutter.** "Want to stay on top of the stutters": a
  performance regression is looked into when it appears. (11-11)
- **Not perfect yet**: "prioritize fixes with clean solutions." (11-11)
- **Descoped**: usage heat. (11-11)
- **Filed against the editor** (tracker, `meltygui`): errors shown as a gutter
  icon with a small window above the line, not inline while typing; teal spell
  underlines suited to code; red argument names; symbol colours and parameter
  hints in suggestions; inline bools flip on a double click; a clean `@gui`
  colour picker to 2000 nits (`e151bec592c4`; built on 2026-11-18 to the
  wider request in section 17).
- **Application code first** (2026-12-10): "I write the code app side exactly
  how I think it should look, and then update the framework to make it
  happen." The goal for the editor: "I want to be able to implement a code
  editor with melty from memory." The code editor as it should read is
  `~/Desktop/cleanslate/ideal/` (`editor_demo.py`, `code_editor_demo.py`; by
  Claude, **Lukas has not reviewed it**). It does not run yet, by design.
- **The editor as `ideal/editor_demo.py` writes it** (2026-12-10): "I don't
  want to do the files tabs search or console yet. Just the editor for now.
  your interface looks right to me." Built the same day: `from meltygui import
  Source`, `draw_editor(Source(path))` or `Source(Toggles)` edits the file, and a
  Python file's lint, tints, spelling and project roster are its source's own
  unless the caller passes them (NATIVE_EDITOR.md, Using draw_editor). Not yet:
  breakpoints by default, a class scope showing only its class, and the files,
  tabs, search and console of `code_editor_demo.py`.
- **Ctrl+B into another file opens the file in a window of the editor's own**
  (2026-12-10): "without the on open line draw editor would simply render a
  child window with an editor on the line of code we jumped to. as long as that
  editor is a draw_editor we can jump to another nested window and so on."
  Lukas suggested `draw_editor(source, melty_window=True)`; Claude built it as a
  `popup=` window (a temporary Melty window: Escape or a press outside closes
  it, a popup opens from a popup, no open flag). `on_open`, when given, still
  decides. Built by Claude, **Lukas has not reviewed it**.
- **The Ctrl+B popup's size is given once** (2026-12-10): "update it so that
  initial width and height are passed. Don't restrict the width and height
  after that". `peek` passes its first size with `initial=` and
  `resizable=True`; the size it is resized to is kept, not cut to the editor.
  The same day for its place: "Can you unlock the positioning as well? Set
  initial position don't fix the position". `left` and `top` are in `initial=`
  too, with `movable=True`: later popups open where the last one was left.

## 12. Module views (`gui_module`)

- **2026-12-12** In `style(font="JetBrains Mono", font_size=18, weight=600)`, `font` selects a family or file and `font_size` sets points. Both accept rules and lists.
- **2026-12-12** A surrounding `style(font_size=50)` applies to a hosted app after its own fonts
  load. Its default and explicit font pushes keep their authored offsets.

- **Why**: a fresh small project is easier to write and read, and "the python
  function is a mediocre language to describe a little app." The minimal shape
  of an app is "probably just a python module". (11-12)
- **Outside it is a function, inside it is a module.** Module globals are the
  local scope. The wrapper splits the module into load, draw and terminate
  code and removes its threads and windowing. (11-12)
- **A passed value overrides the module global of that name**, on every frame
  it is passed. Any global can be passed; none is special. (11-12)
- **Load runs off the render thread**, "probably on a background thread
  triggered on the first frame". (11-12)
- **The wrapped app is not edited to fit.** Its windowing calls (poll, new
  frame, render, swap) become stubs; its ImGui calls run in the host's
  context. (11-12, 11-13)
- **No overhead over an `@gui` function**, and a fast first frame. (11-12)
- **One HDR convention, silently.** A hosted app's colours are extended sRGB
  floats, packed where they enter ImGui. An app that encodes HDR for a
  renderer of its own (entry-points' key colours) skips that when the imgui it
  is given says `WIDE`, and imports nothing more from Melty: "I'd rather just
  silently have an hdr convention." (12-10)
- **No runs without cause**: a hosted app that is idle does not invalidate.
  (11-13)
- **A hosted app draws with its own fonts.** The fonts it adds to its atlas
  are baked into the host's (`FontManager.file`), its first one is its
  default, and its rows are then the size they are standalone. Until a font
  is baked its text is the font's around it. (12-10)
- **Its modules are plain modules** (`module_of`): `imgui.text` in a draw
  loop reads at 5 ns, as unhosted; a module class with a `__getattr__` read
  at 44 ns. Measured on entry-points (uncapped, three columns): 0.13 ms a
  frame. (12-10)
- **A window the app begins is a region of the view** (`Imgui.begin`), where
  and as large as the app set it, so a list that fills the rest of it ends
  with it and scrolls. It has the window's padding, fill, rounding and
  border; a height of 0 fits what is in it. The app's OS window size is the
  room the view is laid out in: a view that wraps (`height=None`) hands it
  what its parent has, not the 8192 px its capture may grow to. Before, the
  app drew straight into the capture and the Tasks list of a hosted
  entry-points could not be scrolled. (12-11)

## 13. Frame pacing

- **Draw as late as possible**, so input is read close to the flip. Target:
  about 6 ms from input to screen at 120 Hz, without jitter. (11-12)
- **The guard adapts both ways.** "Growing only is not ideal. If the
  environment improves it would be nice if we eased back in to a low latency
  mode." After a slow frame it recovers in about 500 ms. (11-12)
- **Any refresh rate**, not 120 Hz hard coded. (11-12)
- **Latency does not climb over a session.** "Slow frames permanently damage
  the performance" was the defect. (11-12)
- Not confirmed fixed in chat: launches that latch at 16 ms until the window
  closes. The last step (11-12) was a compositor change and a restart.

## 14. The Melty rules, restated for `@gui`

From [CONTRIBUTING.md](../CONTRIBUTING.md) and [AGENTS.md](../AGENTS.md), which
still describe `@render_func`.

| Rule | Under `@gui` |
| --- | --- |
| Models look like values; views are plain local functions; no view classes, no global host or focus lookups. | Unchanged. |
| First parameter `input_value`, typed. | The first parameter is the value under any name, typed and optional; `input_value` is the convention (section 3, 2026-11-16). |
| Return an accurate `(changed, value)`; mutate mutable input in place. | Unchanged; `None` means unchanged. |
| Inject events; do not poll ImGui input in a cached view. | The `event` parameter (section 3). ImGui widgets also work in cached views. |
| No ad hoc `DrawState` fields. | State is the declared parameters and injected `DictConversion` objects; `no_save=` for runtime only ones. The app's own state is a `@save` class (section 6, 2026-11-14). |
| `initial={"width":, "height":, "window_pos":}` for a window's start. | `initial={'left':, 'top':, 'width':, 'height':}`. A passed `left` / `top` / `width` / `height` still applies on every frame it is passed. |
| `@render_func(is_default_for=...)`. | `@is_default_for(...)` above `@gui`, from `meltygui.rust`. |
| Use Melty windows and controls. | `melty_window=True`, `popup=`; no ImGui combos. |
| Automatic invalidation; never repaint every frame to hide a stale dependency. | Unchanged: `changed`, `cache.invalidate`, `cache.wake` from threads. `live=True` or `use_cache=False` is not a fix. |
| Detect staleness by mtime, generation or identity, never by hashing. | Unchanged, and identity never reads the input. |
| Consume background results before drawing; no long work in a body. | Unchanged. Whole text work belongs in Rust; a Python worker gives way between small pieces. |
| Locality: a feature starts as one file and grows when a second user appears. | Unchanged. A module view takes it further: one module is one app. |
| Report and fix framework gaps; do not hide them. | Unchanged. Gaps go to the tracker with steps and code. |
| Both backends behave alike. | Unchanged; say which backend a check ran on. |
| Hotswap every definition in place. | Wanted. A body or signature edit is picked up; robustness is unverified, and a module view does not reload. |

Code style, from his global rules: beautiful, concise, fast, self explanatory.
Names are one clean term. Comments say how to change the code and where the
levers are, with the constants at the top. Immediate mode patterns wherever
possible. No U+00B7 in UI text or comments. A demo is the smallest tidy
working example.

## 15. How the work is done

- **Prototype first, and the riskiest part first.** Throwaway code is fine
  until it is measured: "treat it as a prototype, minimal implementation.
  Above all it needs to be small and fast." (10-09, 11-06)
- **Sketch a design before building it**; he reviews the plan. (11-06, 11-07)
- **Optimise from intent.** "Think about the intent of the code rather than
  the precise behaviors": a behaviour may change if that makes the fast design
  possible and the intent holds. (11-07)
- **Say when you depart from `@render_func`.** An architectural addition he
  did not ask for is a defect. (11-07)
- **Explain a surprising number** by removing one piece at a time. (11-07)
- **Hard to follow machinery is kept apart**, with clear rules. (11-07)
- **Sub agents only when he asks**, with a fresh context and a full brief.
  (11-11)
- **Bugs go to the tracker** with steps to reproduce and the code. (11-12)
- **Write it down after each milestone**: decisions, pain points, known
  issues, a short how to. (11-07, 11-11)
- **GUI Gym** exists "to characterize the differences between renderfunc and
  rust gui". It may not change the views it shows. (10-26, 11-04)
- **Where the pointer to the view guide lives**: in the `AGENTS.md` /
  `CLAUDE.md` of Hub's project templates (`meltygui-rust` in
  `thermostat/project_templates`) and of the meltygui repository. A project's
  README is not the place. (11-13)

## 16. Open

- **Design features.** `@gui` "in its current form is more suited for
  engineering prototypes than polished design": margin, padding, font weights
  and the rest of what a designer's mock needs. A list of about 30 requests
  was drawn up on 11-12 and exists only in that chat (`1ac5f70a`).
- **Enhancements from the SVG editor sketch** (11-12, chat `e8edf48d`): listed
  in chat, not filed.
- **Host gaps filed by agents** (tracker, `meltygui-rust-editor`, 11 open),
  among them: ImGui popups placed at the view's local position, no transform
  for zoom, wheel events without modifiers, a `scroll_offset` write that does
  not run a `scroll` listener, the 8192 px view limit. (State kept for every
  row ever shown is by design for now, section 6.)
- **A guide for building `@gui` views** (asked 11-12 as a skill, 11-13 as a
  guide): [GUI_VIEW_GUIDE.md](GUI_VIEW_GUIDE.md), with
  [examples/gui_todo.py](../examples/gui_todo.py) as its worked example. Next:
  Lukas reviews it, then tests it by having sub agents build views from it.
  First test, 11-13: an agent given only a task in an app project found the
  guide on its fifth tool call and followed it; its six views are in
  `~/Desktop/task-runner/gallery`. They import each other by bare file name
  and are not published, which led to the two rows on public views in
  section 3.
- **Found while writing the guide** (filed 11-13, project `meltygui`):
  - The view that opened a popup is not run again with the value it returned
    (`9ed33b19b8e3`). When it is fixed, the workaround comes out of the guide
    and its example (Lukas, 11-13; the bug's note lists the places).
  - A left drag on an OS window's empty space moves it only when the root holds
    a `columns` / `rows` layout (`78d4ccd04ec6`). Lukas expected this to work
    already.
  - An absolute `imgui.set_cursor_pos` in an immediate root, and `left` / `top`
    on a `use_cache=False` view, are window coordinates, not the root's space
    under the title bar. Not filed.
- **iOS**: the retained host has no Metal path yet. (11-11)
- **`Source` bugs** documented in `native/source/README.md`, to be worked
  through later. (11-11)

## 17. Colour and HDR

- **A colour is floats; `pack_color` leaves the code that uses Melty**
  (2026-11-25): "Usage of melty should just specify the floats directly and
  melty's internals and the manual draw list renderer should interpret them.
  Pack color cannot be littered around the codebase." A draw list call takes
  `(r, g, b)` or `(r, g, b, a)`. State: the draw list of `meltygui-imgui`
  takes them in its working tree (`_color` in core.pyx; inside [0, 1] packed
  there, outside it by the packer Melty registers with `set_wide_color`), not
  released or installed yet; the call sites still pack until it is.
  Done the same day: released as 2.0.6, and every `pack_color` call of the
  library, the examples, `meltygui_pro` and the code editor is a tuple of
  floats. `pack_color` stays in hdr_color.py as the packer the binding asks.
- **Packing a colour runs no Python** (2026-12-10): asked for as a performance change.
  `hdr_color.pack_color` and `style_color` are the binding's native functions
  (`pack_color.h` in `meltygui-imgui`, byte for byte what the Python packer gave), and a
  draw list packs the floats outside [0, 1] there too. The matrix is handed over at import,
  the curve of `Toggles.HDR` by `hdr_color._curve_params`, which every draw calls.
- **The binding is run from disk, not released per change** (2026-11-25):
  "when a project pulls in meltygui from the filesystem, it gets
  meltygui-imgui from the file system ... Nothing is frozen we shouldn't be
  doing this constant release cycle for prototype changes." `[tool.uv.sources]`
  in pyproject.toml, `tools/link_imgui.py`, docs/DEVELOPMENT.md ("The imgui
  binding").

- **The main `@gui` colour picker** (2026-11-18): "we need the full p3 color
  range. I'd like brightness values up to 10k nits, which is an expansion
  relative to @render_func. Please keep the srgb square and show the extended
  range in the quadrants outside the srgb square." It is to be "an example
  widget implementation for future views", built by following the view guide
  closely.
- **No text brightness clamp** (2026-11-18; section 4).
- **The picker's field is to scale with `nits`** (2026-11-18): "I'd like the
  nits argument to scale reduce the height of the hdr quadrants, max height
  is 10,000 nits, so the colors are to scale. I should be able to go down to
  0 nits, and have the srgb section get shorter and shorter." Built the same
  day (`scale` in color_picker_view.py): a stop is the same pixels in every
  picker, the band is `BAND` high at 10,000 nits and gone at the desktop's
  white; under white the sRGB square is cut from above at the value whose
  brightest channel shows `nits`, down to no field at 0. `nits` over 10,000
  is 10,000. This replaces "the band's top is `nits=`, turned into stops"
  below: the band no longer keeps its height.
- **The hue bar shows the most vivid colour of each hue** (2026-11-18): "update
  the hue bar to use the most vivid hue available, p3 hue", the far corner of
  the P3 quadrant on the square's top row. Built the same day (`vivid` in
  color_picker_view.py; 24 segments, lever `SHADES`). The bar still selects
  the sRGB hue of the square.
- **Brightness, white and nits: how it fits together** (2026-11-18, from the
  review of `~/Desktop/hyprland-hdr`; the compositor facts are read from its
  patch, the Apple ones are not run on a device).
  - A Melty colour is a multiple of the desktop's SDR white. Nits exist only
    as `value x white nits`, and are what the picker's labels show.
  - On the Hyprland fork the brightness slider is `exposure`, one linear gain
    on every source before tone mapping: `emitted = content nits x
    brightness`. Ratios to white hold at every slider position, and
    10,000-nit content still reaches the panel's peak from `peak / 10,000`
    brightness up. Lukas keeps this model ("Everything scales with the
    brightness slider"); moving the slider to SDR white instead was
    considered and dropped, since PQ content that does not follow the
    reported white would not dim, or would be dimmed twice.
  - Melty reads white from the compositor's preferred image description
    (`wp_color_management_v1`, the `luminances` event:
    `wayland_color.query_preferred`). The fork reports `sdr_max_luminance`
    there, without the brightness factor, so Melty's nits are nits at 100%
    brightness. Other compositors may report something else; without colour
    management the fallback is `Toggles.HDR.pq_reference_nits`, a guess.
  - The fork's HDR gain (`hdrbrightness`) multiplies every PQ source, Melty's
    surface included, so any value but 1 puts Melty's white above the
    desktop's. Lukas set it to 1. Measured then with the fork's capture
    plugin on an agent desktop (SDR white 377 nits, brightness 100%): Melty
    white 379.4 nits, `white(4.0)` 1,497.5 (1,508 expected), grey 0.5 80.3
    (80.7 expected).
  - "I want 10k nits to be the max brightness value on the color picker,
    everywhere." Colours brighter than the display can show clip to a white
    blob in the band, whose edge is that display's maximum: he wants that
    kept, as it shows where the panel ends.
  - Apple (for when `@gui` has a Metal path; iOS host only today, no macOS
    extended range path): the layer is extended linear sRGB, 1.0 is SDR
    white, and the system clips above the current headroom while the layer
    carries no tone-mapping metadata, so the blob and its edge work and
    follow the brightness slider. Apple reports the headroom as a multiple
    of white (`UIScreen.currentEDRHeadroom` / `potentialEDRHeadroom`,
    `NSScreen.maximumExtendedDynamicRangeColorComponentValue`) and, as far
    as known, no nits of white. Plan: one "nits of white" function (the
    picker's `white()`): the compositor's value on Wayland; on Apple `panel
    peak / current headroom` from a per-model peak table while the panel is
    the limit, the brightness fraction times the model's SDR maximum when
    the headroom is at its cap, a default otherwise. Where white is an
    estimate the caption leads with the multiple and marks nits as
    approximate, and the picker runs again when the headroom changes. A
    wrong estimate moves only the labels and the band's height; stored
    colours and the blob's edge do not depend on it.
  - Open, his to decide then: on Apple the band stretches as brightness
    changes (10,000 nits is more stops above a dimmer white); the
    alternative is to fix white at the model's full-brightness value.
- **The picker's maximum is a multiple of white, not nits** (2026-11-18): "I
  think we move to relative nits for the max display. Change it to the
  multiple, that will be more universally compatible." This replaces
  `nits=` and "10k nits ... everywhere" above. Built the same day:
  `headroom=` on `draw_color_picker` and `draw_color`, the brightest colour
  shown as a multiple of white in linear light, 0.0 to `PEAK`; `scale` and
  `extent` take it and no longer read the desktop's white, so the field has
  one shape on every display. Decided while building, his to overrule: the
  name `headroom`; `PEAK = 32.0` (five stops), which is 10,000 nits at a
  white of 312 nits, about 12,000 at the 377 of his desktop that day and
  about 8,000 at 250; the caption reads `8.0x  3016 nits  P3`, the multiple
  first and the nits from `white()`, which is a reading on the fork and a
  guess elsewhere. For scale, estimated and not measured: 10,000 nits is
  about 10 times the white of a recent Pro iPhone at full brightness (about
  1,000 nits), about 5 times its outdoor boost (about 2,000), and Apple
  grants far less headroom than that at full brightness.
- **The three pickers of `@render_func` are a `selector=`, not tabs**
  (2026-11-18): `draw_color_picker(..., selector=meltygui.SRGB)`,
  `meltygui.SRGB_PLUS`, `meltygui.HDR`; "Make hdr the default". Built the same
  day: the constants are in hdr_color.py and public on `meltygui`; each
  selector is a row of six plain functions in `SELECTORS`
  (color_picker_view.py), and `field`, `bar`, `scale` and `extent` take the
  selector. `HDR` is the old Wide tab (one P3 square, P3 hue bar, the sRGB
  part outlined), `SRGB_PLUS` what the picker was until now, `SRGB` the
  classic square, which has no band whatever the headroom. Decided while
  building, his to overrule: every field is the same width, so `HDR` and
  `SRGB` stretch their square over the strip's room too; a colour outside
  what a selector lays out is shown at its edge and left as it is until the
  field is used; grey keeps the bar's hue under a saturation of 1e-4
  (`FAINT`), since the P3 conversion gives white a saturation of 1e-16 and a
  hue of its own. Seen on an agent desktop, the three side by side on one
  colour: a drag in one moves the markers of the others. Open: those others
  run twice a frame during the drag, as any view does that is passed the
  object another view returned (`64c314dbf1f5`, a framework gap, not worked
  around).
- **A perceptually uniform picker, `meltygui.PERCEPTUAL`** (2026-11-18). Of a
  field whose saturation keeps its scale across hues, with an irregular right
  edge: "I think that would be more ideal", for "brightness, saturation, and
  hue to be uniform perceptually". On the proposal of an Oklch field as a
  fourth selector: "Yeah lets do it, call it PERCEPTUAL though put oklch in
  the comment." Built the same day (the `perceptual_` functions in
  color_picker_view.py, `oklch_field_linear` in hdr_color.py):
  - Lightness up and chroma across, each linear in Oklch and on one scale for
    every hue; the hue bar is Oklch hue, each hue drawn at the most chroma P3
    has for it. The picture is transparent outside P3, sRGB is outlined, and
    a line marks white.
  - Turning the hue leaves the marker in place: the spot keeps the chroma
    asked for, and the colour returned is cut to what the hue reaches.
  - Decided while building, his to overrule: the field is as high as the
    other selectors' at the same headroom and spreads lightness evenly over
    it, so white sits at `1 / cbrt(headroom)` of the height (31% at 32 times
    white); the chroma axis ends at `REACH` (0.4) times the top lightness;
    `HDR` stays the default; the channel rows stay R, G, B.
  - To carry it, a selector's functions now take the field's `Room`
    (`scale`) and pixels from the field's corner, and return the lines to
    draw over their picture; `field` no longer knows about squares and bands.
  - The caption's multiple is now the brightest Display P3 channel, not the
    brightest sRGB one, which read above the headroom for wide colours.
  - Measured: 2.5 ms to bake the field per hue change at full resolution
    (lever `GRAIN`), about 3 ms once for the bar's 25 colours. Seen on an
    agent desktop beside the `HDR` picker on one colour, and at a headroom
    of 1.0.
  - Limits: Oklab is not an HDR appearance model (a fair match above white,
    no Hunt effect); the two axes are each uniform but not to one scale with
    each other.
- **Lines over a field must show on any colour** (2026-11-18): "The lines
  are kind of hard to see, grey doesn't show up well." Each line is now drawn
  twice, a wide dark one under a near-white one (`UNDER`, `SEAM`).
- **`meltygui.DYNAMIC_PERCEPTUAL`, an experiment** (2026-11-18): "add a new
  tag called DYNAMIC_PERCEPTUAL that changes the shape of the colors based on
  the actual emitted pixel brightness. This would need to know the current sdr
  white level. I'm curious what that would look like, how the plot would
  change shape as I dial my brightness up and down." Built the same day (by
  Claude; **Lukas has not reviewed it**):
  - The space is JzCzhz (Jzazbz, Safdar 2017, in hdr_color.py): perceptual
    lightness and chroma of absolute nits, where Oklch is relative to white.
    Jz of white is 0.167 at 100 nits and 0.989 at 10,000.
  - The axes stand still: the top is `headroom` times white at full
    brightness, at most 10,000 nits, and the right edge a fixed chroma
    (`DYNAMIC_REACH`). What P3 reaches is drawn from the nits emitted now,
    so turning the brightness down shrinks the shape and lowers the white
    line. Computed for a white of 400 nits and a headroom of 32: at 10%
    brightness 17% of the field is reachable and the shape ends 55% below
    the top; at 25%, 28% and 36%; at 50%, 41% and 16%; at 100%, 57% and it
    reaches the top.
  - Where the brightness comes from: `Display` (model/display_model.py) asks
    the Hyprland fork's request socket for `sdrMaxLuminance` and `exposure`
    (`j/monitors`). The compositor sends no event for a change, so a thread
    asks ten times a second while such a picker is on screen and wakes it
    (`cache.wake`); the picker ends the thread when it retires or the
    selector changes. Anywhere else there is no reading and the picker uses
    the caption's white at a brightness of 1.
  - For it, a selector's `locate` and `color` take the field's `Room`, which
    now carries the display's white (`full`, `white`).
  - Seen on an agent desktop beside the Oklch picker (the reading then: white
    400 nits, brightness 1.51). **Not seen**: the shape following a live
    brightness change, since that means moving his display's brightness; the
    thread's wake is covered by a test with made up readings.
  - Limits: above 100% brightness the shape is cut at the top of the axes;
    the hue bar's colours are found at a nominal 203 nits; the bake is at
    1.5 px a texel (2 ms; 4.4 ms at full resolution).
- **A pixel of the dynamic field keeps its light** (2026-11-18). After trying
  `DYNAMIC_PERCEPTUAL`: "If this is working perfectly, youd expect the pixels
  to stay the exact same brightness and color as you turn up the brightness.
  They almost do! I see the colors shift around a little ... The dark region
  gets stretched as the brightness goes up. New goal for this: Pixels keep
  their color exactly as brightness slides up. Black edge shifts and reveals
  more available colors." Built the same day (by Claude; **Lukas has not
  reviewed it**, and it was not seen on the panel):
  - Cause, read from the fork's `hyprland-shadow-tone.patch`: its output pass
    reshapes the finished frame below the emitted SDR white (`shadow_gamma`,
    2.3 then: each channel sRGB-encoded and shown through a pure power curve)
    and takes `black_offset` (0.33 nits then) off with a soft toe. That
    white is `sdr_max_luminance x exposure`, so the same light asked for
    comes out differently at each brightness. The first build divided by the
    brightness only.
  - Now a place in the field is a light in nits, and the picture, a pick,
    `locate` and `color` all go through what the display does to a value
    (`sent` / `seen` in color_picker_view.py; `ask` / `emit` in
    model/display_model.py, the shader's stages and their inverse, the
    offset through a table made once). The stages are per channel of the
    output, so they are undone in the panel's primaries: the preferred image
    description's (`wayland_color.preferred_primaries`, new), else BT.2020.
  - Checked by test, not by eye: one spot at brightness 0.24, 0.5, 1.0 and
    1.5 gives four different colour values and the same emitted nits to
    0.2%; `emit(ask(x))` is `x` to 1e-4 from 0.0001 to 2,000 nits. The
    stages are not in a capture or a screenshot, so only the panel shows
    the result.
  - The thread now asks every 8 ms for a second after a reading that
    differed (every 100 ms otherwise), so a dragged slider is followed
    within about a frame; the compositor applies a new brightness at once
    and the picker a frame or more later, so a flicker during the drag
    itself remains.
  - Measured with the stages on: 3.3 ms to bake the field (1.5 px a texel),
    0.08 ms a pick. `field` is passed the picker's `Room`, kept as one
    object while it says the same.
  - Open: the caption's nits are still those at full brightness; highlight
    desaturation, roll-off and chroma boost of the fork are not undone (they
    were off); `shadow_gamma` and `black_offset` are read from the first
    monitor that reports them.
- **The picker takes the standard sizes** (2026-11-18): "Lets have the picker
  support the standard width=None, width=1e8, width=500, height=None, etc type
  parameters. Lets use all the space we have available. Wrap should wrap
  around the shape, put the hue bar right next to the edge of the available
  colors, so narrower for cyan." Built the same day:
  - No size on the decorator any more: nothing passed fills, a number is
    pixels, `None` wraps, each axis alone. The field takes all the room the
    channels leave; the selectors still work in their own pixels and `field`
    scales the pointer, the marker and the lines to its size.
  - Wrapped, the picker is the field's own size (`extent`), and as wide as
    the hue's colours: a selector's new `span(hue, room)` says what share of
    its field has colour (read from a coarse field, 0.1 ms), the field shows
    that part of its picture and the hue bar stands at its edge. The scale
    across stays the same for every hue. `HDR`, `SRGB_PLUS` and `SRGB` are
    colour from edge to edge and wrap to `ACROSS`.
  - Decided while building, his to overrule: only a wrapping width follows
    the shape, a given or filling width keeps the whole field, so the marker
    stays put when the hue turns; a wrapped picker is at least `LEAST` (150)
    wide so that a channel's number fits, with the bar still at the shape's
    edge; a hue turned in a wrapped picker lays the field out at once and
    the bar and the box on the next run (`cache.wake_next`).
  - Seen on an agent desktop: a wrapped Oklch picker on cyan with the bar at
    the shape's edge, the same after turning its hue to green (wider), a
    wrapped dynamic one, and one filling 690 by 620 with a pick in its field.
  - Open: a field far larger than its own size is its picture stretched, so
    the gamut's edge shows steps (the bake stays at the field's own size to
    keep its time).
- **`hardware_max=` and `sdr_white_max=` on the picker** (2026-11-18): "add an
  optional hardware_max parameter, in case the hardware max nit brightness is
  known. When supplied, colors above that level won't be drawn. Lets also
  have a supplied sdr_white_max = parameter so that can be manually supplied
  as well when it isn't auto determinable." Built the same day, on
  `draw_color_picker` and `draw_color`, both in nits:
  - `sdr_white_max` is SDR white at full brightness. Passed, it wins over
    what the display says (the compositor's reading, else the toggle): the
    caption's nits and the dynamic selector's axes use it.
  - `hardware_max` becomes a multiple of white (`Room.limit`): over the
    white as emitted now for the dynamic selector, over white at full
    brightness for the others, which do not follow the brightness. A baked
    texel whose brightest P3 channel is over it is made clear (`within`),
    in every selector.
  - Decided while building, his to overrule: only drawing is cut, a press in
    the cleared part still picks that colour; the lines over the field stay.
  - Seen on an agent desktop with `hardware_max=1000, sdr_white_max=250`: the
    band of `HDR` and `SRGB_PLUS` ends at 4 times white, the Oklch shape is
    cut there, and a pick reads "1.5x  367 nits".
  - Open: the sRGB outline and the white line are still drawn over the part
    that is cut.
- **The picker's field is never distorted** (2026-11-18): "We should make the
  width adjustable but maintain the perceptually correct aspect ratio. Don't
  distort the shape, make it as large as possible within the provided rect."
  And on a first build that let a wrapping height grow with the width:
  "Sorry no, not quite. Melty rules apply. Wrap means wrap, not fill height.
  Wrap height should go down to a fixed minimum for the picker." Built the
  same day; this replaces "the field takes all the room the channels leave"
  and "only a wrapping width follows the shape" in the row on standard sizes:
  - Each selector has an `aspect(room)`, the width over height of its whole
    field. For `PERCEPTUAL` and `DYNAMIC_PERCEPTUAL` a step of chroma is as
    long as a step of lightness (their spaces are Euclidean), so the Oklch
    field is 0.4 as wide as it is high; `HDR`, `SRGB_PLUS` and `SRGB` have no
    measure of their own and keep the proportions they were drawn for.
  - The field shows the part of its width that has colours for the hue
    (`span`) on every size now, and `fit` makes that shape as large as the
    room lets it be. A height that wraps is the field's own (`scale`), the
    picker's fixed least, whatever the width; a width that wraps is as wide
    as the shape is at its height; a size that was given is fitted into,
    with the hue bar at the field's edge and the rest of the box empty.
  - Follows from it, his to overrule: the perceptual fields are narrow at
    their own height (about 100 px across the whole chroma axis, less for
    the hue's part of it), so a wrapped picker is `LEAST` wide with the
    field in its left part; with a size given, the field's scale changes
    with the hue, since a hue that reaches less far is shown larger.
  - Seen on an agent desktop, one green in five pickers: wrapped; 420 wide
    with a wrapping height (the field stays at its own height); 420 by 270
    (shrunk whole); 220 by 640 (as large as the width allows); and `HDR` in
    230 by 640 with its own proportions.
- **The dynamic picker at 1,000% brightness** (2026-11-18). Two photos with
  the camera's exposure locked, at 9% and at 1,000%: "The perceptual match is
  pretty good! Not quite perfect, I suspect there are quirks in my hyprland
  patch that make this happen. This is an extreme case 1000% brightness, but
  I'd like to handle it as a way of really perfecting my whole hdr workflow."
  Found and fixed the same day (by Claude; **not seen on the panel since**):
  - A defect of the picker, not of the patch: the gamut test allowed a
    channel to be under 0 by a fixed amount of the value sent. At 1,000% the
    values are a tenth of what they are at 100%, so that amount was about 13
    nits and every dark colour passed, whatever its hue: the red strip along
    the bottom of the 1,000% photo, and the lower part of its shape being
    wider than at 9%. The allowance is now a thousandth of the colour's own
    brightest channel (`above_zero`, hdr_color.py), and a gamut's floor is
    tested on the light itself, so the shape below the top edge is the same
    at 9%, 100% and 1,000% (test: under 1% of texels differ).
  - The shadow stages were undone in the wrong primaries. The panel
    (HDMI-A-2) mirrors a headless desktop; the stages run in the panel's
    output pass, in its EDID primaries under `hdredid` (red 0.681, 0.305;
    green 0.272, 0.666; blue 0.155, 0.056), while the window is told the
    desktop's, BT.2020. `Display.read` now asks for all monitors, takes the
    real panel's rule and reads its primaries from the EDID in
    /sys/class/drm. Computed for a pale yellow at 300 nits the old error was
    under 0.2% in chroma at every brightness, since sRGB encoding followed by
    a power of 2.3 is close to linear away from black: correct now, but not
    what the photos show.
  - What remains, in the order I would look: (1) Melty presents through an
    8-bit PQ swapchain on this driver (scene_target.py), with no dither. A
    step of one code is 3.7% of light at 9% and 100% brightness and 4.8% to
    5.4% at 1,000%, per channel, so a colour can be a few percent off in each
    channel, differently at each brightness. (2) The panel itself at 1,000%:
    nearly the whole desktop is asked for more than its peak, and what it
    then does (brightness limiting, local dimming, its own tone curve) is
    not in any of this. (3) Nothing else was found in the patch's path for
    such a surface with desaturation, roll-off and chroma boost off; above
    the panel's peak a colour clips per channel, which `hardware_max` hides.
- **The hue bar stands at the picker's right edge** (2026-11-18): "The hue
  picker should stay fixed to the right edge btw. It follows the shape when
  wrapped because the right edge follows the shape." Built the same day; it
  replaces "the hue bar at the field's edge" in the rows above. A wrapped
  picker narrower than `LEAST` keeps that width for its numbers, so there the
  bar is at the edge of that box and not against the shape.
- **The dynamic field's hardware line must not move with the brightness**
  (2026-11-18): "Little bug, the max nit line creeps down as brightness climbs
  past 100%". Cause: `hardware_max` was applied to the value sent for a
  light. Under the compositor's shadow stages that value is larger than the
  light over white (they darken everything below the emitted white, so it is
  asked for brighter), and more of the range lies below white the further
  the brightness is turned up. The dynamic selector now cuts on the light
  itself, in nits (`ceiling` of `jzczhz_field_linear`); the other selectors
  cut in their own `bake` (`shorn`), where the value is the light.
- **Lines of equal nits are tilted in a perceptual field, and that is
  expected** (2026-11-18, asked of the compositor's false colour at 1,000
  nits and of the `hardware_max` edge: "diagonal rather than straight for
  hues other than golden yellow"). The field's height is perceptual
  lightness (Jz), which is not luminance. Computed in Jzazbz, the lightness
  at which a colour reaches 1,000 nits, from grey to a chroma of 0.10: by
  luminance (the false colour) red +4.0%, orange +1.3%, yellow -1.7%, green
  -4.9%, cyan -4.6%, blue +0.6%, magenta +6.6%; by the brightest P3 channel
  (`hardware_max`) red -19%, orange -14%, yellow -3.7%, green -12%, cyan
  -12%, blue -24%, magenta -15%. Both are flattest at yellow.
- **What the HDR path assumes about this desktop is written down**
  (2026-11-18): "Can you document all of the hard coded assumptions made for
  my specific hyprland setup? what would need to change for this color picker
  to work on mac os or a different hdr compatible linux distribution? Is
  there anything we could change about my patched hyprland to make it more
  standard or is it fine as is?" In [HDR_PORTABILITY.md](HDR_PORTABILITY.md).
  Of the dynamic picker before that: "Happy with it now."
- **Where the dynamic field ends at low brightness** (2026-11-18). Lukas, of
  the black mask that slides down as the brightness is turned down: "the
  behavior makes sense for every computer other than my hyprland port ... For
  my case no such clamp exists, we should show all the colors up to hardware
  max regardless of the brightness. We can send 10k nit pixels to the
  compositor and they will be rendered at the hardware max line even at low
  brightness." **Not built as asked, and put back to him**: a clamp does
  exist on this desktop, in Melty's own output. Melty presents PQ, which ends
  at 10,000 nits where 1.0 is SDR white at full brightness
  (`melty_pq_encode` clamps there, scene_target.py), and the compositor
  applies the brightness after decoding it. So the most the panel can be
  made to emit is `10,000 x brightness` nits: 300 at 3%, 1,400 at 14%, the
  panel's 2,500 only from 25% up. Drawing the field above that would show
  every colour there as the clipped one. Changed the same day: the dynamic
  field's top was `headroom` times the emitted white (12,800 nits times the
  brightness at a headroom of 32 and a white of 400), which drew a band that
  cannot be sent; it is now the lower of that and Melty's signal (`most`).
  What would lift the clamp: a surface that is not PQ (extended linear
  float), which this driver's 8 bit swapchain does not offer.
- **Melty does not clamp** (2026-11-18). On being shown that the dynamic
  field's sliding edge was Melty's own PQ output ending at 10,000 nits
  before the brightness: "Melty should not clamp. Lets make whatever changes
  are necessary to remove a melty side clamp." Built the same day (by Claude;
  **Lukas has not reviewed it, and it was not seen on the panel**):
  - Melty now presents its fp16 scene as half-float buffers tagged extended
    linear, where it can: `Toggles.HDR.output` "auto" prefers it, "linear"
    asks for it, "pq" and "srgb" are as before. The compositor's rule for
    such a surface (the fork's) is that 1.0 is SDR white, with no ceiling,
    and the brightness is applied after. Nothing is quantised to 8 bits or
    cut at 10,000 nits on Melty's side any more.
  - How: this driver has no float EGL window config, but exports a GL
    texture as a dmabuf (`AB4H`). scene_target keeps three such textures a
    window (`CHAIN`), copies the scene into a free one, and native_wayland
    attaches it to the wl_surface itself (`float_buffer`, `swap_buffers`).
    A window made for this has no EGL window, only a pbuffer: the driver's
    EGL window puts explicit sync on the surface, and a buffer of ours is
    then a protocol error (found on the first try). `float_abandon` gives
    it an EGL window, for good, when the mode is changed or a buffer cannot
    be made.
  - Measured on an agent desktop with the fork's capture plugin (SDR white
    506 nits, brightness 0.34): Melty white 172.0 nits (172.04 expected; it
    was 0.6% off through 8 bit PQ), grey 0.5 37.1 (36.8), `white(4)` 680
    (688; the step is the vertex colour's), and `white(40)` **6,950 nits,
    where PQ would have ended at 3,400**. Seen there too: a window resized
    by a right drag, the colour picker dragged, a window switched to "pq"
    while it ran (it went on drawing), and clean closes.
  - The dynamic picker follows: its field shows everything up to `headroom`
    times white at full brightness, and up to `hardware_max` where that is
    passed, at any brightness. Only a window that presents PQ still shrinks
    from the top (`Room.carry`, `bounds`; this replaces `most` of the row
    above). Melty's own screenshots read a float window's frame from the
    scene (`scene_target.read_presented`), since it has no back buffer.
  - Open: three float buffers are 24 bytes a pixel, three times the 8 bit
    window's; the drawing is finished (`glFinish`) before every hand over,
    as nothing else waits for the GPU on a dmabuf; frame pacing read the
    same in the overlay (8 to 9 ms to screen) but was not measured; not run
    with several OS windows, on another compositor or on the panel; the
    packed vertex colour still has 255 steps and ends at 64 times white.
- **A view upgrades the default constructed value of its type**
  (2026-11-18): `draw_color_picker()` with nothing passed crashed on the `()`
  its `tuple` annotation built. "If you support a type the view should
  support upgrading the default constructed value of that type." In the
  guide, section 5. Built the same day: a colour with fewer than three
  channels is filled up from `START` (white) and returned as an edit, in the
  picker and in the chip.
- Built to the first row on 2026-11-18 (by Claude; **Lukas has not reviewed
  it**): `meltygui.rust.draw_color` (a chip that opens the picker as a
  `popup=`) and `meltygui.rust.draw_color_picker`
  ([color_picker_view.py](../meltygui/view/common/color_picker_view.py), example
  [gui_color.py](../examples/gui_color.py), tests
  [test_color_picker_view.py](../tests/test_color_picker_view.py)). One
  picking area and no tabs: the sRGB square bottom left, the P3 quadrant
  right of it, the HDR quadrants above both, one drag across all of it. The
  layout and its maths are the `@render_func` picker's sRGB+ tab
  (`hdr_color.srgb_plus_linear`, `srgb_extension_coords`), reused.
  - Decided while building, his to overrule: the band's top is `nits=` on
    the call (10,000), turned into stops above the desktop's white
    (`wayland_color`: 40 times white at 250 nits); the hue bar is sRGB hue;
    the channels are `draw_float` rows of extended sRGB, alpha held to 0..1;
    the text under them is a hex code inside sRGB and nits with the gamut
    outside; the legacy delete button (returning None to unset a tint) and
    the view offset rows are not carried over; `draw_color` is not
    registered with `draw_any` for tuples.
  - The field's picture is an fp16 texture its view owns (`Picture`, ended
    with `cache.on_retire`): 1.7 ms to bake per hue change, measured; a
    colour outside sRGB costs 2.4 to 2.8 ms to locate when it is typed or
    passed in, nothing while the field is dragged.
  - Seen on an agent desktop (native Wayland, OpenGL; screenshots are SDR,
    so the band was seen clipped and its brightness on an HDR output was
    not): the picker inline, in a floating window and as a popup; drags in
    the square, into the P3 quadrant and the band (4359 nits P3 read back),
    the hue bar (also under grey, which stays grey), a channel drag, alpha
    with the chip's checker; a relaunch kept the colours; a drag on the
    picker's empty space moved its window. With a print in each body:
    nothing runs at idle, a field drag runs the field, the picker and the
    chips of that colour, not the hue bar.
  - Open: a picker opened as a popup runs twice a frame while it is dragged,
    as the picker of `gui_popups.py` does (`7d0919d13f93`, a framework gap,
    not worked around); a chip's own colour goes through a vertex colour, so
    it clips at `Toggles.HDR.vertex_range` (64 times white) where the field
    does not; the band's range is read when the picker runs, so a change of
    the desktop's white shows at its next run; no Metal path.
- **Full Rec. 2020, nothing clamped** (2026-12-01): "let's get everything in
  meltygui unclamped and full rec2020. Fix the color picker so we can see the
  full range." Every earlier "P3" above is now Rec. 2020:
  - The vertex colour pipe carries Rec. 2020 primaries on its log curve
    (`hdr_color.pack_color`, `GLSL_DECODE`, the Rust raster's `wide` matrix,
    `MetalShaders.metal`), and `@style` works in extended Rec. 2020
    (relative_style.h).
  - A view's `tint` is any extended sRGB colour: above white and outside sRGB
    reach the raster as they are (it was refused outside 0..1, and a styled
    one was cut to it).
  - Every selector's gamut is Rec. 2020: the `HDR` square and its hue bar,
    the strip of `SRGB_PLUS`, the edge of the perceptual fields (`REACH` 0.5,
    `DYNAMIC_REACH` 0.45), `within`. The caption names the smallest gamut
    that holds the colour: `sRGB`, `P3` or `2020`.
  - Images keep the gamut their file names (image_load.py `tagged`: cICP,
    nclx, ICC primaries and curves, HLG, 16-bit PNGs), folder icons too, and
    a screenshot that holds anything brighter than white or outside sRGB is
    saved as a 16-bit Rec. 2020 PQ PNG (`_save_linear`).
  - Left as they were: the colour-map ramps (lut_model.py, drawn for a P3
    panel), the iOS launcher icons (the Home Screen is P3), macOS output
    (SDR sRGB, no EDR path).

## 18. Styling

**Current direction, 2026-12-15.** Let the developer change the entire UI
at 120 fps and keep designing even when the result looks broken. When an
exact solution is out of reach, try a useful approximation before giving up
control. The [two-wave plan](GUI_STYLING_TRIALS.md#live-editing-loop) starts
with editing the running UI from code and reaching the code from the UI.

The app supplies the starting geometry and relationships. Ordinary ImGui
code and Melty views can measure styled content provided layout settles.
They need no styling-specific cooperation. This revises the 9 December
measurement rule.

See [current decisions](#local-style-decisions), the [design rationale](GUI_STYLING_REVIEW.md#design-direction),
[working interface](GUI_STYLING.md) and [evidence](GUI_STYLING_EVIDENCE.md). The history below includes superseded
experiments. The placement algorithm remains open.

- **Styling stays out of `@gui`** (2026-11-30). "With @renderfunc, styling was
  deeply part of the framework. Part of the @gui redesign motivation is getting
  as much out of the framework and at the same time getting as much out of the
  users hands as possible." When views own their look "I inevitably end up with
  a tangled mess where there's no clear owner of styles."
- **Styles are relative values** (2026-11-30). "When I'm designing a ui in my
  head I'm thinking in relative units, ie this header should be 2pts larger
  than its sub heading ... I usually care about the contrast ratio between
  element and background more than I care about the actual color referenced to
  black." The system "stores everything internally as a relative value".
- **It is applied to the draw list, not written into views** (2026-11-30): "no
  code changes to the client apps like tile-view, and no code changes to @gui.
  I want to do it by intercepting the imgui draw list and manipulating rects
  and rendered text prior to them being drawn ... our relative styles should
  just work for both regular imgui rendering code and meltygui code alike."
  His leads: clip pushes and pops give the view hierarchy and depth; a
  rectangle's colour becomes relative by tracking the background under it; a
  pushed font can become relative the same way. Code changes go "inside
  meltygui where we already intercept the drawlist" and, where ImGui's
  internals are needed, into the binding fork.
- **The first prototype is two things** (2026-11-30): "cascading background
  colors that change with depth" and "an interface to provide lambda functions
  that describe the local dynamics of things like background color, how it
  changes from parent to child".
- The first attempt, built the same day by Claude and since replaced (see
  his review and the second attempt below):
  `@style(background=lambda parent, delta: ...)` from `meltygui`, above
  `@os_window` or `@gui` ([relative_style.py](../meltygui/core/styling/relative_style.py),
  tests [test_relative_style.py](../tests/test_relative_style.py), demo
  `~/Desktop/cleanslate/style_demo.py`). Choices he did not make, to review:
  - A level is a view that paints a background (its `tint`, or a fill it opens
    with that covers it), not every clip scope: a view that paints nothing
    sits on its parent's level, so no background is invented.
  - The rule is called per channel with the parent's background and the
    view's own offset from it as written, so `parent + delta` is the app
    unchanged and a tint or a hover colour keeps its difference.
  - Everything else a view draws moves by what its level moved, in sRGB
    channels, not in contrast ratio.
  - It runs in the capture bridge (`RetainedGui._capture`, `_background`,
    `flush`), in Python with numpy, where a view's draw list is handed to
    Rust; no change to the Rust extension or the binding.
  - Open: fills inside one view (the boxes of a nested dict) move but are no
    level of their own; an immediate root's own drawing and wide (HDR)
    colours are left as written; a colour that is data (the chip of
    `draw_color`) moves like chrome; fonts are not relative yet; the cost per
    view wants a native pass.
- **His review of that prototype** (2026-12-01), which overrules the choices
  listed above where they differ:
  - "srgb is wrong. melty always works in hdr p3 colors." The relative math
    is done in Melty's HDR P3 colours, not in sRGB channels.
  - "Text should not clamp ... that should have been part of the original
    implementation." Text that runs out of range is a defect, not an open
    item.
  - Shapes inside one view are levels too: the nested dicts of
    `~/Desktop/tile-view/theming_lab.py` must cascade with no change to that
    file. "That's the point of this prototype. There is no gap in the theming
    lab. The point of this exercise is to make this work with no changes to
    theming lab." Calling it a gap for later was wrong.
  - "The performance numbers are not good enough." About 10 us a view in the
    Python pass, 8.86 ms for 513 views against the 8.33 ms frame.
  - "It sounds like we need native code updates to make this work." The
    Python pass in the capture bridge is not the design.
- **The second attempt** (2026-12-01): "Imgui fork is the right move. I want
  the same system for fills and text. Let's do simple offset for both." The
  styling is native code in the binding fork, where a shape is known as it is
  drawn; text is not given a rule of its own kind (no contrast ratio): like a
  fill it keeps its plain offset from what it is drawn on.
- Built the same day (by Claude; **Lukas has not reviewed it**), replacing
  the Python pass: meltygui-imgui 2.0.7 styles each shape as `ImDrawList`
  draws it (`relative_style.h`, hooks in `imgui_draw.cpp`, state on the
  view's `DrawCapture`), and
  [relative_style.py](../meltygui/core/styling/relative_style.py) only tells
  it each view's rule and tint and seats the views inside when a parent's
  fills changed. `@style(background=lambda parent, delta: ...)` is unchanged
  for the caller. Choices he did not make, to review:
  - "HDR P3" was taken as extended Display P3, and since 2026-12-01 as
    extended Rec. 2020 (section 17): Rec. 2020 primaries, the sRGB curve,
    no ceiling, not linear light, so that a
    constant step looks even. A result outside sRGB is packed on the HDR
    curve; only black is a floor.
  - Every opaque filled rectangle at least 4 px on a side is a level (the
    rule gives its colour), and so is a `tint`. Everything else, text
    included, is the level under it plus its written offset. A thinner or
    see-through rectangle is such a mark too.
  - A view sits on the fill of its parent that holds it. A child is drawn
    over all its parent draws, so the parent seats it as its own run ends; a
    child that was drawn before the box around it (a branch of
    `draw_collection`) is restyled in the next frame, not twice in one.
  - Open: a colour that is data (the chip of `draw_color`) is a level like
    any fill; an immediate root's own drawing is not styled; a `tint` that
    ends above white stops at white, because the raster takes a tint inside
    0 to 1; fonts are not relative yet.
- **A base colour** (2026-12-01): "can you show me a version with different
  base background tints and so I can see how the legibility of the text
  looks?" Built for that by Claude, **not reviewed and not asked for by
  name**: `@style(base=(r, g, b))` paints the view below it with that colour
  in place of what it sits on, and everything follows by its offset
  (`DrawCapture.restyle(..., base=)` in the binding). `background` became
  optional beside it (`parent + delta`). What the screenshots showed, for him
  to decide on: with a plain offset the lab's light text is legible on dark
  bases (contrast of a key 9.9 on the window, 9.3 on plum, 8.2 on a 0.25
  grey), weak on a 0.45 grey (4.6, a value 3.4) and gone on a light base
  (1.3): an offset written for a dark background cannot carry to a light
  one.
- **The background sets the tone; everything else is referenced to it**
  (2026-12-01). Text and marks take on the hue of what they are drawn on,
  because they get the same offset the background got. Asked whether that
  was wanted: "No that is what I wanted, very much by design I'm glad you
  don't try to work around that feature. The intent is for background color
  to set the tone and everything else to be referenced to it." So the
  offset is not to be split into lightness and chroma, and text is not to be
  given its hue back.
- **Original rectangles determine style levels** (2026-12-12). Decide whether a
  rectangle establishes a level before applying its style. Changing its styled
  opacity must leave the hierarchy intact.
- **Background rules receive the styled parent** (2026-12-12). `parent` is the
  enclosing rectangle's resolved colour before compositing. `delta` is the
  child's original colour minus the parent's original colour. If a black
  rectangle is styled red and contains another originally black rectangle,
  the inner rule receives that red as `parent` and zero as `delta`.
- **Greyscale backgrounds** (2026-12-12). `style(background=0.5)` means opaque
  grey, equivalent to `background=(0.5, 0.5, 0.5)`. Two-component tuples stay invalid.
- **One background colour** (2026-12-12). Lukas wants to simplify `base` and
  `background` into one property. The theming lab uses both a starting colour
  and a rule for the fills inside. Use `background=[colour, rule]` for both.
  RGB defaults to opaque. RGBA carries opacity through the original fill hierarchy.
  A tuple sets the first fill and nested fills retain their written offsets. A list
  steps through colours and rules, blending fractional stops and repeating the last.
- **Radius follows background** (2026-12-12). `style(radius=8)` sets all four
  starting corners. A tuple gives them clockwise from top left. Nested fills
  retain their written offsets. Lists mix numbers, tuples and rules, blend
  fractional levels per corner and repeat the last entry.
- **Corner radius is the next relative property** (2026-12-01): "we have
  two properties we can override, text color and background color. The next
  one that comes to mind and feels analogous is corner radius. Basically the
  same thing we did with color, let's make this a 4d tuple so we can drive
  corners independently." Built the same day (by Claude; **not reviewed**),
  meltygui-imgui 2.0.8: `@style(radius=lambda parent, delta: ...)`. A
  rectangle's corners are four radii (top left, top right, bottom right,
  bottom left, pixels) and the rule is called for each, with that corner of
  the level it is drawn on and its own written offset; an outline or thin
  fill keeps its written offset, so it follows its fill. Each corner is
  drawn with its own radius. Each property is now found by itself, so an
  inner `@style(radius=...)` keeps an outer `background`. To review: one
  rule serves all four corners and is not told which corner it is asked for
  (as `background` is not told the channel), so corners differ only where
  the written shape or the level under it differs; a `tint` stays sharp,
  because the raster paints it; there is no base radius.
- **2.0.7 was published** on his word (2026-12-01: "go ahead and publish"),
  from the commit with `base`; 2.0.8 (radius) is on disk only. meltygui's
  pin is `>=2.0.7,<2.0.9` so both satisfy it.
- **A colour swatch is styled like any fill** (2026-12-02). Asked whether the
  chip of `draw_color` showing a shifted colour under `@style` is a defect:
  "The swatch showing a different color is not an issue, that is by design.
  It shows the local color picker then, and the colors it displays will match
  the colors of the surrounding widgets. That's how I want it to work." This
  closes the open item above ("a colour that is data"): the chip and the
  picker are levels like the rest, not exempt from the rule or the base.
- **A style can be pushed and popped by hand** (2026-12-02): "We need a way
  to manually push and pop styles." After reviewing the proposed interface:
  "Please go ahead and add the with interface for styles. Add a second push
  and pop interface as well for cases where I might want more control when
  the style is added and removed." Built the same day by Claude (**not
  reviewed**), meltygui-imgui 2.0.9 (`DrawCapture.rules`): `style(...)` is
  one object that decorates a view, opens a block (`with RAISED:`) and has
  `RAISED.push()` / `RAISED.pop()`. A pushed style is the nearest one for the
  shapes the body draws until it is popped and for the views called
  meanwhile; each property by itself; it is no level. Demo
  `~/Desktop/cleanslate/style_block_demo.py`. Choices he did not make, from
  the proposal he answered with "go ahead", to review:
  - Push and pop are methods of the style object, not functions of their
    own. `pop` out of order raises; a push still on when the body ends, ends
    with it; a block that is left by an exception also ends what the body
    pushed inside it.
  - A lambda written in the body is the same rule as the one of the last run
    when its code and what it captured are the same, so it costs what a
    named one does. A rule is taken to be a function of its two arguments
    and of what it captured when it was made.
  - `base` is refused in a pushed style (`TypeError`): a part of a body has
    no rectangle to paint.
  - A view under no `@style` whose body pushes one is styled (as written
    outside the push) from the run after its first push, which comes in the
    next frame: one frame as written.
  - An immediate root's own drawing stays as written; a style pushed there
    holds for the views called there.
- **A rule may read live state** (2026-12-02). A block whose lambda read
  `StyleInputs.bg_delta` showed a new value only after a restart: "I would
  expect this to work, but it doesn't." A rule's answers were kept for good,
  and a lambda with the same code and captures counted as the same rule, so
  it was never asked again. Asked whether it can be fixed "without a big
  performance penalty", then: "Alright lets fix it." Built the same day by
  Claude, meltygui-imgui 2.0.10 (`style_changed`): where a rule comes into
  force (a push, or the run of the view under its `@style`) it is asked
  again for what it has answered, at most once a frame; when an answer is
  another one, its answers are dropped and the views drawn with them run
  again. Measured on the 512 view case with every fill another colour:
  about 0.12 ms per run of the styled root (1.66 to 1.78 ms, root only),
  nothing in an idle frame. What stays: the body that pushes the rule (or
  the view under the `@style`) has to run for the new value to show.
- **A changed push reaches the views called inside it** (2026-12-02). His
  lab view kept a number in its own state, captured it in the lambda of a
  `with style(...)` block and drew a dict inside: the dict kept the old
  colours, because an unchanged child call is finished natively and never
  heard of the new rule. "Lets fix gap 2. My code isn't ideal, but that's
  the point. The client side code should be very forgiving to write." Built
  the same day by Claude: a body's pushes are kept in order per run with the
  views called under each; a push whose rules differ from the same push of
  the last run tells those views itself, and a body whose number of pushes
  changed runs once more with every child call taking the whole wrapper.
  Rejected first attempt: every child of a pushing body takes the whole
  wrapper every run (about 5.6 us a child, the 512 view parent 1.65 to
  4.5 ms). Measured with a body calling 512 views: block unchanged 1.16 ms
  against 1.16 to 1.17 ms without a block; block with another captured
  value each run 8.4 to 9.4 ms against 6.9 to 7.0 ms for the same 512 views
  redrawn without a block; idle 0.012 ms. Not changed: a view that writes
  its own state in its body does not run again for it, so a captured
  parameter can be one step behind the value just written.
- **A rule lives only while something draws with it** (2026-12-03). Every
  rule was kept for good (each value a slider passed left one behind, with
  its answers in the binding) and at 4096 all were dropped and every view ran
  again. Asked why they were kept: so that a lambda written in a body is the
  same rule run after run, and so that no other rule gets the address the
  binding keeps its answers by, not to remember old slider values. "Ok let's
  fix that one." Built the same day by Claude, meltygui-imgui 2.0.11
  (`forget_style(address)`): the table of rules holds none of them (`RULES`
  is weak), a rule goes with the last style, pushed row or view that holds
  it, and its answers in the binding go with it (`gone`). A slider that
  returns to a value asks the rule again. Measured on a block over 64 views
  dragged through 6000 values: 1 rule kept at the end against 1904, 2.06 ms
  a step both before and after. Not changed: a view that was removed still
  holds the row it was last called under (`Levels.pushed`), and the binding
  still keeps every pair a living rule answered.
- **A margin is a style, and it is real** (2026-12-03). "I'd like to add a new margin style that actually shifts the view
  around." Asked whether it only moves what is drawn or takes room: "it would
  be a real margin, I want it to push siblings. I want it to stay outside
  @gui though." On what it means next to a relative colour: "Margin is kinda
  already relative without propagating anything else", and "with
  style(margin=4) every view would be constant margin 4 from its parent edge.
  I'd want lambda to work for variable margin." So: a plain value is a
  constant margin for every view under the style, a lambda gives one that
  varies, siblings are pushed, and `@gui` gets no margin parameter. Shown
  that placing a view with a margin would take a call from the `@gui`
  wrapper: "No hook in @gui. This needs to work for bare imgui widgets as
  well. We override drawlist in melty, that's where we work if you need a
  python side modification." "Or you can put it in our imgui fork." So the
  work is in the drawlist capture and meltygui-imgui, and a plain ImGui
  widget takes a margin too. After the rule arguments: "Lets do the next step
  now. imgui fork update and style(margin= support". Built the same day by
  Claude (**not reviewed**), meltygui-imgui 2.0.13:
  `style(margin=4)`, `style(margin=(left, top, right, bottom))` or
  `style(margin=lambda parent: ...)`, above a view or as a block
  ([relative_style.py](../meltygui/core/styling/relative_style.py) `sides`;
  `retained_capture.h` `margin_enter`, `lay`, `paint`; `ImGui::ItemSize` and
  `ImGui::SameLine`; demo `~/Desktop/cleanslate/style_margin_demo.py`). No
  line of `@gui` changed: a view as large as its content measures larger and
  the layout that was there pushes what follows, a view that fills keeps the
  margin clear inside the room it was given. Measured per ImGui item laid
  out, before and after: 52.8 and 52.6 ns, 53.8 ns under a margin. Choices he
  did not make, to review:
  - Two things that follow each other are two margins and ImGui's spacing
    apart: margins do not collapse.
  - The margin is around a view and around each ImGui widget alike, so under
    `@style(margin=4)` a view's first widget is 4 inside the view, which is
    4 inside its parent.
  - A view called where a margin already spaces the items is placed by that
    flow, and keeps clear inside its rectangle only what its own margin is
    more (a `@style(margin=10)` view inside a margin of 4: 6).
  - A rule is asked per side with `parent` the margin of the view around it;
    `delta` is 0. A margin is never under 0.
  - A view that keeps a margin clear inside its rectangle (its own, or the
    right and bottom of the view it fills) has its tint drawn by the binding
    inside the margin, and the raster is given none for it.
  - A margin alone styles no colour: `margin=0` draws the app as without it.
  - A floating window or a popup is in no flow: its margin is the one around
    its own items, and it keeps none clear inside its rectangle.
  - Not done: the pointer over a margin that is inside a view's rectangle
    still belongs to that view (hover, right click, scroll); an immediate
    root's own widgets, and what a body places itself with the draw list,
    take no margin; a view called with `left=` / `top=` is where the call
    put it, with no margin around it; the rows of an ImGui table and the
    widgets of an ImGui child window are not spaced by it; `same_line` with
    a spacing of its own keeps that spacing; a `min_height` taller than the
    content leaves the tint short; a margin rule that raises is reported
    once, then its last answer stands (as for the other rules).
- **A margin cascades into nested containers** (2026-12-03). On
  `~/Desktop/tile-view/theming_lab.py`, with `margin=lambda parent, delta:
  parent + delta + m` around `draw_any(a_dict)`: "I'm not seeing the margin
  cascade like I would expect. The nested containers still have 0 margin
  relative to their parent." The margin as first built spaced what ImGui's
  flow places and inset a view's rectangle; `draw_collection` is one view
  that paints the box of each nested dict and places every row at coordinates
  of its own. How it is met, his decisions:
  - "No gui per node offset, but yes we need drawlist cascade. We use push
    clip to determine where we are in the view stack. Inputs should be
    remapped to correct for the offset."
  - The children of a scrolling view are placed by the graph and are not in
    its draw list. Proposed: compose asks the view's capture where a layout
    position is drawn, the same remap input uses, nothing stored per node. "I
    think that sounds fine, as long as there's no client code that needs to
    change."
  - "Profile before and after."

  Built the same day by Claude (**not reviewed**), meltygui-imgui 2.0.14; no
  view and no caller changed, the lab runs as it was written:
  - In the binding (`relative_style.h` `Level`, `Style::space`, `Style::item`;
    `retained_capture.h` `cascade`, `place`, `remap`, `unmap`): a fill a
    view's code writes under a margin is a container when it holds an item (an
    ImGui widget, or a view called on it). Its left and right are inset by its
    margin, it is moved down by its top margin, what follows it on the fill
    under it by its top and bottom margin more, and what is drawn on it (text,
    shapes, the clip and image of a view called there) moves with it; a
    clip moves with the first shape drawn in it. Its
    margin is the rule asked with `parent` the margin of the fill it sits on.
    The draw list is moved once as the run ends.
  - In `@gui`'s graph (`retained.rs` `cascade`, `local`, `hit_branch`,
    `visible_children`): a view whose run drew containers is told to the
    graph by the style recorder
    ([relative_style.py](../meltygui/core/styling/relative_style.py)
    `end_view`). Compose asks its capture where a scrolling view's child is
    drawn (`remap`); the hit test and the input handler
    (`ImGuiInput.local`) ask it what is drawn under the pointer (`unmap`).
    The graph keeps every position as it was laid out.
  - Measured before and after. Per fill in the binding
    (`tests/benchmark_relative_style.py`): answers kept 506 to 532 and 478 to
    502 ns, answers new 783 to 812 and 765 to 781 ns, asked again 209 to 221
    and 206 to 212 ns (the levels are hashed a word at a time now). `@gui`
    redraw (`benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600`,
    mean, two runs each): 512 views 4.01 and 4.11 ms before, 3.73 and 3.94 ms
    after; 341 views 2.58 and 2.52 ms before, 2.70 and 2.70 ms after. The
    binding alone, old against new under the old MeltyGUI, three runs each:
    341 views 2.58 to 2.66 and 2.56 to 2.75 ms, 512 views 3.72 to 4.15 and
    3.87 to 4.15 ms. Runs of one build differ by that much, so no difference
    is shown either way.

  Choices he did not make, to review:
  - Which fills are containers: only those written through the draw list by
    the view's code, and only when an item is laid on them. A knob, a
    swatch or a selection is a mark and moves with the fill under it; the
    frames ImGui draws for its widgets are never containers (the flow margin
    spaces those).
  - A fill from the view's top left across its whole width is the view's own
    background: it is not inset.
  - Down pushes, across insets: a container keeps its written height and
    what is under it moves down; its width shrinks and what is on it is not
    laid out again, so a view called on it is cut where the container ends.
  - A margin needs room: in a view of a fixed height that does not scroll,
    the containers stay as written when one and the margin under it would
    reach past that height (an enum field's selection is not pushed out of
    its field).
  - The pointer over a container's margin is over the view and over none of
    its children.
  - Not done: a view's own background painted at coordinates does not keep
    the view's own margin clear (its nested boxes do cascade); a scrolling
    view that draws only the rows in sight (the dict view) does not count the
    margins of boxes that have scrolled out above, so by the code rows shift
    by a margin as a box leaves and the scroll range is that much off (the
    tester's wheel steps over a 200 pixel dict reached the last row and showed
    no jump; the frames between were not looked at); the fills of an
    ImGui child window inside a view are not moved; a container beside
    another one pushes what is under both by the sum of their margins.
- **A rule's arguments are a list that is easy to add to** (2026-12-03). On
  what a margin's lambda is given: "I can feel us baking this 2 argument
  decision deeper and deeper into the code. I want adding and changing these
  arguments to be easy. It can be a fixed list but it needs to be 1 line of
  code to add a new lambda argument." Proposed: a rule is given the arguments
  its signature names, from one list in the binding. "Ok that sounds good,
  lets do that." Built the same day by Claude (**not reviewed**),
  meltygui-imgui 2.0.12: the list is `STYLE_ARGUMENTS` in `relative_style.h`
  (`parent`, `delta`), `lambda parent: ...` and `lambda: 4.0` are rules, the
  order is the rule's own, and a name that is not on the list is a
  `TypeError` where the style is written (`style_arguments`,
  [relative_style.py](../meltygui/core/styling/relative_style.py) `named`).
  An argument a rule does not name does not tell its answers apart. Measured
  per fill in the binding (`tests/benchmark_relative_style.py`, 64 fills, a
  colour and a radius rule), before and after: answers kept 508 and 504 ns,
  answers new 790 and 783 ns, asked again 210 and 210 ns; the 512 view
  `@gui` redraw 3.67 and 3.58 ms. A rule whose code is replaced in place (a
  hotswap) with other arguments drops its answers and is asked anew. Choices he did not
  make, to review:
  - A parameter with a default is not an argument (`lambda parent, k=2:`),
    and arguments are passed by position: a keyword-only one needs a default.
  - Only a plain function is read by its signature; any other callable (a
    `partial`, an object with `__call__`) is given `(parent, delta)`.
  - `parent` and `delta` are filled where a rule is asked, per property; a
    line in the list is enough for an argument read from the view that draws.
- **Which elements a margin rule applies to** (2026-12-03). The rule says:
  it names `kind` and decides, and answers None for one that takes no margin
  (`margin=lambda parent, kind: parent + 4 if kind != 'line' else None`). His
  decisions:
  - "Can you think about how we could make style flexible enough to define
    rules like which elements get margin within the lambda?" and "I want to
    get the interface right, it should feel simple, easy to remove and
    powerful."
  - "I don't like the distinction between view and widget. I'd rather just
    have view and make it apply to both": a `@gui` view and an ImGui widget
    are both the kind `view`.
  - "ok i'm good with that, let's implement", to what was proposed: the kinds
    `view`, `box` (a fill the body painted that holds a view), `rect` (a
    painted fill that holds none) and `line` (a thin painted fill); `depth`,
    how many margins are around it, as a second argument a rule can name; None
    is no element, so what is on it sees the margin around it, and 0 is a
    margin of no room.
  - Built in the binding (2.0.15: `Style::room`, `Style::line`,
    `RetainedCapture::cascade`, `_style_kinds` in core.pyx). A fill's margin is
    asked as the run ends, when it is known which fills hold a view. Nothing in
    MeltyGUI changes but the guide text and the binding it accepts.
  - Choices he did not make, to review: a number, and a rule that names no
    `kind`, are for views and boxes, as before; a rule's None also leaves a
    colour or a corner as written; `depth` counts the views around and the
    boxes of the view that draws, not the boxes of a view further out; a line
    is a fill thinner than `STYLE_LEAST` (4 px), and is asked for only by a
    rule that names `kind`; a `background` or `radius` rule that names `kind`
    or `depth` is not refused and is given a stale value.
  - Measured against a build of the commit before, run in turn. Per fill in
    the binding (`tests/benchmark_relative_style.py`, three runs), before and
    after: answers kept 470 to 490 and 466 to 479 ns, answers new 747 to 785
    and 733 to 741 ns, asked again 206 to 224 and 193 to 202 ns (a rule's key
    is two arguments larger and is hashed a word at a time now). The `@gui`
    redraw (`tests/benchmark_gui_redraw.py`, mean, two runs): 341 views 2.53
    and 2.42 before, 2.55 and 2.48 ms after; 512 views 3.57 and 3.57 before,
    3.64 and 3.65 ms after, with raw drawing, which the binding's styles are
    no part of, as much slower in the same runs (0.33 to 0.34 ms).
  - Not done: rows a view places at coordinates take no margin of their own.
- **Four sides together for margin rules** (2026-12-12). Lukas liked giving
  `parent` the same arithmetic as colour and radius, in left, top, right, bottom
  order. For example, `margin=lambda parent: parent + (4, 0, 0, 0)` adds four
  pixels on the left. Keep scalar and four-side results, `kind`, `depth` and
  the distinction between zero and None. The [15 December design](#local-style-decisions)
  revises the decision about exposing `depth` to lambdas.
- **Margin and outline follow background** (2026-12-14). Lukas asked for the
  same interface as background. Lists mix constants and rules, blend fractional
  levels and repeat the last stop. Margin rules get all four sides together.
  A tuple gives the four sides, a list gives successive margins. Outline widths
  step at existing outlines. A positive starting width preserves nested written
  offsets and zero still hides outlines.
- **A pushed style takes a `base`, at any depth** (2026-12-03). "Base
  shouldn't raise, it should work at any depth. That's how we will have
  different styles embedded within one another." `with style(base=...)`
  paints each view called there with it, as a `@style` of its own would, also
  in a view that is itself under a base; a push over it that gives none keeps
  it (`over`, `Capture.begin_view` in relative_style.py). Choice he did not
  make: the shapes the body itself draws in the block are not repainted (a
  part of a body has no rectangle) and stay on the fills they are drawn on.
- **What is on an inset box ends where the box ends** (2026-12-03). "Let's
  fix the right side clipping issue": a fill that takes no margin of its own,
  a line or a see-through fill across an inset box was moved with it and
  stuck out on its right. In the binding (2.0.16, `RetainedCapture::ends`,
  `place`): a fill's own rectangle and outline take its drawn rectangle
  whether it is a container or not, any other solid shape is cut at the right
  of the nearest level that held it as written, and so are clips and the
  views called there (`remap`). Text is not cut: a glyph is not narrowed.
- **A colour rule is asked for the whole colour, a radius rule for the four corners** (2026-12-04).
  "Do we have to provide one lambda for each rgb channel to do that or can we have a lambda return
  a tuple?" Then: "I want to update background to be a tuple. The current scaler would effectively
  be like passing (1.0, 1.0, 1.0)." On `radius`: "Yes move radius, that's the right idea. I like
  the idea of making parent and delta handle the arithmetic and allow passing a bare tuple." Built
  the same day by Claude (**not reviewed**), meltygui-imgui 2.0.17: a `background` or `radius` rule
  is called once, with `parent` and `delta` a `StyleValue` (core.pyx; three channels, four corners)
  whose `+ - * /` are value by value with a number, a bare tuple or another one, and it answers as
  many values or a number for all (`_style_answer`). A rule written `parent + delta + 0.03` runs
  as it did. A margin rule is asked per side with numbers, as before (`each` in `rule_ask`,
  relative_style.h). Nothing in MeltyGUI changed but the text. Measured per fill in the binding
  (`tests/benchmark_relative_style.py`, before and after): answers kept 482 to 485 and 475 to 487
  ns, answers new 738 to 763 and 741 to 754 ns, asked again 187 to 203 and 151 to 154 ns. Choices
  he did not make, to review:
  - `abs(delta)`, `.clip(low, high)` and truth (false when every value is 0) were added so that
    the rules of `~/Desktop/tile-view/style_demos.py` could be kept; `min(parent, 1.0)`, `max(parent, 0.0)` and
    `<` on a whole colour raise a `TypeError` (`min(parent)` is its smallest channel), and a rule that decides per channel writes it per channel
    (`[... for d in delta]`). The rules there that used them were rewritten.
  - None for one value of an answer leaves that value as written.
  - Not done: a `kind` or `channel` argument for colours; a margin rule's sides together.
- **Fonts load themselves** (2026-12-07). Ahead of relative fonts (planned the same day, not built):
  "I would like to not have to worry about loading fonts at app startup, and I'd like for the
  loading to not slow down the app launch. It should ideally load only the fonts it needs." To the
  plan and its two choices (the code font out of the boot set; a first frame that waits for its
  fonts): "Ok sounds good lets implement it." Built the same day by Claude (**not reviewed**), in
  [fonts.py](../meltygui/core/styling/fonts.py), `warm_start.py`, `Surface._frame` and `app.run`:
  - Boot bakes the UI font alone (DejaVu Sans 18 and its icons). JetBrains Mono 19 is no longer
    baked for every app: any other font is baked the first time a frame asks for it.
  - What an app's first frame drew with is kept in its cache folder (`first-frame-fonts`) and baked
    at its next boot: the fonts it asked for, and each other size or weight of one as
    `NAME@size@weight` (`FontManager.asked`, `expect`). A font the first frame no longer asks for
    leaves the hint; before, every font once loaded stayed in it.
  - A window's first frame that asked for a font not baked yet is drawn and not handed over
    (`Surface.held`, `Melty.post_frame(present=False)`): the next frame bakes it and is the first on
    screen. When that frame asks for another font in turn (a view that draws its next part only
    once a font is there) it is held too, three frames at most (`HOLD_FRAMES` in `surface.py`).
  - A font asked for and not baked asks for one more frame (`FontManager._get`), so an app that
    goes idle after a single wake does not keep drawing without it until its next input.
  - A hint file that cannot be read as text counts as no hint.
  - Legacy code that assumed a baked font, fixed where the change reached it: the text control
    popped a font it had not pushed, and the chat transcript, sidebar and label memos kept sizes
    measured before the bake (they now carry `FontManager.bakes` in their keys).
  - Measured on Hyprland, before and after in turn (`MELTY_BENCH=1`, FPS readout on as by default,
    12 launches each, median). A plain `@gui` app (`examples/gui_todo.py`): fonts 18 and 11 ms,
    first frame on screen at 298 and 279 ms. The editor (`examples/gui_editor.py`): fonts 18 and
    18 ms, first frame at 394 and 402 ms; its font and first frame phases are equal, the 8 ms sit
    in opening the display and importing the code stack, which the change does not touch.
    **A first launch, with no hint, is slower than before** (6 each): the todo 301 and 332 ms,
    the editor 404 and 472 ms, the held frame and the second bake. That holds for every app's
    first launch, since the FPS readout draws with JetBrains Mono 14, which no boot bakes.
    The `@gui` redraw benchmark is unchanged (512 views 4.24 and 4.33 ms before, 4.03 and 4.01 ms
    after), as is a font lookup (456 to 474 and 453 to 487 ns).
  - Not done: a native host (iOS) presents its own drawable, so its first frame is not held; a
    font first asked for after the first frame still shows one frame without it and bakes the
    whole atlas again (a code view opened later in an app whose first frame had none: before,
    that font was always there); a `FontSpec` that is no size of a `Font` member is not kept.
- **A font is relative to the font around it** (2026-12-07). To the interface of the plan
  (`style(font_size=16)`, `style(font_size=lambda parent, delta: parent + delta - 1)`,
  `with style(font_size=lambda parent: parent + 2):`, `style(weight=...)` the same way; `parent` the size
  in force around it as styled, `delta` how much larger the code wrote this font; asked where a
  font comes into force: a view beginning, a style block opening, `imgui.push_font`; a number is
  the size and pushed fonts keep their offset): "Lets get the interface built and everything
  hooked up." Built the same day by Claude (**not reviewed**), meltygui-imgui 2.0.18, with the
  plan's four recommendations: levels are views, blocks and pushes, not fills; `weight` is built;
  the common views lay out from the line height; the cost of a new size was measured and no
  mechanism was added for it.
  - The binding keeps a stack of font levels per recorded view and swaps the font in
    `ImGui::PushFont` (`FontRun`, relative_style.h), so ImGui lays out with the font it draws.
    [relative_style.py](../meltygui/core/styling/relative_style.py) finds the rule like a margin
    and tells it as each run begins (`refont`) and where a block opens or closes (`fonts`,
    `font_open`, `font_close`). `FontManager.tell` gives the binding the fonts of each bake and
    `FontManager.sized` the font of a family at a size and weight
    ([fonts.py](../meltygui/core/styling/fonts.py)): the nearest half point and native face, baked
    before the next frame when it is not there, and in the first frame's hint.
  - The common views measure their rows from the font they are drawn with (`row()` in
    value_view.py, `pitch()` in dict_view.py): value, bool, int, float, str, button, enum,
    dropdown, context menu, dict, function and colour picker. The value views, the button, the
    enum, the dropdown and the colour chip now wrap their height by default (`height=None`).
  - Seen on an agent desktop (native Wayland, OpenGL, 3840x2160): the four forms nested, in
    `melty_window=True` windows, in an `@os_window` root and from `~/Desktop/cleanslate/style_font_demo.py`;
    text, buttons, inputs and dict rows fit from 10 to 37 points; a floating window under a font
    moves with a left drag, resizes with a right drag and comes back where it was after a restart;
    sessions saved before the change load (`draw_any_demo.py`, `style_margin_demo.py`); no body
    ran twice in a frame and none ran when idle; a second launch draws its first frame with the
    styled sizes.
  - Fixed on the way, in the font manager: the hinting pass of a bake found its glyph rects with
    frames of the app's own ImGui context, which ended the widget being held (a slider dragged
    while its value sizes text stopped following the pointer). It now uses a context of its own
    on the same atlas (`_probe_glyph_rects`).
  - Measured. `@gui` redraw (`tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600`,
    two runs each, mean ms): 512 views 3.76 and 3.83 before, 3.96 and 3.85 after; 341 views 2.60
    and 2.59 before, 2.68 and 2.70 after; unchanged frames 0.33 before and after. A `push_font`
    with its pop in a recorded view (binding, `tests/benchmark_relative_style.py`): 36 ns with no
    font rule, 64 to 82 ns with a rule whose answer is known, 180 to 210 ns when the rule is asked.
    **A new size is slow**: it bakes the whole atlas again. In the demo, dragging its size slider
    (frame times are the bake, the views themselves stay at 2 to 4 ms): 0.5 s a step with 9 to 15
    sizes alive, 0.8 to 0.9 s with 17 to 24, 1.6 to 2.3 s with 27 to 36; 0.3 to 0.5 s when the
    hinted atlas is already in the cache folder. At pixel scale 1 in the test context: 16 ms for
    the first new size and about 10 ms more for each size alive. Each bake also leaves a hinted
    copy of the atlas in `~/.cache/<app_id>/` (64 to 268 MB each, never removed: two short drags
    left 0.97 and 1.8 GB). Bug `d0da9dc04a33` has the numbers and the ways out; none was chosen.
  - Choices he did not make, to review:
    - A number is the size of the view it is written above (or of a block's text, or of a view
      called under it outside any view): the views inside keep the font around them, as a pushed
      font keeps its offset. A rule is every view's under the style.
    - `parent` is the rule's own answer (4 to 96 points, 100 to 900), not the half point or the
      native face it was drawn with. A rule that answers None leaves the font as written.
    - Until a size is baked its text is drawn with the nearest baked size of the same face.
    - A font the font manager did not bake (one an app added to the atlas itself) is pushed as written.
    - `dict_view.branch` no longer draws its label (the collection paints it), `dict_view.GAP`
      is 2 and `color_picker_view.LINE` became `SPACE`: rows are the line plus their room.
    - A context menu is measured when it is shown, with the font in force where it was declared.
  - Second pass, the same day, on what the tester (GPT-6.2 Sol, real windows) found; a
    regression test for each in [test_relative_style.py](../tests/test_relative_style.py):
    - A font in a root that runs on every frame (`use_cache=False`) was ignored when the app
      had no other style, a block's and a number above the root alike. Such a root is no view,
      so nothing recorded its text: the font is now pushed for its body (`Levels.enter`,
      `style.push` outside a view, the binding's `open_style_font`), and the views called
      there begin with it.
    - A lone block in a cached view drew its first frames with the UI font. Its first run now
      asks for the block's sizes, so the surface holds that frame until they are baked.
    - A bake ran views twice in a frame (a slider dragged while it sizes text; also a window
      resize in the frame after a bake, bug `13ad3c815f11`). A bake and an edited rule no
      longer mark every view ahead of the host's tree: they count an epoch that is part of
      every view call, so each view runs once, where it is declared (`RetainedGui._renew`).
    - A view drew with another font alone than under its caller, and did not run when the font
      around it changed (an outer rule back at a baked size, `imgui.push_font` in the caller).
      The font in force at a view call is now part of the call: a view called under another
      one runs again, one called under the same one does not, and a run alone begins with it
      (`Levels.letter`, the binding's `style_font` and `DrawCapture.around`). In every app,
      with a style or none: in one with none, a dict under `imgui.push_font` of a 24 point
      font drew one of its values at the UI font (the row ran alone), and now has all of them
      and its rows at 24 points. The read is 34 ns a call (the binding keeps its last answer).
    - A dict under a rule that grows each view (`parent + 24`) cut its fields. A row is now as
      high as the larger of the key's line and the value view's, asked ahead of the call
      (`value_view.row(1)`, `dict_view.pitch(1)`, the binding's `style_font_inside`).
      Superseded 2026-12-09: views do not anticipate the styling system (below).
    - A size or weight out of range was a `TypeError` when written and the nearest in range
      when a rule answered it. Both are the nearest in range now (4 to 96 points, 100 to 900);
      only what is no number is a `TypeError`.
    - Input and a source edit in one frame ran a body three times (the pointer moved onto a
      cached button, its font rule hotswapped right after: the input run, the run of the
      replaced code in the flush ahead of the tree, and the tree's for the new rules; the
      same for a `background`, `radius` or `margin` rule). No body runs twice in such a
      frame now. Rules are looked at where the frame's input pass begins, so an edit before
      it runs the view once, in the input pass, as edited. An edit that lands later in the
      frame is the next frame's for a view that already ran: the run before the edit cannot
      be undone, so the frame has the view as it was and the next has it as edited
      (`RetainedGui._renew`, `_edited`, `marked`). The same place now swaps the recorders an
      app's first style block asks for: a view the next frame's input ran was run again by
      the tree (as old as `Levels.held`). Measured after it: 512 views 3.66 and 3.81,
      unchanged frames 0.32 and 0.33; a frame whose input runs a view 255 microseconds
      before and after, the run in the input pass in all 3000 frames.
    - Measured after it (the same benchmark, two runs, mean ms): 512 views 3.92 and 3.93 (3.76
      and 3.83 as committed, 3.96 and 3.85 after the first pass), 341 views 2.64 and 2.57,
      a redraw of the parent alone 1.72 and 1.73 (1.62 and 1.68), unchanged frames 0.33. In
      an app with a style: 512 views 4.28 and 4.10. With the font read taken out, in the same
      session (three runs each): 3.76, 3.66, 3.68 without it and 3.79, 3.78, 3.60 with it.
  - Not done: a dict's rows are all one height, so a value view that pushes a larger font in its
    body, or has a `@style` of its own, is cut at the row; a popup sized for its caller (a
    dropdown's list, the colour picker's, the function view's dict) is measured with the
    caller's font; sizes worked out at import (`color_picker_view.extent`) are those of the UI
    font.
- **The typeface is relative too, and text sits on stops** (2026-12-08). "I'd like to make
  typeface relative as well. I'd like to have the type face change dynamically with depth. The
  idea is to make header, sub heading body, etc live on a continuum. I'd want to be able to set
  the values once and [have] full control over the look of the text using the styles." To the
  interface below: "Yeah i'm good with that. let's try it with the level system".
  - **Decided.** You write the stops once, and text sits at a place on them that moves with
    depth ([the guide](GUI_VIEW_GUIDE.md#10-drawing), `style(font=, level=)`):
    `@style(font=['Playfair', 'DejaVu Sans', 'JetBrains Mono'], font_size=[32, 22, 16, 13],
    weight=[700, 600, 400])` above the app, heading end first, and no font code in the views.
    - A list is the stops. `font`, `font_size` and `weight` each take a list as well as what they
      took; the lists can differ in length, a shorter one holds its last value. A property
      given as a number or a rule stays independent of the level.
    - `level` is the place on the stops, relative like `font_size`: a number is the place, a rule
      moves from the place around it (`lambda parent: parent - 1` is one stop toward the
      heading). Without it each view steps one stop. Depth is the view nesting: a view
      beginning steps; a block or a `push_font` without `level=` keeps the place. Place 0 is
      where the stops are written: the decorated view's own text, or a block's own text.
    - Between stops size and weight blend linearly (the weight then draws with the nearest
      native face); the typeface switches at the midpoint. The place is held within the stops.
    - `font` alone works without stops: a name, or a rule that sees the family around it.
    - A name is looked up in the shipped fonts first, then as a file path, then in the
      system's fonts, and baked on first use, with nothing to register at startup.
  - **Built** in `meltygui-imgui` 2.0.19 (`FontRules`, `FontRun::entered`, `font_stop` in
    `relative_style.h`), [relative_style.py](../meltygui/core/styling/relative_style.py)
    (`place`, `found`, `facing`) and [fonts.py](../meltygui/core/styling/fonts.py) (`Named`,
    `family`, `seek`, `lookup`, `readable`); how it works is in [GUI_PROTOTYPE.md](GUI_PROTOTYPE.md#levels-stylelevel-and-stylefont).
    The demo is `~/Desktop/cleanslate/style_level_demo.py`.
  - **Choices he did not make, to review:**
    - A font the code pushes in another typeface (the code font, icons) keeps its typeface
      under a face that is a name or stops, as a pushed size keeps its offset under a number.
      A pushed font of the typeface around takes the styled family and keeps its size offset.
    - A name that resolves to nothing draws with the family around it and says so once
      (`FontManager: no font named ...`), without ending the app. A file that is no font is
      such a name, as is a face whose file goes or is replaced while the app runs.
    - A number `level` or a name `font` is the text of the view or block it is written for;
      the views inside step on from it, or keep the family around them (as a number `font_size`).
      Stops and rules are inherited by the views inside.
    - A `level` rule written beside the stops moves the views inside, not the view that writes
      them: that view's own text is at 0.
    - One place for all three lists, held within the longest.
    - A `level` rule is asked as a view begins and as the block that gives it opens, never for
      a `push_font`. A view called in a block with a rule is asked again from the block's
      place, so `with style(level=lambda parent: parent):` keeps the views called in it on the
      stop of the text around them.
    - Every view steps, the common ones too, counted from the body that calls them. Where
      that body's own text is at place 1: a button's label is at 2, a dict's keys are at 2
      (the dict is one view) and its values at 3 (each value is a view the dict calls). So a
      dict's values are one stop past the dict's keys and two past the text of the dict's
      caller. A dict inside a dict steps the same way from the dict around it.
    - A face rule is given and answers names: `parent` is the family around, `delta` the
      family as written; None is as written.
    - The shipped names are 'DejaVu Sans' and 'JetBrains Mono' (case and spacing ignored). A
      file path is one face, taken for regular. Of a system family the upright faces of normal
      width are used, the first font of a collection, a variable font at its default. Icons
      merge into each at the UI ratio.
    - A name is looked up on a thread of its own (`fc-list`, 8 to 18 ms beside the boot
      bake), from the boot bake on, so the hint has its say first. The answer is kept for the
      process and, with its files, in the first frame's font hint: a launch whose hint names
      the family and whose files are still fonts starts no lookup at all and no process.
      **The answer is refreshed** when the hint does not answer: no hint (first launch,
      `MELTY_COLD=1`, a cleared cache), a family the last first frame did not draw, a hinted
      file that is gone or no font any more, and while the app runs when a bake finds a
      face's file gone or replaced. **It is not refreshed** while the hinted files stay: a
      weight installed later, or a family moved to other files beside the old ones, is seen
      by the next launch without the hint. A first frame that drew with a name still looked
      up is not shown.
    - A list of one value is valid stops. An empty list is a `TypeError`.
    - A rule that reads a live value follows it when the view holding the rule runs (as for
      `font_size`): pass the value to that view.
  - **Numbers** (agent desktop, native Wayland, OpenGL, 3840x2160; mean ms).
    - Redraw (`tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600`, one
      session, two runs each): 512 views 4.15 and 4.15 before, 4.08 and 4.15 after; 341 views
      2.92 and 2.73 before, 2.72 and 2.65 after; the parent alone 1.87 and 1.80 before, 1.83
      and 1.80 after; unchanged frames 0.34 before and after.
    - `push_font` with its pop (binding, `tests/benchmark_relative_style.py`, two runs): no
      rule 37.0 and 36.2 ns before, 35.6 and 36.4 after; a rule whose answer is known 63.9 and
      65.2 before, 68.0 and 68.8 after; a rule that is asked 200 before, 190 to 200 after; on
      stops 63.4 and 63.8.
    - Launch of an app with the four stops above and a serif of the system as the first face
      (ten fonts with their icons): cold, the first frame is shown 567 ms after the launcher
      starts, 295 ms after its window exists (one bake of 44 ms inside 172 ms between the
      frame that was held and the one shown); warm 393 and 367 ms, 36 and 37 ms after the
      window exists, with one bake of 46 and 48 ms at boot and none after. The same app with
      no style: 250 ms cold and warm, 9 ms of bake.
    - A fractional `level` driven by a slider: each new place is one bake of the whole atlas,
      and the atlas only grows. Dragging the demo's `step` across its range for 20 s made 19
      bakes; the time between two frames went from 192 ms (12 fonts in the atlas) over 448 ms
      (30) and 819 ms (48) to 1.95 s (81). Not mitigated; bug `d0da9dc04a33` has the table.
  - **Fixed after the tester's pass in real windows** (2026-12-08; each with a test that
    failed first).
    - *A gallery whose column widths follow the root never settled* (overlapping controls,
      double render marks, drawing past 4,000 frames with no input). Not the fonts: the
      solver tied every top-level view that has a solver frame to both edges of the OS
      window, as "the root that fills the surface". Under an immediate root
      (`use_cache=False`) every view its body calls is top level, and a `draw_tiles` inside
      one gives it a frame, so four columns were each told to fill the window and the solver
      rewrote the widths their caller gave them, every frame. It began once the caller moved
      them (a width that follows the root). The code before relative fonts loops the same
      way with no style at all. Now a view an immediate root places is tied to the window
      only along an axis it fills as placed, and is let go when its caller places it anew
      (`NativeCollision.hosted`, `loose`). A root that is a view fills the surface as before,
      and one tiles view over the whole window of an immediate root still moves the window's
      edge with a divider and follows a window resize.
    - *A view with a live widget ran twice in a frame that resized the window.* The input
      pass ran it at the old size, the tree ran its caller for the new size and the view
      again. A frame with a new window size and no button pressed or released now runs what
      the input woke with the tree (`process_host_input` answers whether its flush was left
      out).
    - *A view the input pass ran was run again in the tree when the block around its call
      changed in that frame* (22 pt, then 16 pt). It and the views inside it now run in the
      next frame (`Levels.again`), as for a rule that answers anew: the stated trade of one
      frame holds for blocks too.
    - *A file that is no font ended the app* in the atlas build. A face's file is now read
      for what the rasterizer needs (`fonts.readable`: the table directory, once per change
      of the file) where the name is looked up, where the hint is read and before each bake.
      One that fails is a name with no font; a face lost while the app runs leaves the atlas
      at the next bake and its name is looked up again.
    - *A warm launch still started `fc-list`.* See the lookup above.
    - Red marks on a tile's views right after picking a look: every pick in a tile's
      dropdown runs the picked view twice in that frame, for looks with and without stops
      and on the code before this work. It is bug `64c314dbf1f5`, not a font case.
    - Numbers after these (same desktop, one session, two runs each, mean ms). Redraw: 512
      views 3.97 and 4.14 on the committed code, 3.67 and 3.91 now (p95 4.55 and 5.18); 341
      views 2.71 and 2.70, now 2.69 and 2.60; the parent alone 1.79 and 1.84, now 1.60 and
      1.73; unchanged frames 0.32 to 0.34 both. `push_font` with its pop (the binding is as
      it was): no rule 36 and 31 ns, a known answer 68, a rule that is asked 180 to 210, on
      stops 63. Launch of the four stops app, three each: warm 367, 348 and 372 ms with no
      lookup and no process (377, 369, 357 with the lookup), cold 572, 569 and 562 ms (562,
      552, 576), shown at its second draw as before; the lookup, now beside the boot bake,
      takes 17 to 18 ms there.
  - **Stands as it is.**
    - With the lookup made slow on purpose a cold launch shows its fourth draw with the
      fallback family while the answer is still on its way: `HOLD_FRAMES` holds three frames
      at most, by design.
    - A rule that raises or answers the wrong type still ends the app, as every style rule
      does.
    - A press or release in a frame that also resizes the window still runs in the input
      pass.
  - **Not done.** macOS and iOS have no fontconfig: there a name is a shipped font or a file
    path, and a system name draws with the family around it. Italic faces cannot be chosen, a
    collection gives its first font, a variable font its default instance, a file path one
    weight. A view the frame's input ran draws with its old font for one more frame when its
    caller changes the font in that frame. The limits of the fonts above stand.
- **A new font size draws at once, in grey, while its atlas bakes** (2026-12-09). After a review of
  how a live edit of a font rule feels (each new size froze the app for the whole bake; bug
  `d0da9dc04a33`), Lukas asked for "realtime temporary rendering using the original fonts, with
  your changes like greyscale bitmaps to avoid hinting issues": the nearest baked bitmap scaled to
  the new size as a placeholder, with the real metrics, drawn grey, while the atlas bakes off the
  render thread, hinted in C++, with no atlas copy on disk. Prototyped by Claude in the worktrees
  `~/Desktop/meltygui-fonts` and `~/Desktop/meltygui-imgui-fonts` (**not reviewed**); how it works
  is in [GUI_PROTOTYPE.md](GUI_PROTOTYPE.md) ("A new size draws at once").
- **Every face and weight is there for the first frame; its other sizes stand in** (2026-12-09).
  Asked whether the stand-ins could shorten a launch, Lukas: "I would want both faces and weights.
  idea would be that fonts may look pixelated on the first few frames during font atlas load but
  they won't change style." Before the first frame the atlas holds one size of each face and
  weight (each a font file of its own, with the letters and icons it is baked with) that the
  app's last first frame drew with; its other sizes
  bake beside the launch and stand in, grey, until they arrive. A face or weight the first frame
  asks for that the atlas has not got holds that frame for a bake of one size of it, as every new
  font held it before.
- **Size and weight follow nested fills** (2026-12-12). Lukas approved the existing
  `style(font_size=..., weight=...)` interface. A number sets a value, a rule adjusts
  `parent` with an optional written `delta`, and lists step together and hold their last
  entries. Opaque rectangles inside a view count, including nested dictionary boxes.
  Keep bare text working in a block such as `with style(font_size=24, weight=700)`, along
  with decorators and `inside` selectors. Keep the fast path for ordinary drawing.
  The first stage changes glyphs within fills. Growing boxes and moving later rows
  remain separate work under the layout requirements below.
- **A level is a scope of the clip and ID stack, for every attribute** (2026-12-09). Asked where
  the font that changes with each nested dict stood, Lukas: "it should work exactly like corner
  radius works. we don't need a new way to do this, it should use the push clip push id like the
  rest of the attributes." Told that radius finds its level as the last fill drawn that holds a
  shape (meltygui-imgui: `Style::under`), not from the clip stack: "no radius was built wrong
  without my input apparently." The levels he asked for on 2026-11-30 ("push clip pop clip gives
  us the view hierarchy and current depth") were replaced by fill containment in the second
  attempt (2026-12-01) without his decision, and background, radius, outline and margin are
  built on that; the margin's own "We use push clip to determine where we are in the view stack"
  (2026-12-03) was set aside the same way. "Shapes inside one view are levels too" in his review
  of 2026-12-01 above is Claude's reading of "There is no gap in the theming lab", not his words.
  Not rebuilt. The design that tried to (levels from runs of pushes) was a failed experiment and
  is archived, as the next entry says: nothing is rebuilt from this entry without his word.
- **The level design of 2026-12-09 was a failed experiment and is archived** (2026-12-11). "Can
  you move the levels v7 stuff to an archive, I don't want agents accidentally stumbling on it,
  that was a failed experiment." What a level was to be (a run of pushes), `StyleFlags`, the
  versions 1 to 7 of the design with their numbered questions, and the build that was set aside
  on 2026-12-10 are in [archive/STYLE_LEVELS_V7.md](archive/STYLE_LEVELS_V7.md) as they stood
  here, and the branches that hold the build are `archive/style-levels-v7` in both
  repositories. Nothing in it is a requirement and nothing is built from it: a level is an
  opaque fill, as the code has it. What he said in those days about views and the styling
  system at large is kept in the entries that follow, in his words.
- **One update rule for visual hierarchy experiments** (2026-12-14). Treat the first layout
  as a change from an empty layout. Use the same rules for subsequent changes so small
  content edits can preserve unaffected groups. Explore repetition along an axis as evidence
  for implied rectangles, including in text alone.
- **First visual hierarchy prototype** (2026-12-14). Use the same grouping rules in
  Melty styling and the offline test candidate. Try inward margins on fixed painted
  content, including the conversations in the wrapped Entry Points app.
- **Draw the visual hierarchy as rectangles** (2026-12-14). Lukas wants to see which
  groups receive a margin while adjusting the left and top sides in wrapped Entry Points.
- **Margins must account for siblings** (2026-12-14). After trying the visual hierarchy
  prototype, Lukas clarified that keeping a parent's bounds fixed must still allow a
  margin to push following siblings. Shrinking each painted group in place misses this.
- **Deduplicate shared visual edges** (2026-12-14). In wrapped Entry Points, the green
  box has one visible right edge at zero margin. Adjusting the right margin should keep
  that edge together when multiple nested scopes describe it.
- **Try shared boundaries and sibling layout** (2026-12-14). Count aligned edges
  on each side independently using the geometry before margins. Use the detected
  sequence direction to place neighbouring groups.
- **Small controls** (2026-12-14). Keep the existing treatment of margins on icons
  and small buttons pending discussion of how they should participate.
- **Custom widgets travel together** (2026-12-14). The usage pie in Entry Points
  should follow its metadata line with its sectors attached, including when a
  margin moves the line farther than the surrounding card.
- **Layout dependencies** (2026-12-14). Keep the visual hierarchy for grouping.
  Explore automatic differentiation to determine how a change in a measurement
  moves parent edges and siblings. The [current recorder](GUI_LAYOUT_AD.md#what-the-recorder-keeps)
  spans Python and the ImGui binding. The [next experiments](GUI_STYLING_EXPERIMENTS.md)
  compare its coverage with the needs of relative styling. The long-term
  implementation remains open.
- **Layout recorder experiment** (2026-12-14). Opt in to record selected
  measurements at the Python and ImGui boundary. Inspect signed responses on
  original geometry in one submission, without probing by rerunning views or
  changing placement. See [the example](../examples/layout_derivatives.py).
- **Replay layout constraints** (2026-12-14). Prototype sweeping measurements
  from small to large and through a collapse. Keep alternate constraints in
  one recording and inspect relative responses at each configuration, including
  when two siblings exchange control of the wrapping parent.
- **Independent measurements** (2026-12-14). Prototype tracing a drawing
  function backwards from geometry and decisions. Explore branch boundaries
  with the recorder and use pivoted QR and SVD to find representative inputs
  across configurations. Keep the original source identities.
- **Measurements across helpers** (2026-12-14). Follow independent layout
  measurements between Python functions. Start with the shared conversation
  height used while measuring a panel and later drawing its rows. Build a
  usable opt-in path for integration in MeltyGUI.
- **Inverse layout** (2026-12-14). Connect visual ownership to measured
  responses. Try finding which measurements implement the requested margin
  or size change from the selected group and its neighbours, without a
  hand-written mapping from each measurement to a row.
- **Measured relative margins** (2026-12-14). Use the visual hierarchy and
  inverse layout behind ordinary relative styles. Apply verified margins
  through the original drawing path, preserving input, wrapping and spacing
  at the next sibling. Keep native placement for unsupported layouts.
- **Geometry updates** (2026-12-14). Keep Python AST processing out of
  view rendering. Use Source's Rust scanner for layout analysis. Try local
  additive offsets at geometric expressions, including implicit spacing.
  Equivalent measurements can share one representative.
- **Embedded applications** (2026-12-14). Apply ordinary signed margins to
  the unmodified Entry Points conversation list and repository panels.
  Follow local geometry through complex drawing code without rerunning
  event handling or exposing measurement objects to application state.
- **Derivative visualization** (2026-12-14). Select one degree of freedom
  and color each edge by its signed derivative. Keep the first version to
  one direction at a time.
- **Joint layout** (2026-12-14). Solve changes on both axes together.
  Recover which edges stay anchored and how siblings share available
  space, including unequal and fractional responses.
- **The whole system before coverage** (2026-12-15). The goal of the layout
  work is generality, beyond Entry Points. The order is Astra's roadmap:
  construct the full system first and keep code complexity low while doing
  it. "I like to build the house first before painting the mailbox."
- **Shared layout representation** (2026-12-15). Establish a common
  representation for visual groups, measurements and edge responses before
  adding more layout cases. Use inferred containment first to check a proposed
  placement. The hierarchy alone cannot tell us which edge will move.

<a id="local-style-decisions"></a>

- **Style existing views as written** (2026-12-17). Styles must work on
  messy views that follow none of our `@gui` best practices. Neither the
  input view nor the styled result has to put the filling control last.
  The style author can choose the arrangement independently of the view’s
  call order. [Draw-list reordering](EXPERIMENT_IDEAS.md#reorder-controls-through-a-style)
  remains an experiment.
- **Modifying a view** (2026-12-16). Keep automatic differentiation for
  editing views and separate it from ordinary style application. Lukas
  wants to try baking a style into the original code so the view keeps
  the result after the style is removed.
- **Testing relative styles** (2026-12-16). Prefer checks of what an
  author can see, edit and reverse across implementations. Keep useful
  engine-specific checks separate in [style comparisons](DEVELOPMENT.md#comparing-relative-styles).
- **Order of scopes** (2026-12-16). A view's `@style` acts like a block
  inside its caller's style. Under `style(radius=10)`, a decorated view
  with `radius=lambda: 4` sets the radius to 4.
- **Simple participation rules** (2026-12-16). Prefer a few consistent
  rules for which elements participate. Let authors use styles to decide
  what looks right, including when a result surprises them.
- **How far an edit travels** (2026-12-16). Carry relative changes as far
  as the connected layout allows. A larger label can push a column, its
  neighbors and the native window edge. Keep going until a real limit,
  such as the edge of the display. Crossing a view or window boundary
  alone is no reason to switch to absolute placement. Follow shared layout
  edges to the containing native window. Mere contact with an independent
  window creates no [layout connection](WINDOW_COLLISION_COLUMNS.md#window-to-window-collisions-native-containment-only).
- **When contained windows cannot fit** (2026-12-16). Once movable edges
  have exhausted the available room, Lukas favors allowing overlap or
  clipping so the author can keep editing and reverse the gesture. The
  choice between those approximations remains open.
- **Local defaults** (2026-12-16). An omitted attribute keeps what the
  local scope received. An explicit rule can preserve a relationship or
  replace it. A wrapped view may have less information than its caller.
  It need not reconstruct values from outside the scope or enforce a
  separate idea of visual harmony.
- **Power in everyday use** (2026-12-15). Design for developers shaping
  their own tools. Favor the range and speed of edits they can make with
  practice, even when the more powerful interaction takes longer to learn.
  Judge experiments by what becomes possible or practical to do.
- **Edit the application from either side** (2026-12-15). Build on the
  source editing workflow in the earlier `@render_func` inspector. In `@gui`,
  start from a rendered property, follow its inputs back to an editable
  source and let the developer change it. Use automatic differentiation
  to explore what each numeric input affects. Code edits flow back to
  the running UI. `@save(to_code=True)`, the Rust editor, `Source.tree`
  and `draw_any` are central to this workflow. See the
  [live editing loop](GUI_STYLING_TRIALS.md#live-editing-loop).
- **Generalize `locate`** (2026-12-15). The goal is to style raw ImGui
  calls and unannotated render functions and edit the values that drive
  them right at the widget, wherever the app keeps those values. Moving a
  value should require no new framework code for that storage pattern.
  See the [live editing loop](GUI_STYLING_TRIALS.md#live-editing-loop).
- **Locality and relativity** (2026-12-15). A right-click brings a widget’s
  inputs to the widget. “Immutability is relative to the context it’s
  displayed in.” Keep the UI structure and gesture the same. In safe
  mode a resize respects a constant in code. In Dangerous mode the
  same resize can edit that constant at its source.
- **Dangerous mode** (2026-12-15). Lukas wants the running UI to serve as
  its own design editor. In this mode the usual drag edits a fixed column’s
  width directly in code. When a minimum limits an adjustable value, keep
  dragging to edit both the value and its minimum in the same gesture.
  See the [proposed comparison](GUI_STYLING_TRIALS.md#dangerous-mode).
- **Keep the full range of edits** (2026-12-15). The developer using the
  tool designs it by changing a style and watching the live result. A small
  gesture should be able to rearrange the entire UI at 120 fps. Preserve
  transformation coverage. When an exact solution fails, try a useful
  approximation before limiting an edit. Make the range easy to explore,
  reverse and refine. The developer chooses which
  relationships to keep and how simple or complex the style should be.
- **Question to explore** (2026-12-15). Use the continuous, reversible
  drag in `draw_tiles` as a reference for [style edits across nested layouts](GUI_STYLING_TRIALS.md#how-far-can-one-style-edit-travel).
  Explore whether the collision system can carry a style change beyond
  a local limit. The implementation and reach of the edit remain open.
- **Two waves of live comparisons** (2026-12-15). Keep all twelve original
  assignments. Try relative dimensions, widget visibility and branching,
  and procedural texture mixing alongside one original favorite first.
  Follow with the remaining original comparisons. The [plan](GUI_STYLING_TRIALS.md)
  selects Fit for wave one. Lukas wants to compare worktrees with the same
  test script. The experiments are proposals.
- **Relative width and height** (2026-12-15). Try the same style interface
  as other attributes on both axes. A zero offset keeps the size. Use
  `None` for wrap children and `1e8` or the existing large-number convention
  for fill parent. An omitted style leaves the existing request alone.
- **Widget visibility and branching** (2026-12-15). Explore how a style can
  hide a widget, inject an expand/collapse control around content, or keep
  an existing branch always expanded or always collapsed. Compare the
  interfaces before choosing names or how a forced state is presented.
- **Review context** (2026-12-15). The [experiment plan](GUI_STYLING_TRIALS.md#what-should-stay-recognizable)
  discusses recognizability alongside the other design goals. Its examples
  illustrate the motivation and leave the visual choices to the style author.
- **What makes styling successful** (2026-12-15). Make it easy to get from
  an existing design to the one the user wants through a simple, flexible,
  consistent interface. Lukas built the test layouts primarily to watch
  styles change. Judge how smoothly and elegantly the UI responds throughout
  an edit. Keep heuristics simple. Use differentiation to improve the edit
  or diagnose a problem. An edit can succeed even when the math is approximate.
- **Where the design happens** (2026-12-15). Use the existing UI as the
  starting point for design through styles. Keep participation rules simple
  and let local lambdas express choices such as preserving tight spacing.
  A neutral offset preserves the starting values. See the
  [local style rules](GUI_STYLING_REVIEW.md#local-style-rules).
- **How far to infer layout** (2026-12-15). Infer enough structure for
  styles to feel reasonable, edits to have predictable effects and layouts
  to stay consistent across frames. Several groupings can work equally well.
  Exact recovery of the author's hierarchy or intent is unnecessary. Use
  [observable behavior](GUI_STYLING_REVIEW.md#how-far-to-infer-layout)
  to decide when further inference is worthwhile.
- **Style participation and composition** (2026-12-15). Treat an inferred
  paragraph rectangle like a drawn rectangle, including for backgrounds.
  Prefer simple participation rules and let style lambdas express design
  choices, including scaling existing margins by a percentage.
- **Shared margins** (2026-12-15). Measure an ambiguous gap between siblings
  once. For a 12 px gap, the first view's trailing margin and the next view's
  leading margin each read as 6 px in their style lambdas. Define explicitly
  where the combined change is applied so layout counts the gap once.
  Keep the two contributions through successive layers. Clearing the first
  6 px and doubling the second gives 0 + 12 px. How to distinguish padding
  from centering or extra hit area at a parent edge remains open.
- **Local style rules** (2026-12-15). Keep style lambdas focused on the
  element and its immediate surroundings as they enter each style layer.
  Leave `original` out of the proposed lambda inputs. Each layer works from the local
  relationships produced by the preceding layer.
- **Depth in style lambdas** (2026-12-15). Leave `depth` out of the proposed
  lambda inputs too. A rule should work from local relationships wherever
  the element appears. This revises the earlier preference to expose
  `depth` to margin rules. Existing margin rules still accept `depth`.
  Level-based formatting remains part of the goal.
- **Relative values across layers** (2026-12-15). Leave `current` out of
  style lambdas. For additive properties, `parent` is the parent's resolved
  value in this layer. Compute `delta` as child minus parent at layer entry.
  Returning `parent + delta` preserves that relationship. Recompute the
  differences from each layer's results before the [next layer](GUI_STYLING_REVIEW.md#relative-values-across-layers).

- **Nothing in the relative style system is frozen** (2026-12-09). "don't worry about today's
  look. everything we are doing and have done up to this point is prototyping. nothing is
  frozen."
- **`to_code` stays as it is** (2026-12-09). "don't change to_code. I brought it up to align us
  on the design and principals of the framework. I'm aware of the edge cases. to_code is meant
  as an alternative to editing code in a text editor. It's inherently unsafe and meant to be."
  Writing into site-packages from a wheel "is intended behavior for now"; "to_code will
  eventually be smart enough to open pr's against meltygui on github but not yet."
- **Source tree edits update live saved fields** (2026-12-12). Editing a literal field through
  `draw_any(Source(StyleParams).tree)` updates the same `@save(to_code=True)` class before
  the following `with style(...)` reads it, without reloading the module.
  An edit inside a collection or constructor rebuilds the enclosing field from its current
  expression, as if that assignment ran again (2026-12-12). This includes nested classes
  and plain classes opened with `Source(cls)`. Other assignments keep their live values.
- **What a `@save` class holds is not compared deeply** (2026-12-09). "for now tuples are fine,
  direct comparison of object ids is fine as well ... what's not fine is a deep recursive loop
  over large objects for comparison purposes". Long term "I want this pattern to work
  seamlessly": `@save(to_code=True) class Flags: some_options = [1,2,3]`, a list edited in
  place or in the source and seen by what reads it. Filed as bug e2f5981de65d.
- **`draw_any` knows nothing of the styling system** (2026-12-09). "draw any should have no
  knowledge of the styling system." Confirmed, and said what it is for (2026-12-11): "draw any
  should have no knowledge of the styling system is a good rule I think. The rule is meant to
  ensure views don't need to have knowledge of the styling system. Its more that the styling
  system should work on views that no nothing about the styling system." So the test of a
  styling feature is a view written with no thought of it: what the styles need they take
  from what any view does anyway (the views it calls, with their values, names and keys, and
  what it draws), never from something a view does for their sake.
- **Views do not anticipate the styling system** (2026-12-09). "it's not the job of the views to
  anticipate what the styling system might do. Views are simple and they draw how they want
  to draw using imgui. Its the styling systems job to change the look and feel while breaking
  as little as possible." This supersedes rows "asked ahead of the call" (`value_view.row(1)`,
  `dict_view.pitch(1)`, `style_font_inside`) in the 2026-12-07 font entry. (They are still in
  the code: the build that took them out is the one that was set aside.)
  - `style_font_inside` is removed with every view that predicts a child's font
    (`value_view.row(1)`, `dict_view.pitch(1)` and the others): "agreed".
  - A test that fails when a common view talks to the styling system: "don't do that."
- **A class is a live style** (2026-12-14). Lukas wants `style(EntryStyle)`
  to read matching class attributes. A plain assignment such as
  `EntryStyle.radius = 5` updates blocks, stored styles and decorated views.
  Plain classes work too. Persistence and hot swapping are independent.
- **Numeric styles are signed offsets** (2026-12-14). Lukas chose 10, 8, 6
  for radii written 8, 6, 4 under one `style(radius=2)`. Zero leaves the design
  alone. Explicit nested scopes add. Each numeric stop offsets its own original
  value. A rule returns the result directly, so `lambda: 2` fixes it and
  `lambda parent, delta: parent + delta + 2` compounds. Keep signed values
  through inheritance and interpolation. Constrain only the renderer's inputs.
  This supersedes the earlier starting values and nonnegative input limits.
- **Negative margins change layout** (2026-12-14). Lukas approved reducing
  the gap between adjacent items through zero into overlap. Keep their full
  size and the enclosing viewport clip. Expand boxes sideways into available
  room, move following rows by the signed amount and hit the frontmost
  item. Repeated frames with the same inputs must settle.
- **Input follows signed margins** (2026-12-14). Lukas found the fields
  in Tile View's `entry_point_wrapped_minimal.py` uneditable. A small mark
  over a view's corner must not restrict that view's input. Keep hover,
  clicks and drags aligned with the pixels in hosted ImGui windows too.
- **Measure labels in the font they draw with** (2026-12-14). Lukas asked
  to fix the cropped keys and fields and overlapping enum labels seen while
  dragging Font size in the theming lab. Resolve metrics before assigning row
  heights, label clips and segment edges. Keep intentional column and viewport
  limits, and keep the clickable regions aligned with the text.
- **Styled layout must settle** (2026-12-14). Lukas allows a view to observe
  styled layout. This relaxes the 2026-12-09 measurement constraint below.
  With the same content, style and available space, views must not grow or
  shrink on successive frames. Generalize the margin pass so flowing text
  can use its styled size and wrap width.
- **A view sees the same world styled as unstyled** (2026-12-09). "no feedback loops. the view
  should receive the same input styled as unstyled. The world looks the same from the views
  perspective." It covers what a view measures, not only its arguments: `calc_text_size`,
  `get_text_line_height` and ImGui's own measuring in its widgets answer the same styled as
  unstyled, so the styling system draws text at the styled font and moves what follows ("Nope
  you understood correctly.").
  - A child the styling system draws larger than its box: the styling system grows the child
    and pushes the later rows down, the way margins push siblings down: "this is how it needs
    to work". Not the font shrunk to fit the box ("no"), and not the child sizing itself with
    its size handed back to the caller on the next frame ("no definitely not").
  - A smaller font: "no. Absolutely not. if style system says draw the font smaller it draws
    smaller."
  - The rule is firm, and a scrolled dict view stays wrong under it: "The rule against
    communicating backwards with the style system is hard for now because I don't trust agents
    not to see draw_any break the rule and start breaking it themselves. We will keep the bug
    and the firm rule until the patterns are more entrenched." A view neither asks the styling
    system ahead nor reads back what it did, not even to fix the dict view, which picks its
    rows by the position it wrote them at while the styling system pushes them down (bug
    270a0dba0a7d, left open on purpose: "leave the bug").
- **Margins are to leave ImGui's layout** (2026-12-09). Today's flow margin (`ItemSize`,
  `SameLine`) and a view's own margin (`margin_enter`, `lay`) move the cursor and shrink the
  room a body reads back. "we should change this if we can without impacting performance."
- **A background wraps its contents** (2026-12-09). "I notice the backgrounds don't wrap their
  contents properly. That should be solvable." Seen then: a nested dict's box kept its written
  height while margins pushed its rows below it, and a button's frame was inset by its margin
  while its label spilled past it.
- **Outline width is the next relative property** (2026-12-09). "We need a way to control the
  outline width in the new meltygui relative style system. Should fit into the existing
  framework cleanly." He asked for the interface first, written against
  `~/Desktop/tile-view/theming_lab.py`, then the implementation, both for review before any
  code. To the proposal: "That sounds good. Please implement." Built the same day by Claude
  (**not reviewed**), meltygui-imgui 2.0.20, as proposed, with its recommendations taken:
  - `style(outline=lambda parent, delta: ...)`: `parent` is the width of the outline of the fill
    an outline is drawn on, as drawn (0 where none is), `delta` its own written width less that
    one's, both numbers; `parent + delta` is as written. It compounds level by level as
    `background` and `radius` do. A number is the width of every outline; 0 draws none.
  - Styled: stroked rectangles (`add_rect`, ImGui's frame and window borders). Lines, circles,
    polylines and check marks keep their width; a shape written with no outline gets none.
  - An outline that hugs its fill (`STYLE_HUG`) is that fill's own, and what is inside the fill
    measures from it; any other (a focus ring) holds nothing. A wider outline keeps its outer
    edge and grows inward, its round corners with it, until it fills its rectangle (so a wide
    one on a small rectangle fills it and never spills past it); under a pixel it is a pixel
    with its alpha scaled by the width.
  - Choices made while building, his to overrule: every styled view records its outlines as
    written (no rule needed), so a block that brings a rule in measures from the outlines
    around it; a child is seated again for another outline around it only when it styles
    outlines itself; a whole-pixel and a fractional width keep ImGui's half pixel difference in
    where their fringe falls (it draws the one from a texture, the other from geometry).
  - Measured before against after: the binding built at its previous commit and the previous
    `relative_style.py`, five rounds alternating which side runs first, one core, desk-2. The
    unmodified benchmarks (no styled outline in them): `tests/benchmark_gui_redraw.py --trees
    5:4,2:512 --hot --frames 600`, median of the five means, 512 views 3.56 and 3.62 ms (runs
    3.52 to 3.70 and 3.51 to 3.74), 341 views 2.60 and 2.58, the parent alone 1.54 and 1.55 and
    0.66 and 0.67, unchanged frames 0.33 before and after; the binding's
    `tests/benchmark_relative_style.py` as it was, per fill 185 and 181 ns plain, 495 and 496
    kept, 771 and 778 asked, recheck 173 and 173, `push_font` 38 and 38 plain, 70 and 70 kept,
    200 and 210 asked (it counts in steps of 10), 64 and 66 on stops. Drawing outlines, from the
    cases added to that benchmark: per outline as written in a styled view 340 to 342 ns before,
    349 to 363 after; with a rule whose answers are known 356 to 372, a new answer each 628 to
    631, a number 338 to 341. A redraw of 512 and 341 views, each a box, a field and their
    outlines under background and radius rules: 4.79 and 3.43 ms, 4.97 (+3.8%) and 3.52 (+2.8%)
    with an outline rule added, part of it ImGui drawing the fractional widths from geometry.
  - Shown in `theming_lab.py` (an Outline control) and `~/Desktop/cleanslate/style_outline_demo.py`.
- **Effects are one shader mechanism, not one property each** (2026-12-10). Offered shadows,
  specular highlights, surface normals and frosted glass as separate style properties, he chose:
  "Instead of adding shadow, specular, glow, I'd like to build a render pipeline mechanism that
  lets me register effects by passing shader code." "I want something I can remember off the top
  of my head. Pass it a fragment shader and not worry about plumbing and boiler plate, or
  lifecycle stuff. I don't want to have to remember uniform names or an intricate api." "Goal is
  one system that I can use to implement shadows, inset shadows, glow, transparent blur,
  nonlinear effects like apples liquid glass, lighting effects." Design proposed the same day
  (`@effect`, `style(effect=)`), not yet approved or built.
- **The effect design is redone, interface first** (2026-12-11). A review of that design found its
  plumbing aimed at the host renderers, while `@gui` shapes are drawn by the Rust raster
  (`native/gui_prototype/src/texture.rs`), and its interface held traps (`reach`, two meanings of
  `parent`, a stack order that erased a shadow). He asked: "Please redesign it again. Start with
  the interface code, if I can't remember how to use it off the top of my head it won't get used.
  Then design the plumbing." Second design proposed the same day, not yet approved or built:
  `effect('glsl body', name=value, ...)` as a plain call (no decorator), used as
  `style(effect=...)`; an effect is inside its shape, and one given `reach=` is drawn under the
  shape that far out; drawn by the Rust raster in the pass that holds what is behind the shape.
- **A lambda on an effect value is cheap enough to animate with** (2026-12-11). Told that a
  changed answer would run the views drawn with it again, as every style rule does: "I do want
  it to be cheap enough to use for animations." So a changed answer of an effect's value must not
  run a view body. Proposed the same day, not yet approved or built: each value given as a rule
  remembers the row it is written in and the row its `parent` came from; a changed answer
  rewrites those floats and the surface replays its pass, and a frame in which an answer changed
  asks for the next one. `reach` is left out: it sizes the quad, so a changed `reach` runs the
  view again.
  To that proposal, the automatic next frame included: "That sounds good." Not built: he
  wanted to look at one more addition first.
- **A style as a relative attribute, explored only** (2026-12-11). "What would it look like if
  style was an attribute like corner radius? with style(style=lambda parent : return lambda ..."
  "having style vary by depth could be useful for branching styles based on different
  conditions. Is there anything we could do with this that we can't do now?" Answered in chat
  (a style that says what the levels inside it get: one level only, sequences by depth,
  branching on what a level sits on). Nothing decided.
- **A style picks things by what they are, never by where they are** (2026-12-11). On a rule
  that names `depth`: "I dislike having to think about depth. Conceptually having to know where
  I am in the hierarchy makes it harder for me to reason about." His case: a widget that draws a
  popover colour picker, styled without the style knowing how deep it is. Asked whether a rule
  should be told the `kind` or the `view` of what opens: "probably both." Then the wider aim:
  "branching on view, input data type, name, and data shape." "When you have a birds eye view
  of the ui you'd really like to be able to point at a button and change its color, font size,
  etc. Any time you do this there's ambiguity to the scope. do you want to change the color of
  all buttons, this button anywhere it's parent function is invoked. or in the case of draw any,
  maybe you want to change how floats are rendered when you pass it class Dog and not when you
  pass it class Cat. In a perfect world this styling system is expressive enough to handle all
  these different branches without having to reference global positions like depth. We also
  need styles to be easy to write and easy and self explanatory to read. I'm still thinking
  this through." Discussed in chat (rows keyed by a path of what a thing is and what it is
  inside, with the keys `is_default_for` already takes plus the view). Nothing decided.
  On how the table of an inner style combines with the one around it: "conceptually I like
  style(inside=lambda parent: return parent[:] + {...} as a way of combining styles. feels very
  similar to how other attributes work." So, as a leaning and not yet a decision: `inside` is
  relative like the rest, a rule of `parent` (the table in force around it) answers the table,
  and a plain dict is the table as written.
  With `parent | {...}` as the merge, one table in force at a time (the longer path wins, then
  the later row) and no second kind of lambda: "Okay I like the interface." He asked for example
  uses to get a feel for the patterns, written in chat. Not built.
  - `object` is the key that matches anything (2026-12-11): "object works for me." So "this,
    but not what is inside it" is a row `object: style(...)` in the table of the thing's style.
  - A value inside a dict drawn by `draw_any` (2026-12-11): "one pattern i've bumped into a lot
    with draw any is trying to change the look of an object inside a dict. maybe that's just
    (dict, Dog, \"name\") as the path ?" Found on reading `dict_view.py`: `draw_collection` is one
    view for the whole tree, a nested Dog is rows of it and no view of its own, and a value view
    is called with `key=` (the keys from the top), not `name=`. So a path has to follow the
    values a thing is drawn within, whether or not each has a view, with the key a value is
    drawn under as its name (as `default_for(value, key)` already routes by it). Not decided.
    Found on 2026-12-11 while archiving the level design: the way first proposed for it, the
    collection telling the styles what each of its rows is, goes against "draw any should have
    no knowledge of the styling system" (2026-12-09, above), which he confirmed the same day.
    Proposed in its place, not yet his: a key that is a tuple is a path, as the keys a
    collection already gives its rows are in all but form (a string of the keys from the
    top). The styles look the entries before the last up in the value of the view that makes
    the call (`keyed`, as any value is read by keys), and where they lead to the value passed,
    the values on the way are things it is in; the last entry is its name. The collection
    then only keys its rows by a tuple and knows nothing more. Open with it: a value that a
    row of a table gives a view of its own inside a collection, which the collection finds by
    asking `default_for` and not the styles.
  - The swap belongs to `@gui`, not to `default_for` (2026-12-11, his thought, not yet
    decided): "default for doesn't feel right to me. I think the way to do the function
    override for @gui to handle it. draw_something(view=draw_something_else) could be a feature
    of @gui and it knows to invoke the override instead of its usual wrapped function. I don't
    know though what do you think". Answered in chat, for it: a keyword every `@gui` call
    takes, which a row's `view=` sets for the calls it names, so the styles pass an argument
    and know nothing of how a view is run. With it a value nested in a collection has no swap,
    since the collection makes no call for it; the values it does call views for have one.
  - The swap for any function, with no `@gui` (2026-12-11, his question, not decided): "I'm not
    sure. What if we tried to make it work generically? Lets say there's no @gui, we are
    styling a pure imgui python app. Is there any way we could call a function and remap that
    functions internal calls? Immediate mode gui is re purposing the call stack as a view
    graph. Mutating that graph as a way of styling the view feels fair game to me". Tried the
    same day in a scratch script (Python 3.12.3, not kept): a function a row names has its code
    swapped in place for a dispatcher that keeps the original, as a hotswap swaps code; the
    dispatcher keeps the stack of the named functions that are running, which is the path, and
    runs the replacement where a row matches. Plain functions with no decorator: the tabs
    inside `draw_tabs` were swapped and the one outside was not, through a reference taken
    before as well, and with a closure. A call of a named function went from 31 ns to 188 ns
    with no row matching; a function no row names costs nothing. A C function (an `imgui`
    call itself) has no code to swap. State is not kept by it: that stays `@gui`'s.
    To the trial: "I like this, feels right to me. Flexible, doesn't add complexity to @gui."
    So a row that names a function swaps that function's code for a dispatcher, whatever the
    function is, and `@gui` gets no keyword for it. Where the 157 ns went, measured the same
    day (best of five, one function, this machine): passing the arguments on as `*args,
    **kwargs` is most of it and grows with the keywords (54 ns for one argument, 135 ns for a
    value and three keywords), the stack of running functions is 20 ns, the look through the
    rows 45 ns. A dispatcher written for the function's own signature passes nothing on
    repacked: 20 to 25 ns for the call, 40 to 45 ns with the stack, the same with keywords.
    "Oh ns not µs, not too worried about that then."
  - How it is kept apart from the styles (2026-12-11, asked: "how much complexity does this
    add to the styling system? Is there a way to build it where its not entangled and doesn't
    make maintenance of styles harder?"). Proposed, not yet his: three parts that each know
    one thing. The dispatchers know functions and nothing of styles (beside the hotswap, in
    `core/runtime`). The matcher knows tables and paths and nothing of how a call is seen (in
    `core/styling`, plain logic with no window). Between them, a row that names a call is a
    `with style(...):` the system writes around that call, and a `view=` is the function it
    runs in its place: the style engine, the binding, the raster and `@gui` are as they are,
    since a block around a call is something they already draw. Not measured: what such a
    block costs for each call it is written around.
    Decided (2026-12-11): "Ok lets go with that. I'm ready to move on to implementation."
    The cases follow it: a plain function is a thing a row names and a step of a path, a
    replacement is anything that can be called, a function written in C is refused as a key,
    and a value nested in a collection has no swap while the views it calls for its leaves do.
- **Two prototypes are built against the cases, apart from each other** (2026-12-11). "Please
  launch a fable 5.2 sub agent, and task it with prototyping against the tests we wrote. Put
  the work on a separate worktree. As an experiment I'd like to have a separate astra 6.2
  subagent build its own implementation against your tests. Please launch that in its own chat
  through hub. The fable sub agent is our main implementation, you should work with that one
  closely. Let astra do its own thing on its own worktree. The second implementation will be
  interesting to compare to and could will help harden the tests". The main one is in
  `~/Desktop/meltygui-style-fable` (branch `style-prototype-fable`), the second in
  `~/Desktop/meltygui-style-astra` (branch `style-prototype-astra`), each with a worktree of the
  binding beside it (`~/Desktop/meltygui-imgui-style-fable`, `-astra`, the same branch names).
- **The reviewed style implementation goes into MeltyGUI** (2026-12-11). Lukas asked to merge
  the Codex worktree, built from Fable's prototype, together with its ImGui binding. This brings
  `style(inside=...)`, `style(view=...)`, `style(effect=...)` and `meltygui.effect` into `@gui`.
- **A function a row names costs what its own call costs, nearly** (2026-12-12). The merge had
  every plain function a row names pack its call, so that a replacement could be handed it as
  the caller wrote it: 317 ns a call with no table in force, against 54 ns in the prototype and
  35 ns as written. "lets go ahead and fix the regression". Now only a function some row swaps
  packs its call; one that is only named keeps its own parameters and tests the table in force
  itself (`core/runtime/dispatch.py`: `written`, `scope`). Measured with a value and three
  keywords: 34 ns as written, 63 ns named, 287 ns swapped. A replacement still receives
  exactly what the caller wrote.
- **`@gui` takes the change that keeps state across a swap** (2026-12-11). The main prototype
  found no way to keep a `@gui` view's state across a swap without touching `@gui`: about 40
  lines of Python in the retained wrapper (`retained_gui_prototype.py`), where the view
  swapped in is bound under the identity of the view the code called and the node's function
  is attached anew. Asked whether to accept that or to drop the state: "let's add the state
  change to @gui, keep post swap". So the state of a `@gui` view is kept across a swap and
  back, and `@gui` holds what that takes.
- **The cases were hardened against both prototypes** (2026-12-11). Once both passed all 126,
  71 cases were added to the two files (197 now) from the second prototype's notes, the demos
  in `~/Desktop/cleanslate` and what each builder had to choose for itself; a case that states
  a decision was kept whichever prototype failed it, and nothing undecided was pinned. What
  the two do differently where this section says nothing, open until he says:
  - whether a plain function a row names is also a thing by the type of its first argument and
    by `object` (the main prototype: by itself only);
  - what names a view that is passed no value (`object` only, or the type of its default too);
  - a `Shaped` against its exact class, and a view against a class, when two rows are as long;
  - whether a swapped thing has the size of the view swapped in or of the view the code called;
  - which arguments a plain callable swapped in for a view is passed;
  - what `parent` is for a rule of `reach`, and whether a value's rule restarts at a view;
  - whether a value may be named as a name a body is given (`color`, `time`);
  - what `blur` counts in `behind(p, blur)`: pixels, or a level of detail;
  - a ground's reach when each view is rastered alone.
- **Two pieces of the second prototype go into the main one** (2026-12-11). After a comparison
  of the two builds (the main one layered, with matching that costs the same for 200 rows as
  for none; the second a third of its size, hooked into `@gui`'s wrapper, with matching that
  grows with the rows: 2.6 ms against 36.5 ms for 512 views under 200 rows), asked whether to
  bring the second's collection key and its margin handling into the main one: "Yeah go for
  it". So: a collection keys its rows by the string identity it always had, which also carries
  the keys themselves (`KeyPath` in `core/rendering/keyed.py`), in place of a tuple that gave
  every saved row a new identity; and the margin pass finds the fill an effect belongs to by
  its level, not by its bounds. For these two the main prototype's agent was shown the
  second's code; the rest stays built apart.
  - A path is a selector by view and by type (2026-12-11): "thinking of the path as a selector,
    I think it makes sense for it to allow for selection by view and by type. I'd like to be able
    to say apply this style to dogs inside dicts inside lists, and apply this other style to
    buttons rendered from draw_tab_bar." So `(list, dict, Dog)` and `(draw_tab_bar, draw_button)`:
    a path is read outermost first, its last entry is the thing styled, each entry is a view or
    a type (or a name or a `Shaped`), and anything may lie between two entries.
  - "Ok I feel pretty good about this design so far." (2026-12-11; `draw_tab_bar` was a made up
    example, not the legacy view.)
- **A style can swap the view that draws a thing** (2026-12-11). "I'd like the ability to swap
  out views for other views. @gui was designed to make swapping out a view possible. any @gui
  function can be swapped for another and they usually work ( There's maybe some type mismatch
  friction but that's workable and I have a plan for that so ignore that part assume all @gui
  functions are interchangeable)." His sketch: `MOD_TAB = style(view=my_custom_tab_view)`, used
  as `with style(inside={(draw_tabs, draw_tab): MOD_TAB})`, "maybe something like this?"
  His answers to the three points raised (2026-12-11):
  - The state is kept across a swap: "the state should be maintained".
  - A swapped node is the view that draws it, and the style keeps no record of the view the code
    called: "I would say no. the style system is meant to be local. plops down anywhere in the
    view graph and does its thing looking at adjacent nodes. Having the style system track the
    history of nodes makes the whole thing feel way more convoluted". So a row written for the
    replaced view's parts does not match inside the replacement.
  - A replacement that calls the view it replaced is swapped again, with no rule against it:
    "this really isn't any different than a function calling itself. It's up to the writer of
    the function to have a termination case. Recursive styles should be allowed."
- **The design is written down as test cases** (2026-12-11). "Okay I think that covers it. While
  this is all still fresh let's encode the design in test cases. Come up with views and style
  layouts that will stress test any implementation." Written the same day:
  `tests/test_style_inside.py` (the table, its paths, which row wins, the collection, the view
  swap) and `tests/test_style_effect.py` (effects). A case marked `design` is a strict xfail
  until the design is built; the unmarked ones draw the same layouts under no table and no
  effect. What the cases had to settle that he has not said, his to overrule:
  - Rows that name one thing give it each property by itself: the longest path that gives a
    property wins it, then the nearer class over its base, then the later row.
  - A path is met only by what is drawn under the style that holds its table: a table given in
    the body of a view that draws a Dog does not count that Dog.
  - Each entry of a path is another thing: a view that draws a Dog is not a Dog in that view.
  - A swap with no end is a `RecursionError`.
  - A rule of an effect's value is asked at the outermost level with the value as written.
  - The effect cases follow the second effect design, which he has answered only in part
    (`effect(...)` as a plain call, premultiplied results, `reach`, the eight names of a body).
  Left open by the cases: a table above the very view one of its rows names, and `kind` in a
  path. (A name against a type was open here and is answered below.)
  - Added after the review below: a row handed on by a rule (`parent | {...}`) has met what
    it met where it was written, so adding a row inside a Dog's view loses no row that began
    with that Dog.
- **Styles are to cost as near nothing as can be** (2026-12-11). Asking for the plan to build
  it: "We want a little overhead as possible, the faster styles run the better. Closer we get
  to zero overhead the less we have to think about when to use the styling system and the more
  use cases it unlocks." "think carefully about what parts to do in rust, what is best built
  into our imgui patch in c++ and what goes in python." Plan proposed the same day, not yet
  approved: the table, its matching and the view swap in Python, off the path of an unchanged
  call (the style state a call was declared under is one number the native declaration
  compares); the fill hook, the rows and the values that move in the binding; programs, the
  backdrop and the replay in the Rust raster.
- **The interface was reviewed as a developer would meet it** (2026-12-11). "Can you task a
  fable subagent to review our interface? Have it look at it as a developer trying to use
  melty to build ui, and think about the user experience of reading styles and editing
  styles." Its findings were given in chat; none is decided. The ones that would change the
  interface: an effect not handed on to the views inside (`object:` says everything); a name
  winning over a type before the length of the path; a `key=` that is a string counting as a
  name; a number for `radius`; one line said when a plain dict replaces rows around it.
- **His answers to the four points of the review and the plan** (2026-12-11):
  - An effect is not handed on to the views inside, and `object:` in a table says everything:
    "That's fine though may revisit it. I generally don't like random rules, no other attribute
    behaves like that why should effect. Ergonomically I understand not wanting the default to
    be a rare use-case". (One other property is for the view under it alone: `base`.) Read as:
    an effect is for the fills a body paints in its block and for the view it is given to or
    called under, never for the views that view calls.
  - "Name wins over type": a row whose path ends in a name wins over one that ends in a type,
    whatever the lengths of their paths, as `draw_any` picks a view by name first. The cases
    take a path that ends in a view the same way.
  - A `key=` that is a string counts as the name: "that's fine". A `name=` given to the call is
    its name.
  - Glass, on whether it comes in the first build: "We should write the effects first actually.
    They're meant to be small and easy to write, so writing a glass effect should be trivial.
    The implementation supporting everything it needs to render the effect is another matter.
    I'm ok if the first version doesn't render it correctly, but glass as an effect should be
    top of mind as one of the potential use cases as we implement." The effects are written
    first, as `LOOKS` in `tests/test_style_effect.py` (shadow, inset, glow, glass, liquid, lit):
    each compiles today under stand-ins for the names a body is given, and has a case of what
    it is to draw. Glass on a window or popup of its own has no case yet: the build keeps what
    `behind` reads as something it is handed, so that the scene can be handed to it later.
- **What `effect=lambda parent: ...` is to mean, if it is ever built** (2026-12-11). On `base`
  as the other property that is for the view under it alone: "You're right about base." Told
  that an effect's values take rules and the property itself does not: "That sounds good. with
  style(effect=lambda parent: parent + [GLOW]) for this to make sense we would need an
  arithmetic for combing different effects. Not out of the realm of possibility. Lets document
  what effect=lambda parent should mean if we ever want to implement it." Not built and in no
  test case: until it is, `effect=` takes an effect, a string or a list. The meaning:
  - It is relative as every property is. A plain value (an effect, a string, a list, `[]` for
    none) is the effects as written and takes the place of those around it; a rule answers them
    from `parent`.
  - `parent` is the effects the thing would have without this style: for a block in a body,
    those of the block around it or of the view's own style; for a view, those of the block its
    call stands in. An effect is not handed on, so it is empty for a view that nothing gives
    one. `delta` is empty: no code writes an effect.
  - It is asked where a style comes into force (a block opens, a view under it begins), once for
    each `parent`, and again when something it reads outside itself changed, as a rule of
    `inside` is. Each distinct answer is one program.
  - The arithmetic it needs, proposed in chat and not yet his: `parent` is a value that takes
    it, as a colour's `parent` takes `+` with a tuple.
    - `a + b`: both, `b` after `a`. This is the list the cases already pin: the effects inside
      the shape run in that order, each on what the last returned, and one with `reach` is
      under the shape wherever it stands. `parent + [GLOW]` and `parent + GLOW` are the same.
    - `a - b`: `a` without `b`. An effect is the same one when its body is, whatever its values.
    - `a * amount`: `a` at that strength, 0 for none and 1 as written: inside the shape
      `mix(color, result, amount)`, under it `result * amount`. The amount is a value like any
      other (a number or a rule) and so moves no program: `A * (1 - t) + B * t` fades from one
      to the other.
  - Open: what `parent` is for a row of a table when a shorter row gives an effect as well, and
    whether `+` should ever mean the sum of two results and not one after the other.
  Not built.

## 19. Procedural textures

- **Texture as a continuous style value** (2026-12-15). Lukas wants
  entirely procedural backgrounds with an ordered binding such as
  `textures=(METAL, GLASS, SOURCE_CODE, DISK, MEMORY,)`. Explore
  `texture=lambda parent, delta: parent + delta + (0, 0, 0.4, 0, 0)`.
  Treat the coordinates like a color with more dimensions. Addition is
  componentwise. The [mixing experiments](GUI_STYLING_TRIALS.md#texture-values)
  leave the mapping from coordinates to pixels open.

- **Textures for UI backgrounds are a public view** (2026-12-03). "I'd like to
  create a prototype procedural texture generator. I'll be using this to
  generate background texture for ui... texture need to render fast, in real
  time... make them reusable in melty without boilerplate or complexity. I
  should be able to remember off the top of my head how to use the textures
  and they should look like opengl primitives." Built as one view,
  `draw_texture(kind, color=, scale=, size=, angle=)`
  ([texture_view.py](../meltygui/view/common/texture_view.py)): the kinds are
  named like the primitives ('points', 'lines', 'grid', 'triangles', 'quads',
  'noise') and all take the same four parameters. One cell is baked into a
  small repeating texture and the view is one quad of it; a bake happens only
  for a new kind, scale or size. "Look like opengl primitives" was read both
  ways, as the names of the kinds and as one plain call; he has not confirmed
  either. The interface is to be iterated on in
  `~/Desktop/procedural-textures`. Desktop GL only so far (as the colour
  picker's `Picture`).

## Sources

Conversations read, by local date. Claude ids are the first eight characters
of the session; Codex ones are named by their Hub title.

| Date | Where | Subject |
| --- | --- | --- |
| 10-09 | Codex, "Assess Rust Core Render Refactor" | Motivation, flexible arguments, cache and window unification, `@os_window`, ImGui widgets, collisions, pixel snapping |
| 10-26 to 11-07 | Codex, gui-gym | Comparing `@render_func` with `@gui` |
| 11-05 | Codex, cleanslate | `meltygui.imgui`, public `@gui`, automatic exports |
| 11-06 | Codex, "Review Rust draw_state Persistence" and its two forks | Identity, state, persistence, geometry, scrolling, `left` / `top` |
| 11-07 | Codex, same forks; "Review Rust GUI Render Optimizations"; "Latest Work on Rust GUI Implementation" | Overhead, automatic cache, calibration, one ImGui context, first `draw_any` plan |
| 11-10 | Claude `1b4b088a`, `6d2679b0` | Performance targets, feature gaps, the path finding branch, porting order |
| 11-11 | Claude `7498e7b8` | Rewrite `draw_text` instead of adding compatibility |
| 11-11 | Claude `cd4cfcc9` | Editor priorities, undo, `Source` in Rust, roster, multi editor |
| 11-11 to 11-12 | Claude `80620191` | Immediate mode rule, window lag, frame pacing |
| 11-12 | Claude `4f7784ed` | Tracker bugs, gestures, cursors, error popovers |
| 11-12 | Claude `e8edf48d` | Ideal usage code (SVG editor), host bugs, new `draw_any` |
| 11-12 | Claude `1ac5f70a` | Focus and popups, design feature list |
| 11-12 | Claude `f50bc53a`, `36ba0094` | Keyed collections, `Source.tree` |
| 11-12 | Claude `c2ecfc08` | The 16 ms latch |
| 11-12 to 11-13 | Claude `ac03d3d4`, `692228ef` | Module views |
| 11-13 | Claude `b3affd01`, `7b6ecd9e` | Minimum window size, ImGui widgets and combos, pruning confirmed, the merge back, the view guide, this file |

What was read: about 500 of his messages from chats in `meltygui` and its
worktrees, cleanslate, gui-gym, codeeditor-melty, melty-editor, task-runner
and entry-points, and three Rust sessions that ran under thermostat; the
tracker's list of the 23 bugs filed for `meltygui` and `meltygui-rust-editor`
(their excerpts, not each in full).

Not read: the assistants' replies, apart from the end of each and the few that
settle what a short answer of his approved; long pastes (tracebacks, session
summaries) in full; pictures attached to messages; chats about Hub, the iOS
runtime and other projects.
