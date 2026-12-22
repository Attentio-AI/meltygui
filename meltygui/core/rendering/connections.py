"""Paint links in surface coordinates without declaring input regions."""
from meltygui.core.rendering.locations import Span

COLORS = {
    'field': (.24, .76, 1.12),
    'change': (1.18, .63, .18),
    'add': (.19, 1., .64),
    'delete': (1.12, .28, .36),
}


def ribbon(dl, x, y, bottom, u, v, end, color, hot):
    # A smooth-step curve with the same tangents on both edges.
    last = x, y, bottom
    from meltygui_imgui import DRAW_LIST_ANTI_ALIASED_FILL
    flags = dl.flags
    dl.flags &= ~DRAW_LIST_ANTI_ALIASED_FILL
    for i in range(1, 25):
        f = i / 24
        t = f * f * (3 - 2 * f)
        right = x + (u - x) * f
        a, b = y + (v - y) * t, bottom + (end - bottom) * t
        left, c, d = last
        dl.add_quad_filled(left, c, right, a, right, b, left, d, (*color, .42 if hot else .19))
        last = right, a, b
    dl.flags = flags
    for a, b in ((y, v), (bottom, end)):
        dl.add_bezier_cubic(x, a, x+(u-x)/3, a, u-(u-x)/3, b, u, b, (*color, .92 if hot else .52), 1.2)


def paint(dl, links):
    for kind, left, right, hot in links:
        color = COLORS[kind]
        change = kind != 'field'
        if left.rect[0] > right.rect[0]:
            left, right = right, left
        for mark in (left, right):
            x, y, r, s = mark.rect
            dl.push_clip_rect(*mark.clip, True)
            if change:
                edge = mark.clip[2] if mark == left else mark.clip[0]
                if not mark.hidden:
                    if mark.part[:2] == mark.part[2:] and mark.part.col:
                        dl.add_line(x, y + 1, edge, y + 1, (*color, .65), 1.)
                    else:
                        dl.add_rect_filled(mark.clip[0], y, mark.clip[2], s, (*color, .09 if hot else .04))
                dl.add_rect_filled(edge-4 if mark == left else edge, y, edge if mark == left else edge+4, s, (*color, .85))
            if mark.part and (hot or isinstance(mark.part, Span)):
                strength = .14 if hot else .065 if r-x < (mark.clip[2]-mark.clip[0]) * .7 else .01
                dl.add_rect_filled(x, y, r, s, (*color, strength), 3)
            if hot or mark.hidden:
                dl.add_rect(x, y, r, s, (*color, .95), 3., 0, 1.6)
            dl.pop_clip_rect()
        a, b, c, d = left.rect
        e, f, g, h = right.rect
        if change:
            ribbon(dl, left.clip[2], b, d, right.clip[0], f, h, color, hot)
            continue
        y, v = (b+d)/2, (f+h)/2
        if left.tail > c:
            if not hot:
                continue
            y = d - 1
            dl.add_line(c - 3, y, left.tail, y, (*color, .85), 1.6)
            c = left.tail
        if not isinstance(right.part, Span) and e > right.clip[0] + 40:
            # Leave the label legible. Carry the line from its trailing space to the control.
            import meltygui_imgui as imgui
            key = right.part[-1]
            if type(key) in (int, str):
                start = right.clip[0] + 35 + imgui.calc_text_size(str(key)[:96]).x
                if start < e:
                    dl.add_line(start, v, e, v, (*color, .8 if hot else .14), 1.5 if hot else 1.)
                    dl.add_circle_filled(e, v, 3 if hot else 2, (*color, .85 if hot else .4))
            e = right.clip[0] + 8
        # Travel along the row first so a steep curve clears neighboring text.
        start = max(c, e - min(210, (e-c) * .52)) if isinstance(left.part, Span) else c
        mid = (start+e)/2
        ink, weight = (*color, .88 if hot else .20), 2.1 if hot else 1.1
        if start > c:
            dl.add_line(c, y, start, y, ink, weight)
        if hot:
            dl.add_bezier_cubic(start, y, mid, y, mid, v, e, v, (.01, .04, .06, .65), 5.)
        dl.add_bezier_cubic(start, y, mid, y, mid, v, e, v, ink, weight)
        for x, top in ((c, y), (e, v)):
            dl.add_circle_filled(x, top, 3.8 if hot else 2.2, (*color, 1. if hot else .62))
