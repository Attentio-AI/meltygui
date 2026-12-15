import math
import meltygui_imgui as imgui

TITLE = "Node graph"
SIZE = (1000, 720)

STATE = {
    "show_map": True,          # overview map in the canvas corner
    "show_key": True,          # key row under the canvas
    "node_width": 150,         # minimum width of every node box
    "canvas_height": 340,      # height of the graph canvas
    "selected": 0,             # node index highlighted in the canvas and table, -1 for none
    "nodes": [
        {"title": "Source", "x": 24, "y": 28, "inputs": [], "outputs": ["data"], "done": 1.0},
        {"title": "Load CSV", "x": 220, "y": 20, "inputs": ["path"], "outputs": ["rows", "schema"], "done": 1.0},
        {"title": "Filter", "x": 420, "y": 36, "inputs": ["rows", "min"], "outputs": ["kept", "dropped"], "done": 0.6},
        {"title": "Join", "x": 420, "y": 160, "inputs": ["left", "right"], "outputs": ["joined"], "done": 0.25},
        {"title": "Aggregate", "x": 620, "y": 36, "inputs": ["data"], "outputs": ["sum", "count"], "done": 0.0},
        {"title": "Plot", "x": 620, "y": 170, "inputs": ["values"], "outputs": [], "done": 0.0},
    ],
    # [from node, from output, to node, to input]
    "links": [[0, 0, 1, 0], [1, 0, 2, 0], [2, 0, 4, 0], [1, 0, 3, 0], [2, 1, 3, 1], [4, 0, 5, 0]],
    "note": (
        "Each box is a node. Its inputs sit on the left edge and its outputs on the right, and a curve joins "
        "an output to an input. Data flows from left to right through the graph. The ring in a node's title "
        "shows how far it has run: a full ring means done. The overview map in the corner shows every node "
        "at once, scaled to fit, and the table lists the nodes with their pins. Add node places a new box at "
        "the top left, and Clear empties the graph."
    ),
}

# Sizes in pixels. Change these to tune the look.
TITLE_H = 24
BODY_TOP = 4
PIN_ROW = 18
PIN_R = 4.5
RING_R = 5
NODE_ROUND = 6
GRID = 24
MAP_W, MAP_H, MAP_MARGIN = 170, 110, 10
KEY_H = 24
PANEL_PAD = 8
PAD = 8

# Colours, as (r, g, b, a) floats.
BG = (0.10, 0.11, 0.13, 1)
GRID_C = (0.16, 0.17, 0.20, 1)
NODE_BODY = (0.17, 0.18, 0.22, 1)
NODE_TITLE = (0.24, 0.30, 0.42, 1)
TEXT = (0.90, 0.91, 0.94, 1)
DIM = (0.62, 0.64, 0.70, 1)
IN_PIN = (0.40, 0.70, 1.0, 1)
OUT_PIN = (1.0, 0.66, 0.30, 1)
LINK = (0.55, 0.78, 0.95, 0.9)
ACCENT = (0.98, 0.80, 0.30, 1)
RING = (0.30, 0.33, 0.40, 1)
MAP_BG = (0.07, 0.08, 0.10, 0.95)
PANEL = (0.14, 0.15, 0.18, 1)
MAP_TOP = (0.13, 0.14, 0.17, 1)
HINT_BG = (0.15, 0.16, 0.20, 1)


def pack(c):
    return imgui.get_color_u32_rgba(*c)


def add_node():
    n = len(STATE["nodes"]) + 1
    STATE["nodes"].append({
        "title": "Node %d" % n, "x": 24 + (n * 32) % 400, "y": 24 + (n * 20) % 160,
        "inputs": ["in"], "outputs": ["out"], "done": 0.0,
    })


def toolbar():
    if imgui.button("Add node", 90, 0):
        add_node()
    imgui.same_line()
    if imgui.button("Clear", 70, 0):
        STATE["nodes"] = []
        STATE["links"] = []
        STATE["selected"] = -1
    imgui.same_line()
    _, STATE["show_map"] = imgui.checkbox("Map", STATE["show_map"])
    imgui.same_line()
    _, STATE["show_key"] = imgui.checkbox("Key", STATE["show_key"])
    imgui.same_line(0, 24)
    imgui.set_next_item_width(160)
    _, STATE["node_width"] = imgui.slider_int("Node width", STATE["node_width"], 110, 240)
    imgui.same_line()
    imgui.set_next_item_width(160)
    _, STATE["canvas_height"] = imgui.slider_int("Canvas height", STATE["canvas_height"], 240, 360)


def valid_link(link):
    nodes = STATE["nodes"]
    a, out_i, b, in_i = link
    return (0 <= a < len(nodes) and 0 <= out_i < len(nodes[a]["outputs"])
            and 0 <= b < len(nodes) and 0 <= in_i < len(nodes[b]["inputs"]))


def node_boxes(ox, oy):
    # Screen-space box of every node: (x0, y0, x1, y1). Width fits the title and the ring.
    boxes = []
    for node in STATE["nodes"]:
        text_w = imgui.calc_text_size(node["title"]).x
        width = max(STATE["node_width"], text_w + 2 * PAD + 2 * RING_R + 8)
        rows = max(len(node["inputs"]), len(node["outputs"]))
        height = TITLE_H + BODY_TOP + rows * PIN_ROW + BODY_TOP
        x0, y0 = ox + node["x"], oy + node["y"]
        boxes.append((x0, y0, x0 + width, y0 + height))
    return boxes


def pin(box, side, index):
    x0, y0, x1, _ = box
    x = x0 if side == "in" else x1
    return x, y0 + TITLE_H + BODY_TOP + PIN_ROW * index + PIN_ROW / 2


def draw_link(draw_list, p0, p1, col):
    # Curve leaves the output to the right and enters the input from the left.
    dx = max(48, abs(p1[0] - p0[0]) * 0.5)
    draw_list.add_bezier_cubic(p0[0], p0[1], p0[0] + dx, p0[1], p1[0] - dx, p1[1], p1[0], p1[1], col, 2.0)
    # Flow arrow at the middle of the curve, pointing along the direction of the link.
    mx = (p0[0] + 3 * (p0[0] + dx) + 3 * (p1[0] - dx) + p1[0]) / 8
    my = (p0[1] + p1[1]) / 2
    s = 1 if p1[0] >= p0[0] else -1
    draw_list.add_triangle_filled(mx - 4 * s, my - 4, mx - 4 * s, my + 4, mx + 4 * s, my, col)


def draw_node(draw_list, node, box, selected, th):
    x0, y0, x1, y1 = box
    draw_list.add_rect_filled(x0, y0, x1, y1, pack(NODE_BODY), NODE_ROUND)
    draw_list.add_rect_filled(x0, y0, x1, y0 + TITLE_H, pack(NODE_TITLE), NODE_ROUND, imgui.DRAW_ROUND_CORNERS_TOP)
    draw_list.add_text(x0 + PAD, y0 + (TITLE_H - th) / 2, pack(TEXT), node["title"])
    # Progress ring: grey track, then an arc from twelve o'clock for the done fraction.
    cx, cy = x1 - PAD - RING_R, y0 + TITLE_H / 2
    draw_list.add_circle(cx, cy, RING_R, pack(RING), 16, 1.5)
    draw_list.path_clear()
    draw_list.path_arc_to(cx, cy, RING_R, -math.pi / 2, -math.pi / 2 + 2 * math.pi * node["done"], 24)
    draw_list.path_stroke(pack(ACCENT), 0, 2.0)
    if node["done"] >= 1.0:
        draw_list.add_ngon_filled(cx, cy, 2.5, pack(ACCENT), 6)
    for i, name in enumerate(node["inputs"]):
        px, py = pin(box, "in", i)
        draw_list.add_circle_filled(px, py, PIN_R, pack(IN_PIN), 12)
        draw_list.add_text(px + PIN_R + 5, py - th / 2, pack(DIM), name)
    for i, name in enumerate(node["outputs"]):
        px, py = pin(box, "out", i)
        draw_list.add_circle_filled(px, py, PIN_R, pack(OUT_PIN), 12)
        tw = imgui.calc_text_size(name).x
        draw_list.add_text(px - PIN_R - 5 - tw, py - th / 2, pack(DIM), name)
    if selected:
        draw_list.add_rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2, pack(ACCENT), NODE_ROUND + 2, 0, 2)


def draw_map(draw_list, ox, oy, width, height, boxes):
    mx = ox + width - MAP_W - MAP_MARGIN
    my = oy + height - MAP_H - MAP_MARGIN
    draw_list.add_rect_filled_multicolor(mx, my, mx + MAP_W, my + MAP_H, pack(MAP_TOP), pack(MAP_TOP), pack(MAP_BG), pack(MAP_BG))
    draw_list.add_rect(mx, my, mx + MAP_W, my + MAP_H, pack(RING), 0)
    if not boxes:
        return
    minx = min(b[0] for b in boxes)
    miny = min(b[1] for b in boxes)
    maxx = max(b[2] for b in boxes)
    maxy = max(b[3] for b in boxes)
    # Scale the whole graph into the map, keeping its proportions.
    scale = min((MAP_W - 12) / max(maxx - minx, 1), (MAP_H - 12) / max(maxy - miny, 1))

    def to_map(x, y):
        return mx + 6 + (x - minx) * scale, my + 6 + (y - miny) * scale

    for link in STATE["links"]:
        if valid_link(link):
            p0 = to_map(*pin(boxes[link[0]], "out", link[1]))
            p1 = to_map(*pin(boxes[link[2]], "in", link[3]))
            mid = (p0[0] + p1[0]) / 2
            draw_list.add_polyline([p0, (mid, p0[1]), (mid, p1[1]), p1], pack(LINK), 0, 1)
    for x0, y0, x1, y1 in boxes:
        a, b = to_map(x0, y0), to_map(x1, y1)
        draw_list.add_rect_filled(a[0], a[1], max(b[0], a[0] + 2), max(b[1], a[1] + 2), pack(NODE_TITLE))


def draw_graph(width, height):
    draw_list = imgui.get_window_draw_list()
    ox, oy = imgui.get_cursor_screen_pos()
    draw_list.add_rect_filled(ox, oy, ox + width, oy + height, pack(BG))
    for gx in range(GRID, int(width), GRID):
        draw_list.add_line(ox + gx, oy, ox + gx, oy + height, pack(GRID_C))
    for gy in range(GRID, int(height), GRID):
        draw_list.add_line(ox, oy + gy, ox + width, oy + gy, pack(GRID_C))
    if not STATE["nodes"]:
        hint = "No nodes. Press Add node to start."
        tw = imgui.calc_text_size(hint).x
        x0, y0 = ox + (width - tw) / 2 - PAD, oy + height / 2 - 12
        x1, y1 = x0 + tw + 2 * PAD, y0 + 24
        draw_list.add_quad_filled(x0 + 8, y0, x1 + 8, y0, x1 - 8, y1, x0 - 8, y1, pack(HINT_BG))
        draw_list.add_text(ox + (width - tw) / 2, oy + height / 2 - 8, pack(DIM), hint)
        return
    boxes = node_boxes(ox, oy)
    th = imgui.get_text_line_height()
    draw_list.push_clip_rect(ox, oy, ox + width, oy + height, True)
    for link in STATE["links"]:
        if valid_link(link):
            draw_link(draw_list, pin(boxes[link[0]], "out", link[1]), pin(boxes[link[2]], "in", link[3]),
                      pack(LINK))
    for i, (node, box) in enumerate(zip(STATE["nodes"], boxes)):
        draw_node(draw_list, node, box, i == STATE["selected"], th)
    draw_list.pop_clip_rect()
    if STATE["show_map"]:
        draw_map(draw_list, ox, oy, width, height, boxes)


def draw_key():
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    avail = imgui.get_content_region_available().x
    th = imgui.get_text_line_height()
    cy = y + KEY_H / 2
    cursor = x
    draw_list.add_text(cursor, cy - th / 2, pack(DIM), "Key")
    cursor += imgui.calc_text_size("Key").x + 16
    for kind, label in (("in", "Input pin"), ("out", "Output pin"), ("link", "Link"), ("node", "Selected node")):
        if kind == "in":
            draw_list.add_circle_filled(cursor + PIN_R, cy, PIN_R, pack(IN_PIN), 12)
            cursor += PIN_R * 2
        elif kind == "out":
            draw_list.add_circle_filled(cursor + PIN_R, cy, PIN_R, pack(OUT_PIN), 12)
            cursor += PIN_R * 2
        elif kind == "link":
            draw_link(draw_list, (cursor, cy), (cursor + 24, cy), pack(LINK))
            cursor += 24
        else:
            draw_list.add_rect_filled(cursor, cy - 7, cursor + 24, cy + 7, pack(NODE_BODY), 3)
            draw_list.add_rect(cursor, cy - 7, cursor + 24, cy + 7, pack(ACCENT), 3, 0, 1.5)
            cursor += 24
        cursor += 6
        draw_list.add_text(cursor, cy - th / 2, pack(TEXT), label)
        cursor += imgui.calc_text_size(label).x + 20
    imgui.dummy(avail, KEY_H)


def nodes_table():
    if not STATE["nodes"]:
        imgui.text_disabled("No nodes in the graph.")
        return
    if imgui.begin_table("nodes", 4, imgui.TABLE_BORDERS_HORIZONTAL | imgui.TABLE_ROW_BACKGROUND, 0, 0):
        imgui.table_setup_column("Node", imgui.TABLE_COLUMN_WIDTH_STRETCH, 3.0)
        imgui.table_setup_column("Inputs", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2.0)
        imgui.table_setup_column("Outputs", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2.0)
        imgui.table_setup_column("Done", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_headers_row()
        for i, node in enumerate(STATE["nodes"]):
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.push_id(str(i))
            clicked, _ = imgui.selectable(node["title"], i == STATE["selected"])
            if clicked:
                STATE["selected"] = i
            imgui.pop_id()
            imgui.table_next_column()
            imgui.text(", ".join(node["inputs"]) or "none")
            imgui.table_next_column()
            imgui.text(", ".join(node["outputs"]) or "none")
            imgui.table_next_column()
            imgui.text("%d%%" % round(node["done"] * 100))
        imgui.end_table()


def notes():
    # The panel background goes in channel 0, behind the text drawn in channel 1.
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    left = imgui.get_cursor_pos().x
    avail = imgui.get_content_region_available().x
    draw_list.channels_split(2)
    draw_list.channels_set_current(1)
    imgui.dummy(avail, PANEL_PAD)
    imgui.indent(PANEL_PAD)
    imgui.push_text_wrap_pos(left + avail - PANEL_PAD)
    with imgui.begin_group():
        imgui.text_colored("Notes", *ACCENT)
        imgui.text_wrapped(STATE["note"])
    imgui.pop_text_wrap_pos()
    imgui.unindent(PANEL_PAD)
    imgui.dummy(avail, PANEL_PAD)
    bottom = imgui.get_cursor_screen_pos().y
    draw_list.channels_set_current(0)
    draw_list.add_rect_filled(x, y, x + avail, bottom, pack(PANEL), NODE_ROUND)
    draw_list.channels_merge()


def draw():
    toolbar()
    width = imgui.get_content_region_available().x
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("graph", width, STATE["canvas_height"], True):
        draw_graph(width, STATE["canvas_height"])
    imgui.pop_style_var()
    if STATE["show_key"]:
        draw_key()
    imgui.text("Nodes")
    nodes_table()
    notes()
