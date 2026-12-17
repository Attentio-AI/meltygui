import meltygui_imgui as imgui

TITLE = "Preferences and additional features"
SIZE = (617, 1227)

STATE = {
    "subtitles_open": True,          # click the External Subtitles heading
    "steps": [                       # the subtitle list: one bullet each
        "Tick the option Load subtitle files when movie is loaded if you want subtitles to be loaded automatically.",
        "Adjust font type and size, by clicking its name. Choose font type from the drop-down list. "
        "Click on the slider and change the font size. When ready click Select.",
        "Choose the encoding from the drop-down list.",
    ],
    "plugins_text": "Plugins offer extra featured and extend functionality. You can view the list of plugins by "
                    "pressing Plugins.... Select the wanted one and press Preferences if available.",
    "show_audio": True,              # the Audio section at the bottom
}

TOP = 10                 # the title's top, window coordinates
TEXT_X = 10              # left of the text column
ITEM_X = 50              # text of a list item
NOTE_X = 38              # the indented note
BULLET_X = 34            # bullet dot of a list item
EMPTY_BULLET_X = 10      # bullet dot of an empty list item
BULLET_R = 2.5
BODY_SCALE = 0.97        # the default font runs a little wider than the page's; this brings the wraps in line
HEAD_SCALE = 1.6         # headings are the body font scaled up
HEAD_H = 27              # one heading line
LINE = 22                # body line pitch (text is 17 px tall)
HEAD_TEXT_GAP = 26       # heading to the text under it
ITEM_GAP = 17            # between list items
NOTE_GAP = 16
SECTION_GAP = 22         # last text line to the next heading
EMPTY_AFTER_HEAD = 68    # heading to the next heading, an empty bullet between
EMPTY_AFTER_BODY = 60    # text to the next heading, an empty bullet between

PAGE = (0.98, 0.98, 0.99, 1.0)
INK = (0.08, 0.08, 0.09, 1.0)

INTRO = ("Videos offers some additional options. Configure the application according to your preferences. "
         "View the Preferences window by opening the menu button in the top-right corner of the window and "
         "select Preferences.")
VIDEO = ("Videos allows you to specify, whether you want to Disable deinterlacing of interlaced videos. "
         "Do it by ticking this option.")
COLOR = ("This option allows you to adjust Brightness, Contrast, Saturation or Hue of viewed videos. "
         "Do it by clicking and dragging along sliders.")
NOTE = "You may go back to previous settings by pressing the Reset to Defaults button."
AUDIO = "Choose the type of Audio Output from the drop-down list."


def words(text):
    """Break points are spaces and the hyphens inside a word, as the page breaks 'top-right'."""
    out = []
    for word in text.split(' '):
        parts = word.split('-')
        out += [p + '-' for p in parts[:-1]] + parts[-1:]
    return out


def wrap(text, width):
    lines, line = [], ''
    for word in words(text):
        joined = word if not line else line + ('' if line.endswith('-') else ' ') + word
        if line and imgui.calc_text_size(joined).x > width:
            lines.append(line)
            line = word
        else:
            line = joined
    return lines + ([line] if line else [])


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))   # rows stack exactly; gaps are the named values above
    imgui.set_window_font_scale(BODY_SCALE)                  # wraps are measured at this scale
    pen = imgui.get_window_draw_list()
    wx, wy = imgui.get_window_position()
    left, _ = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    right = left + width
    body_w = right - (wx + TEXT_X)
    item_w = right - (wx + ITEM_X)
    note_w = right - (wx + NOTE_X)
    pen.add_rect_filled(wx, wy, wx + SIZE[0], wy + SIZE[1], PAGE)
    imgui.set_cursor_screen_pos((left, wy + TOP))

    def row(height):
        """Reserve a full-width row and return its top."""
        y = imgui.get_cursor_screen_pos().y
        imgui.dummy(width, height)
        return y

    def heading(text):
        """A clickable heading row; True in the frame it is clicked."""
        y = imgui.get_cursor_screen_pos().y
        hit = imgui.invisible_button('heading ' + text, width, HEAD_H)
        imgui.set_window_font_scale(HEAD_SCALE)
        pen.add_text(wx + TEXT_X, y, INK, text)
        imgui.set_window_font_scale(BODY_SCALE)
        return hit

    def lines(text, x, text_width):
        for line in wrap(text, text_width):
            pen.add_text(wx + x, row(LINE), INK, line)

    def item(text):
        y = imgui.get_cursor_screen_pos().y
        pen.add_circle_filled(wx + BULLET_X, y + 8, BULLET_R, INK, 12)
        lines(text, ITEM_X, item_w)

    def empty_bullet(height):
        y = row(height)
        pen.add_circle_filled(wx + EMPTY_BULLET_X, y + height / 2, BULLET_R, INK, 12)

    heading(TITLE)
    row(HEAD_TEXT_GAP)
    lines(INTRO, TEXT_X, body_w)
    row(SECTION_GAP)

    heading("General")
    empty_bullet(EMPTY_AFTER_HEAD)
    if heading("External Subtitles"):
        STATE["subtitles_open"] = not STATE["subtitles_open"]
    if STATE["subtitles_open"] and STATE["steps"]:
        row(HEAD_TEXT_GAP)
        for i, step in enumerate(STATE["steps"]):
            if i:
                row(ITEM_GAP)
            item(step)
        empty_bullet(EMPTY_AFTER_BODY)
    else:
        row(SECTION_GAP)

    heading("Plugins")
    row(HEAD_TEXT_GAP)
    lines(STATE["plugins_text"], TEXT_X, body_w)
    row(SECTION_GAP)

    heading("Display")
    empty_bullet(EMPTY_AFTER_HEAD)
    heading("Video")
    row(HEAD_TEXT_GAP)
    lines(VIDEO, TEXT_X, body_w)
    empty_bullet(EMPTY_AFTER_BODY)

    heading("Color Balance")
    row(HEAD_TEXT_GAP)
    lines(COLOR, TEXT_X, body_w)
    row(NOTE_GAP)
    lines(NOTE, NOTE_X, note_w)

    if STATE["show_audio"]:
        row(SECTION_GAP)
        heading("Audio")
        empty_bullet(EMPTY_AFTER_HEAD)
        heading("Audio Output")
        row(HEAD_TEXT_GAP)
        lines(AUDIO, TEXT_X, body_w)

    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()
