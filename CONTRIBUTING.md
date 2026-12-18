# Contributing to MeltyGUI

Start with the [gesture and the Python call](docs/DESIGN.md#start-with-the-interfaces).
Use the [view guide](docs/GUI_VIEW_GUIDE.md) for caller behavior and
[development](docs/DEVELOPMENT.md) for builds and checks. The
[decisions](docs/GUI_REQUIREMENTS.md) cover intent where implementation
and design still differ.

## Files and ownership

Keep a new feature [beside its first caller](docs/APPS.md#designing-a-feature).
When another caller needs it, move the shared part to its owner.

| Location | Responsibility |
| --- | --- |
| `meltygui/view/common/<thing>_view.py` | Plain `@gui` functions and local presentation helpers |
| `meltygui/model/<thing>_model.py` | Data adapters, operations, stateful I/O and edits exposed through Python values |
| `meltygui/state/<thing>_state.py` | Explicit state and helpers. Initialize fields in `__init__`. |
| [Core](meltygui/core/README.md) | Shared injection, dispatch, conversion, events, caches, windowing and lifetimes |
| [Examples](examples/) | Runnable callers. Library code stays independent of demos. |

Each feature needs only the relevant files. GPU use alone does not make
a feature part of core. Avoid view classes and catch-all modules. For a
public view, run `.venv/bin/python stubs.py` after changing its signature,
docstring or location. Clients import through `meltygui.rust`.

## Locality and reuse

A view should work in a different window or app with the same supplied
value. Several dimension pickers can coordinate over a small shared set
of axes. Traversing to a particular app's root model couples all intervening
views to its schema. Judge reuse and caller boilerplate. Avoid hidden host,
focus, cache and singleton lookups. Keep model edits connected to their
underlying store. Preserve specialized types, such as a texture proxy that
owns a lazy GPU allocation.

Use existing Melty controls and draw-list primitives. Put local constants
near the drawing code. Use `Tint` on dynamic backgrounds and full
`Toggles` chains for shared settings. Keep overlay input and lifetime with
the responsible runtime owner.

## Lifetime

- Share model data deliberately and keep interaction state independent.
  Consume background results before drawing. Dispatch afterwards. A
  worker wakes the relevant [readers](docs/GUI_PROTOTYPE.md#results-from-other-threads).
  No idle polling, blanket invalidation or forced live rendering to hide a
  stale dependency.
- Keep window lifecycles active each frame. Pass `open_requested` to
  lifecycles that use it. Compare the native backends. Ordinary
  `@gui` popups take an opening event. See [windows](docs/GUI_VIEW_GUIDE.md#windows-and-popups).
- Keep GL and `ShaderRegistry` on the render thread. Release resources
  on retirement and close. Capture only on demand, wake the owner once
  and keep allocations, extra copies, GPU waits and resource retention
  out of the ordinary drawing path.
- Use mtime, generation or identity to detect stale data. Never compare
  whole files for this. Use a full executable path, `close_fds=False`,
  and omit `cwd`, `preexec_fn` and `start_new_session`. Follow existing
  `posix_spawn` patterns. Never fork the running app.

## Moving code

Use canonical imports and update callers together. [Definition relocation](meltygui/core/definition_hotswap.py)
preserves functions, classes, callbacks and injected metadata across
source edits. Preserve live values when source defaults are unchanged.
[Saved-name mappings](meltygui/core/module_map.json) translate earlier
session identifiers on load. They cover saved classes. A view's own
state is keyed by its module and name, so give a moved view `state_id=`
to keep it. Keep source navigation on the real imports and leave out
compatibility modules.

Verify two readers of one model, edits from either side, cleanup,
persistence, source navigation and hotswap as applicable. A move is
incomplete if a view still discovers its state through a mixed module.

## Known boundaries

- [FileMetaProxy](meltygui/models/file_meta.py) still owns persistence
  workers. Moving them requires cooperative shutdown across hotswap.
  Folder tints use [tint_model.py](meltygui/model/tint_model.py).
- The [editor](docs/NATIVE_EDITOR.md) shares models and background facts.
  When checking hotswap, verify all interested readers receive the update,
  including analysis and code dictionaries.
- Check the [public exports](meltygui/rust.py) before using a view from
  a legacy example. Some views, including [`draw_voxels`](docs/TENSOR_RENDERING_REQUIREMENTS.md#implementation-status),
  have not yet been ported to `@gui`.
- The [iOS host](meltygui/platforms/ios/README.md) runs plain ImGui.
- For current behavior check [the code and focused tests](docs/repo-map.md).
  Report remaining gaps and measured backend coverage explicitly.
