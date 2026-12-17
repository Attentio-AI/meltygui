import meltygui_imgui as imgui

TITLE = "Compress Image"
SIZE = (704, 439)

STATE = {
    "use_png": True,                 # which compression radio is picked
    "jpeg_quality": 80,              # 0 to 100
    "png_level": 6,                  # 0 to 9
    "reduce": False,                 # the checkbox; the fields below stay as they are
    "width": 1,
    "height": 1,
    "resolution": 0,                 # index into RESOLUTIONS
    "interpolation": 0,              # index into INTERPOLATIONS
    "row_gap": 6,                    # space between the resolution rows
    "info_open": True,               # the Image Information rows; click the heading to toggle
    "info": [["Type:", "???"], ["Actual dimensions:", "???"],
             ["Apparent dimensions:", "???"], ["Image size:", "???"]],
}

RESOLUTIONS = ["", "72", "96", "150", "300"]
INTERPOLATIONS = ["", "Nearest", "Bilinear", "Bicubic"]

# Sizes in pixels. Change them here; the panels and the footer follow.
CONTROL_H = 34                    # slider, input, combo and button height
TALL_PADDING = (6, 10.5)          # frame padding that makes a control CONTROL_H tall
INFO_PITCH = 25                   # one row of Image Information, text plus gap
INFO_LABEL_X = 26
INFO_VALUE_X = 182
FIELD_X = 456                     # resolution fields
LABEL_RIGHT = 444                 # resolution labels end here
PANEL_PAD = 4                     # panel outline to its last item
PANEL_EDGE = 6                    # panel outline to the window edge
FOOTER_GAP = 7                    # Image Information to the buttons
BUTTON_W = 85
WINDOW_PAD = 10                   # footer buttons to the right edge

BG_COL = (0.95, 0.95, 0.96, 1.0)
LINE_COL = (0.72, 0.74, 0.78, 1.0)
STYLE_COLORS = [
    (imgui.COLOR_TEXT, 0.12, 0.12, 0.12, 1.0),
    (imgui.COLOR_FRAME_BACKGROUND, 1.0, 1.0, 1.0, 1.0),
    (imgui.COLOR_FRAME_BACKGROUND_HOVERED, 0.93, 0.95, 0.98, 1.0),
    (imgui.COLOR_BUTTON, 0.94, 0.94, 0.94, 1.0),
    (imgui.COLOR_BUTTON_HOVERED, 0.88, 0.92, 0.97, 1.0),
    (imgui.COLOR_BUTTON_ACTIVE, 0.80, 0.84, 0.90, 1.0),
    (imgui.COLOR_SLIDER_GRAB, 0.30, 0.52, 0.78, 1.0),
    (imgui.COLOR_CHECK_MARK, 0.25, 0.45, 0.72, 1.0),
]


def tall(call, *args):
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, TALL_PADDING)
    result = call(*args)
    imgui.pop_style_var()
    return result


def draw():
    ox, oy = imgui.get_window_position()
    ww, wh = imgui.get_window_size()
    dl = imgui.get_window_draw_list()
    dl.channels_split(2)
    dl.add_rect_filled(ox, oy, ox + ww, oy + wh, BG_COL)   # channel 0: painted after the content is laid out
    dl.channels_set_current(1)
    for color in STYLE_COLORS:
        imgui.push_style_color(*color)

    def at(x, y):
        imgui.set_cursor_screen_pos((ox + x, oy + y))

    def label(text, x, y, h=CONTROL_H, right=None):
        if right is not None:
            x = right - imgui.calc_text_size(text).x
        at(x, y + (h - imgui.get_text_line_height()) / 2)
        imgui.text(text)

    # Compression, left column
    label("Compression", 10, 10, h=19)
    at(22, 35)
    if imgui.radio_button("JPEG Quality", not STATE["use_png"]):
        STATE["use_png"] = False
    at(22, 104)
    if imgui.radio_button("PNG Compression", STATE["use_png"]):
        STATE["use_png"] = True

    def slider_and_input(y, key, lo, hi):
        at(34, y)
        imgui.set_next_item_width(150)
        _, value = tall(imgui.slider_int, f"##{key}", STATE[key], lo, hi)
        at(190, y)
        imgui.set_next_item_width(118)
        _, value = tall(imgui.input_int, f"##{key}_input", value)
        STATE[key] = min(hi, max(lo, value))

    slider_and_input(64, "jpeg_quality", 0, 100)
    slider_and_input(133, "png_level", 0, 9)
    comp_bottom = 133 + CONTROL_H + PANEL_PAD

    # Resolution, right column
    unit_x = ww - 33
    field_w = unit_x - 12 - FIELD_X
    label("Resolution", 320, 10, h=19)
    at(332, 35)
    _, STATE["reduce"] = imgui.checkbox("Reduce image resolution to:", STATE["reduce"])
    pitch = CONTROL_H + STATE["row_gap"]
    y = 64

    def field(y, key, text, unit=""):
        label(text, 0, y, right=LABEL_RIGHT)
        at(FIELD_X, y)
        imgui.set_next_item_width(field_w)
        _, STATE[key] = tall(imgui.input_int, f"##{key}", STATE[key])
        if unit:
            label(unit, unit_x, y)

    def choice(y, key, text, items, unit=""):
        label(text, 0, y, right=LABEL_RIGHT)
        at(FIELD_X, y)
        imgui.set_next_item_width(field_w)
        _, STATE[key] = tall(imgui.combo, f"##{key}", STATE[key], items)
        if unit:
            label(unit, unit_x, y)

    field(y, "width", "Width:", "px")
    y += pitch
    field(y, "height", "Height:", "px")
    y += pitch
    choice(y, "resolution", "Resolution:", RESOLUTIONS, "DPI")
    y += pitch
    choice(y, "interpolation", "Interpolation:", INTERPOLATIONS)
    res_bottom = y + CONTROL_H + PANEL_PAD

    # Image Information, full width below both columns
    info_top = max(comp_bottom, res_bottom) - 2
    title_y = info_top + 4
    title_w = imgui.calc_text_size("Image Information").x
    at(10, title_y)
    if imgui.invisible_button("info_toggle", title_w, 19):
        STATE["info_open"] = not STATE["info_open"]
    label("Image Information", 10, title_y, h=19)
    y = title_y + 19 + 6
    info_bottom = title_y + 19 + PANEL_PAD
    if STATE["info_open"]:
        wrap_w = ww - 10 - INFO_VALUE_X
        for name, value in STATE["info"]:
            label(name, INFO_LABEL_X, y, h=19)
            at(INFO_VALUE_X, y + 1)
            imgui.push_text_wrap_pos(ww - 10)
            imgui.text_wrapped(value)
            imgui.pop_text_wrap_pos()
            lines = imgui.calc_text_size(value, False, wrap_w).y
            y += max(INFO_PITCH, lines + 8)
        at(INFO_LABEL_X, y)
        tall(imgui.button, "Calculate New Size:", 150, CONTROL_H)
        label("???", INFO_VALUE_X, y)
        y += CONTROL_H
        info_bottom = y + PANEL_PAD

    # Footer buttons, right aligned to the window edge
    footer_top = info_bottom + FOOTER_GAP
    at(10, footer_top)
    tall(imgui.button, "Help", BUTTON_W, CONTROL_H)
    at(ww - WINDOW_PAD - 2 * BUTTON_W - 4, footer_top)
    tall(imgui.button, "OK", BUTTON_W, CONTROL_H)
    at(ww - WINDOW_PAD - BUTTON_W, footer_top)
    tall(imgui.button, "Cancel", BUTTON_W, CONTROL_H)

    for _ in STYLE_COLORS:
        imgui.pop_style_color()
    dl.channels_set_current(0)
    edge = PANEL_EDGE
    dl.add_rect(ox + edge, oy + edge, ox + 314, oy + comp_bottom, LINE_COL)
    dl.add_rect(ox + 316, oy + edge, ox + ww - edge, oy + res_bottom, LINE_COL)
    dl.add_rect(ox + edge, oy + info_top, ox + ww - edge, oy + info_bottom, LINE_COL)
    dl.add_rect(ox + edge, oy + footer_top - 5, ox + ww - edge, oy + footer_top + CONTROL_H + 5, LINE_COL)
    dl.channels_merge()
