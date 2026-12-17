# Widget interfaces you can write from memory

**17 December 2026. Interface review before implementation.** Use `options=`
for available values in the planned API. A list as the first argument
selects multiple values. The published `draw_tabs` uses `options=`. The current dropdown and
radio sketch still use `choices=`. The [public view guide](GUI_VIEW_GUIDE.md#12-public-views-publish-what-you-build-use-what-exists)
and [published names](../meltygui/rust.py) describe what runs today.

See the [widget survey](GUI_WIDGET_SURVEY.md) for the current catalog and
proposed build order, and [six caller sketches](GUI_WIDGET_CALLERS.md) for
the applications behind those proposals.

## Three reference designs

**For review.** Run these from the MeltyGUI checkout in separate processes.
The [designs](../examples/widget_designs.py) use the public tabs alongside local radio and menu examples. The
[playground](../examples/widget_playground.py) exercises the installed views.
Neither adds names to `meltygui.rust`.

```sh
.venv/bin/python examples/widget_designs.py
.venv/bin/python examples/widget_playground.py
```

### Start at the caller

Open `review()` at the end of the design file. It keeps one mode, a file
path and a list of paths to compare. The menu and the single tab strip
edit the same file path. All three selections survive a restart.

```python
_, Review.mode = draw_radio(Review.mode, choices=MODES, horizontal=True)
_, Review.path = draw_tabs(Review.path, options=FILES, label=basename, name="file")
with style(inside={(draw_tabs, draw_tab): style(font_size=3, radius=4)}):
    draw_tabs(Review.compare, options=FILES, name="compare")
```

**Radio buttons.** Click anywhere on the caption. The marker moves, and
the caller gets the value behind the caption. The group is a loop over
the dropdown's `entries` and ordinary `draw_button` calls. Remove
`horizontal=True` to stack them. A style targeting `(draw_radio, draw_button)`
can change these buttons without affecting the menu headings.

**Tabs.** Select the second `main.py`. The path below should change to
`tests/main.py`. Both files keep their own keys. In Compare, click one
file, Shift-click another, then Shift-click them both off. The same list
now holds no paths. A subsequent click still edits a list.

The tab under the pointer reads Shift at press time. Its transient
`shift` parameter reaches the strip through `return_extras=True`. The strip
returns the chosen value for a single selection. For multiple selection,
`select_many` edits the caller's list in place.
Giving every tab the mutable list caused duplicate renders in the first
sketch. Each tab now receives just its title and selected state.
Only the background changes on selection. The style in the caller changes
only the lower strip. Look in `draw_tab` for the sizing and ink.

**Menu bar.** Choose File → Recent → README.md. The first strip follows
the path. Choose Run → Run again twice. Each pick should increment Runs
once. The menu calls the existing dropdown popup `options` for nesting,
keyboard input and dismissal. The group calls the chosen action after
iterating the headings, so an action can change the menu. No view stores
a second copy of which popup is open.

### What to review before adopting these designs

- **Does the selection follow the edit?** Press a new choice and leave the
  pointer still. Check both the new and old markers. The group returns the
  edit and Melty refreshes its children automatically, including tabs
  selected in place in a list.
- **Where does identity come from?** The examples use string keys derived
  from the full values, independently of the display labels. Distinct
  objects with identical string representations need a better key before
  these examples can serve as general library views.
- **What happens at the edge?** The sketches use ordinary horizontal flow.
  At small widths the strip can run out of space. Compare wrapping with
  putting remaining tabs in the existing dropdown. The heading opens on
  press. Switching headings on hover is still a design choice.

### Compare installed widgets

The playground starts with two independently editable instances. In
Inputs, choose `draw_dropdown`. Change a choice, pick it in A, then check B
and Returns. The count records edits even when the latest return is
already `(False, value)`. Try Empty and Extreme, then Default. Switch width
and height separately between Wrap, Fill and Fixed. Float B, move it,
and compare with A while changing the appearance offsets.

The tile selectors can put any pane in another tile. To compare a new
candidate, add its public view, two initial inputs and keyword arguments
to `WIDGETS` in the playground. Run the same caller in each candidate's
checkout. The Implementation tile uses `Source` on the live definition.
**Edits there write directly to the file in that checkout.**
## Parameter vocabulary

Lukas approved these names on December 16 and revised `options` on December 17. Use the ones that fit the view.
The examples below include proposed calls. Check the [public signatures](../meltygui/rust.pyi)
for the arguments a view accepts today.

| When the caller supplies… | Use |
| --- | --- |
| The value to display or edit | `input_value`, usually passed by position |
| Available selections | `options` |
| A function that names a choice | `label` |
| Whether the user can edit a value | `editable` |
| Lower and upper numeric bounds | `min_value`, `max_value` |
| Drag sensitivity | `speed` |
| Text to filter by | `search_text` |
| Members to include or exclude | `included`, `excluded` |
| Whether to arrange items horizontally | `horizontal` |
| How many levels to open initially | `expand` |
| A function to call when opening an item | `on_open` |
| A function to call when submitting an edit | `on_submit` |
| Whether to include hidden files | `show_hidden` |
| Whether to pick a folder | `choose_folder` |

## Picking a value

Proposed calls. Try writing the next three lines after reading the first.

```python
changed, mode = draw_dropdown(mode, options=modes)
changed, mode = draw_radio(mode, options=modes)
changed, mode = draw_tabs(mode, options=modes)
changed, mode = draw_list(mode, options=modes)
```

These are alternative presentations of the same value. In code running
against the [current dropdown](../meltygui/view/common/choice_view.py),
write `draw_dropdown(mode, choices=modes)` until the keyword changes.

| Parameter | What to pass |
| --- | --- |
| `input_value` | The current selection, usually passed by position. |
| `options=()` | A sequence of possible values or a dictionary mapping display names to values. |
| `label=str` | How to display each sequence item. Dictionary keys already supply the names. |

```python
changed, tab = draw_tabs(tab, options=paths, label=os.path.basename)
changed, scale = draw_radio(scale, options={"Half": 0.5, "Full": 1.0})
changed, panel = draw_list(panel, options=panels, label=title)
```

For single selection, return the selected object. Two different paths can
have the same basename. Empty choices or a filtered-out selection leave
the input unchanged. Pass `None` for no single selection. A dropdown also understands
nested dictionaries as submenus. The shared calls above use flat choices.

**Proposed return behavior.** For a single selection, picking the current
value returns `(False, input_value)`. The present dropdown reports a pick
even on the current value. Check callers that rely on that event before
changing it. A button or a menu command can fire repeatedly.

### Single and multiple selection

**Decided.** For a view that supports both modes, the type of `input_value`
determines the mode. Pass one value for single selection or a list for
multiple selection. Both `[]` and `["Code"]` are multiple selections.
`options=` can be a list in either mode.

```python
@save
class Workspace:
    tab = "Code"
    selected_tabs = ["Code"]
    selected_files = []


changed, Workspace.tab = draw_tabs(Workspace.tab, options=tabs, name="current")
changed, Workspace.selected_tabs = draw_tabs(Workspace.selected_tabs, options=tabs, name="compare")
changed, Workspace.selected_files = draw_list(Workspace.selected_files, options=files)
```

Edit the caller's list in place and return that same list. Clearing it keeps
the view in multi-select mode. Report a change only when the selection
changes. To select a list as one item, use a stable key for the choice and
look up the list by that key.

**Tab gestures, also proposed for lists.** A click replaces the selection.
Shift-click toggles one member, as in the [old tab bar](../meltygui/view/tab_view.py)
and Lukas's April 2 brief. Radio buttons still select one value.

### List interface experiments

**Agreed on December 17.** Build toward `draw_list` for selection and
`draw_text` for plain text. Compare several ways to write the list before
choosing its signature. These calls are sketches. The renderer keyword,
its arguments and who handles a row press are open.

Use the same task finder for each version. First try plain names, then
stable task IDs whose titles can repeat. Finally show a second line and
a control within a row.

```python
# Plain choices
_, task = draw_list(task, options=names)

# Same interaction, separate display names
_, task_id = draw_list(task_id, options=ids, label=title)

# Candidate A. The list owns selection and draws the highlight.
@gui(height=None)
def task_details(input_value: str):
    draw_text(title(input_value))
    draw_text(status(input_value))


_, task_id = draw_list(task_id, options=ids, item=task_details)
```

```python
# Candidate B. The child can show selection and report a press.
@gui(height=None)
def task_button(input_value: str, selected=False):
    mark = "●" if selected else "○"
    pressed, _ = draw_button(f"{mark}  {title(input_value)}", width=None)
    return pressed, input_value


_, task_id = draw_list(task_id, options=ids, item=task_button)
```

Compare the simple calls and both renderer contracts with replacing a
default row through a scoped style. In each case the first argument to
`draw_list` is the selection. The child's first argument is one choice.
The list owns scrolling, stable keys, keyboard navigation and the selected
value or list. A child should never need the whole list's state.

Try a star button inside the row. Can it toggle a favorite without also
opening the task? Filter, reorder and resize the list while two titles
match. Increase the font and margin, then scroll to the last row. Try
the same calls in a chat sidebar and the single-line session picker.
Compare the amount of caller code, what the child needs to know, whether
it can be styled independently and how many offscreen bodies run.

### Editing the collection itself

```python
changed, settings = draw_collection(settings, expand=1, editable=True)
changed, settings = draw_collection_as_tabs(settings)
```

The first exists. The second is a proposal from the [old collection view](../meltygui/view/collection_view.py)
and Lukas's August 1 brief. Inner dictionaries supply the tabs. Other fields
share a General tab. The view keeps track of the open tab and reports edits
to settings. Switching tabs alone leaves `changed` false. This is why
`draw_collection_as_tabs(settings)` and `draw_tabs(tab, options=tabs)`
take different inputs.

## Actions and text

```python
pressed, _ = draw_button("Run", width=None)
changed, enabled = draw_bool(enabled)
changed, title = draw_str(title, editable=enabled)
draw_editor(Source(path), on_open=show)
```

These are current calls. Keep the button's text in the first argument. Legacy
`draw_button` took a separate `label=` for a value row. Keep `name=` for the
view and `key=` for a repeated item. Use the full path for a file key so two titles can
match without the views exchanging state. See [identity](GUI_VIEW_GUIDE.md#4-identity-name-and-key).

For display and simple actions I'd try these calls first.

```python
draw_text("Nothing selected")
draw_icon(icon)
draw_separator()
draw_progress(fraction)
changed, pinned = draw_toggle(pinned)
```

Here `draw_text` displays a string. The [old text view](../meltygui/view/text_view.py)
also edited code. Today `draw_str` edits one line and `draw_editor` owns documents.
A separate public icon button needs a use that `draw_button(icon)` can't express.

## Numeric editors

```python
changed, gain = draw_float(gain, min_value=-12.0, max_value=12.0, speed=0.1)
changed, count = draw_int(count, min_value=1, speed=1)
changed, gain = draw_float_slider(gain, min_value=-12.0, max_value=12.0)
changed, count = draw_int_slider(count, min_value=1, max_value=32)
```

Keep `min_value`, `max_value` and `speed` from the [old controls](../meltygui/view/control_view.py).
Lukas used these exact names for the inputs inspector on June 9. A bound
describes the value. `min_width` and `max_width` describe layout. `speed` is
the sensitivity of a drag. The slider maps its track to the interval.

Today [draw_float and draw_int](../meltygui/view/common/value_view.py) already
take `editable=`. The bounds and speed above are proposed. Keep the current
drag behavior when omitted. The old integer slider is the precedent for the
proposed float sibling.

## Menus

```python
draw_menu_bar({"File": {"Open": request_open, "Recent": recent}, "Run": runs})
picked, command = draw_menu_bar({"View": {"Files": "files", "Search": "search"}})
if picked:
    show_panel(command)
```

These are alternative examples. Pass the menu itself as `input_value`. The
first level gives the headings. Below that, use the dropdown's nested dicts.
Keep the [old menu bar](../meltygui/view/menu_view.py) action convention from
the code editor. A callable leaf runs once. A pick returns `(True, leaf)`,
otherwise `(False, input_value)`. A dropdown selecting a function as data
must leave it uncalled.

## Files and search

```python
changed, folder = draw_breadcrumbs(folder)
_, search_text = draw_search_box()
changed, folder = draw_files(folder, search_text=search_text, on_open=show)
picked, path = draw_file_selector(folder, choose_folder=True)
```

- `draw_breadcrumbs` edits a path. Keep the caller's path type.
- `draw_search_box` edits a string. `search_text=` filters another view.
  The Cleanslate sketch uses `draw_search(folder, on_open=show)` for
  project search. A field and a folder search have different inputs.
- `draw_files` edits the folder. Opening a file calls `on_open(path)` once
  and leaves the folder alone. The same `show(path, line=None, column=0)`
  can receive a jump from the editor or a search result.
- `draw_file_selector` reports a confirmed pick. Navigating inside the
  selector leaves the caller's value alone. `choose_folder=True` changes
  what can be confirmed. Keep `show_hidden=` where a caller controls
  visibility. See the [old file views](../meltygui/view/file_view.py).

## Try the interfaces together

```python
@gui
def project(input_value: str, on_open=None):
    _, search_text = draw_search_box()
    return draw_files(input_value, search_text=search_text, on_open=on_open)


@os_window
def editor():
    draw_menu_bar({"File": {"Open": request_open}})
    with columns(("files", "code")) as layout:
        with layout.cell("files"):
            _, Project.folder = project(Project.folder, on_open=show)
        with layout.cell("code"):
            _, Project.tab = draw_tabs(Project.tab, options=Project.tabs, label=os.path.basename)
            if Project.tab is not None:
                draw_editor(Source(Project.tab), name="editor", key=Project.tab, on_open=show)
```

This sketch uses string paths, a saved `Project` and the `show` function from
`~/Desktop/cleanslate/ideal/code_editor_demo.py`. Read the selected path
after drawing the tabs so the editor and its key agree on the same frame.

For the first comparison, use two files called `main.py` in different
directories. Change the tab font and spacing from outside the view. Select
the second file, narrow the window, then switch back. The label, hit area,
source and per-file caret should still agree. Also try swapping a single
selection for a dropdown with the same caller arguments.
