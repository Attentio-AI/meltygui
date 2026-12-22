"""An app's own controls beside the code that holds their values.

    .venv/bin/python examples/links_controls.py

`panel` is ordinary app code: `draw_float(Knobs.gain)`, `draw_int(Knobs.steps)`. Nothing in it
names a link. The call is read where it is written, so the field drawn for `Knobs.gain` is the
literal `gain = 0.5` in the editor (core/rendering/places.py). Move over a field or a literal,
drag a number, type in the code. Hold Alt or the middle button over a field to bring its line
level with it.

`Knobs` lives in a disposable module, so the edits go to a temporary file.
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_bool, draw_editor, draw_float, draw_int

path = Path(tempfile.mkdtemp(prefix="melty-links-controls-")) / "knobs.py"
path.write_text('''"""Settings of a small synth voice."""


class Knobs:
    gain = 0.5
    detune = 0.5
    steps = 12
    voices = 12
    enabled = True


def level(sample):
    """What the voice plays a sample at."""
    return sample * Knobs.gain if Knobs.enabled else 0.0
''')
spec = importlib.util.spec_from_file_location("knobs", path)
knobs = sys.modules["knobs"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(knobs)
Knobs = knobs.Knobs
source = Source(Knobs)


@gui(height=None)
def panel():
    """The app's own fields, in its own order and under its own labels."""
    imgui.text("Voices")
    edited, value = draw_int(Knobs.voices, width=160)
    if edited:
        source["voices"] = value
    imgui.text("Loudness")
    edited, value = draw_float(Knobs.gain, width=160)
    if edited:
        source["gain"] = value
    imgui.text("Spread")
    edited, value = draw_float(Knobs.detune, width=160)
    if edited:
        source["detune"] = value
    imgui.text("Playing")
    edited, value = draw_bool(Knobs.enabled, width=160)
    if edited:
        source["enabled"] = value


@os_window(name="Controls and their code", app_id="meltygui-links-controls", width=1100, height=560)
def app(split: list):
    with columns(("code", "panel"), sizes=split or (760, None)) as panes:
        with panes.cell("code"):
            draw_editor(source)
        with panes.cell("panel"):
            panel()
        split[:] = panes.sizes()
