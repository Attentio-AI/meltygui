import meltygui_imgui as imgui

TITLE = "Add Data Item"
SIZE = (599, 508)

ROW_NAMES = ["Required", "Relevant", "Constraint", "Read-only", "Calculate"]
DATA_TYPES = ["", "Text", "Number", "Date"]

STATE = {
    "name": "",
    "default": "",
    "data_type": 0,
    "settings_open": True,      # click the Settings heading to fold the section
    "rows": 6,                  # rules in the scrolling list
    "list_h": 198.0,            # height of the scrolling list, held to the room above the buttons
    "checked": [False] * 6,
    "scroll": 18.0,             # scroll of the list; starts away from the top
}

# Where the layout changes abruptly: the list's scroll bar leaves at 234 px, and the window's room caps it at 240.
BREAKS = ("list_h",)

# Layout in window pixels. Change these to move or resize things.
EDGE = 10                       # window edge to content
LABEL_X = 22                    # labels and checkboxes
FIELD_X = 120                   # inputs and the Condition buttons
CONTROL_H = 34                  # inputs, buttons and the combo
TEXT_DY = 10                    # centres a text line in a control row
FRAME_PAD = (6, 10)             # makes framed controls CONTROL_H tall
CHECK_PAD = (3, 3)              # checkboxes keep their small square
CHECK_H = 19                    # a checkbox's frame height with CHECK_PAD
ADD_W = 71
GAP = 12                        # between the default input and Add...
BUTTON_W = 85                   # Help, OK, Cancel
BUTTON_GAP = 4
BUTTON_ROW_H = 42               # the group holding Help, OK and Cancel
BOTTOM_MARGIN = 10              # window bottom to the button row, the buttons stay pinned there
ROW_PITCH = 40                  # one rule: a 34 px control and 6 px gap
HEADER_Y = 186                  # "Rule" and "Condition" above the scrolling list
LIST_X, LIST_Y, LIST_W = 22, 206, 196
LIST_PAD = 6                    # the list to the Settings box edge
CONDITION_X = 125               # the combo and the Condition buttons
TYPE_W = 36
SETTINGS_BOX_W = 216
TOGGLE_W, TOGGLE_H = 60, 19     # the Settings heading as a click target
HEADING_Y = 10                  # top of the "Item" heading; "Settings" sits 4 px under its box
SETTINGS_BOX_TOP = 117
SETTINGS_BOTTOM_CLOSED = 146

WINDOW_BG = (0.975, 0.97, 0.96, 1)   # painted over the window: ImGui fills it before draw()
TEXT = (0.13, 0.13, 0.13, 1)
HEADER_TEXT = (0.42, 0.42, 0.42, 1)
FIELD_BG = (1, 1, 1, 1)
FIELD_HOVER = (0.96, 0.96, 0.96, 1)
BUTTON_BG = (0.92, 0.92, 0.91, 1)
BUTTON_HOVER = (0.86, 0.86, 0.85, 1)
BUTTON_ACTIVE = (0.8, 0.8, 0.79, 1)
GROUP_LINE = (0.74, 0.74, 0.74, 1)


def rule_name(i):
    return ROW_NAMES[i] if i < len(ROW_NAMES) else f"Rule {i + 1}"


def at(x, y):
    imgui.set_cursor_pos((x, y))


def label(x, y, text):
    at(x, y + TEXT_DY)
    imgui.text(text)


def group(draw_list, origin, left, top, right, bottom):
    draw_list.add_rect(origin[0] + left, origin[1] + top, origin[0] + right, origin[1] + bottom, GROUP_LINE)


def buttons_top(height):
    return height - BOTTOM_MARGIN - BUTTON_ROW_H


def settings_bottom(height):
    return buttons_top(height) - 4 if STATE["settings_open"] else SETTINGS_BOTTOM_CLOSED


def list_height(height):
    """The STATE height, held to the room the window leaves between the list and the buttons."""
    room = settings_bottom(height) - LIST_PAD - LIST_Y
    return max(1.0, min(STATE["list_h"], room))


def item_section(draw_list, origin, width):
    group(draw_list, origin, 6, 6, width - 6, 113)
    at(EDGE, HEADING_Y)
    imgui.text("Item")

    label(LABEL_X, 35, "Name:")
    at(FIELD_X, 35)
    imgui.set_next_item_width(width - EDGE - FIELD_X)
    _, STATE["name"] = imgui.input_text("##name", STATE["name"], 256)

    label(LABEL_X, 75, "Default value:")
    at(FIELD_X, 75)
    imgui.set_next_item_width(width - EDGE - ADD_W - GAP - FIELD_X)
    _, STATE["default"] = imgui.input_text("##default", STATE["default"], 256)
    at(width - EDGE - ADD_W, 75)
    imgui.button("Add...", ADD_W, CONTROL_H)


def settings_section(draw_list, origin, width, height):
    is_open = STATE["settings_open"]
    group(draw_list, origin, 6, SETTINGS_BOX_TOP, 6 + SETTINGS_BOX_W, settings_bottom(height))

    at(EDGE, SETTINGS_BOX_TOP + 4)
    if imgui.invisible_button("settings_toggle", TOGGLE_W, TOGGLE_H):
        STATE["settings_open"] = not is_open
    at(EDGE, SETTINGS_BOX_TOP + 4)
    imgui.text("Settings")
    if not is_open:
        return

    label(LABEL_X, 146, "Data type:")
    at(CONDITION_X, 146)
    imgui.set_next_item_width(TYPE_W)
    _, STATE["data_type"] = imgui.combo("##data_type", STATE["data_type"], DATA_TYPES)

    at(LABEL_X, HEADER_Y)
    imgui.text_colored("Rule", *HEADER_TEXT)
    at(CONDITION_X, HEADER_Y)
    imgui.text_colored("Condition", *HEADER_TEXT)
    rules_list(list_height(height))


def rules_list(list_h):
    """Header stays put; the rules scroll in a child window. Its width is taken from ImGui, so a scroll bar narrows the rows."""
    rows = STATE["rows"]
    checked = STATE["checked"]
    at(LIST_X, LIST_Y)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("rules", LIST_W, list_h, False):
        # A hovered list is scrolled by the user, so its scroll is saved; otherwise STATE drives it.
        if imgui.is_window_hovered():
            STATE["scroll"] = imgui.get_scroll_y()
        else:
            imgui.set_scroll_y(STATE["scroll"])
        for i in range(rows):
            y = i * ROW_PITCH
            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECK_PAD)
            at(0, y + (CONTROL_H - CHECK_H) // 2)
            changed, on = imgui.checkbox(f"{rule_name(i)}##check{i}", i < len(checked) and checked[i])
            imgui.pop_style_var()
            if changed:
                checked += [False] * (i + 1 - len(checked))
                checked[i] = on
            at(CONDITION_X - LIST_X, y)
            imgui.button(f"Condition##{i}", imgui.get_content_region_available().x, CONTROL_H)
    imgui.pop_style_var(1)


def button_row(draw_list, origin, width, height):
    top = buttons_top(height)
    group(draw_list, origin, 6, top, width - 6, top + BUTTON_ROW_H)
    y = top + 4
    at(EDGE, y)
    imgui.button("Help", BUTTON_W, CONTROL_H)
    x = width - EDGE - BUTTON_W
    at(x, y)
    imgui.button("Cancel", BUTTON_W, CONTROL_H)
    at(x - BUTTON_GAP - BUTTON_W, y)
    imgui.button("OK", BUTTON_W, CONTROL_H)


def draw():
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, *FIELD_BG)
    imgui.push_style_color(imgui.COLOR_BUTTON, *BUTTON_BG)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *BUTTON_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *BUTTON_ACTIVE)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND_HOVERED, *FIELD_HOVER)
    imgui.push_style_color(imgui.COLOR_CHECK_MARK, *TEXT)

    # Layout is in window pixels; the window's own padding is 8 and is not used.
    width, height = imgui.get_window_width(), imgui.get_window_height()
    cursor = imgui.get_cursor_pos()
    origin = (imgui.get_cursor_screen_pos()[0] - cursor[0], imgui.get_cursor_screen_pos()[1] - cursor[1])
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(origin[0], origin[1], origin[0] + width, origin[1] + height, WINDOW_BG)
    item_section(draw_list, origin, width)
    settings_section(draw_list, origin, width, height)
    button_row(draw_list, origin, width, height)

    imgui.pop_style_color(7)
    imgui.pop_style_var(1)
