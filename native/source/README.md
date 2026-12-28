# The Rust Source reader

[Using Source](../../docs/NATIVE_EDITOR.md) covers the public interface.
From the project root run `.venv/bin/python tools/build_native.py source` after
native edits and restart the consuming process. The extension uses
Python's stable ABI from 3.11. See [setup](../../docs/DEVELOPMENT.md#setup).

## Layout

All paths below are under `src/`.

| Module | Responsibility |
| --- | --- |
| `store.rs` | Shared chunks of 32 lines, stable keys, stamps, snapshots and splices |
| `scan.rs`, `colour.rs` | Tolerant line lexing, triple-quote state, f-string fields and color runs |
| `bind.rs`, `call.rs` | Bindings, calls and argument checks |
| `layout.rs` | Statement, argument and read spans for one drawing function |
| `facts.rs` | Merge chunk facts into definitions, scopes, findings, tints and sites |
| `tree.rs` | Key paths, values and spans shared by top-level statement |
| `rows.rs` | Per-editor folds, search hits and row mapping |
| `roster.rs` | Per-project module index, definitions and uses |
| `file.rs` | Background loads, atomic replacement, stamps and Linux file watching |
| `lib.rs` | Python classes, reader, wake handles and retirement |

## Rules

Return rows by range or key. Keep the parser replaceable. The lexer
accepts incomplete input. CPython's `compile` judges syntax. Cache
local facts with their chunk. Reuse statement parts when numbering and
chunks agree. Keep the cost of editing a line local.

The reading thread runs no Python. Wake via a native handle. A job
holds no `Py<PyAny>`. Before releasing the interpreter, clone the needed
data and drop the `PyRef`. Holding a borrow across `allow_threads` can
make the next splice fail. Retire the last `Arc<Facts>` off the render
thread because dropping it can cost the size of the file.

## Adding a fact

1. Collect it in `Facts::read` (or answer it from the chunk caches by line).
2. Give the native `Source` a method that returns it (`lib.rs`), by line range.
3. Give `Source` in `meltygui/model/source_model.py` a method or property.
4. Add a differential test against the Python code it replaces.

## Known bugs and limits

The lexer can misread newer Python type parameters and string forms.
Check edits spanning continuations and chunk ends, long non-ASCII input,
deletion through EOF, simultaneous readers, out-of-order results and
worker shutdown. Large top-level statements can still make a tree
edit expensive. Disk following uses Linux inotify. See
[test_source.py](../../tests/test_source.py), [file tests](../../tests/test_source_file.py)
and [tree tests](../../tests/test_source_tree.py).
