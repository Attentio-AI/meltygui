"""A stepper: `draw_stepper` (meltygui/view/common/stepper_view.py).

    .venv/bin/python examples/stepper.py

Try it on a copy of this file in a folder of its own, so `Counter.pkl` lands there.
What to look at:
- The top row: press -1 or +1, drag the number sideways, or click it and type one (Enter takes it).
  Below zero works the same.
- The field under it is a plain `draw_int` of the same `Counter.count`: an edit there is a
  correction the stepper shows at once, and its buttons step from it.
- The last row is the same stepper wrapped (`width=None`): as wide as its parts.
"""
from meltygui import os_window, save
from meltygui.rust import draw_int, draw_stepper
from meltygui.view.common.value_view import row

PAD = 12.0                          # room around and between the rows


@save
class Counter:
    """The app's model, kept between runs in Counter.pkl."""
    count = 0


def stepper(width=None, height=None):
    tall = row()
    across = width - 2.0 * PAD
    changed, Counter.count = draw_stepper(Counter.count, name='count', left=PAD, top=PAD, width=across)
    changed, Counter.count = draw_int(Counter.count, name='correct', left=PAD, top=2.0 * PAD + tall, width=across)
    changed, Counter.count = draw_stepper(Counter.count, name='wrapped', left=PAD, top=3.0 * PAD + 2.0 * tall,
                                          width=None)


if __name__ == '__main__':
    # Declaring the root is what opens it, when this script's top level returns: importing the
    # file opens nothing.
    os_window(min_width=200, min_height=120, use_cache=False)(stepper)
