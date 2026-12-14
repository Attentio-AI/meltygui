import meltygui_imgui as imgui

TITLE = "Data Labels for all Data Series"
SIZE = (689, 430)

STATE = {
    # Opening fraction of each section: 0 closed, 1 open, between is mid-slide.
    "attributes_open": 1.0,
    "rotate_open": 1.0,
    "leader_open": 1.0,
    "options_open": 1.0,
    "value_number": False,
    "value_percent": False,
    "category": False,
    "series_name": False,
    "legend_key": False,
    "auto_wrap": False,
    "degrees": 0,
    "direction": 0,
    "leader_lines": False,
    "separator": 0,
    "placement": 0,
}

# Geometry in window pixels. Columns and rows are placed at these numbers; change them here.
LEFT_X, LEFT_CONTROL_X = 16, 28
RIGHT_X, RIGHT_CONTROL_X = 367, 379
TOP_Y = 10                      # first heading
SECTION_Y = 35                  # first row under a heading
ROW_H = 34                      # a framed control row
ROW_PITCH = 40                  # row top to the next row top
HEADING_TO_ROW = 25             # heading top to the first row below it
ROTATE_TO_LEADER = 12           # end of the rotate rows to the Leader Lines heading
FORMAT_X, FORMAT_W = 192, 163   # number and percentage format buttons
COMBO_X, COMBO_W = 105, 120     # separator and placement combos
SPIN_X, SPIN_W = 391, 118       # degrees spin box
DEGREES_X = 521
DIRECTION_LABEL_X, DIRECTION_X, DIRECTION_W = 379, 481, 28
FOOTER_W, FOOTER_GAP, MARGIN = 85, 4, 10
FRAME_PAD = (6, 10.5)           # makes combos and the spin box ROW_H tall

ATTRIBUTES = [
    ("value_number", "Value as number"),
    ("value_percent", "Value as percentage"),
    ("category", "Category"),
    ("series_name", "Series name"),
    ("legend_key", "Legend key"),
    ("auto_wrap", "Auto text wrap"),
]
SEPARATORS = ["", ", ", "; ", " | "]
PLACEMENTS = ["", "Above", "Below", "Center", "Outside"]
DIRECTIONS = ["", "Horizontal", "Vertical", "Stacked"]


def rows_height(count):
    return count * ROW_PITCH - (ROW_PITCH - ROW_H)


def window_origin():
    screen, local = imgui.get_cursor_screen_pos(), imgui.get_cursor_pos()
    return screen.x - local.x, screen.y - local.y


def at(x, y):
    imgui.set_cursor_pos((x, y))


def heading(x, y, text):
    at(x, y)
    imgui.text(text)


def centered(x, y, text):
    at(x, y + (ROW_H - imgui.get_text_line_height()) / 2)
    imgui.text(text)


def check(key, x, y, text):
    at(x, y + (ROW_H - imgui.get_frame_height()) / 2)
    _, STATE[key] = imgui.checkbox(text, STATE[key])


def pick(key, x, y, width, items):
    at(x, y)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    imgui.set_next_item_width(width)
    _, STATE[key] = imgui.combo("##" + key, STATE[key], items)
    imgui.pop_style_var()


def section(key, top, full, paint):
    """Reserve the opening share of the section's height and paint its rows at full size behind a clip."""
    share = min(1.0, max(0.0, float(STATE[key])))
    shown = full * share
    if share > 0:
        ox, oy = window_origin()
        draw_list = imgui.get_window_draw_list()
        draw_list.push_clip_rect(ox, oy + top, ox + SIZE[0], oy + top + shown, True)
        paint(top)
        draw_list.pop_clip_rect()
    return top + shown


def attribute_rows(top):
    for i, (key, text) in enumerate(ATTRIBUTES):
        check(key, LEFT_CONTROL_X, top + i * ROW_PITCH, text)
    for i, text in enumerate(["Number format...", "Percentage format..."]):
        at(FORMAT_X, top + i * ROW_PITCH)
        imgui.button(text, FORMAT_W, ROW_H)


def option_rows(top):
    for i, (key, items, text) in enumerate([("separator", SEPARATORS, "Separator"),
                                            ("placement", PLACEMENTS, "Placement")]):
        row = top + i * ROW_PITCH
        centered(LEFT_CONTROL_X, row, text)
        pick(key, COMBO_X, row, COMBO_W, items)


def rotate_rows(top):
    at(SPIN_X, top)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    imgui.set_next_item_width(SPIN_W)
    _, STATE["degrees"] = imgui.input_int("##degrees", STATE["degrees"])
    imgui.pop_style_var()
    centered(DEGREES_X, top, "Degrees")
    row = top + ROW_PITCH
    centered(DIRECTION_LABEL_X, row, "Text direction")
    pick("direction", DIRECTION_X, row, DIRECTION_W, DIRECTIONS)


def leader_rows(top):
    at(RIGHT_CONTROL_X, top)
    _, STATE["leader_lines"] = imgui.checkbox("##leader_lines", STATE["leader_lines"])
    imgui.same_line()
    imgui.push_text_wrap_pos(imgui.get_cursor_screen_pos().x + imgui.get_content_region_available().x - MARGIN)
    imgui.text_wrapped("Connect displaced data labels to data points")
    imgui.pop_text_wrap_pos()


def footer():
    y = SIZE[1] - MARGIN - ROW_H
    cancel_x = SIZE[0] - MARGIN - FOOTER_W
    for x, text in [(MARGIN, "Help"), (cancel_x - FOOTER_GAP - FOOTER_W, "OK"), (cancel_x, "Cancel")]:
        at(x, y)
        imgui.button(text, FOOTER_W, ROW_H)


def draw():
    heading(LEFT_X, TOP_Y, "Text Attributes")
    end = section("attributes_open", SECTION_Y, rows_height(len(ATTRIBUTES)), attribute_rows)
    heading(LEFT_X, end, "Attribute Options")
    section("options_open", end + HEADING_TO_ROW, rows_height(2), option_rows)

    heading(RIGHT_X, TOP_Y, "Rotate Text")
    end = section("rotate_open", SECTION_Y, rows_height(2), rotate_rows)
    heading(RIGHT_X, end + ROTATE_TO_LEADER, "Leader Lines")
    section("leader_open", end + ROTATE_TO_LEADER + HEADING_TO_ROW, ROW_H, leader_rows)

    footer()
