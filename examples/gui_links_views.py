"""Links between views that were written without them: the Style Studio's cards and form.

    .venv/bin/python examples/gui_links_views.py

`cards` and `form` come from style_scenes.py as they are. Both are called with the same
albums, and that is all the framework needs:

- Rest the pointer on a card: a ribbon runs to its form and to its row on the right.
- Rest it on a row of a form: the ribbon runs to the card that shows that record.
- Tick Favorite on a card, or edit a value: a band joins the row to the same key of
  `shipped`, the copy the records started from. That is the one line `relate(shipped, albums)`.
- Hold Alt to see every link in sight at once.
"""
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import style_scenes as scene  # noqa: E402

from meltygui import columns, os_window  # noqa: E402
from meltygui.rust import draw_any, relate  # noqa: E402

albums = {
    'Tides': {'Title': 'Low water', 'Artist': 'Linen', 'Year': 2023, 'Favorite': True, 'Color': (0.10, 0.45, 0.62)},
    'Signals': {'Title': 'Night radio', 'Artist': 'West End', 'Year': 2025, 'Favorite': False, 'Color': (0.82, 0.30, 0.20)},
    'Orbits': {'Title': 'Blue hour', 'Artist': 'Heliotrope', 'Year': 2024, 'Favorite': True, 'Color': (0.36, 0.30, 0.78)},
    'Field notes': {'Title': 'Soft focus', 'Artist': 'Nightjar', 'Year': 2026, 'Favorite': False, 'Color': (0.25, 0.60, 0.32)},
}
shipped = deepcopy(albums)
albums['Signals']['Year'] = 2026
albums['Orbits']['Title'] = 'Blue hours'
relate(shipped, albums)


@os_window(name='Links between plain views', app_id='meltygui-gui-links-views', width=1640, height=900)
def app(split: list):
    with columns(('cards', 'form', 'records', 'shipped'), sizes=split or (360, 420, 420, None)) as panes:
        with panes.cell('cards'):
            scene.cards(albums)
        with panes.cell('form'):
            scene.form(albums)
        with panes.cell('records'):
            draw_any(albums, expand=2)
        with panes.cell('shipped'):
            draw_any(shipped, expand=2, editable=False)
        split[:] = panes.sizes()
