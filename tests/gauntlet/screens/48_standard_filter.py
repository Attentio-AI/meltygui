import meltygui_imgui as imgui

TITLE = "Standard Filter"
SIZE = (477, 230)

# Layout values, in pixels. The grid's columns are fixed except Value, which takes the rest.
GRID_INDENT = 12         # grid starts this far right of the content edge
OPERATOR_WIDTH = 73      # table column widths, cell padding included
FIELD_WIDTH = 90
CONDITION_WIDTH = 90
OPERATOR_BUTTON = 69     # the controls inside those columns
FIELD_BUTTON = 86
BUTTON_WIDTH = 85        # Help, OK and Cancel
HEADER_HEIGHT = 27       # header row height; the rows below start where it ends
ROW_GAP = 6              # space between rows of controls
HEADER_LABELS = ("Operator", "Field name", "Condition", "Value")

STATE = {
    "criteria": [
        {"operator": "", "field": "- none -", "condition": "=", "value": ""},
        {"operator": "AND", "field": "- none -", "condition": "", "value": ""},
        {"operator": "AND", "field": "- none -", "condition": "", "value": ""},
    ],
    "grid_shown": True,      # the criteria grid; hidden, the buttons move up
    "row_height": 34,        # height of every control in the grid
}


def draw_grid():
    row_h = STATE["row_height"]
    imgui.indent(GRID_INDENT)
    if imgui.begin_table("criteria", 4):
        imgui.table_setup_column("Operator", imgui.TABLE_COLUMN_WIDTH_FIXED, OPERATOR_WIDTH)
        imgui.table_setup_column("Field name", imgui.TABLE_COLUMN_WIDTH_FIXED, FIELD_WIDTH)
        imgui.table_setup_column("Condition", imgui.TABLE_COLUMN_WIDTH_FIXED, CONDITION_WIDTH)
        imgui.table_setup_column("Value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1)
        imgui.table_next_row(0, HEADER_HEIGHT)
        for label in HEADER_LABELS:
            imgui.table_next_column()
            imgui.text(label)
        for number, row in enumerate(STATE["criteria"]):
            imgui.table_next_row(0, row_h + ROW_GAP)
            imgui.push_id(str(number))
            imgui.table_next_column()
            if number:
                imgui.button(row["operator"], OPERATOR_BUTTON, row_h)
            imgui.table_next_column()
            imgui.button(row["field"], FIELD_BUTTON, row_h)
            imgui.table_next_column()
            imgui.button(row["condition"] or "##condition", FIELD_BUTTON, row_h)
            imgui.table_next_column()
            width = imgui.get_content_region_available().x
            _, row["value"] = imgui.input_text_multiline("##value", row["value"], 256, width, row_h)
            imgui.pop_id()
        imgui.end_table()
    imgui.unindent(GRID_INDENT)


def draw_buttons():
    imgui.indent(-2)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (2, 4))
    if imgui.begin_table("buttons", 4):
        imgui.table_setup_column("Help", imgui.TABLE_COLUMN_WIDTH_FIXED, BUTTON_WIDTH + 4)
        imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1)
        imgui.table_setup_column("OK", imgui.TABLE_COLUMN_WIDTH_FIXED, BUTTON_WIDTH + 4)
        imgui.table_setup_column("Cancel", imgui.TABLE_COLUMN_WIDTH_FIXED, BUTTON_WIDTH + 4)
        imgui.table_next_row(0, STATE["row_height"] + 8)
        imgui.table_next_column()
        imgui.button("Help", BUTTON_WIDTH, STATE["row_height"])
        imgui.table_next_column()
        imgui.table_next_column()
        imgui.button("OK", BUTTON_WIDTH, STATE["row_height"])
        imgui.table_next_column()
        imgui.button("Cancel", BUTTON_WIDTH, STATE["row_height"])
        imgui.end_table()
    imgui.pop_style_var()
    imgui.unindent(-2)


def draw():
    imgui.indent(2)
    imgui.dummy(0, 2)
    imgui.text("Criteria")
    if STATE["grid_shown"]:
        draw_grid()
        imgui.dummy(0, 2)
    draw_buttons()
    imgui.unindent(2)
