import meltygui_imgui as imgui

TITLE = "Change the appearance of your desktop"
SIZE = (618, 1004)

STATE = {
    "style_open": True,          # click a heading to fold its steps
    "background_open": True,
    "ways": [                    # rows of step 3; a row with a note shows it under the row
        {"text": "Click one of the background images which are shipped with the system.",
         "note": "Some wallpapers change throughout the day. These wallpapers have a small clock icon in the bottom-right corner."},
        {"text": "Click Add Picture... to use one of your own photos. By default, the Pictures folder will be "
                 "opened, since most photo management applications store photos there.",
         "note": ""},
    ],
}

# Page text, from the GNOME help page look-background.page
INTRO = ("You can change the look of things that appear on the screen by setting the style preference to light or "
         "dark. You can choose an image or wallpaper as your desktop background.")
LIGHT_HEADING = "Light or Dark Style"
LIGHT_INTRO = "To switch between light and dark desktop styles:"
LIGHT_STEPS = [
    "Open the Activities overview and start typing Appearance.",
    "Click Appearance to open the panel. The currently selected style is shown at the top surrounded by a blue border.",
    "Click to choose Light or Dark.",
    "The setting is applied immediately.",
]
BACKGROUND_HEADING = "Background"
BACKGROUND_INTRO = "To change the image used for your background:"
BACKGROUND_STEPS = [
    "Open the Activities overview and start typing Appearance.",
    "Click Appearance to open the panel. The currently selected wallpaper is shown at the top in the preview for the "
    "current style.",
    "There are two ways to change the image used for your backgrounds:",
]
BACKGROUND_LAST_STEPS = [
    ("The settings are applied immediately.",
     "For another way to set one of your own photos as the background, right-click on the image file in Files and "
     "select Set as Wallpaper, or open the image file in Image Viewer, click the menu button in the titlebar and select "
     "Set as Wallpaper."),
    ("Switch to an empty workspace to view your entire desktop.", ""),
]

# Layout, in pixels. Text is 13 px tall; LINE_GAP makes wrapped lines 22 px apart.
MARGIN = 10              # left and top edge of the text
WINDOW_PADDING = 8       # ImGui's own window padding, the margin is measured from it
LINE_GAP = 9             # item spacing y
ITEM_GAP = 8             # space between two rows of a list (a dummy of this height)
HEADING_GAP = 11         # space between a heading and what follows it
SECTION_GAP = 12         # space between sections
TITLE_SCALE = 1.8        # headings are the same font scaled up
NUMBER_X = 20            # step numbers, from the margin
STEP_X = 40              # step text
STEP_NOTE_X = 68         # note under a step
BULLET_X = 64            # bullet mark under step 3
BULLET_TEXT_X = 80       # bullet text
BULLET_NOTE_X = 108      # note under a bullet


def wrap(text, width):
    """Split text into lines no wider than width, measured by ImGui's font."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def row(text, text_x=0, marker=None, marker_x=0):
    """Wrapped text at text_x, with an optional marker at marker_x. Width follows the window."""
    lines = wrap(text, imgui.get_content_region_available().x - text_x)
    start = marker_x if marker else text_x
    if start:  # ImGui's indent(0) moves by its default 21 px, so zero is skipped
        imgui.indent(start)
    if marker:
        imgui.text(marker)
        imgui.same_line(0, text_x - marker_x - imgui.calc_text_size(marker).x)
    imgui.text(lines[0])
    if text_x > start:
        imgui.indent(text_x - start)
    for line in lines[1:]:
        imgui.text(line)
    if text_x:
        imgui.unindent(text_x)


def heading(text, key):
    """A heading that folds the steps under it when clicked; STATE[key] holds its open state."""
    imgui.set_window_font_scale(TITLE_SCALE)
    clicked, _ = imgui.selectable(text, False)
    imgui.set_window_font_scale(1.0)
    if clicked:
        STATE[key] = not STATE[key]


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, LINE_GAP))
    imgui.indent(MARGIN - WINDOW_PADDING)
    imgui.set_cursor_pos((MARGIN, MARGIN))

    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, HEADING_GAP)
    row(INTRO)
    imgui.dummy(0, SECTION_GAP)

    heading(LIGHT_HEADING, "style_open")
    if STATE["style_open"]:
        imgui.dummy(0, HEADING_GAP)
        row(LIGHT_INTRO)
        for number, text in enumerate(LIGHT_STEPS, 1):
            imgui.dummy(0, ITEM_GAP)
            row(text, STEP_X, f"{number}.", NUMBER_X)
    imgui.dummy(0, SECTION_GAP)

    heading(BACKGROUND_HEADING, "background_open")
    if STATE["background_open"]:
        imgui.dummy(0, HEADING_GAP)
        row(BACKGROUND_INTRO)
        for number, text in enumerate(BACKGROUND_STEPS, 1):
            imgui.dummy(0, ITEM_GAP)
            row(text, STEP_X, f"{number}.", NUMBER_X)
            if number == 3:
                for way in STATE["ways"]:
                    imgui.dummy(0, ITEM_GAP)
                    row(way["text"], BULLET_TEXT_X, "o", BULLET_X)
                    if way["note"]:
                        imgui.dummy(0, ITEM_GAP)
                        row(way["note"], BULLET_NOTE_X)
        for number, (text, note) in enumerate(BACKGROUND_LAST_STEPS, 4):
            imgui.dummy(0, ITEM_GAP)
            row(text, STEP_X, f"{number}.", NUMBER_X)
            if note:
                imgui.dummy(0, ITEM_GAP)
                row(note, STEP_NOTE_X)

    imgui.pop_style_var()
