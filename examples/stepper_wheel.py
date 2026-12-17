"""A trial beside examples/stepper.py: the wheel over a stepper steps it, one per notch.

    .venv/bin/python examples/stepper_wheel.py

The top row is `draw_stepper` inside `wheeled`, a view of this file that adds the wheel. The row
under it is the plain stepper, for comparison. Both edit `Counter.count`.
"""
from meltygui import gui, os_window, save
from meltygui.rust import draw_stepper
from meltygui.view.common.value_view import row

PAD = 12.0


@save
class Counter:
    """Kept between runs in Counter.pkl."""
    count = 0


@gui(height=None)
def wheeled(input_value: int, width=0.0, event=None):
    """`draw_stepper`, and the wheel turned over it adds its notches (away from you counts up)."""
    _, value = draw_stepper(input_value, name='stepper', left=0.0, top=0.0, width=width)
    value += int(event.mouse_wheel())
    return value != input_value, value


def stepper_wheel(width=None, height=None):
    across = width - 2.0 * PAD
    changed, Counter.count = wheeled(Counter.count, name='wheeled', left=PAD, top=PAD, width=across)
    changed, Counter.count = draw_stepper(Counter.count, name='plain', left=PAD, top=2.0 * PAD + row(), width=across)


if __name__ == '__main__':
    os_window(min_width=200, min_height=120, use_cache=False)(stepper_wheel)
