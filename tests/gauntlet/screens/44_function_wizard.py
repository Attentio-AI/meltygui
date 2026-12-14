import meltygui_imgui as imgui

TITLE = "Function Wizard"
SIZE = (560, 319)
STATE = {
    "pane_width": 192,     # the function list on the left; the right column follows its width
    "args": ["Number1: 1", "Number2: 2", "Text: a longer text that wraps onto a second line in a narrow window"],
    "function_result": "",
    "formula": "",
    "result": "",
    "path": "",
    "array": False,
}

WINDOW_PADDING = (6, 6)
FRAME_PADDING = (6, 10)        # frames and labels 33 px tall, as the original's inputs and buttons
CHECKBOX_PADDING = (3, 3)      # the Array box, small as in the original
ITEM_SPACING = (4, 6)
ARG_SPACING_Y = 12             # gap between argument rows
PANE_HEIGHT = 225
COLUMN_GAP = 4                 # the right column starts this far after the pane
LABEL_RIGHT = 168              # labels end here, from the right column's left edge
INPUT_LEFT = 180               # inputs start here, from the right column's left edge
FX_LEFT = 37                   # the small "fx" text
BUTTON_W = 85
BUTTON_H = 34
BUTTON_GAP = 4
HELP_GAP = 14                  # between Help and Back
BUTTONS = ["Help", "< Back", "Next >", "OK", "Cancel"]
BROWSE_W = 36                  # the "..." button after the path input


def label_right(text, min_x=0):
    imgui.same_line(max(min_x, LABEL_RIGHT - imgui.calc_text_size(text).x))
    imgui.align_text_to_frame_padding()
    imgui.text(text)


def draw_pane(width):
    imgui.begin_child("functions", width, PANE_HEIGHT, True)
    with imgui.begin_tab_bar("pane_tabs") as bar:
        if bar.opened:
            for name in ("Functions", "Structure"):
                with imgui.begin_tab_item(name):
                    pass
    imgui.end_child()


def draw_top_row(right_w):
    imgui.indent(FX_LEFT)
    imgui.align_text_to_frame_padding()
    imgui.text("fx")
    imgui.unindent(FX_LEFT)
    label_right("Function result:", FX_LEFT + 26)
    imgui.same_line(INPUT_LEFT)
    imgui.set_next_item_width(right_w - INPUT_LEFT)
    _, STATE["function_result"] = imgui.input_text("##function_result", STATE["function_result"], 256)


def draw_args():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_SPACING[0], ARG_SPACING_Y))
    for arg in STATE["args"]:
        imgui.text_wrapped(arg)
    imgui.pop_style_var()


def draw_formula(right_w):
    imgui.align_text_to_frame_padding()
    imgui.text("Formula:")
    label_right("Result:")
    imgui.same_line(INPUT_LEFT)
    imgui.set_next_item_width(right_w - INPUT_LEFT)
    _, STATE["result"] = imgui.input_text("##result", STATE["result"], 256)
    _, STATE["formula"] = imgui.input_text_multiline("##formula", STATE["formula"], 1024, right_w - 4, 46)


def draw_bottom(content_w):
    imgui.set_next_item_width(content_w - BROWSE_W - 6)
    _, STATE["path"] = imgui.input_text("##path", STATE["path"], 256)
    imgui.same_line()
    imgui.button("...", BROWSE_W, BUTTON_H)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECKBOX_PADDING)
    _, STATE["array"] = imgui.checkbox("Array", STATE["array"])
    imgui.pop_style_var()
    cancel_x = content_w - BUTTON_W
    for i, name in enumerate(BUTTONS):
        x = cancel_x - (len(BUTTONS) - 1 - i) * (BUTTON_W + BUTTON_GAP)
        if i == 0:
            x -= HELP_GAP - BUTTON_GAP
        imgui.same_line(x)
        imgui.button(name, BUTTON_W, BUTTON_H)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, WINDOW_PADDING)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PADDING)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)

    content_w = imgui.get_content_region_available().x
    pane_w = STATE["pane_width"]
    right_w = content_w - pane_w - COLUMN_GAP

    imgui.columns(2, "top", False)
    imgui.set_column_width(0, pane_w + COLUMN_GAP)
    draw_pane(pane_w)
    imgui.next_column()
    draw_top_row(right_w)
    draw_args()
    draw_formula(right_w)
    imgui.columns(1)

    draw_bottom(content_w)

    imgui.pop_style_var()
    imgui.pop_style_var()
    imgui.pop_style_var()
