# Core, the shared runtime under `@gui`

Core runs `@gui` apps. It hosts each `@os_window` root on an OS surface, feeds the
Rust retained graph, delivers input, keeps state between runs and talks to the
platform. `Melty` in `melty.py` owns the shared runtime state. Views live in
`view/common/<thing>_view.py`, their models in `model/` and their state in `state/`.

## Root modules

- `melty.py` holds the `Melty` runtime (file watching, resources, surfaces, undo, hotswap plumbing).
- `definition_hotswap.py` patches live definitions in place and keeps their identity.
- `module_names.py` with `module_map.json` translates identifiers in older saved sessions.

## Folders

| Folder | What it does and where to start |
|---|---|
| `rendering/` | The `@gui` engine. `gui_prototype.py` (`@gui`, `@os_window`), `retained_gui_prototype.py` (the retained graph over `_gui_native`), `gui_window_prototype.py` (one graph per OS surface), `gui_layout_prototype.py` (rows and columns), `gui_module.py` (a plain ImGui app as a view), `gui_any.py` (`draw_any`) |
| `runtime/` | Boot and app state. `app.py` (boot sequence and import thread), `app_save.py` (`@save`), `app_session.py` (saved sessions), `app_settings.py`, `toggles.py`, `dispatch.py`, `native_app.py` (UIKit-paced host) |
| `windowing/` | Surfaces, title bars and OS edges. `surface.py`, `surface_frame.py`, `os_frame.py`, `gui_titlebar.py`, `wayland_move.py`, `backends/` (native Wayland, iOS and the ImGui renderer) |
| `input/` | Event delivery and devices. `event.py` (the `event` parameter), `input_handler.py`, `focus.py`, `context_menu.py`, `touch_input.py`, `ios_input.py`, `space_mouse.py` |
| `layout/` | `edge_constraints.py`, the one-dimensional edge solver shared by windows and panes |
| `styling/` | Relative styles and fonts. `relative_style.py`, `style_table.py`, `style_calls.py`, `effect.py`, `fonts.py`, the `layout_*.py` measurement modules |
| `cache/` | Drawing caches and invalidation. `tile_cache.py`, `tile_marks.py`, `invalidation_tracker.py` |
| `conversion/` | Persistence of plain objects. `dict_conversion.py`, `load_save_v2.py`, `missing_saved_class.py` |
| `graphics/` | GL, Metal and CUDA. `gl_state.py`, `scene_target.py`, `shader_func.py`, `tensor_core.py`, `cuda_march_core.py`, `metal_renderer.py`, `metal_tiles.py`, `screenshot.py`, `wayland_color.py` |
| `files/` | `workspace_paths.py` and `ios_file_observer.py` |
| `diagnostics/` | `notifications.py`, `fps_counter.py`, `gpu_frame_timer.py`, `perf_trace.py`, `resize_trace.py` |
| `automation/` | Agent access to a running app. `mcp_eval.py` (run code on the render thread), `mcp_hotswap.py` (hotswap a source file), [input recording and replay](../../docs/INPUT_RECORDING.md) in `input_recording_core.py` and `input_replay.py` |

## A frame of an `@os_window` app

1. `@os_window` in `rendering/gui_prototype.py` hands each root to `glfw_window` in `runtime/app.py`, which registers one window per root while the app module loads. An import thread loads the rendering modules meanwhile.
2. Once the module returns, `app.py` loads the saved session and draws the first frame.
3. `windowing/surface.py` gives each root its OS window, and `rendering/gui_window_prototype.py` holds its retained graph.
4. `rendering/retained_gui_prototype.py` runs the view bodies that changed and declares them to the Rust crate in `native/gui_prototype`.
5. `windowing/backends/` and `graphics/` present the frame.

## Tensors on the GPU

`graphics/tensor_core.py` draws a tensor's image with both raymarchers, the GL pass
and the in-place CUDA pass in `graphics/cuda_march_core.py`. `cuda_context_core.py`
owns CUDA context leases, kept on `Melty.cuda_interop`. `cuda_interop_core.py` maps
GL buffers for CUDA, and `cuda_kernel_core.py` compiles and caches kernels.
`model/cuda_texture_model.py` exposes versioned CUDA tensors as `GLTexture` values.
The rules are in [tensor rendering requirements](../../docs/TENSOR_RENDERING_REQUIREMENTS.md).
