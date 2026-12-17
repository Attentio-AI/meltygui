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

### Inspection (experiment `inspect-surface`, 2026-12-16)

`meltygui.inspection_gui(view)`, once at module level, makes every `@gui` view
answer a right click with its inputs: `view` is an ordinary `@gui` function of
a dict, drawn as a pane beside the context menu
([inspection.py](../meltygui/core/input/inspection.py)). The dict is an
`Inputs` ([inputs_model.py](../meltygui/model/inputs_model.py)): what the
caller passes, by parameter, and a write goes to the code that determines the
value and shows live. Try [inspect_inputs.py](../examples/inspect_inputs.py)
and [inspect_surface_rows.py](../examples/inspect_surface_rows.py).

| | |
| --- | --- |
| Whose it is | The surface's. Nothing is recorded per view, no body is wrapped and the clicked view is not run again: `context_menu.click` adds a row per view that has inputs (`inspection.rows`) and the menu is declared by the surface (`Menu.node` 0, the path of an immediate root's menu). `Focus.over` names the view it was opened on, so a popup around the click stays open. |
| Where a call is | `site`: the code of the view around it, read with `ast` from the `Source` file's text; of several calls to one view the one whose literals agree with what the view was last passed (`RetainedGui.invocations`), then the one in the same place among its siblings (`records`). |
| What an input is | `Scope.read` follows the argument back without running app code: literals, names assigned above, the parameters of the view around it (to its own caller), class and module attributes and the keys below them, arithmetic, a plain helper's body. The rest is `UNKNOWN`: the row shows what the view holds. |
| A write | A `Literal` is spliced into its file (`File.splice`) and the running function's `def` alone is compiled and swapped in place; a `Field` is set live and spliced where the code assigns it (a pickled `@save` field is only set). Then every view runs once more, where its caller declares it, by the path of a written style rule (`relative_style.EDITS`). |
| A derived number | Solved on the layout tape of the binding (`Recorder`, [GUI_LAYOUT_AD.md](GUI_LAYOUT_AD.md)): each numeric place is a seed, the step is replayed, so a product is exact and a clamp is skipped. Where the code cannot be read (a loop's variable) `Row.push` moves a place and measures what the app's next frames do: a secant over real frames. |

Cost and what was measured: `tests/benchmark_gui_inspection.py`. With a view
registered a frame pays the router's look at the right button, as with any
`@context_menu`; with none, one truth test. Tests:
[test_gui_inspection.py](../tests/test_gui_inspection.py).

Limits: a helper with a loop is not read; a closure's literal is written but
not swapped in; a row that cannot be written ignores the edit (the field snaps
back); a dynamic call (`view = default_for(value)`) has no site; undo is the
editor's (a write is an edit from outside).

Double runs, kept apart (the red mark; counted per frame with
`Executor.end_frame` on stock `a1c61e1f` and here, 2026-12-16):
- Stock, gone here: a pick in a view's menu (`Solo`) runs that view twice in
  the frame of the press. The surface's menu runs no view to close.
- Stock, fixed here in the framework (`RetainedGui._propagate`): a view that
  returns its child's `(changed, value)` of a dict edited in place (`return
  draw_any(input_value)`, the shape of the examples' popover) had
  `draw_collection` run twice in each frame of a drag. The view around the
  one that made an edit only passes it on: the others were told when it was
  made, and the one that made it runs in the next frame, not again in this one.
- Of the inspection, fixed: a solved number read back with the rounding of
  the place that was moved (77.71670000005 for 77.7167), which was another
  input for the field being dragged and ran it a second time. `Row.read`
  answers the number as it was written while the code agrees with it.
- Left: none in the scripted frames of the test host, and none logged in a
  real window over an open, three drags (a result, a result with its sources
  open, a helper's constant), two branches opened and a pick.

The pane and the window: the pane is placed by the flow, where it stands when
it opens (`inspection.pane`). A popup placed by `left=` / `top=` is fitted into
the surface each time it is declared anew, which moved a pane that had grown
(a branch opened after an edit) up over the menu's rows, so that the next
click landed on a row of the menu. It grows downwards now and the window grows
with it, as for any wrapping popup. A key that is longer than the pane's key
column is cut to fit it (`inspection.fitting`, `level=boost(..`), a place's
label in the middle (`Look.me..['space']`); the bare parameter name reads and
writes the same row.

Still open: a pane opened with more rows than the window has room for
(branches left open from before, in a window made smaller since) is cut at the
window's edge, and the wheel does not reach the rest: a `max_height` cuts a
wrapping view, it does not scroll it. The window that grew for the pane keeps
its size.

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
