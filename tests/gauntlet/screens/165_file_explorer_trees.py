import meltygui_imgui as imgui

TITLE = "Files"                  # what the screen is
SIZE = (900, 600)                # the window it is designed for

TOOLBAR_BUTTON_WIDTH = 48
TOOLBAR_SLIDER_WIDTH = 160
SPLIT_GAP = 8                    # space between the list and the details pane
PANE_MIN, PANE_MAX = 200, 420    # bounds of the details pane width
LIST_MIN_WIDTH = 420             # the list never gets narrower than this
STATUS_HEIGHT = 26
SIZE_COLUMN_WIDTH = 96
DATE_COLUMN_WIDTH = 150
STAR_COLUMN_WIDTH = 56
ICON_SIZE = 40
ICON_ROUNDING = 6
SELECTED_ROW_COLOR = (0.20, 0.42, 0.78, 0.45)
FOLDER_ICON_COLOR = (0.93, 0.74, 0.30, 1.0)
FILE_ICON_COLOR = (0.56, 0.68, 0.86, 1.0)
PATH_SEPARATOR = " > "


def file(name, size, date, hidden=False, starred=False):
    return {"name": name, "kind": "file", "size": size, "date": date,
            "hidden": hidden, "starred": starred}


def folder(name, date, children, is_open=False, hidden=False, starred=False):
    return {"name": name, "kind": "folder", "size": None, "date": date,
            "hidden": hidden, "starred": starred, "is_open": is_open, "children": children}


STATE = {
    # The tree: each folder has children, and is_open says whether its row is expanded.
    "tree": folder("Home", "2026-12-14 21:03", [
        folder("Documents", "2026-12-02 09:14", [
            folder("Work", "2026-11-28 10:47", [
                folder("Reports", "2026-12-01 17:40", [
                    file("Q3-summary.pdf", "2.4 MB", "2026-11-30 16:05", starred=True),
                    file("budget-2027.xlsx", "863 KB", "2026-12-01 17:38"),
                    file("board-minutes.docx", "128 KB", "2026-10-14 11:20"),
                ], is_open=True),
                folder("Invoices", "2026-10-02 08:55", [
                    file("invoice-0412.pdf", "212 KB", "2026-10-02 08:55"),
                    file("invoice-0413.pdf", "208 KB", "2026-10-09 13:02"),
                ]),
                folder("Contracts", "2026-09-18 15:31", [
                    file("vendor-agreement.pdf", "1.1 MB", "2026-09-18 15:31"),
                ]),
            ], is_open=True),
            folder("Letters", "2025-05-30 12:00", [
                file("cover-letter.docx", "44 KB", "2025-05-30 12:00"),
            ]),
            file("notes.txt", "4 KB", "2026-12-10 08:12"),
        ], is_open=True),
        folder("Pictures", "2026-08-19 19:22", [
            folder("Holiday 2026", "2026-08-19 19:22", [
                folder("Beach", "2026-08-16 18:40", [
                    file("IMG_2041.jpg", "3.8 MB", "2026-08-16 18:40"),
                    file("IMG_2042.jpg", "4.1 MB", "2026-08-16 18:41"),
                    file("Sunset.png", "1.2 MB", "2026-08-16 20:05"),
                ], is_open=True),
            ], is_open=True),
            folder("Wallpapers", "2025-12-01 10:00", []),
        ], is_open=True),
        folder("Music", "2026-03-11 14:26", [
            file("playlist.m3u", "2 KB", "2026-03-11 14:26"),
        ]),
        folder("Downloads", "2026-12-14 21:03", [
            file("setup-2.6.1.dmg", "184 MB", "2026-12-14 21:03"),
            file("archive.zip", "52 MB", "2026-12-12 07:44"),
            file("receipt.pdf", "96 KB", "2026-12-11 19:30", starred=True),
        ], is_open=True),
        folder(".config", "2026-06-01 09:00", [
            file("settings.toml", "1 KB", "2026-06-01 09:00"),
        ], hidden=True),
    ], is_open=True),
    "selected": "Home/Documents/Work/Reports/Q3-summary.pdf",   # path of the selected entry
    "show_hidden": False,                                        # shows entries starting with a dot
    "pane_width": 280,                                           # details pane width, PANE_MIN..PANE_MAX
    "details_open": True,                                        # the Details header
    "comment": ("Q3 numbers are final. Send the budget draft to Priya before Friday. "
                "Keep the invoice copies in Work until the audit closes in January, "
                "and do not move the contracts folder without asking Tom first."),
}


def find(path):
    parts = path.split("/")
    node = STATE["tree"]
    if parts[0] != node["name"]:
        return None
    for part in parts[1:]:
        node = next((child for child in node["children"] if child["name"] == part), None)
        if node is None:
            return None
    return node


def shown_children(item):
    return [child for child in item["children"] if STATE["show_hidden"] or not child["hidden"]]


def count_shown(item):
    if item["kind"] != "folder":
        return 1
    return 1 + sum(count_shown(child) for child in shown_children(item))


def draw_children(item, key):
    children = shown_children(item)
    if not children:
        imgui.table_next_row()
        imgui.table_next_column()
        imgui.text_disabled("Empty folder")
    for child in children:
        draw_row(child, key + "/" + child["name"])


def draw_row(item, key):
    is_folder = item["kind"] == "folder"
    imgui.table_next_row()
    if STATE["selected"] == key:
        imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0,
                                         imgui.get_color_u32_rgba(*SELECTED_ROW_COLOR))
    imgui.push_id(key)

    imgui.table_next_column()
    if is_folder:
        imgui.set_next_item_open(item["is_open"])
        flags = imgui.TREE_NODE_SPAN_FULL_WIDTH | imgui.TREE_NODE_OPEN_ON_ARROW
    else:
        flags = imgui.TREE_NODE_LEAF | imgui.TREE_NODE_BULLET | imgui.TREE_NODE_SPAN_FULL_WIDTH
    opened = imgui.tree_node(item["name"], flags)
    if imgui.is_item_clicked():
        STATE["selected"] = key
    if is_folder:
        item["is_open"] = opened

    imgui.table_next_column()
    if is_folder:
        count = len(item["children"])
        imgui.text_disabled(f"{count} items")
    else:
        imgui.text(item["size"])

    imgui.table_next_column()
    imgui.text_disabled(item["date"])

    imgui.table_next_column()
    _, item["starred"] = imgui.checkbox("##star", item["starred"])

    if opened:
        if is_folder:
            draw_children(item, key)
        imgui.tree_pop()
    imgui.pop_id()


def draw_tree():
    flags = imgui.TABLE_RESIZABLE | imgui.TABLE_BORDERS_INNER_VERTICAL
    if imgui.begin_table("entries", 4, flags):
        imgui.table_setup_column("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Size", imgui.TABLE_COLUMN_WIDTH_FIXED, SIZE_COLUMN_WIDTH)
        imgui.table_setup_column("Modified", imgui.TABLE_COLUMN_WIDTH_FIXED, DATE_COLUMN_WIDTH)
        imgui.table_setup_column("Star", imgui.TABLE_COLUMN_WIDTH_FIXED, STAR_COLUMN_WIDTH)
        imgui.table_headers_row()
        draw_row(STATE["tree"], STATE["tree"]["name"])
        imgui.end_table()


def draw_details():
    item = find(STATE["selected"])
    if item is None:
        imgui.text_disabled("Select an item to see its details.")
        return
    icon_color = imgui.get_color_u32_rgba(*(FOLDER_ICON_COLOR if item["kind"] == "folder" else FILE_ICON_COLOR))
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + ICON_SIZE, y + ICON_SIZE, icon_color, ICON_ROUNDING)
    imgui.dummy(ICON_SIZE, ICON_SIZE)
    imgui.text_wrapped(item["name"])
    imgui.text_disabled("Folder" if item["kind"] == "folder" else "File")
    imgui.spacing()
    imgui.button("Open", 0, 0)
    imgui.same_line()
    imgui.button("Share", 0, 0)
    imgui.spacing()

    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Details", None)
    if STATE["details_open"]:
        if item["kind"] == "folder":
            rows = [("Items", str(len(item["children"]))), ("Modified", item["date"])]
        else:
            rows = [("Size", item["size"]), ("Modified", item["date"])]
        rows += [("Location", PATH_SEPARATOR.join(STATE["selected"].split("/")[:-1])),
                 ("Starred", "Yes" if item["starred"] else "No")]
        if imgui.begin_table("properties", 2, 0):
            for label, value in rows:
                imgui.table_next_row()
                imgui.table_next_column()
                imgui.text_disabled(label)
                imgui.table_next_column()
                imgui.text_wrapped(value)
            imgui.end_table()

    imgui.spacing()
    imgui.text_disabled("Comment")
    imgui.text_wrapped(STATE["comment"])


def draw():
    parent = STATE["selected"].rsplit("/", 1)[0] if "/" in STATE["selected"] else None
    if imgui.button("Up", TOOLBAR_BUTTON_WIDTH, 0) and parent:
        STATE["selected"] = parent
    imgui.same_line()
    imgui.text(PATH_SEPARATOR.join(STATE["selected"].split("/")[:-1]) or STATE["tree"]["name"])
    imgui.same_line()
    _, STATE["show_hidden"] = imgui.checkbox("Show hidden", STATE["show_hidden"])
    imgui.same_line()
    imgui.set_next_item_width(TOOLBAR_SLIDER_WIDTH)
    _, STATE["pane_width"] = imgui.slider_int("Details width", STATE["pane_width"], PANE_MIN, PANE_MAX)
    imgui.separator()

    avail_w, avail_h = imgui.get_content_region_available()
    body_h = max(80, avail_h - STATUS_HEIGHT)
    pane_w = max(PANE_MIN, min(STATE["pane_width"], avail_w - LIST_MIN_WIDTH - SPLIT_GAP))
    list_w = avail_w - pane_w - SPLIT_GAP

    with imgui.begin_child("list", list_w, body_h, True):
        draw_tree()
    imgui.same_line()
    with imgui.begin_child("details", pane_w, body_h, True):
        draw_details()

    shown = count_shown(STATE["tree"]) - 1
    selected = find(STATE["selected"])
    status = f"{shown} items" + (f", {selected['name']} selected" if selected else ", nothing selected")
    imgui.text_disabled(status)
