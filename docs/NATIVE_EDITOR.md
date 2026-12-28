# Source and the editor

For a working example, run `.venv/bin/python examples/gui_editor_tree.py`.
It opens a disposable file. Put the same object in the editor and inspector.
Edit a number, undo it, then edit the source on the other side. Only the
pane where the edit happened reports `changed=True`.

## Using draw_editor

**Source owns all code file I/O.** Pass the file path to `Source` and the
result to `draw_editor`. Source reads the file and writes edits as you make
them. Keep one source for the document. An app needs no separate load or
save logic, dirty flag or confirmation dialog.

This example edits its own file. Try it on a disposable copy.

```python
from meltygui import Source, os_window
from meltygui.rust import draw_editor

source = Source(__file__)


@os_window
def code_editor():
    draw_editor(source)
```

| Input | What you edit |
| --- | --- |
| `Source(path)` | A file shared by real path. A `Path` is unambiguous even for a new file. |
| `Source(Knobs)` | A class in its file. `draw_any` sees the class scope and `draw_editor` shows the file. Modules and functions can also supply scopes. |
| `Source(text, "example.py")` | An in-memory buffer with a filename for context |
| `Source(path, at="launch")` or `at="HEAD~1"` | Read-only versions where supported in a repository |
| `draw_str(query)` | An ordinary short string returned to the caller |

Hold the source across calls. A single string naming an existing file
or a rooted path can select a file. Give both text and a filename for
scratch code. Use the [split editor](../README.md#try-it) to put the
code and properties side by side.

For two revisions, use [`draw_diff(before, after)`](DIFF_PAIR.md).
It draws two editors with linked scrolling. Pass `mark=` to supply a
control or a different rendering for each visible change.

## Browse history

```python
from meltygui import Source, os_window
from meltygui.rust import draw_any, draw_diff, draw_editor

source = Source(draw_editor)


@os_window
def history():
    draw_any(source.history)
```

Use `draw_history(source)` from `meltygui.rust` for the same browser.
Pick a commit to see its change against the first parent, or choose
**Compare with disk** to edit the live file on the right. **Message**
shows the full commit text. Open the branch name to search local and
remote branches, tags and worktrees. The circular arrow rereads Git.
History follows the file's current path. A class or function filters
the list by its qualified name, including decorators. The diff still
shows the whole file. Renaming a file or definition starts a new history.

```python
# In ordinary Python
for revision in source.history:
    commit = revision.commit
    print(commit.id, commit.author, commit.date, commit.message, commit.parents)

# In a view
if source.history:
    draw_diff(source.history[0], source)
```

The sequence starts at the newest change to this file or definition.
Indexing and slicing return read-only Sources. Each has its own history
starting at that revision. `source.committed` is the current HEAD,
even if that commit touched another file. `source.launch` is the launch
snapshot. `source.commit` is None for disk and launch.

`source.branches["main"]`, `source.branches["origin/main"]` and
`source.tags["v1.0"]` give snapshots. `source.worktrees["experiment"]`
opens the corresponding live file in the worktree named by its directory.
Reading these collections or history starts background work. In a view,
check for entries before indexing. Collections start empty and wake their
readers on arrival. Outside a frame, reads wait. Use `source.history.loading`
and `source.history.error` to distinguish pending and failed reads.
Call `source.history.refresh()` for new commits and references. Previously
held snapshots stay pinned. A file outside Git has empty history and
reference collections.
## Read and edit properties

After loading, an action can update a value through a held branch.

```python
if "Knobs" in source:
    knobs = source["Knobs"]
    if "gain" in knobs:
        knobs["gain"] = 0.75
```

Use ordinary indexing, iteration, `get`, `items` and `len`. The first
frame can have no keys. A source stays truthy even when empty. A held
branch follows its key path across edits. Reads subscribe cached views.
Use the editor to add, rename or remove a statement. Assignment to
a missing key raises `KeyError`.

Literal tuples stay Python tuples. RGB and RGBA tuples with at least
one float get the regular picker. Replace the tuple to edit it.
Containers and calls can expose branches. Other expressions can appear
as code. `source.tree` exposes branch details such as `kind`, `span` and
`plain()`. `scope.key_path` locates the scope. `scope.file` is its full document.

## What gets written

| Edit | Persistence |
| --- | --- |
| File-backed Source edit | A splice updates the shared text. The I/O worker writes through to the file and coalesces pending versions. |
| Property edit through `Source(Dusk)` | The tree also updates the corresponding live class assignment and saved baseline. |
| Inspect or `derivatives()` edit of a numeric, Boolean or string class or module constant | `Source` writes the definition and the live value updates immediately, including without `@save`. |
| Inspect edit of a verified signature, decorator or body literal | Source writes the edit and the next call can use it [without recompiling](SOURCE_BINDINGS.md). Captured cells change in memory. |
| `draw_any(f)` on a Python function | Edits the running function in memory. Pass `Source(f)` explicitly to edit the text on disk. |
| `draw_any(Dusk)` or direct Python assignment | Changes the [live class](DESIGN.md#start-with-the-interfaces). Undecorated classes stay in memory. |
| `@save(to_code=True)` or `colors = save({...}, to_code=True)` | Checkpoint or clean exit writes changed literals over their previous locations. A competing edit to the same default is left alone and reported. |
| `colors = save({...})` | The dictionary is saved in `colors.pkl` beside the defining module. |
| Ordinary `@save` | Class values go into a pickle beside the module, or the path supplied to `@save`. A new field keeps its default. A broken store is set aside. |

`draw_any(Dusk)` shows inline expressions and nested calls just like
`draw_any(Source(Dusk))`. Editing an expression evaluates the assignment
again on the class. A local `@save` restores it while its definition
matches. With `@save(to_code=True)`, the checkpoint preserves the
surrounding code.
Source-backed saving writes the **defining file**, even for installed
packages. Declare each field once at class scope. Supported values include
simple literals, containers, enum members and dataclass objects. Unchanged
expressions stay intact. Editing an expression's value can turn it into
a literal. See [app_save.py](../meltygui/core/runtime/app_save.py).

A disk change, a tree edit and a Python hotswap are different operations.
The file worker tracks external changes on Linux and checks file stamps
before replacing a file. A standalone window need not have a host
running definition hotswap. Do not assume an arbitrary text edit has
executed. A launch snapshot and the code currently executing can differ.
`at="running"` is unavailable.

## Navigation and annotations

- Click the swatch beside an RGB or RGBA tuple or a hex string to open
  the [color picker](HDR_PORTABILITY.md#picker). Tuples can hold negative
  and above-white channels. Hex strings store one byte per channel.
  Click the literal itself to edit its text.
- Ctrl+F opens search. A caller can pass `search=` and use
  `state.pane.find(1)` or `find(-1)`. The pane also exposes jump,
  selection, focus and geometry.
- Ctrl+B follows a symbol to its definition or uses. Without `on_open`
  the editor opens an external location in a movable, resizable child
  popup. Escape closes the innermost popup. To route navigation yourself,
  pass a stable `on_open(path, line, column)` callback. Columns start at
  zero. `Source(path).jump(line, column)` directs editors on the file.
  Ctrl+Shift+B opens the external editor.
- Right-click a tinted scope or the highlight behind its name to
  [edit the original tint](SOURCE_BINDINGS.md#inspecting-a-drawing).
  A project reference can edit the defining file even when closed.
- Python sources supply analysis, spelling, tints and project symbols.
  Override specific inputs such as `errors=`, `imports=`, `marks=`,
  `tints=` and `roster=` when your app owns them. Pass stable objects
  between changes. Plain errors are pairs of line and message. Versioned
  findings follow splices. Breakpoints use statement sites.
- Keep a separate session per editor. Carets, scroll, folds and searches
  are local. Text and undo are shared. Cross-file uses may be incomplete
  during the first roster scan.

## Implementation and limits

The [view](../meltygui/view/common/editor_view.py) asks for rows near
the viewport. [Source](../meltygui/model/source_model.py) owns versions
and splices. The [Rust reader](../native/source/README.md) shares
unchanged chunks and publishes facts keyed by range or site. The newest
request wins. Its tolerant lexer can report false positives while a
file is incomplete or uses newer Python syntax. CPython checks syntax.

Avoid whole-file copies such as `source.text` in the frame loop. Use
versioned ranges, wake readers only when answers change and keep parsing
off the render thread. Check edits at chunk boundaries, edits while a
reading is in flight, changes to a held branch, rapid typing and an
intentional replacement during typing. See [focused tests](repo-map.md)
and [editor benchmarks](DEVELOPMENT.md#measure-the-workload).
