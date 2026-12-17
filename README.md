# MeltyGUI Essential

This experiment runs Melty views on one engine, `@gui`. Open the editor
and its property pane on a throwaway copy of the example program.

```sh
.venv/bin/python examples/gui_editor_tree.py
```

Drag **SCALE** on the right and watch the number change in the code. Edit
**STEPS** in the code, then open **ACCENT** and pick a colour brighter than
white. Both panes edit one [Source](docs/NATIVE_EDITOR.md).

The original checkout remains the place to run `@render_func` apps.
See the [experiment report](docs/ESSENTIAL.md) for the scope of the cut,
remaining dependencies and measurements.

## Getting started

[Set up a checkout](docs/DEVELOPMENT.md#setup) with the Rust view host and
Source extension. A regular wheel builds both for the target interpreter.
The desktop renderer uses OpenGL. The library also retains the OpenGL and
CUDA volume rendering code for PyTorch work. The old tensor controls used
the retired view system.

## Build an app

[Building an app](docs/APPS.md) starts with a value, a view and a window.
See [Designing a feature](docs/APPS.md#designing-a-feature) for how to turn
a gesture and a few lines of calling code into a working first version.

For `@gui`, the [styling guide](docs/GUI_STYLING.md) walks through an editable
dictionary, a view swap that keeps state and two overlapping glass lenses.
The [relative styling design](docs/GUI_STYLING_REVIEW.md) explores how
developers can reshape their own tools while using them. The
[24-study review](docs/GUI_STYLING_EVIDENCE.md) covers layout changes,
interaction, and the limits of the 192-screen audit.
The [experiment priorities](docs/GUI_STYLING_TRIALS.md#experiment-priorities)
start with the [live editing loop](docs/GUI_STYLING_TRIALS.md#live-editing-loop)
from code to the UI and back. Follow [one opening chat row](docs/GUI_LAYOUT_AD.md#one-half-open-chat)
to see how measurements help [diagnose a layout change](docs/GUI_STYLING_EXPERIMENTS.md).

Browse [experiment ideas](docs/EXPERIMENT_IDEAS.md) from Hub chats and see
what earlier trials left open.

## One source, two editors

```python
import meltygui
from meltygui.rust import draw_any, draw_editor

source = meltygui.Source("gain = 0.5\nvisible = True\n", "settings.py")


@meltygui.os_window
def settings(split: list):
    with meltygui.columns(("code", "values"), sizes=split or None) as panes:
        with panes.cell("code"):
            draw_editor(source)
        with panes.cell("values"):
            draw_any(source)
        split[:] = panes.sizes()
```

[Build a view](docs/GUI_VIEW_GUIDE.md) to add your own controls.
[Designing Melty](docs/DESIGN.md) explains the design and the
[structure map](docs/STRUCTURE_MAP.md) shows where the code lives.

## License

MeltyGUI is licensed under [Apache 2.0](LICENSE). Bundled third-party code and
assets retain their own licenses. The separate commercial IDE is not part of
this distribution.
