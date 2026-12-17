# Rust `@gui` prototype: design, use and implementation notes

Use `@gui` for new work. Start with [Designing Melty](DESIGN.md) and the
[view guide](GUI_VIEW_GUIDE.md). This reference follows the runtime from
its November 2026 prototype through later changes. `@render_func` remains
available for legacy views.

The current implementation has stable identity, native draw-state persistence,
relative geometry, cached nested scrolling, `left`/`top` positioning, runtime
cost calibration and automatic raster selection.
[Geometry, scrolling and benchmark details](GUI_SCROLL_PROTOTYPE.md) supplement
this overview. [Matched plain-Python overhead measurements](GUI_OVERHEAD_BENCHMARK.md)
separate uncached dispatch, full retained redraw, unchanged frames and culling.
[Runtime calibration](GUI_CALIBRATION.md) describes local cost snapshots, passive
replay observations, opportunistic idle probes and their coverage limits.
[Automatic cache selection](GUI_AUTO_CACHE.md) records the current implementation,
code changes, matched default/calibrated results and remaining redraw overhead.
The [native editor](NATIVE_EDITOR.md) (2026-11-11) is the first large view built
on it; the event kinds, pointer shapes and the wake from native threads
described below were added for it.

## Short how-to guide

The retained capture path requires `meltygui-imgui` 2.0.5, which adds
`DrawCapture` with its fused view scope. Until that binding is published to the package index, install
its locally built wheel first. Use the interpreter that will run your app
for both installs (an editable checkout does not update dependencies when
its source requirements change):

```sh
.venv/bin/python -m pip install '/path/to/meltygui_imgui-2.0.5-<python>-<abi>-<platform>.whl'
.venv/bin/python -m pip install -e .
```

Then build the Rust extension and run an example:

```sh
.venv/bin/python tools/build_gui_prototype.py
.venv/bin/python examples/gui_scroll_lab.py
```

The build needs Rust/Cargo and produces the optional native extension. Prefer
the namespaced `imgui` import below; importing upstream `imgui` first creates an
incompatible native runtime.

### A complete small app

```python
from meltygui import gui, os_window, imgui


@gui(width=260, height=65)
def counter(input_value: str, count=0, draw_state=None):
    imgui.text(input_value)
    if imgui.button('Increment'):
        draw_state.count = count + 1
    imgui.text(f'Count: {draw_state.count}')
    return False, input_value


@os_window
def counters():
    counter('First counter', name='first', left=5, top=10)
    counter('Second counter', name='second', left=300, top=10)
```

`@os_window` provides the existing native-window/app lifecycle. `@gui` defaults
to retained caching. A view can return `(changed, value)` or return `None` for an
unchanged input. Local view-state edits do not by themselves mean the input model
changed. Keep mutable input identity when editing the model.

Use `use_cache=False` for an immediate host/toolbar body. `live=True` requests
more host frames; it does not force every cached descendant body to execute.

### A view shows what its caller passes

Every view behaves as an immediate mode widget, whether it is drawn directly
(`use_cache=False`), retained, or retained in a Melty window:

```python
changed, model.name = field(model.name)   # the edit is kept: the caller passes it back
field('fixed')                            # edits show for a few frames, then 'fixed' again
```

A retained view does not run every frame, so the host holds the edit it
returned as its live input while the caller has not answered: typing is never
lost to a caller that is a frame behind. A caller that still passes its old
value `SETTLE` frames later (3, in
[retained.rs](../native/gui_prototype/src/retained.rs)) is run once more and
what it passes then is shown. A caller that keeps the edit in a model passes the
model's value at that point, so nothing is reverted; one that passes a new value
of its own is followed at once. Small differences in timing between the hosts
are expected, the value a few frames later is not: see
[test_gui_immediate.py](../tests/test_gui_immediate.py),
[test_gui_immediate_view.py](../tests/test_gui_immediate_view.py) and the
bridge cases in [test_gui_legacy_bridge.py](../tests/test_gui_legacy_bridge.py).
A value edited in place (a dict, a `Source`) is the caller's own object and has
nothing to settle.

### Identity and repeated calls

```python
counter('Width', name='width')
counter('Height', name='height')
counter(dynamic_label, key='stable-counter', name=dynamic_label)

for row_key, value in rows.items():
    row_view(value, key=row_key)
```

An explicit `key` wins over `name`. A nonempty name wins over automatic
occurrence. Repeated unnamed/unkeyed calls work, but skipping an earlier
anonymous call to the same renderer shifts later anonymous instances. Use keys
or names around conditionals and keys for reorderable collections.

### Position, initial values and state

**Size each `@gui` axis independently.**
`width=None` or `height=None` wraps contents.
`width=1e8` or `height=1e8` fills the remaining parent space.
For a full-width row that wraps its height, use `width=1e8, height=None`.

```python
counter('Width', name='width', left=5)  # Other axis uses its flow/default placement.
counter('Height', name='height', left=5, top=90)

counter('Floating', name='floating', melty_window=True,
        initial={'left': 80, 'top': 120, 'width': 300, 'height': 100})
```

`left` and `top` are relative to the enclosing retained content space, not
additional offsets from the layout cursor. They resolve independently. An axis
without a supplied, authored, initial, decorator or signature value follows
normal flow. Numeric signature defaults such as `top=0` are actual defaults,
not a request for automatic flow. Rows/columns own their cell allocations.

Use `initial` to seed a position or size once. Explicit call arguments override
state when the call is resolved. Subsequent state edits use the same names:

```python
draw_state.left = 40
draw_state.top = 80
draw_state.scroll_offset = (0, 200)
```

Cached bodies draw in their own local coordinate space. The framework places
their output using `left`/`top`; do not add the placement again to every drawing
primitive inside the body.

The root's space starts under the window's title bar: `top=0` is the first
pixel below it and the root's `height` is what is left, so no app adds the
bar's height (`title_bar` in
[gui_window_prototype.py](../meltygui/core/rendering/gui_window_prototype.py);
a Melty window does the same for its own title through `content_offset`).
ImGui's flow in the root starts there as well; an absolute
`imgui.set_cursor_pos` in an immediate root, and `left` / `top` on a
`use_cache=False` view, are still window coordinates.

`window_pos` is no longer a live prototype API. Old saved tuples translate into
the scalar fields on load. This did not rename the legacy `@render_func` API or
OS-backend geometry structures.

### Persistent and transient state

For a view-local object, [declare a typed parameter without a default](GUI_VIEW_GUIDE.md#5-state).
A plain class with no required constructor arguments is built once per view.
Pass changing inputs to its methods. The `= None` form below is specific to
`DictConversion` injection.

```python
from meltygui.core.conversion.dict_conversion import DictConversion


class Selection(DictConversion):
    def __init__(self):
        super().__init__()
        self.items = []


@gui(no_save=('preview',))
def inspector(input_value, preview=None, selection: Selection = None):
    # selection is owned by this view instance; it is not shared by other views.
    imgui.text(f'{len(selection.items)} selected')
```

Named parameters are mirrored on state when resolved; the view's value is
read through to its caller's instead while it is passed
([below](#the-value-is-the-first-parameter)). Arbitrary caller kwargs
do not automatically become state fields. `DictConversion` annotations with an
absent/None default are injected; explicit `inject={'field': factory}` is also
available. Caller-provided instances are borrowed rather than replacing the
factory-owned instance. Existing serializer rules still govern the values.

A parameter without a default is built by its annotation when nobody passes it
(`count: int` is 0, `items: list[str]` a list, `clock: Clock` a `Clock`), once
per view, through the same factory: `compile_plan` and `constructor` in
[gui_prototype.py](../meltygui/core/rendering/gui_prototype.py). It is None
without an annotation, or with one that builds nothing (`object`, `Any`, a
union, an abstract class). What was built is kept while it is an instance of
the annotation: an edited annotation, or an object the session brought back
as None, is built again (`kind` in `invoke`, lib.rs). A type that needs
arguments resolves to an `Ask`, and the view's body is replaced by `asking`
until `draw_function` of that type has built one
([function_view.py](../meltygui/view/common/function_view.py)).

Use `no_save` for runtime-only parameters, callbacks or handles. Geometry is not
globally excluded: `no_save=('left',)` excludes one coordinate, while
`no_save=('left', 'top')` excludes both. Framework context, events and derived
measurements have their own exclusions.

### Scrolling

```python
@gui(width=500, height=400, scroll=True)
def list_view(input_value: dict):
    for index, (row_key, value) in enumerate(input_value.items()):
        row_view(value, key=row_key, left=0, top=index * 28)
```

Here `row_view` is another `@gui` function with an appropriate row height.
Children stay in unscrolled content coordinates. Wheel input routes through
nested viewports; scrolling changes composition and visibility. Raw ImGui drawing
in the viewport body is fixed chrome, not automatically virtualized content.

For in-place external model changes, use the associated cache's
`cache.invalidate(model)` instead of expecting the framework to hash the model.
The low-level harness consumes queued state changes with `cache.flush()`; the
app host drives that lifecycle during frames. Mutation and GL work belong on the
owning render thread.

### Input events and pointer shape

A view that takes input has an `event` parameter: one `Event`
([event.py](../meltygui/core/input/event.py)), the same object on every run,
which the body asks what happened. Such a view is event driven: raw pointer
and key samples never rerun it.

```python
@gui(cursor=mouse_cursor.TEXT)
def field(input_value: str, event=None):
    for key, mods in event.keys():
        ...
    typed = event.text()
    if event.left_mouse_down():             # event.x, event.y, event.clicks, event.shift
        ...
    if event.left_mouse_drag():             # event.dx, event.dy, event.total_dx, event.total_dy
        ...
```

A name that starts with `is_` is a state and holds until it changes. Every
other method says what happened since the view last ran: true in the run that
follows, false in the next.

| Ask | It says |
| --- | --- |
| `left_mouse_down()`, `left_mouse_up()` | the button went down over the view; it was released, wherever the pointer is by then |
| `left_mouse_clicked()` | it was released within `CLICK_PIXELS` of its press: a click, told on the release |
| `left_mouse_double_clicked()` | it went down for the second time within `CLICK_SECONDS` and `CLICK_PIXELS`, told on that press; `clicks` counts 1, 2, 3 |
| `left_mouse_drag()` | the pointer moved with the button held: `x`, `y` (also outside the view), `dx`, `dy` since the last run, `total_dx`, `total_dy` since the press |
| `left_mouse_held_outside()` | once a frame while the button is held and the pointer rests outside the view: what a drag past an edge needs to keep scrolling |
| `is_left_mouse_held()` | the button is down since a press over the view |
| `right_mouse_...`, `middle_mouse_...` | the same seven for the other buttons |
| `is_hovered()` | the pointer is over the view; it runs when that begins and ends |
| `mouse_moved()` | the pointer moved over the view with no button held (`x`, `y`); it runs for every such move |
| `mouse_wheel()`, `mouse_wheel_horizontal()` | wheel steps no viewport consumed |
| `scrolled()` | a viewport under the pointer, this view or one inside it, was scrolled by the wheel |
| `touches()` | `Touch(kind, contact, x, y)` contacts, from hosts that report them through `ImGuiInput.touch` |
| `keys()`, `key_down(key)` | `(key, mods)` presses and repeats in order, for the keyboard owner; whether one key is among them |
| `text()` | what was typed, as one string, for the keyboard owner |
| `is_focused()`, `focus_gained()`, `focus_lost()` | the view has the keyboard; it was given it; it went elsewhere |
| `x`, `y`, `ctrl`, `shift`, `alt` | the pointer in the view's coordinates and the modifiers, as of the last button, drag or hover the view was told |

**Asking is subscribing.** Each method notes what was asked in
`Event.asked`, and the router
([gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py),
`deliver`) tells a view only what its body has asked about, on any run so
far; a source edit of the body starts that over. The view runs when it is
told something and reads it; the executor clears what happened after a run
that succeeded (`Event.clear`), a failed run keeps it. So a body asks at its
top, on every run: what is asked only behind a condition is routed only once
that condition has held. Keys most of all, because the press that should
bring the keyboard must find the view already asking.

Three kinds of view, by what they pay:

| | Runs for input | A frame costs |
| --- | --- | --- |
| A body with `event` | when something it asked about happens | nothing while nothing happens |
| `@gui(listen=())`: it only paints | never | nothing |
| Neither: for ImGui widgets | on raw pointer and key samples over it (`process`, `finish`) | a run per sample that concerns it |

With no view of the first two kinds in the app a frame pays one dictionary
truth test (`cache.inputs`). `listen=` takes nothing but `()`: naming events
there raises, with the way to write it now.

Who is told:

- **A press** of a button goes to the innermost view around the hit one that
  asked about that button, inside its own rectangle (a Melty window's title
  strip is the window's) and inside what it takes of that:
  `event.reach(left, top, right, bottom)`, in the view's coordinates, said on
  every run. `draw_editor` takes the pointer over its rows, and the empty
  space below the last one moves the window. That view holds the pointer
  until every button is up: drags and releases are its own.
- **The keyboard** goes, on a left press, to the innermost view around the
  hit one that asked for keys, so a popover or an inline widget leaves the
  keyboard with its editor. Who has it is `cache.focus.keyboard`
  ([focus.py](../meltygui/core/input/focus.py)); `cache.focus.take(node)`
  moves it.
- **Hover** goes to the innermost view around the pointer that asked about
  it. It follows the pointer's moves and a press, and stays where it is while
  a button is held.

Window gestures are the host's by default over every view: a left drag moves
the Melty or OS window, a right drag resizes it
([rules](WINDOW_COLLISION_COLUMNS.md#gestures)). Asking about the left button
is what overrides the left one (`ImGuiInput.left`: text selection, a list's
rows), where the view takes that button. A view that asks only about the
right button leaves the left drag to the window. Nothing a view asks
overrides the right one; the right button's events still arrive (a click is
the view's to use, `right_mouse_clicked()` on the release), the drag also
resizes. An ImGui item keeps the button that activated it.

`cursor=shape` (a `core/input/mouse_cursor.py` shape) declares the pointer's
shape over the view without running a body: the innermost declaring view
around the hovered one wins, and the shape a press began with is kept until
every button is up.

`view_events` is not input any more. It is what `cache.send(node, key,
value)` and the hit regions of `cache.region` leave for a view's next run:
the mailbox the first retained prototype had, still used by its tests and by
`meltygui/examples/retained_gui_demo.py` and `retained_layout_demo.py`.

### Temporary popups

A dropdown list, a colour picker or a menu is an ordinary view called with
`popup=<open event>`. The call is made on every run of its caller, like any
other; the popup is shown from the run in which the event is true until
something closes it. Nobody keeps an open flag:

```python
@gui(width=36, height=22)
def swatch(input_value, width=0., height=0.):
    """A colour chip: a click opens the picker under it."""
    pressed = imgui.invisible_button('##swatch', width, height)
    imgui.get_window_draw_list().add_rect_filled(0, 0, width, height, input_value[:3], 4.)
    return picker(input_value, name='picker', popup=pressed, left=0., top=height + 2)
```

`picker` is any `@gui` view (it does not declare `popup`, and can be placed
inline as well). `left` / `top` are in the caller's coordinates, as for every
child. The caller sees `(changed, value)` as from any view.
[examples/gui_popups.py](../examples/gui_popups.py) has this picker and a
dropdown; the editor's icon picker and colour swatches are popups too.

What the framework does, so that no view has to:

| | |
| --- | --- |
| Open | A truthy `popup=` opens it. Pass an event (a click, `is_item_activated()`), not a level that stays true. |
| Shown as | A Melty window without title, above its caller's clip, moved and resized like any window when the call passes `movable=True` / `resizable=True` (the guide's default: GUI_VIEW_GUIDE.md section 7), fixed without them. One placed by a passed `left` / `top` is kept on the surface: one hanging below (right of) its caller with no room there goes above (left of) it by the same gap, then it is moved inside (`_fit`). One placed by `initial=` is not. |
| Press outside | Closes it, and the press still reaches what is under it (a caret is placed). A press inside keeps it. |
| Press on the anchor | Toggles: the press that closed a popup cannot open it again. |
| Escape | Closes the innermost open popup and is not delivered as a key. |
| Keyboard | A popup whose body asks for keys (`event.keys()`, `event.key_down(...)`) takes the keyboard when it opens: after its first run, which is where it asks. One that does not (sliders, a list the pointer picks from) leaves it where it is. |
| Close | The keyboard returns to the view that had it at the opening, if it is still inside the popup. The caller runs once more; its call no longer declares the popup. |
| Nesting | A popup opened from a popup is below it: a press in the child keeps the parent, a press in the parent closes the child, closing the parent closes both. |
| Each opening | Starts afresh: the popup's `no_save` parameters are their defaults again. Saved parameters persist. |
| Caller gone | A popup whose caller stops being declared closes with it. |

A popup closes itself after a pick with `cache.focus.close()`; what it
returns from that run still reaches its caller:

```python
@gui(no_save=('index',))
def options(input_value, choices=(), index=None, width=0.0, height=0.0, draw_state=None, cache=None, event=None):
    if index is None:               # just opened: `index` is not saved
        index = choices.index(input_value) if input_value in choices else 0
    ...                             # event.keys() and event.mouse_moved() move `index`, Enter or a press sets `picked`
    if picked:
        cache.focus.close()         # the keyboard returns to whoever had it
        return True, choices[index]
    return False, input_value


@gui(width=160, height=24)
def dropdown(input_value, choices=(), width=0., height=0.):
    pressed = imgui.button(str(input_value), width, height)
    return options(input_value, name='options', popup=pressed, choices=choices,
                   left=0., top=height + 2, width=width, height=len(choices) * ROW)
```

- Is it open (to highlight the anchor): add `return_extras=True`; the third
  value is the popup's state, None while it is closed.
- Name or key the call (`name='options'`), as for any call under a condition.
- A view that takes the keyboard by itself (`focus=True` on `draw_editor`)
  asks `cache.focus.within(node)` first: the keyboard is with the view or with
  a popup opened from it. Taking it back from one's own popup would close it.
- A popover whose being open is a model's (the editor's suggestions, its find
  bar) stays a caller-declared `melty_window=True, content_offset=(0., 0.)`
  view: the caller declares it while its model says so.

Cost: a closed popup has no node, no state and no body. Its call is the
declaration's identity lookup, about 0.84 us in each run of its caller and
nothing in a frame the caller does not run in. With no popup open and no
press just handled a frame pays two truth tests. Measurements:
[the 2026-11-12 pass](#focus-stack-and-temporary-popups-2026-11-12). The
rules are the module text of [focus.py](../meltygui/core/input/focus.py), the
tests [test_gui_focus.py](../tests/test_gui_focus.py).

### Context menus

`@context_menu({label: function})` above `@gui` gives a view a right click
menu ([context_menu.py](../meltygui/core/input/context_menu.py)). It is a
decorator of its own and no argument of `@gui`; how to use it is
[section 7 of the guide](GUI_VIEW_GUIDE.md#7-popups).

| | |
| --- | --- |
| The decorator | Writes the view's options into `MENUS` and a step into `AFTER` (gui_prototype.py), both by view name, and hands the view back as it was. Rows are by name so that a source edit's new options are the ones live views read. |
| A right click | The router (`ImGuiInput.right_click`) tells a click from a drag by the pointer's travel (`CLICK_PIXELS`), on the release. `click` walks from the hit view up its parents and gathers their options, innermost first; an immediate root's come last (`ImGuiInput.root`). |
| Whose popup | The innermost view that has options. It is run again, and after its body its `AFTER` step declares `draw_context_menu` with `popup=`: the menu is a child of the view it was opened on. It is placed from that view's corner, goes when the view goes, and on a view inside a popup it is below that popup, which stays open with it. With only an immediate root's options the surface declares it, with no parent. |
| Submenus | An option that is a dict of options. The menu calls the dropdown's list (`options`, [choice_view.py](../meltygui/view/common/choice_view.py)) as a popup of its own for the selected row, keyed by the row, and is handed the function picked in it, at any depth; it then calls it for the row's view as for any option. Nothing in the router or the decorator knows of submenus but the decorator's check. |
| The menu | `meltygui.rust.draw_context_menu` ([context_menu_view.py](../meltygui/view/common/context_menu_view.py)), an ordinary popup view: the popup rules above apply (a press outside, Escape, the keyboard, staying on the surface). |
| A pick | `call` fills the function's parameters by name from the state of the option's view (which reads every parameter, a passed value included), plus `draw_state` and `cache`, and calls it. An exception is printed and the app goes on. Then that view and its parents are invalidated, and the menu closes. |
| Nearest wins | A view that asked about the right button, between the pointer and the nearest view with a menu, keeps the click and no menu opens. When the menu is nearer, that view is not told the press (`deliver`). |

`AFTER` is the one thing added to the core for it: a step that runs after a
view's body, inside its execution, for the views that have a row. The plan
wraps only those bodies (`followed`, beside `asking`), so a view without a
menu is bound and run as before. With no `@context_menu` in the app a frame
pays one truth test of `MENUS`; with some, the router looks at the right
button once a frame, and a view that has a menu pays its wrapped body and one
test of `ImGuiInput.menu` in each of its runs. Measured for views without a
menu, 16 alternating headless runs before and after (median, range): an
immediate call 1011 (993 to 1057) to 1030 (1001 to 1097) ns, a retained child
that reruns 3828 to 3806 ns, declaring an unchanged child 1255 to 1257 ns,
creating one 14668 to 14602 ns. The per-frame tests were not measured.
Tests: [test_gui_context_menu.py](../tests/test_gui_context_menu.py).

Limits: an immediate view other than the root has no menu. A decorator taken
off by a source edit leaves its options until the app restarts (a row is only
ever replaced). Closing a menu that was opened inside a popup which takes no
keys closes that popup too: a defect of the popup rules, not of the menu
(`52bf7426ee1f`).

### Inspection in the context menu

An experiment (2026-12-16, worktree `meltygui-inspect-menu`, one of three variations: here the
menu owns it). `meltygui.inspection_gui(view)` at module level registers an `@gui` view of a dict.
A right click on any view then shows that view as the first section of the standard menu, drawing
the arguments of the call that drew the clicked view; an edit there is written into the code that
determines the argument, and the app shows it in the same or the next frame.

```python
@gui(width=None, height=None)
def draw_inputs(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)

meltygui.inspection_gui(draw_inputs)
```

| | |
| --- | --- |
| The menu | `click` adds an `Inspection` to the `Menu`; `draw_context_menu(inspect=)` calls the registered view above the options and asks for a popup that fits it (`wanted`). With options around the view it is their menu, a popup of the innermost view that has any; with none it is the inspection alone, declared by the surface like the menu of an immediate root. A view that uses the right click itself keeps it, and a right drag opens nothing. |
| The call, on demand | Nothing is recorded while no menu is open. `Inspection` watches the clicked view's body with `sys.monitoring` (one code object, `PY_START`) and has the view and the views around it run again; when the body begins, the Python stack is the path to it, and `input_trace.capture` keeps it. Under an immediate root the root's body is watched too, so the views run where it calls them. Closing the menu removes the watch. |
| Where a value comes from | `input_trace.trace` reads the argument's expression in the caller's frame: a literal, a class or module field, an item of a dict, a parameter (followed into the caller's frame), a local (to what assigns it), a helper that only hands a value on. No property is run. |
| Computed arguments | `Derived`: the expression is run once more on a layout tape (`Replay`), every number it reads a seed and every helper beside the app the layout tracer's instrumented copy (`layout_trace._Compiler`, now also for a helper read for what it returns, with the numbers written in it as seeds). The seeds are the inputs; a written result is solved for the first field that moves it, by the tape's own finite replay. A replay that does not give the value the view was called with is not used. |
| The dict | `Inputs` (model/inputs_model.py), a `dict`: `{parameter: value}`, after a computed argument its expression as a key (`'boost(Mix.gain)'`) holding what it is computed from, then the call around it (`'channels()'`), read when opened. `where(key)` is the file and line a write changes. |
| A write | A class field goes through `Source(cls).tree` (which puts it on the live class), a module name through the file's tree and the module, a literal by a splice of the file and a recompile of the one function that holds it (`recode`: same function objects, new code). `@save` classes kept in a pickle are written live only. |
| Revert | After the first write the menu has one more option of its own: it writes back what every place written through this menu held before. |

Measured on a reserved desktop (Ryzen 9 7950X, CPython 3.12, hidden window; `tests/benchmark_gui_redraw.py
--trees 5:4,2:512 --hot --frames 600`, three interleaved rounds, mean ms): 512 views redrawn 3.91, 3.75,
4.35 before, 4.09, 3.57, 5.26 after and 3.58, 4.23, 3.86 with a view registered; an unchanged frame 0.148,
0.145, 0.162 / 0.153, 0.139, 0.198 / 0.139, 0.157, 0.147. The rounds differ by more than the variants do.
`tests/benchmark_gui_inspection.py` (median ms, three runs agree to 3%): an idle frame 0.0247 with and
without a registered view, the pointer moving 0.120 both; the frame that opens a menu 0.36 with options
only, 1.24 with the inspection (13.9 for the first menu of the process: the tracer is imported and the
file read), then 0.44 for the frame it is resized in; an idle frame with the menu open 0.029; a frame in
which the inspected view runs 0.19 against 0.12 closed; a write 0.14 (a field, solved) and 0.16 (a literal).
Two more rounds after the change to `_propagate` (same commands): 512 views redrawn 3.72, 3.99 before,
4.14, 3.92 after and 3.71, 4.13 with a view registered; an unchanged frame 0.141, 0.149 / 0.160, 0.146 /
0.143, 0.158; idle 0.0257 without and 0.0249 with a registered view; the first menu of the process 7.6
in that run (8 to 14 over the runs).

Limits: the first menu of a process takes more than a frame. A value whose source is not found
(passed by the host, bound by a loop or an unpacking, a property) is shown and ignores a write, and
looks like any other row. A literal inside a closure is written to the file and runs from the next
launch. Decorator arguments (`@gui(height=50)`) and parameter defaults are not shown. A helper is
followed where it is a plain function in the app's own folder. An inspection whose menu is the
surface's (no options around the view) closes a popup the view is in.

Double runs, kept apart. (1) Stock, not changed here: picking an option runs the clicked view twice in
that frame (the red mark, briefly). It is the same with nothing registered and with a view
registered, and opening a menu runs nothing twice in any of the three
(`examples/inspect_inputs_shots/stock_solo_double_run_check.py`, its log beside it). (2) Stock, fixed
here because every edit in the inspection showed it: a view that returns its child's edit of the
same value (`return draw_any(input_value)`, the registered view of the example) ran that child twice
in the frame of the edit. `RetainedGui._propagate` now tells the views of a value once a frame; a view
that hands the edit on has the ones that already ran run in the next frame
(`examples/inspect_inputs_shots/baseline_double_render_repro.py` is the pair of views on stock). (3) The
inspection's own, fixed: a write ran the views again in the frame it was made in, also when one of
them had already run in it (the view that lost the pointer's focus to the menu runs once for that, and
under an immediate root the app's view ran before the root's body): the pass is the next frame's then
(`Inspection.rerun`).

The menu follows the inspection: its body measures the registered view in each run, paints the
options under what it measured and has the menu declared again at that size
(context_menu_view.py, `shown` and `wanted`), so a branch opened or shut and the `Revert` option
move the options at once, whichever press it was.
Tests: [test_gui_inspection.py](../tests/test_gui_inspection.py), [test_input_trace.py](../tests/test_input_trace.py).

### Default views: `draw_any`

`draw_any` draws a value with the view registered for it and is called like that view. A value
that is read by keys goes to `draw_collection`, which draws every item the same way; such a value
among them is a branch that a press opens.

What is read by keys is decided by type, in [keyed.py](../meltygui/core/rendering/keyed.py): a dict
and anything with `keys`, `__getitem__` and `__len__` (a mapping proxy, `UserDict`, `ChainMap`, an
h5py group, a DataFrame), a list, a tuple and a deque by index, a dataclass and a named tuple by
their fields, a `SimpleNamespace` and a `DictConversion` by their attributes. A type's `Keyed` is
four functions (`keys`, `get`, `put`, `count`) and is all `draw_collection` knows of it; without a
`put` (a mapping proxy, a frozen dataclass) its values are read only. Plain tuples are rebuilt
on edit up to the nearest writable parent or returned to the caller. Another type is one
registration, by type or by name:

```python
from meltygui.rust import keyed_as

keyed_as('Module', keys=lambda module: [name for name, _ in module.named_children()], get=getattr)
```

A view registered for the type, a shape or the name still wins over `draw_collection`.
The code of a `Source` is such a value: `draw_any(source.tree)` draws it as keys and values, and an
edit there is a splice of the text ([Native editor](NATIVE_EDITOR.md#sourcetree-the-code-as-keys-and-values)).

```python
from meltygui.rust import Shaped, draw_any, is_default_for

@is_default_for('tint', Shaped(tuple, (3,), float))     # a name and a shape; a type works the same
@gui(listen=())
def swatch(input_value: tuple, width=0., height=0.):
    ...

changed, settings = draw_any(settings, name='settings', expand=2, left=8, top=40, width=420, height=600)
```

The public names are in `meltygui.rust` ([rust.py](../meltygui/rust.py)): `draw_any`,
`is_default_for`, `Shaped`, `Keyed`, `keyed_as`, `draw_collection` and the value views. Importing it loads nothing; a
name is loaded from its module when it is first asked for.

`@is_default_for` goes above `@gui` and takes types, names and `Shaped` patterns in any mix. The
most specific registration wins: the name the value is drawn under (`name=`, or its key in a dict),
then its shape, then its type and base classes, then `Keyed` (every type that is read by keys),
then `object`. A string also matches a type by its `__name__`, for
types the registering module should not import. A later registration replaces an earlier one, so
an app overrides a built in view. The built in ones are `draw_bool`, `draw_int`, `draw_float`,
`draw_str`, `draw_none` and `draw_value` (a bounded `repr` for the rest) in
[value_view.py](../meltygui/view/common/value_view.py), and `draw_collection` in
[dict_view.py](../meltygui/view/common/dict_view.py). Each module's docstring says how to change it.

Cost (`tests/benchmark_gui_any.py`, hidden window, no swap, 2026-11-12): routing a value takes about
0.1 us. A dict's frame does not depend on its size, 1,000 against 1,000,000 entries: idle 0.2 ms,
a wheel step 0.5 ms, a fling of 30 rows a frame 1.1 ms, dragging a number 0.4 ms, a typed character
0.4 to 0.5 ms, opening a branch 1.2 ms. The frame a dict is first shown in lists its keys: 1.5 ms at
1,000 entries, 2.5 ms at 100,000, 15 to 18 ms at 1,000,000.

Not there yet: rows of different heights, sets, add / delete / reorder,
search, undo of an edit. (An enum is `draw_enum`, [enum_view.py](../meltygui/view/common/enum_view.py); a colour `draw_color`.) `meltygui.draw_any` is still the legacy one.
Every row keeps its view state once it was shown, about 1.5 to 3 KB a row (see the known issues).

### Results from other threads

A view whose background result arrived asks for another run. The injected
`cache` offers two ways, and nothing else of it is safe off the render thread:

```python
node = cache.current
wake = lambda: cache.wake(node)        # for a Python thread
handle, token = cache.waker(node)      # for a native thread that never takes the interpreter lock
```

`cache.waker` returns a C handle and a token. The native thread calls the handle
with the token; that queues the token and rouses the window system's event wait
(`window_api.poke`: GLFW's empty event, the native Wayland wake socket). The
frame loop turns queued tokens into `cache.wake(node)` in `app.run`,
`NativeApp.frame` and `cache.flush()`. The queue is `Wakes` in
[wake.rs](../native/gui_prototype/src/wake.rs); the Python side is `waker`,
`drain_wakes` and `close_wakes` in `core/windowing/glfw_utils.py`. A Python
worker that computes between frames must also give way to them:
`glfw_utils.park()` between pieces of well under a millisecond
([why](NATIVE_EDITOR.md#rules)).

A model that is read as a plain value (`errors=analysis.errors`) is read in
its caller's body, so it is the caller that has to run again when a worker
swaps the value. `Readers`
([gui_readers.py](../meltygui/core/rendering/gui_readers.py)) does that for
any model: `readers.note()` in the getter records the view whose body is
running, `readers.wake()` (thread safe) runs every recorded view again;
called from a view's body (a source landed in the run tells its models), a
reader that runs or ran in this frame runs in the next (`wake_next`). A
host that runs its root on every frame has nothing recorded and gets a frame
request, as before. Without it a cached root keeps passing the value it read
on its last run ([test_gui_readers.py](../tests/test_gui_readers.py)).

### Relative layout

The [style guide](GUI_STYLING.md#measured-relative-margins) covers the
current interface. See the [design direction](GUI_STYLING_REVIEW.md#design-direction)
for what should survive an edit and the [evidence](GUI_STYLING_EVIDENCE.md)
for what currently does.
The [automatic differentiation walkthrough](GUI_LAYOUT_AD.md) follows
one submission from source reads through directional queries, independent
inputs and a verified placement. The [experiment plan](GUI_STYLING_EXPERIMENTS.md)
records which stages are still unverified on ordinary screens.

**Ownership and movement.** In the ImGui binding, `visual_hierarchy.h`
groups original paint by containment, alignment, repetition and whitespace.
The first submission starts from an empty tree. On a changed batch the
grouping pass uses previous neighbors to resolve ambiguous breaks.
`Tree::update` skips identical submissions. When geometry changes,
`Partition::memory` adjusts a split threshold using the previous immediate
owners of two representative leaves. Different rows can share a section
even when those owners differ. This explains how a rigid translation
can trigger a new split. See the [paired controls](GUI_STYLING_EVIDENCE.md#history-and-grouping)
before changing how the hierarchy uses history.
`visual_paint.h` resolves distinct boundaries per side. The same tree can
suggest that a chart belongs to a row without telling us whether moving
the row will grow its panel.

**Measured placement.** [Layout.draw](../meltygui/core/styling/layout_style.py)
selects the path for a retained scope. The entry point is
[`_draw_layout`](../meltygui/core/styling/relative_style.py). With the
measurement binding available, it can run for a margin on a capture that
is not itself scrolling. An ImGui child inside it may still scroll.

- Native rules handle ordinary supported margins and provide the fallback.
  Existing fills still supply the levels for relative colors and radii.
- For eligible Python bodies, [the tracer](../meltygui/core/styling/layout_trace.py)
  uses [Rust Source](../native/source/src/layout.rs) to trace geometry through
  helpers and decisions. It prepares a plan and records the executed path.
  The binding’s `layout.h` and `layout.py` answer questions about edge movement
  without calling the application again. A change of branch can require a new
  recording. The retained plan does not cache all possible branches.
- [Children](../meltygui/core/styling/layout_children.py) observes selected
  cursor reads, length contributions, wrapping edges and column partitions
  inside child windows and hosted apps. This path shares allocation checks
  with the retained solver. It recognizes specific source expressions and
  can miss an equivalent calculation written through another helper.

**Reading a placement result.** Trace the route before interpreting
`capture.layout.applied`.

| Entry | What happens |
| --- | --- |
| [Embedded frame loop](../meltygui/core/rendering/gui_module.py) | `Layout.draw` gives the app the scope for this call. The hosted view calls `Layout.hosted`, which runs `Children.hosted`. `Children.draw` sets `applied` when it records rows or partitions. |
| Direct body naming `begin_child` with the row binding | `Children.direct` tries to compile local measurements. Unsupported bodies draw normally. |
| Other eligible retained body | The general plan needs a nonempty list or tuple argument, traceable source and supported painting calls. It records, selects adjustments and tries to commit the recording or reuse a checked placement. |
| Explicit inverse experiment | [The solver probe](GUI_STYLING.md#infer-a-placement-from-a-visual-group) asks for a particular geometric change. Track the objective, usable input directions, fit and replay separately. |

In the hosted readout, an unset flag at the last frame does not say
whether the general solver could fit a supplied set of equations. The
positive control exercises recognized rows. Conversely, a set flag alone
does not verify that the enclosing paint, clip and hit regions agree.

**When reuse goes wrong.** [`_matches`](../meltygui/core/styling/layout_inverse.py)
checks the root, shallow argument signature and recorded numeric fields.
An unchanged outer item can take a different branch or acquire a new nested
row. Offsets keyed by site and object can then miss their target. A body
rerun can still reuse its recording. Compare the same intermediate input
against a fresh recording. Distinguish this from grouping history and from
native scrollbars responding to the previous frame's content.

[Layout relations](../meltygui/core/styling/layout_relations.py) join records
within a window to the objects supplying measurements. An index addresses an
element for one submission. The inspector and solvers query only the needed
differences and directions. [Exploration](../meltygui/core/styling/layout_basis.py)
uses QR and singular values to identify independent responses. The
[inverse solver](../meltygui/core/styling/layout_inverse.py) and joint
margin path use `Fit` to select adjustments and replay the requested change.
[Axis checks](../meltygui/core/styling/layout_axes.py) validate the remaining
space before signed gaps are added, preserving deliberate overlaps.

**Limits of verification.** Native `layout_commit` updates recorded items and
vertices on the recording frame. Later submissions apply verified offsets to
the drawing calculations. Paint bounds, allocation, hit bounds and clipping
can differ. Clip pushes are missing from the tape, and cache validation can
miss Boolean branches. Check pixels and input in addition to record equality.
See [shared tests](../tests/test_layout_relations.py) and the
[gauntlet](DEVELOPMENT.md#the-imgui-layout-gauntlet).

### Class styles

A class supplies the raw inputs of a style. A block keeps its normalized
snapshot until the next push, so changing the class inside a block leaves the
current push and pop paired. A decorator records the class with its style row.
The native frame queue watches class namespaces on CPython 3.12 and later.
The callback only queues a token. On the render thread, `class_style.py`
compares inputs and marks affected blocks or decorated subtrees for redraw.
On 3.11 this comparison takes place at the start of an existing frame.

### Relative fonts: `style(font_size=...)`, `style(weight=...)`

A font is relative to the font around it ([the interface](GUI_VIEW_GUIDE.md#10-drawing),
[what was decided](GUI_REQUIREMENTS.md#18-styling)). It is a property of
[relative_style.py](../meltygui/core/styling/relative_style.py) like `margin`: a rule or a
number above a view or around a part of a body, found by `Levels.rule`, told to the
view's recorder as each run begins (`DrawCapture.refont`) and again where a block opens
or closes in a body (`fonts`, `font_open`, `font_close`). How it reaches the text:

- **Views, blocks and pushes set the layout font.** The binding's `FontRun` keeps the
  written and styled font at each push. The existing layout path still measures with it.
- **Opaque fills set the drawing font.** In `relative_style.h`, `Style::step` keeps
  the font for each fill only when relative rules or stops are active. It uses the same
  parent as colour and radius. `ImDrawList::AddText` shares the colour lookup with
  `Style::text`, preserves the authored offset and scales the selected font at the UI scale.
  `RetainedCapture::seat` also checks the font under a child. A changed fill can therefore
  redraw a cached label even when its colour and rectangle stayed the same.
- **Flow text and margins share a width.** `TextEx` resolves the font at the item's
  origin before measuring. For wrapped text, `Style::wrap` applies the same horizontal
  insets as `RetainedCapture::cascade`. ImGui advances the cursor once and owns the
  resulting item and hit rectangles. If the text extends past the box, the cascade
  expands the drawn bottom, keeping the original bounds for containment and font
  selection. Only margins add extra height after layout. No prior painted size is
  fed back as a new constraint. Explicit draw-list coordinates and custom widget
  geometry stay under the caller's control.
- **Box labels** use the binding's private `_box_text` measurement before
  laying out a control. It projects the same font steps from the view's
  enclosing fill that `Style::step` will use for the box. Collections keep
  one pitch across all rows using the deepest open branch, independent of
  scroll position. Segmented controls reserve the larger width of each
  label in its selected and unselected states so selection leaves hit areas
  in place. Explicit clipping boundaries still apply.
  The retained graph includes margin growth in content height before
  computing the scroll limit. If an old vertical offset is past that limit,
  the executor corrects it after measurement and requests the newly visible
  rows once on the next frame.
- **Which font an answer names** is the host's: `FontManager.tell` gives the binding the
  fonts of the atlas after each bake (`set_style_fonts`: font, family, authored size,
  weight), and `FontManager.sized(family, size, weight)` is asked once per bake for a
  size that is not in it. It is `styled_font`: the nearest half point and native face,
  icons merged at their authored ratio.
- **A size that is not baked** is queued like any font (`_get`) and baked beside the
  frames; until then a stand-in draws its text from the nearest baked size of the same
  face (below). The bake runs every view again, as it did before (how: the epoch, below).
  The sizes a first frame asked for are in the app's font hint, so the next launch has
  one size of each of their faces and weights at boot and bakes the rest beside it.
- **The font around a view is part of its call**, in every app, with a style or none.
  The wrapper of every view call reads the font in force there as a number
  (`imgui.style_font()`: the family, size and weight as written and as styled) and adds
  it to the stamp the remembered declaration is compared by (`RetainedGui.gui`,
  `around` and `stamp`). Under the same font the call is finished natively as before;
  under another one nothing remembered applies, the view's recorder is told
  (`Levels.letter`, `DrawCapture.around`) and the view runs again, inside its caller's
  run. So a view whose rule has the outer font as its `parent`, and a view under a font
  its caller pushes with `imgui.push_font`, follow that font, and a view whose font did
  not change does not run. The binding keeps its last answer while the font is the same
  (`font_here`), so the read is 34 ns a call.
- **A view run alone** begins with the font that was around its last call (kept as
  family, size and weight, since a bake replaces the fonts), with or without a rule of
  its own: ImGui has the host's font there, not the caller's. The binding is told the
  fonts of each bake at once (`FontManager._bake`, `RetainedGui._renew`), so every font
  of the atlas has a number from the first frame on.
- **An immediate root** (`use_cache=False`) is no view, so nothing records its text.
  The font its `@style` gives is pushed for its body as the host's tree begins
  (`Levels.enter`, the binding's `open_style_font`), and so is a block in that body
  (`style.push` outside a view). `FontLoose` tracks fills for the lifetime of a relative
  font scope there. A font the body pushes under it keeps its offset, and
  the views called there begin with it. The first such push of an app with no other
  style gives the views recorders that take a style (`Levels.loose`).
- **The first frame of a lone block.** A view whose body pushes the app's first style
  still has the binding's own recorder in that run; `Levels.push` tells it the block's
  fonts all the same, so the sizes are asked for in the first frame, which a surface
  holds while one is of a face or weight with no baked size.
- **A rule that reads a live value** is asked again where it comes into force
  (`recheck`); when it answers anew the views drawn with it run again (`Levels.turn`).
- **What runs every view counts an epoch** under a host with a tree: a bake (the packets
  hold glyphs of the old atlas) and a rule written since they ran. Both used to mark
  every view, which then ran in the frame's input pass, ahead of the tree, where a
  caller with a new value, size or font for a view ran it a second time. Now no view is
  marked: `RetainedGui._renew` counts `epoch`, which is part of every call's `around`
  like the font, so each view runs where the tree declares it, with the views inside
  it, once. A view the frame's input ran since the epoch began (`drawn`,
  `Executor.ran_since`) has the new atlas and rules and is left alone; the views it
  called were declared in that run and ran with it. Both are looked at where the input
  pass begins (`_take_later`; a host with no input pass: where its tree begins). A host
  with no tree marks every view as before (`flush`, `Levels.refresh`).
- **A source edit that lands inside a frame is the next frame's** for what already ran.
  An edit can land after the input pass or in the tree (an editor that saves in a body,
  a tool). A rule written then is not looked at until the next frame's input pass
  begins (`RetainedGui.marked`; `frame` asks for that frame), and a view whose code
  was replaced and that already ran in this frame runs in the next
  (`RetainedGui._edited`, `wake_next`); one that has not run yet runs now, as before.
  So no body runs twice in the frame of an edit: once before the edit as it was, once
  in the next frame as edited. The recorders an app's first style block asks for
  (`Levels.held`) are swapped at the same place, where the next frame's input pass
  begins, so a view that frame's input runs has one and the tree leaves it alone.
- **A worker's wake that lands after its view ran in the frame is the next frame's.** A
  `cache.wake` from a thread (a file read, a lookup, a reading's C waker) is served by the
  frame's next flush; one for a view that already ran since the input pass goes to
  `wake_next` there (`RetainedGui.flush`), so a fast worker does not run it twice. A host
  without an input pass (the legacy bridge) never serves `wake_next`: there it runs at once.
- **A frame that resizes the window runs its views with the tree.** The input pass's flush
  ran a view that is woken every frame (one holding a live widget, `ImGuiInput.active`) at
  the old size, and the tree then ran its caller for the new size and the view again. With
  a new window size and no button pressed or released since the last sample,
  `process_host_input` leaves the flush out and answers True, and the host leaves its own
  out too (`_GuiWindow.draw`): what the input woke runs where the tree declares it, once. A
  press or release in such a frame still runs in the input pass.
- **The common views lay out from the line** of the font they are drawn with:
  `row()` in [value_view.py](../meltygui/view/common/value_view.py), `pitch()` in
  [dict_view.py](../meltygui/view/common/dict_view.py). `ROW` there is that row at the
  UI font, for sizes worked out with no font in force. A view called in a body has its
  own font, which a rule can make another than the body's (`lambda parent: parent + 2`):
  `row(1)` is the row of a value view called here and `pitch(1)` that of a dict called
  here (`imgui.style_font_inside`, which asks the rule ahead). A dict's row is as high
  as the larger of its key's line and its value view's.
- **A size or weight out of range is the nearest in range**, written or answered: 4 to
  96 points, 100 to 900. `scalar` takes any number and the binding clamps where the
  font comes into force (`FontRun`), so the two forms cannot differ.
- **Limits.** A bake costs the whole atlas again (see the numbers in the requirements).
  A dict's rows are all one height, so a value view that pushes a larger font in its
  body, or has a `@style` of its own, is cut at the row. A popup is measured where it is
  declared, with the font there (a context menu, a dropdown's list: its width; the
  list's height follows the list's font). A view that ran in a frame before a source
  edit landed in it is drawn as edited one frame later.

### Levels: `style(level=...)` and `style(font=...)`

The typeface is relative like the size, and a list for `font`, `font_size` or `weight` is stops
that text sits on at a place ([the interface](GUI_VIEW_GUIDE.md#10-drawing),
[what was decided](GUI_REQUIREMENTS.md#18-styling)). It rides on the relative fonts above:
the same recorder calls, the same stack of font levels, the same stamp of a view call.

- **A font level carries the place and the family.** `FontLevel` in the binding's
  `relative_style.h` holds the family, size and weight as written and as styled, and the
  place. A view's rules are `FontRules`: one `FontRule` each for sizes, weights, faces and
  places, each a rule, a given value or stops (a list interned by `stops_keep`).
- **A view beginning or an opaque fill moves the place**, `FontRun::entered`: to the number its style gives,
  else to what its `level` rule makes of the place around it, else one stop on. The place is
  held to the longest list. Then each property with stops reads them at the place
  (`font_stop`: linear between two stops, the nearer one for a family), and each with a rule
  or a number does what it did. A block opens the same way without the step (`font_open`), and
  a `push_font` keeps the place (`FontRun::push`).
- **A family is a number.** The `Font` members that are no icon merge are numbered first
  (`_FAMILIES` in [fonts.py](../meltygui/core/styling/fonts.py)), the names an app wrote after
  them (`_NAMED`). `relative_style.faced` turns a name into its number where the style is
  written and `found` drops one with no font where the binding is told; `facing` wraps a face
  rule so it is given and answers names. `FontManager.sized(family, size, weight)` gives the
  font as before; for a named family `styled_font` picks the nearest face of the family's file
  table.
- **A pushed font of another typeface keeps it.** `FontManager.tell` passes the typeface of
  each member family (`_KIN`, by file); `FontRun::push` gives a pushed font the family around
  it only when it is of the typeface the code wrote around it, so the code font and the icons
  stay what they are under stops.
- **Where a name comes from.** `fonts.family(name)`: a shipped family (`_SHIPPED`), else a
  `Named`. Its lookup is a thread (`melty-font-lookup`, `Named.seek`) that takes the name as
  a file path and else runs `fc-list` for the family (`listed`, a `posix_spawn` with the full
  path), and makes the table of weight to file from the faces that are fonts (`lookup`,
  `faces_of`, `readable`). Lookups are let go with the boot bake (`seek` from
  `FontManager.prewarm`, after `expect` read the hint; a host that bakes without it: the
  first frame that asks), and a name written after that is looked up at once. The answer
  waits in `_ANSWERS` and is taken on the render thread between frames
  (`FontManager._answered`, from `flush_pending` and `expect`); a new answer counts as a rule
  edit, so the views run once with it. No lookup runs on the render thread. A frame that drew
  with a name still looked up adds it to `_WANTED`, which `waiting()` reports, so a first
  frame is held like one whose fonts are not baked.
- **The hint carries the table.** A named face is one token in the font hint:
  `face:<name>@<size>@<weight>@<weight>=<file>,...` (`_pack` escapes it). `expect` gives a
  `Named` that table when each of its files is a font (`readable`), and a name that has its
  table is not looked up: a warm launch starts no thread and no process. Any other token
  leaves the name to its lookup. A hint from before has no such token and loads as it did; an
  older meltygui skips the token.
- **A new size draws at once.** A font asked for that is not baked is queued and
  answered with a stand-in (`FontManager._stand_in`, the binding's `font_stand_in`): the
  letters of the nearest baked size of its face (any face when none is, once the first frame
  is on screen: `FontManager.booting`, ended by `app._first_frame_presented`), scaled to its size,
  with the advances, ascent and line height of the real font, so layout does not move when it
  arrives. After the frame, `Melty.post_frame` calls `FontManager.dispatch` (GL and native
  hosts alike): one `Bake` of the
  atlas with the new fonts, filled, packed and hinted (FreeType, `imgui.set_freetype` with
  freetype-py's library) on a thread, into a `FontAtlas` of its own. The first frame after it
  ends takes it in `flush_pending`: the renderer (GL or Metal) uploads it as one byte of coverage a texel
  over frames, 8 MB a frame (`stage_font_texture`), then `_FontAtlas.adopt` swaps it in, the
  bake count moves and every view runs once. Fonts asked for while a bake runs go in the next.
  The shaders draw a glyph that is not one atlas row a pixel (a stand-in's, or text under
  `set_window_font_scale`) grey, the mean of
  its three stripes (`overlay_renderer.py`, `texture.rs`). A size no view asked for in the
  last `Toggles.Fonts.variant_idle_bakes` bakes leaves at the next one. Before the first frame
  no text changes style: a face with no baked size holds the frame (`waiting`) for a bake of
  one size of it between frames (`FontManager._seed`), and `prewarm` bakes one size of each face
  in the hint before it. A face (`FontManager._face`) is a font file, a weight its own, with the
  glyph ranges and icons it bakes with: the editor's mono has box drawing and icons, mono 14 not; every other size stands in,
  pixelated, and bakes beside the launch. Nothing is written to disk.
- **A file that is no font never reaches the atlas**, whose build ends the app on one.
  `readable(path)` reads the table directory for what stb_truetype needs (a known beginning,
  `cmap`, `head`, `hhea`, `hmtx`, and `glyf` with `loca` or `CFF `), once per change of the
  file (its mtime and size). It is asked where a name is looked up, where the hint is read,
  and before each bake for the faces of every named family (`FontManager._lost`): a family
  with a file that is gone or something else leaves the atlas and is looked up again, and
  its text keeps the family around it until that answers, and after if nothing is found.
- **What runs.** The place is part of the font a view call is stamped with
  (`imgui.style_font()` hashes it), so a view runs again when the place or family around it
  is another and not otherwise. A rule that answers anew runs the views drawn with it
  (`Levels.turn`); one of them that the frame's input already ran is left for the next frame
  (`wake_next`), and so is a view whose font around changed after the input ran it
  (`Levels.letter`) or that is called under a block that changed after the input ran it
  (`Levels.again`, with the views inside it), so no body runs twice in a frame.
- **Limits.** No fontconfig on macOS and iOS: a system name has no font there and draws with
  the family around it; a file path works everywhere. A collection gives its first font, a
  variable font its default instance, italics cannot be chosen. A new place between stops is
  a new size, which bakes the whole atlas (the numbers are in the requirements).

## Design decisions

### Stable identity without inspecting the input

Identity is hierarchical: app/window scope, logical parent, renderer, and local
discriminator. It never examines `input_value`, its type, contents, address or
hash. Explicitly supplying an application key is different from the framework
discovering identity from the input.

The renderer defaults to `__module__` plus `__qualname__`. `state_id='...'`
provides an explicit renderer identity for intentional renames or moves. Choose
distinct IDs for distinct renderers.

Discriminators have separate namespaces:

1. Explicit key, including `key=None`.
2. Nonempty name.
3. Occurrence among unnamed/unkeyed calls to this renderer in the parent execution.

Named/keyed calls do not consume occurrence counters. Counters reset per parent
execution and unwind on failure. Independent cached redraws reuse their resolved
identity rather than consuming another occurrence. Duplicate explicit identities
within a retained owner are errors.

Supported keys are exact builtin strings, signed 128-bit integers, None and
tuples of those types. Arbitrary object hashing is not used.

Stable IDs are deterministic 128-bit values: a versioned typed encoding hashed
with SHA-256, truncated to 16 bytes. Hashing happens on identity-cache misses.
There is no collision-detection layer, by design. Small runtime handles are used
for graph operations; they are not persistent identifiers.

### The value is the first parameter

A view's value is its first parameter under any name; `input_value` is only the
convention. The wrappers take it by position (`value, /, *more`). One value
travels to the retained graph as the node's input, which is what the cache
tracks: `cache.invalidate(obj)`, the edit a caller has not answered, the echo
of a returned edit. Further values are bound to the next parameters by name
(`bind_positional`), and a value passed by name is moved to the same place, so
both spellings behave alike. Lever: `FILLED` in
[gui_prototype.py](../meltygui/core/rendering/gui_prototype.py), the names a
call carries for the framework; a first parameter of that name is not a value.

Nothing passed is `ABSENT` (`inspect.Parameter.empty`), never None. `invoke`
([lib.rs](../native/gui_prototype/src/lib.rs)) then resolves the value in the
loop every parameter resolves in, and a returned `(True, value)` is written as
`draw_state.<name> = value` would be (`author`). A value the caller passed is
read through the state and never copied to it: `NativeState.value` is its
slot (told by `RetainedGraph.lend` when the node is made, and by every run)
and `borrowed` finds the value where it lives, on the runtime's stack
while the view's body runs (its `Frame`), else in the graph's node (`input`,
[retained.rs](../native/gui_prototype/src/retained.rs), reached through a weak
pointer), which holds what the caller last passed, or the view's edit until
the caller has answered it, for as long as the view is declared. The state so
adds no reference to a passed model or tensor, there is nothing to release
when a view retires, and what is saved does not change. A view that is gone
reads its own value again. An immediate view has no node: its passed value
reads while its body runs and raises `AttributeError` otherwise
(`NativeState.lent`: its last run was passed one). The graph holds no edit for a view
that owns its value and has nothing to settle (`commit`,
[retained.rs](../native/gui_prototype/src/retained.rs)); the view runs once
more instead, to show it (`_propagate`). Tests:
[test_gui_value.py](../tests/test_gui_value.py).

### One state object, a small fixed core

The fixed core is `unique`, `dlt_count`, and the geometry/context fields needed
by the renderer. Feature-specific fields come from each view's parameters and
injected state, rather than expanding one universal class.

Native state distinguishes resolved values, authored overrides and factory-owned
objects internally. This preserves caller/default precedence and ownership; it
is not a second persistence store. Generally, resolution is:

```text
explicit caller argument > authored/initial state > decorator default > injected or built by the type > signature default
```

Current geometry and context are injected by the framework as needed. The
serializer writes the actual native state object by field name and reconstructs
native slots on load. Slot numbers, graph handles and GPU resources are not saved.

### Session lifetime differs from capture lifetime

The existing `AppSession.draw_state_registry` and save/load pipeline own
persistence. There is no parallel archive of retired-view snapshots.

| Event | State objects | Rendering resources |
| --- | --- | --- |
| Ordinary cached frame | Reuse | Replay |
| Hide a view | Keep the same objects in the session | Retire draw captures |
| Evict an offscreen capture | Keep state and declarations | Release draw buffers |
| Show again | Reuse objects and parameter values | Recreate as needed |
| Checkpoint | Determine save eligibility without deleting live state | Remain usable |
| Close and reopen app | Restore eligible serialized state; prune unused records | Rebuild |

Save eligibility follows the declared/reachable view tree, not whether a cached
body happened to execute or whether every child is currently visible in pixels.
The existing `dlt_count` convention is retained: used state is refreshed, the
serialized countdown is decremented, and expired objects are dropped. Loaded but
unused state therefore does not accumulate across launches.

### Geometry is relative state, absolute positions are queries

The graph reads `left`, `top`, width and height from state slots. Scroll offsets
transform child content space rather than changing child positions. Content
offsets represent origins such as the area below window chrome.

Coordinate conversion is available mid-frame without drawing view bodies:

```python
cache.position(node)
cache.position(node, relative_to=parent, content=True)
cache.graph.convert_point((x, y), source=node, target=other,
                          source_content=True, target_content=True)
```

These use graph-local node handles obtained from `cache.current`, not
`draw_state.unique`. Cached absolute queries use a geometry-root revision. Cache
hits do not validate an ancestor chain. Rendering and hit testing primarily use
local coordinates, so scrolling does not demand absolute positions for the whole
subtree. The current prototype handles translations within one OS surface.

### Cache work follows changes and visibility

Actual state writes enqueue affected work. Position changes update placement;
scroll changes update viewport composition; size/content changes can rerender
the affected bodies. Unchanged primitive assignments do not invalidate work.

A local spatial index selects children for each viewport. Missing captures render
on demand; resident content replays. With `Toggles.Rust.auto_cache = True`,
cheap descendants share a pass and costly reusable subtrees can acquire raster
storage. Host roots and portals remain presentation boundaries. See
[automatic raster selection](GUI_AUTO_CACHE.md) for policy and measurements. Offscreen capture subtrees have a soft
256-tile/32-MiB budget, with visible and active resources protected. Eviction does
not discard state. Pure wheel gestures defer hover settling until scrolling stops.

## Implementation lessons and superseded approaches

| Problem encountered | Decision or correction |
| --- | --- |
| Native state survived frames but not app reopening. | Connect the native objects to the existing session serializer and registry. |
| Runtime allocation IDs and `id(surface)` could not identify views across launches. | Use deterministic scoped IDs, with separate runtime handles. |
| A 32-bit ID needed collision handling. | Choose 128 bits and omit collision detection. |
| Repeated calls collided; occurrence-only identity shifted under conditionals. | Use key, then name, then anonymous occurrence. Call-site inspection was discussed but rejected for cost and source-edit fragility. |
| Cached decorators were forwarded as explicit arguments and masked state edits. | Preserve which keys actually came from the caller. |
| A proposed snapshot/archive system retained hidden views indefinitely on disk. | Reject it; persist objects with exclusions and the original pruning lifecycle. |
| Retirement confused releasing captures with destroying in-session state. | Keep state through hide/show and eviction; prune across persistence boundaries. |
| Window movement lived in a graph rectangle and was copied to state only at save time. Hiding could lose it first. | Remove that duplicate authority, `save_window_geometry`, and `move_window`; use state parameters. |
| Absolute-position derivation mixed parent relationships, scroll compensation and special cases. | Make coordinate spaces explicit and keep queries independent of rendering. |
| Scrolling could invalidate every descendant or scan the whole graph. | Use local indexes, dirty queues, local-space hit tests and cached composition. |
| A metadata read built every child's ID just to retrieve a flag. | Add scalar queries for hot paths; keep diagnostic `info()` out of them. |
| The host title bar scanned all native states looking for a legacy main-window owner. | Supply the mask owner explicitly for prototype surfaces. This was a major live-demo cost. |
| Older tests rounded logical extents and read textures using truncated sizes. | Preserve fractional geometry, round allocation sizes, and compare with fresh-render pixels. |
| Culling prevented a zero-height ordinary view from being remeasured. | Keep non-scroll dirty work eligible; apply viewport culling where appropriate. |
| Legacy constraint edges retained old screen-space projections after scrolling. | Rebase derived projections at operation boundaries and use visible owners for layout hit testing/painting. |
| `window_pos` was an awkward tuple-only API; `left=5` initially did nothing. | Use independent `left`/`top` throughout calls, state, defaults, initial values and exclusions. Migrate old saved names only. |
| Moving a cached child in a non-scrolling parent updated hit geometry but not its captured image placement. | Queue changed child placements and update composition without rerunning bodies. |

## Validation and performance evidence

The positioning milestone passed **273 focused tests**, including GPU
pixels, identity, persistence, geometry, scrolling, layouts, widgets and chrome.
Live Wayland checks exercised scrolling, floating-window dragging, hide/show,
restart persistence and independent positioning axes. These counts describe the
recorded runs, not a claim that every repository test or platform is covered.

The recorded RTX 4090 scrolling benchmark used 600-by-400 viewports, 20-pixel
rows and already captured ranges. With 10,000 rows, median CPU submission/GPU
times were approximately 48/10 us at depth 1, 122/59 us at depth 8 and 361/226 us
at depth 32. All measured warm scrolls executed zero view bodies. Candidate work
and resident texture bytes were independent of row count between 100 and 10,000.

Those measurements preceded the final `left`/`top` cleanup; they are historical
evidence for the scrolling design, not fresh measurements from this documentation
pass. See [the full conditions and reproduction command](GUI_SCROLL_PROTOTYPE.md#measurements).

### Performance work after the geometry prototype

| Step | Finding or implemented change |
| --- | --- |
| Raw-versus-`@gui` benchmark | Established the expensive all-visible redraw case: 0.288 ms raw versus 19.034 ms per-view retained rendering for the original trivial workload. |
| Detailed profiling | Located repeated bridge/argument work and per-view FBO/upload/resolve costs. Identity hashing alone was not the explanation. |
| Eviction eligibility | Stopped rescanning unchanged protected captures. A matched control changed from about 327 us to 96 us for the unchanged graphics frame, without raising budgets. |
| Lazy acknowledgement | Removed an unnecessary retained-result lookup on unchanged declarations; measured CPU redraw improvement was about 2%. |
| Runtime calibration | Added immutable cost snapshots, deferred profile loading, bounded asynchronous GPU samples and opportunistic idle probes. No calibration work blocks the first presentation. |
| Automatic raster selection | Made shared command replay the default for cheap descendants, with optional cost/reuse-driven textures and stable state/input ownership. |
| Redraw fast paths (2026-11-10) | Remembered declarations, a native executor, a fused ImGui view scope, in-place packet capture and lazy layout transactions. Full redraw went from about 33 us to 6 us per view, a fresh mount from 55 us to 20 us; see [the fast-path notes](GUI_REDRAW_FAST_PATHS.md). |

The latest matched all-visible rerun measures **20.732 ms** per-view raster,
**14.422 ms** automatic with defaults and **14.291 ms** automatic with calibrated
costs, versus roughly **0.30 ms raw**. It uses 341 logical views in every mode;
raster boundaries drop from 341 to one. The CPU gap is reduced, not solved.
Defaults and calibration make the same decisions in these measured workloads,
so their small timing difference is not evidence that calibration is faster.

The automatic-selection milestone passed **314 focused tests**. Two additional
native-settings tests fail with a GLFW/native-Wayland pointer mismatch in both
automatic and disabled modes; that broader run is not reported as fully green.
Opaque transition pixels are exact, while tested translucent cases differ by at
most two RGBA8 channel values. See [the complete findings](GUI_AUTO_CACHE.md#measured-results-2026-11-07)
for timing conditions, resource counts, profiles and failure controls.

### Focus stack and temporary popups (2026-11-12)

Before and after `popup=` and `cache.focus`, four interleaved rounds of each
tree, pinned to one core, CPU submission time on a hidden GL window: medians
of the rounds' medians in ms per frame (spread of the rounds in brackets):

| Benchmark | Row | Before | After |
| --- | --- | --- | --- |
| `benchmark_gui_redraw.py --trees 5:4,2:512 --hot --mounts 5 --frames 600` | 5:4 full redraw (341 views) | 2.200 [2.171 to 2.299] | 2.231 [2.180 to 2.318] |
| | 5:4 root only | 0.651 | 0.647 |
| | 5:4 unchanged frame | 0.317 | 0.318 |
| | 2:512 full redraw (513 views) | 3.067 [3.052 to 3.285] | 3.053 [2.998 to 3.293] |
| | 2:512 root only | 1.464 | 1.441 |
| | 2:512 unchanged frame | 0.321 | 0.321 |
| | mount 5:4 / 2:512 | 7.097 / 9.827 | 6.841 / 10.084 |
| `benchmark_editor.py --lines 1000,10000 --frames 400` | idle | 0.203 / 0.204 | 0.203 / 0.205 |
| (1,030 / 10,036 lines) | type | 1.286 / 1.301 | 1.281 / 1.305 |
| | caret | 1.699 / 1.546 | 1.712 / 1.558 |
| | enter | 1.498 / 1.409 | 1.514 / 1.413 |
| | scroll | 0.387 / 0.393 | 0.391 / 0.393 |
| | fresh | 0.913 / 0.933 | 0.954 / 0.940 |
| | busy, find, word, errors | | within 1% |

Every row is inside its rounds' spread and runs the same number of bodies a
frame. `fresh` (20 frames into rows never painted) is the one to read with
care: it varies by 10% between rounds of one tree, and measured 4% higher
over ten rounds at 1,030 lines. Run with and without the colour swatch's
popup call in one process, that call accounts for under 2% of it: a swatch
painted for the first time now also resolves its closed picker's identity,
6.3 us for the swatch body against 2.6 us. Afterwards a closed popup call is
0.84 us in each run of its caller. Views that call no popup take no new
branch on the remembered-declaration paths; the check sits where a call is
resolved in full.

## Known issues, limits and next work

- Found on 2026-11-12, present before the focus stack: after its host closed
  an editor session (`Editor`) stays in a reference cycle that holds three
  native states (`pane`, `caret`, `band`), so the cycle collector frees them
  on whichever thread runs it. On a worker thread that prints
  `NativeState is unsendable, but is being dropped on another thread`. It
  shows in `tests/test_icon_picker.py tests/test_editor_view.py` in up to 7
  of 10 runs depending on the collector's thresholds (`gc.set_threshold`).
- A popup's anchor that is not inside a text view takes the keyboard from
  that text view when it is pressed, as any press outside a view that asks
  for keys does; the popup then gives the keyboard back to nobody.
- Found on 2026-11-11 while testing nested Melty windows, present before and
  after the caller-following change: with an editor (`draw_editor`) in a Melty
  window and another in a Melty window declared inside it, the text of the
  editor in whichever of the two windows was not clicked last is drawn as
  garbled glyphs, and that window is dimmed. Input and values are right. Not
  investigated.
- Initial declarations and CPU state storage remain O(number of declared views).
  The benchmark mounted 10,000 rows in roughly 0.4 seconds. It is not a virtualized
  declaration/provider API.
- Nesting retains independent state and packets in one host ImGui context. Automatic
  selection avoids mandatory per-view textures, but Python capture/declaration
  and populated layout-transaction costs remain. Soft residency budgets cannot
  evict visible/focused content; the hard texture budget remains.
- Large individual raw draw lists are not automatically tiled. Put scrolling
  content in cached child views; viewport-body drawing is fixed chrome.
- The legacy constraint solver still snapshots the whole solver for body/layout
  transactions. Warm scrolling avoids body execution, but cold/layout-edit costs
  need further work.
- The all-visible full-redraw CPU overhead is about 6 us per view after the
  [redraw fast paths](GUI_REDRAW_FAST_PATHS.md), against 0.7 us raw. The rest
  is Python declaration/execution orchestration and ImGui capture.
- Calibration is opportunistic on existing presentations; it does not wake a
  fully sleeping app. Its baseline covers the current RGBA8 GL cache operations.
  External ray-marching/CUDA/body work is not automatically included in replay
  measurements. An already-retained external texture can benefit both paths.
- Automatic selection is a bounded local heuristic, with roots and portals
  remaining raster boundaries. It is not a globally optimal cache partition.
  Tested translucent representation changes can differ by two channel values.
- A view that is no longer declared keeps its state for the session, so that it has it when it is
  shown again. A long list that declares only the rows in view therefore grows by one state per row
  ever shown: `draw_collection` measured 1.5 to 3 KB a row (140 MB after 45,000 rows were scrolled
  past), and the collector's passes over them reached 43 ms once. The rows in view stay at about
  1 ms a frame.
- Anonymous identity is intentionally sensitive to conditional omissions and
  insertion/reordering of anonymous calls to the same renderer. Names change
  identity unless a key overrides them. Module/qualified-name changes need an
  explicit stable `state_id` when continuity matters.
- Arbitrary mutable input is not content-hashed or watched automatically. Use
  explicit invalidation for external in-place model changes. Strings longer than
  4,096 characters (`PATH_ALIAS` in `retained_gui_prototype.py`) alias by
  identity like any other object, so a whole file's text is never hashed or
  compared per declaration: pass a new string, or a model such as `Source`.
- The wake handle rouses GLFW and native Wayland. The iOS host has no entry
  point to request a frame without the interpreter, and this host draws with
  OpenGL only.
- Coordinate conversion does not span different native OS surfaces. Rotations,
  scaling and a general transform system are not implemented here.
- Python body/signature edits have focused state-preservation tests. One
  faulthandler-instrumented live-edit run crashed while core files were being
  changed. Clean launches passed; general live-edit/native-module reload
  robustness remains unverified. The crash was not established to be a geometry
  or scrolling failure.
- Six legacy render-function pickle tests pass in isolation. Collecting them
  with chrome tests exposes `_LazyRenderFunc._fn` recursion, reproduced on the
  untouched baseline. Keep that test-order issue separate from prototype results.
- Coverage here is headless CPU plus Linux Wayland/OpenGL. It does not establish
  CUDA, macOS, Windows, release-wheel or native-ABI hot-reload correctness.

## Code and test map

| Area | Entry points |
| --- | --- |
| Public decorators/signature compilation | [gui_prototype.py](../meltygui/core/rendering/gui_prototype.py) |
| Native state, argument resolution, serialization | [lib.rs](../native/gui_prototype/src/lib.rs) |
| Stable identity and save eligibility | [identity.rs](../native/gui_prototype/src/identity.rs) |
| Relative geometry and spatial indexes | [geometry.rs](../native/gui_prototype/src/geometry.rs) |
| Retained reconciliation and scheduling | [retained.rs](../native/gui_prototype/src/retained.rs) |
| Capture and composition | [texture.rs](../native/gui_prototype/src/texture.rs), [Python bridge](../meltygui/core/rendering/retained_gui_prototype.py) |
| Automatic raster policy and shared replay | [gui_cache_policy.py](../meltygui/core/rendering/gui_cache_policy.py), [shared_replay.rs](../native/gui_prototype/src/shared_replay.rs), [global toggle](../meltygui/core/runtime/toggles.py) |
| Runtime cost calibration | [gui_calibration.py](../meltygui/core/rendering/gui_calibration.py), [native probes](../native/gui_prototype/src/calibration.rs) |
| Window/input/layout integration | [gui_window_prototype.py](../meltygui/core/rendering/gui_window_prototype.py), [gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py), [gui_layout_prototype.py](../meltygui/core/rendering/gui_layout_prototype.py) |
| Input events (`event`) | [event.py](../meltygui/core/input/event.py) (the vocabulary), `deliver` in [gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py) (the routing), `run_node` in [executor.rs](../native/gui_prototype/src/executor.rs) (injection and clearing); [tests](../tests/test_gui_event.py) |
| Keyboard focus and temporary popups | [focus.py](../meltygui/core/input/focus.py); the `popup` branch and `_fit` in [retained_gui_prototype.py](../meltygui/core/rendering/retained_gui_prototype.py); [example](../examples/gui_popups.py), [tests](../tests/test_gui_focus.py) |
| Context menus (`@context_menu`) | [context_menu.py](../meltygui/core/input/context_menu.py) (the decorator, the walk, whose popup it is), `right_click` in [gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py), `AFTER` / `followed` in [gui_prototype.py](../meltygui/core/rendering/gui_prototype.py), [context_menu_view.py](../meltygui/view/common/context_menu_view.py) (the menu, the arguments of a pick); [examples/gui_context_menu.py](../examples/gui_context_menu.py), [test_gui_context_menu.py](../tests/test_gui_context_menu.py) |
| Inspection in the menu (`inspection_gui`) | [inspection.py](../meltygui/core/input/inspection.py) (the registration, the watch, the writes' reruns, Revert), [input_trace.py](../meltygui/core/styling/input_trace.py) (the stack, origins, the tape replay, the recompile), [inputs_model.py](../meltygui/model/inputs_model.py) (the dict), `inspect=` in [context_menu_view.py](../meltygui/view/common/context_menu_view.py); [examples/inspect_inputs.py](../examples/inspect_inputs.py) (run `examples/inspect_inputs_disposable.py`), [test_gui_inspection.py](../tests/test_gui_inspection.py), [test_input_trace.py](../tests/test_input_trace.py), [benchmark_gui_inspection.py](../tests/benchmark_gui_inspection.py) |
| Wake from native threads | [wake.rs](../native/gui_prototype/src/wake.rs), `waker` / `drain_wakes` / `close_wakes` / `park` in [glfw_utils.py](../meltygui/core/windowing/glfw_utils.py), `poke` in [window_api.py](../meltygui/core/windowing/window_api.py) |
| Largest user so far | the [native editor](NATIVE_EDITOR.md): [editor_view.py](../meltygui/view/common/editor_view.py) |
| Default views | [gui_any.py](../meltygui/core/rendering/gui_any.py) (`draw_any`, `is_default_for`), [keyed.py](../meltygui/core/rendering/keyed.py) (`Keyed`, `keyed_as`), [value_view.py](../meltygui/view/common/value_view.py), [dict_view.py](../meltygui/view/common/dict_view.py); tests [routing and rows](../tests/test_gui_any.py), [views](../tests/test_gui_any_view.py) |
| Parameters built by their type, `draw_function` | `constructor`, `Ask`, `asking` in [gui_prototype.py](../meltygui/core/rendering/gui_prototype.py), `kind` in [lib.rs](../native/gui_prototype/src/lib.rs), [function_view.py](../meltygui/view/common/function_view.py); tests [built parameters](../tests/test_gui_value.py), [the function view](../tests/test_function_view.py); [example](../examples/gui_function.py) |
| Relative fonts | `style(font_size=, weight=)`, `Levels.tell_fonts` in [relative_style.py](../meltygui/core/styling/relative_style.py); `FontManager.tell` / `sized` in [fonts.py](../meltygui/core/styling/fonts.py); `FontRun` in the binding's `relative_style.h`; tests in [test_relative_style.py](../tests/test_relative_style.py) and the binding's `tests/test_style_font.py`; [demo](../../cleanslate/style_font_demo.py) |
| Levels and typefaces | `style(font=, level=)`, `place`, `found`, `facing` in [relative_style.py](../meltygui/core/styling/relative_style.py); `Named`, `family`, `seek`, `lookup`, `listed`, `faces_of`, `readable`, `FontManager._answered`, `FontManager._lost` in [fonts.py](../meltygui/core/styling/fonts.py); `FontRules`, `FontRun::entered`, `font_stop` in the binding's `relative_style.h`; tests in [test_relative_style.py](../tests/test_relative_style.py), [test_font_loading.py](../tests/test_font_loading.py) and the binding's `tests/test_style_font.py`; [demo](../../cleanslate/style_level_demo.py) |
| Session persistence | [app_session.py](../meltygui/core/runtime/app_session.py), [load_save_v2.py](../meltygui/core/conversion/load_save_v2.py) |
| Contract tests | [a view follows its caller](../tests/test_gui_immediate.py), [the value parameter](../tests/test_gui_value.py), [identity](../tests/test_gui_identity.py), [persistence](../tests/test_gui_persistence.py), [positions](../tests/test_gui_position_api.py), [scroll/geometry](../tests/test_gui_scroll_geometry.py) |
| Interactive and measured checks | [scroll lab](../examples/gui_scroll_lab.py), [benchmark](../tests/benchmark_gui_scrolling.py) |

Run graphics tests and the lab on a reserved agent desktop with isolated session
paths, following [Development](DEVELOPMENT.md) and the machine's desktop rules.
