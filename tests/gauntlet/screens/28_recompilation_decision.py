"""Recompilation decision flowchart: boxes, decisions and connectors, painted on the window draw list.

Positions are in the target's own pixels. ROWS holds each row's band; the gaps between rows
scale with STATE["spacing"], and every point below is mapped through those bands.
"""
import meltygui_imgui as imgui

TITLE = "Recompilation decision"
SIZE = (799, 1065)
STATE = {
    "rewrite": True,      # click the No pill under "Is it defined?" to show or hide the Rewrite branch
    "undefine": True,     # click the No pill under "Are they equal?" to show or hide the Undefine branch
    "spacing": 1.0,       # the gap between rows, a multiple of the drawn gap
}

FONT_SCALE = 1.9          # the target's text is about 1.9 times the default 13 px font
LINE_WIDTH = 2
ARROW_LENGTH = 12
ARROW_WIDTH = 10

PAPER = (1.0, 1.0, 1.0, 1.0)
INK = (0.0, 0.0, 0.0, 1.0)
BOX = (1.0, 1.0, 0.55, 1.0)
EDGE = (0.45, 0.22, 0.10, 1.0)
PILL = (1.0, 0.87, 0.78, 1.0)
PILL_OFF = (0.84, 0.84, 0.84, 1.0)

# top and bottom of each row in the target's pixels
ROWS = [(10.0, 52.7), (124.0, 203.2), (273.9, 424.7), (495.0, 570.3),
        (640.6, 791.4), (862.1, 941.4), (1012.7, 1055.3)]


def row_plan(spacing):
    """Per row: (space above, row height) for the dummies, and anchors mapping target y to content y."""
    plan, anchors, content = [], [], 0.0
    for i, (top, bottom) in enumerate(ROWS):
        above = top - ROWS[i - 1][1] if i else top
        gap = above * spacing if i else above
        content += gap
        anchors += [(top, content), (bottom, content + bottom - top)]
        plan.append((gap, bottom - top))
        content += bottom - top
    return plan, anchors


def to_content(anchors, y):
    for (t0, c0), (t1, c1) in zip(anchors, anchors[1:]):
        if y <= t1:
            return c0 + (y - t0) * (c1 - c0) / (t1 - t0)
    return anchors[-1][1] + y - anchors[-1][0]


def label(dl, at, x0, y0, x1, y1, lines):
    """Lines of text centred in a box (target pixels)."""
    pitch = imgui.get_text_line_height()
    sizes = [imgui.calc_text_size(text) for text in lines]
    cx, cy = at((x0 + x1) / 2, (y0 + y1) / 2)
    top = cy - pitch * len(lines) / 2
    for i, (text, size) in enumerate(zip(lines, sizes)):
        dl.add_text(cx - size.x / 2, top + i * pitch, INK, text)


def wire(dl, at, points, arrow=True):
    """A connector through points, with an arrowhead at its last point unless arrow is False."""
    pts = [at(x, y) for x, y in points]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dl.add_line(ax, ay, bx, by, INK, LINE_WIDTH)
    if not arrow:
        return
    (px, py), (tx, ty) = pts[-2], pts[-1]
    length = ((tx - px) ** 2 + (ty - py) ** 2) ** 0.5 or 1.0
    dx, dy = (tx - px) / length, (ty - py) / length
    bx, by = tx - dx * ARROW_LENGTH, ty - dy * ARROW_LENGTH
    dl.add_triangle_filled(tx, ty, bx - dy * ARROW_WIDTH / 2, by + dx * ARROW_WIDTH / 2,
                           bx + dy * ARROW_WIDTH / 2, by - dx * ARROW_WIDTH / 2, INK)


def box(dl, at, x0, y0, x1, y1, rounding=8, fill=BOX):
    a, b = at(x0, y0), at(x1, y1)
    dl.add_rect_filled(a[0], a[1], b[0], b[1], fill, rounding)
    dl.add_rect(a[0], a[1], b[0], b[1], EDGE, rounding, 0, 2)


def diamond(dl, at, cx, cy, half_w, half_h):
    p = [at(cx, cy - half_h), at(cx + half_w, cy), at(cx, cy + half_h), at(cx - half_w, cy)]
    dl.add_quad_filled(*p[0], *p[1], *p[2], *p[3], BOX)
    dl.add_quad(*p[0], *p[1], *p[2], *p[3], EDGE, 2)


def click(name, at, x0, y0, x1, y1):
    """An invisible button over a region, so the screen reserves it and it can be clicked."""
    x, y = at(x0, y0)
    imgui.set_cursor_screen_pos((x, y))
    return imgui.invisible_button(name, x1 - x0, y1 - y0)


def draw():
    imgui.set_window_font_scale(FONT_SCALE)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    origin = imgui.get_cursor_screen_pos()
    ox, oy = origin.x, origin.y

    plan, anchors = row_plan(STATE["spacing"])
    for gap, height in plan:
        imgui.dummy(0, gap)
        imgui.dummy(0, height)

    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], PAPER)

    def at(x, y):
        return ox + x, oy + to_content(anchors, y)

    rewrite, undefine = STATE["rewrite"], STATE["undefine"]

    # connectors first, so the boxes sit on top of them
    wire(dl, at, [(401.5, 52.7), (401.5, 124.0)])
    wire(dl, at, [(401.5, 203.2), (401.5, 273.9)])
    wire(dl, at, [(319.5, 349.3), (164.7, 349.3), (164.7, 495.0)])
    wire(dl, at, [(279.3, 535.7), (401.5, 535.7), (401.5, 640.6)])
    wire(dl, at, [(319.5, 716.0), (164.7, 716.0), (164.7, 862.1)])
    wire(dl, at, [(319.4, 901.7), (401.5, 901.7), (401.5, 1012.7)])
    if rewrite:
        wire(dl, at, [(483.5, 349.3), (634.0, 349.3), (634.0, 498.2)])
        wire(dl, at, [(634.0, 567.2), (634.0, 602.0), (164.7, 602.0), (164.7, 716.0)], arrow=False)
    if undefine:
        wire(dl, at, [(483.5, 716.0), (634.0, 716.0), (634.0, 862.1)])
        wire(dl, at, [(479.3, 901.7), (401.5, 901.7)], arrow=False)

    # decisions, boxes and their labels
    diamond(dl, at, 401.5, 349.3, 82.0, 75.4)
    diamond(dl, at, 401.5, 716.0, 82.0, 75.4)
    box(dl, at, 246.8, 124.0, 556.2, 203.2)
    box(dl, at, 50.1, 495.0, 279.3, 570.3)
    if rewrite:
        box(dl, at, 494.8, 498.2, 773.3, 567.2)
    box(dl, at, 10.0, 862.1, 319.4, 941.4)
    if undefine:
        box(dl, at, 479.3, 862.1, 788.7, 941.4)
    box(dl, at, 348.2, 10.0, 454.8, 52.7, rounding=21)
    box(dl, at, 348.2, 1012.7, 454.8, 1055.3, rounding=21)

    label(dl, at, 348.2, 10.0, 454.8, 52.7, ["Start"])
    label(dl, at, 246.8, 124.0, 556.2, 203.2, ["Find", "\\MGL@@@<script>"])
    label(dl, at, 319.5, 273.9, 483.5, 424.7, ["Is it", "defined?"])
    label(dl, at, 50.1, 495.0, 279.3, 570.3, ["Compare", "script vs. code"])
    if rewrite:
        label(dl, at, 494.8, 498.2, 773.3, 567.2, ["Rewrite/recompile", "script"])
    label(dl, at, 319.5, 640.6, 483.5, 791.4, ["Are", "they", "equal?"])
    label(dl, at, 10.0, 862.1, 319.4, 941.4, ["Define", "\\MGL@@@@<script>"])
    if undefine:
        label(dl, at, 479.3, 862.1, 788.7, 941.4, ["Undefine", "\\MGL@@@<script>"])
    label(dl, at, 348.2, 1012.7, 454.8, 1055.3, ["End"])

    for x0, y0, x1, y1, text in ((208.1, 327.0, 284.2, 369.7, "Yes"), (206.5, 693.3, 282.7, 736.0, "Yes")):
        box(dl, at, x0, y0, x1, y1, rounding=21, fill=PILL)
        label(dl, at, x0, y0, x1, y1, [text])
    for x0, y0, x1, y1, text, on in ((518.9, 327.0, 595.1, 369.7, "No", rewrite),
                                     (520.4, 692.7, 596.6, 735.4, "No", undefine)):
        box(dl, at, x0, y0, x1, y1, rounding=21, fill=PILL if on else PILL_OFF)
        label(dl, at, x0, y0, x1, y1, [text])

    # the No pills switch their branch; the buttons reserve their room in the layout
    if click("rewrite", at, 518.9, 327.0, 595.1, 369.7):
        STATE["rewrite"] = not rewrite
    if click("undefine", at, 520.4, 692.7, 596.6, 735.4):
        STATE["undefine"] = not undefine

    imgui.set_cursor_screen_pos((ox, oy))
    imgui.pop_style_var(2)
    imgui.set_window_font_scale(1.0)
