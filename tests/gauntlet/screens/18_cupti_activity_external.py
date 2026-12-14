import meltygui_imgui as imgui

TITLE = "CUPTI Activity External Correlation"
SIZE = (1121, 378)

SUMMARY = "The activity record for correlation with external records."
DETAIL = ("This activity record correlates native CUDA records (e.g. CUDA Driver API, kernels, memcpys, ...) "
          "with records from external APIs such as OpenACC. (CUPTI_ACTIVITY_KIND_EXTERNAL_CORRELATION).")
LINK = (0.18, 0.31, 0.60, 1.0)           # link colour, used for the API links

PAGE_LEFT = 10                           # left edge of the page content (ImGui's own window padding is 8)
PAGE_TOP = 10                            # top edge of the page content
TITLE_SCALE = 1.25                       # the title is a larger font
TITLE_CENTER_X = 590                     # the title block is centred on this x
TYPE_GAP = 8                             # space between a field's type and its name
SEE_INDENT = 40                          # the "See also" link sits under its label

GAP_SUBTITLE = 1                         # vertical gaps between the blocks, in px
GAP_SUMMARY = 4
GAP_FIELDS = 32
GAP_TABLE = 7
GAP_DETAIL = 9
GAP_DETAIL_TEXT = 6
GAP_SEE_ALSO = 22
LINE_GAP_SEE_ALSO = 1                    # "See also:" and its link sit close together

STATE = {
    "details_open": True,                # shows the Detailed Description block
    "detail": DETAIL,                    # its text wraps to the window width
    "row_pad": 1.5,                      # vertical padding of each field row
    "fields": [
        ["uint32_t", "correlationId"],
        ["uint64_t", "externalId"],
        ["CUpti_ExternalCorrelationKind", "externalKind"],
        ["CUpti_ActivityKind", "kind"],
        ["uint32_t", "reserved"],
    ],
}


def center_x(text, x):
    imgui.set_cursor_pos_x(x - imgui.calc_text_size(text).x / 2)


def header():
    imgui.set_window_font_scale(TITLE_SCALE)
    center_x(TITLE, TITLE_CENTER_X)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)

    imgui.dummy(0, GAP_SUBTITLE)
    center_x("[CUPTI Activity API]", TITLE_CENTER_X)
    imgui.text("[")
    imgui.same_line(0, 0)
    imgui.text_colored("CUPTI Activity API", *LINK)
    imgui.same_line(0, 0)
    imgui.text("]")

    imgui.dummy(0, GAP_SUMMARY)
    imgui.text(SUMMARY)
    imgui.same_line(0, 4)
    imgui.text_colored("More...", *LINK)


def fields(rows, row_pad):
    # the type column is as wide as the longest type, so a long type never runs into its name
    type_w = max((imgui.calc_text_size(kind).x for kind, _ in rows), default=0)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (0.0, row_pad))
    if imgui.begin_table("fields", 2, imgui.TABLE_SIZING_FIXED_FIT | imgui.TABLE_NO_PAD_OUTER_X):
        imgui.table_setup_column("type", 0, type_w + TYPE_GAP)
        imgui.table_setup_column("name", 0, 200)
        for kind, name in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.set_cursor_pos_x(PAGE_LEFT + type_w - imgui.calc_text_size(kind).x)
            imgui.text(kind)
            imgui.table_next_column()
            imgui.text_colored(name, *LINK)
        imgui.end_table()
    imgui.pop_style_var()


def draw():
    s = STATE
    imgui.indent(PAGE_LEFT - 8)              # ImGui's window padding is 8, the page starts at PAGE_LEFT
    imgui.dummy(0, PAGE_TOP - 8)
    header()

    imgui.dummy(0, GAP_FIELDS)
    imgui.text("Data Fields")
    imgui.dummy(0, GAP_TABLE)
    fields(s["fields"], s["row_pad"])

    if s["details_open"]:
        imgui.dummy(0, GAP_DETAIL)
        imgui.text("Detailed Description")
        imgui.dummy(0, GAP_DETAIL_TEXT)
        imgui.text_wrapped(s["detail"])
        imgui.dummy(0, GAP_DETAIL_TEXT)
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8.0, LINE_GAP_SEE_ALSO))
        imgui.text("See also:")
        imgui.indent(SEE_INDENT)
        imgui.text_colored("CUpti_ActivityKind", *LINK)
        imgui.unindent(SEE_INDENT)
        imgui.pop_style_var()

    imgui.dummy(0, GAP_SEE_ALSO)
    imgui.text("Field Documentation")
    imgui.unindent(PAGE_LEFT - 8)
