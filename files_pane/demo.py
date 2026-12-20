"""The file browser beside an editor, on a private copy of the sample project.

    .venv/bin/python files_pane/demo.py [folder]

Click the tree, type a few letters and press Enter. The tabs above the editor are the open files:
their dots show in the tree, and picking a tab shows its file there.
Without a folder it browses files_pane/.melty/sample, a copy of the sample; delete it to start over.
"""
import os
import shutil
import sys

from meltygui import Source, columns, os_window, rows, save
from meltygui.rust import draw_editor, draw_tabs

from files_pane import draw_files

HERE = os.path.dirname(os.path.abspath(__file__))
PRIVATE = os.path.join(HERE, '.melty')
SAMPLE = os.path.join(PRIVATE, 'sample')
if not os.path.isdir(SAMPLE):
    shutil.copytree(os.path.join(HERE, '..', 'examples', 'coding_workspace_sample'), SAMPLE,
                    ignore=shutil.ignore_patterns('__pycache__'))

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else SAMPLE
sources = {}


@save(os.path.join(PRIVATE, 'demo.pkl'))
class Demo:
    selected = None
    opened = []
    split = []


def files_demo():
    with columns(('files', 'code'), sizes=Demo.split or (300, None), padding=0) as panes:
        with panes.cell('files'):
            changed, path = draw_files(Demo.selected, root=ROOT, opened=tuple(Demo.opened))
            if changed:
                Demo.selected = path
                if path not in Demo.opened:
                    Demo.opened = [*Demo.opened, path]
        with panes.cell('code'):
            with rows(('tabs', 'editor'), fixed=(30, None), padding=0) as stack:
                with stack.cell('tabs'):
                    picked, tab = draw_tabs(Demo.selected, options=Demo.opened, label=os.path.basename)
                    if picked:
                        Demo.selected = tab
                with stack.cell('editor'):
                    if Demo.selected and os.path.isfile(Demo.selected):
                        source = sources.get(Demo.selected) or sources.setdefault(Demo.selected, Source(Demo.selected))
                        draw_editor(source, key=Demo.selected)
        sizes = list(panes.sizes())
        if sizes != Demo.split:
            Demo.split = sizes


if __name__ == '__main__':
    os_window(files_demo, name='Files', app_id='meltygui-files-pane-demo', width=1100, height=700)
