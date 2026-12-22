"""A code diff as a style: two ordinary editors, and `style(link=links.diff)` around them.

    .venv/bin/python examples/links_diff.py

Both panes are real `draw_editor(source)` views on disposable files. Scroll either side, type
in either, fold a function, drag the divider: the ribbons are placed from where the rows are
in each frame. Blue is changed, green added, red removed. Take the `with style(...)` line away
and the app is the two editors it always was.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, links, os_window, style
from meltygui.rust import draw_editor

sample = Path(__file__).with_name('gui_editor_sample.py')
folder = Path(tempfile.mkdtemp(prefix='melty-links-diff-'))
before, after = folder / 'before.py', folder / 'after.py'
shutil.copyfile(sample, before)
text = sample.read_text()
text = text.replace('SCALE = 1.5', 'SCALE = 2.0').replace('amount=0.25', 'amount=0.5')
text = text.replace("    name: str = 'sunset'\n", "    name: str = 'sunset'\n    gamma: float = 2.2\n")
text = text.replace('def area(radius):\n    return math.pi * radius ** 2\n\n\n', '')
text = text.replace('def join(parts', 'def lerp(low, high, amount):\n    """Added on the right."""\n'
                    '    return low + (high - low) * amount\n\n\ndef join(parts')
text = text.replace('area(row + column)', '(row + column)')
after.write_text(text)
old, new = Source(before), Source(after)


@os_window(name='Diff as a style', app_id='meltygui-links-diff', width=1500, height=860)
def app(split: list):
    with style(link=links.diff):
        with columns(('before', 'after'), sizes=split or None) as panes:
            with panes.cell('before'):
                draw_editor(old)
            with panes.cell('after'):
                draw_editor(new)
            split[:] = panes.sizes()
