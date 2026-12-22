"""Run .venv/bin/python examples/desktop_renderer_swap.py and undo an edit after a swap."""
import os
from pathlib import Path

private = Path(__file__).resolve().parents[1] / 'build' / 'swap-identity'
for folder in ('state', 'cache', 'config', 'data'):
    os.environ[f'XDG_{folder.upper()}_HOME'] = str(private / folder)
os.environ['MELTY_GLOBAL'] = str(private / 'global.json')

from meltygui import gui, imgui, os_window, style


def history(value, new, previous, redo, state):
    if previous is not None:
        action = 'Redo' if redo else 'Undo'
        if imgui.button(f'{action} to {previous}', 204, 28):
            state.previous, state.redo = value, not redo
            return True, previous
    if value != new:
        state.previous, state.redo = value, False
        return True, new
    return False, value


@gui
def steps(value: int, previous=None, redo=False, draw_state=None):
    imgui.text(f'Steps      {value}')
    down = imgui.button('-1', 96, 32)
    imgui.same_line()
    up = imgui.button('+1', 96, 32)
    return history(value, value + up - down, previous, redo, draw_state)


@style(background=(-.04, .09, .05))
@gui
def jumps(value: int, previous=None, redo=False, draw_state=None):
    imgui.text(f'Jumps      {value}')
    down = imgui.button('-10', 96, 32)
    imgui.same_line()
    up = imgui.button('+10', 96, 32)
    return history(value, value + 10 * (up - down), previous, redo, draw_state)


@style(margin=4)
@os_window(name='Renderer swap', app_id='meltygui-swap-identity', width=280, height=158)
def app(a=3, b=18, jump_a=False, jump_b=False, draw_state=None):
    for key, value, jump in (('a', a, jump_a), ('b', b, jump_b)):
        name = f'Preview {key.upper()}'
        show = imgui.button(name, 94, 30)
        imgui.same_line()
        changed, jump = imgui.checkbox(f'Jumps##{key}', jump)
        if changed:
            setattr(draw_state, f'jump_{key}', jump)
        with style(inside={steps: style(view=jumps)} if jump else {}):
            edited, value = steps(value, key=key, name=name, os_window=True, open_requested=show,
                                  initial={'width': 232, 'height': 150})
        if edited:
            setattr(draw_state, key, value)
        imgui.same_line()
        imgui.text(f'   {value}')
