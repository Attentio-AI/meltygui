import meltygui_imgui as imgui

TITLE = "Menu"
SIZE = (105, 199)

GROUP_PAD = 3    # padding inside each group outline

STATE = {
    "row_gap": 7,        # gap between rows in a group: row pitch is text line + this
    "group_gap": 18,     # gap between group outlines
    "show_last": True,   # shows the last group (Preferences, Help)
    "picked": "",        # row last clicked, drawn highlighted
    "groups": [
        ["New file", "Open file", "Save copy"],
        ["Undo", "Redo"],
        ["Settings", "Help"],
    ],
}


def group_height(rows):
    # rows at the row pitch, plus the outline: border and padding on both sides
    return len(rows) * (imgui.get_text_line_height() + STATE["row_gap"]) + 2 * GROUP_PAD - 2


def draw_group(index, rows):
    width = imgui.get_content_region_available().x
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (GROUP_PAD, GROUP_PAD))
    with imgui.begin_child(f"group{index}", width, group_height(rows), True):
        imgui.pop_style_var()
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, STATE["row_gap"]))
        for label in rows:
            clicked, _ = imgui.selectable(label, STATE["picked"] == label)
            if clicked:
                STATE["picked"] = label
        imgui.pop_style_var()


def draw():
    groups = STATE["groups"] if STATE["show_last"] else STATE["groups"][:-1]
    with imgui.begin_child("menu", 0, 0, False, imgui.WINDOW_NO_SCROLLBAR):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, STATE["group_gap"]))
        for index, rows in enumerate(groups):
            draw_group(index, rows)
        imgui.pop_style_var()
