"""Sine plot: a painted chart with a title, axis labels, a legend and a draggable plot height."""
import math

import meltygui_imgui as imgui

TITLE = "Sine plot"
SIZE = (620, 500)

STATE = {
    "title": "This is a plot of $y=sin(x)$",
    "x_title": "This is the $x$ axis",
    "legend": True,                                                   # click "sin(x)" to show or hide
    "plot_height": 368.3,                                             # drag the plot's bottom-right corner
    "y_labels": ["$0$", "$0.2$", "$0.4$", "$0.6$", "$0.8$", "$1$"],   # bottom to top, evenly spaced
    "x_labels": ["$0$", "$1$", "$2$", "$3$", "$4$", "$5$", "$6$"],    # left to right, evenly spaced
}

# Layout in window coordinates. Edit these to move the plot, its labels or its margins.
PLOT_TOP = 64.1
PLOT_LEFT = 90.2
RIGHT_MARGIN = 27          # plot's right edge to the content's right edge; the plot stretches with the window
X_SPAN = 6.3               # x labels spread over 0..6.3 across the plot width
Y_LABEL_GAP = 8            # y labels to the left axis
TICK = 5
TITLE_CENTRE_Y = 37
X_LABEL_CENTRE_GAP = 18    # x labels' centre below the plot's bottom edge
X_TITLE_CENTRE_GAP = 45
LEGEND_CENTRE = (-67, 18)  # legend text's right edge and centre line, from the plot's top right corner
Y_TITLE_X = 16             # left edge of the stacked y title
Y_TITLE_LINE = 14
CURVE_SAMPLES = 64         # the sine is drawn as a polyline of this many segments, over 0..pi
CURVE_WIDTH = 1.5
LEGEND_SAMPLE = (9, 49)    # legend line sample, from the legend text's right edge
MIN_PLOT_HEIGHT = 120
MAX_PLOT_HEIGHT = 368.3    # keeps the x labels and x title inside the window
GRAB = 14                  # invisible corner handle

PAPER = (0.98, 0.98, 0.99, 1.0)
PANEL_INSET = 10           # the panel's edge, measured 10 px in from the window
PANEL_EDGE = (0.86, 0.86, 0.9, 1.0)
INK = (0.12, 0.12, 0.16, 1.0)
AXIS = (0.25, 0.25, 0.3, 1.0)
CURVE = (0.6, 0.0, 1.0, 1.0)
Y_TITLE_LINES = ("This is", "the $y$", "axis")   # ImGui cannot rotate text, so the title is stacked


def draw():
    pad_x, pad_y = imgui.get_style().window_padding
    origin_x, origin_y = imgui.get_cursor_screen_pos()
    origin_x, origin_y = origin_x - pad_x, origin_y - pad_y
    width = imgui.get_content_region_available().x + 2 * pad_x
    draw_list = imgui.get_window_draw_list()

    def at(x, y):
        return origin_x + x, origin_y + y

    def label(x, y, text, align="left"):
        """Text whose vertical centre is y; align says which part of the text x is."""
        size = imgui.calc_text_size(text)
        x -= {"left": 0, "centre": size.x / 2, "right": size.x}[align]
        draw_list.add_text(*at(x, y - size.y / 2), INK, text)

    left, top = PLOT_LEFT, PLOT_TOP
    right = width - RIGHT_MARGIN
    height = STATE["plot_height"]
    bottom = top + height
    centre_x = (left + right) / 2

    draw_list.add_rect_filled(*at(0, 0), *at(SIZE[0], SIZE[1]), PAPER)
    draw_list.add_rect(*at(PANEL_INSET, PANEL_INSET), *at(SIZE[0] - PANEL_INSET, SIZE[1] - PANEL_INSET), PANEL_EDGE)
    label(centre_x, TITLE_CENTRE_Y, STATE["title"], "centre")

    draw_list.add_rect(*at(left, top), *at(right, bottom), AXIS, 0, 0, 1)
    x_step = (right - left) / X_SPAN
    for k in range(CURVE_SAMPLES):
        a, b = math.pi * k / CURVE_SAMPLES, math.pi * (k + 1) / CURVE_SAMPLES
        draw_list.add_line(*at(left + a * x_step, bottom - math.sin(a) * height),
                           *at(left + b * x_step, bottom - math.sin(b) * height), CURVE, CURVE_WIDTH)
    steps = len(STATE["y_labels"]) - 1
    for i, text in enumerate(STATE["y_labels"]):
        y = bottom - (i / steps if steps else 0) * height
        draw_list.add_line(*at(left, y), *at(left + TICK, y), AXIS)
        draw_list.add_line(*at(right - TICK, y), *at(right, y), AXIS)
        label(left - Y_LABEL_GAP, y, text, "right")

    for i, text in enumerate(STATE["x_labels"]):
        x = left + i * x_step
        draw_list.add_line(*at(x, top), *at(x, top + TICK), AXIS)
        draw_list.add_line(*at(x, bottom - TICK), *at(x, bottom), AXIS)
        label(x, bottom + X_LABEL_CENTRE_GAP, text, "centre")
    label(centre_x, bottom + X_TITLE_CENTRE_GAP, STATE["x_title"], "centre")

    for i, text in enumerate(Y_TITLE_LINES):
        label(Y_TITLE_X, (top + bottom) / 2 + (i - 1) * Y_TITLE_LINE, text)

    # The legend's room is always reserved, so a click brings it back after it is hidden.
    legend_x, legend_y = right + LEGEND_CENTRE[0], top + LEGEND_CENTRE[1]
    imgui.set_cursor_screen_pos(at(legend_x - 60, legend_y - 10))
    if imgui.invisible_button("legend", 66, 20):
        STATE["legend"] = not STATE["legend"]
    if STATE["legend"]:
        label(legend_x, legend_y, "sin(x)", "right")
        draw_list.add_line(*at(legend_x + LEGEND_SAMPLE[0], legend_y), *at(legend_x + LEGEND_SAMPLE[1], legend_y), CURVE, CURVE_WIDTH)

    imgui.set_cursor_screen_pos(at(right - GRAB / 2, bottom - GRAB / 2))
    imgui.invisible_button("corner", GRAB, GRAB)
    if imgui.is_item_active():
        STATE["plot_height"] = min(MAX_PLOT_HEIGHT, max(MIN_PLOT_HEIGHT, height + imgui.get_io().mouse_delta.y))
