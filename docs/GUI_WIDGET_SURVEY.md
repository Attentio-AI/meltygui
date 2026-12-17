# The next Melty widgets

**17 December 2026 | Survey and recommendation for review**

Use a file browser to test the first layers. Its sidebar needs a
searchable list of choices. The same list should work in a module finder,
a code outline and a chat sidebar. If all four callers can give it their
values and get back a selection, we have a useful layer to build on.

The file listing in `files-melty`, the finder in `task-runner` and both
sidebars in `melty-thermochat` all calculate the visible range, place
individual rows and add an empty view at the end to tell the scroller
how far it can travel. The short session picker in `relative-styles`
just loops over titles. Both sizes should have the same caller.

```python
# Proposed
_, Workspace.session = draw_list(Workspace.session, options=SESSIONS)
```

[Available today](#available-today) | [Build order](#build-order) |
[Decisions](#decisions-before-comparing-implementations) |
[First wave](#first-wave) | [Six caller sketches](GUI_WIDGET_CALLERS.md)

## Available today

For an `@gui` app start with `from meltygui.rust import ...`. A search
for `draw_any`, `draw_menu_bar` or `draw_breadcrumbs` at the
[package root](../meltygui/__init__.py) leads to the legacy framework.
Check [rust.py](../meltygui/rust.py) and [the caller signatures](../meltygui/rust.pyi)
before copying an example. The table below covers all 18 entries in
`VIEWS`, plus the dispatcher `draw_any` in `CORE`.

| What to look for | Public call or composition | What it does |
| --- | --- | --- |
| Button, action, icon button, toolbar | `pressed, _ = draw_button("Run", width=None)` | Press once. Use a glyph as text and `imgui.same_line()` between controls. |
| Checkbox, switch, boolean toggle | `changed, enabled = draw_bool(enabled)` | Edits a bool. |
| Drag a number, enter an exact value | `draw_int(count)`, `draw_float(gain)` | Drag or click to type. No public numeric bounds yet. |
| Text input, filter string | `changed, text = draw_str(text)` | One editable line. |
| Combo, select, nested choices | `draw_dropdown(value, choices=items)` | Sequence or dict of display names to values. Nested dicts open submenus. |
| Enum, segmented choice, flags | `draw_enum(mode)` | Preserves the enum type. Flags toggle individual members. |
| Color well, HDR palette, picker | `draw_color(tint)`, `draw_color_picker(tint)` | Chip with popup or inline field. Leave the default HDR selector in place. |
| Inspect a value, settings, property tree | `draw_any(model)`, `draw_collection(settings, expand=1)` | Dispatch by value or edit a keyed collection. `draw_value` and `draw_none` are display fallbacks. |
| Run a Python function | `draw_function(fn)` | Edit arguments and call a function that returns promptly. |
| Code, document, multiline or submit field | `draw_editor(Source(path))` | Code uses `Source`. Strings can use `single_line=True, on_submit=send`. |
| Edit a Python file as a property tree | `source = Source(path)` then `draw_editor(source)` and `draw_any(source)` | Both panes work on [the same source](../meltygui/model/source_model.py). |
| Right-click menu | `@context_menu({"Reset": reset})` from `meltygui` | The decorator assembles sections for `draw_context_menu`. |
| Splitter, panes, rearrangeable tiles | `columns`, `rows` from `meltygui`, or `draw_tiles(tree, views=VIEWS)` | Fixed composition or user-chosen tile contents. |
| Pattern, textured background | `draw_texture("grid")` | Procedural patterns. |
| Theme or style controls | `style_editor(Look)` and `with style(Look):` | Edit and apply the same class. |

**Example only.** [Radio, tab, tab strip and menu bar](../examples/widget_designs.py)
are local reference designs. [The playground](../examples/widget_playground.py)
currently registers six public widgets. A view can be public without appearing
in that demo.

**Rule worth testing with fresh agents**

> Find the interaction in the widget index first. Use a public view from
> `meltygui.rust` when it fits. Compose the next smallest pieces when it
> doesn't. Keep the calls visible and put the application's decisions beside
> the result.

## Build order

Lukas approved `draw_text` and `draw_list` as priorities. The sketches use
`options=` for available values. Other details of the signatures
and build order are proposals. The levels describe reuse. A widget can
move up or down as the implementations teach us what belongs together.
Use the [agreed vocabulary](GUI_WIDGET_INTERFACES.md#parameter-vocabulary).

| Order | Caller to try | Reuse and intended result |
| --- | --- | --- |
| 1. Display | `draw_text(text)` | Show the actual string in a styleable, wrapping view. The fallback `draw_value` uses a bounded `repr`, which quotes and truncates it. |
| 1. Measurement | `draw_str(s, width=None)`, `draw_dropdown(v, options=items, width=None)` | Follow `draw_button`'s measured reservation. Cover bool, int, float and the color chip too. |
| 1. Numeric edits | `draw_float(v, min_value=0, max_value=1, speed=0.01)` | Extend both drag fields together. Keep their present behavior when omitted. Then compare `draw_int_slider` and `draw_float_slider` sharing the same bounds. |
| 1. Progress | `draw_progress(fraction)` | Display a value. The job owns updates. No idle animation needed. |
| 2. Radio | `draw_radio(mode, options=modes, horizontal=True)` | A group of buttons with a selected marker. Keep `draw_enum` as the typed adapter. |
| 2. Tabs | `draw_tabs(path, options=paths, label=basename)` | Preserve the actual path and expose a styleable tab. A list input edits the same list in place. |
| 2. Selectable list | `draw_list(value, options=items, label=title, search_text=query)` | Share choice semantics with tabs and rendering work across visible rows. Keep `draw_collection` for editing the collection itself. |
| 2. Menu bar | `draw_menu_bar({"File": {"Open": open_file}})` | Reuse dropdown options and popup focus. A command can run repeatedly. The caller keeps the menu dictionary. |
| 2. Breadcrumbs | `draw_breadcrumbs(folder)` | Edit a path with buttons and on-demand choices for siblings. Keep the path type. |
| 3. Browse and choose | `draw_files(folder, search_text=query, on_open=show)`, `draw_file_selector(folder, choose_folder=True)` | Combine the list, path and folder model. Browsing changes the folder. A selector reports a confirmed choice. |
| 3. Result lists | `draw_list(hit, options=hits, label=describe, on_open=jump)` | Try on search hits and a code outline. An app supplies its own results and navigation. |
| 3. Output | `draw_log(lines, on_open=show)` | Try a growing log after list scrolling works. Preserve the reader's place when they scroll back. Test variable-height conversation rows separately. |
| 3. Settings | `draw_collection(settings, search_text=query, defaults=defaults)` | Try branch filtering and reset on a real inspector. Compare with today's domain-specific diff UI before extending the public signature. |

**What can wait.** A button already accepts a glyph. A boolean editor and a
row of buttons already handle many switches and toolbars. Use `draw_str` to
filter until a dedicated search field earns its own behavior. Require a
second distinct use before publishing swatches, a feed, a command palette,
a generic table, or an application-specific preview. Keep palette generation,
file I/O, task execution, chat storage and model defaults out of widget bodies.
Keep a special-purpose child private unless callers need it directly or as
a style target.

## Decisions before comparing implementations

These recommendations leave the agreed `options=` and list-based multi-selection
intact. I would settle the first three with callers before the second wave.

1. **Selection and activation.** Re-selecting a value leaves `changed=False`.
   Use `on_open(value)` for Enter or a double-click, including repeated
   activation of the same row. A click can preview through the changed
   value. The existing dropdown reports a pick even for the current value.
   Check its action-like callers before changing this, especially menus
   and tiles. A dropdown holding a function selects it as data. A menu
   invokes the function once.
2. **Identity.** Use stable values such as full paths or IDs. Display text
   comes from `label`. Keep dictionary keys distinct from their associated
   values. The example's `str(choice)` collides for `1` and `"1"`.
   Try stable, type-preserving keys first. For arbitrary objects, compare
   passing stable IDs with a proposed key function. Never key a filtered
   row by its position. Do not silently coerce an unsupported list selection
   to a scalar when swapping views.
3. **Parts and styling.** I'd publish `draw_tab` with `draw_tabs` so
   `(draw_tabs, draw_tab)` is importable from the application's usual
   namespace. For lists, [compare simple calls and explicit item renderers](GUI_WIDGET_INTERFACES.md#list-interface-experiments)
   alongside a row replaced through style. A
   string of draw-list commands in one body hides individual rows from
   selectors.
4. **Overflow.** Compare wrapping tabs with putting the remaining tabs in a
   dropdown. Keep the current choice visible and reach every choice at
   narrow widths. Keep the pre-existing flag toggle gesture. Use Shift
   for a list selection in the comparison.
5. **Filtering and finding.** `search_text=` filters rows. Existing
   `draw_editor(search=...)` navigates matches with surrounding text still
   visible. Keep both meanings. A folder search is a separate operation.

## First wave

[First-wave assignments and shared comparisons](GUI_WIDGET_WAVE_ONE.md)

I'd give **18 Opus agents** six assignments, three independent implementations
each. Write the same caller and checks once for each row before starting
the candidates. Compare the current library alongside every candidate.
Each implementation gets its own worktree. Preserve the original caller,
local saved state and a one-command demo. Choose after trying the
interactions and reading the code.

| Assignment | Shared comparison |
| --- | --- |
| A. Wrapped controls | Place each affected field between two buttons. Grow the font, narrow the window, reverse and click the last visible character or chip. Check both axes separately. |
| B. Text | Render a status line, a glyph, a long heading and two lines beside a button. Compare wrapping and clipping at the actual styled size. |
| C. Numbers | Change speed, drag through zero and back, type a value, and reuse the call for int and float. Include an unbounded HDR value and a read-only value. |
| D. Progress | Display several jobs at zero, partial and complete. Reorder them and stop updates. The display should rest and retain the right job identity. |
| E. Choice identity | Use duplicated basenames, `1` and `"1"`, a filtered-out current value and an in-place list. Reorder while selected. Start with the reference radio and tab callers. |
| F. Scrolling choices | Compare the [list interfaces](GUI_WIDGET_INTERFACES.md#list-interface-experiments) on the same finder. Test 0, 1 and 10,000 rows. Shrink choices, press Down and Enter, change margins and click the final row. Repeat in a popup. |

A, B, C and D work on the primitives. E and F explore the two questions
that could otherwise block all the choice widgets. They can run beside the
primitives. Reconcile overlapping work in the value and choice modules once
per family. Do not merge three competing measurements or row engines.

**Next waves.** Compare radio, tabs, list, menu and breadcrumbs against the
chosen lower layers. Use one file browser to exercise the winners together,
then try the other five applications. Compare candidates on the caller
staying unchanged, the simplicity of the body, actual input and geometry,
and measured frame cost. Have the author show their ideal body next to
what they needed to write. Repeated workarounds are candidates for the
framework backlog.

### What is already known

- [Value controls](../meltygui/view/common/value_view.py) and
  [choices](../meltygui/view/common/choice_view.py) need width checks.
  Hub issue `b8b8d5ae0a4d` documents five collapsed widths. The
  [color chip](../meltygui/view/common/color_picker_view.py) is an
  additional inspection target, pending reproduction.
- The dropdown's `options` uses modulo the number of rows for arrows and
  reads the active index after choices change. Test empty and shrinking
  data explicitly. Hub issue `bca5dfe9bc6e` records unreachable rows
  in tall lists. Compare styled row positions with scrolling and hit
  areas, including the behavior reported in `270a0dba0a7d`.
- For menus reproduce Escape in an inner popup, reopening and returning
  focus, and opening a dropdown in a tinted floating parent. Related
  reports include `52bf7426ee1f`, `1bd0b2d648ed` and `302b22c97ed6`.
  Recheck them on the current runtime. An open report alone does not
  establish that the behavior still occurs.
- Use [edit delivery checks](../tests/test_gui_edit_delivery.py) as a
  starting point. Compare scalar, enum, object and list choices with a
  caller that accepts or discards the edit. A scalar can temporarily
  retain a late edit. The same grace does not apply to every object.

### How to tell if the documentation works

Give a fresh agent an app brief with no view names. For example, ask it to
build a settings screen with a checkbox, a combo box, a draggable gain,
an HDR color and a right-click reset. Separately ask for two resizable
panes showing a code file and its editable properties. Record the first
imports, guessed parameter names, existing views used, new local controls
and any trips into the legacy sources. Run the same tasks with the new
index and compare the resulting callers. A local control is justified if
the agent can demonstrate a missing interaction.

### Discovery survey, December 17

Six fresh Opus 5.5 agents worked in three pairs. Each pair received the
same brief without API names. Both could use the guide, exports and stubs.
One also started with the Available today index above. They recorded first
guesses and wrote caller sketches. We checked the imports against the
published names and inspected the calls. No sketches were executed.

| Brief | Both agents imported from `meltygui.rust` | Where they differed or got stuck |
| --- | --- | --- |
| Settings with a checkbox, combo, gain, HDR and reset | `draw_bool`, `draw_dropdown`, `draw_float`, `draw_color` | Both corrected `draw_checkbox`, `draw_combo` and `draw_drag_float`. Both found `@context_menu`. One added an invalid `cache.invalidate()` call. The [menu handler](../meltygui/view/common/context_menu_view.py) already invalidates the owner. |
| Edit a Python file beside a styled property tree | `draw_editor`, `draw_any`, `style_editor` | The guide-only sketch used `source.tree`. The index-assisted sketch required a source-backed class and missed the general tree. The index above now shows the shorter direct call. |
| Filter tasks with duplicate titles, run one, show status | `draw_str`, `draw_button` | Both guessed `draw_list` and `draw_text`, then built a local scroller of keyed buttons. Both declared every filtered row and used a read-only string field for status. |

All six sketches used published view names in their final imports. Each
pair converged on the same imports. The sample is too small to infer an
index advantage. Correct imports alone missed important differences.
For the next comparison check whether the code edits an arbitrary file,
displays a status line and declares only the visible rows. Use the
[list experiment](GUI_WIDGET_INTERFACES.md#list-interface-experiments)
to compare a plain title with a child view on that same task finder.

A [larger follow-up](SOURCE_DISCOVERY.md) compares the first guesses and
lookup results of 36 fresh sessions. It also checks why `Source.tree` can
be hard to find through completion.

## Survey scope

Twenty Opus 5.5 reports covered current views (3), legacy behavior (3),
application reuse (4), ideal callers (6), interface and discovery review
(2), and framework constraints (2). The [caller notes](GUI_WIDGET_CALLERS.md)
give concrete examples and sources. These are code surveys. The proposed
APIs and comparison cases have not been implemented or run.

An independent syntax-tree scan parsed 346 Python files across 26 local
folders. It found direct calls to published `meltygui.rust` views in 53
files in eight folders. Among those 53 files, buttons appeared in seven
folders and dropdowns in five. Six folders contained calls to ImGui text measurement. These
counts measure breadth in a sample that includes demos. They miss dynamic
dispatch, wrappers and imports through private modules. They do not say how
many applications use a widget at runtime.
