files_pane is the file browser of the MeltyGUI coding workspace experiment (/home/lukas/Desktop/meltygui-coding-workspace, a worktree). People use it to find a file in a project fast and open it in the editor beside it. Favor a practiced gesture over menus: type a few letters and press Enter, arrow through a tree, see which files are open. It must stay instant on a big tree (no blocking walks on the render thread, nothing running when idle) and keep its expand state, filter and scroll across restarts. It is a plain @gui view module; the workspace root composes it with code_pane and codex_chat. Follow the repo CLAUDE.md and docs/GUI_VIEW_GUIDE.md.

- `files_view.py`: `draw_files`, the view, its keys and drawing levers.
- `tree.py`: the shared listing per folder (walk, inotify watch) and `search`.
- `demo.py`: the browser beside an editor, `.venv/bin/python files_pane/demo.py [folder]`.
- `tests/`: GL host tests; run them on a desktop seat (`.venv/bin/pytest -q files_pane/tests`).