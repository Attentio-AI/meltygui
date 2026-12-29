# Development

The desktop framework uses `@gui` and `@os_window`. Start from the
checkout for this version. The [project metadata](../pyproject.toml)
defines dependencies and the [build hook](../hatch_build.py) controls
both native extensions.

## Setup

Use CPython 3.11–3.13 and Cargo on `PATH` or in `~/.cargo/bin`.
The Linux desktop setup uses OpenGL 4.3. On Apple Silicon use Xcode
Command Line Tools for native builds and an OpenGL 4.1 core context.
For the local editable workflow, keep the matching `meltygui-imgui` and
`melty-meta` checkouts beside `meltygui` as specified by `tool.uv.sources`.

```sh
tools/setup
.venv/bin/python examples/gui_editor_tree.py
tests/run -q tests/test_gui_value.py
```

For several sibling worktrees, run `tools/setup ../experiment-a ../experiment-b`.
Each target needs uv and the [binding built](#the-imgui-binding) for its
Python version (3.12 by default) on Linux or macOS. Each gets its
own editable `.venv` from `uv.lock`, including pytest and the dev group.
Setup keeps extra packages and the existing interpreter on reruns. It
links the sibling binding without compiling it. Build the binding once
per Python version. Use `uv lock` first if you changed requirements.

Rerun `tools/setup` after Rust changes and restart any consuming process.
The first setup builds [Source](../native/source/README.md) and the
[view host](../native/gui_prototype/README.md) with two Cargo jobs.
Others copy matching binaries under a lock from
`$XDG_CACHE_HOME/meltygui/native` (default `~/.cache/meltygui/native`).
Each crate uses its own source, build script, lockfile, compiler and
Python version as cache inputs. For a manual build or custom Cargo
configuration, run `.venv/bin/python tools/build_native.py` to build both.
Select just `source` or `gui_prototype` to rebuild one extension. Place
Cargo flags after the target, such as `source --offline`.

### The imgui binding

Use `from meltygui import imgui`. Importing MeltyGUI before a bare
`import imgui` also [routes the import](../meltygui/core/rendering/gui_imgui_import.py)
to the same binding. Loading upstream ImGui first is rejected because
the native contexts are incompatible. For existing environments inspect
[link_imgui.py](../tools/link_imgui.py) before sharing the local extension.
After changing a header or `core.pyx` build the binding in its own
checkout with the matching Python. For example on 3.12:

```sh
cd ../meltygui-imgui
uv run --no-project --python 3.12 --with Cython==0.29.37 --with setuptools python setup.py egg_info build_ext --inplace
```

### Optional tensor support

```sh
uv pip install --python .venv/bin/python -e '.[tensor]' --group dev
```

Choose Torch for the project. The optional Linux CUDA path needs the
NVIDIA driver, toolkit, `nvcc` and a compatible host compiler. A prebuilt
binding still compiles kernels at runtime. See [native dependencies](SUPPORT_WHEELS.md)
and the [no-copy rendering contract](TENSOR_RENDERING_REQUIREMENTS.md).
`tests/torch_matrix.py --list` lists isolated wheel checks. Each Torch
environment can use several GB.

## Developer tools

Start with the [standalone examples](../README.md#examples) for app code.
For the development tools, run `.venv/bin/python tools/style_studio.py`
or substitute a script below.

| Task | Tool |
| --- | --- |
| Compare looks | [Style Studio](../tools/style_studio.py) edits the selected presets in its own file. |
| Inspect a widget | [Widget playground](../tools/widget_playground.py) compares size, style and return values and opens the implementation. |
| Inspect glass and highlights | [Glass](../tools/glass.py) shows two overlapping lenses with an optional HDR loupe. |
| Try editor features | [Editor](../tools/editor/gui_editor.py) runs a scratch copy. [Linked scrolling](../tools/editor/linked_scroll.py) compares revisions. |
| Follow an edit | [Live callers](../tools/inspection/live_callers.py) records the stack. [Source bindings](../tools/inspection/source_bindings.py) compares optimizers. |

For layout work try the [collision lab](../tools/layout/gui_collision_lab.py),
[layout probe](EXPERIMENT_IDEAS.md) and [retained rendering counters](../tools/rust_example.py).
For timing use the [Rust benchmark report](../tools/run_rust_benchmarks.py)
or [Wayland frame pacing](GUI_PROTOTYPE.md#frame-pacing). The
[portable counter](../tools/portable_counter/) exercises the iOS app host.

## Run and check

Start with [the closest test](repo-map.md). `tests/run` forwards all
arguments to the checkout's `python -m pytest`. With no arguments it
runs the full suite. The whole-tree Source checks share two spawned
workers by default. Set `MELTY_TEST_WORKERS=1` for a busy machine.
`tests/run` defaults `OPENBLAS_NUM_THREADS` to one per process.
Install [tensor support](#optional-tensor-support) for tests that import Torch.

```sh
tests/run -q tests/test_gui_value.py tests/test_gui_identity.py
```

After changing a public view, run `.venv/bin/python stubs.py` and
`tests/run -q tests/test_stubs.py`. For graphics checks
use a reserved desktop with isolated XDG state, cache, data, config
and private source copies. Keep source-backed edits and app pickles
beside the private scripts. Use the project's interpreter without path
overrides. Run these from the root in that environment:

```sh
MELTY_README_SMOKE=1 tests/run -q tests/test_readme_examples.py
MELTY_BENCH=1 .venv/bin/python examples/gui_editor_tree.py
tests/run -q tests/test_tabs_view.py tests/test_gui_edit_delivery.py
```

`MELTY_BENCH=1` exits after one frame. On desktop, cross a limit and
reverse, then edit again. Check empty and saved data, independent
instances, restored geometry and idle and resize body counts. Try each
affected backend. On Cocoa, drag the actual border for modal resize.
See [input replay](INPUT_RECORDING.md).

### Trace a press

In a test using [Host](../tests/editor_host.py), find the control by
stable key. For a collection, use `node = h.field("draw_float", "gain")`.
Choose a point inside the painted field.

```python
x, y = h.cache.position(node)
px, py = h.cache.origin
point = (px + x + 8, py + y + 8)
route = h.cache.imgui_input
print(route.hit(point))
h.frame(point, True)
print(route.grab)
h.frame(point, False)
h.frame()
```

Wrong hit? Check clipping and placement. Right hit, wrong grab? Check
[subscriptions and reach](GUI_VIEW_GUIDE.md#input-and-scrolling). Count
body runs. Reusing an unchanged drawing is a cache hit. A changed input
with a stale reader suggests a missed [wake](GUI_PROTOTYPE.md#results-from-other-threads).
Check the owner’s value after the last frame.

Host tests cover routing. Desktop interaction covers the compositor.
Use [device timings](#measure-the-workload) for performance.

## Measure the workload

Run timing comparisons serially on a quiet device with the same display,
driver, calibration and bindings. Report the machine, backend, workload,
median and tail cost. For framework changes include the 512-child case
before and after. Target under 8 ms. Include input latency when changing
frame timing.

```sh
.venv/bin/python tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --warm 25 --frames 160 --output /tmp/redraw.json
.venv/bin/python tests/benchmark_gui_overhead.py --json-out /tmp/gui-cpu.json
.venv/bin/python tests/benchmark_editor.py --folded --lines 1000,10000,100000
.venv/bin/python tests/benchmark_editor_session.py --lines 1000,10000,100000
```

The [redraw benchmark](../tests/benchmark_gui_redraw.py) verifies body
counts, checksums and pixels. `5:4` has 341 views. `2:512` has one
parent and 512 children. Separate mount, full redraw, parent-only and
unchanged frames. Run `--tables` separately. CPU submission ends before
GPU completion. [Profile](../tests/profile_gui_overhead.py) one cost at
a time and check the same output. For the editor compare frame cost
against file size, then check contention with background models enabled.

For the expanded comparison, run the same hosted trees with the
[additional workloads](../tests/gui_redraw_workloads.py) on a reserved desktop.

```sh
.venv/bin/python tests/benchmark_gui_redraw.py --extended --hot --warm 25 --frames 160 --output /tmp/redraw-extended.json
```

The `2:512` tree interleaves full redraws with stable objects, reused integers
and fresh equal integers. Each executes 513 bodies and matches the raw pixels.
The JSON keeps tree timings in `results`. The `extended` section reports
mean, median and p95 in milliseconds and individual samples in microseconds.

| Workload | What the timer includes |
| --- | --- |
| CPU tree | Parent-only redraw with 512 or 2,048 children, plus full redraw with 512. No graphics calls. |
| List | Parent invalidation and flush of 512 or 10,000 integer rows in a 600 by 400 viewport. The large list also runs with reused integers. |
| Cached scroll | Alternate offsets 0 and 200 across 100, 1,000 and 10,000 rows with no body runs. A separate pass profiles all dirty-node checks per scroll. |
| Graph commit | Commit 10,000 children unchanged, reversed or with one removed. Declaration and restoration are outside the timer. |
| Shared replay | Submit 65,536 vertices to a 512 by 512 OpenGL target as 512 packets of 128 vertices or 8 of 8,192. |

The 10,000-row cases cap warmups at 6 and recorded samples at 40. Explicit
GPU waits and pixel checks stay outside the timers. Compare each row with
the same workload and sample count on the other build.

**Dated baseline.** In the 17 December 2026 Essential comparison on
Linux, CPython 3.12 and an RTX 4090, the median full redraw of 512
children plus their parent went from 4.88 to 4.39 ms CPU submission.
Warm start for the to-do app went from 305 to 250 ms. Six alternating
runs per build. These measurements cover that workload only.

### Right-drag tile resizing

Run the [tile benchmark](../tests/benchmark_gui_tiles.py) on a reserved
desktop. By default each tile has eight retained views drawing four small bar charts.
The 8 by 8 grid has 512 views under `draw_tiles`. The 16 by 16 grid has 2,048.

```sh
.venv/bin/python tests/benchmark_gui_tiles.py --steps 24 --output /tmp/tiles.json
```

Use `--cases local continued` to run a subset. A step is a moving frame.
Each drag reverses under the same right press. Each leg uses up to
`--steps` whole-pixel moves. The benchmark checks collision minima,
outer edges, exact geometry on return, saved split sizes on a moving
release, duplicate runs and idle frames. The charts also check exact pixels.

| Cases | What changes |
| --- | --- |
| `four`, `sixteen` | Resize diagonally in a 2 by 2 or 4 by 4 grid with room to see the task list. |
| `local`, `continued` | Same short drag after pushing the window and returning. Only `local` holds still first so the last size edit can settle. |
| `left`, `right`, `top`, `bottom` | Compress four neighbours to their minima and push the corresponding window edge. |
| `rows` | Repeat `bottom` with rows as the outer split, so a whole row resizes. |
| `diagonal`, `nested` | Same top-left drag in the same grid with two split levels or six. |
| `walls` | Push to the right and bottom display limits, then continue until the left and top also reach the display limits. |
| `dense`, `jumps` | Push right and down through eight neighbours. Compare smooth travel with jumping to the extreme and back every two frames. |

The benchmark injects right-button samples through ImGui in a hidden GLFW
window and renders with OpenGL. It models the window responding immediately
and excludes compositor latency and buffer swaps. CPU time ends at submission.
Finished time includes waiting for that frame's GPU work. The `runs` column
shows the median and maximum number of view bodies executed per moving
frame. The `tree` column counts frames that ran `draw_tiles` itself. The JSON
includes each sample, the number of resized tiles, the phase of the drag
and separate mount, idle and release timings.

#### Wrapped Entry Points

Add `--entry-points` to put an independent [wrapped app](../tests/gui_tiles_entry_points.py)
in every tile. It defaults to `~/Desktop/entry-points/main.py`. Pass another
checkout's `main.py` after the flag to use it instead. For a quick comparison,
run both commands with the same cases and step count.

```sh
.venv/bin/python tests/benchmark_gui_tiles.py --cases four local nested jumps --output /tmp/charts.json
.venv/bin/python tests/benchmark_gui_tiles.py --entry-points --cases four local nested jumps --output /tmp/apps.json
```

The benchmark stages the app in a temporary directory and runs its own
`draw()` through `gui_module` inside a styled `@gui` tile. It replaces startup
and the event loop with a fixed Tasks list of seven projects, three tasks
each and one project expanded. It starts no scanners or live feeds. The
app uses half scale so tabs fit through a minimum-width collision. Each
tile has two views, the wrapper and the app. `dense` and `jumps` host 256
apps for 512 views under `draw_tiles`.

The runner checks that every app loaded and drew, and that its viewport
returns to the starting size. Hover and scrollbar fades can change the
pixels. Compare `app_draws` with `resized_tiles` in each sample. The console
reports the median number of app draws per moving frame.

### Style Studio

The [Studio benchmark](../tests/benchmark_style_studio.py) draws both columns
of [Style Studio](../tools/style_studio.py) with the patterned background
on. It uses a temporary copy of the tool and its lockfile so the inspector
can edit live Python values without touching saved presets or sessions.

```sh
.venv/bin/python tests/benchmark_style_studio.py --output /tmp/studio.json
.venv/bin/python tests/benchmark_style_studio.py --size 800 600 --cases data cards form edit --output /tmp/compact.json
.venv/bin/python tests/benchmark_style_studio.py --size 2560 5120 --cases tree-plain tree --output /tmp/tall.json
```

The default 807 by 1863 viewport matches a tall Studio window. The last
command stresses a larger tree viewport. Run on a reserved desktop with
hidden GLFW, or add `--egl-device 0` for an offscreen EGL device.

The divider moves right and back in one drag, 32 steps each way by default
(`--steps`). Compare `tree-plain` and `tree` for the same expanded dependency
tree under Plain and Glass. The `edit` case drags the offset in the Glass
background function's locals one notch per frame while the tree is visible.
The runner checks the preview pixels during warmup, travel, reversal and
return to idle. It rejects duplicate body runs.

With `~/Desktop/entry-points/main.py` available, the suite also compares
`entry-points` (Plain) and `entry-glass` (Glass). Set `--entry-points PATH`
for a different checkout. Both use the tile benchmark's offline Tasks driver
at full scale with 47 projects, one expanded. The guest must redraw once
per move. Neither case starts desktop services.

CPU time ends at submission. Finished time includes GPU completion.
The console and JSON count finished frames over 8.33 ms and 12.5 ms and
those costing the equivalent of 70 to under 80 FPS. These exclude display
pacing and buffer swaps. Compare identical sizes and cases. The JSON keeps
individual times, view counts, body runs and drag positions.

## Comparing relative styles

Run the full suite when changing the implementation it was written for.
For a comparison, use the **same test files** with each build's interpreter
and matching binding. With the checkouts side by side, run these commands
from each framework root on a reserved desktop.

```sh
suite=../meltygui/tests
binding=../meltygui-imgui/tests
.venv/bin/python -m pytest -q -m 'not style_internal' \
    "$suite"/test_{relative_style,style_inside,style_calls,style_table,style_effect,style_faults,layout_styles,effect}.py
.venv/bin/python -m pytest -q -m 'not style_internal' \
    "$binding"/test_{relative_style,style_cascade,style_margin,style_font,capture_hover,layout}.py
```

Use `@pytest.mark.style_internal` on checks that require a particular
representation, such as entries in a solver recording. Plain pytest runs
them. `-m style_internal` selects them alone. Report deselections separately.
Keep observable consequences in ordinary tests. For example, click where
overlapping rows are painted and check which row handled the press, even
when the renderer has no recording to inspect.

For layout work, compare identical callers across ordinary and hosted
views. See [experiments](EXPERIMENT_IDEAS.md) for the four layout
examples and the [gauntlet](../tests/gauntlet/gauntlet.py) for independent
ImGui screens. The kit consumes [API](../tests/gauntlet/API.md),
[brief](../tests/gauntlet/BRIEF.md) and [port rules](../tests/gauntlet/PORT.md).

## Packaging and release

Run `.venv/bin/python -m build`. A regular wheel includes both extensions
and must match Python and platform. Test the [installed wheel](SUPPORT_WHEELS.md#local-release-candidate-install)
outside the checkout. Check platform tags before distribution. A local
`linux_x86_64` tag alone does not establish manylinux compatibility.
See [publishing](PUBLISHING.md) for release checks.
