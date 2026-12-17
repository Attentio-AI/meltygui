# Architecture gaps

Reviewed 2026-12-17 in the essential worktree, which keeps `@gui` and removes
`@render_func`, the studio and the old text editor. This is a dated work
inventory. The standard is [Contributing](../CONTRIBUTING.md). Findings come
from current call sites and ownership, not just filenames or imports. They name
coupling, and not every listed item is visibly broken.

## Tensor renderers have no `@gui` view yet

Both volume renderers stay as low-level components, as
[the tensor rendering requirements](TENSOR_RENDERING_REQUIREMENTS.md) ask.
The OpenGL pass is `voxel_pass` in [tensor_core.py](../meltygui/core/graphics/tensor_core.py)
and the CUDA raymarcher that reads a tensor in place is
[cuda_march_core.py](../meltygui/core/graphics/cuda_march_core.py).
[tensor_model.py](../meltygui/model/tensor_model.py) owns slicing, dtype and axis
handling, neural-flow transforms and shape arithmetic, and
[camera_model.py](../meltygui/model/camera_model.py) owns camera math. Neither
loads a view or CUDA.

The `draw_voxels` and graph views were `@render_func` views and are gone with
it. No `@gui` view draws a tensor yet, and no example shows one.

CUDA-to-GL uploads live in [cuda_texture_model.py](../meltygui/model/cuda_texture_model.py).
Versioned tensors become `GLTexture` values, with each texture, PBO and
registration owned by the supplied `GLState`. Context selection, registration,
copying and diagnostics live in [cuda_interop_core.py](../meltygui/core/graphics/cuda_interop_core.py),
with context ownership in `core/graphics/cuda_context_core.py`. Torch and the
CUDA libraries stay optional until the adapter is used. Partial allocations are
cleaned up, mappings unmap on copy failure, and CUDA unregistration must succeed
before the GL buffer is deleted.

## Files metadata keeps its persistence workers

[FileMetaProxy](../meltygui/models/file_meta.py) keeps its dict-like adapters,
shared store and persistence workers. Its polling loop cannot stop
cooperatively, so moving worker ownership would strand an already-active frame
during hotswap. That extraction was deliberately deferred. Reload preserves held
entry identities and local deletions when merging an external writer.

Folder tints live in each folder's `.melty` (the `melty_meta` library), and
[tint_model.py](../meltygui/model/tint_model.py) is their one reader and writer
(an in-memory cache, a watcher thread, debounced writes). Views call
`tint(path)` and `set_tint(path, value)` there.

## Native editor and `Source` debts from the port

Added 2026-11-11 with the port described in [Native editor](NATIVE_EDITOR.md),
rechecked 2026-12-17.

- **Two listeners, one slot.** `model/editor_model.py` and
  `model/code_dict_model.py` both call
  `extensions.register('definition_hotswapped', ...)`, and the registry keeps
  one callback per name. Whichever module is imported last silences the other,
  so either `CodeDict` readers or `Analysis` stop following hotswaps. The fix is
  an event with several subscribers.
- **`suggest` hands the text helpers a stand-in.** The helpers now live in
  `editor/python.py`. They keep caches on whatever object they are given, and
  `editor/suggest.py` passes a `Bag` for that.
- **`Analysis` reaches into `code_checks` privates** (`_module_for`,
  `_object_spec`, `_suggest_import_for_path`, `_Collector`,
  `_parse_for_analysis`).
- **Two rules for the same thing.** `glfw_utils.park()` and
  `code/libcst_conversion._park_while_frame` (reached through `sys.modules` by
  `text_index.py` and imported by `code/symbol_roster.py`) are the same
  worker-gives-way rule. Keep `park`.
- **Two classes named `Rows`**, the editor's (Rust, through `editor/rows.py`)
  and `view/common/dict_view.Rows`.
- **`window_api.poke`** asks the backend with `hasattr`. The GLFW path is a
  branch in the function and the native Wayland one a method. Give every
  backend the method.
- **The roster's thread wakes through Python** and the `Source` thread through
  the C handle. iOS has neither.
- **Release flow.** A regular wheel now holds both native extensions and is
  tagged per interpreter, for example `cp312-cp312-linux_x86_64`.
  `_gui_native` is not abi3. `tools/release.py` and CI still assume a pure
  Python wheel. macOS and Windows wheels are not built.

## iOS cannot host `@gui`

The iOS host runs plain ImGui `@glfw_window` roots. `@gui` has never run there.
The retained raster draws with OpenGL, and the device build compiles neither
native extension. The [iOS build guide](../meltygui/platforms/ios/README.md)
has the details.

## When a feature counts as separated

A feature is separated when its view can use a supplied value without
discovering global feature state or importing demo setup, edits reach the same
backing model, and multiple views have independent local state. Verify cached
interaction, cleanup, saved values, source navigation and live hotswap as
affected. Report any remaining coupling explicitly instead of marking a
directory move as full architectural compliance. Use the
[core guide](../meltygui/core/README.md) to find existing mechanisms before
adding new plumbing.
