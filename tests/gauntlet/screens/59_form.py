import meltygui_imgui as imgui

TITLE = "Form"
SIZE = (320, 171)
STATE = {
    "rows": [["Full name", "Jane Smith"], ["Department", "Finance"],
             ["Postcode", "LS1 4AP"], ["Code", "42"]],
    "row_gap": 17,        # space between rows, below each field
    "field_width": 170,   # width of a field panel, from FIELD_X rightwards
}

LEFT, TOP = 10, 10              # first label's corner in the window
LABEL_DY = 4                    # label text sits this far below its row top
FIELD_X = 140                   # field panels start here
FIELD_H = 25                    # minimum field panel height
FIELD_PAD_X, FIELD_PAD_Y = 12, 4
PANEL_FILL = (0.2, 0.2, 0.23, 1)    # field background, lighter than the window
PANEL_EDGE = (0.45, 0.45, 0.5, 1)


def draw():
    draw_list = imgui.get_window_draw_list()
    draw_list.channels_split(2)     # channel 0: panels, channel 1: content
    row_top = TOP
    for label, value in STATE["rows"]:
        draw_list.channels_set_current(1)
        with imgui.begin_group():
            imgui.set_cursor_pos((LEFT, row_top + LABEL_DY))
            imgui.text(label)
            imgui.set_cursor_pos((FIELD_X, row_top))
            with imgui.begin_group():
                imgui.dummy(STATE["field_width"], FIELD_H)
                imgui.set_cursor_pos((FIELD_X + FIELD_PAD_X, row_top + FIELD_PAD_Y))
                imgui.push_text_wrap_pos(FIELD_X + STATE["field_width"] - FIELD_PAD_X)
                imgui.text_wrapped(value)
                imgui.pop_text_wrap_pos()
                text_bottom = imgui.get_item_rect_max().y + FIELD_PAD_Y
            # The field group's box is the panel: read it here, before the row group ends.
            x0, y0 = imgui.get_item_rect_min()
            x1, y1 = imgui.get_item_rect_max()
        y1 = max(y1, text_bottom)
        draw_list.channels_set_current(0)
        draw_list.add_rect_filled(x0, y0, x1, y1, PANEL_FILL, 2)
        draw_list.add_rect(x0, y0, x1, y1, PANEL_EDGE, 2)
        row_top += (y1 - y0) + STATE["row_gap"]
    draw_list.channels_set_current(1)
    draw_list.channels_merge()
