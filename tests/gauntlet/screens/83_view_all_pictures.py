import meltygui_imgui as imgui

TITLE = "View all pictures in a folder"
SIZE = (617, 857)
STATE = {"width": 597, "height": 837, "show_return_note": True, "show_gallery_note": True}

PAGE_X, PAGE_Y = 10, 10       # where the main region starts in the window
BODY_SCALE = 1.1              # the body text's size, closer to the source's line height
HEADING_SCALE = 1.5           # headings are the body font, larger
HEADING_GAP = 26              # space under a heading
BLOCK_GAP = 34                # space between a paragraph and the next block
STEP_GAP = 10                 # space between numbered steps and their notes
STEP_INDENT = 40              # step text starts this far into the region
NUMBER_RIGHT = 32             # step numbers end here, right aligned

# Each block: ("heading", text), ("text", text) or ("steps", [(body, note, state_key), ...]).
# A note is shown while its state key is True, or always when the key is None.
PAGE = [
    ("heading", "View all pictures in a folder"),
    ("text", "You can quickly browse through all of the pictures in a folder by opening one of the pictures and "
             "then clicking the Next and Previous buttons on the left and right of the displayed image (for example). "
             "You can also view an image gallery, with small previews of all of the pictures in a folder shown at once."),
    ("heading", "Browse through all pictures in a folder"),
    ("text", "If you have a folder containing several pictures, you can conveniently browse through all of the "
             "pictures without having to open them individually."),
    ("steps", [
        ("Open any one of the pictures from the folder you want to browse through.", None, None),
        ("Click Next and Previous on the left and right of the displayed image, or press the Right and Left keys, "
         "to flip between pictures.", None, None),
        ("You can browse through the pictures in fullscreen mode by clicking the Fullscreen button in the header bar "
         "or by pressing F11. Use your keyboard's Left or Right arrow keys to flip between pictures in fullscreen mode. "
         "You can also use Home or End keys to go to the first or last pictures in folder.",
         "To return to normal viewing, press Esc or F11.", "show_return_note"),
    ]),
    ("heading", "Browse the image gallery"),
    ("text", "The image gallery shows small previews (thumbnails) of all of the pictures in a folder at once. "
             "This makes it easier to quickly browse through large collections of pictures."),
    ("steps", [
        ("To show the image gallery, press the menu button in the top-right corner of the window and select "
         "ShowImage Gallery, or press CtrlF9.", None, None),
        ("Click on a picture in the gallery to show it full-size.",
         "You can also use the Left and Right keys to skip through the pictures in the gallery", "show_gallery_note"),
        ("To hide the gallery, press the menu button in the top-right corner of the window and unselect "
         "ShowImage Gallery, or press CtrlF9.", None, None),
    ]),
]


def heading(text):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(BODY_SCALE)


def step(number, body, note, state_key):
    top = imgui.get_cursor_pos_y()
    label = f"{number}."
    imgui.set_cursor_pos((NUMBER_RIGHT - imgui.calc_text_size(label).x, top))
    imgui.text(label)
    imgui.set_cursor_pos((STEP_INDENT, top))
    imgui.text_wrapped(body)
    if note is not None and (state_key is None or STATE[state_key]):
        imgui.dummy(0, STEP_GAP)
        imgui.set_cursor_pos_x(STEP_INDENT)
        imgui.text_wrapped(note)


def steps(items):
    for number, (body, note, state_key) in enumerate(items, 1):
        if number > 1:
            imgui.dummy(0, STEP_GAP)
        step(number, body, note, state_key)


def draw():
    avail = imgui.get_content_region_available()
    width = min(STATE["width"], avail.x)
    height = min(STATE["height"], avail.y)
    imgui.set_cursor_pos((PAGE_X, PAGE_Y))
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("page", width, height, False):
        imgui.set_window_font_scale(BODY_SCALE)
        previous = None
        for kind, content in PAGE:
            if previous == "heading":
                imgui.dummy(0, HEADING_GAP)
            elif previous:
                imgui.dummy(0, BLOCK_GAP)
            if kind == "heading":
                heading(content)
            elif kind == "text":
                imgui.text_wrapped(content)
            else:
                steps(content)
            previous = kind
    imgui.pop_style_var()
