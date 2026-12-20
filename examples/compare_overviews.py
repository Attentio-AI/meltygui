"""Two independently built range selectors, inspecting the same series and selection.

Drag across the lower strip to isolate a spike. Pan or zoom the upper strip. Double click to reset.
"""
from math import exp, sin

from meltygui import columns, imgui, os_window, rows, save
from meltygui.rust import draw_brush, draw_trace, draw_trace_span

# Same shape, two different peak heights. Does the plot preserve the difference?
RUNS = {name: tuple(round(.3 + .025 * sin(i / 9) + gain * exp(-.5 * ((i - peak) / 5) ** 2), 5)
                    for i in range(241))
        for name, gain, peak in (('Cedar 01', .32, 86), ('Spruce 03', 1.6, 146))}


@save
class Focus:
    span = (0, 240)
    step = 146


@os_window(name="One interval, two overviews", width=1024, height=660, min_width=680, min_height=460)
def compare():
    with rows(('trace', 'brush', 'detail'), fixed=(134., 134., None), padding=6.) as layout:
        for name, view, label in (('trace', draw_trace_span, 'Trace team'), ('brush', draw_brush, 'Brush team')):
            with layout.cell(name):
                with columns(('name', 'plot'), key=name, fixed=(122., None), padding=6.) as pair:
                    with pair.cell('name'):
                        imgui.text(label)
                    with pair.cell('plot'):
                        _, Focus.span = view(Focus.span, series=RUNS, height=1e8)
        with layout.cell('detail'):
            lo, hi = Focus.span
            step = min(max(Focus.step, lo), hi)
            _, Focus.step = draw_trace(step, series=RUNS, span=Focus.span)
