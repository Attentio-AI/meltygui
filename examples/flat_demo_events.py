"""The run explorer of flat_demo.py with marks where runs spike or diverge, above the brush.

    .venv/bin/python examples/flat_demo_events.py

Point at a mark to name the run and step, press it to centre the trace on it. Everything else is
flat_demo.py; that one stays the comparison without marks. State: ExplorerEvents.pkl beside this file.
"""
from flat_runs import make
from meltygui import columns, gui, os_window, rows, save
from meltygui.rust import draw_brush, draw_marks, draw_run_picker, draw_trace
from meltygui.view.common.marks_view import Found
from meltygui.view.common.trace_view import longest
from meltygui.view.common.value_view import row

runs = make()


@save
class ExplorerEvents:
    chosen = []
    step = 0
    span = None
    sides = []
    stack = []


class Picked:
    def __init__(self):
        self.names = None
        self.series = {}

    def of(self, chosen):
        names = tuple(chosen)
        if names != self.names:
            self.names = names
            self.series = {name: runs[name] for name in names if name in runs}
        return self.series


picked = Picked()
found = Found()


@gui
def history(input_value: object, series=None, width=0., height=0.):
    """The marks over the brush, editing the explorer's `span`, and its `step` on a jump to a mark."""
    state = input_value
    whole = (0, max(longest(series) - 1, 0))
    line = row()
    marks = found.of(series)
    jumped, span, pressed = draw_marks(state.span, name='marks', marks=marks, limits=whole, return_extras=True,
                                       left=0., top=0., width=width, height=line)
    moved, span = draw_brush(span, name='brush', series=series, left=0., top=line, width=width, height=height - line)
    if jumped:
        state.step = marks[pressed.over][0]     # the mark's own step: near an end the span is clamped off centre
    state.span = span
    return jumped or moved, state


@os_window(name='Runs and events', app_id='meltygui-flat-demo-events', width=1400, height=820)
def explorer():
    state = ExplorerEvents
    chosen = picked.of(state.chosen)
    with columns(('runs', 'main'), sizes=state.sides or (300, None), mins=(180, 360), padding=8) as panes:
        with panes.cell('runs'):
            draw_run_picker(state.chosen, options=runs)
        with panes.cell('main'):
            with rows(('trace', 'brush'), sizes=state.stack or (None, 150), mins=(160, 90), padding=4) as stack:
                with stack.cell('trace'):
                    _, state.step = draw_trace(state.step, series=chosen, span=state.span)
                with stack.cell('brush'):
                    history(state, series=chosen)
                state.stack[:] = stack.sizes()
        state.sides[:] = panes.sizes()
