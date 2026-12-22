"""Links: ribbons between the things on screen that belong together.

    .venv/bin/python examples/gui_links.py

Two versions of one module in two real editors, and the properties of the new one. The only
line here about links is `relate(old, new)`. Everything else is three ordinary views.

- Between the editors, bands join the lines that changed (blue), were added (green) or removed
  (red). Scroll either side on its own, fold, type in either: the bands follow.
- Rest the pointer on a value in the properties, or on a literal in the new code: a ribbon runs
  to its other place. Drag the value and the ribbon stays on the literal as it changes.
- Middle click a value or a literal (or Alt and click) to follow it: the other view scrolls,
  unfolds or opens until its place shows.
- Hold Alt to see every link in sight at once.

The files are disposable copies: nothing here writes to the repository.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.rust import draw_any, draw_editor, relate

sample = Path(__file__).with_name('gui_editor_sample.py').read_text()
after = (sample
         .replace('SCALE = 1.5\n', 'SCALE = 2.0\n')
         .replace('ENABLED = True\n', 'ENABLED = True\nGLOW = 0.35\n')
         .replace("    name: str = 'sunset'\n    size: int = 4\n", "    name: str = 'dusk'\n    size: int = 6\n    gamma: float = 2.2\n")
         .replace('            shade = mix(base, 1.0, index / max(self.size - 1, 1))\n            result.append(round(shade, 3))\n',
                  '            amount = index / max(self.size - 1, 1)\n            result.append(round(mix(base, 1.0, amount) ** self.gamma, 3))\n'))
head, _, tail = after.partition('def area(radius):')
after = head + tail.partition('def table(')[1] + tail.partition('def table(')[2]

scratch = Path(tempfile.mkdtemp(prefix='melty-links-'))
shutil.copyfile(Path(__file__).with_name('gui_editor_sample.py'), scratch / 'before.py')
(scratch / 'after.py').write_text(after)
old, new = Source(scratch / 'before.py'), Source(scratch / 'after.py')
relate(old, new)


@os_window(name='Links', app_id='meltygui-gui-links', width=1720, height=920)
def app(split: list):
    with columns(('before', 'after', 'properties'), sizes=split or (640, 640, None)) as panes:
        with panes.cell('before'):
            draw_editor(old)
        with panes.cell('after'):
            draw_editor(new)
        with panes.cell('properties'):
            draw_any(new)
        split[:] = panes.sizes()
