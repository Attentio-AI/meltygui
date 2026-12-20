"""Smallest example: a long `add_polyline` inside a `@gui` view, beside the same points as `add_line` segments.

    .venv/bin/python examples/polyline_gaps.py

Top: one add_polyline of 500 noisy points. Middle: the same in polylines of CHUNK points. Bottom: the same points, one add_line per segment.
Both should be one unbroken line.
"""
import math
import random

from meltygui import gui, imgui, os_window

noise = random.Random(1)
CHUNK = 8
WAVE = [3. * math.sin(i / 40.) + noise.gauss(0., 1.) for i in range(500)]


def points(width, top, height):
    return [(10. + i * (width - 20.) / (len(WAVE) - 1), top + height / 2 - v * height / 10.) for i, v in enumerate(WAVE)]


@gui
def lines(width=0.0, height=0.0):
    imgui.dummy(width, height)
    ink = imgui.get_window_draw_list()
    third = height / 3
    ink.add_polyline(points(width, 0., third), (.4, .8, 1., 1.), 0, 1.5)
    chunked = points(width, third, third)
    for at in range(0, len(chunked) - 1, CHUNK - 1):
        ink.add_polyline(chunked[at:at + CHUNK], (.5, 1., .5, 1.), 0, 1.5)
    below = points(width, 2 * third, third)
    for (x0, y0), (x1, y1) in zip(below, below[1:]):
        ink.add_line(x0, y0, x1, y1, (1., .6, .3, 1.), 1.5)


@os_window(name='Polyline gaps', app_id='meltygui-polyline-gaps', width=900, height=500)
def polyline_gaps():
    lines()
