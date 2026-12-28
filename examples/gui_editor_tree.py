"""Drag SCALE on the right or rename it on the left. Pass a Python path to edit a copy."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from meltygui import Source, columns, os_window
from meltygui.rust import draw_any, draw_editor

sample = """STEPS = 12
SCALE = 1.5
ACCENT = (0.2, 0.55, 1.2)


def position(step):
    return step * SCALE / STEPS
"""

scratch = TemporaryDirectory(prefix="melty-editor-")
source = Source(Path(scratch.name) / "settings.py")
source.text = Source(Path(sys.argv[1])).text if len(sys.argv) > 1 else sample


@os_window
def settings(draw_state=None):
    split = draw_state.get("split") or (2,)
    code, properties = columns(*split, mins=(220, 200))
    with code:
        draw_editor(source)
    with properties:
        draw_any(source)
