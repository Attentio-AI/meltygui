"""Wheel on the graph to adjust the selected value. Wheel on a button to adjust just that
value, or click it to reset. The graph and the standard buttons know nothing about the wheel."""
from math import sin, tau

from meltygui import columns, gui, imgui, os_window, rows
from meltygui.rust import draw_button, draw_tabs

MODES = ('Cycles', 'Gain', 'Phase', 'Off')
DEFAULT = (2., .75, 0.)
STEP = (.125, .05, 5.)


@gui(listen=())
def wave(values: tuple, width=0., height=0.):
    cycles, gain, phase = values
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0, 0, width, height, (.012, .019, .032, 1.))
    for i in range(1, 16):
        x = width * i / 16
        ink.add_line(x, 0, x, height, (.045, .065, .09, 1.))
    for i in range(1, 8):
        y = height * i / 8
        ink.add_line(0, y, width, y, (.09, .15, .18, 1.) if i == 4 else (.045, .065, .09, 1.))

    n = max(1, int(width / 2))
    for frequency, amplitude, angle, color in (
        (*DEFAULT, (.24, .34, .46, 1.)), (cycles, gain, phase, (.16, 1.2, .83, 1.))
    ):
        previous = None
        for i in range(n + 1):
            t = i / n
            point = width * t, height * (.5 - .5 * amplitude * sin(tau * (frequency * t + angle / 360)))
            if previous is not None:
                ink.add_line(*previous, *point, color, 2.)
            previous = point


@gui
def scope(mode='Cycles', values=DEFAULT, draw_state=None):
    def adjust(i):
        def move(dy):
            updated = list(draw_state.values)
            updated[i] -= dy * STEP[i] / 40
            draw_state.values = tuple(updated)
            return True
        return move

    options, graph, buttons = rows(('mode', 'graph', 'controls'), fixed=(38, None, 44), padding=0)
    with buttons:
        for i, (label, pane) in enumerate(zip(MODES, columns(3, padding=2))):
            with pane:
                reset, _ = draw_button(f'Reset {label.lower()}', key=label, on_scroll=adjust(i), height=1e8)
                if reset:
                    values = values[:i] + (DEFAULT[i],) + values[i + 1:]
                    draw_state.values = values
    with options:
        tabs = {f'Cycles  {values[0]:.3f}': 'Cycles', f'Gain  {values[1]:.3f}': 'Gain',
                f'Phase  {values[2]:.1f}': 'Phase', 'Off': 'Off'}
        _, draw_state.mode = draw_tabs(mode, options=tabs, height=36)
    with graph:
        wave(values, on_scroll=None if mode == 'Off' else adjust(MODES.index(mode)))


if __name__ == '__main__':
    @os_window(name='Wheel control', app_id='meltygui-scroll-wave', width=820, height=430, min_width=465, min_height=200)
    def controls():
        scope()
