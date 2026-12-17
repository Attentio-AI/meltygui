import meltygui_imgui as imgui

TITLE = "Chats"
SIZE = (335, 314)

# Positions relative to the content origin (window padding is 8 px), so the first row sits at window y 10
LIST_TOP = 2
TILE_X = 2
CARD_X = 57               # card's left edge, right of the icon tile column
CARD_PAD_X = 10           # text inset inside a card
CARD_PAD_TOP = 7          # title's top inside a card
DETAIL_X = 85             # second detail text, right of the first one
DETAIL_GAP = 10           # title bottom to the detail line
CARD_PAD_BOTTOM = 10
CARD_ROUNDING = 4
COLOR_CARD = (0.16, 0.18, 0.22, 1.0)
COLOR_CARD_SELECTED = (0.22, 0.28, 0.38, 1.0)     # the row named by STATE["selected"]
COLOR_TILE = (0.82, 0.52, 0.22, 1.0)

STATE = {
    "rows": [
        {"title": "Mum: dinner on Sunday", "left": "2 unread", "right": "10:42"},
        {"title": "Ci build failed on main", "left": "Ci bot", "right": "09:15"},
        {"title": "Weekend hike, bring maps", "left": "Sam", "right": "Mon"},
        {"title": "March invoice ready to pay", "left": "Billing", "right": "Sun"},
        {"title": "Release notes for version 2", "left": "Priya", "right": "Sat"},
    ],
    "details": True,      # the detail line under each title
    "gap": 6,             # space between two rows
    "tile": 45,           # the icon tile's side
    "selected": 1,        # the row on the filled background
}


def draw_row(draw_list, row, index, x0, right, top):
    card_left = x0 + CARD_X
    text_left = card_left + CARD_PAD_X
    draw_list.channels_split(2)
    draw_list.channels_set_current(1)              # text is drawn on top of the card
    imgui.push_text_wrap_pos(right - CARD_PAD_X)
    imgui.set_cursor_screen_pos((text_left, top + CARD_PAD_TOP))
    imgui.text(row["title"])
    bottom = imgui.get_item_rect_max().y
    if STATE["details"]:
        imgui.set_cursor_screen_pos((text_left, bottom + DETAIL_GAP))
        imgui.text(row["left"])
        imgui.set_cursor_screen_pos((card_left + DETAIL_X, bottom + DETAIL_GAP))
        imgui.text(row["right"])
        bottom = imgui.get_item_rect_max().y
    imgui.pop_text_wrap_pos()
    card_height = bottom + CARD_PAD_BOTTOM - top
    row_height = max(card_height, STATE["tile"])
    draw_list.channels_set_current(0)              # the card sits behind its text
    fill = COLOR_CARD_SELECTED if index == STATE["selected"] else COLOR_CARD
    draw_list.add_rect_filled(card_left, top, right, top + card_height, fill, CARD_ROUNDING)
    draw_list.channels_merge()
    tile_top = top + (row_height - STATE["tile"]) / 2
    draw_list.add_rect_filled(x0 + TILE_X, tile_top, x0 + TILE_X + STATE["tile"], tile_top + STATE["tile"],
                              COLOR_TILE, CARD_ROUNDING)
    return top + row_height + STATE["gap"]


def draw():
    draw_list = imgui.get_window_draw_list()
    x0, y0 = imgui.get_cursor_screen_pos()
    right = x0 + imgui.get_content_region_available().x    # the card stretches with the window
    if not STATE["rows"]:
        imgui.set_cursor_screen_pos((x0 + CARD_X + CARD_PAD_X, y0 + LIST_TOP))
        imgui.text_disabled("No chats")
        return
    top = y0 + LIST_TOP
    for index, row in enumerate(STATE["rows"]):
        top = draw_row(draw_list, row, index, x0, right, top)
