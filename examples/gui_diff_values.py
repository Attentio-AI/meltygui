"""Two collections drawn by draw_any, joined by what differs between them.

    .venv/bin/python examples/gui_diff_values.py

The same `Diff` that joins two editors (gui_diff_ribbons.py) joins two dicts: a changed value, a key
only one side has (its insertion point on the other), an item moved in a list. Neither pane is told.
Drag a number on either side: the comparison follows. Close a branch: its changes gather on its row.
"""
from meltygui import columns, os_window
from meltygui.model.link_model import Diff
from meltygui.rust import draw_any

before = {
    'gain': 0.5, 'steps': 12, 'enabled': True, 'tint': (0.9, 0.45, 0.15),
    'filter': {'kind': 'lowpass', 'cutoff': 800.0, 'order': 4},
    'legacy': 'yes',
    'tags': ['warm', 'slow', 'wide'],
    'name': 'sunset',
}
after = {
    'gain': 0.75, 'steps': 12, 'enabled': False, 'tint': (0.9, 0.45, 0.15),
    'filter': {'kind': 'lowpass', 'cutoff': 1200.0, 'resonance': 0.3, 'order': 4},
    'tags': ['warm', 'wide', 'bright'],
    'name': 'sunset',
    'seed': 7,
}
diff = Diff(before, after)


@os_window(name='Diff of two values', app_id='meltygui-gui-diff-values', width=900, height=560)
def app(split: list):
    with columns(('before', 'after'), sizes=split or None) as panes:
        with panes.cell('before'):
            draw_any(before, expand=2)
        with panes.cell('after'):
            draw_any(after, expand=2)
        split[:] = panes.sizes()
