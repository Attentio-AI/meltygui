"""Two editors on two versions of one file, joined by the diff between them.

    .venv/bin/python examples/gui_diff_ribbons.py

The comparison is one value, `Diff(before, after)`. Nothing draws it: the views that show its two
sides have its edits drawn between them for as long as it lives (meltygui/model/link_model.py).
Both sides are disposable copies, scroll on their own and can be typed into.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.model.link_model import Diff
from meltygui.rust import draw_editor

sample = Path(__file__).with_name('gui_editor_sample.py')
scratch = Path(tempfile.mkdtemp(prefix='melty-diff-ribbons-'))
shutil.copyfile(sample, scratch / 'before.py')

# The second version: a change inside a line, lines changed, lines removed, lines added.
EDITS = (
    ('SCALE = 1.5\n', 'SCALE = 2.25\n'),
    ("WARM = '#e0703a'\n", "WARM = '#e0703a'\nCOOL = '#3a9be0'\nMUTED = '#59606b'\n"),
    ('def styled(tint):\n    """A decorator carrying a tint, as Melty views do."""\n    return lambda function: function\n\n\n', ''),
    ('@styled(tint=(0.2, 0.5, 0.9))\n', ''),
    ('    if amount < 0.0:\n        amount = 0.0\n    elif amount > 1.0:\n        amount = 1.0\n',
     '    amount = min(max(amount, 0.0), 1.0)\n'),
    ("    name: str = 'sunset'\n", "    name: str = 'dusk'\n"),
    ('def area(radius):\n', 'def perimeter(radius):\n    return 2 * math.pi * radius\n\n\ndef area(radius):\n'),
    ('    mean = total / len(shades)\n', '    mean = total / max(len(shades), 1)\n'),
)
text = sample.read_text()
for old, new in EDITS:
    assert old in text, old
    text = text.replace(old, new, 1)
(scratch / 'after.py').write_text(text)

before, after = Source(scratch / 'before.py'), Source(scratch / 'after.py')
diff = Diff(before, after)


@os_window(name='Diff as data', app_id='meltygui-gui-diff-ribbons', width=1480, height=860)
def app(split: list):
    with columns(('before', 'after'), sizes=split or None) as panes:
        with panes.cell('before'):
            draw_editor(before)
        with panes.cell('after'):
            draw_editor(after)
        split[:] = panes.sizes()
