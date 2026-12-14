import meltygui_imgui as imgui

TITLE = "Sort plugin help"
SIZE = (615, 732)

CHILD_PADDING = (2, 2)     # with the outer window's 8 px margin, the text starts at 10, 10
HEADING_SCALE = 1.7        # font scale of the three headings
HEADING_EXTRA = 5          # extra gap above and below a heading
ITEM_X = 4                 # horizontal item spacing
NUMBER_LEFT = 17           # a step's "1." sits this far left of its text
BULLET_LEFT = 13           # a bullet's dot sits this far left of its text
BULLET_RADIUS = 2.5
NOTE_INDENT = 28           # the note under the options sits further in than the options
TEXT_COLOR = (1, 1, 1, 1)

STATE = {
    "block_gap": 27,        # style: vertical gap between blocks
    "indent": 40,           # style: indent of each list level
    "show_options": True,   # the options and their note under step 3
    "intro": "The Sort plugin arranges selected lines of text into alphabetical order.",
    "options": [
        "Reverse order will arrange the text in reverse alphabetical order.",
        "Remove duplicates will remove duplicate values from the list.",
        "Ignore case will ignore case sensitivity.",
    ],
}

ENABLE_STEPS = ["Select gedit Preferences Plugins.", "Select Sort to enable the plugin."]
USE_STEPS = [
    "Select the desired lines of text.",
    "Select Tools Sort....",
    "The Sort dialog will open, allowing you to choose between several sorting options:",
]
LAST_STEP = "To perform the sort operation, click Sort."
NOTE = ("To have the sort ignore the characters at the start of the lines, set the first character "
        "that should be used for sorting in the Start at column spin box.")


def heading(text, gap):
    imgui.set_window_font_scale(HEADING_SCALE)
    put(gap, text, wrapped=False)
    imgui.set_window_font_scale(1.0)


def put(gap, text, wrapped=True):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_X, gap))
    if wrapped:
        imgui.text_wrapped(text)
    else:
        imgui.text(text)
    imgui.pop_style_var()


def step(number, text, gap):
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_text(x - NUMBER_LEFT, y, TEXT_COLOR, f"{number}.")
    put(gap, text)


def bullet(text, gap):
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_circle_filled(x - BULLET_LEFT, y + 7, BULLET_RADIUS, TEXT_COLOR, 8)
    put(gap, text)


def draw():
    gap = STATE["block_gap"]
    head = gap + HEADING_EXTRA
    width, height = imgui.get_content_region_available()
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, CHILD_PADDING)
    with imgui.begin_child("page", width, height, False):
        imgui.pop_style_var()
        imgui.push_style_var(imgui.STYLE_INDENT_SPACING, STATE["indent"])

        heading("Sort", head)
        put(head, STATE["intro"])
        heading("Enable Sort Plugin", head)
        put(gap, "To enable the Sort plugin:")
        imgui.indent()
        for number, text in enumerate(ENABLE_STEPS, 1):
            step(number, text, head if number == len(ENABLE_STEPS) else gap)
        imgui.unindent()

        heading("Using Sort Plugin", head)
        put(gap, "To use the Sort plugin:")
        imgui.indent()
        for number, text in enumerate(USE_STEPS, 1):
            step(number, text, gap)
            if number == 3 and STATE["show_options"]:
                imgui.indent()
                for option in STATE["options"]:
                    bullet(option, gap)
                imgui.indent(NOTE_INDENT)
                put(gap, NOTE)
                imgui.unindent(NOTE_INDENT)
                imgui.unindent()
        step(len(USE_STEPS) + 1, LAST_STEP, gap)
        imgui.unindent()

        imgui.pop_style_var()
