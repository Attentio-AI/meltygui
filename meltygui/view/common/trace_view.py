"""Compare curves over a span of steps and read their exact values at one step.

    _, step = draw_trace(step, series=chosen, span=(lo, hi))

The plot (`draw_curves`, curves_view.py) fills the left pane: press or drag to scrub, the arrows
move one step. The right pane holds the step field (type an exact step) over `draw_readout`
(readout_view.py), each value in its curve's color. Drag the divider to trade plot for values;
its position is kept per view. VALUES is the starting width of the values pane.
"""
from meltygui.core.rendering.gui_layout_prototype import anchor, columns
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.curves_view import draw_curves
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.value_view import draw_int

VALUES = 330.                    # starting width of the values pane
MINS = (120., 200.)              # the narrowest each pane gets, cell padding included: a 17 digit value fits


@gui(scroll=True)
def values(input_value: int = 0, series=None):
    """The step field over the readout: one view, since each direct child of a cell fills it."""
    _, step = draw_int(input_value, name='step', height=None)
    draw_readout(step, series=series)
    return step != input_value, step


@gui
def draw_trace(input_value: int = 0, series=None, span=None, split: list = None, draw_state=None):
    """Scrub `series` (name -> values) over `span` (lo, hi), inclusive. Returns (changed, step)."""
    step = input_value
    if split is None:
        split = draw_state.split = []
    anchor()
    with columns(('plot', 'values'), sizes=split or (None, VALUES), mins=MINS) as panes:
        with panes.cell('plot'):
            _, step = draw_curves(step, series=series, span=span)
        with panes.cell('values'):
            _, step = values(step, series=series)
        split[:] = panes.sizes()
    return step != input_value, step
