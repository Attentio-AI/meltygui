"""Two versions of one file in two real editors, their changed lines joined by ribbons.

    .venv/bin/python examples/links_diff.py

Nothing here asks for the ribbons. Two texts on one window that share most of their lines are
paired by their diff (model/diff_model.py), and each editor says where it shows a line
(core/rendering/places.py). Scroll either side, fold a def, drag the divider, type in either
editor: the ribbons are drawn from the frame's own layout. Hold Alt and move over one side
to bring the same lines of the other to the pointer.

Both files are disposable copies of gui_editor_sample.py.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.rust import draw_editor

sample = Path(__file__).with_name("gui_editor_sample.py")
folder = Path(tempfile.mkdtemp(prefix="melty-links-diff-"))
before, after = folder / "before" / sample.name, folder / "after" / sample.name
before.parent.mkdir()
after.parent.mkdir()
shutil.copyfile(sample, before)
text = sample.read_text()
# A change, an addition and a deletion, far enough apart to scroll between.
text = text.replace("SCALE = 1.5", "SCALE = 2.0").replace("amount=0.25", "amount=0.5")
text = text.replace("    return low + (high - low) * amount\n",
                    "    return low + (high - low) * amount\n\n\n"
                    "def clamp(value, low=0.0, high=1.0):\n"
                    '    """Keep a number inside a range."""\n'
                    "    return min(max(value, low), high)\n")
text = text.replace("    def describe(self):\n        return f'{self.name}: {len(self.shades())} shades'\n", "")
text = text.replace("    label = palette.describe()\n", "    label = f'{palette.name}: {len(shades)}'\n")
after.write_text(text)
old, new = Source(before), Source(after)


@os_window(name="Two versions", app_id="meltygui-links-diff", width=1500, height=900)
def app(split: list):
    with columns(("old", "new"), sizes=split or None) as panes:
        with panes.cell("old"):
            draw_editor(old, name="old")
        with panes.cell("new"):
            draw_editor(new, name="new")
        split[:] = panes.sizes()
