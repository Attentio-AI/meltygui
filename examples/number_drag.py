"""Drag a number, reverse at its bound, or type an exact value.

    .venv/bin/python examples/number_drag.py

Drag a field sideways past its bound and turn back: it leaves the bound the moment the pointer
does. Click a field, or double click a slider, to type a value; Enter takes it, Escape drops it.
The values are kept between runs in Numbers.pkl beside this file.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_float, draw_float_slider, draw_int, draw_int_slider

WIDE = 220.                      # lever: the width of each control


@save
class Numbers:
    gain = 1.0
    steps = 2
    mix = 0.5
    count = 3


def numbers():
    for label, field, view, bounds in (
            ('Float, -2 to 4, 0.01 per pixel', 'gain', draw_float, dict(min_value=-2.0, max_value=4.0, speed=.01)),
            ('Integer, -2 to 4, 1 per pixel', 'steps', draw_int, dict(min_value=-2, max_value=4, speed=1)),
            ('Float slider, -2 to 4', 'mix', draw_float_slider, dict(min_value=-2.0, max_value=4.0)),
            ('Integer slider, -2 to 4', 'count', draw_int_slider, dict(min_value=-2, max_value=4))):
        imgui.text(label)
        _, value = view(getattr(Numbers, field), width=WIDE, key=field, **bounds)
        setattr(Numbers, field, value)
        imgui.dummy(0., 6.)


if __name__ == '__main__':
    os_window(name='Number drag', width=420, height=300)(numbers)
