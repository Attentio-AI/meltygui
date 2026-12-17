# MeltyGUI Essential

An experiment in running today's Melty apps on one view system. The original
checkout stays runnable for older apps. Installing this tree into a project
that still imports `render_func` will break that project.

## Try it

From this worktree, run `.venv/bin/python examples/gui_editor_tree.py`.
The file opens as a disposable copy. Drag SCALE in the property view, type
in the editor, undo, then edit ACCENT with the HDR picker. Move the divider
and reopen the app. The session keeps the layout.

## Size and structure

The package lost 151,612 Python lines. That is 65.2% of the starting
size. Counts cover all the `.py` files under `meltygui/`, including
comments and blank lines. They exclude stubs, assets, tests and examples
outside that package. The two Rust crates are unchanged.

Of 492 original Python files, 140 are unchanged, 103 were edited and
249 were removed. Six files hold code extracted from larger modules.

| File | Responsibility |
|---|---|
| `code/completion.py` | Background Jedi completion and signatures |
| `code/hotswap.py` | Replace module definitions in place |
| `code/locate.py` | Resolve files, modules and current editor text |
| `editor/python.py` | Python editing, syntax and completion helpers |
| `core/graphics/cuda_line_core.py` | CUDA line drawing |
| `core/graphics/cuda_march_core.py` | CUDA volume kernels |

Existing apps keep the `meltygui.rust` import surface. The extraction
introduces no new public controls.
## What belongs here

A component earns its place through a current caller, a documented capability
or a dependency of those two. The December 9 traces supplied starting points.
An import alone can overstate demand because startup used to register old
views in every app. A missed execution can also hide an optional platform,
failure case, shader or saved class.

| Work | Kept | Retired in this experiment |
|---|---|---|
| Draw and interact | `@gui`, `@os_window`, `meltygui.rust`, plain ImGui, native layout, relative styles, HDR, input, popup and tile controls | The Python `@render_func` engine, its controls, registration, mixed rendering bridge and private cache |
| Edit and persist | `Source`, editor and roster, live values, module hotswap, native sessions, `@save`, identity and migration | The old text editor, converter graph, code hosts, span recompilation and studio property editor |
| Render data | OpenGL and CUDA volume rendering, line kernels, image transport, palettes, label math | The old tensor, graph and volume controls and the standalone 3D object renderer |
| Integrate | Agent input recording and replay, capture of frame timings, host adapters and native libraries | Studio chat, accounts, terminal, the old automation server, its inspector, brightness controls and legacy screenshot UI |

The [structure map](STRUCTURE_MAP.md) gives concrete module paths. The
[development guide](DEVELOPMENT.md) covers building the native libraries.

## Compatibility boundary

- Import views from `meltygui.rust`. The old root `draw_any` and other
  discovered renderer exports are gone. One Cleanslate demo imports
  `draw_any` from the old location. Its import needs updating.
- Keep MeltyGUI Pro, the original code editor, GUI Gym's comparison host,
  and other `@render_func` clients on the original checkout. Plain ImGui and
  `@gui` modules can still be embedded. The old renderer cannot.
- Settings use an editable popup in the app window. Multiple native root
  windows remain supported. The retired renderer's child OS windows,
  navigation history and window solver are gone.
- The tensor services are building blocks. There is no native
  `draw_voxels` control yet. Use CUDA on the tensor's own device for a
  remote or strided volume. Only the resulting image should cross devices.
- The iOS build and plain ImGui host remain. The retained OpenGL host has
  no Metal port. Hub's embedded iOS chat bridge still depends on the old
  chat and completion packages. Keep it on the original installation.
- Test coverage follows the retained behaviour. Tests of retired subsystems
  stay with the original. The active suite still checks both native libraries,
  editor actions, geometry, GPU paths and persistence.

## Measured on Linux

The reference was a copy of the December 17 checkout. Both builds ran with
Python 3.12, the same ImGui binding and the same NVIDIA driver. Tests used
private state on headless Wayland desktops. The comparison covers this
workload and hardware.

| Measurement | Original | Essential |
|---|---:|---:|
| Python source files in the package | 492 | 249 |
| Python lines in the package | 232,712 | 81,100 |
| Rust lines in native/ | 15,290 | 15,290 |
| Required packages declared in pyproject.toml | 24 | 15 |
| Warm start to first frame, to-do example | 305 ms | 250 ms |
| Median CPU submission for a full redraw of 512 children and their parent | 4.88 ms | 4.39 ms |
| Median across runs of the 95th percentile redraw | 6.47 ms | 5.29 ms |
| Idle resident memory, input probe | 271 MiB | 255 MiB |
| Idle GPU memory reported by nvidia-smi, input probe | 313 MiB | 75 MiB |
| Median key dispatch to presentation | 4.39 ms | 5.35 ms |
| Median isolated pointer movement to presentation | 17.72 ms | 17.60 ms |

The startup and redraw figures are medians of six alternating warm runs per
build. The to-do app used `MELTY_BENCH=1` and the launcher start time.
`tests/benchmark_gui_redraw.py --trees 2:512 --hot --warm 25 --frames 160`
on the RTX 4090 checked body counts and pixels. Pass an output file with
`--output`. The redraw timer ends before GPU completion.

The input probe used three runs per build on 60 Hz agent outputs. Latency
varied with scheduling. The sample ranges overlap, and the streaming
pointer draw time at the 95th percentile rose from 3.71 to 6.33 ms under
load. There was no idle drawing in the probe. The existing Hyprland
geometry feed still polls. The GPU memory measurement includes the driver.

## What was exercised

- Wheels built from the source distribution loaded both native libraries
  under CPython 3.11, 3.12 and 3.13 on Linux. Each clean environment
  opened the to-do app and the editor outside the checkout.
- All 22 retained example launches passed twice with an additional probe
  for errors shown inside views. Tile splitting, editor changes in both
  directions, undo, HDR picking, style changes, file navigation and settings
  survived the cut.
- Of 66 additional external launches, two Cleanslate scripts need an import
  change. The layout demo can drop its unused root `draw_any` import. The
  font experiment can preload `meltygui.code.hotswap` in place of
  `meltygui.code.libcst_conversion`. Both were run on private, corrected
  copies. Three style examples reported errors in both builds.
- A synthetic session passed two relaunches with edits between them.
  Saved native states and window geometry were also checked on copies of
  earlier sessions. Legacy DrawState entries are pruned.
- Plain and shaded versions of a synthetic volume rendered at 320 by 240 gave identical images
  before and after the cut per backend. CUDA ran on two RTX 4090s and
  an H100 NVL. The CUDA images reached the display GPU without moving
  the underlying volumes. The two renderers still differ from one another
  in shading and sampling. Full-size 80 GB datasets and host-staged image
  transport were outside the comparison.
