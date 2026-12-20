"""Open a counter in a separate desktop window. Edit it from either side."""
import os
from pathlib import Path

from meltygui import gui, os_window
from meltygui.rust import draw_button


@gui
def counter(value: int):
    pressed, _ = draw_button(f'Count  {value}', height=36)
    return pressed, value + int(pressed)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1] / '.venv'
    for kind in ('STATE', 'CONFIG', 'CACHE'):
        os.environ[f'XDG_{kind}_HOME'] = str(root / kind.lower())

    @os_window(name='Counters', app_id='gui-native-previews', width=360, height=150)
    def app(count=0, opened=False, draw_state=None, cache=None):
        def close(surface):
            draw_state.opened = False
            cache.invalidate(app)

        _, count = counter(count, name='Here')
        pressed, _ = draw_button('Raise window' if opened else 'Open window', top=40, height=36)
        if pressed or opened:
            draw_state.opened = True
            _, count = counter(count, name='Counter', os_window=True, on_close=close,
                               open_requested=pressed, initial={'width': 280, 'height': 110})
        draw_state.count = count
