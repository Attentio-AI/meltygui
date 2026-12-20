"""A training curve as a polyline filling its box. Read only."""
from math import isfinite

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, high, look

MARGIN = 2.0       # space above and below the line, so its stroke is not clipped
STROKE = 1.5       # line width
DOT = 1.5          # radius of a curve with one point


@gui(listen=(), height=None)
def draw_sparkline(input_value: tuple = (), bounds=None, width=0.0, height=0.0, canvas=None):
    """Draw values by zero-based step as a line. bounds=(low, high) shares a y scale between rows,
    else the values' own min and max. Non-finite points are skipped. Fills width, wraps to row()."""
    height = high(height, canvas)
    n = len(input_value)
    stride = max(1, round(n / max(width, 1.0)))             # about one point per pixel of width
    last = n - 1
    indices = list(range(0, n, stride))
    if indices and indices[-1] != last:
        indices.append(last)
    points = [(i, v) for i in indices if isfinite(v := float(input_value[i]))]
    if not points:
        return
    low, top = bounds if bounds else (min(v for _, v in points), max(v for _, v in points))
    span, room = top - low, height - 2 * MARGIN
    x_scale = width / last if last else 0.0
    y = lambda v: height * 0.5 if span <= 0 or not isfinite(span) else MARGIN + room * (1 - (v - low) / span)
    line = [(i * x_scale, y(v)) for i, v in points]

    color = imgui.get_color_u32_rgba(*look(SLATE).caret)
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    if len(line) == 1:
        draw_list.add_circle_filled(line[0][0] + DOT, line[0][1], DOT, color)
    else:
        draw_list.add_polyline(line, color, 0, STROKE)
    draw_list.pop_clip_rect()
