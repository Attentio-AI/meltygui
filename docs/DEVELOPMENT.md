# Development

The desktop framework uses `@gui` and `@os_window`. Start from the
checkout for this version. The [project metadata](../pyproject.toml)
defines dependencies and the [build hook](../hatch_build.py) controls
both native extensions.

## Setup

For sibling worktrees, use the main checkout as a seed. Run the first
command in a new tree or prepare a batch from one checkout.

```sh
tools/setup
tools/setup --seed ../meltygui ../experiment-a ../experiment-b
.venv/bin/python examples/gui_editor_tree.py
```

Each tree gets a private `.venv` from `uv.lock`, the seed's Python and
the existing editable binding in `../meltygui-imgui`. Matching Rust
extensions are copied into each tree. Rerun after native edits to
build changed crates locally. A batch builds each distinct crate once.
Optional packages like Torch stay local. Full pytest collection needs
[Torch](#optional-tensor-support) for `tests/test_cuda_direct_lines.py`.
The CUDA palette test in `tests/test_lut_model.py` also imports it.
Use a trusted working seed with up-to-date builds. To bootstrap one
from scratch, follow the steps below.

Use CPython 3.11–3.13 and Cargo on `PATH` or in `~/.cargo/bin`.
The Linux desktop setup uses OpenGL 4.3. On Apple Silicon use Xcode
Command Line Tools for native builds and an OpenGL 4.1 core context.
For the local editable workflow, keep the matching `meltygui-imgui` and
`melty-meta` checkouts beside `meltygui` as specified by `tool.uv.sources`.

```sh
uv venv --python 3.12
uv pip install --python .venv/bin/python -e . --group dev
.venv/bin/python tools/build_gui_prototype.py
.venv/bin/python examples/gui_editor_tree.py
```

Editable install builds [Source](../native/source/README.md) against
the stable ABI. Rebuild with `.venv/bin/python tools/build_source.py`
after Rust changes. The [view host](../native/gui_prototype/README.md)
builds separately for the exact interpreter running the app. Restart
a consuming process after rebuilding a native library.

### The imgui binding

Use `from meltygui import imgui`. Some examples import `os_window` or
`gui` from MeltyGUI before `import imgui`. That order [routes the import](../meltygui/core/rendering/gui_imgui_import.py)
to the same binding. Loading upstream ImGui first is rejected because
the native contexts are incompatible. For existing environments inspect
[link_imgui.py](../tools/link_imgui.py) before sharing the local extension.
After changing a header or `core.pyx` build the binding in its own
checkout with the matching Python. For example on 3.12:

```sh
cd ../meltygui-imgui
uv run --no-project --python 3.12 --with Cython==0.29.37 --with setuptools python setup.py build_ext --inplace
```

### Optional tensor support

```sh
uv pip install --python .venv/bin/python -e '.[tensor]' --group dev
```

Choose Torch for the project. The optional Linux CUDA path needs the
NVIDIA driver, toolkit, `nvcc` and a compatible host compiler. A prebuilt
binding still compiles kernels at runtime. See [native dependencies](SUPPORT_WHEELS.md)
and the [no-copy rendering contract](TENSOR_RENDERING_REQUIREMENTS.md).
`tools/torch_matrix.py --list` lists isolated wheel checks. Each Torch
environment can use several GB.

## Run and check

Start with [the closest test](repo-map.md). For example, check value and
identity behavior directly.

```sh
tests/run -q tests/test_gui_value.py tests/test_gui_identity.py
tests/run -q                       # full pytest suite
MELTY_TEST_WORKERS=1 tests/run -q tests/test_source.py
```

`tests/run` passes arguments to pytest from the checkout root. The two
whole-tree Source checks share two spawned workers by default. Set
`MELTY_TEST_WORKERS=1` to stay in the pytest process when running many trees.

After changing a public view, run `.venv/bin/python stubs.py` and
`.venv/bin/pytest -q tests/test_stubs.py`. For graphics checks
use a reserved desktop with isolated XDG state, cache, data, config
and private source copies. Keep source-backed edits and app pickles
beside the private scripts. Use the project's interpreter without path
overrides. Run these from the root in that environment:

```sh
MELTY_README_SMOKE=1 .venv/bin/pytest -q tests/test_readme_examples.py
MELTY_BENCH=1 .venv/bin/python examples/gui_editor_tree.py
.venv/bin/pytest -q tests/test_tabs_view.py tests/test_gui_edit_delivery.py
```

`MELTY_BENCH=1` exits after the first frame. Also use the real app.
Push a control past a limit, reverse and try a second edit. Test empty
and previously saved values, independent instances and restored geometry.
Try the affected native backends. On Cocoa, drag the actual border to
exercise the modal resize path. Check body counts while idle and during
resize. Enable `Toggles.developer_mode = True` for the red double-render
marker. See [input replay](INPUT_RECORDING.md).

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

**Dated baseline.** In the 17 December 2026 Essential comparison on
Linux, CPython 3.12 and an RTX 4090, the median full redraw of 512
children plus their parent went from 4.88 to 4.39 ms CPU submission.
Warm start for the to-do app went from 305 to 250 ms. Six alternating
runs per build. These measurements cover that workload only.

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
