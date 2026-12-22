"""What the small link pass loses: a place that is not in sight.

    .venv/bin/python examples/links_lost_hidden.py

Scroll the editor down until `first` and `second` leave its top. Then, on the Minimum tab:
1. Hover `first` or `second` in the collection: no link, their literals are above the editor's top.
2. Hover a literal of `Deep` in the code (`alpha = 0.25`): no link, its branch is closed on the right.
On the Follow tab (the bonus, the cheap direction):
1. The same rows now reach a tick on the editor's top edge. Middle click the row: the editor goes there.
2. Still nothing. Going from code to a row that is not drawn needs the reverse lookup (pointer to
   key path) and the row of a key the collection never declared: what the 662-line prototype paid for.
"""
from meltygui import Source, columns, os_window, rows
from meltygui.core.rendering import links
from meltygui.rust import draw_any, draw_editor, draw_tabs

TEXT = ('first = 1.5\nsecond = 2\n' + '\n' * 40 + 'third = 3.5\nfourth = True\n\n\nclass Deep:\n    alpha = 0.25\n    beta = 8\n'
        + '\n' * 40)
source = Source(TEXT, 'hidden.py')


@os_window(name='Lost: places out of sight', app_id='meltygui-links-lost-hidden', width=1100, height=520)
def app(split: list):
    with rows(('tools', 'body'), fixed=(34, None), padding=0) as frame:
        with frame.cell('tools'):
            _, mode = draw_tabs('Follow' if links.FOLLOW else 'Minimum', options=('Minimum', 'Follow'), left=5, top=2, height=30)
            links.FOLLOW = mode == 'Follow'
        with frame.cell('body'):
            with columns(('code', 'fields'), sizes=split or (640, None)) as panes:
                with panes.cell('code'):
                    draw_editor(source)
                with panes.cell('fields'):
                    draw_any(source)
                split[:] = panes.sizes()
