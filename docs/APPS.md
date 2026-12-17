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

Continue with [Designing a feature](#designing-a-feature),
the [view guide](GUI_VIEW_GUIDE.md) and [contribution guide](../CONTRIBUTING.md).

## Settings

`@os_window(settings=...)` takes a plain dict of defaults and keeps it between
runs. The dict is loaded in place before the loop starts, so the app reads it
like any dict. Nested dicts become sub-folders in the settings popup.

```python
from meltygui import os_window

SETTINGS = {'font_size': 14, 'editor': {'tab_width': 4, 'wrap': False}}


@os_window(settings=SETTINGS)
def editor():
    size = SETTINGS['font_size']
```

The dict's own values are the schema. A saved value only lands on a key the
dict has, with the same type, so a renamed or removed setting disappears and a
new one shows its default. The file is `$XDG_CONFIG_HOME/<app_id>/settings.json`
(default `~/.config`), one section per window name, written when the popup
changes a value and on exit. A window with settings shows a cog in its title
bar. The cog opens the dict as a popup drawn with `draw_any`.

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

The iOS host runs an app's ordinary entry module with a plain ImGui
`@glfw_window` root. `@gui` roots and views have not run on iOS yet, and the
[iOS build guide](../meltygui/platforms/ios/README.md) explains why.
Declare sources, resources and dependencies in `[tool.melty.app]`. The
packaging commands live in `meltygui.platforms.ios`, so applications do not
copy the native host or write a platform adapter.

## Native binding imports

MeltyGUI uses a namespaced ImGui binding. Low-level app code should use
`from meltygui import imgui` (or `import meltygui_imgui as imgui`). Mixing contexts from
upstream `imgui` with MeltyGUI's binding is unsupported. The upstream packages
can coexist because the support wheels install different Python namespaces.

The optional tensor backend similarly uses `meltygui_pycuda`. A child project's
own `pycuda` dependency remains independent of MeltyGUI's internal backend.
