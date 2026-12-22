"""Run .venv/bin/python examples/desktop_renderer_swap.py and toggle the Preview slider."""
import os
from pathlib import Path

home = Path(__file__).resolve().parents[1] / 'build' / 'desktop_renderer_swap'
for folder in ('state', 'cache', 'config', 'data'):
    os.environ[f'XDG_{folder.upper()}_HOME'] = str(home / folder)
os.environ['MELTY_GLOBAL'] = str(home / 'global.json')

from meltygui import gui, imgui, os_window, style


@gui(height=None)
def steps(level: int):
    imgui.text(f'Level   {level}%')
    down = imgui.button('-5', 72, 30)
    imgui.same_line()
    up = imgui.button('+5', 72, 30)
    imgui.same_line()
    reset = imgui.button('Reset', 82, 30)
    value = 50 if reset else min(100, max(0, level + 5 * (up - down)))
    return value != level, value


@gui
def slider(level: int, width=0):
    imgui.text('Level')
    imgui.set_next_item_width(max(1, width - 16))
    return imgui.slider_int('##level', level, 0, 100, '%d%%')


@style(margin=4)
@os_window(name='Renderer swap', app_id='meltygui-swap-unified', width=300, height=162)
def app(level=50, sliding=False, draw_state=None):
    changed, sliding = imgui.checkbox('Preview slider', sliding)
    if changed:
        draw_state.sliding = sliding
    imgui.same_line()
    show = imgui.button('Show Preview')
    edited, level = steps(level)
    with style(margin=2, inside={steps: style(view=slider)} if sliding else {}):
        changed, level = steps(level, key='level', name='Preview', os_window=True,
                               initial={'width': 300, 'height': 124}, open_requested=show)
    if edited or changed:
        draw_state.level = level
