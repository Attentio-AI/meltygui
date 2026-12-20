"""Find a file, edit it and discuss it with Codex, side by side.

    .venv/bin/python examples/coding_workspace.py [folder]

Without a folder it opens a scratch copy of coding_workspace_sample in
examples/.coding_workspace/: edits write to that copy. The chat answers
with an offline local responder, so no prompt leaves the machine.

The three panes are modules with their own owners: files_pane, code_pane and
codex_chat. This file only wires their seams; change a pane in its module.
"""
import shutil
import sys
from pathlib import Path

from meltygui import columns, os_window, save

from code_pane import apply, context, draw_code, open_file
from codex_chat import draw_chat
from files_pane import draw_files

SAMPLE = Path(__file__).with_name('coding_workspace_sample')
SCRATCH = Path(__file__).with_name('.coding_workspace') / 'project'


def project():
    if len(sys.argv) > 1:
        return str(Path(sys.argv[1]).resolve())
    if not SCRATCH.exists():
        shutil.copytree(SAMPLE, SCRATCH)
    return str(SCRATCH.resolve())


ROOT = project()


@save
class CodingWorkspace:
    code = {'files': [], 'active': None}
    thread = []


# The panes compare non-primitive arguments by identity: build callbacks once, keep `opened` until it changes.
def open_at(path, line=None):
    open_file(CodingWorkspace.code, path, line)


def apply_back(ctx, text):
    return apply(CodingWorkspace.code, ctx, text)


opened = ()


def open_paths(files):
    global opened
    if opened != tuple(files):
        opened = tuple(files)
    return opened


@os_window
def coding_workspace(split: list):
    code = CodingWorkspace.code
    with columns(('files', 'code', 'chat'), sizes=split or (240, 640, 400),
                 mins=(120, 240, 260), padding=4) as panes:   # padding < 4 lets a divider press reach the editor too
        with panes.cell('files'):
            picked, path = draw_files(code.get('active'), root=ROOT, opened=open_paths(code.get('files', ())))
            if picked and path:
                open_at(path)
        with panes.cell('code'):
            draw_code(code)
        with panes.cell('chat'):
            draw_chat(CodingWorkspace.thread, context=context(code), on_open=open_at, on_apply=apply_back, root=ROOT)
        split[:] = panes.sizes()
