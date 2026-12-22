"""Links: two revisions of one file in two editors, with a ribbon for every change.

    .venv/bin/python examples/gui_links_diff.py [file.py]

Left is the file as it is, read only. Right is a disposable copy with a few edits: type in it and
the ribbons follow. Blue is a change, green an addition, red a deletion. Scroll either side.
The whole feature is the `link` call: a token that names lines of both texts, which both editors find.
"""
import difflib
import sys
import tempfile
from pathlib import Path

from meltygui import Source, columns, os_window
from meltygui.rust import draw_editor, link

sample = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('gui_editor_sample.py')
lines = sample.read_text().splitlines(keepends=True)
revised = lines[:13] + ['SCALE = 2.5\n'] + lines[14:20] + ['# A line the revision adds.\n', 'EXTRA = (1, 2, 3)\n'] + lines[20:26] + lines[33:]
scratch = Path(tempfile.mkdtemp(prefix='melty-links-diff-')) / sample.name
scratch.write_text(''.join(revised))
old, new = Source(''.join(lines), str(sample)), Source(scratch)
COLORS = {'replace': (.35, .6, 1.), 'insert': (.3, .8, .4), 'delete': (.95, .4, .35)}


@os_window(name='Two revisions', app_id='meltygui-gui-links-diff', width=1500, height=840)
def app(split: list):
    with columns(('old', 'between', 'new'), sizes=split if len(split) == 3 else (700, 70, None)) as panes:
        with panes.cell('old'):
            draw_editor(old, editable=False)
        with panes.cell('new'):
            draw_editor(new)
        split[:] = panes.sizes()
    len(new)        # reading the tree runs this view again when the text was edited
    before, after = old.text.splitlines(), new.text.splitlines()
    for kind, a, b, c, d in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if kind != 'equal':
            link(((old, range(a, b)), (new, range(c, d))), (), COLORS[kind])
