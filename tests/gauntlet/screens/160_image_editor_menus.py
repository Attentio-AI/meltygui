import meltygui_imgui as imgui

TITLE = "Image Editor"
SIZE = (980, 640)

STATUS_H = 26                     # status bar height, its text sits on a 3 px padding
STATUS_ZOOM_W = 120               # width of the zoom group at the right of the status bar
RULER_W, RULER_H = 22, 18         # rulers along the canvas's left and top edges
CANVAS_PAD = 16                   # space between the rulers and the picture
TICK_STEP = 50                    # ruler tick spacing, in screen pixels
GAP = 8                           # gap between the canvas and the layers panel
PANEL_MIN_W, CANVAS_MIN_W = 120, 200
THUMB = 12                        # layer colour swatch, square
ZOOM_STEP, ZOOM_MIN, ZOOM_MAX = 25, 25, 800

ACCENT = (0.20, 0.45, 0.85, 1.0)  # colour of the active tool button
CANVAS_BG = (0.17, 0.17, 0.19, 1.0)
RULER_BG = (0.24, 0.24, 0.26, 1.0)
TICK_COL = (0.70, 0.70, 0.74, 1.0)
FRAME_COL = (0.05, 0.05, 0.06, 1.0)

MENU_TITLES = ["File", "Edit", "Image", "Layer", "View", "Help"]
# (label, shortcut, ticked, enabled); None is a separator
MENUS = {
    "File": [
        ("New...", "Ctrl+N", False, True),
        ("Open...", "Ctrl+O", False, True),
        ("Save", "Ctrl+S", False, True),
        ("Save As...", "Ctrl+Shift+S", False, True),
        None,
        ("Export...", "Ctrl+E", False, False),
        ("Close", "Ctrl+W", False, True),
    ],
    "Edit": [
        ("Undo", "Ctrl+Z", False, False),
        ("Redo", "Ctrl+Y", False, False),
        None,
        ("Cut", "Ctrl+X", False, True),
        ("Copy", "Ctrl+C", False, True),
        ("Paste", "Ctrl+V", False, True),
    ],
    "Image": [
        ("Canvas Size...", "", False, True),
        ("Flip Horizontal", "", False, True),
        ("Rotate 90 CW", "Ctrl+R", False, True),
        ("Crop to Selection", "", False, False),
        None,
        ("Show Grid", "Ctrl+'", True, True),
    ],
    "Layer": [
        ("New Layer", "Ctrl+Shift+N", False, True),
        ("Duplicate Layer", "Ctrl+J", False, True),
        ("Merge Down", "Ctrl+E", False, True),
        None,
        ("Layer Visible", "", True, True),
        ("Lock Alpha", "", False, True),
    ],
    "View": [
        ("Zoom In", "Ctrl++", False, True),
        ("Zoom Out", "Ctrl+-", False, True),
        ("Fit to Window", "Ctrl+0", False, True),
        None,
        ("Rulers", "", True, True),
        ("Layers Panel", "", True, True),
    ],
    "Help": [
        ("Shortcuts", "F1", False, True),
        ("About Image Editor", "", False, True),
    ],
}
TOOLS = ["Move", "Select", "Brush", "Eraser", "Fill", "Text", "Crop"]
BLENDS = ["Normal", "Multiply", "Screen", "Overlay"]

# name, width, height, then the palette: sky top, sky bottom, hill, ground, sun
DOCS = [
    ("sketch.png", 640, 480, [(0.55, 0.75, 0.95, 1), (0.88, 0.94, 1.0, 1), (0.30, 0.52, 0.28, 1), (0.36, 0.62, 0.30, 1), (1.0, 0.85, 0.35, 1)]),
    ("logo_v2.psd", 800, 600, [(0.98, 0.70, 0.45, 1), (1.0, 0.92, 0.80, 1), (0.42, 0.22, 0.30, 1), (0.55, 0.30, 0.34, 1), (1.0, 0.95, 0.80, 1)]),
    ("banner.jpg", 1024, 320, [(0.15, 0.20, 0.40, 1), (0.40, 0.45, 0.70, 1), (0.10, 0.12, 0.25, 1), (0.08, 0.10, 0.20, 1), (0.90, 0.90, 1.00, 1)]),
]

NOTE_TEXT = ("Sketch: rough pencil pass for the logo. Keep the outline at 60 percent so the final inked lines on "
             "Lines stand out, and hide Shadow before exporting the PNG for the web.")

STATE = {
    "menu": "Image",               # the open menu title, or None
    "tab": 0,                      # index into DOCS of the active document
    "tool": "Brush",
    "layers_open": True,           # the Layers section, open or collapsed
    "layers": ["Background", "Sketch", "Lines", "Shadow", "Text"],
    "layer": 1,                    # the selected layer row
    "panel_width": 250,            # the right panel's width
    "opacity": 80,
    "blend": 0,
    "note": NOTE_TEXT,
    "zoom": 100,
}


def rgba(c):
    return imgui.get_color_u32_rgba(c[0], c[1], c[2], c[3])


def menu_titles(anchors):
    for label in MENU_TITLES:
        with imgui.begin_menu(label) as menu:
            # where the popup goes: under this title
            anchors[label] = (imgui.get_item_rect_min().x, imgui.get_item_rect_max().y)
            if menu.opened:
                STATE["menu"] = label


def menu_popup(anchors):
    label = STATE["menu"]
    if label not in anchors:
        return
    pid = "menu_" + label
    if not imgui.is_popup_open(pid):
        imgui.open_popup(pid)
    x, bottom = anchors[label]
    imgui.set_next_window_position(x, bottom + 1)
    with imgui.begin_popup(pid) as popup:
        if popup:
            for item in MENUS[label]:
                if item is None:
                    imgui.separator()
                    continue
                name, shortcut, ticked, enabled = item
                clicked, _ = imgui.menu_item(name, shortcut, ticked, enabled)
                if clicked:
                    STATE["menu"] = None


def toolbar():
    for label in ("New", "Open", "Save"):
        imgui.small_button(label)
        imgui.same_line()
    imgui.arrow_button("undo", imgui.DIRECTION_LEFT)
    imgui.same_line()
    imgui.arrow_button("redo", imgui.DIRECTION_RIGHT)
    imgui.same_line(spacing=16)
    for i, tool in enumerate(TOOLS):
        active = tool == STATE["tool"]
        if active:
            imgui.push_style_color(imgui.COLOR_BUTTON, *ACCENT)
        if imgui.small_button(tool):
            STATE["tool"] = tool
        if active:
            imgui.pop_style_color()
        if i < len(TOOLS) - 1:
            imgui.same_line()
    imgui.spacing()


def document_tabs():
    with imgui.begin_tab_bar("documents") as bar:
        if not bar:
            return
        for index, doc in enumerate(DOCS):
            flags = imgui.TAB_ITEM_SET_SELECTED if index == STATE["tab"] else 0
            with imgui.begin_tab_item(doc[0], None, flags) as tab:
                if tab.selected:
                    STATE["tab"] = index
                    work_area(doc)


def work_area(doc):
    avail = imgui.get_content_region_available().x
    panel_w = max(PANEL_MIN_W, min(STATE["panel_width"], avail - CANVAS_MIN_W - GAP))
    canvas(avail - panel_w - GAP, doc)
    imgui.same_line()
    layers_panel(panel_w)


def canvas(width, doc):
    _, doc_w, doc_h, palette = doc
    sky_top, sky_bottom, hill, ground, sun = [rgba(c) for c in palette]
    zoom = STATE["zoom"] / 100
    with imgui.begin_child("canvas", width, 0, True):
        x0, y0 = imgui.get_cursor_screen_pos()
        cw, ch = imgui.get_content_region_available()
        dl = imgui.get_window_draw_list()
        dl.add_rect_filled(x0, y0, x0 + cw, y0 + ch, rgba(CANVAS_BG))

        # the picture, fitted and centred in the room the rulers leave
        room_w = cw - RULER_W - 2 * CANVAS_PAD
        room_h = ch - RULER_H - 2 * CANVAS_PAD
        scale = max(0.05, min(zoom, room_w / doc_w, room_h / doc_h))
        img_w, img_h = doc_w * scale, doc_h * scale
        ix = x0 + RULER_W + max(CANVAS_PAD, (cw - RULER_W - img_w) / 2)
        iy = y0 + RULER_H + max(CANVAS_PAD, (ch - RULER_H - img_h) / 2)
        horizon = iy + img_h * 0.62
        dl.add_rect_filled(ix, iy, ix + img_w, horizon, sky_top)
        dl.add_rect_filled(ix, iy + img_h * 0.3, ix + img_w, horizon, sky_bottom)
        dl.add_triangle_filled(ix, horizon, ix + img_w * 0.35, iy + img_h * 0.25, ix + img_w * 0.8, horizon, hill)
        dl.add_rect_filled(ix, horizon, ix + img_w, iy + img_h, ground)
        dl.add_circle_filled(ix + img_w * 0.78, iy + img_h * 0.22, img_h * 0.10, sun, 32)
        dl.add_rect(ix, iy, ix + img_w, iy + img_h, rgba(FRAME_COL), 0, 0, 1)

        # rulers, labelled in picture pixels
        dl.add_rect_filled(x0, y0, x0 + cw, y0 + RULER_H, rgba(RULER_BG))
        dl.add_rect_filled(x0, y0, x0 + RULER_W, y0 + ch, rgba(RULER_BG))
        for tick in range(0, int(cw - RULER_W), TICK_STEP):
            x = x0 + RULER_W + tick
            dl.add_line(x, y0 + RULER_H - 6, x, y0 + RULER_H, rgba(TICK_COL))
            dl.add_text(x + 2, y0 + 2, rgba(TICK_COL), str(round(tick / zoom)))
        for tick in range(0, int(ch - RULER_H), TICK_STEP):
            y = y0 + RULER_H + tick
            dl.add_line(x0 + RULER_W - 6, y, x0 + RULER_W, y, rgba(TICK_COL))
            dl.add_text(x0 + 2, y + 2, rgba(TICK_COL), str(round(tick / zoom)))


def layers_panel(width):
    with imgui.begin_child("layers", width, 0, True):
        imgui.set_next_item_open(STATE["layers_open"])
        STATE["layers_open"], _ = imgui.collapsing_header("Layers", None)
        if STATE["layers_open"]:
            layers = STATE["layers"]
            if imgui.small_button("+"):
                layers.append(f"Layer {len(layers) + 1}")
            imgui.same_line()
            if imgui.small_button("-") and layers:
                del layers[min(STATE["layer"], len(layers) - 1)]
            imgui.spacing()
            if layers:
                selected = min(STATE["layer"], len(layers) - 1)
                if imgui.begin_table("layer_rows", 2, imgui.TABLE_BORDERS_INNER_HORIZONTAL):
                    imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, THUMB + 4)
                    imgui.table_setup_column("Layer", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
                    for i, name in enumerate(layers):
                        imgui.push_id(str(i))
                        imgui.table_next_row()
                        imgui.table_next_column()
                        x, y = imgui.get_cursor_screen_pos()
                        imgui.dummy(THUMB, THUMB)
                        imgui.get_window_draw_list().add_rect_filled(
                            x, y, x + THUMB, y + THUMB, rgba(THUMB_COLOURS[i % len(THUMB_COLOURS)]))
                        imgui.table_next_column()
                        clicked, _ = imgui.selectable(name, i == selected)
                        if clicked:
                            STATE["layer"] = i
                        imgui.pop_id()
                    imgui.end_table()
            else:
                imgui.text_disabled("No layers. Press + to add one.")
        imgui.separator()
        imgui.push_item_width(-80)
        _, STATE["opacity"] = imgui.slider_int("Opacity", STATE["opacity"], 0, 100)
        _, STATE["blend"] = imgui.combo("Blend", STATE["blend"], BLENDS)
        imgui.pop_item_width()
        imgui.separator()
        imgui.text_disabled("Notes")
        imgui.text_wrapped(STATE["note"])


THUMB_COLOURS = [(0.9, 0.9, 0.9, 1), (0.95, 0.55, 0.25, 1), (0.3, 0.6, 0.95, 1), (0.4, 0.4, 0.45, 1), (0.85, 0.3, 0.6, 1)]


def status_bar(doc):
    name, doc_w, doc_h, _ = doc
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (8, 3))
    with imgui.begin_child("status", 0, STATUS_H, False):
        width = imgui.get_content_region_available().x
        imgui.text(f"{name}   {doc_w} x {doc_h} px   RGB/8")
        imgui.same_line(position=width - STATUS_ZOOM_W)
        if imgui.small_button("-"):
            STATE["zoom"] = max(ZOOM_MIN, STATE["zoom"] - ZOOM_STEP)
        imgui.same_line()
        imgui.text(f"{STATE['zoom']}%")
        imgui.same_line()
        if imgui.small_button("+"):
            STATE["zoom"] = min(ZOOM_MAX, STATE["zoom"] + ZOOM_STEP)
    imgui.pop_style_var()


def draw():
    tab = min(max(STATE["tab"], 0), len(DOCS) - 1)
    main_h = imgui.get_content_region_available().y - STATUS_H - 4
    anchors = {}
    with imgui.begin_child("editor", 0, main_h, True, imgui.WINDOW_MENU_BAR):
        with imgui.begin_menu_bar() as bar:
            if bar:
                menu_titles(anchors)
        menu_popup(anchors)
        toolbar()
        document_tabs()
    status_bar(DOCS[tab])
