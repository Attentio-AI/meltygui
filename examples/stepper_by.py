"""Trial: a stepper whose step comes from the call, next to the public one (examples/stepper.py).

    .venv/bin/python examples/stepper_by.py

Three rows edit one number (`Coarse.count`, kept in Coarse.pkl beside this file): the public
`draw_stepper` by 1, and the local `stepper_by` by 10 and by 100. Each shows what the others set.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_int, draw_stepper

PAD = 8.0                       # space around the rows
GAP = 4.0                       # space between the controls of a row


@save
class Coarse:
    count = 0


@gui(listen=(), height=None)
def stepper_by(input_value: int = 0, step=1, width=0.0, height=0.0):
    """`draw_stepper` with the step passed in."""
    down, _ = draw_button(f'-{step}', name='down', width=None)
    imgui.same_line(spacing=GAP)
    up, _ = draw_button(f'+{step}', name='up', width=None)
    imgui.same_line(spacing=GAP)
    edited, value = draw_int(input_value, name='value')
    if down:
        value -= step
    if up:
        value += step
    return value != input_value, value


def coarse():
    imgui.set_cursor_pos((PAD, PAD))
    changed, Coarse.count = draw_stepper(Coarse.count, name='fine', width=260.0)
    for step in (10, 100):
        imgui.set_cursor_pos_x(PAD)
        changed, Coarse.count = stepper_by(Coarse.count, step, key=step, width=260.0)


if __name__ == '__main__':
    os_window(min_width=280, min_height=100, use_cache=False)(coarse)
