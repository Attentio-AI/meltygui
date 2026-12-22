"""Orbit either cloud by dragging. Point to a sample to trace its counterpart. Double-click to reset."""
from math import cos, sin, tau

from meltygui import columns, gui, imgui, os_window


@gui(no_save=('points', 'nearest'))
def draw_cloud(input_value: dict, points: dict, yaw=.32, pitch=.15, nearest=None,
               event=None, draw_state=None, width=0., height=0.):
    if event.left_mouse_drag():
        draw_state.yaw = yaw = yaw + event.dx / 90
        draw_state.pitch = pitch = pitch + event.dy / 90
    if event.left_mouse_double_clicked():
        draw_state.yaw = yaw = .32
        draw_state.pitch = pitch = .15
    ink = imgui.get_window_draw_list()
    points.clear()
    scale = min(width, height) * .36
    for key, (x, y, z) in input_value.items():
        u, v = x * cos(yaw) - z * sin(yaw), x * sin(yaw) + z * cos(yaw)
        h, depth = y * cos(pitch) - v * sin(pitch), y * sin(pitch) + v * cos(pitch)
        points[key] = width / 2 + u * scale, height / 2 + h * scale, depth
    for x, y, depth in sorted(points.values(), key=lambda p: p[2]):
        ink.add_circle_filled(x, y, 6 + 2 * depth, (.16, .5, 1.2, .55 + .3 * depth), 24)
    event.mouse_moved()
    if event.is_hovered() and points:
        def distance(key):
            x, y, _ = points[key]
            return (x - event.x) ** 2 + (y - event.y) ** 2
        nearest = min(points, key=distance)
        draw_state.nearest = nearest if distance(nearest) < 35 ** 2 else None
    else:
        draw_state.nearest = None


@gui(listen=(), through=True)
def draw_motion(before, after, cache=None):
    """Ghost each starting position in the other panel and trace the hovered correspondence."""
    a, b = cache.watch(before), cache.watch(after)
    if not a or not b or min(a[2:]) <= 0:
        return
    ink = imgui.get_window_draw_list()
    focus = before.nearest if before.nearest is not None else after.nearest
    for key, (x, y, _) in before.points.items():
        if key not in after.points:
            continue
        u, v, _ = after.points[key]
        x, y, u, v = x + a[0], y + a[1], u + b[0], v + b[1]
        start = b[0] + b[2] / 2 + (x - a[0] - a[2] / 2) * min(b[2:]) / min(a[2:])
        top = b[1] + b[3] / 2 + (y - a[1] - a[3] / 2) * min(b[2:]) / min(a[2:])
        color = (1.3, .56, .14, .9 if focus in (key, None) else .12)
        if key == focus:
            ink.add_circle(x, y, 13, color, 24, 2)
            ink.add_bezier_cubic(x, y, a[0] + a[2], y, b[0], v, u, v, color, 2.)
            ink.add_circle(u, v, 13, color, 24, 2)
        if (start - u) ** 2 + (top - v) ** 2 > 1:
            ink.add_circle(start, top, 4., color)
            ink.add_line(start, top, u, v, color, 1.5)


@gui
def draw_pair(before: dict, after: dict):
    with columns(('before', 'after'), padding=0) as panes:
        with panes.cell('before'):
            _, _, a = draw_cloud(before, return_extras=True)
        with panes.cell('after'):
            _, _, b = draw_cloud(after, return_extras=True)
    draw_motion(a, b, left=0., top=0.)


def helix(twist):
    return {i: (.72 * cos(i * tau / 18 + twist * i / 54), (i - 27) / 30,
                .72 * sin(i * tau / 18 + twist * i / 54)) for i in range(55)}


if __name__ == '__main__':
    old, new = helix(0), helix(1.25)

    @os_window(name='Point pair', app_id='meltygui-point-pair', width=950, height=510)
    def points():
        draw_pair(old, new)
