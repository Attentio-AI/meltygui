"""The links between things a surface shows, as ribbons. Experimental.

    link(Changes(old, new))        # in a view's body: the diff of two sources, as ribbons between their editors

Nothing else is asked of an app: where a collection's row and an editor's text show the same
item of a `Source`, pointing at either draws the ribbon to the other, and holding Alt draws
them all. What is linked is the render's to say (core/rendering/gui_render.py: `Render.links`);
this file only paints it.

`overlay` is the surface's own: drawn after everything, from the frame's geometry, so a ribbon
cannot lag a scroll, a divider or a resize, and it takes no pointer. `draw_links` is the same
picture as a retained view, for a place of its own in a layout: it runs again when a link moved.

Levers: the colours and sizes below, `ribbon` (the shape), `paint` (what is drawn of a link).
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.named import Span

# A link's colour by its kind: the same thing in two places, and what a diff pairs.
KINDS = {'same': (1., .72, .22), 'added': (.36, .84, .46), 'removed': (.96, .40, .36), 'changed': (.42, .66, 1.)}
FILL = .17             # a ribbon's body
EDGE = .8              # its two edges and the frame of an end
WASH = .07             # the wash over an end
CORD = 3.              # how thick the ribbon of one thing in two places is; a diff's is as high as its ends
CORD_FILL = .5         # and its body
STEPS = 18             # pieces a ribbon's curve is drawn in
REACH = .5             # how far a ribbon runs straight out of an end, as a share of the gap
LEAST = 28.            # and at least this many pixels
PAD = 2.               # room between an end's frame and what it frames
THIN = 1.5             # the least thickness of an end that is cut off or has none
ROWS = 40.             # an end higher than this is a block: no wash, a bar and a faint frame
BAR = 3.               # that bar's width
FAINT = .3             # and that frame
MANY = 6               # more links than this at once are drawn quieter
QUIET = .45            # by this much
LIT = .5               # the body of a ribbon under the pointer (`draw_links`)
GRIP = 4.              # pixels beside a ribbon that still press it


def end(place):
    """(left, top, right, bottom, seen) of a place as it shows: cut to what its view lets show.
    Out of sight it is the nearest point of that edge, so a ribbon runs off where its end went."""
    x, y, width, height = place.rect
    left, top, right, bottom = place.clip
    seen = x < right and x + width > left and y <= bottom and y + height >= top
    return (min(max(x, left), right), min(max(y, top), bottom),
            min(max(x + width, left), right), min(max(y + height, top), bottom), seen)


def ribbon(a, b, thick=None):
    """The two edges of a ribbon from end `a` to end `b`, as points: out of the side of each that
    faces the other, level, then across. Ends above one another leave by the same side and come back.
    `thick`: a cord of that thickness from the middle of each end, not a band as high as they are."""
    if a[2] <= b[0]:
        ax, bx, out, back = a[2], b[0], 1., -1.
    elif b[2] <= a[0]:
        ax, bx, out, back = a[0], b[2], -1., 1.
    else:
        ax, bx, out, back = a[2], b[2], 1., 1.
    reach = max(abs(bx - ax) * REACH, LEAST)
    a0, a1 = a[1], max(a[3], a[1] + THIN)
    b0, b1 = b[1], max(b[3], b[1] + THIN)
    if thick is not None:
        # Along the foot of each end: it underlines what stands beside the end, never strikes it through.
        a0, b0 = max(a0, a1 - thick), max(b0, b1 - thick)
    upper, lower = [], []
    for step in range(STEPS + 1):
        t = step / STEPS
        u = 1. - t
        # A cubic from (ax, ay) to (bx, by) with level handles.
        x = u * u * u * ax + 3. * u * u * t * (ax + out * reach) + 3. * u * t * t * (bx + back * reach) + t * t * t * bx
        blend = t * t * (3. - 2. * t)
        upper.append((x, a0 + (b0 - a0) * blend))
        lower.append((x, a1 + (b1 - a1) * blend))
    return upper, lower


def paint(draw_list, found, left=0., top=0., lit=False):
    """Draw the links `found` (`Render.links`); (left, top) is where the root's space starts in the
    draw list's. Many at once are drawn quieter. `lit`: only the bodies, brighter (a ribbon under the pointer)."""
    framed = set()
    quiet = QUIET if len(found) > MANY else 1.
    for kind, one, other in found:
        color = KINDS.get(kind, KINDS['same'])
        a, b = end(one), end(other)
        if not (a[4] or b[4]):
            continue                # both ends out of sight: nothing of it is on the surface
        a = (a[0] + left, a[1] + top, a[2] + left, a[3] + top, a[4])
        b = (b[0] + left, b[1] + top, b[2] + left, b[3] + top, b[4])
        cord = kind == 'same'
        upper, lower = ribbon(a, b, CORD if cord else None)
        flags = draw_list.flags
        # (Pieces drawn without their own soft edge: the seams between them would show through the fill.)
        draw_list.flags = flags & ~imgui.DRAW_LIST_ANTI_ALIASED_FILL
        body = (*color, LIT if lit else (CORD_FILL if cord else FILL) * quiet)
        for at in range(STEPS):
            (x0, y0), (x1, y1) = upper[at], upper[at + 1]
            (x3, y3), (x2, y2) = lower[at], lower[at + 1]
            draw_list.add_quad_filled(x0, y0, x1, y1, x2, y2, x3, y3, body)
        draw_list.flags = flags
        if lit:
            continue
        edge = (*color, EDGE * quiet)
        draw_list.add_polyline(upper, edge, 0, 1.)
        draw_list.add_polyline(lower, edge, 0, 1.)
        for place, (x0, y0, x1, y1, seen) in ((one, a), (other, b)):
            # An end is framed once, however many ribbons reach it.
            if seen and (place.node, place.part) not in framed:
                framed.add((place.node, place.part))
                y1 = max(y1, y0 + THIN)
                if y1 - y0 <= ROWS:
                    if place.part.__class__ is Span:
                        # Text has no box of its own; a control does, and keeps its look.
                        draw_list.add_rect_filled(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD, (*color, WASH), 3.)
                    draw_list.add_rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD, edge, 3., 0, 1.)
                else:
                    # A block of rows keeps its text clear: a bar down the side the ribbon leaves by, and a faint frame.
                    side = x1 if (x0 + x1) * .5 < (a[0] + a[2] + b[0] + b[2]) * .25 else x0 - BAR
                    draw_list.add_rect_filled(side, y0, side + BAR, y1, edge, 1.)
                    draw_list.add_rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD, (*color, FAINT), 3., 0, 1.)


def across(found, x, y):
    """The link whose ribbon is under a point of the root's space, or None. The thinnest wins: a
    cord over a band is the one meant."""
    best = size = None
    for held in found:
        a, b = end(held.a), end(held.b)
        if not (a[4] or b[4]):
            continue
        upper, lower = ribbon(a, b, CORD if held.kind == 'same' else None)
        for at in range(STEPS):
            (x0, top0), (x1, top1) = upper[at], upper[at + 1]
            if x0 != x1 and min(x0, x1) <= x <= max(x0, x1):
                t = (x - x0) / (x1 - x0)
                top = top0 + (top1 - top0) * t
                bottom = lower[at][1] + (lower[at + 1][1] - lower[at][1]) * t
                if top - GRIP <= y <= bottom + GRIP and (size is None or bottom - top < size):
                    best, size = held, bottom - top
    return best


def overlay(render):
    """The surface's ribbons, over everything it presented: called by its host after `present`."""
    found = render.links()
    if found:
        paint(imgui.get_window_draw_list(), found, *render.cache.origin)


@gui(cursor=mouse_cursor.HAND)
def draw_links(input_value=None, cache=None, event=None):
    """Room where the surface's ribbons can be pressed: a press on one brings both of its ends into
    sight, in the views that can scroll to a part (an editor). Put it where ribbons cross, such as
    a cell between two editors. The ribbons themselves are the surface's (`overlay`); this lights
    the one under the pointer. It reads where things are (`Render.read`), so it runs again when a
    ribbon moved under a resting pointer."""
    render = cache.render
    found = render.read()
    pressed, over = event.left_mouse_clicked(), event.is_hovered()
    event.mouse_moved()
    x, y = cache.graph.origin(cache.current)
    held = across(found, x + event.x, y + event.y) if over or pressed else None
    if held is not None:
        paint(imgui.get_window_draw_list(), [held], -x, -y, lit=True)
        if pressed:
            render.reveal(held.a)
            render.reveal(held.b)
    return pressed and held is not None, input_value
