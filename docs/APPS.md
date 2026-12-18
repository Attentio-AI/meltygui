# Build an app

Use the Python environment where you [installed MeltyGUI](DEVELOPMENT.md#setup).
Keep your app in its own folder. A musician wants to change the tempo and
see how long each beat lasts.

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

## Where state lives

| Value | Owner |
| --- | --- |
| Tempo shared across views and restarts | A class decorated with `@save` |
| A tunable default in a Python file | A class decorated with `@save(to_code=True)` |
| One view's selection, search or scroll | Its [injected state](GUI_VIEW_GUIDE.md#state) |
| A document open in several editors | One [Source](NATIVE_EDITOR.md) |
| A window's optional cog menu | The dictionary passed to `@os_window(settings=...)` |

For the cog menu, supply a dictionary of defaults. The popup edits the
dictionary in place with `draw_any`. Matching names and types load from
`$XDG_CONFIG_HOME/<app_id>/settings.json` (normally under `~/.config`),
under the window name. A new key gets its default. Keep app data such as
`Song.bpm` in its own store.

## Designing a feature

Start in one file beside the code that uses it. Sketch the gesture and
write the call first. Get the entire interaction working, then
[try the next edit](DESIGN.md#try-the-next-edit).

Keep each part in the smallest scope that holds all its users.

- **Code.** Keep a feature's state class, helpers and view together until
  another caller needs one of them. Move the shared part to its
  [owner](../CONTRIBUTING.md#files-and-ownership).
- **Data.** Keep values with the things they describe. Let each view
  own its interaction state, even when two views edit the same model.
- **UI.** Put the controls beside their result. Reuse the
  [public views](GUI_VIEW_GUIDE.md#public-views). Keep app menus and
  shortcuts in the entry module.
- **Lifetime.** A feature that starts a worker, process or watch owns
  its cleanup on explicit stop and exit. Consume results before drawing
  and dispatch work afterwards. Wake the [readers](GUI_PROTOTYPE.md#results-from-other-threads)
  when results arrive.

## Native application hosts

Use bare `@os_window` for desktop apps. The function name gives the window
its title. Use `from meltygui import imgui` for low-level drawing so
every view uses Melty's binding and context.

The [iOS host](../meltygui/platforms/ios/README.md) runs a plain ImGui
`@glfw_window` root. The retained desktop host uses OpenGL and has no
Metal port. The iOS build reads `[tool.melty.app]` from the app's project.
