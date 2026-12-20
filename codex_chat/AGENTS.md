codex_chat is the Codex chat of the MeltyGUI coding workspace experiment (/home/lukas/Desktop/meltygui-coding-workspace, a worktree). People discuss the code they are looking at: the editor's current selection rides along as context, replies stream in, a file:line in a reply opens in the editor, and a code block can be applied back. The model behind it is a backend seam: the default is an offline local responder so the experiment never sends real prompts or touches accounts; a real Codex adapter may exist but is opt-in and never run in tests. Streaming happens on a worker that wakes its reader; the render thread never blocks. Transcripts persist across restarts. Follow the repo CLAUDE.md and docs/GUI_VIEW_GUIDE.md.

## The seam

    from codex_chat import draw_chat
    changed, Workspace.thread = draw_chat(Workspace.thread, context=ctx, on_open=open_at, on_apply=apply,
                                          root=project_folder)

- The thread is the caller's list of plain dicts, edited in place: `role`, `text`, and on a reply
  `done`, `stopped`, `error`, `model`, `context` (the attached lines), `applied`, `diffs`, `open`.
- `on_open(path, line)`, `on_apply(context, text)`: stable callables. `on_apply` gets an `Attached`
  (equal by value, rebuilt from the saved message) and may return the replaced text, or False to refuse.
- `backend=`: `Local()` (default, offline) or `codex_chat.codex.Codex()` (opt in, never run in tests).
- `root=`: a project folder. Run tests streams `<python> -m pytest -q` over it into a `role: 'tool'`
  message (`command`, `root`, `exit`); Stop, retire and exit end the process. The responder reads
  the last run when a question asks why something fails.

## Files

| File | Holds |
| --- | --- |
| chat_view.py | `draw_chat`, the log (scroll view, follow-the-end), one message, code blocks |
| layout.py | Wrapping, `path:line` links, fences, collapsing long messages (pure, no window) |
| stream.py | The reply worker: `run` appends and wakes once per batch, `take` on the render thread |
| local.py | The offline responder (ast over the selection, callers by file:line) |
| codex.py | The opt-in `codex exec --json` adapter |
| runner.py | `Tests(root)`: the pytest process behind Run tests (posix_spawn, killed at exit) |
| diff.py | Diff rows and marks for a block against the attached lines |
| context.py | `Attached`, `replace_lines`, `resolve` |
| demo.py | `.venv/bin/python codex_chat/demo.py`: state and a sample copy in `.melty/` |

Tests: `.venv/bin/pytest -q codex_chat/tests` on a reserved desktop (test_view.py needs a GL window).
The worker is driven by the tests (`Stream.start` is held), never by sleeps.
