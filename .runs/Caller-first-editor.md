# Can a view return a value without adopting it as its next input?

December 16, 2026. Isolated experiment in `~/Desktop/meltygui-caller-first`.

**Yes for a synchronous caller. Keep the current runtime for now.**
The hardest case is an editor receiving an old string while another key is arriving.
The same string can be a delayed acceptance or a deliberate replacement.

## Try it

From the worktree root, run each line separately.

```sh
.venv/bin/python examples/caller_first_editor.py
MELTY_EDIT=stock .venv/bin/python examples/caller_first_editor.py
MELTY_EDIT=result .venv/bin/python examples/caller_first_editor.py
MELTY_BURST=0 .venv/bin/python examples/caller_first_editor.py
```

The first field accepts edits, the second uppercases them, and the third
keeps passing the literal `fixed`. Replace a selection, type quickly and undo.
Below them, both editors show one in-memory `Source`. Edit the number on
the first line, then undo in the other pane. The document is scratch data.

## What happened

Start a string field at `x`. Send one character per host frame, in order
`a`, `b`, `c`, `d`. A one-frame delay means the next frame still supplies
the previous value and the following frame supplies the first reply.

| Experiment | Immediate acceptance | One frame late | Two frames late |
| --- | --- | --- | --- |
| Current runtime | xabcd | xabcd | xabcd |
| Remove automatic replacement alone | xd | Not measured | Not measured |
| Ask the caller first, keep the document on repeated input | xabcd | xabd | xad |
| Also recognize previous text from the same burst | xabcd | xabcd | xabcd |

The last two variants are successive revisions. The demo runs the last one
by default. With `MELTY_BURST=0` it asks the caller first without the editor
and shared-value adjustments. The fixed field then offers `xa`, `xb`,
`xc`, `xd` for an initial `x`, instead of accumulating the typed characters.

One replacement test passed `zz` just as `b` arrived after `xa`. The current
editor returned `xab`. The final experiment returned `zzb`.

**Counterexample.** Pass `x` with key A, `x` with B and `xa` with C. The editor
returned `xa`, `xab`, `xabc`. That is right if `xa` is a late response, wrong if
the caller intentionally reverted to `xa` and expected `xac`. Remembering
old strings also retains potentially large intermediate values. Both builds
can briefly show older text after typing stops while a slow caller catches up.

## How it works

- In `native/gui_prototype/src/retained.rs` the experiment keeps a delivered
  result separate from the argument. The next input pass asks the cached
  caller to declare the edited view again. Unchanged scalar presses are
  exempt so a title button does not reopen its menu.
- In `meltygui/core/rendering/retained_gui_prototype.py` this prototype
  postpones the early flush on a frame that owes an answer. This is broader
  than necessary. It also defers invalidation of other views of the same
  object that already ran. This removed the observed duplicate execution
  when two editors shared a Source.
- In `meltygui/view/common/editor_view.py` the editor retains its document
  through continuous typing and deletion. It recognizes previous text
  from that burst using `Editor.unanswered` in `meltygui/editor/editor.py`.
  Inline edits use the automatic follow-up. The previous immediate extra
  execution could reload the old string before the caller received the
  new one and undo a number drag.

## Evidence

Native Wayland and hidden GLFW/OpenGL runs on an RTX 4090. In a private
copy of the widget designs with both manual wakes removed, the radio dot
and both tab strips followed selections. Two Run picks fired twice and
File → Recent selected the requested path.

| Checks | Current | Experiment |
| --- | --- | --- |
| New focused tests in `tests/test_caller_first.py` | 14/19 | 19/19 in 1.09 s |
| Existing immediate-mode, retained, value and editor checks | 251/252 | 230/252 |
| Additional file, find, hint, lookup and Source checks | 39/39 | 39/39 |

The same existing inline-color test failed in both builds. Both also
emitted an intermittent NativeState destruction warning on a worker
thread. The experiment has 21 additional failures. Six cover rapid edits
to a static value, twelve protect a delayed caller against flicker, two
inspect the live state before acknowledgement, and one protects an edit
against a stale argument. These failures are reasons to keep investigating.

Three interleaved 48-frame runs per mode, one parent with 512 children,
gave median full redraw times of 3.48 ms for stock and 3.72 ms for the
experiment. Unchanged frames were 0.165 ms for both. In a separate
100-character field check, median host CPU time was 0.291 and 0.288 ms.
Both ran once per typed frame with zero duplicate frames and zero body
runs across eight idle frames. This measures host work, not input to
display latency. No Metal measurements.

To repeat the focused checks with the prepared build on an agent desktop:

```sh
MELTY_EDIT=caller MELTY_BURST=1 .venv/bin/pytest -q tests/test_caller_first.py
MELTY_EDIT=stock .venv/bin/pytest -q tests/test_caller_first.py
```

## Recommendation

Keep actions out of future inputs. Treat caller acknowledgement and edit
continuity as separate questions. Test whether the ordinary synchronous
path can confirm immediately while explicitly delayed models track which
edit they have accepted. Avoid making every widget store text history.
