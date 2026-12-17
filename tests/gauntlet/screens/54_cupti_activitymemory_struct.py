import meltygui_imgui as imgui

TITLE = "CUpti_ActivityMemory Struct Reference"
SIZE = (1146, 490)

WINDOW_PADDING = (10, 10)
CELL_PADDING = (4, 1)          # x 4 puts the type column's right edge at 176 and the names at 184
TYPE_COLUMN_WIDTH = 170
NAME_COLUMN_WIDTH = 90
TITLE_SCALE = 1.3              # the title is a larger line than the body text
TITLE_SHIFT = 17               # the title block sits this far right of the window centre
TITLE_GAP = 8                  # space between the subtitle and the intro line
FIELDS_GAP = 24                # space above the Data Fields heading
HEADING_TO_ROWS = 9            # space between the Data Fields heading and its table
DETAIL_GAP = 16                # space above the Detailed Description heading
HEADING_TO_TEXT = 7            # space between a heading and the text under it

INTRO = "The activity record for memory. More..."
FIELD_HEADING = "Data Fields"
DETAIL_HEADING = "Detailed Description"
DETAIL_TEXT = ("This activity record represents a memory allocation and free operation "
               "(CUPTI_ACTIVITY_KIND_MEMORY). This activity record provides a single record for the "
               "memory allocation and memory release operations.")
NOTE_TEXT = ("Note: It is recommended to move to the new activity record CUpti_ActivityMemory3 enabled "
             "using the kind CUPTI_ACTIVITY_KIND_MEMORY2. CUpti_ActivityMemory3 provides separate records "
             "for memory allocation and memory release operations. This allows to correlate the "
             "corresponding driver and runtime API activity record with the memory operation.")
DOC_HEADING = "Field Documentation"

STATE = {
    "fields_open": True,            # the Data Fields section, toggled by its header
    "fields": [                     # one row per member: [type, name]
        ["uint64_t", "address"], ["uint64_t", "allocPC"], ["uint64_t", "bytes"],
        ["uint32_t", "contextId"], ["uint32_t", "deviceId"], ["uint64_t", "end"],
        ["uint64_t", "freePC"], ["CUpti_ActivityKind", "kind"],
        ["CUpti_ActivityMemoryKind", "memoryKind"], ["const char *", "name"],
        ["uint32_t", "processId"], ["uint64_t", "start"],
    ],
    "row_height": 16,               # minimum height of a member row
    "note": NOTE_TEXT,              # wraps to the window width
}


def centred_text(text):
    free = imgui.get_content_region_available().x
    imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + (free - imgui.calc_text_size(text).x) / 2 + TITLE_SHIFT)
    imgui.text(text)


def right_text(text):
    free = imgui.get_content_region_available().x
    imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + free - imgui.calc_text_size(text).x)
    imgui.text(text)


def title_block():
    imgui.set_window_font_scale(TITLE_SCALE)
    centred_text(TITLE)
    imgui.set_window_font_scale(1.0)
    centred_text("[CUPTI Activity API]")
    imgui.dummy(0, TITLE_GAP)
    imgui.text(INTRO)


def fields_section():
    imgui.dummy(0, FIELDS_GAP)
    imgui.set_next_item_open(STATE["fields_open"])
    STATE["fields_open"], _ = imgui.collapsing_header(FIELD_HEADING, None)
    if not STATE["fields_open"]:
        return
    imgui.dummy(0, HEADING_TO_ROWS)
    if imgui.begin_table("fields", 2):
        imgui.table_setup_column("type", imgui.TABLE_COLUMN_WIDTH_FIXED, TYPE_COLUMN_WIDTH)
        imgui.table_setup_column("name", imgui.TABLE_COLUMN_WIDTH_FIXED, NAME_COLUMN_WIDTH)
        for kind, name in STATE["fields"]:
            imgui.table_next_row(0, STATE["row_height"])
            imgui.table_next_column()
            right_text(kind)
            imgui.table_next_column()
            imgui.text(name)
        imgui.end_table()


def detail_section():
    imgui.dummy(0, DETAIL_GAP)
    imgui.text(DETAIL_HEADING)
    imgui.dummy(0, HEADING_TO_TEXT)
    imgui.text_wrapped(DETAIL_TEXT)
    imgui.text_wrapped(STATE["note"])
    imgui.dummy(0, DETAIL_GAP)
    imgui.text(DOC_HEADING)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, WINDOW_PADDING)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, CELL_PADDING)
    for color in (imgui.COLOR_HEADER, imgui.COLOR_HEADER_HOVERED, imgui.COLOR_HEADER_ACTIVE):
        imgui.push_style_color(color, 0, 0, 0, 0)
    title_block()
    fields_section()
    detail_section()
    imgui.pop_style_color(3)
    imgui.pop_style_var(2)
