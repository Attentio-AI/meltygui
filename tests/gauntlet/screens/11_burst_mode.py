import meltygui_imgui as imgui

TITLE = "Burst mode"
SIZE = (619, 978)
STATE = {"preferences_open": True, "default_note": True, "photos": 4}

PAD = 10              # content starts this far from the window's top left
NUMBER_X = 26         # list numbers
TEXT_X = 50           # list text column
HEADING_SCALE = 1.8   # headings are the body font scaled up
LINE_GAP = 9          # under each line: 22 px from one line to the next
BLOCK_GAP = 16        # under each paragraph
HEADING_LEAD = 5      # above a heading, on top of the paragraph gap
HEADING_BELOW = 30    # from a heading down to the text under it
PHOTO_SLIDER = 150    # width of the photo count slider
CHEVRON = (0.45, 0.45, 0.45, 1)
NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]

INTRO = ("Use Burst mode to automatically take several photos in a row. It is particularly fun if you change "
         "your pose in between photos! To use Burst mode:")
STEP_1 = ("Make sure that you are in Burst mode. If you are, the Burst button will be selected on the left side "
          "of the screen.")
STEP_2 = ("Click the Take multiple photos using a webcam button in the middle of the bottom panel, or press the "
          "Space key, to start taking photos.")
STEP_3 = ("To stop recording, press the same button again. You can also press the Esc or Space key to stop "
          "recording.")
PREFERENCES_INTRO = ("You can change how many photos will be taken in each burst and the length of the delay "
                     "between the photos:")
PREFERENCES_1 = "Press the menu button in the top-right corner of the window and select Preferences > Capture."
PREFERENCES_2 = "Edit the preference settings:"
COUNTDOWN = "Countdown from three before the photo is taken."
FLASH = "Your screen will flash when a photo is taken."
PHOTOS = "The number of photos that will be taken in a single burst."
DELAY = ("The delay between two photos. If you have the Countdown enabled, then this delay needs to be set to "
         "over four seconds for it to have any effect.")


def default_note():
    count = STATE["photos"]
    words = NUMBER_WORDS[min(max(count, 0), 10)]
    return (f"By default, {words} photo{'' if count == 1 else 's'} will be taken, with a one second delay and a "
            "countdown between photos.")


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def at(x):
    imgui.set_cursor_pos((x, imgui.get_cursor_pos().y))


def paragraph(text, x=TEXT_X):
    at(x)
    for line in wrap(text, imgui.get_content_region_available().x):
        at(x)
        imgui.text(line)
        imgui.dummy(0, LINE_GAP)
    imgui.dummy(0, BLOCK_GAP)


def item(number, lead=0):
    imgui.dummy(0, lead)
    top = imgui.get_cursor_pos().y
    imgui.set_cursor_pos((NUMBER_X, top))
    imgui.text(f"{number}.")
    imgui.set_cursor_pos((TEXT_X, top))


def heading(text, x=PAD, gap=HEADING_LEAD, toggle=None, control=None, width=0):
    imgui.dummy(0, gap)
    at(x)
    row = imgui.get_cursor_pos()
    right = row.x + imgui.get_content_region_available().x
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)
    below = imgui.get_cursor_pos()
    if toggle:
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        imgui.set_cursor_screen_pos((lo.x, lo.y))
        if imgui.invisible_button(f"{text}##{toggle}", hi.x - lo.x + 24, hi.y - lo.y):
            STATE[toggle] = not STATE[toggle]
        mid_x, mid_y = hi.x + 12, (lo.y + hi.y) / 2
        pen = imgui.get_window_draw_list()
        color = imgui.get_color_u32_rgba(*CHEVRON)
        if STATE[toggle]:
            pen.add_triangle_filled(mid_x - 5, mid_y - 3, mid_x + 5, mid_y - 3, mid_x, mid_y + 3, color)
        else:
            pen.add_triangle_filled(mid_x - 3, mid_y - 5, mid_x - 3, mid_y + 5, mid_x + 3, mid_y, color)
    if control:
        imgui.set_cursor_pos((right - width, row.y))
        control()
    imgui.set_cursor_pos(below)
    imgui.dummy(0, HEADING_BELOW)


def show_defaults():
    _, STATE["default_note"] = imgui.checkbox("Show defaults", STATE["default_note"])


def photo_slider():
    imgui.set_next_item_width(PHOTO_SLIDER)
    _, STATE["photos"] = imgui.slider_int("Photos", STATE["photos"], 1, 10)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.set_cursor_pos((PAD, PAD))
    show_width = imgui.get_frame_height() + imgui.calc_text_size("Show defaults").x + 4
    heading(TITLE, gap=0, control=show_defaults, width=show_width)

    paragraph(INTRO, PAD)
    item(1)
    paragraph(STEP_1)
    item(2)
    paragraph(STEP_2)
    if STATE["default_note"]:
        paragraph(default_note())
    item(3)
    paragraph(STEP_3)

    heading("Change Burst preferences", toggle="preferences_open")
    if STATE["preferences_open"]:
        paragraph(PREFERENCES_INTRO, PAD)
        item(1)
        paragraph(PREFERENCES_1)
        item(2)
        paragraph(PREFERENCES_2)
        item(3, HEADING_LEAD)
        heading("Countdown", x=TEXT_X, gap=0)
        paragraph(COUNTDOWN)
        item(4, HEADING_LEAD)
        heading("Fire flash", x=TEXT_X, gap=0)
        paragraph(FLASH)
        item(5, HEADING_LEAD)
        slider_width = PHOTO_SLIDER + 4 + imgui.calc_text_size("Photos").x
        heading("Number of photos", x=TEXT_X, gap=0, control=photo_slider, width=slider_width)
        paragraph(PHOTOS)
        item(6, HEADING_LEAD)
        heading("Delay between photos (seconds)", x=TEXT_X, gap=0)
        paragraph(DELAY)
    imgui.pop_style_var()
