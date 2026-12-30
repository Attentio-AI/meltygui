# Write a view

A view draws a value and returns the edit. In this mixer, type a number,
then press Reset before Enter. Reset wins. See [first app](APPS.md) for setup.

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

- Take a typed `input_value` first. The caller owns a supplied value.
  Passing the old one again declines the edit.
- Return `(changed, value)`. Mutate mutable inputs in place and preserve
  specialized types. A button reports a press. Read-only views can omit
  the return.
- Ask for `width`, `height`, `canvas`, `event`, `draw_state` or `cache`
  by name. Set layout defaults on the decorator or call.
- Melty checks the caller’s answer next frame. Returning the new selection
  is enough to move a marker.

## Controls on one line

Draw fixed or wrapped items first. `imgui.same_line()` puts the filling
field after the measured button. A later button can’t reserve space in
an earlier field. Keep the [calls in order](DESIGN.md#keep-immediate-mode-local).

A press can commit text. Read both results. Reset replaces it. For **+1**,
increment the committed value, falling back to `input_value`.

### When the field moves during a drag

To show Reset only in Expert mode, import `draw_bool` from `meltygui.rust`.
Replace the first two lines of `gain` with these.

```python
imgui.text("Expert")
imgui.same_line()
_, expert = draw_bool(name="Expert")
reset = False
if expert:
    reset, _ = draw_button("Reset", width=None)
    imgui.same_line()
```

Start at zero. Drag right and back before releasing. With Expert fixed,
gain returns to zero.

Now remove the first three lines above and replace `if expert:` with
`if input_value != 0:`. Repeat the drag. Reset appears mid-drag.
The [test host](DEVELOPMENT.md#trace-a-press) recorded this drag in logical pixels.

| Held pointer x | Field left at input | Gain |
| ---: | ---: | ---: |
| 188 | 8 | 0.00 |
| 196 | 8 | 0.02 |
| 204 | 63 | −0.09 |
| 188 | 63 | −0.13 |

**Current bug.** Reset moved the field 55 px. The pointer returned to
the same window position, but its local x changed from 180 to 125.
[Drag distance](repo-map.md#chat-symptoms) includes that shift.

## Width and height

Each axis is independent. `@gui` fills both by default.

| Request | Meaning |
| --- | --- |
| `width=None` or `height=None` | Wrap the content on this axis |
| `width=1e8` or `height=1e8` | Fill the remaining room |
| `width=120` | Request 120 logical pixels |
| `@gui(height=None)` | Fill across and wrap the height |
| `min_width=`, `min_height=` | Lower bounds |

Inside the body, `width` and `height` give resolved space, or available
room on a wrapped axis. `canvas.width` and `canvas.height` keep the request.
Wrap follows the cursor. Pair draw-list shapes with `imgui.dummy(w, h)`
and measure text in the drawing font.

`left` and `top` are relative to the parent’s content origin. Omit them
for flow on a new view or to keep a previous placement, including one
from a window. Pass `None` to return an axis to flow.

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

[Change one control](GUI_STYLING.md#select-calls),
[replace a renderer](GUI_STYLING.md#replace-a-renderer) or
[trace the selector](GUI_PROTOTYPE.md#follow-a-style-rule).

## Public views

Import from `meltygui.rust`. See [signatures](../meltygui/rust.pyi) and
[live exports](../meltygui/rust.py).

| Task | Call |
| --- | --- |
| Edit a scalar | `draw_bool(on)`, `draw_int(n)`, `draw_float(gain)`, `draw_str(title)` |
| Choose one | `draw_dropdown(value, choices=items)`, `draw_enum(mode)` |
| Choose [tabs](#tabs) | `draw_tabs(preset, options=presets)` calls [`draw_tab`](GUI_STYLING.md#select-calls) per caption |
| Pick a [file or folder](#file-browser) | `changed, path = draw_file_browser(path)` |
| Inspect data | `draw_any(value)`, `draw_collection(mapping)`. [`draw_any_nested`](GUI_STYLING.md#levels-and-margins) keeps older collection state. |
| Browse [Hub](HUB.md) | [`draw_chat(hub)` or `draw_chat(chat)`](../examples/chat_demo.py) |
| Edit [code](NATIVE_EDITOR.md) | `draw_any(source)`, `draw_editor(source)` |
| Compare revisions | [`draw_history(source)`](NATIVE_EDITOR.md#browse-history), [`draw_diff(before, after)`](DIFF_PAIR.md) |
| Pick a [color](HDR_PORTABILITY.md) | `draw_color(rgb)` for a chip, `draw_color_picker(rgb)` for the field |
| Inspect a function | `draw_any(f)` or `draw_function_locals(f)` |
| Inspect a [failure](#error-windows) | `draw_error(failure)`, `draw_frame(failure.frames[-1])` |
| Trigger an action | `draw_button("Run", width=None)`, `draw_function(f)` |
| Right-click | [`draw_inspect`](#right-click-inspection), [`draw_context_menu` via `@context_menu`](#windows-and-popups) |
| Paint a background | `draw_texture("grid", scale=24.0)` before content, [`style(effect=…)`](GUI_STYLING.md#effects) from `meltygui` |
| Split and join panes | `draw_tiles(tree, views=VIEWS)` |

### How draw_any picks an editor

[`default_for`](../meltygui/core/rendering/gui_any.py) takes the first match.

1. Registered name, such as `name="accent"` or a collection key.
2. Best `Shaped` match. An RGB or RGBA tuple of numbers with a float gets `draw_color`.
3. Nearest registered class or class name. Classes use `draw_class`, `None` uses `draw_none`.
4. Keyed objects get `draw_collection`. Other objects get a short read-only `repr` via `draw_value`.

Put `@is_default_for(Meter)` above `@gui` to register a view. Use
[`view=`](GUI_STYLING.md#replace-a-renderer) for one scope, including
a whole object inside a collection. To show
`Meter.gain` as a read-only row, register the keys and getter.

```python
from meltygui.rust import keyed_as

keyed_as(Meter, keys=lambda m: ("gain",), get=getattr)
```

Add `put=setattr` to edit in place. For a type that returns a new value, use
`replace=` instead. Both take `(object, key, value)`. Only `replace=` returns
the updated object. Use `writable=lambda obj, key: ...` to restrict either writer.

```python
keyed_as(Meter, keys=lambda m: ("gain",), get=getattr,
         replace=lambda m, key, value: m.with_gain(value))
_, meter = draw_any(meter)
```

Tuples, namedtuples and frozen dataclasses already support replacement.
A field edit rebuilds only its path to the first in-place writer. At the
root, accept the result as above. A read-only parent blocks replacement,
while a mutable child can still change in place. Inspect uses the same
rule. Frozen dataclasses use `dataclasses.replace`, so derived fields
with `init=False` stay read-only. Supply a custom writer for a constructor
that needs extra arguments.

`draw_any(StylePresets)` edits live class assignments using [Source rows](NATIVE_EDITOR.md#what-gets-written).
Expand `effect` then `0` to edit a call. Opening preserves the value.
Editing rebuilds that field. `draw_any(StylePresets.margin)` shows a lambda’s
parameters and expression. A static method shows parameters and locals.

Inspection never calls the function. For a fast action use
`ran, _, form = draw_function(f, return_extras=True)`. Read `form.result`
when `ran`. The [to-do list](../examples/gui_todo.py) uses `add` as a form.

### Error windows

Click an error for source and locals. Shift-click a frame tab to compare.
Select a local to see its value at failure. Pin keeps the snapshot after
recovery. With a free Python 3.12+ monitoring slot, returning from the
same code in that view also shows the new value. Replacing code needs
a new pin.

The local window uses `draw_error`. Register a callable taking one `Failure`
to replace it process-wide. `meltygui.on_error(None)` restores it.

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

In an exception handler use `Failure(exc)`. It has a `summary` with the
view name when known, a printable `traceback` and the last 32 `frames` in
caller order. Frames expose name, path, line and read-only locals.
Snapshots bound container size and depth, show tensor metadata and
describe other objects by type. Copy traceback excludes locals.

### File browser

`changed, path = draw_file_browser()` remembers its selection. Pass a
folder to start there or a file to show it. An empty path starts in the
working directory. A click selects an absolute path, matching the input’s
`str` or `pathlib.Path` type. A folder’s [double click](#input-and-scrolling)
enters it without reporting another edit.

Favorites and the ancestor menu navigate without selecting. Favorites
uses the GTK bookmarks shared by Nautilus and Nemo, in saved order.
Drag the divider to resize. Refresh with the circular arrow or change
folders to reload bookmarks. An empty sidebar disappears. **Connect**
asks GIO to mount network favorites. Picks still return local paths.

### Tabs

Click a tab to show it alone. Shift-click to add or remove a page in
[columns](#columns-and-rows). The last stays open. Drag a divider to
resize. Testing each flag starts its column, in caption order. Use
independent `if` statements.

```python
from meltygui import tabs

with tabs("Edit", "Preview") as (edit, preview):
    if edit:
        draw_editor(source)
    if preview:
        draw_preview(source)
```

`tabs` opens the first page initially or if all open pages disappear.
Distinct captions preserve open pages across reordering and restarts.
With no labels you get `()`. Give repeated groups a `key=`. Each page keeps
its own controls and dividers, even if both call `draw_str()`.
[Implementation](../meltygui/view/common/tabs_view.py).

For caller-owned selection use `_, state.tab = draw_tabs(state.tab, options=choices)`
and draw the selected content yourself. A dict maps captions to values.
For paths in a sequence, `label=basename` shortens captions only. A list
selection, even `[]`, enables multiple choices. Click to replace it in
place, Shift-click to toggle. Selected tabs have a highlighted background.
[Dropdowns](../meltygui/view/common/choice_view.py) use `choices=` and
open nested dictionaries as submenus.

## Columns and rows

`columns` places panes side by side. `rows` stacks them. This sidebar
starts at 240 px and the log at 120 px. Drag either divider.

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

Nest a layout directly in a pane to share edges up to the window.
Compare the [split editor](../README.md#try-it) with [rearrangeable tiles](../examples/panes.py).

### Starting sizes and limits

| Call | Initial layout |
| --- | --- |
| `columns(3)` | Three equal columns |
| `columns(1, 2)` | Two columns sharing the width in a 1 to 2 ratio |
| `columns(166, ..., 148)` | 166 px on the left, 148 px on the right, remaining width in the middle |
| `rows(..., 80, ...)` | An 80 px middle row with the remaining height shared equally above and below |
| `rows(2, fixed=(52, None))` | The first row stays 52 px tall as the window resizes |

One integer counts panes. Several numbers give proportions. With `...`,
numbers specify initial pixels and each `...` gets an equal share of
what remains. Only `fixed=` holds a size through resize.

`mins=`, `maxes=` and `fixed=` take one value or one per pane, including
padding. Default minima are 60 px per column and 40 px per row. Each
side gets 4 px padding. Use `padding=0` for flush edges.

### Drawing in a pane

Enter panes in any order, skip or revisit them within the parent scope.
`with canvas as (width, height):` gives usable size after padding.

```python
plots = columns(5)
for i, column in enumerate(plots):
    with column:
        draw_plot(series[i], key=i)
```

Use `len(plots)`, `plots[-1]` or `plots[1:-1]` for a count, pane or tuple
of panes. Give repeated views [keys](#identity). To name the panes too,
use `left, right = columns(("old", "new"))`.

### Divider positions

Dragged sizes persist by view, layout and ordered pane keys. Give separate
splits on the same axis distinct `key=` values. To manage persistence
yourself, pass starting `sizes=` with a count or keys, as in
`columns(2, sizes=(240, None))`. [Tiles](../meltygui/view/common/tiles_view.py)
keep sizes in their tree.

| Layout member | Use |
| --- | --- |
| `layout.sizes()` | Read current widths or heights including padding. The owner runs again on release if the sizes changed. |
| `layout.across` | Read the full height of a column layout or width of a row layout. |
| `layout.wraps` | Read two booleans indicating whether the owning view wraps its width and height, in that order. |
| `layout.move(1, delta)` | Move the first divider by a pixel offset from its current position, subject to limits. Dividers are numbered from 1 to `len(layout) - 1`. |
| `layout.finish()` | End a custom divider gesture after the last move. |

Built-in dividers handle release. For interactive splits and joins, pass
`draw_tiles` a dict (even `{}`) and a stable tuple of views. Tiles supply
missing IDs and let each cell choose its content.

## Identity

Melty identifies a call by parent, renderer and then `key=`, nonempty
`name=` or order among unnamed calls of that view. Name conditional
calls. In loops use stable keys (strings, integers, `None` or tuples of
these). Swap `draw_editor(source, key="left")` and its `"right"` sibling.
Each cursor follows its key. Both edit one document.

## State

`draw_any(Dusk)` edits the [live class](APPS.md#where-state-lives).
`with style(Dusk):` previews it. For local state, declare a typed
parameter after the input. Pass changing data to its methods.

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

`sidebar(location)` keeps one `Directory` while navigating. Add
`key="other"` for an independent one. Melty constructs a zero-argument
class once per identity. For a plain class, a `None` default disables
construction. `DictConversion` classes can still be injected with that
default. Types requiring arguments can show a constructor form.
[Follow state injection through Inspect](STATE_INJECTION.md) to see
which objects survive a redraw and where an edit goes.

**Who keeps the value?** Try the same call with `items = ("A", "B")`.

| Call | After selecting B |
| --- | --- |
| `draw_tabs(options=items)` | Returns `(True, "B")` and remembers B. |
| `draw_tabs(None, options=items)` | Returns the edit to you. Passing `None` again clears the displayed selection. |
| Omit the first argument again | The earlier local B returns. |

`draw_state.option` reads a supplied argument while present. Retained
views can read it until retirement, immediate views during the call.
Assign to edit local state. [Reset](SOURCE_BINDINGS.md#runtime-state)
clears an override, exposing the default or constructed value. On reopen,
serializable fields (numbers, containers, `DictConversion`) can return.
Other objects rebuild. Exclude transient fields with `no_save`.
Handle empty and loading values. [Lifetime](GUI_PROTOTYPE.md#state-lifetime).

## Input and scrolling

Request `event`. Each question subscribes the view, so ask on every run
before early returns. Use `listen=()` for passive drawing. Avoid polling
global ImGui input in cached views.

| Gesture | Who receives it |
| --- | --- |
| Press | The innermost subscriber in reach. `event.reach(x1, y1, x2, y2)` narrows the local area. `draw_button` acts on `event.left_mouse_down()`. |
| Second press | `event.left_mouse_double_clicked()`. The [file browser](#file-browser) checks `event.clicks == 2` on the same folder. |
| Drag | The grab stays with the press owner, even over another hit. Hover freezes. `event.left_mouse_drag()` gives `dx`, `dy` and totals. [Moving fields](#when-the-field-moves-during-a-drag) can affect them. |
| Pause | No new drag. `event.left_mouse_held_outside()` asks for frames while held outside. |
| Release | The owner gets `event.left_mouse_up()`. A short movement also gives `event.left_mouse_clicked()`. |

[Events](../meltygui/core/input/event.py) include `is_hovered()`, `is_focused()`,
`keys()` with modifiers and `text()`. Free left drags move windows.
Free right drags resize them.

`@gui(scroll=True)` scrolls children. The viewport’s own drawing stays
fixed. Saved offsets adjust as content shrinks. `scroll_offset=` gives
the caller control. For [linked scrolling](DIFF_PAIR.md#linked-scrolling)
pass `on_scroll=move`. Inner views get first turn. `move(dy)` receives
pixels, positive down. Return `True` to consume or `False` to pass on.

### Drag past the edge of a control

Call `event.expand(margin)` in a retained view to let a left drag push
the [enclosing edges](WINDOW_COLLISION_COLUMNS.md#connected-edges).
The four returned values are the extra pixels on each side, including
earlier drags. The margin leaves room for the marker. A filling width
already includes the growth. Include the added height when wrapping.

```python
@gui(height=None)
def point(input_value: tuple, event, width):
    left, top, right, bottom = event.expand(6)
    imgui.dummy(width, top + 128 + bottom)
    value = input_value
    if event.left_mouse_down() or event.left_mouse_drag() or event.left_mouse_up():
        value = (event.x - left, event.y - top)
    x, y = value
    imgui.get_window_draw_list().add_circle_filled(left + x, top + y, 6., (.24, 1., .84))
    return value != input_value, value
```

The pointer stays local to the growing view. Use the original width
`width - left - right` for a scale based on that width. Reversing before
release gives space back. At a display limit the requested value can
still lie outside the box.

**ImGui.** Use `from meltygui import imgui`. A cached view can call
`changed, enabled = imgui.checkbox("Enabled", enabled)`. A focused slider can
run even while held still. It needs its release frame. For one extra frame on the render thread,
use `cache.wake_next(cache.current)`. Returned edits already get
[confirmation](#the-contract-of-a-view). Prefer scrolling child views
to `imgui.begin_child` here. A second capture in one frame can abort
without a traceback (issue `fb94b9e2eed2`).

## Windows and popups

Use bare `@os_window` for the root. Keep `_, Mixer.gain = gain(Mixer.gain)`
in the caller. Only the [placement](../examples/panes.py) changes.

| Add to the call | Where the edit arrives |
| --- | --- |
| Nothing | Inline, in the return pair |
| `melty_window=True` | Same return pair from a floating child |
| `popup=pressed, movable=True, resizable=True` | Same pair while open. Pass the opening press once. Keep calling every run. |
| `os_window=True` | Separate desktop window with the same arguments and styles. The caller receives edits on its next run. An omitted value reads `None` until the first draw. |

Omitting the call removes the child. Closing the parent dismisses its
desktop children without changing saved open state. Use `key=seat, name=seat`
for repeated windows. The view can read `name`. A desktop close wakes
the caller and calls `on_close(surface)`. Return `False` to keep it open.
`open_requested=True` raises it on Hyprland.

Set floating geometry once via `initial={"left": 12, "top": 12, "width": 320, "height": 180}`.
Direct arguments pin axes. Use relative `left` and `top` in place of
`window_pos`. For desktop windows supply only size. The compositor places them.

Escape, another anchor press, an outside press or `cache.focus.close()`
dismisses a popup. `draw_dropdown` and `draw_color` manage their own.
For menus put `@context_menu({"Action": function})` above `@gui`.
A right release without a drag opens the innermost choices first. Nest
mappings for submenus. Actions receive the parameters they name.
See [Delete](../examples/gui_todo.py).

## What runs a view

Changed arguments, state writes, subscribed events and child edits can
run the body. Numbers, booleans and strings compare by value. Keep lists
and callbacks stable by identity.

| What changed? | How the reader learns |
| --- | --- |
| Shared data or calculation | Read [`LiveDict`](APPS.md#share-a-computed-result) or `Source` in the body. Writes wake readers. |
| Another view’s state or position | [Read its handle](#follow-another-view) in the same native window. |
| Ordinary object edited in place | Return `(True, obj)` from its editor. Elsewhere call `cache.invalidate(obj)` on the object passed to views, including `options=records`. This reaches child windows under the same root. |
| One view needs a redraw | On its render thread use `cache.invalidate_node(node)`. Repeated requests merge. Already drawing or drawn means next frame. |
| Worker finished | [`cache.wake(node)`](#threads-and-slow-work) |
| Nothing changed | Reuse the drawing. An idle window sleeps. |

### Follow another view

Keep `_, _, a = draw_cloud(data, return_extras=True)`. Another cached
view can read `a.points`. For an overlay, `a.here` gives the producer’s
box in the reader’s coordinates. When available, `a.here(x, y)` translates
a point. Melty [tracks these reads](DIFF_PAIR.md#use-another-producer).

### Right-click inspection

For a calculation without a window, use
[`fields = derivatives(function, *args, **kwargs)`](SOURCE_BINDINGS.md#editing-the-return-value).
Read `fields['return']` and use `fields.assign('return', goal, through='price')`
to change the result through a specific input.

Orbit the right cloud in [Linked points](../examples/point_pair.py) to
give it a local camera angle. Right-click a dot, choose **yaw** beside
**x**, then drag **x** past another point and back before releasing.
The same dot stays selected through the depth sort. The
[two-bar mixer](DESIGN.md#inspect-a-drawing-while-it-runs) shows how
equal values can have different owners.

Keep RGB or RGBA on the stack in the drawing or pass it to a helper.
A cached palette can hide its origin. An unclaimed right-click opens
`draw_inspect` with the drawing’s [bindings](SOURCE_BINDINGS.md).
Try `.venv/bin/python ../cleanslate/inspect_stack.py`. Right-click a bar.
Open **right**, then **width** and drag **gain**. The result beside each
label remains editable. Below the drawing, open **bar** to see its
parameters and calculations, or **bars** to see the loop that called it.
Empty space opens the enclosing view.

Right-click the empty part of a tinted view. The `tint` swatch follows
the supplied argument or the `@gui(tint=...)` declaration even when the
body omits that parameter. Try `.venv/bin/python ../cleanslate/inspect_results.py`.
Pick a card for its radius, its edge for outline width or its label
for font size. Expand **Behind** under the label to edit the card in
the same popup. These edits can change the example's Python source.

Set `meltygui.toggles.inspect_min_size` to change the minimum width
and height of rectangular inspection targets. The default is 14 logical
pixels. Zero restores exact picking. Try right-clicking beside a thin
bar in `../cleanslate/inspect_size.py`. Change the minimum and click
again. Each rectangle grows around its center within its clip. Letters
use the same rule. This only affects new inspections.

The default passes a [nested view of the bindings](DESIGN.md#follow-a-drawing-back-to-the-view)
to `draw_any`. A custom inspector still gets the original mapping.
Use `draw_any(input_value)` for a flat list as below. Register a view
process-wide with `inspect_gui`. `meltygui.inspect_gui(None)` restores the default.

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
