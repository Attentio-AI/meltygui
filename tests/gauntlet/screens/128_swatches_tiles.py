import meltygui_imgui as imgui

TITLE = "Palette Manager"        # what the screen is
SIZE = (1000, 680)              # the window it is designed for

# Layout values, tune here
SIDEBAR_W = 200                 # group list on the left
COLUMN_GAP = 8                  # between the sidebar and the main region
TILE_INSET = 6                  # colour block inset inside a tile
TILE_CAPTION_H = 40             # strip under the colour: name and hex
TILE_ROUNDING = 4
TILE_BG = (0.16, 0.17, 0.19, 1.0)
TEXT = (0.92, 0.92, 0.93, 1.0)
TEXT_DIM = (0.60, 0.62, 0.66, 1.0)

# STATE numbers where the grid jumps (a column added or dropped, a caption cut)
BREAKS = ("main_width", "tile_w")

STATE = {
    "main_width": 760,          # width of the grid's child window
    "tile_w": 140,              # tile size
    "tile_h": 104,
    "gap": 12,                  # space between tiles
    "group": "Warm Neutrals",   # the group the grid shows
    "details_open": True,
    "note": ("Swatches are kept in named groups and exported with their hex values. "
             "Tiles fill each row as far as the width allows, and the sidebar counts the "
             "swatches in every group. Hex values are shown in upper case, and a name "
             "too long for its tile is cut with an ellipsis."),
    "swatches": [
        {"name": "Oat Milk", "hex": "#EFE6D2", "group": "Warm Neutrals"},
        {"name": "Sand Dune", "hex": "#D9C7A3", "group": "Warm Neutrals"},
        {"name": "Clay Pot", "hex": "#B5714F", "group": "Warm Neutrals"},
        {"name": "Terracotta", "hex": "#C8643B", "group": "Warm Neutrals"},
        {"name": "Cocoa", "hex": "#6B4A3A", "group": "Warm Neutrals"},
        {"name": "Umber Shade", "hex": "#8C6A4E", "group": "Warm Neutrals"},
        {"name": "Linen", "hex": "#F4EEE3", "group": "Warm Neutrals"},
        {"name": "Harbor Blue", "hex": "#1F4E79", "group": "Ocean"},
        {"name": "Tide Pool", "hex": "#3C8DAD", "group": "Ocean"},
        {"name": "Glacier", "hex": "#BFE3EA", "group": "Ocean"},
        {"name": "Deep Sea", "hex": "#0B2545", "group": "Ocean"},
        {"name": "Seafoam", "hex": "#8FD3C4", "group": "Ocean"},
        {"name": "Coral Reef", "hex": "#F08A6C", "group": "Ocean"},
        {"name": "Moss", "hex": "#4E6B3A", "group": "Forest"},
        {"name": "Fern", "hex": "#7FA66B", "group": "Forest"},
        {"name": "Pine Needle", "hex": "#2E4A33", "group": "Forest"},
        {"name": "Lichen", "hex": "#B7C9A0", "group": "Forest"},
        {"name": "Bark", "hex": "#5A4632", "group": "Forest"},
    ],
}


def hex_to_rgba(hex_text):
    value = hex_text.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (r, g, b, 1.0)


def fit_text(text, width):
    # Cut with "..." until it fits; the length is measured, not guessed
    if imgui.calc_text_size(text).x <= width:
        return text
    cut = text
    while cut and imgui.calc_text_size(cut + "...").x > width:
        cut = cut[:-1]
    return cut + "..."


def columns_for(width, tile_w, gap):
    return max(1, (width + gap) // max(1, tile_w + gap))


def group_names(swatches):
    return list(dict.fromkeys(s["group"] for s in swatches))


def paint_tile(swatch, x, y):
    draw_list = imgui.get_window_draw_list()
    w, h = STATE["tile_w"], STATE["tile_h"]
    draw_list.add_rect_filled(x, y, x + w, y + h, TILE_BG, TILE_ROUNDING)
    block_bottom = y + h - TILE_CAPTION_H
    draw_list.add_rect_filled(x + TILE_INSET, y + TILE_INSET, x + w - TILE_INSET, block_bottom,
                              hex_to_rgba(swatch["hex"]), TILE_ROUNDING)
    text_w = w - 2 * TILE_INSET
    draw_list.add_text(x + TILE_INSET, block_bottom + 4, TEXT, fit_text(swatch["name"], text_w))
    draw_list.add_text(x + TILE_INSET, block_bottom + 21, TEXT_DIM,
                       fit_text(swatch["hex"].upper(), text_w))


def draw_grid(items):
    tile_w, tile_h, gap = STATE["tile_w"], STATE["tile_h"], STATE["gap"]
    width = STATE["main_width"]
    columns = columns_for(width, tile_w, gap)
    rows = -(-len(items) // columns)
    height = max(rows, 1) * (tile_h + gap) - gap
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("grid", width, height, False):
        origin = imgui.get_cursor_screen_pos()
        if not items:
            imgui.text_disabled("No swatches in this group")
        for i, swatch in enumerate(items):
            x = origin.x + (i % columns) * (tile_w + gap)
            y = origin.y + (i // columns) * (tile_h + gap)
            imgui.set_cursor_screen_pos((x, y))
            imgui.invisible_button(f"tile{i}", tile_w, tile_h)
            paint_tile(swatch, x, y)
    imgui.pop_style_var()


def add_swatch(group):
    count = sum(1 for s in STATE["swatches"] if s["group"] == group) + 1
    STATE["swatches"].append({"name": f"New swatch {count}", "hex": "#808080", "group": group})


def draw_groups(swatches):
    with imgui.begin_child("groups", SIDEBAR_W, 0, True):
        names = group_names(swatches)
        if not names:
            imgui.text_disabled("No groups yet")
        for name in names:
            count = sum(1 for s in swatches if s["group"] == name)
            clicked, _ = imgui.selectable(f"{name}  ({count})", name == STATE["group"])
            if clicked:
                STATE["group"] = name


def draw_main(swatches):
    group = STATE["group"]
    items = [s for s in swatches if s["group"] == group]
    with imgui.begin_group():
        imgui.text(f"{group}, {len(items)} swatches")
        draw_grid(items)
        imgui.spacing()
        imgui.set_next_item_open(STATE["details_open"])
        STATE["details_open"], _ = imgui.collapsing_header("Details", None)
        if STATE["details_open"]:
            imgui.text_wrapped(STATE["note"])
        imgui.spacing()
        if imgui.button("Add swatch"):
            add_swatch(group)
        imgui.same_line()
        imgui.button("Export CSS")


def draw():
    swatches = STATE["swatches"]
    imgui.set_window_font_scale(1.4)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.text_disabled(f"{len(group_names(swatches))} groups, {len(swatches)} colours")
    imgui.separator()
    draw_groups(swatches)
    imgui.same_line(0, COLUMN_GAP)
    draw_main(swatches)
