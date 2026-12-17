import meltygui_imgui as imgui

TITLE = "Files"
SIZE = (900, 640)

PAD = 4                 # frame padding of a button on each side (ImGui default)
GAP = 8                 # spacing between items on a line (ImGui default)
ROW_H = 18              # one row of the file list
HEADER_H = 20           # the list's header row
MORE_H = 22             # the "and N more items" line under the list
DATE_MIN_WIDTH = 620    # narrower than this, the Date column is dropped
FILTER_W = 200
SORT_W = 110
KIND_W = 150
SIZE_W = 80
DATE_W = 150
TABLE_FLAGS = imgui.TABLE_BORDERS_INNER_HORIZONTAL | imgui.TABLE_ROW_BACKGROUND
COLUMNS = (
    ("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 0),
    ("Kind", imgui.TABLE_COLUMN_WIDTH_FIXED, KIND_W),
    ("Size", imgui.TABLE_COLUMN_WIDTH_FIXED, SIZE_W),
    ("Date", imgui.TABLE_COLUMN_WIDTH_FIXED, DATE_W),
)
SORT_ITEMS = ["Name", "Kind", "Size", "Date"]
SORT_KEYS = (
    lambda item: item["name"].lower(),
    lambda item: item["kind"],
    lambda item: item["bytes"],
    lambda item: item["date"],
)

# Which STATE number changes the layout abruptly: the Date column drops at DATE_MIN_WIDTH.
BREAKS = ("width",)

STATE = {
    "width": 860,                 # the file list, a child window of this size
    "height": 380,
    "path": ["Home", "Documents", "Work", "Clients", "Harbor Line", "2026", "Q4", "Invoices", "Scans", "Signed"],
    "items": [
        {"name": "Attachments", "kind": "Folder", "bytes": 0, "date": "2026-11-30 16:40"},
        {"name": "Correspondence", "kind": "Folder", "bytes": 0, "date": "2026-12-01 08:12"},
        {"name": "Drafts", "kind": "Folder", "bytes": 0, "date": "2026-10-14 13:55"},
        {"name": "Signed copies", "kind": "Folder", "bytes": 0, "date": "2026-12-03 10:01"},
        {"name": "Archive 2025", "kind": "Folder", "bytes": 0, "date": "2026-01-22 09:30"},
        {"name": "Harbor Line contract v3.docx", "kind": "Word document", "bytes": 86016, "date": "2026-12-02 09:14"},
        {"name": "Invoice 4471.pdf", "kind": "PDF document", "bytes": 212480, "date": "2026-11-28 17:03"},
        {"name": "Invoice 4472.pdf", "kind": "PDF document", "bytes": 198144, "date": "2026-11-30 10:41"},
        {"name": "Scan 0412.tif", "kind": "TIFF image", "bytes": 4812032, "date": "2026-12-01 08:52"},
        {"name": "Scan 0413.tif", "kind": "TIFF image", "bytes": 4927488, "date": "2026-12-01 08:53"},
        {"name": "Budget 2026.xlsx", "kind": "Excel spreadsheet", "bytes": 143360, "date": "2026-12-10 12:05"},
        {"name": "Site survey notes.md", "kind": "Markdown", "bytes": 6144, "date": "2026-10-19 15:20"},
        {"name": "Quotes.csv", "kind": "CSV file", "bytes": 9216, "date": "2026-09-03 11:48"},
        {"name": "Floor plan rev C.dwg", "kind": "AutoCAD drawing", "bytes": 2457600, "date": "2026-11-12 14:27"},
        {"name": "Photos of the north wall.jpg", "kind": "JPEG image", "bytes": 3145728, "date": "2026-11-18 07:44"},
        {"name": "Insurance certificate.pdf", "kind": "PDF document", "bytes": 401408, "date": "2026-08-27 16:19"},
        {"name": "Payment schedule.ods", "kind": "OpenDocument sheet", "bytes": 38912, "date": "2026-12-05 11:30"},
        {"name": "Meeting minutes 2026-11-18.docx", "kind": "Word document", "bytes": 45056, "date": "2026-11-19 09:02"},
        {"name": "Readme.txt", "kind": "Text document", "bytes": 1024, "date": "2026-07-11 18:47"},
        {"name": "Terms and conditions.pdf", "kind": "PDF document", "bytes": 268288, "date": "2026-06-30 15:08"},
        {"name": "Signed offer letter.pdf", "kind": "PDF document", "bytes": 176128, "date": "2026-12-03 10:00"},
        {"name": "Timesheet week 49.xlsx", "kind": "Excel spreadsheet", "bytes": 61440, "date": "2026-12-07 17:22"},
        {"name": "Subcontractor list.csv", "kind": "CSV file", "bytes": 4608, "date": "2026-10-02 12:36"},
        {"name": "Safety plan.docx", "kind": "Word document", "bytes": 129024, "date": "2026-09-21 08:40"},
        {"name": "Delivery note 88213.pdf", "kind": "PDF document", "bytes": 94208, "date": "2026-11-04 13:15"},
        {"name": "Rent roll Q4.xlsx", "kind": "Excel spreadsheet", "bytes": 77824, "date": "2026-12-09 10:49"},
        {"name": "Lift inspection report.pdf", "kind": "PDF document", "bytes": 1153024, "date": "2026-10-28 14:06"},
        {"name": "Kitchen fit-out quote.pdf", "kind": "PDF document", "bytes": 512000, "date": "2026-11-21 16:58"},
        {"name": "Voice memo 14.m4a", "kind": "Audio", "bytes": 1887436, "date": "2026-12-04 19:10"},
    ],
    "sort": 0,
    "filter": "",
    "selected": "Invoice 4471.pdf",
    "details_open": True,
    "message": "Uploading 3 files to Harbor Line/2026. Scan 0413.tif is waiting for the network share to reconnect, "
               "and 2 names were changed to avoid clashes with files already in this folder.",
}


def size_text(n):
    if n == 0:
        return "--"
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n // 1024} KB"
    return f"{n / 1024 ** 2:.1f} MB"


def first_crumb(names, width):
    """Index of the first folder shown: the last folders that fit, with '+N more' in front of them."""
    sep = imgui.calc_text_size(">").x + 2 * GAP
    more = imgui.calc_text_size(f"+{len(names)} more").x + 2 * PAD + sep
    used = 0.0
    for i in range(len(names) - 1, -1, -1):
        used += imgui.calc_text_size(names[i]).x + 2 * PAD + sep
        if used + (more if i else 0) > width:
            return min(i + 1, len(names) - 1)
    return 0


def draw_path(path, width):
    first = first_crumb(path, width)
    if first:
        imgui.button(f"+{first} more")
        imgui.same_line()
        imgui.text(">")
        imgui.same_line()
    for i in range(first, len(path)):
        if imgui.button(path[i]):
            STATE["path"] = path[: i + 1]
        if i < len(path) - 1:
            imgui.same_line()
            imgui.text(">")
            imgui.same_line()


def draw_toolbar():
    imgui.button("Back")
    imgui.same_line()
    imgui.button("Forward")
    imgui.same_line()
    if imgui.button("Up") and len(STATE["path"]) > 1:
        STATE["path"] = STATE["path"][:-1]
    imgui.same_line()
    imgui.button("New folder")
    imgui.same_line()
    imgui.button("Delete")
    imgui.same_line()
    imgui.set_next_item_width(SORT_W)
    _, STATE["sort"] = imgui.combo("Sort by##sort", STATE["sort"], SORT_ITEMS)
    imgui.same_line()
    imgui.set_next_item_width(FILTER_W)
    _, STATE["filter"] = imgui.input_text_with_hint("##filter", "Filter this folder", STATE["filter"], 64)


def rows_that_fit(count, height):
    """Whole rows that fit under the header, and how many items are left over."""
    fit = max(0, (height - HEADER_H) // ROW_H)
    if count <= fit:
        return count, 0
    fit = max(0, (height - HEADER_H - MORE_H) // ROW_H)
    return fit, count - fit


def draw_list(items, width, height):
    with imgui.begin_child("files", width, height, True):
        if not items:
            imgui.text_disabled("This folder is empty")
            return
        specs = COLUMNS if width >= DATE_MIN_WIDTH else COLUMNS[:3]
        shown, more = rows_that_fit(len(items), height)
        if not imgui.begin_table("file_rows", len(specs), TABLE_FLAGS):
            return
        for title, mode, init in specs:
            imgui.table_setup_column(title, mode, init)
        imgui.table_headers_row()
        for i, item in enumerate(items[:shown]):
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.push_id(str(i))
            clicked, _ = imgui.selectable(item["name"], item["name"] == STATE["selected"], imgui.SELECTABLE_SPAN_ALL_COLUMNS)
            imgui.pop_id()
            if clicked:
                STATE["selected"] = item["name"]
            cells = (item["kind"], size_text(item["bytes"]), item["date"])
            for text in cells[: len(specs) - 1]:
                imgui.table_next_column()
                imgui.text(text)
        imgui.end_table()
        if more:
            imgui.text_disabled(f"and {more} more items")


def draw_details(item, path):
    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Details", None)
    if not STATE["details_open"]:
        return
    if item is None:
        imgui.text_disabled("Select an item to see its details.")
        return
    imgui.text(f"Name: {item['name']}")
    imgui.text(f"Kind: {item['kind']}, {size_text(item['bytes'])}")
    imgui.text(f"Modified: {item['date']}")
    imgui.text_wrapped("Location: " + "/".join(path) + "/" + item["name"])


def draw():
    draw_toolbar()
    imgui.spacing()
    draw_path(STATE["path"], imgui.get_content_region_available().x)
    imgui.spacing()

    filter_text = STATE["filter"].lower()
    visible = sorted(
        [it for it in STATE["items"] if filter_text in it["name"].lower()],
        key=lambda it: (it["kind"] != "Folder", SORT_KEYS[STATE["sort"]](it)),
    )
    draw_list(visible, STATE["width"], STATE["height"])
    imgui.spacing()

    selected = next((it for it in visible if it["name"] == STATE["selected"]), None)
    draw_details(selected, STATE["path"])
    imgui.separator()
    imgui.text(f"{len(visible)} items, {1 if selected else 0} selected")
    imgui.text_wrapped(STATE["message"])
