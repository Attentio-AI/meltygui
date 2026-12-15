import meltygui_imgui as imgui

TITLE = "Scene Outliner"
SIZE = (960, 640)

PANE_GAP = 8
PROPS_WIDTH_MIN = 220
TREE_WIDTH_MIN = 380
NAME_LENGTH = 64
FIELD_WIDTH = 150
TYPE_COLUMN_WIDTH = 84
ITEMS_COLUMN_WIDTH = 60
VISIBLE_COLUMN_WIDTH = 64
GREY = (0.6, 0.62, 0.66)

TYPE_LABELS = {"scene": "Scene", "collection": "Collection", "mesh": "Mesh", "light": "Light", "camera": "Camera"}


def node(id, name, kind, children=(), is_open=False, description=""):
    # One object of the scene. children are nodes of the same shape: the tree is as deep as the scene.
    return {"id": id, "name": name, "kind": kind, "children": list(children), "is_open": is_open,
            "visible": True, "location": (0.0, 0.0, 0.0), "color": GREY, "description": description}


STATE = {
    "properties_open": True,
    "props_width": 300,
    "selected": "counter_top",
    "scene": [
        node("kitchen", "Kitchen_Set", "scene", is_open=True, children=[
            node("walls", "Walls", "collection", is_open=True, children=[
                node("wall_north", "Wall_North", "mesh", description="Plaster wall behind the sink, 3.2 m wide."),
                node("wall_east", "Wall_East", "mesh", description="Brick wall with the window cut-out."),
                node("window", "Window_Frame", "mesh"),
            ]),
            node("furniture", "Furniture", "collection", is_open=True, children=[
                node("counter", "Counter", "collection", is_open=True, children=[
                    node("counter_top", "Counter_Top", "mesh", description=(
                        "Oak worktop, 60 mm thick, with a 2 mm bevel on the front edge. "
                        "Its UV layout is shared with Counter_Base so both take one texture.")),
                    node("drawer_left", "Drawer_Left", "mesh", description="Soft-close drawer front."),
                    node("drawer_right", "Drawer_Right", "mesh", description="Soft-close drawer front."),
                ]),
                node("dining_table", "Dining_Table", "mesh", description="Walnut table, 1.8 m."),
                node("chairs", "Chairs", "collection", children=[
                    node("chair_01", "Chair_01", "mesh"),
                    node("chair_02", "Chair_02", "mesh"),
                    node("chair_03", "Chair_03", "mesh"),
                    node("chair_04", "Chair_04", "mesh"),
                ]),
            ]),
            node("lights", "Lights", "collection", is_open=True, children=[
                node("key_light", "Key_Light", "light", description="Area light, 5000 K, from the window."),
                node("fill_light", "Fill_Light", "light"),
            ]),
            node("camera", "Main_Camera", "camera", description="50 mm lens, looking at the counter."),
        ]),
        node("studio", "Studio_Rig", "collection", children=[
            node("backdrop", "Backdrop", "mesh"),
            node("rim_light", "Rim_Light", "light"),
        ]),
    ],
}


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def find_node(nodes, id):
    for n in nodes:
        if n["id"] == id:
            return n
        found = find_node(n["children"], id)
        if found is not None:
            return found
    return None


def set_all_open(nodes, is_open):
    for n in nodes:
        n["is_open"] = is_open
        set_all_open(n["children"], is_open)


def count_nodes(nodes):
    return sum(1 + count_nodes(n["children"]) for n in nodes)


def node_flags(n, selected):
    flags = imgui.TREE_NODE_SPAN_FULL_WIDTH | imgui.TREE_NODE_OPEN_ON_ARROW
    if selected:
        flags |= imgui.TREE_NODE_FRAMED | imgui.TREE_NODE_SELECTED
    if not n["children"]:
        flags |= imgui.TREE_NODE_LEAF | imgui.TREE_NODE_BULLET
    return flags


def draw_node(n):
    # One table row per node; children are drawn inside the open tree push, one row each.
    imgui.table_next_row()
    imgui.table_next_column()
    imgui.push_id(n["id"])
    imgui.set_next_item_open(n["is_open"])
    opened = imgui.tree_node(n["name"], node_flags(n, STATE["selected"] == n["id"]))
    if imgui.is_item_clicked():
        STATE["selected"] = n["id"]
    if n["children"]:
        n["is_open"] = opened
    imgui.table_next_column()
    imgui.text_disabled(TYPE_LABELS[n["kind"]])
    imgui.table_next_column()
    imgui.text(str(len(n["children"])) if n["children"] else "-")
    imgui.table_next_column()
    _, n["visible"] = imgui.checkbox("##visible", n["visible"])
    if opened:
        for child in n["children"]:
            draw_node(child)
        imgui.tree_pop()
    imgui.pop_id()


def draw_toolbar():
    if imgui.button("Expand all"):
        set_all_open(STATE["scene"], True)
    imgui.same_line()
    if imgui.button("Collapse all"):
        set_all_open(STATE["scene"], False)
    imgui.same_line()
    _, STATE["properties_open"] = imgui.checkbox("Properties", STATE["properties_open"])
    imgui.same_line()
    imgui.text_disabled("%d objects" % count_nodes(STATE["scene"]))


def draw_outliner(width, height):
    with imgui.begin_child("outliner", width, height, True):
        if not STATE["scene"]:
            imgui.text_disabled("No objects in this scene.")
            return
        flags = imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS_INNER_HORIZONTAL
        if imgui.begin_table("outliner_table", 4, flags):
            imgui.table_setup_column("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
            imgui.table_setup_column("Type", imgui.TABLE_COLUMN_WIDTH_FIXED, TYPE_COLUMN_WIDTH)
            imgui.table_setup_column("Items", imgui.TABLE_COLUMN_WIDTH_FIXED, ITEMS_COLUMN_WIDTH)
            imgui.table_setup_column("Visible", imgui.TABLE_COLUMN_WIDTH_FIXED, VISIBLE_COLUMN_WIDTH)
            imgui.table_headers_row()
            for n in STATE["scene"]:
                draw_node(n)
            imgui.end_table()


def draw_properties(width, height):
    with imgui.begin_child("properties", width, height, True):
        n = find_node(STATE["scene"], STATE["selected"])
        if n is None:
            imgui.text_disabled("Select an object in the outliner.")
            return
        imgui.text(n["name"])
        imgui.text_disabled(TYPE_LABELS[n["kind"]])
        imgui.separator()
        imgui.push_item_width(FIELD_WIDTH)
        changed, name = imgui.input_text("Name", n["name"], NAME_LENGTH)
        if changed:
            n["name"] = name
        imgui.label_text("Type", TYPE_LABELS[n["kind"]])
        imgui.label_text("Items", str(len(n["children"])))
        _, n["visible"] = imgui.checkbox("Visible in viewport", n["visible"])
        imgui.spacing()
        changed, location = imgui.drag_float3("Location", *n["location"])
        if changed:
            n["location"] = tuple(location)
        changed, color = imgui.color_edit3("Color", *n["color"])
        if changed:
            n["color"] = tuple(color)
        imgui.pop_item_width()
        imgui.spacing()
        imgui.text("Notes")
        imgui.text_wrapped(n["description"] or "No notes.")


def draw():
    draw_toolbar()
    imgui.separator()
    avail = imgui.get_content_region_available()
    if STATE["properties_open"]:
        props_w = clamp(STATE["props_width"], PROPS_WIDTH_MIN, avail.x - TREE_WIDTH_MIN - PANE_GAP)
        tree_w = avail.x - props_w - PANE_GAP
    else:
        tree_w = avail.x
    draw_outliner(tree_w, avail.y)
    if STATE["properties_open"]:
        imgui.same_line()
        draw_properties(props_w, avail.y)
