# MeltyGUI structure map

This tree keeps `@gui` and what it runs on. The [core guide](../meltygui/core/README.md)
maps `meltygui/core/` folder by folder. For a bug report, start with
[Chat symptoms](repo-map.md#chat-symptoms). The relocation inventory this file
held before the cut stays readable in `.essential/baseline/docs/STRUCTURE_MAP.md`.

## Layout

```text
meltygui/
    __init__.py       # public package names (os_window, save, Source ...)
    rust.py           # public @gui draw functions, VIEWS written by stubs.py
    view/common/      # @gui views, one <thing>_view.py each
    core/             # shared runtime, see core/README.md
    editor/           # the native code editor behind draw_editor
    model/            # Source, editor analysis, tensors, textures, palettes, input recordings
    state/            # editor state, the undo stack, shared enums
    code/             # hotswap and source analysis for the editor
    graphics/         # shader filters over textures
    models/           # per-file metadata (file_meta.py)
    platforms/ios/    # iOS build and native host
    resources/        # fonts and licences
    gnome_extension/  # window geometry feed for GNOME
    hdr_color.py      # extended sRGB and Rec. 2020 colour
    image_load.py     # images as linear scRGB
    text_index.py     # a project's text files for the roster and import graph
native/
    gui_prototype/    # Rust @gui engine, built as meltygui/core/rendering/_gui_native
    source/           # Rust Source store, built as meltygui/model/_source_native
examples/             # runnable @gui apps
stubs.py              # regenerates rust.py VIEWS and the IDE stubs
tools/                # build_gui_prototype.py, build_source.py, release tools
```

## Where things live

| To work on | Start in |
|---|---|
| A view | `meltygui/view/common/<thing>_view.py`, then run `stubs.py` |
| `@gui` and `@os_window` | `core/rendering/gui_prototype.py`, `core/rendering/retained_gui_prototype.py`, `native/gui_prototype/src/` |
| Rows, columns and tiles | `core/rendering/gui_layout_prototype.py`, `core/layout/edge_constraints.py`, `view/common/tiles_view.py` |
| `@save` and saved sessions | `core/runtime/app_save.py`, `core/runtime/app_session.py`, `core/conversion/load_save_v2.py` |
| `Source` and `Source.tree` | `model/source_model.py`, `model/source_file_model.py`, `model/tree_model.py`, `native/source/src/` |
| The code editor | `view/common/editor_view.py`, `editor/editor.py`, `editor/keys.py`, `editor/suggest.py`, `model/editor_model.py` |
| Live editing and hotswap | `core/definition_hotswap.py`, `code/hotswap.py`, `core/automation/mcp_hotswap.py` |
| Relative styles | `core/styling/relative_style.py`, `core/styling/style_table.py`, `view/common/style_editor_view.py` |
| Colour and HDR | `hdr_color.py`, `view/common/color_picker_view.py`, `model/display_model.py`, `core/graphics/wayland_color.py` |
| Tensors and volumes | `core/graphics/tensor_core.py`, `core/graphics/cuda_march_core.py`, `model/tensor_model.py`, `model/cuda_texture_model.py` |
| Textures | `model/texture_model.py`, `view/common/texture_view.py`, `graphics/` |
| Input recording and agent access | `model/input_recording_model.py`, `core/automation/` |
| Windows and platforms | `core/windowing/`, `core/windowing/backends/`, `core/runtime/native_app.py`, `platforms/ios/` |

The view guide is [GUI_VIEW_GUIDE.md](GUI_VIEW_GUIDE.md), the engine is described in
[GUI_PROTOTYPE.md](GUI_PROTOTYPE.md) and the editor in [NATIVE_EDITOR.md](NATIVE_EDITOR.md).
