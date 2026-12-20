"""Smallest example of an open limitation: `add_polyline` drops joins on a noisy curve.

    .venv/bin/python examples/polyline_gaps.py

Top: one `add_polyline` of 551 points at 1.25 px. Middle: the same at 1.0 px. Bottom: the same
points as `add_line` segments, which is what lines_view.py draws until the polyline is fixed.
Compare the decay right of the spike: the top two lose stretches of the line, the bottom is whole.
"""
import math
import random

from meltygui import gui, imgui, os_window

rng = random.Random(3)
RUN = [1.6 + (1.5 * math.exp(-(s - 200) / 40) if s >= 200 else 0) + .04 * rng.gauss(0, 1) for s in range(551)]
POINTS = [(s / 550 * 780 + 10, 190 - (v - 1.4) / 2. * 180) for s, v in enumerate(RUN)]
PINK = (1., .4, .7, 1.)


@gui(listen=())
def strip(input_value=0, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    if input_value < 2:
        draw.add_polyline(list(POINTS), PINK, 0, (1.25, 1.)[input_value])
    else:
        for a, b in zip(POINTS, POINTS[1:]):
            draw.add_line(*a, *b, PINK, 1.25)


@os_window(name='Polyline gaps', app_id='meltygui-polyline-gaps', width=800, height=620)
def gaps():
    for i in range(3):
        strip(i, key=i, left=0., top=i * 205., width=800., height=200.)
