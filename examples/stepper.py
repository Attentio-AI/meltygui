"""A stepper and two views that correct it.

    .venv/bin/python examples/stepper.py

`Tally.count` (a `@save` class, kept in Tally.pkl beside this file) is drawn by `draw_stepper`:
press -1 or +1, drag the number sideways or click it to type one. The row under it edits the
same number with a plain `draw_int` and a Zero button: whatever they set, the stepper shows.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_button, draw_int, draw_stepper

PAD = 8.0                       # space around and between the rows


@save
class Tally:
    count = 0


def tally():
    imgui.set_cursor_pos((PAD, PAD))
    changed, Tally.count = draw_stepper(Tally.count, name='stepper', width=240.0)
    imgui.set_cursor_pos_x(PAD)
    zero, _ = draw_button('Zero', name='zero', width=None)
    imgui.same_line(spacing=4.0)
    edited, count = draw_int(Tally.count, name='other', width=180.0)
    if zero:
        Tally.count = 0
    elif edited:
        Tally.count = count


if __name__ == '__main__':
    os_window(min_width=260, min_height=80, use_cache=False)(tally)
