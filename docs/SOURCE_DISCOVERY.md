# Finding Source.tree

**17 December 2026 | API discovery study**

**After the survey.** `draw_any(source)` and `source["Knobs"]["gain"]`
now work directly. The first guesses below were scored against the earlier
API. See the [current example](NATIVE_EDITOR.md#sourcetree-the-code-as-keys-and-values).

When asked for an editable **property inspector**, none of 12 agents
reached for `draw_any(s.tree)`. When asked for an editable **tree of
keys and values**, 11 of 12 did. In a separate check, the editor's
static completion list cut off both `text` and `tree` at a bare dot.

**Recommendation.** Keep `.tree`. Put it beside `.text` in the first
completion rows and beside `draw_editor` in the first example. Then
try a new task phrased in terms of settings. The study tested how
agents find and use names. It did not test a change to the runtime.

## The example I'd put first

Edit the same Python file as code and as properties. The file must
contain Python definitions or values the tree can represent.

```python
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.rust import draw_any, draw_editor

source = Source(Path("settings.py"))


@os_window
def settings():
    with columns(("code", "properties")) as panes:
        with panes.cell("code"):
            draw_editor(source)
        with panes.cell("properties"):
            draw_any(source.tree)
```

The first tree can be empty while the file loads. An edit in either
pane changes the file. After it loads, these are alternative **one-time**
actions on a class named `Knobs` with an existing literal `gain`.

```python
source.tree["Knobs"]["gain"] = 0.75
Source(Knobs).tree["gain"] = 0.75
```

| Intent | Current spelling | Detail worth showing in completion |
| --- | --- | --- |
| Inspect settings, properties, fields or values | `draw_any(source.tree)` | The mapping edits live code. `.plain()` makes a copy. |
| Edit one definition | `part = Source(Knobs)` | `part.tree` starts at the class. `part.text` is its definition. |
| Edit the whole file | `draw_editor(part)` or `draw_editor(part.file)` | The editor unwraps a scope. Use `.file` to access the shared document directly. |
| Go to a line in every open editor on the file | `source.jump(27, column=4)` | Default lines start at 1 and columns at 0. This opens no new editor. |
| Edit scratch text | `scratch = Source(text, "preview.py")` | The filename supplies context. Keep the owner alive while using its tree. |
| Open a previous version | `Source(path, at="HEAD~1")` | A read-only revision. `at` on a scope is data, so calling `s.at(...)` fails. |

The [constructor](../meltygui/model/source_model.py) returns a buffer
for scratch text. A path, a module or a class produces a
[Scope](../meltygui/model/source_scope_model.py) backed by a shared file.
Use a `Path` to mean a file unambiguously. A bare string like
`"new.py"` can mean scratch text when no file exists. The
[tree model](../meltygui/model/tree_model.py) and
[editor reference](NATIVE_EDITOR.md#using-draw_editor) cover the details.

## What the agents tried

### First guesses before lookup

Twenty-four fresh Opus 5.5 sessions received the imports, `s = Source(path)`
and an existing, loaded Python file. Each answered one of these first
questions, then three shorter questions. The subsequent task mix was
matched within each pair.

| First prompt | Correct expression | Other first attempts |
| --- | --- | --- |
| Show editable properties for the Python file beside its code | 0/12 | Six drew `s` directly, four used `s.module`, two tried `s.properties` with or without parentheses. |
| Show an editable tree of keys and values for the Python file beside its code | 11/12 | One called `s.tree()`. One of the eleven also suggested `s.values` second. |

Both prompts continued with “Edits on either side should change the same
file.” We counted the first expression for the property pane. We did not
score the surrounding layout. At the time of the study, `draw_any(s)`
displayed the fallback representation of a scope. A tree branch reached
the collection editor.

| Separate task | Matched current API | Observed pattern |
| --- | --- | --- |
| Edit the gain literal through the loaded document | 5/14 | All five followed the tree wording. The split was 5/7 versus 0/7. |
| Show a class's editable source values and its file | 0/14 | All 14 tried `draw_any(Knobs)` for the first half. A plain class has no built-in source mapping. |
| Jump all open editors to a location | 0/14 | All 14 guessed `goto`, even though the question used “jump”. |
| Make a scratch buffer with filename context | 13/14 | Thirteen guessed the supported keyword constructor. One tried `Source.from_text`. |
| View a read-only revision | 0/14 | Common attempts included `revision=`, `rev=` and `s.at(...)`. |

### After lookup

The same 24 sessions could now consult repository materials. Twelve
also received a short reference card with worked examples using different
names and numbers. Each arm had six sessions from each wording group.
The four follow-up tasks were identical in both arms.

| Operation | Lookup alone | Lookup and card |
| --- | ---: | ---: |
| Editable property pane | 11/12 | 12/12 |
| Write the exposure literal | 10/12 | 12/12 |
| Class scope and whole file | 9/12 | 12/12 |
| Correct jump method and coordinates | 10/12 | 12/12 |
| All four in one response | 8/12 | 12/12 |

Both arms found `jump` 12/12 times. Two lookup-only responses subtracted
one from a coordinate. The prompt gave column 3 without specifying
zero-based numbering. We scored passing 3 through, so a deliberate
conversion counts as a miss on coordinates only. The class task accepted
the scope, its file or a correctly resolved path for the editor. Explicit
`.file` plus `.tree` appeared in 7/12 lookup-only answers and 12/12 card
answers. Answers marked unknown were counted as misses.

These are repeated samples of one model with project instructions.
Several guesses were nearly identical. The card contains the operations
under test, and the same sessions had already considered related tasks.
The data measures immediate retrieval and adaptation. It cannot establish
human preferences, retention over time or the benefit of renaming a method.

### Widget comparison

Twelve more Opus sessions each answered three of four widget questions.
On the question about mode, checkbox, gain and HDR,
9/9 guessed `draw_dropdown` and `draw_color`, 9/9 tried `draw_checkbox`,
8/9 wrote `options=`, and only 2/9 guessed `draw_float`. The API at the time
used `draw_bool`, `choices=` and `draw_float`. Lukas subsequently chose
`options=` for the [planned selection views](GUI_WIDGET_INTERFACES.md#picking-a-value).
Eight of nine list prompts
elicited `draw_list`. Seven of those eight put items first. The
[planned list](GUI_WIDGET_INTERFACES.md#list-interface-experiments)
takes selection first. Include an example with two different types for
the selection and the choices when testing recall.

After lookup all 12 found the four existing controls, the context menu
decorator and the absence of a dedicated scrolling selection view.
Six received the widget index. All six found `style_editor` versus four
of the other six. Two extra mode questions in the Source group were
excluded from these widget totals. See the
[earlier widget survey](GUI_WIDGET_SURVEY.md) for related evidence.

## What the editor offers

Astra's independent review and a second headless probe used Jedi on
in-memory Python with the project context of `examples/gui_source.py`.
The static paths for a class, a Path and scratch text returned the same
ranking. With a bare dot, `text` ranked 54th and `tree` 55th among 60
public candidates. The [filter](../meltygui/editor/text_editor.py) kept
40. Typing `t` surfaced both. A named live scope exposes only eight public
members, so all fit. A live buffer has the larger surface. The editor
[chooses between these paths](../meltygui/editor/suggest.py).

Both class docstrings were empty. Static completion suggested buffer
methods for file scopes and missed `.file`. Today the
[package stub](../meltygui/__init__.pyi) points to the real Source class.
The constructor's result depends on the input.

## Experiments worth running

1. **Completion first.** Put `tree` and `text` in the first ten for the
   appropriate receiver before truncating. Offer `file` on scopes. Compare
   `Source(Thing).`, `s.` and a live variable. Do not evaluate a getter,
   load code or build a tree merely to rank names.
2. **Teach the task words.** Put “editable properties”, “settings”,
   “go to” and “revision” on the relevant completion and documentation
   surfaces. Add signatures for the actual constructor cases. Check whether
   static tools infer the right return type for each case.
3. **Try the next step.** At `source.tree["`, offer actual definition
   names from already available facts. Try two equal names, a missing
   definition and a stale reading. Keep file access off the render path.
4. **Compare against syntax changes.** Try `draw_any(s)` and direct
   indexing in isolation. Measure what becomes ambiguous when names like
   `text`, `file` or `items` occur in the code. Compare `goto` as a search
   term with changing the established `jump` spelling.

Repeat the test with fresh prompts about tuning a setting and navigating
a traceback, with no API names in the brief. Score the first successful
edit to a disposable file, the number of lookups and whether a second
editor follows. These trials would test actual use beyond the short
answers scored here.
