"""Run .venv/bin/python examples/desktop_renderer_swap.py and edit either copy."""
import os
from pathlib import Path

if __name__ == '__main__':
    private = Path(__file__).resolve().parents[1] / '.essential' / 'swap-minimal'
    for folder in ('cache', 'config', 'state', 'data'):
        os.environ[f'XDG_{folder.upper()}_HOME'] = str(private / folder)
    os.environ['MELTY_GLOBAL'] = str(private / 'global.json')
    os.environ['MELTY_SHOW_FPS'] = '0'

from meltygui import gui, imgui, os_window, style


@gui(height=None)
def original(value: int):
    imgui.text(f'Count   {value}')
    down = imgui.button('Subtract', 104, 30)
    imgui.same_line()
    up = imgui.button('Add', 104, 30)
    return up or down, value + up - down


@gui(height=None)
def alternate(value: int):
    groups, extra = divmod(value, 12)
    imgui.text(f'{value}   =   {groups} dozen + {extra}')
    down = imgui.button('Remove 12', 104, 30)
    imgui.same_line()
    up = imgui.button('Add 12', 104, 30)
    return up or down, value + 12 * (up - down)


@os_window(name='Renderer swap', app_id='meltygui-swap-minimal', width=296, height=180)
def app(value=12, dozens=False, draw_state=None):
    changed, dozens = imgui.checkbox('Show dozens', dozens)
    if changed:
        draw_state.dozens = dozens
    imgui.same_line()
    show = imgui.button('Preview')
    with style(inside={original: style(view=alternate)} if dozens else {}):
        edited, value = original(value, key='inline')
        received, value = original(value, key='desktop', name='Preview', os_window=True,
                                   open_requested=show, initial={'width': 296, 'height': 140})
    return edited or received, value
