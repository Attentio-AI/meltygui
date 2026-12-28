# MeltyGUI

MeltyGUI turns Python values into interactive views. Edit a number in a
property pane and watch its literal change in the editor. Both views use
the same object.

The goal is to give ordinary PyTorch code the same immediacy. **How does
this tensor change with respect to a parameter, an axis or another
tensor?**

**Migration in progress.** Essential is now the base for desktop
`@gui` apps. The [OpenGL and CUDA volume renderers](docs/TENSOR_RENDERING_REQUIREMENTS.md#implementation-status)
are available internally. We haven’t ported the legacy `draw_voxels`
view to `@gui` yet.

## Try it

Run [`tools/setup`](docs/DEVELOPMENT.md#setup) in a checkout, then save this as
`settings.py` and run it with the environment's Python. It edits an
in-memory example. Try changing `gain` from each side, then drag the divider.

```python
import meltygui
from meltygui.rust import draw_any, draw_editor

source = meltygui.Source("gain = 0.5\nvisible = True\n", "settings.py")


@meltygui.os_window
def settings():
    code, values = meltygui.columns(2)
    with code:
        draw_editor(source)
    with values:
        draw_any(source)
```

## Examples

Run `.venv/bin/python examples/gui_editor_tree.py` to start. Each script
stands alone. Copy any one into your own app folder and run it there.

| Script | Try it |
| --- | --- |
| [Code and properties](examples/gui_editor_tree.py) | Edit **STEPS** in the code and drag **SCALE** in the property pane. Pass a Python path to work on a disposable copy. |
| [To-do list](examples/gui_todo.py) | Add a task, edit its title, filter by **Done** or right-click to delete. Reopen to see what `@save` kept. |
| [Panes and tiles](examples/panes.py) | Open a second scope and drag **Cycles**. Shift-click **Tiles** to compare layouts. Drag a tile corner to split it. |
| [Live theme](examples/theme.py) | Change **radius** beside the album preview. Open **Color** and drag above white. |
| [Linked points](examples/point_pair.py) | Drag either cloud, click a point to pin its partner and right-click to inspect the drawing. |
| [Hub conversations](examples/chat_demo.py) | Search your [Hub](docs/HUB.md) chats and compare recorded edits in **Files**. Uses your enrolled profile in read-only mode. |

## Find what you need

| I want to… | Start here |
| --- | --- |
| Build my first app | [A number and a live result](docs/APPS.md) |
| Write or reuse a view | [View guide](docs/GUI_VIEW_GUIDE.md) |
| Understand Melty's design | [Design principles](docs/DESIGN.md) and [decisions](docs/GUI_REQUIREMENTS.md) |
| Edit code and inspect values | [Source and the editor](docs/NATIVE_EDITOR.md) |
| Keep the Python call stack live while dragging a control | [`cache.with_callers()`](docs/GUI_VIEW_GUIDE.md#live-python-callers) and the [interactive tool](tools/inspection/live_callers.py) |
| Change the look of an existing view | [Relative styles](docs/GUI_STYLING.md) and [HDR](docs/HDR_PORTABILITY.md) |
| Add glass, shadow or blur to a view | [Style effects](docs/GUI_STYLING.md#effects) |
| Split a view into resizable panes | [Columns and rows](docs/GUI_VIEW_GUIDE.md#columns-and-rows) |
| Understand dragging and resizing | [Windows and shared edges](docs/WINDOW_COLLISION_COLUMNS.md) |
| Diagnose a bug | [Code and test map](docs/repo-map.md) and [input replay](docs/INPUT_RECORDING.md) |
| Change the framework | [Contributing](CONTRIBUTING.md), [runtime](docs/GUI_PROTOTYPE.md) and [development](docs/DEVELOPMENT.md) |
| Explore an open question | [Experiments](docs/EXPERIMENT_IDEAS.md) |
| Prepare a distribution | [Support wheels](docs/SUPPORT_WHEELS.md) and [publishing](docs/PUBLISHING.md) |

## License

MeltyGUI is licensed under [Apache 2.0](LICENSE). Bundled third-party code
and [assets](meltygui/resources/THIRD_PARTY_NOTICES.md) retain their own
licenses. The commercial IDE is distributed separately.
