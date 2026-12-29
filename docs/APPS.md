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

The decorator on `Song` tells you where a tempo edit should persist.
All three versions work with the same `tempo(Song.bpm)` call. Preserve
the author's choice when adding another view, including no decorator.

| Where the edit belongs | What to put above `class Song` | After changing 120 to 90 |
| --- | --- | --- |
| This run, in RAM | No decorator | The next run starts at 120. |
| This computer | `@save` | `Song.pkl` restores 90 on this computer. |
| All installations | `@save(to_code=True)` | The Python default becomes 90. That change travels with the code. |

Try [all three in one inspector](DESIGN.md#start-with-the-interfaces).

For a dictionary at module level, give the assignment a name and edit its entries in place.

```python
from meltygui import save

layout = save({})
colors = save({'accent': (.36, .82, .72, 1.)}, to_code=True)
```

Both return ordinary dictionaries. At checkpoint or clean exit, `layout`
goes into `layout.pkl` beside the module and `colors` updates the dictionary
inside its `save` call. A changed computed default can become a literal.
[Inspect](SOURCE_BINDINGS.md#inspecting-a-drawing) uses the same owner.

| Other state | Owner |
| --- | --- |
| One view's selection, search or scroll | Its [injected state](GUI_VIEW_GUIDE.md#state) |
| A document open in several editors | One [Source](NATIVE_EDITOR.md) |
| A window's optional cog menu | The dictionary passed to `@os_window(settings=...)` |

For the cog menu, supply a dictionary of defaults. The popup edits the
dictionary in place with `draw_any`. Matching names and types load from
`$XDG_CONFIG_HOME/<app_id>/settings.json` (normally under `~/.config`),
under the window name. A new key gets its default. Keep app data such as
`Song.bpm` in its own store.

## Share a computed result

Use a `LiveDict` when several views read changing data. Write through the
mapping and Melty wakes the views that read the affected values. A plain
lookup like `stock["Gears"]` needs no setup beyond the mapping itself.

```python
from meltygui import LiveDict, gui, imgui

stock = LiveDict({"Gears": 5, "Belts": 3})


@stock.computed
def order(parts, target):
    return {name: target - n for name, n in parts.items() if n < target}


@gui
def summary(input_value: int):
    missing = order[input_value]
    imgui.text(f"Order {sum(missing.values())} units")
```

Call `summary(10)` in a window. Set `stock["Gears"] = 8` from another
view and the total changes from 12 to 9. Any view reading `order[10]`
shares that calculation. You can also write `order = stock.computed(fn)`.
Read the answer inside the view each time it runs. An answer you keep
is a snapshot. A nested mapping you keep follows its path across edits.

- **Data.** A `LiveDict` copies its inputs. Nested dictionaries stay editable.
  Lists become tuples. Dictionaries in sequences and all computed results
  are read-only. Replace a sequence through its owning key. Keys can be
  strings, bytes, integers, `None` or tuples of these. Values can also
  include floats and booleans. Unsupported objects raise `TypeError`.
  A normal `@save` class can keep a `LiveDict` across launches.
- **Work.** Use fast, pure functions on the render thread. Read changing
  inputs through `LiveDict` or pass them in the lookup key. Melty cannot
  observe ordinary globals. A `LiveDict` keeps eight recent answers across its
  functions. An uncached lookup runs the whole function.

## Designing a feature

Start in one file beside the code that uses it. Sketch the gesture and
[write the call you want the framework to support](DESIGN.md#start-with-the-interfaces).
Get the entire interaction working, then
[try the next edit](DESIGN.md#try-the-next-edit).

Keep knowledge and machinery local. Put each part in the smallest scope
that holds all its users. Its effects can reach the whole app. A single
[style lambda](DESIGN.md#what-a-rule-sees) can change every view while
knowing only its inputs. It needs no knowledge of the underlying data
or how Melty draws the views. Prefer that one-line change over adding
machinery just to limit its reach.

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
