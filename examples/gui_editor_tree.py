"""One source in two panes with draw_editor(source) and draw_any(source).

    .venv/bin/python examples/gui_editor_tree.py [file.py]

The example edits a disposable copy of the requested file or gui_editor_sample.py.
Drag a number in the right pane and watch its literal change on the left.
Rename a field in the editor and watch the right pane follow.
"""
import shutil
import sys
import tempfile
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.rust import draw_any, draw_editor

sample = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("gui_editor_sample.py")
scratch = Path(tempfile.mkdtemp(prefix="melty-editor-tree-")) / sample.name
shutil.copyfile(sample, scratch)
source = Source(scratch)


@os_window(name="Source and its tree", app_id="meltygui-gui-editor-tree", width=1360, height=840)
def app(draw_state=None):
    # Use widths saved by earlier versions as starting sizes.
    widths = draw_state.get("split") or (790, ...)
    code, properties = columns(*widths)
    with code:
        draw_editor(source)
    with properties:
        draw_any(source)
