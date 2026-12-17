"""Try the caller-first experiment from the worktree root.

    .venv/bin/python examples/caller_first_editor.py

Run a separate process with MELTY_EDIT=stock or MELTY_EDIT=result for the controls.
The fields edit strings. Both code panes share a scratch Source.
"""
import os

from meltygui import Source, columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_editor

os.environ.setdefault("MELTY_EDIT", "caller")
os.environ.setdefault("MELTY_BURST", "1")
EXPERIMENT = os.environ["MELTY_EDIT"]
SCRATCH = Source("LIMIT = 10\nREADY = True\n\n\ndef limit(x):\n    return min(x, LIMIT)\n")


@save
class Fields:
    keep = "keep"
    upper = "UPPER"


@gui(height=None)
def fields(input_value: type):
    imgui.text(f"String inputs    {EXPERIMENT}")
    changed, input_value.keep = draw_editor(input_value.keep, single_line=True, complete=False,
                                            name="keep", height=30)
    edited, value = draw_editor(input_value.upper, single_line=True, complete=False,
                                 name="upper", height=30)
    if edited:
        input_value.upper = value.upper()
    draw_editor("fixed", single_line=True, complete=False, name="fixed", height=30)
    imgui.text(f"Caller    {input_value.keep!r}    {input_value.upper!r}    'fixed'")
    return changed or edited, input_value


@os_window
def caller_first_editor():
    with rows(("strings", "document"), fixed=(160, None), padding=0) as frame:
        with frame.cell("strings"):
            fields(Fields)
        with frame.cell("document"), columns(("left", "right"), padding=6) as panes:
            for key in ("left", "right"):
                with panes.cell(key):
                    draw_editor(SCRATCH, key=key)
