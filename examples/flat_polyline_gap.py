"""Smallest example of gaps in `add_polyline` at steep turns (found by draw_lines).

    .venv/bin/python examples/flat_polyline_gap.py

Top: one `add_polyline` through a steep zigzag. Bottom: the same points as separate `add_line`
segments. Where the top line has holes and the bottom one does not, the gap is in the polyline joins.
"""
from meltygui import gui, imgui, os_window

POINTS = [(20. + i * 3., 20. + (60. if i % 2 else 0.) + (i % 5) * 4.) for i in range(120)]
GREEN = (.5, .9, .3, 1.)


@gui(listen=())
def zigzag(input_value=None, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    draw.add_polyline(POINTS, GREEN, 0, 1.5)
    for (x0, y0), (x1, y1) in zip(POINTS, POINTS[1:]):
        draw.add_line(x0, y0 + 120., x1, y1 + 120., GREEN, 1.5)


@os_window(name='Polyline gaps', app_id='meltygui-flat-polyline', width=420, height=240)
def polyline_gap():
    zigzag()
