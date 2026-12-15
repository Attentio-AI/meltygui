# Building an app

Install the framework into the same environment that runs the app. Both the
package name and import name are `meltygui`. There is no `src` package and no
requirement to launch from the framework checkout.

Start with [the interaction and the call](DESIGN.md#start-with-the-interfaces).
Here a musician can change the tempo and see how long each beat lasts.

```python
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_float


@save
class Song:
    bpm = 120.0


@gui(height=None)
def tempo(input_value: float):
    imgui.text("Beats per minute")
    changed, bpm = draw_float(input_value)
    if bpm > 0.0:
        imgui.text(f"{60_000.0 / bpm:.1f} ms per beat")
    return changed, bpm


@os_window
def timing():
    _, Song.bpm = tempo(Song.bpm)
```

Save this as `timing.py` and run it. Drag the number or click to type.
At 120 beats per minute each beat takes 500 ms. Try 90, then close and
reopen the window. `@save` keeps the tempo in `Song.pkl` beside the script.

The caller uses `tempo` just like `draw_float`. You can change how the
view displays the interval without changing how the app edits a number.

For new work, continue with [Designing a feature](#designing-a-feature),
the [view guide](GUI_VIEW_GUIDE.md) and [contribution guide](../CONTRIBUTING.md).

## Legacy window lifecycle

The following reference through “Sibling state parameters” covers
`@render_func` and `glfw_window` apps.

The loop starts after the main module finishes defining its windows.
Desktop root windows restore their content size from the app session before
the first layout pass; the decorator's `width` and `height` are initial defaults.
Injected state persists across frames and sessions. Call render functions every
frame, returning `(changed, value)`. For nested windows, pass `closable=True` and
an `open_requested` event to the same call every frame. Use `glfw_window=True` to
host a child in a native window; its lifecycle follows the same rules.

Closed, event-opened dialogs may skip the renderer call entirely. Inject a
`WindowCallState` from `meltygui.core.windowing.window_visibility`, guard with
`dialog.needs_call(open_requested)`, and call `dialog.draw(draw_renderer, value,
open_requested=open_requested, ...)` inside the guard. The state keeps active
windows receiving lifecycle calls and consumes deferred results even when a
selection closes the window. Put default-value lookups inside the guard too.
The guard's handles are runtime-only; the renderer still owns its saved state.

### Window size and position: `initial=`, never `width=` / `height=`

`width=`, `height=` and `window_pos=` on a call are applied **every frame**: they
pin the window, so the user cannot resize or move it and the persisted geometry
is thrown away. To give a window a starting size or place, pass
`initial={...}`; it is written once, on the window's first frame, and the user's
(persisted) geometry wins afterwards:

```python
draw_dep_manager(value, name="Dependencies", closable=True, as_window=True,
                 open_requested=clicked,
                 initial={"width": 760, "height": 620, "window_pos": (240, 90)})
```

`initial` also works at decorator level (`window(initial={...})`); a caller's
`initial` wins over the decorator's. Pass `width=` / `height=` only to views laid
out by their parent (a tile, a cell, a button), where the parent owns the size.

## Live backgrounds and overlays on cached views

Use `@render_func(draw_background=paint_backing)` for a lightweight live pass
beneath a view's body. It receives the same arguments as `draw_overlay`, but
its `draw_list` is the window's body list, before cached pixels and shadows.
It runs on normal draws, cache hits, and frozen resize replay. A cached
ancestor first places its children, then repaints their backgrounds and
resident body pixels in parent-first order. `draw_background` replaces the
wrapper's usual `show_bg` painting; callbacks normally return `None`, or may
return `(False, bg_color)` to supply the background-color stack for children.

`draw_text` uses the reusable `paint_view_background` callback, which honors
`show_bg`, the view's tint/style and live bounds. Background drawing does not
rerun the text layout. The current pixel cache still captures composited
background and body pixels: this pass fills live bounds, including newly
exposed space, but cannot recolor underneath an existing snapshot. Style edits
use normal invalidation, and edits to a background callback invalidate its
associated tiles. Use the foreground hook for uncaptured animated decoration.
A descendant needs its own cached body for this independent replay; an
uncached child flattened into a cached ancestor keeps that ancestor's pixels
until the ancestor draws again, so its background cannot erase its text.

Pass a plain callable as `@render_func(draw_overlay=draw_status)` or as a
per-call `draw_overlay=` override. It runs after the body on each rendered
frame, including blit hits, layout-owned child texture replay during frozen
resize, and cached ancestors. Uncached
views support the same callback. Normal idle-window sleeping still applies.

Framework scrollbars use this same path for every view, with or without
caching or freeze resize. They are never baked into tile textures. Cached
ancestors retain descendant scrollbar owners alongside custom overlays, so
live clipping, thumb geometry and drag subscriptions continue during replay.
Scrollbar drag input still uses the normal event router; wheel input remains
in the wrapper. Scroll changes invalidate content through `scroll_offset`.

The callback may accept any subset of the keyword arguments `input_value`,
`draw_state`, and `draw_list`. `input_value` is the current input supplied to
the view; `draw_state` is its existing state. Draw primitives into the supplied
`draw_list`, which is clipped and masked behind higher windows. Use
`draw_state.abs_left` / `abs_top` for cached live screen coordinates. Balance
any draw-list pushes/pops inside the callback. Use `draw_state.on_action` for
interactions, as with the built-in scrollbar. Keep ordinary controls and
`render_func` calls in the body; the overlay itself must not be decorated.

When a cached parent owns child layout, use `draw_overlay_background=` to
place those children with `place_overlay_view` and, when needed, paint their
resident body pixels with `paint_cached_view`. On replay, background callbacks
run parent first, before descendant overlays. Foreground `draw_overlay`
callbacks then run child first, leaving the parent's controls on top. Both
callbacks accept the same arguments and obey the same budget. Keep expensive
resource preparation in the body. Private injected state parameters (names
beginning with `_`) stay local to their view and are excluded from tile links.

Lightweight rows can reuse the view-selection appearance with
`Melty.paint_selection(draw_state, draw_list, (x, y, width, height))` in their
overlay. Pass live absolute bounds; the painter uses the owning view's tint
and clip. This avoids a render wrapper per row and keeps selection out of the
cached body. File listings and project trees share their row-overlay painter.

Callbacks must be very lightweight: taking **more than 0.5 ms of render-thread
CPU time** shows a warning while the callback keeps rendering. The budget uses
`time.thread_time()` so scheduler pauses and work on other threads are excluded.
This is not a wall-clock latency guarantee; blocking I/O and resource preparation
still belong outside overlays. Warnings wrap within the visible view and fade
over five seconds. A foreground callback can call `overlay_checkpoint(draw_state,
"phase name")` after each phase; the warning retains that slow call's CPU breakdown,
accumulating repeated labels. Checkpoints are inert outside the timed callback.
A callback can instead return `{'overlay_timings': {'phase name': seconds, ...}}`.
This plain-data form needs no checkpoint import when app and toolkit definitions
are hot-swapped independently; those timings are displayed on the same warning.
Exceptions and invalid callbacks disable rendering for that view and discard the
failed geometry. Replacing the callback or hot-swapping its code retries it.

See [the runnable overlay example](../examples/render_overlay.py).

## Common imports

```python
from meltygui import draw_text, draw_voxels, glfw_window, imgui
from meltygui.core.core_render import render_func
from meltygui.core.rendering.core_decoration import defaults, no_save
from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.conversion.render_host import RenderHost
from meltygui.view.code_view import draw_function_live
from meltygui.graphics import Filter
from meltygui.chat import draw_chat_interface, register_chat_backend
```

`meltygui.persisted(name, factory, app_id=...)` retains app-owned objects in
addition to automatically retained view state. Keep an existing app's `app_id`
when migrating so its session file remains the same.

## Read-only text

Use `draw_text(output, editable=False)` for selectable console output or previews.
Caret navigation, selection and copy remain available; typing, paste, cut, completion
and inline editing widgets cannot change the value. Focusing this view does not
open the native touch keyboard. Selection stays in the view's normal persisted state.

## Settings

`@glfw_window(settings=...)` takes a plain dict of defaults and keeps it between
runs. The dict is loaded in place before the loop starts, so the app reads it
like any dict; nested dicts are sub-folders of the settings window.

```python
SETTINGS = {'font_size': 14, 'editor': {'tab_width': 4, 'wrap': False}}

@meltygui.glfw_window(settings=SETTINGS)
def editor():
    size = SETTINGS['font_size']
```

The dict's own values are the schema: a saved value only lands on a key the
dict has, with the same type, so a renamed or removed setting disappears and a
new one shows its default. The file is `$XDG_CONFIG_HOME/<app_id>/settings.json`
(default `~/.config`), one section per window name, written when the settings
window changes a value and on exit. A window with settings shows a cog in its
title bar, just inside the window controls, that opens the settings window
(the dict drawn as a child native window). With OS decorations, including macOS,
the cog sits at the right of the app's content header; a headerless app reserves
a control row above its body. See `meltygui/examples/settings_demo.py`.

## Tiled editors

Mark an editor with `@render_func(multi_instance=True)` to offer it in every
tile's editor dropdown. Registration happens when its module is imported; the
flag does not open a window. A render function defined elsewhere (a library
view) registers with `multi_instance(view)`, and keeps its own `display_name` /
`icon` / `tint` in the picker. A plain callable (no render boundary of its own)
is offered through the host's `multi_instance_renderers`:

```python
from meltygui import draw_claude_chat     # one call of draw_chat_interface
draw_tiles(tiles, draw_state, multi_instance_renderers=(draw_claude_chat,))
```
 A tile calls its editor with `layout_frame` (its
four edge dicts); an editor that lays out columns forwards it to the view that
does, as `draw_chat_interface(layout_frame=...)` does, so the columns stay
inside the tile instead of adopting the window frame. A `Tile` in the app model owns the selected function
reference and its `input_value`. `Tile` and `Split` are `DictConversion` models,
so the normal app/session persistence saves the layout and function references.

```python
from meltygui.model.tile_model import Split, Tile

@render_func(multi_instance=True, tint=(0.2, 0.4, 0.6))
def draw_scene(input_value: Scene, state: ViewportState = None):
    ...
    return changed, input_value

# Store this on your app model. A layout always has a Split root.
app_model.tiles = Split("x", [
    Tile(render_func=draw_scene, input_value=scene),
    Tile(render_func=draw_scene, input_value=scene),
])
```

The host declares `multi_instance_renderers=()` to receive the eligible
function references from core, and passes that parameter to `draw_tiles` along
with its injected `TileManagerState`. The selected editor receives the tile's
input unchanged: the app supplies a compatible value, or the editor accepts
`None` and uses injected model/state. Choosing another editor does not construct
or convert model data.

Each tile has independent injected view state. Switching editors and switching
back restores that tile's editor state. Splitting inherits the renderer and
shares the input value, while creating a new view instance. See
`examples/tile_manager.py` for a runnable demo with counters and notes.

### Sibling state parameters

Each consuming tile gets one compact link-icon dropdown beside the tile switcher.
The menu presents one column per injected parameter, with its name, required type,
and eligible sources. Columns wrap on narrow displays. Selected rows have an
outline, stronger fill and a fixed checkmark gutter so labels stay aligned.
Selections leave the menu open; Escape or a click outside closes it.

`[tile switcher] [chain · selected-source icons]`

The trigger reserves one icon slot per parameter. Auto shows the resolved source
icon; missing icons use a chain, and Self contained uses a database. Auto rows
use a wand icon.

Parameters come from the selected function's signature:

```python
from meltygui import DrawState, render_func

@render_func()
def draw_consumer(input_value, source: DrawState[draw_source] = None,
                  selection: SelectionState = None):
    ...
    return changed, input_value
```

`DrawState[draw_source]` is a runtime framework annotation: `source` receives the
actual draw state of the selected sibling instance of `draw_source`, or `None`
when unlinked/unavailable. Declare/import the source function before using it in
an annotation. The consumer's own `draw_state` parameter is unchanged. A source
reference exists before either tile renders; geometry and body-produced fields
reflect its latest render, so a newly created view has no rendered geometry yet.
This convention is runtime metadata, not a standard static Python generic.

A view can set `draw_state.nickname = "My instance"` to identify itself in link
menus. Nicknames are display metadata: changing one never changes the unique ID,
cache identity, or saved bindings. Leave it `None` to use the tile name. Source
rows colour the renderer icon and subtly tint the text using the instance's
`current_tint`, falling back
to its renderer/tile tint before its first render. Duplicate nicknames retain a
tile-ID suffix so distinct instances remain selectable.

A `DictConversion` state parameter (default `None`, or without a default) offers
compatible owned state from siblings. Unlinked state is still created locally
by core. Linking borrows the source instance without changing its owner or
replacing the consumer's retained local instance. State sources are the sibling's
owned instances, not the instances it may itself borrow from another tile.

Each parameter column lists **Auto**, eligible sibling sources in the same tile
tree, then **Self contained** with a database icon. Self contained uses a private
local state object, or `None` for a view reference. Existing manual and local settings are
preserved. Auto chooses the source with the fewest parent/child edges through
the tile tree, not pixel distance, so resizing cannot change its selection.
Equal distances retain the current eligible source; without one, stable tile ID
order breaks ties. Auto remains selected when there are no eligible sources and
uses `None`/local state until a source becomes available. Manual choices stay pinned.

Splitting copies the original tile's link settings, including Auto and settings
for other renderers, into an independent dictionary on the new tile. It also
inherits Auto's tie preference. The new tile keeps its own local state; editing
its links does not change the original's links.

Bindings persist by renderer, parameter, source tile ID and source parameter.
Reordering a tile preserves its links. A missing or incompatible source is shown
as **Source unavailable** and uses `None`/local state until restored or explicitly
changed. Switching a consumer's renderer preserves that renderer's bindings for
when it is selected again. Sources belong to the same `draw_tiles` tree; views
don't need sibling traversal or registration code. Caller-supplied state also
works outside tiles, including `source=some_draw_state`.

Injected objects are cache dependencies: attribute edits invalidate consumers,
including across cached frames. As elsewhere, report in-place edits with the
view's `changed` result. See `examples/tile_sibling_links.py` for both annotation
forms without changing any existing file-tree or editor view.

Hosted renderers can declare `instance` and `layout_frame` parameters. These
receive the tile's existing conversion identity and its four shared frame edges,
so instance-targeted commands and nested column layouts stay within that tile.
An editor created by a corner split first renders when the drag ends, after its
initial size is known.

Files in an installed library are read-only to the live editor. App source roots
are registered from the app's entry point and decorated functions. An editable
framework checkout can also be edited; an ordinary wheel in site-packages cannot.

## Designing a feature

**Start with the interfaces.** Describe what a practiced user can do in one
gesture. Write the caller before the implementation. Put it beside a related
call, then try writing both from memory. Reuse the names, argument order,
defaults and return shape that make one predictable from the other.

**Build the house before painting the mailbox.** Make the simplest complete
interaction work, then [try the next edit](DESIGN.md#try-the-next-edit).
Assume the first design will change. Keep a decision in one place so you
can revise it after using the feature.

**Locality.** Each thing lives next to what it belongs to, at the smallest scope that holds
all of its users. Apply it to code, state, UI and lifetime, and let structure grow only when a
second user appears somewhere else:

- **Code**: a feature is one file in the app that uses it: its state class, its handful of
  functions and its view together. Move a part into meltygui / meltygui_pro when a second app or
  view needs it, or the package-split rules require it, and say what asked for it.
- **State and config** live with what they describe. Keep shared app values in
  `@save` and tunable source literals in `@save(to_code=True)`. Let `@gui` inject
  a typed object for each view's own state. Use `no_save` for runtime-only
  fields. See [State](GUI_VIEW_GUIDE.md#5-state).
- **UI**: a feature appears beside the things it acts on and takes its context (project, file,
  selection) from those neighbours, the way the app's most recent features do. It is built from
  the widgets already here; menus and chords go in the app's entry module; both backends
  identical.
- **Lifetime**: what a feature starts (a process, a thread, a watch) belongs to it: stopped
  by its own explicit action and at app exit, never as a side effect of something unrelated.
  Background work is a daemon thread writing plain fields and calling `request_render()`, the
  view invalidating while it runs; heavier machinery only when that pattern cannot do it.

Older subsystems grew under different pressures; take proven recipes from them (spawning,
streaming, waking the UI), not a new feature's shape.

**A design doc is a page.** Lead with the gesture and the caller. Show the
state, view and build order. Say what you want to learn by using the first
version. Keep later ideas separate. If the design needs more space, explain
why and go ahead.

## Native application hosts

An iOS application uses its ordinary Python entry module, including `boot`,
`@glfw_window`, `persisted` and `run`. The UIKit host installs MeltyGUI's native
runtime before importing that module. Desktop and native hosts share root layout,
settings, fonts and session initialization; only platform input, graphics targets
and frame pacing belong to the host.

Declare sources, resources and dependencies in `[tool.melty.app]`. The packaging
commands live in `meltygui.platforms.ios`; applications do not copy the native
host or provide a platform-specific Python adapter. See the
[iOS build guide](../meltygui/platforms/ios/README.md) and the
[toolkit-only counter](../examples/portable_counter/main.py).

## Native binding imports

MeltyGUI uses a namespaced ImGui binding. Low-level app code should use
`from meltygui import imgui` (or `import meltygui_imgui as imgui`). Mixing contexts from
upstream `imgui` with MeltyGUI's binding is unsupported. The upstream packages
can coexist because the support wheels install different Python namespaces.

The optional tensor backend similarly uses `meltygui_pycuda`. A child project's
own `pycuda` dependency remains independent of MeltyGUI's internal backend.
