import json

import meltygui_imgui as imgui

TITLE = "JSON Inspector"     # what the screen is
SIZE = (1000, 640)           # the window it is designed for

TREE_MIN_WIDTH = 360         # the tree takes what the details pane leaves, never less
DETAIL_WIDTH = 320           # the details pane beside the tree, while STATE["show_details"]
FACT_LABEL_WIDTH = 80
GAP = 8
TYPE_WIDTH = 84
LENGTH_WIDTH = 96
MODIFIED_WIDTH = 96
PIN_WIDTH = 60
SLIDER_WIDTH = 180
INDENT_MIN, INDENT_MAX = 8.0, 32.0

CONTAINER_KINDS = ("object", "array")
KIND_COLOR = {
    "object": (0.55, 0.75, 1.00, 1.0),
    "array": (0.60, 0.90, 0.60, 1.0),
    "string": (0.95, 0.80, 0.50, 1.0),
    "number": (0.90, 0.60, 0.90, 1.0),
    "bool": (0.75, 0.75, 0.75, 1.0),
    "null": (0.60, 0.60, 0.60, 1.0),
}


def leaf(name, kind, value):
    return {"name": name, "kind": kind, "value": value, "children": [], "open": False, "pinned": False, "modified": ""}


def branch(name, kind, children, is_open=False, modified="2026-12-14"):
    if kind == "array":  # array items are named by their index: "[0]", "[1]"...
        for index, child in enumerate(children):
            child["name"] = f"[{index}]"
    return {"name": name, "kind": kind, "value": None, "children": list(children), "open": is_open,
            "pinned": False, "modified": modified}


# Everything that changes at run time. The tree's open flags live on each node.
STATE = {
    "show_details": True,       # the details pane beside the tree
    "indent": 16.0,             # tree indentation per level
    "note": "Read only copy of orders-2026-12.json from the export folder. Edits made here last for this session only.",
    "selected": "store/orders/[0]/items/[0]",   # path of the selected node, names joined by "/"
    "document": [
        branch("store", "object", [
            leaf("name", "string", "Harbour Coffee Co."),
            leaf("id", "number", 4821),
            leaf("active", "bool", True),
            leaf("notes", "null", None),
            branch("address", "object", [
                leaf("street", "string", "14 Quay Street"),
                leaf("city", "string", "Bristol"),
                leaf("postal", "string", "BS1 4DJ"),
            ]),
            branch("orders", "array", [
                branch("", "object", [
                    leaf("id", "string", "ord-88012"),
                    leaf("status", "string", "shipped"),
                    leaf("placed", "string", "2026-12-02"),
                    leaf("total", "number", 84.5),
                    branch("items", "array", [
                        branch("", "object", [
                            leaf("sku", "string", "BEAN-DRK-250"),
                            leaf("qty", "number", 2),
                            leaf("price", "number", 12.25),
                            branch("tags", "array", [
                                leaf("", "string", "whole bean"),
                                leaf("", "string", "dark roast"),
                            ]),
                        ]),
                        branch("", "object", [
                            leaf("sku", "string", "CUP-CER-300"),
                            leaf("qty", "number", 4),
                            leaf("price", "number", 4.50),
                            branch("tags", "array", [
                                leaf("", "string", "ceramic"),
                                leaf("", "string", "300 ml"),
                            ]),
                        ]),
                    ], is_open=True),
                    branch("options", "object", [
                        leaf("gift_wrap", "bool", False),
                        leaf("message", "string", "Happy birthday, Mira. Please leave at the side door if no one answers."),
                    ]),
                ], is_open=True),
                branch("", "object", [
                    leaf("id", "string", "ord-88019"),
                    leaf("status", "string", "packing"),
                    leaf("placed", "string", "2026-12-11"),
                    leaf("total", "number", 23.0),
                    branch("items", "array", [
                        branch("", "object", [
                            leaf("sku", "string", "FILT-PPR-100"),
                            leaf("qty", "number", 1),
                            leaf("price", "number", 6.0),
                            branch("tags", "array", []),
                        ]),
                    ]),
                    branch("options", "object", [
                        leaf("gift_wrap", "bool", True),
                        leaf("message", "null", None),
                    ]),
                ]),
            ], is_open=True),
        ], is_open=True),
        branch("settings", "object", [
            leaf("currency", "string", "GBP"),
            leaf("tax_rate", "number", 0.2),
            branch("channels", "array", [
                leaf("", "string", "web"),
                leaf("", "string", "market"),
            ]),
        ]),
    ],
}


def find_node(items, path):
    found = None
    for name in path.split("/"):
        found = next((item for item in items if item["name"] == name), None)
        if found is None:
            return None
        items = found["children"]
    return found


def set_open(items, is_open):
    for item in items:
        if item["kind"] in CONTAINER_KINDS:
            item["open"] = is_open
            set_open(item["children"], is_open)


def length_text(item):
    if item["kind"] == "object":
        return f"{len(item['children'])} keys"
    if item["kind"] == "array":
        return f"{len(item['children'])} items"
    if item["kind"] == "string":
        return f"{len(item['value'])} chars"
    return "-"


def to_plain(item):
    if item["kind"] == "object":
        return {child["name"]: to_plain(child) for child in item["children"]}
    if item["kind"] == "array":
        return [to_plain(child) for child in item["children"]]
    return item["value"]


def draw_row(item, path):
    imgui.table_next_row()
    imgui.table_next_column()
    container = item["kind"] in CONTAINER_KINDS
    flags = imgui.TREE_NODE_SPAN_FULL_WIDTH | imgui.TREE_NODE_OPEN_ON_ARROW
    if path == STATE["selected"]:
        flags |= imgui.TREE_NODE_SELECTED
    imgui.push_id(path)
    if container:
        imgui.set_next_item_open(item["open"])
        opened = imgui.tree_node(item["name"], flags)
        item["open"] = opened
    else:
        opened = imgui.tree_node(item["name"], flags | imgui.TREE_NODE_LEAF | imgui.TREE_NODE_BULLET)
    if imgui.is_item_clicked():
        STATE["selected"] = path

    imgui.table_next_column()
    imgui.text_colored(item["kind"], *KIND_COLOR[item["kind"]])
    imgui.table_next_column()
    imgui.text_disabled(length_text(item))
    imgui.table_next_column()
    imgui.text_disabled(item["modified"])
    imgui.table_next_column()
    _, item["pinned"] = imgui.checkbox("##pin", item["pinned"])

    if opened:
        draw_rows(item["children"], path)
        imgui.tree_pop()
    imgui.pop_id()


def draw_rows(items, parent=""):
    for item in items:
        draw_row(item, f"{parent}/{item['name']}" if parent else item["name"])


def draw_toolbar():
    if imgui.button("Expand all"):
        set_open(STATE["document"], True)
    imgui.same_line()
    if imgui.button("Collapse all"):
        set_open(STATE["document"], False)
    imgui.same_line()
    _, STATE["show_details"] = imgui.checkbox("Details", STATE["show_details"])
    imgui.same_line()
    imgui.set_next_item_width(SLIDER_WIDTH)
    _, STATE["indent"] = imgui.slider_float("Indent", STATE["indent"], INDENT_MIN, INDENT_MAX)
    if STATE["note"]:
        imgui.text_wrapped(STATE["note"])
    imgui.separator()


def draw_tree(width):
    with imgui.begin_child("tree", width, 0, True):
        if not STATE["document"]:
            imgui.text_disabled("No document loaded.")
        elif imgui.begin_table("tree_table", 5, imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS_INNER_HORIZONTAL):
            imgui.table_setup_column("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
            imgui.table_setup_column("Type", imgui.TABLE_COLUMN_WIDTH_FIXED, TYPE_WIDTH)
            imgui.table_setup_column("Length", imgui.TABLE_COLUMN_WIDTH_FIXED, LENGTH_WIDTH)
            imgui.table_setup_column("Modified", imgui.TABLE_COLUMN_WIDTH_FIXED, MODIFIED_WIDTH)
            imgui.table_setup_column("Pin", imgui.TABLE_COLUMN_WIDTH_FIXED, PIN_WIDTH)
            imgui.table_headers_row()
            imgui.push_style_var(imgui.STYLE_INDENT_SPACING, STATE["indent"])
            draw_rows(STATE["document"])
            imgui.pop_style_var()
            imgui.end_table()


def draw_details(width):
    with imgui.begin_child("details", width, 0, True):
        item = find_node(STATE["document"], STATE["selected"])
        if item is None:
            imgui.text_disabled("Select a node in the tree.")
            return
        facts = [
            ("Path", STATE["selected"]),
            ("Type", item["kind"]),
            ("Length", length_text(item)),
            ("Modified", item["modified"] or "-"),
            ("Pinned", "yes" if item["pinned"] else "no"),
        ]
        if imgui.begin_table("facts", 2, imgui.TABLE_BORDERS_INNER_HORIZONTAL):
            imgui.table_setup_column("Field", imgui.TABLE_COLUMN_WIDTH_FIXED, FACT_LABEL_WIDTH)
            imgui.table_setup_column("Value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
            for label, text in facts:
                imgui.table_next_row()
                imgui.table_next_column()
                imgui.text_disabled(label)
                imgui.table_next_column()
                imgui.text_wrapped(text)
            imgui.end_table()
        imgui.spacing()
        imgui.text_disabled("JSON")
        imgui.text_wrapped(json.dumps(to_plain(item), indent=2))


def draw():
    draw_toolbar()
    tree_width = 0   # 0 fills the rest of the row
    if STATE["show_details"]:
        tree_width = max(TREE_MIN_WIDTH, imgui.get_content_region_available().x - DETAIL_WIDTH - GAP)
    draw_tree(tree_width)
    if STATE["show_details"]:
        imgui.same_line()
        draw_details(DETAIL_WIDTH)
