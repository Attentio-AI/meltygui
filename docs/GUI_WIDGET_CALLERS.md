# Six callers for the widget library

[Widget survey and proposed build order](GUI_WIDGET_SURVEY.md)

These are **design sketches**, written from the application side. They
use the proposed `options=` keyword. The published dropdown still takes
`choices=`. Each sketch names the missing calls. Model
objects stand for the application's existing data and operations. The
classes decorated with `@save` hold application values. Scroll positions,
open popups and caret positions belong to the views.

Four of the six surveys reached for `draw_list` in a caller or in the
implementation of a larger view. A useful test is whether a person can
write the second call after seeing the first.

```python
_, session = draw_list(session, options=threads, label=title)
_, hit = draw_list(hit, options=results, label=describe, on_open=jump)
_, tasks = draw_list(tasks, options=task_names)
```

The last input is a list. Editing it preserves its identity. The others
are stable IDs for a single selection. The proposed `on_open` is an
activation event. Reopening the same hit can jump again without changing
which hit is selected.

## 1. Browse a folder and preview a file

Go up one folder, filter its contents and open a file. Clear the filter.
The document and caret should still be there. A separate Attach action
lets someone browse and cancel without disturbing the preview.

```python
@save
class Browser:
    folder = "."
    query = ""
    preview = None


def show(path):
    Browser.preview = path


@os_window
def files():
    with columns(("folder", "preview")) as panes:
        with panes.cell("folder"):
            _, Browser.folder = draw_breadcrumbs(Browser.folder)
            _, Browser.query = draw_str(Browser.query)
            attach, _ = draw_button("Attach", width=None)
            picked, path = draw_file_selector(Browser.folder, popup=attach)
            if picked:
                attachments.add(path)
            _, Browser.folder = draw_files(Browser.folder, search_text=Browser.query, on_open=show)
        with panes.cell("preview"):
            if Browser.preview is not None:
                draw_editor(Source(Browser.preview), name="preview", key=Browser.preview, editable=False)
```

**Proposed** `draw_breadcrumbs`, `draw_files`, `draw_file_selector`.
The model lists files off the render thread. The listing can use
`draw_list` internally. The app chooses how to preview a supported file
and what to attach. Test an empty directory, a disappearing file, and
a path with two equal folder names.

## 2. Open the right main.py

Open `src/main.py` and `tests/main.py`. Jump from a search hit to the
second one. Change its label style and come back to the first file. Each
tab should still lead to the right source, caret and folds.

```python
@save
class Project:
    query = ""
    hit = None
    tabs = []
    tab = None


def show(path, line=None, column=0):
    if path not in Project.tabs:
        Project.tabs.append(path)
    Project.tab = path
    if line is not None:
        Source(path).jump(line, column)


def jump(hit):
    show(*index.location(hit))


@os_window
def editor():
    with columns(("results", "code")) as panes:
        with panes.cell("results"):
            _, Project.query = draw_str(Project.query)
            _, Project.hit = draw_list(Project.hit, options=index.matches(Project.query),
                                       label=index.describe, on_open=jump)
        with panes.cell("code"):
            _, Project.tab = draw_tabs(Project.tab, options=Project.tabs, label=index.short_path)
            if Project.tab is not None:
                draw_editor(Source(Project.tab), name="code", key=Project.tab, on_open=show)
```

**Proposed** `draw_list` and its `on_open`. `draw_tabs` is an example.
The model supplies cached hits and shortens each path just far enough to
distinguish it. Use the full path for identity. The same distinction matters
for two experiments named `run_01`. For the reference case also try
`label=os.path.basename`, forcing two identical visible captions.

## 3. Inspect one branch of settings

Filter for exposure, change it, reset the branch and remove the filter.
A reset of one key must leave unrelated edits intact.

```python
@save
class Settings:
    values = deepcopy(DEFAULTS)
    query = ""


@os_window
def inspector():
    _, Settings.query = draw_str(Settings.query)
    draw_collection(Settings.values, expand=1, search_text=Settings.query, defaults=DEFAULTS)
```

**Proposed** `search_text` and `defaults` on the existing collection.
Try a model inspector as the second use. The app supplies defaults and
understands its schema. Verify that resetting a mutable default cannot
silently change the original. Keep a two-profile difference viewer local
until a second application needs its exact interaction.

## 4. Read and reply across sessions

Filter session titles, read an earlier message and switch sessions while
a reply streams in. Come back to the original scroll position and draft.

```python
@save
class Inbox:
    query = ""
    session = None
    drafts = {}


@os_window
def conversations():
    with columns(("sessions", "history")) as panes:
        with panes.cell("sessions"):
            _, Inbox.query = draw_str(Inbox.query)
            _, Inbox.session = draw_list(Inbox.session, options=sessions.ids,
                                         label=sessions.title, search_text=Inbox.query)
        with panes.cell("history"):
            current = Inbox.session
            if current is not None:
                with rows(("messages", "reply"), fixed=(None, 90)) as area:
                    with area.cell("messages"):
                        draw_feed(sessions.messages(current), key=current)
                    with area.cell("reply"):
                        draft = Inbox.drafts.get(current, "")
                        _, Inbox.drafts[current] = draw_editor(draft, key=current, language="markdown")
```

**Proposed** `draw_list` and an exploratory `draw_feed`. The session
model owns incoming data. Following new messages only while already at
the end is worth trying on both conversations and logs. Compose and send
are separate operations. When adding submit, test that the caller's clear
survives the editor's return. The [editor accepts on_submit](NATIVE_EDITOR.md)
today.

## 5. Tune a material without losing HDR values

Select a named color, push a highlight above white, adjust a second
parameter and return to the same swatch. Compare two palette entries in
a syntax theme using the same selection model.

```python
@save
class Material:
    colors = {"Ink": (0.05, 0.08, 0.14), "Light": (1.6, 1.2, 0.9)}
    base = "Light"
    roughness = 0.4
    gain = 1.0


SWATCH_NAMES = tuple(Material.colors)


@os_window
def material():
    with columns(("controls", "color")) as panes:
        with panes.cell("controls"):
            _, Material.base = draw_dropdown(Material.base, options=SWATCH_NAMES)
            _, Material.roughness = draw_float_slider(Material.roughness, min_value=0.0, max_value=1.0)
            _, Material.gain = draw_float(Material.gain, speed=0.01)
        with panes.cell("color"):
            name = Material.base
            _, Material.colors[name] = draw_color_picker(Material.colors[name], key=name)
```

**Proposed** `draw_float_slider` and `speed` on `draw_float`. A separate
swatch strip has to earn its place against the existing chip, picker and
`draw_any` on a dictionary of colors. Keep custom rendering with the
material app. Preserve negative channels and values above white. For a
large or changing palette let its model retain the names between edits.

## 6. Run tasks and jump to errors

Select several tasks, run them, inspect a failing one and open the source
line from the output. Run the same tasks again without changing selection.

```python
@save
class Runner:
    selected = []
    shown = None


@os_window
def tasks():
    with columns(("jobs", "output")) as panes:
        with panes.cell("jobs"):
            run, _ = draw_button("Run", width=None)
            if run:
                jobs.start(tuple(Runner.selected))
            for name in Runner.selected:
                draw_progress(jobs.fraction(name), key=name)
            draw_list(Runner.selected, options=jobs.names)
        with panes.cell("output"):
            _, Runner.shown = draw_tabs(Runner.shown, options=jobs.started)
            if Runner.shown is not None:
                draw_log(jobs.lines(Runner.shown), key=Runner.shown, on_open=show)
```

**Proposed** `draw_progress`, `draw_list`, `draw_log`. The program supplies
job IDs and interprets errors. The model starts work asynchronously and
wakes readers on new data. Try batch photo exports as a second caller.
The reference tabs switch the displayed job independently of the list
being prepared for the next run.

## Where the use cases came from

These paths are relative to `~/Desktop` unless linked into this repository.
They identify the behavior to review. They are not dependencies of Melty.

| Survey | Evidence and what it informs |
| --- | --- |
| 01–03. Current library | [Value controls](../meltygui/view/common/value_view.py), [choices](../meltygui/view/common/choice_view.py), [collection](../meltygui/view/common/dict_view.py), [tiles](../meltygui/view/common/tiles_view.py) and [public stubs](../meltygui/rust.pyi). Separate ordinary caller arguments from editor or cache state in usage examples. |
| 04–06. Legacy behavior | [Numeric fields](../meltygui/view/control_view.py), [tab bar](../meltygui/view/tab_view.py), [menus](../meltygui/view/menu_view.py) and [files](../meltygui/view/file_view.py). Keep numeric vocabulary, the path strip, Shift selection and nested commands. Leave legacy window flags and drag bookkeeping out of the caller. |
| 07. Editor applications | `codeeditor-melty/editor.py:306`, `texteditor-melty/editor.py:226`, `markdowneditor-melty/editor.py:312`, `htmleditor-melty/editor.py:137` and `meltygui-pro/meltygui_pro/editor/project_selector.py:216`. These are migration examples for menus and file or folder selection. |
| 08. Files and tools | `files-melty/main.py:373,500`, `task-runner/gallery/finder.py:55`, `task-runner/main.py:120` and `task-runner/gallery/progress.py:64`. Compare visible rows, path crumbs, clipped status text and progress. |
| 09. Visual tools | `the-grid/main.py:29` uses `draw_enum`. `task-runner/gallery/slider.py:18` and `hdr-grader/hdr_grader.py:509` provide different numeric interactions. |
| 10. Everyday compositions | `relative-styles/examples/file_browser.py:110,182`, `agent_workspace.py:71`, `code_editor.py:126`, `style_hosted.py:31` in the same directory. Also `melty-thermochat/main.py:399` and `melty-thermochat/reader.py:197`. Several repeat visible-row calculations and a final empty view to set scroll extent. Others repeat the small select-and-return loop. |
| 11–16. Ideal callers | The six sketches above synthesize the app briefs. Compare `cleanslate/ideal/code_editor_demo.py`, `relative-styles/examples/settings_diff.py` and `relative-styles/examples/palette_lab.py` for the original local examples. |
| 17–18. API and discovery | [Package exports](../meltygui/__init__.py), [current names](../meltygui/rust.py), [publication](../stubs.py). Verify an outside caller can find each view by task, use the right namespace and replace a presentation. |
| 19–20. Framework | [Sizing](GUI_VIEW_GUIDE.md#width-and-height), [identity](GUI_VIEW_GUIDE.md#4-identity-name-and-key), [scrolling](GUI_VIEW_GUIDE.md#8-lists-and-scrolling) and [edit delivery](../tests/test_gui_edit_delivery.py). Check the geometry, input and saved selection together. |
