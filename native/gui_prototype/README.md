# Rust view host

This crate builds the CPython-specific `_gui_native` module for desktop
`@gui`. From the repository root run
`.venv/bin/python tools/build_native.py gui_prototype` with the interpreter
that runs the app. Restart after rebuilding the extension. See
[setup](../../docs/DEVELOPMENT.md#setup) and the [frame lifecycle](../../docs/GUI_PROTOTYPE.md).

| Task | Files under `src/` |
| --- | --- |
| Caller identity and native state | `identity.rs`, `lib.rs` |
| Declarations and execution | `declare.rs`, `executor.rs`, `retained.rs` |
| Bounds, layout and interactions | `geometry.rs`, `edges.rs` |
| Cached drawing and GPU cost | `shared_replay.rs`, `texture.rs`, `calibration.rs` |
| Worker notifications | `wake.rs` |

The Python [host](../../meltygui/core/rendering/retained_gui_prototype.py)
coordinates the view calls and resources. Check [edge behavior](../../docs/WINDOW_COLLISION_COLUMNS.md)
and [matching redraw workloads](../../docs/DEVELOPMENT.md#measure-the-workload)
before interpreting a component timing as an app speedup.
