import meltygui_imgui as imgui

TITLE = "File Services"
SIZE = (442, 415)
STATE = {
    "form_width": 422,        # main region, a child window that wide; narrower, each label sits above its control
    "show_remember": True,
    "show_repository": True,
    "more_open": False,       # the More menu under the buttons, below BUTTONS_BREAK
    "type": 0,
    "host": "",
    "port": 0,
    "share": "",
    "user": "",
    "password": "",
    "remember": False,
    "repository": 0,
    "label": "",
    "root": "",
}
# labels stack above their fields below STACK_W, the Port field wraps when the host field gets narrow, and the buttons collapse to More below BUTTONS_BREAK
BREAKS = ("form_width",)

MARGIN = 10                # window edge to the first control
ROW_H = 34                 # a framed control and its row
FRAME_PAD = (8, 10.5)      # text height plus 2 x 10.5 makes a ROW_H frame
CHECK_PAD = (3, 5)         # a 23 px checkbox
ITEM_GAP = 6               # between rows, and between side by side pieces
COL_GAP = 12               # label column to control column
LABEL_W = 71               # widest label, "Password:"
STACK_W = 300              # main regions narrower than this stack each label above its control
HOST_MIN_W = 120           # below this the Port field wraps onto its own line
PORT_W = 128               # the port spin box
BTN_W = 85
BUTTONS_BREAK = 360        # below this Help and Delete collapse into one More button, and the three buttons share the row
BTN_GAP = 4
RELOAD_W = 36
BLUE = (0.25, 0.55, 0.9, 1.0)
TYPES = ["", "Windows share", "WebDAV", "FTP"]
REPOSITORIES = ["", "default", "backup"]


def field(label, draw, column=LABEL_W + COL_GAP):
    """Label, then its control at `column`; a narrow region puts the control under the label."""
    beside = imgui.get_content_region_available().x >= STACK_W
    imgui.align_text_to_frame_padding()
    imgui.text(label)
    if beside:
        imgui.same_line(column)
    draw(imgui.get_content_region_available().x)


def text_input(key, flags=0):
    def draw(width):
        imgui.set_next_item_width(width)
        _, STATE[key] = imgui.input_text(f"##{key}", STATE[key], 256, flags)
    return draw


def combo(key, items):
    def draw(width):
        imgui.set_next_item_width(width)
        _, STATE[key] = imgui.combo(f"##{key}", STATE[key], items)
    return draw


def host(width):
    port_w = imgui.calc_text_size("Port:").x
    rest = port_w + ITEM_GAP + PORT_W
    beside = width - rest - ITEM_GAP >= HOST_MIN_W
    imgui.set_next_item_width(width - rest - ITEM_GAP if beside else width)
    _, STATE["host"] = imgui.input_text("##host", STATE["host"], 256)
    if beside:
        imgui.same_line()
    imgui.align_text_to_frame_padding()
    imgui.text("Port:")
    imgui.same_line()
    imgui.set_next_item_width(PORT_W)
    _, STATE["port"] = imgui.input_int("##port", STATE["port"])


def repository(width):
    imgui.set_next_item_width(width - RELOAD_W - ITEM_GAP)
    _, STATE["repository"] = imgui.combo("##repository", STATE["repository"], REPOSITORIES)
    imgui.same_line()
    imgui.button("##reload", RELOAD_W, ROW_H)
    x0, y0 = imgui.get_item_rect_min()
    x1, y1 = imgui.get_item_rect_max()
    imgui.get_window_draw_list().add_circle((x0 + x1) / 2, (y0 + y1) / 2, 7, BLUE, 16, 2)


def remember_row(column):
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECK_PAD)
    imgui.indent(column)
    _, STATE["remember"] = imgui.checkbox("Remember password", STATE["remember"])
    imgui.unindent(column)
    imgui.pop_style_var()


def more_menu(width):
    if imgui.button("More", width, ROW_H):
        STATE["more_open"] = not STATE["more_open"]
    x, bottom = imgui.get_item_rect_min().x, imgui.get_item_rect_max().y
    if STATE["more_open"]:
        if not imgui.is_popup_open("more_menu"):
            imgui.open_popup("more_menu")
        imgui.set_next_window_position(x, bottom + 2)
        if imgui.begin_popup("more_menu"):
            imgui.selectable("Help", False)
            imgui.selectable("Delete", False)
            imgui.end_popup()
        else:
            STATE["more_open"] = False


def buttons(width):
    if width >= BUTTONS_BREAK:
        imgui.button("Help", BTN_W, ROW_H)
        imgui.same_line()
        imgui.button("Delete", BTN_W, ROW_H)
        button_w = BTN_W
    else:
        button_w = min(BTN_W, (width - 2 * BTN_GAP) / 3)
        more_menu(button_w)
    imgui.same_line(width - 2 * button_w - BTN_GAP)     # OK and Cancel stay at the right edge
    imgui.button("OK", button_w, ROW_H)
    imgui.same_line()
    imgui.button("Cancel", button_w, ROW_H)


def draw():
    imgui.set_cursor_pos((MARGIN, MARGIN))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_GAP, ITEM_GAP))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("main", STATE["form_width"], 0, False):
        beside = imgui.get_content_region_available().x >= STACK_W
        column = LABEL_W + COL_GAP if beside else 0
        field("Type:", combo("type", TYPES), imgui.calc_text_size("Type:").x + COL_GAP)
        imgui.spacing()
        field("Host:", host)
        field("Share:", text_input("share"))
        field("User:", text_input("user"))
        field("Password:", text_input("password", imgui.INPUT_TEXT_PASSWORD))
        if STATE["show_remember"]:
            remember_row(column)
        if STATE["show_repository"]:
            field("Repository:", repository)
        field("Label:", text_input("label"))
        field("Root:", text_input("root"))
        imgui.spacing()
        buttons(imgui.get_content_region_available().x)
    imgui.pop_style_var()
    imgui.pop_style_var()
    imgui.pop_style_var()
