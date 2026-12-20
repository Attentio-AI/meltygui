"""Smallest case: a zigzag polyline 1 px across per point loses its segments; add_line per segment does not."""
from meltygui import gui, imgui, os_window

POINTS = [(10.0 + i, 40.0 + 12.0 * (i % 2) + 0.3 * i) for i in range(400)]

@gui(listen=())
def zigzag(input_value=None, width=0.0, height=0.0):
    ink = imgui.get_window_draw_list()
    ink.add_polyline(POINTS, (0.4, 0.7, 1.0, 1.0), 0, 1.0)                     # top: one polyline
    for (ax, ay), (bx, by) in zip(POINTS, POINTS[1:]):                          # middle: segments
        ink.add_line(ax, ay + 120.0, bx, by + 120.0, (0.4, 0.7, 1.0, 1.0), 1.0)
    held = ink.flags                                                            # bottom: polyline, no AA
    ink.flags = held & ~imgui.DRAW_LIST_ANTI_ALIASED_LINES
    ink.add_polyline([(x, y + 240.0) for x, y in POINTS], (0.4, 0.7, 1.0, 1.0), 0, 1.0)
    ink.flags = held

@os_window(name='zigzag', width=500, height=420)
def app():
    zigzag()
