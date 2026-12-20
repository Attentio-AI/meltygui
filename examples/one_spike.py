"""Give all three plots the same spike. Toggle its step or change the window width."""
from functools import lru_cache

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_curves, draw_overview, draw_sparkline

@save
class Signal:
    step = 601
    cursor = 330


@lru_cache(maxsize=2)
def sample(at):
    return {'Spike': tuple(float(i == at) for i in range(1201))}


@gui
def switch(input_value: int):
    pressed, _ = draw_button('Move spike by one', width=None)
    step = 1201 - input_value if pressed else input_value
    imgui.same_line(spacing=18.)
    imgui.text(f'Step {step}    1,201 samples')
    return pressed, step


@os_window(name='One spike, three views', width=800, height=460, min_width=520, min_height=350)
def one_spike():
    with rows(('position', 'picker', 'brush', 'trace'), fixed=(46., None, None, None), padding=8.) as stack:
        with stack.cell('position'):
            _, Signal.step = switch(Signal.step)
        runs = sample(Signal.step)
        for name, label in (('picker', 'Picker'), ('brush', 'Brush'), ('trace', 'Trace')):
            with stack.cell(name):
                with columns(('label', 'signal'), key=name, fixed=(128., None), padding=6.) as pair:
                    with pair.cell('label'):
                        imgui.text(label)
                    with pair.cell('signal'):
                        if name == 'picker':
                            draw_sparkline(runs['Spike'], bounds=(0., 1.), height=1e8)
                        elif name == 'brush':
                            draw_overview(runs)
                        else:
                            _, Signal.cursor = draw_curves(Signal.cursor, series=runs)
