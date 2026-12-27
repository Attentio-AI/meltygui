"""Drag to rotate, hover to trace a pair, click to pin it. Drag the divider to compare scales."""
from math import cos, sin, tau

from meltygui import columns, gui, imgui, os_window


@gui(no_save=('points', 'nearest'))
def draw_cloud(input_value: dict, points: dict, nearest=None, pin=None, angle=.3,
               event=None, draw_state=None, width=0., height=0.):
    if event.left_mouse_drag():
        draw_state.angle = angle = angle + event.dx / 90
    scale = min(width, height) * .40
    ink = imgui.get_window_draw_list()
    points.clear()
    for key, (x, y, z) in input_value.items():
        u = x * cos(angle) - z * sin(angle)
        depth = x * sin(angle) + z * cos(angle)
        points[key] = width / 2 + u * scale, height / 2 + y * scale
        ink.add_circle_filled(*points[key], 6 + 2 * depth, (.16, .55, 1.3, .65 + .3 * depth), 24)

    event.mouse_moved()
    nearest = None
    if event.is_hovered() and points:
        def distance(key):
            x, y = points[key]
            return (x - event.x) ** 2 + (y - event.y) ** 2
        key = min(points, key=distance)
        if distance(key) < 30 ** 2:
            nearest = key
    draw_state.nearest = nearest
    if event.left_mouse_clicked():
        draw_state.pin = None if nearest == pin else nearest


@gui(listen=(), through=True)
def draw_links(a, b):
    left, right = a.here, b.here
    if left is None or right is None:
        return
    ink = imgui.get_window_draw_list()
    for key in {a.nearest, b.nearest, a.pin, b.pin}:
        if key is None or key not in a.points or key not in b.points:
            continue
        x, y = left(*a.points[key])
        u, v = right(*b.points[key])
        color = (1.4, .55, .12, 1.) if key in (a.pin, b.pin) else (.35, 1.25, .95, 1.)
        ink.add_bezier_cubic(x, y, left.x + left.width, y, right.x, v, u, v, color, 2.)
        ink.add_circle(x, y, 12, color, 24, 2)
        ink.add_circle(u, v, 12, color, 24, 2)


@gui
def draw_pair(before: dict, after: dict):
    left, right = columns(('before', 'after'), padding=0)
    with left:
        _, _, a = draw_cloud(before, return_extras=True)
    with right:
        _, _, b = draw_cloud(after, return_extras=True)
    draw_links(a, b, left=0., top=0.)


def helix(turns):
    step = tau * turns / 54
    return {i: (.82 * cos(i * step), i / 27 - 1, .82 * sin(i * step)) for i in range(55)}


if __name__ == '__main__':
    old, new = helix(3), helix(2)

    @os_window(name='Linked points', app_id='meltygui-read-graph', width=950, height=510)
    def points():
        draw_pair(old, new)
