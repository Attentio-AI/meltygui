"""Step through a sequence: draw_stepper with its value wrapped into range, as Python indexes.

    .venv/bin/python examples/stepper_cycle.py

    _, Slice.index = draw_cycle(Slice.index, count=len(ROWS))

-1 at the first row goes to the last, +1 at the last back to the first, and typing -1 picks the
last. The wrap is a correction the stepper receives from its caller. Kept in Slice.pkl.
"""
from meltygui import gui, imgui, os_window, save

from stepper import draw_stepper

ROWS = [[round(0.1 * row * column, 2) for column in range(5)] for row in range(6)]


@gui(height=None)
def draw_cycle(input_value: int = 0, count=1):
    """Return (changed, index) with index in range(count). An empty range gives 0."""
    _, value = draw_stepper(input_value)
    value %= max(count, 1)
    return value != input_value, value


@save
class Slice:
    index = 0


if __name__ == '__main__':
    @os_window(name='Stepper cycle', app_id='meltygui-stepper-cycle', width=320, height=110)
    def app():
        _, Slice.index = draw_cycle(Slice.index, count=len(ROWS))
        imgui.text(f'row {Slice.index}: {ROWS[Slice.index]}')
