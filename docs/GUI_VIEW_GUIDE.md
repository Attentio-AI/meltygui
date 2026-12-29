# Write a view

A view reads a Python value, draws it and returns the edit. A caller can
use the result immediately. [Start an app](APPS.md) for the first time
or try this mixer. Click the number to type, then press Reset before
pressing Enter. Reset should win.

```python
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_float


@save
class Mixer:
    gain = 0.5


@gui(height=None)
def gain(input_value: float):
    reset, _ = draw_button("Reset", width=None)
    imgui.same_line()
    edited, value = draw_float(input_value)
    if reset:
        value = 0.0
    elif not edited:
        value = input_value
    return value != input_value, value


@os_window
def mixer():
    _, Mixer.gain = gain(Mixer.gain)
```

## The contract of a view

- The first parameter is the value, conventionally typed `input_value`.
  Pass it as an ordinary argument. The caller owns the value and passes
  the returned edit back. Passing a fixed value again restores it.
- A value editor returns `(changed, value)`. Report a change only when the
  value changes. Mutate a mutable input in place, preserving identity and
  specialized types. A button reports a press. A read-only body may omit
  the return.
- Ask for framework inputs by name in the signature. Examples include
  `width`, `height`, `canvas`, `event`, `draw_state` and `cache`.
  Keep layout defaults on the decorator or the view call.
- The framework checks the caller's answer to an edit on the next frame.
  A selection group can return the new value directly. It needs no
  scheduled wake to move its marker.

## Controls on one line

Prefer wrapped or fixed controls first, then the one that fills the
remaining width. In the mixer, `draw_button` measures its own styled
caption. `imgui.same_line()` puts the field after it. A later control
cannot reserve space in an earlier call. Keep the calls visible and
[immediate mode local](DESIGN.md#keep-immediate-mode-local).
Styles must also work on views written in other orders.

Pressing a button can finish a field edit. Read both results. A
replacement such as Reset wins. For an adjustment such as +1, start
with the value just committed, or the caller's value if there was no edit.

## Width and height

Each axis is independent. `@gui` fills both by default.

| Request | Meaning |
| --- | --- |
| `width=None` or `height=None` | Wrap the content on this axis |
| `width=1e8` or `height=1e8` | Fill the remaining room |
| `width=120` | Request 120 logical pixels |
| `@gui(height=None)` | Fill across and wrap the height |
| `min_width=`, `min_height=` | Lower bounds |

`width` and `height` inside the body are resolved numbers. On a wrapped
axis they are the room available. `canvas.width` and `canvas.height`
give the original request. Wrap follows cursor movement. Draw-list shapes
need a matching `imgui.dummy(w, h)`. Measure text in the font that draws
it. Keep geometry local to the view. A child that has never had a
position follows flow. One that was placed or was a window keeps that
position while `left` and `top` are omitted. Pass `None` to return that
axis to flow. An explicit position is relative to the parent's content origin.

## Change a call from outside the app

An imported view can take a style just like a view defined here.
`style(inside={draw_button: style(radius=4)})(app.root)` styles buttons
under `app.root`. A [selector](GUI_STYLING.md#select-calls) can name
one call or a path. A row can even replace the renderer with `view=`.
An `inside` function can change the table as the app runs.

For the implementation, follow `Asked.layer` and `Calls.call` in
[relative_style.py](../meltygui/core/styling/relative_style.py).
The first checks a live table again. The second applies the matching
rules before the view runs.

Import `style` from `meltygui` and `draw_button` from `meltygui.rust`.
Applying a style directly replaces any `@style` on that definition.
A replacement renderer keeps [the call's return contract](#the-contract-of-a-view).
For example, `draw_int()` can return its [last edit](#state) when the
caller omits the value. Passing `None` supplies an explicit value.

## Public views

Import controls from `meltygui.rust`. See the [live exports](../meltygui/rust.py)
and [caller signatures](../meltygui/rust.pyi). The examples below are
expressions within an app.

| Task | Current call |
| --- | --- |
| Edit a scalar | `draw_bool(on)`, `draw_int(count)`, `draw_float(gain)`, `draw_str(title)` |
| Choose one | `draw_dropdown(value, choices=items)`, `draw_enum(mode)` |
| Choose a preset | `draw_tabs(preset, options=presets)` |
| Pick a file or folder | `changed, path = draw_file_browser(path)` |
| Inspect values | `draw_any(value)`, `draw_collection(mapping)` |
| Browse live [Hub conversations](HUB.md) | [Run the chat example](../examples/chat_demo.py) with `draw_chat(hub)` or pass one chat to `draw_chat(chat)` |
| Inspect and edit code | `draw_any(source)`, `draw_editor(source)` on the same [Source](NATIVE_EDITOR.md) |
| Compare editable revisions | [`draw_diff(before, after)`](DIFF_PAIR.md) with two Source objects |
| Pick a color | `draw_color(rgb)` for a chip, `draw_color_picker(rgb)` for the field |
| Inspect a Python function or a static method | `draw_any(f)` or `draw_function_locals(f)` |
| Inspect a caught error or one traceback frame | `draw_error(failure)`, `draw_frame(failure.frames[-1])` |
| Trigger an action | `draw_button("Run", width=None)`, `draw_function(f)` for a fast function with editable arguments |
| Paint a background | `draw_texture("grid", scale=24.0)` before the content |
| Apply glass, shadow or blur | Import `effects` and `style` from `meltygui`. Wrap a fill in [`with style(effect=effects.glass):`](GUI_STYLING.md#effects) |
| Let the user split and join panes | `draw_tiles(tree, views=VIEWS)` |

`draw_any` chooses a view by name, shape or type. Use `@is_default_for(...)`
above `@gui` to register a default. See [the dispatcher](../meltygui/core/rendering/gui_any.py)
and [value views](../meltygui/view/common/value_view.py). Numeric RGB and
RGBA tuples with at least one float get a color chip. Keep the default
[HDR picker](HDR_PORTABILITY.md).

Class assignments in `draw_any(StylePresets)` use the same rows as
`Source(StylePresets)`. Edit a lambda inline. For a tuple of effects,
expand `effect`, then `0` or `1` to edit that call's arguments. Opening
a field leaves its value alone. Editing an expression rebuilds that field.

Inspect a lambda directly with `draw_any(StylePresets.margin)` to see
`parameters` and drag a literal under `expression`. A static method shows
`parameters` and `locals`. Inspecting a function does not call it.
For a fast callable, `ran, _, form = draw_function(f, return_extras=True)`
also returns the form's state. Read `form.result` when `ran` is true.
The [to-do list](../examples/gui_todo.py) uses the arguments of `add` as its entry form.

### Error windows

Click an error to inspect its source and locals. Shift-click a second
frame tab to compare. The editor uses the same file-backed `Source` as
other editors. Clicking a local selects its value at failure. Pin keeps
the snapshot on screen after recovery. On Python 3.12+ with a free
monitoring slot, a return from the same code in that view also shows
the new value. Replacing the code requires a new pin.

Melty calls `draw_error` in the local window by default. To replace the
contents for the process, register a callable receiving one `Failure`.
Use `meltygui.on_error(None)` to restore the default.

```python
import meltygui
from meltygui import Failure, gui, imgui
from meltygui.rust import draw_frame


@gui
def draw_custom_error(input_value: Failure):
    imgui.text(input_value.summary)
    if input_value.frames:
        draw_frame(input_value.frames[-1])


meltygui.on_error(draw_custom_error)
```

For a caught exception use `Failure(exc)` in the handler. Its
`summary` includes the view name when available. Its `traceback` is
printable text. Its `frames` are the last 32 calls in caller order.
Each `Frame` has a name, path, line, and read-only view of its locals.
Snapshots bound container size and depth, show tensor metadata and
describe other objects by type. Copy traceback excludes locals.

### File browser

`changed, path = draw_file_browser()` lets the view keep the selection.
Pass a folder to start there or a file to show it in its folder. With an
empty path the browser starts in the working directory. Click a file or
folder once to select it and return its absolute path as a string or
`pathlib.Path`, matching the input. Double-click a folder to enter it.
Only the first click reports a new selection. Click a favorite or choose
an ancestor from the folder menu to navigate without changing the selection.
The circular arrow refreshes the listing.

The Favorites sidebar shows the GTK bookmarks shared by Nautilus and
Nemo, in their saved order. Drag the divider to resize it. Refresh or
open another folder to pick up changes. If there are no bookmarks the
file list uses the full width. For network favorites, **Connect** asks
GIO to mount the location. File picks still return a local filesystem path.

### Tabs

Click a tab to show it alone. Shift-click another tab to open both
pages in [columns](#columns-and-rows). Drag the divider to resize them.
Shift-click an open tab to remove it from the comparison. The last
page stays open.

Use a separate `if` for each page. Testing a selected flag starts
drawing in its column. The columns follow the order of the captions.

```python
from meltygui import tabs

with tabs("Edit", "Preview") as (edit, preview):
    if edit:
        draw_editor(source)
    if preview:
        draw_preview(source)
```

The first page opens by default. Melty remembers open pages by caption
across reordering and restarts. Use distinct captions. If all open pages
disappear, the first available page opens. `tabs(*labels)` with no labels
yields an empty tuple.

Each page gives its controls and dividers independent state. For example,
both branches can call `draw_str()` without sharing a field. Give the
group a `key=` when repeating it in a loop. The [implementation](../meltygui/view/common/tabs_view.py)
calls the existing strip once and scopes the content without a wrapping view.

For a selection you own or several choices at once, use `draw_tabs`.
`_, state.tab = draw_tabs(state.tab, options=choices)` returns the selected
value. The caller draws the corresponding content. A dictionary maps
captions to values. With a sequence use `label=basename` to display short
file names and return the full paths. A list as the selection enables
multiple selection even when empty. A click replaces it in place.
Shift-click toggles one item. The background shows selection.
The [dropdown](../meltygui/view/common/choice_view.py) still uses `choices=`.
There, a nested dictionary opens a submenu.

## Columns and rows

Use `columns` for side-by-side panes and `rows` for stacked panes.
Unpack the layout and enter each pane with `with`. Here the sidebar
starts at 240 px and the log at 120 px. Drag either divider to resize.

```python
from meltygui import columns, rows

sidebar, main = columns(240, ..., mins=(100, 180))
with sidebar:
    draw_catalog()
with main:
    canvas, log = rows(..., 120)
    with canvas:
        draw_map()
    with log:
        draw_log()
```

Nest a layout directly in its parent pane to share edges. Melty connects
the layout to its window automatically. Try the [split editor](../README.md#try-it)
or [Panes and tiles](../examples/panes.py) to compare a nested split
with a layout you can rearrange by dragging tile corners.

### Starting sizes and limits

| Call | Initial layout |
| --- | --- |
| `columns(3)` | Three equal columns |
| `columns(1, 2)` | Two columns sharing the width in a 1 to 2 ratio |
| `columns(166, ..., 148)` | 166 px on the left, 148 px on the right, remaining width in the middle |
| `rows(..., 80, ...)` | An 80 px middle row with the remaining height shared equally above and below |
| `rows(2, fixed=(52, None))` | The first row stays 52 px tall as the window resizes |

A single integer counts panes. Multiple numbers alone give proportions.
With `...`, the numbers give starting sizes in logical pixels and each
`...` gets an equal share of the remainder. The proportions apply only
when the layout opens. Use `fixed=` to keep a size constant.

`mins=`, `maxes=` and `fixed=` accept one value for all panes or a value
per pane. Limits include padding. The default minimum is 60 px per column
and 40 px per row. Each pane has 4 px of padding on each side by default.
Use `padding=0` for content flush with the edges.

### Drawing in a pane

Draw in any order, skip a pane or enter it again during the same view
call. A nested pane belongs inside the parent scope that created it.
`with canvas as (width, height):` gives the usable size after padding.

```python
plots = columns(5)
for i, column in enumerate(plots):
    with column:
        draw_plot(series[i], key=i)
```

`len(plots)` counts the panes. `plots[0]` and `plots[-1]` select the first
and last. A slice such as `plots[1:-1]` returns a tuple of the middle panes.
Give repeated views stable [keys](#identity). To name the panes themselves,
pass a sequence of unique keys, as in `left, right = columns(("old", "new"))`.

### Divider positions

Melty remembers dragged sizes across restarts for the same view, layout
and ordered pane keys. Use `key=` on the layout to distinguish separate
splits on the same axis in one scope. To store sizes in your own model,
pass `sizes=` with a count or keys, as in `columns(2, sizes=(240, None))`.
This supplies the starting sizes in place of automatic persistence.
[Tile layouts](../meltygui/view/common/tiles_view.py) keep them in the tile tree.

| Layout member | Use |
| --- | --- |
| `layout.sizes()` | Read current widths or heights including padding. The owner runs again on release if the sizes changed. |
| `layout.across` | Read the full height of a column layout or width of a row layout. |
| `layout.wraps` | Read two booleans indicating whether the owning view wraps its width and height, in that order. |
| `layout.move(1, delta)` | Move the first divider by a pixel offset from its current position, subject to limits. Dividers are numbered from 1 to `len(layout) - 1`. |
| `layout.finish()` | End a custom divider gesture after the last move. |

Built-in dividers handle dragging and release automatically. For interactive
splits and joins, pass `draw_tiles` a dictionary, even `{}`, and a stable
tuple of tile views. The view supplies missing IDs and each tile picks
its content.

## Identity

Give conditional calls distinct `name=` values. Use `key=` in loops.
Keys can be strings, integers, `None` or tuples of those. Use a stable
item key that survives filtering and reordering. Unnamed calls are
distinguished by order among calls of that view in the parent. Editing
a value must leave its identity alone.

## State

**Shared values.** `draw_any(Dusk)` edits the class in memory. Apply the
[same preset](DESIGN.md#start-with-the-interfaces) with `with style(Dusk):`.
Leave the class undecorated for session-only values. Use `@save` to keep
its attributes in `Dusk.pkl` or `@save(to_code=True)` to write changed
literals into its Python file at [checkpoint or exit](NATIVE_EDITOR.md#what-gets-written).

**Local state.** Declare a typed parameter after the input. Let `@gui`
construct it. Pass changing inputs to methods on the same object.

```python
from meltygui import gui
from meltygui.rust import draw_str


class Directory:
    def __init__(self):
        self.folder = None
        self.query = ""

    def visit(self, folder):
        if folder != self.folder:
            self.folder = folder
            self.query = ""


@gui(no_save=("directory",))
def sidebar(input_value: tuple, directory: Directory):
    folder = input_value[0] if input_value else None
    directory.visit(folder)
    _, directory.query = draw_str(directory.query, name="filter")
    return False, input_value
```

Call `sidebar(location)`. Keep the same sidebar identity while navigating.
A second pane can use `sidebar(other_location, key="other")` for independent state.

A zero-argument plain class is constructed once per identity. A default
of `None` disables that construction. Values the session can serialize,
including plain numbers, containers and `DictConversion` state, survive
reopening. Other objects are rebuilt. List runtime-only fields in
`no_save`. Initialize state fields in `__init__`.

**Passed or omitted.** A supplied data argument wins while present,
including an explicit `None`. `draw_state.option` reads the caller's
`option` without saving it. A retained view can read it from declaration
until the view retires. An immediate view can read it during its body.
When omitted, the parameter uses the view's own edit, declared default
or constructed value. Write `draw_state.option = value` to edit the local
value. For the first parameter you can also return `(True, value)`,
which delivers the edit to the caller when supplied. Handle empty and
loading values.
When a type needs constructor arguments, the view can show an argument
form in its place until the user creates the value.

## Input and scrolling

Request `event` in a custom interactive view. Asking subscribes the view
to the event. Ask on every run before any early return, especially for
keyboard input. Use `listen=()` for passive drawing. Never poll global
ImGui input inside a cached view.

| Ask | Meaning |
| --- | --- |
| `event.is_hovered()`, `event.is_focused()` | Persistent states |
| `event.left_mouse_down()`, `event.left_mouse_clicked()` | Press, click on release |
| `event.left_mouse_drag()` | Movement while held. Use `dx`, `dy` or `total_dx`, `total_dy` |
| `event.keys()`, `event.text()` | Key events with modifiers, typed text |
| `event.reach(x1, y1, x2, y2)` | Limit a gesture to a local region |

See [event.py](../meltygui/core/input/event.py) for the vocabulary.
Keep unclaimed left drags for window movement and right drags for resizing.
`@gui(scroll=True)` scrolls child views in content coordinates. Content
drawn by the viewport itself stays fixed. The saved offset adjusts when
content shrinks. An explicit `scroll_offset=` stays under caller control.

Use `on_scroll=move` on a view call to handle vertical wheel movement.
`move(dy)` receives pixels, positive down. Return True to consume it or
False to allow ordinary scrolling. A nested scroller takes its turn first.
See [linked editors](DIFF_PAIR.md#linked-scrolling).

**Mixing in ImGui.** Import `imgui` from `meltygui`. Inside a cached view,
`changed, enabled = imgui.checkbox("Enabled", enabled)` works alongside
the [stock controls](../examples/gui_todo.py).
For scrolling, use `@gui(scroll=True)` with child views. Avoid
`imgui.begin_child` in a cached body. A second capture in one frame has
caused the process to abort without a Python traceback (open issue
`fb94b9e2eed2`).

An active ImGui item runs its view on release. If it needs one more
frame after release, the render thread can request it once with
`cache.wake_next(cache.current)`. Ordinary returned edits already get
[confirmation](#the-contract-of-a-view).

## Windows and popups

Any `@gui` view can be a window. Get `draw_view(value)` working inline,
then add `melty_window=True` or `os_window=True` to the same call. Keep
the view code the same. If a bug appears only in a window, fix it in
the framework. See [the same scope inline and in a window](../examples/panes.py).

Use bare `@os_window` for the desktop root. Use `melty_window=True` for a
floating child inside it. Use
`viewer(value, key=seat, name=seat, os_window=True)` for a separate desktop
window. It keeps the call's arguments and enclosing styles. Its caller
receives edits on its next run. With no input, the value is `None` until
the window draws, then the view's resolved value. Use `initial` for width
and height. The compositor positions it. Pass `open_requested=True` on
a repeat click to raise it on Hyprland. The view can read its `name`.
A desktop close request calls `on_close(surface)` and wakes the caller.
Return `False` to keep the window open. Omitting the call closes the window,
and closing its parent dismisses it without changing saved open state.

Supply starting geometry once on a floating child through
`initial={"left": 12, "top": 12, "width": 320, "height": 180}` on the
child. Passing positions or dimensions directly pins those axes.
`@gui` rejects `window_pos`. Use relative `left` and `top`.
A popup takes an opening event via `popup=pressed`. Call it every run
with `movable=True, resizable=True` and `initial=`. Escape, another press
on the anchor or an outside press closes it. After a pick it can call
`cache.focus.close()`. For a standard list or color chip, use
`draw_dropdown` or `draw_color` and let the control manage its popup.

Put `@context_menu({"Action": function})` above `@gui`. Actions receive
the view parameters they name. A nested mapping gives a submenu. A right
release without a drag opens the menu, innermost choices first.
See the [task row’s Delete action](../examples/gui_todo.py).

## What runs a view

A changed argument, state write, subscribed event, reported child edit
or an explicit wake can run the body. Numbers, strings and booleans compare
by value. Keep other arguments stable by identity. Rebuilding the same
list or callback on every call can keep a view busy.

Return `(True, obj)` when a view edits its input in place. When other
code mutates an ordinary object, call `cache.invalidate(obj)` there.
Both reach views under the same desktop root, including child windows,
that receive the object directly, even as a secondary argument like
`options=records`. For a change inside a plain container, invalidate
the container passed to the view.

To redraw just one view on the render thread, call `cache.invalidate_node(node)`
with its `cache.current` from the same window. A view already running or
drawn this frame runs next frame. Repeated requests share one run.

`Source` and [LiveDict](APPS.md#share-a-computed-result) wake their own
readers. Avoid blanket invalidation and cache overrides. Show failures
locally in a `melty_window=True` error view, leaving the rest usable.

### Follow another view

Keep the third result of `_, _, a = draw_cloud(data, return_extras=True)`.
In another cached view in the same native window, read `a.points` or
other fields the first view keeps. Melty follows those reads automatically.
For an overlay, `a.here` gives the first view’s box in the overlay’s
coordinates. If available, `a.here(x, y)` translates a local point.
See [connecting two views](DIFF_PAIR.md#use-another-producer).

### Right-click inspection

**Colors should live on the stack.** Put the RGB or RGBA tuple in the
drawing function, or pass it directly to a helper. This lets Inspect
follow a click back to the color you can edit. A cached palette hides
how the color was made.

Run [Linked points](../examples/point_pair.py). Right-click a dot and
drag `yaw` to rotate just its cloud. The [two-bar mixer](DESIGN.md#inspect-a-drawing-while-it-runs)
shows how equal values can have different owners.

An unclaimed right-click on a drawing opens `draw_inspect` with the
[editable mapping](SOURCE_BINDINGS.md) from the live drawing scope.
Right-click the background or empty space to inspect the enclosing
`@gui` view, even when it draws nothing.
The default view calls `draw_any(input_value)`. To replace it for the
process, register an ordinary view. Use `meltygui.inspect_gui(None)` to
restore the default.

```python
import meltygui
from meltygui import gui
from meltygui.rust import draw_any


@gui
def draw_inspect(input_value):
    return draw_any(input_value)


meltygui.inspect_gui(draw_inspect)
```

### Live Python callers

Right-click Inspect follows callers automatically when it binds a drawing.
The popup can use those bindings after the drawing returns. If your own
control needs the caller’s live arguments or locals while handling input,
the enclosing drawing can request `cache` and call `cache.with_callers()`
before the interaction.

```python
@gui(height=None)
def gain(input_value: float, cache):
    cache.with_callers()
    return draw_float(input_value)
```

Future wakes of this view or its children run through their callers
within the same desktop window, including nested `melty_window=True`
views. Those callers do work again. Unchanged siblings stay cached.
Pass `False` to stop, or pass a flag each run, as in
`cache.with_callers(inspecting)`. Removing the view clears its request.

Run [`tools/inspection/live_callers.py`](../tools/inspection/live_callers.py).
Right-click a bar and drag its gain. Compare **Through callers** with
**Independent**. On Python 3.12 or newer, break in `edited` to see the
stack as `draw_float` returns. See [how the runtime schedules the call](GUI_PROTOTYPE.md#live-python-callers).

## Threads and slow work

Record `node = cache.current` on the render thread. A worker can put its
result in plain fields and call `cache.wake(node)`. Only the render
thread touches GL. For a resource owned by a view use
`cache.on_retire(cache.current, resource.close)`. See
[worker and reader lifetimes](GUI_PROTOTYPE.md#results-from-other-threads).

## Publishing a view

Keep app-specific views local. For a shared view use a module-level
`draw_<thing>` in `meltygui/view/common/<thing>_view.py` and run
`.venv/bin/python stubs.py`. Check the exported call from an outside
app. See [Contributing](../CONTRIBUTING.md).
