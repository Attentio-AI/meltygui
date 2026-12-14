import meltygui_imgui as imgui

TITLE = "Safe Mode"
SIZE = (860, 489)

NOTICE_MORE = ("You can make one or more of the following changes to your user profile to return "
               "%PRODUCTNAME to a working state.")

# Radio button, then its checkboxes (checkbox state is keyed by its label in STATE["checks"]).
SECTIONS = [
    ("Restore from backup", ["Restore user configuration to the last known working state",
                             "Restore state of installed user extensions to the last known working state"]),
    ("Configure", ["Disable all user extensions",
                   "Disable hardware acceleration (OpenGL, OpenCL, Vulkan)"]),
    ("Extensions", ["Uninstall all user extensions",
                    "Reset state of shared extensions",
                    "Reset state of bundled extensions"]),
    ("Reset to factory settings", ["Reset settings and user interface modifications",
                                   "Reset entire user profile"]),
]
BUTTONS = ["Help", "Continue in Safe Mode", "Restart in Normal Mode", "Apply Changes and Restart"]

PAGE_MARGIN = 2       # window padding is 8, the original starts at 10
SECTION_INDENT = 18   # checkboxes sit under their radio button
SECTION_GAP = 2       # added to the 4 px item spacing between sections
NOTICE_GAP = 9        # space between the notice and the first section
PARAGRAPH_GAP = 16    # space between the two notice paragraphs
ADVANCED_TOP_GAP = 8  # space between the last section and Advanced
ADVANCED_GAP = 16     # space between Advanced and the button row
BUTTON_GAP = 4        # space between buttons
BUTTON_HEIGHT = 34
TREE_FLAGS = 0

STATE = {
    "notice": "%PRODUCTNAME is now running in safe mode which temporarily disables your user configuration "
              "and extensions.",
    "mode": 0,                      # selected radio button, index into SECTIONS
    "checks": {option: False for _, options in SECTIONS for option in options},
    "advanced_open": False,         # the Advanced expander
    "advanced_rows": ["Keep a copy of the profile before each change",
                      "Write the start of safe mode to the log"],
}


def draw_notice():
    imgui.text_wrapped(STATE["notice"])
    imgui.dummy(0, PARAGRAPH_GAP)
    imgui.text_wrapped(NOTICE_MORE)
    imgui.dummy(0, NOTICE_GAP)


def draw_sections():
    checks = STATE["checks"]
    for number, (title, options) in enumerate(SECTIONS):
        if number:
            imgui.dummy(0, SECTION_GAP)
        if imgui.radio_button(title, STATE["mode"] == number):
            STATE["mode"] = number
        imgui.indent(SECTION_INDENT)
        for option in options:
            _, checks[option] = imgui.checkbox(option, checks.get(option, False))
        imgui.unindent(SECTION_INDENT)


def draw_advanced():
    imgui.set_next_item_open(STATE["advanced_open"])
    opened = imgui.tree_node("Advanced", TREE_FLAGS)
    STATE["advanced_open"] = opened
    if opened:
        rows = STATE["advanced_rows"]
        if rows:
            for row in rows:
                imgui.bullet_text(row)
        else:
            imgui.text_disabled("No advanced options")
        imgui.tree_pop()


def draw_buttons():
    column = (imgui.get_content_region_available().x + BUTTON_GAP) / len(BUTTONS)
    imgui.columns(len(BUTTONS), "buttons", False)
    for index, label in enumerate(BUTTONS):
        imgui.set_column_width(index, column)
        imgui.button(label, column - BUTTON_GAP, BUTTON_HEIGHT)
        imgui.next_column()
    imgui.columns(1)


def draw():
    imgui.indent(PAGE_MARGIN)
    draw_notice()
    draw_sections()
    imgui.dummy(0, ADVANCED_TOP_GAP)
    draw_advanced()
    imgui.dummy(0, ADVANCED_GAP)
    draw_buttons()
