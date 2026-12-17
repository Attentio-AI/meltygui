# Development

Start with [Contributing](../CONTRIBUTING.md) for the framework design, feature
boundaries and render-function contract. This page covers the environment and
verification workflow. [Architecture gaps](ARCHITECTURE_DEBT.md) records the
remaining migration work and deliberate deferrals.

The opt-in Rust `@gui` work is documented in the
[prototype overview and usage guide](GUI_PROTOTYPE.md), with
[scrolling design and measurements](GUI_SCROLL_PROTOTYPE.md). The editor being
built on it, and the Rust `Source` model behind it, are in
[Native editor](NATIVE_EDITOR.md): what works, what is not ported from
`draw_text`, measurements and platform status.

## Setup

Linux x86-64 uses CPython 3.11, 3.12 or 3.13 and OpenGL 4.3. macOS on Apple
Silicon is tested with CPython 3.12 and Apple's OpenGL 4.1 core context,
including Retina font atlases and cached tiles. CUDA rendering requires an
NVIDIA system and is unavailable on macOS.

MeltyGUI itself is not on PyPI yet, so install it from a checkout. Native
support packages come from PyPI; `meltygui-imgui` builds from source on macOS
when no matching wheel is available, using Xcode Command Line Tools:

```sh
uv venv --python 3.12
uv pip install --python .venv/bin/python -e . --group dev
```

The install also compiles the Rust `Source` extension the native editor
reads its text through (`native/source`); it needs cargo, on `PATH` or in
`~/.cargo/bin`. The library lands as `meltygui/model/_source_native.abi3.so`
(`.pyd` on Windows): it uses Python's stable ABI, so one build serves every
CPython from 3.11 on. After changing the Rust code, build in place and restart
running apps, which keep the library they loaded:

```sh
.venv/bin/python tools/build_source.py            # --offline when the crates are cached
.venv/bin/python tools/build_gui_prototype.py     # the `@gui` host; not built by the install
```

The native editor needs both: the host crate holds the wake queue the `Source`
thread calls. See [Native editor](NATIVE_EDITOR.md) and the
[crate's README](../native/source/README.md).

On macOS, install `uv` with `brew install uv` if needed. Install Xcode Command
Line Tools with `xcode-select --install` if they are not already available.
The first native ImGui build can take a few minutes. No local `dist/release`
directory is required.

To use MeltyGUI from another project, add the checkout as a path dependency:

```sh
uv add "meltygui[tensor] @ /path/to/meltygui"
```

`meltygui-imgui` supplies a namespaced binding; it does not replace upstream
`imgui`. Low-level app code uses `from meltygui import imgui`.
The opt-in Rust prototype additionally allows `from meltygui import os_window`
followed by `import imgui`: importing either prototype decorator installs an
import bridge to the same namespaced binding. Importing upstream `imgui` first
is rejected when opting into the prototype, since its native contexts are
incompatible. This does not replace either installed distribution.

### The imgui binding

`meltygui-imgui` is developed with MeltyGUI and is not frozen: on a development machine it is run
from its checkout, not from a release. `pyproject.toml` says so (`[tool.uv.sources]`): a project
that installs MeltyGUI from disk with uv gets `../meltygui-imgui` (and `../melty-meta`) from disk
too, as editable installs. Every environment then loads the one extension built in that folder.

```sh
.venv/bin/python tools/link_imgui.py                 # link the environments that exist already
```

After a change to the binding (`core.pyx`, a header), build it once in its folder; no version
bump, release or reinstall, and every project has it at its next launch:

```sh
cd ../meltygui-imgui
uv run --no-project --python 3.12 --with Cython==0.29.37 --with setuptools python setup.py build_ext --inplace
```

A release to PyPI is for the published wheels only (`../meltygui-imgui/MELTYGUI.md`); a wheel of
MeltyGUI resolves the binding from there, by the version range in `dependencies`.

### Tensor dependencies

```sh
uv pip install --python .venv/bin/python -e '.[tensor]' --group dev
```

The extra declares Torch and the namespaced, GL-enabled PyCUDA build. It does
not pin a Torch CUDA backend: select the one for your project, for example
`torch==2.5.1+cu121` with `--extra-index-url https://download.pytorch.org/whl/cu121`.
Torch older than 2.3 also needs `numpy<2`. CUDA rendering needs an NVIDIA driver
and a CUDA toolkit with nvcc and a compatible host compiler, because kernels
compile at runtime; the PyCUDA wheel's own CUDA 12.1 build does not have to
match the toolkit or Torch's CUDA version. A Torch environment is several GB;
the GL/CPU path without the extra is about 260 MB.

### When no wheel matches

On another platform or Python, pip and uv silently fall back to compiling the
support packages, and only show the build output when it fails.
[Native support wheels](SUPPORT_WHEELS.md#when-no-wheel-matches) describes what
to expect. Use unpublished support wheels with `--find-links <folder>`.

### PyTorch compatibility matrix

`tools/torch_matrix.py` installs a noneditable MeltyGUI wheel next to a range of
Torch releases (one fresh venv each, outside the checkout) and runs the CUDA and
tensor tests against it. It downloads several GB per Torch build:

```sh
python3 tools/torch_matrix.py --list
python3 tools/torch_matrix.py --only py312-torch2.5
python3 tools/torch_matrix.py --window-smoke   # also opens the README example: agent desktop only
```

## Run and check

Run apps with the environment's Python. The native Wayland and GLFW backends
share the same render functions.

macOS native resizing redraws through GLFW's window-refresh callback while
Cocoa holds the event loop. The app only permits those frames during its OS
event dispatch, restores the interrupted window's graphics contexts, and
defers recursive refreshes and native window creation/destruction to the loop.
When checking this path, drag the actual window border: programmatic size
changes alone do not exercise Cocoa's live-resize loop.

```sh
.venv/bin/pytest
.venv/bin/python examples/tensor_live.py
.venv/bin/python examples/voxel_playground.py
```

Use `MELTY_BENCH=1` for a first-frame smoke run; it prints the start-up
phase table (also appended to `~/.cache/<app_id>/startup.log` on every launch)
and exits after the first frame:

```sh
MELTY_BENCH=1 .venv/bin/python examples/tensor_live.py
```

### Comparing relative styles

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

### Checking layout derivatives

Use the [development binding](#the-imgui-binding). From the MeltyGUI
root, the four examples create their own ImGui contexts and print results.
The [AD walkthrough](GUI_LAYOUT_AD.md) gives the arithmetic behind them.

```sh
.venv/bin/python examples/layout_derivatives.py
.venv/bin/python examples/layout_basis.py
.venv/bin/python examples/layout_calls.py
.venv/bin/python examples/layout_inverse.py
```

| Example | Check |
| --- | --- |
| Derivatives | Half-open shared height gives 0.5, 1, 0.5. At 0.005 opening the allocation remains clamped. |
| Basis | The wrapping group's observed rank grows from one to two. The hidden label needs another submission beyond width 112. |
| Calls | An 8-unit offset on B moves the panel by 5 px and B's height by 10 px. A stays the same size. |
| Inverse | At 1.25 zoom a 15 px gap needs 12 units and 10 px of height needs 8. |

Run the binding tests separately from the MeltyGUI tests so each uses
its own fixtures. The inspector, retained and hosted tests need a graphics
context. Run those on a reserved desktop with an isolated session or a
configured offscreen host.

```sh
.venv/bin/pytest -q ../meltygui-imgui/tests/test_layout.py
.venv/bin/pytest -q tests/test_layout_source.py tests/test_layout_basis.py tests/test_layout_inverse.py
.venv/bin/pytest -q tests/test_layout_derivatives.py tests/test_layout_relations.py tests/test_layout_axes.py tests/test_layout_styles.py tests/test_layout_inspector.py
.venv/bin/python ../meltygui-imgui/tests/benchmark_layout.py
```

For the [first four discrepancies](GUI_STYLING_EXPERIMENTS.md#1-can-we-trust-the-measurement),
extract `Relative-layout-AD-2026-12-15.zip` from Hub → Files. Its
`recorder.txt`, `finder.txt` and `solver.txt` are reference outputs from
the three offline modes below. `widths.py` uses the gauntlet's internal
test helpers. Run it from this checkout with the archive contents in
`$review` to compare both signs with `widths.csv`.

```sh
review="$(mktemp -d)"
unzip -q "$HOME/Desktop/thermostat/files/Relative-layout-AD-2026-12-15.zip" -d "$review"
.venv/bin/python -B - < "$review/widths.py"
```

The recorder readout compares a +1 direction with a real one-pixel step
at 0.02 px tolerance. The supplemental probe also checks −1 and reports
finite replay for each disagreement. Match record kind, scope and actual
geometry. A direction across a clamp can legitimately differ from a finite
step. Report unknown coverage even when there are no wrong predictions.

### The ImGui layout gauntlet

`tests/gauntlet/screens/` holds 192 plain Dear ImGui screens (dialogs, invoices, help and
manual pages, API references, a plot, a flow chart, a chat list, and from 101 on a calendar,
a photo grid, an inbox, a chat, a dashboard and the like), each written by a separate
author with no knowledge of Melty's layout analysis, the first 100 from a measured real layout. Use them
to try layout work against code nobody shaped for it. A screen is `TITLE`, `SIZE`, a
`STATE` of plain values and `draw()`; its `.json` is the layout it reproduces and names
how it was built: widgets, tables, panes, flow, painted, panels drawn before or measured
after their content, tabs and trees, columns, a scrolling list that draws only its visible
rows, a layout that reflows with its width, sections clipped part way open, spacing through
style values, alignment by measuring, or panes with a draggable splitter.
`tests/gauntlet/gauntlet.py` runs them headless (`Host`, `variants`, `layout`), and
`tests/test_gauntlet.py` checks each one draws and follows its `STATE`.

Screens 101 to 140 are about layouts that change abruptly: text that wraps, type size that
drives the layout, things fitted to the room with a "+N more", tiled grids placed by index,
structure that switches at breakpoints, rows chosen by the data, content that overflows and
scrolls, sizes with limits and steps, open pop ups, and sizes measured on one frame for the
next. Fourteen rework an earlier screen (`base` in the `.json`), the rest are new subjects
(`subject`). Each names its `BREAKS`, the `STATE` numbers along which it jumps, and its
`.json` records in `breaks` where a sweep from 0.6 to 1.4 times the starting value found the
layout moving unlike its usual step (`check.py` `abrupt`, to the nearest sweep step).

Screens 141 to 170 use typefaces, pictures and the less used parts of ImGui: several faces on
one baseline (serif, sans, mono, an icon font, Cyrillic), pictures through `image` and
`image_button` and painted with `add_image` and `add_image_rounded`, charts and maps drawn
with curves, arcs and gradients, tables that scroll both ways with frozen rows and columns,
menu bars with an open menu, vertical sliders, vector drags, colour editors and plots, deep
trees drawn from data, and looks made through style values alone. A screen declares what it
wants as `FONTS` and `IMAGES`; `gauntlet.Host` loads the faces (`FACES`: the fonts Melty
ships, then DejaVu where installed) and hands out texture ids, filling the screen's `FONT`
and `IMAGE`. A screen must also draw where neither is loaded, as when it is hosted.

Screens 171 to 192 are real applications: the interface of a published program, moved here
with its code kept as its authors wrote it (`family` `real`, `technique` `ported`). Fourteen
are Python programs against pyimgui whose lines run unchanged (aitviewer, the DTCC and Orzo
viewers, the Cue engine's editor, an SDF model editor, RAMP-UA, PyPlasmaFractal, codememo,
pyimgui's own demo window and others); eight are translated call for call from C++ or
imgui_bundle (Tracy's messages window, Hazel's editor panels, the imgui_club memory editor,
the chips Z80 debugger, SPlisHSPlasH, a CHIP-8 debugger, a face tracker panel, ImGui's
documents example). Each file has three marked parts: stand-ins (fixed sample data for what
the program gets from outside), original (its interface code), and bridge (`draw()` copies
`STATE` into the program's own objects, runs one frame, copies back). They keep their own
top level windows, menu bars and pop ups. The `.json` holds `origin` (repository, commit,
files, licence, what was changed) and `kept`: the share of the interface's ImGui lines that
are the original's word for word, or for a translation the share of its ImGui calls that
follow the original's order. The program's licence text is beside it as `NAME.LICENSE.txt`;
only permissive licences are taken (`check.py` `PERMISSIVE`). `tests/gauntlet/PORT.md` is
what a porter is told, `kit.py new port DEST` makes the folder, and `check.py` reads a port
for imports and calls it must not hold before it runs it.

A `STATE` entry listed under `sticky` in a `.json` leaves a mark: changed and put back, the
screen draws another way than it started (a scroll bar that keeps itself alive, a pop up
left open). The readouts start a fresh context after such a change.

```sh
.venv/bin/python tests/gauntlet/gauntlet.py look            # pictures in /tmp/gauntlet
.venv/bin/pytest tests/test_gauntlet.py
.venv/bin/python tests/gauntlet/readout.py recorder         # the layout recorder against real changes
.venv/bin/python tests/gauntlet/readout.py finder           # the seed finder against real changes
.venv/bin/python tests/gauntlet/readout.py solver           # the inverse solver: placements drawn for real
.venv/bin/python tests/gauntlet/readout.py unknowns         # what the tape cannot tell, by ImGui construct
.venv/bin/python tests/gauntlet/readout.py hosted           # each screen embedded under a relative margin
```

See the [192-screen audit](GUI_STYLING_EVIDENCE.md#the-192-screen-audit)
and [earlier 170-screen baseline](GUI_STYLING_REVIEW.md#coverage-and-correctness).
The [reproduction notes](#reproducing-the-styling-studies) distinguish
the host and style conditions used in each.
Report the screen count, controls and readout failures alongside the totals.
Every mode measures each screen apart from the others (a child process, for `hosted` a
worker that is started again) because an exception during tracing can leave an ImGui
stack open.

- `recorder` perturbs one submitted size by a pixel and compares predicted
  movement with real movement. Check `wrong` first. Track `moved unknown` as
  a fraction of `moved` separately from the percentage across all coordinates.
  `unknowns` groups losses by widget use and can have a different denominator.
- `finder` varies reachable inputs. A change in the sequence of submitted items
  is counted separately. Check whether any claimed values fall after the
  divergence before treating a known prefix as an error.
- `solver` asks for size and spacing changes on sampled fills and text.
  Count screens with requests separately from clean traces and screens with
  adjustable measurements. Only returned placements get drawn and checked.
  The control should have placements that agree with their prediction.
- `hosted` needs a graphics session. It compares vertex buffers and checks
  state and settling. A change can come from native margins. Check the
  measured placement count separately, then verify pixels, clips and input.
  The control should use measured placement. This mode compares a bare
  host with and without one list margin, `[0, (0, 4, 0, 6)]`. It checks
  the last two buffers of six submissions. “Never settles” counts only
  a stable plain run followed by an unstable styled run. If both cycle,
  the counter stays zero. Its placement flag covers the final submission
  on the [hosted path](GUI_PROTOTYPE.md#relative-layout).

**Hosting caveat.** `counted_children()` in [readout.py](../tests/gauntlet/readout.py)
routes child context manager exits through the host. This avoids a second
close by `gui_module` and can mask failures in ordinary hosting. To compare
with ordinary hosting, run the following in a separate process on a reserved
desktop with an isolated home and temporary directory. The override affects
only the test harness in that process.

```sh
(cd tests/gauntlet && ../../.venv/bin/python -c '
import contextlib, readout
readout.counted_children = contextlib.nullcontext
readout.main("hosted", [])
')
```

The 15 December offline run found two incorrect width responses on
each of these four screens. The earlier 170-screen run included only
the first three. Screen 163 also had two wrong input replays.

```sh
.venv/bin/python tests/gauntlet/readout.py recorder 162_mixer_controls 163_inspector_controls 164_colour_grading_controls 191_chips_z80_debugger_ported
.venv/bin/python tests/gauntlet/readout.py finder 163_inspector_controls
```

For geometry-only grouping, extract `visual-hierarchy-benchmark.zip` from Hub
Files. With `BENCHMARK` set to the directory containing `evaluate.py`, run
both evaluations from the checkout. Their labels measure group membership.
The temporal test supplies stable IDs.

```sh
.venv/bin/python "$BENCHMARK/evaluate.py" tools/visual_hierarchy.py
.venv/bin/python "$BENCHMARK/temporal.py" tools/visual_hierarchy.py
```

#### Reproducing the styling studies

The [evidence review](GUI_STYLING_EVIDENCE.md) summarizes the 15 December
research. In Hub → Files, `MeltyGUI-relative-styling-24-studies.zip`
holds the individual reports and selected measurements. Some reports
reference temporary lab folders. Use `Relative-styling-crosschecks.zip`
for the portable inputs to the comparisons below. It includes the review,
scripts, CSVs and traces. The invoice control also reads `invoice-samples.zip`
and `invoice-synthetic.zip`. Keep the archive originals intact. The
cross-check script regenerates CSVs in the extracted copy.

Run from the checkout with its matching binding. The frame checks use
Linux OSMesa, a temporary home and the child-exit workaround. Set `files`
to the directory holding the three archives.

```bash
files="$HOME/Desktop/thermostat/files"
review="$(mktemp -d)"
unzip -q "$files/Relative-styling-crosschecks.zip" -d "$review"
export STUDIES="$review/studies"
.venv/bin/python -B "$review/crosscheck.py" "$STUDIES" "$files"
bash "$review/frames.sh" 160 1
bash "$review/frames.sh" 160 0
bash "$review/frames.sh" 35 1
bash "$review/frames.sh" touch 1 0
bash "$review/frames.sh" touch 1 2
```

The second frame argument enables Melty fonts (1) or uses the bare host
(0). For `touch`, the last argument is vertical separation in pixels.
Compare the rightmost clip edge on 160 and text bounds on `touch`.
Letters in a trace label distinct position hashes within that row.
Compare hashes across rows. `screens.csv` joins studies 19, 22 and 24.
`judgments.csv` pairs reviewer predictions. The invoice CSVs compare
editing a label with translating the entire page.

For a new comparison, choose the control that can disprove the explanation.

- **Fonts and host.** The stock [test host](../tests/editor_host.py)
  lacks a Melty font manager. For font measurements use the
  [typeface fixture](../tests/test_relative_style.py) or the equipped
  probe above. Record the font bake, viewport and display dimensions.
  A control outside the 800 × 600 test display may miss input.
- **Time.** Separate starting styled from adding a style to an existing
  view. Compare the first frame, a settled run, a fresh draw at the same
  intermediate state and the return journey. Match scroll, content and
  available space. Check plain cycles too. Forced redraws cannot establish
  normal idle scheduling.
- **Evidence.** Count unique screen IDs, controls, exclusions and repeats
  separately. Distinguish vertex positions, colours, atlas coordinates,
  clips, displayed pixels and actual hit regions. Check a control that
  should move and one that should stay put. Validate scrolling to the last
  item. Use a real window for presentation and input latency.

#### Adding a gauntlet screen

Everything needed to write another screen is in `tests/gauntlet/`. `kit.py new NAME DEST` makes the
folder an author works in: `BRIEF.md` and `API.md` (what every author is told), `TASK.md`
(the original and the technique for this screen), the target and its picture. `check.py DEST`
is the author's checker, and `kit.py keep DEST NAME` takes a passing screen into `screens/`.
Give an author the folder and nothing about what the screens are tested against. Each
`.json` names its origin (`source`, `key`). Invoice screens hold placeholder contact details
only and keep no page picture: `url` is the published sample they were measured from.

```sh
.venv/bin/python tests/gauntlet/kit.py new 05_print /tmp/author/05    # the folder its author had
.venv/bin/python tests/gauntlet/check.py /tmp/author/05
```

### Start-up

The boot sequence is described at the top of `meltygui/core/runtime/app.py`
and in the `meltygui` package docstring. An app's own imports run before its
first `@glfw_window`; that decoration starts an import thread (the render
libraries — imgui, numpy, OpenGL — and the GL side of the runtime) and opens
the display on the calling thread, so the two overlap. The overlap is only real
while the render graph stays light: `meltygui`, `core_render` and the views
must not import the render libraries or the code-editing stack (libcst) at
module level. The code stack loads with the first code edit — the inputs tab,
a code view, a hotswap. `tests/test_startup_imports.py` pins this; when a
change makes it fail, move the import into the function that needs it or,
for a renderer of a code-stack type, register it by name
(`is_default_for='CodeLine'`). Start-up workers belong in
`meltygui.after_first_frame(fn)`, not in the first frame.

Smoke-run every README example the same way (opens windows; run it from a
reserved agent desktop):

```sh
MELTY_README_SMOKE=1 .venv/bin/pytest tests/test_readme_examples.py
```

For UI verification, follow the desktop reservation instructions in
`/home/lukas/AGENTS.md` when working on Lukas's machine.

### Native editor checks

Run the editor's test modules one at a time (the list is in
[Native editor](NATIVE_EDITOR.md#tests)); the view tests need a desktop. Two
benchmarks guard its frame time, both on a reserved desktop:

```sh
.venv/bin/python tests/benchmark_editor.py --folded --lines 1000,10000,100000
.venv/bin/python tests/benchmark_editor_session.py --lines 1000,10000,100000
```

The first measures what a frame's own work costs against file size (gate: the
largest size within about 1.3 of the smallest, far under 8.33 ms). The second
runs a scripted session in a real window with every background model on and
counts frames over 8.33 ms: it is the one that shows a worker holding the
interpreter lock. From a worktree whose environment installs another checkout,
set `PYTHONPATH` to the worktree for scripts run directly.

## Packaging and release

Build and test a noneditable wheel outside the checkout before release:

```sh
.venv/bin/python -m build
```

See [Native dependency wheels](SUPPORT_WHEELS.md#local-release-candidate-install) for
installing the resulting wheel into a separate environment. Run validation
from outside the repository to ensure imports resolve to the installed package.

With the Rust `Source` extension the wheel is no longer pure Python:
`hatch_build.py` compiles the crate and tags the wheel
`cp311-abi3-<platform>`, one per platform for every CPython from 3.11 on. Only
Linux has been built, with the tag `linux_x86_64` (not manylinux). The `@gui`
host extension (`_gui_native`) is not built by the hook and is not in the wheel,
so the native editor runs from a checkout only. `tools/release.py`, the release
checks and CI still assume
one `py3-none-any` wheel; they have not been changed, and whether the release
takes per-platform wheels (Linux, Windows, macOS, an iOS pipeline entry) is an
open decision.

MeltyGUI is licensed under Apache 2.0 and is not yet published to PyPI.
The public distribution excludes the separate proprietary IDE package.
See [Publishing](PUBLISHING.md) for account setup and release verification.

## Project structure

- `meltygui/core`: rendering/injection, Melty, modes, shared conversion and
  persistence, events, caches, window lifecycle and backend integration.
- `meltygui/view/<feature>_view.py`: reusable plain render functions.
- `meltygui/model/<feature>_model.py`: value adapters and feature operations.
- `meltygui/state/<feature>_state.py`: explicit feature/view state and helpers.
- `meltygui/examples` and top-level `examples`: sample data, composition and apps.
- `meltygui/core/runtime/extensions.py`: optional application service callbacks.
- `native/source`: the Rust crate behind `model/source_model.py` and
  `model/roster_model.py` (text, code facts, project roster).
- `native/gui_prototype`: the Rust `@gui` host.

`views`, `widgets`, `rendering` and `windows` have been removed. All imports use
current paths; update `meltygui_pro` and `melty_code_editor` together with moves.
Saved-session name translation does not make historical paths importable.
Remaining `tensor`, `graphics`, `files`, `models`, `chat`, `completion`, `code`,
`editor` and helper modules are a mixture of feature implementations and adapters
still being classified. Their existing locations are not the template for new
contributions. The text-editor refactor is deferred; see the architecture inventory
before including adjacent work. Its replacement is built beside it: the session
code of the [native editor](NATIVE_EDITOR.md) lives in `meltygui/editor/`
(`editor.py`, `document.py`, `keys.py`, `edit.py`, `marks.py`, ...) next to the
legacy `text_editor.py`, whose pure helpers it still calls.

Project management, venvs, dependency tools, Git, open-file tabs and the full
code-editor window are maintained in the separate private package. They are
not dependencies of MeltyGUI. The original latent-descent checkout remains a
reference, not a runtime dependency.

See [Building an app](APPS.md) for injected state, render functions and windows.
