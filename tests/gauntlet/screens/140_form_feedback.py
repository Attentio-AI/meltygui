import meltygui_imgui as imgui

TITLE = "Preferences"
SIZE = (900, 720)

LABEL_GAP = 16              # space between the widest label and the field column
FIELD_W = 260               # text, combo and number fields
SYNC_H = 132                # height of the sync region; its card is centred inside
CARD_W = 360                # wrap width of the sync card's paragraph
PAGE_GAP = 12               # space between the page and the button row
TITLE_SCALE = 1.4           # heading size, reset to 1.0 after it
BUTTON_GAP = 8              # between footer buttons

LANGUAGES = ["English", "Deutsch", "Francais", "Espanol"]
THEMES = ["Light", "Dark", "Follow system"]
LINE_ENDINGS = ["LF", "CRLF"]
LOG_LEVELS = ["Error", "Warning", "Info", "Debug"]

# Every label of the page, the label column is as wide as the widest of these.
LABELS = ["Display name", "Language", "Theme", "Auto save", "Font size", "Advanced options",
          "Tab width", "Line endings", "Shortcuts", "Shortcut", "Log level", "Telemetry"]

SYNC_TEXT = ("Sync keeps these preferences the same on every computer you sign in to. Changes are sent "
             "as you make them, and when two computers disagree the newest change wins.")

STATE = {
    "general_open": True,
    "editor_open": True,
    "advanced_open": True,
    "show_advanced": True,      # the Advanced section is drawn only while this is on
    "name": "Sam Ortiz",
    "language": 0,              # index into LANGUAGES
    "theme": 1,                 # index into THEMES
    "auto_save": True,
    "font_size": 13,
    "tab_width": 4,
    "line_ending": 0,           # index into LINE_ENDINGS
    "shortcuts": ["Ctrl+S  Save", "Ctrl+P  Command palette", "Ctrl+/  Comment line"],
    "log_level": 2,             # index into LOG_LEVELS
    "telemetry": False,
    "note": ("Advanced options change how the editor talks to the system. Log files are written to the "
             "folder chosen in General, and a new log level takes effect after the next restart. Telemetry "
             "sends timing data only, never file names or contents."),
    "sync_on": False,
    "measured_card_w": 0.0,      # sync card size last frame, centres it this frame
    "measured_card_h": 0.0,
    "measured_buttons": 0.0,      # width of the right hand button group last frame
}


def label_width():
    return max(imgui.calc_text_size(text).x for text in LABELS)


def label(text, field_x):
    imgui.text(text)
    imgui.same_line(field_x)


def general(field_x):
    imgui.set_next_item_open(STATE["general_open"])
    STATE["general_open"], _ = imgui.collapsing_header("General", None)
    if not STATE["general_open"]:
        return
    imgui.push_id("general")
    label("Display name", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["name"] = imgui.input_text("##name", STATE["name"], 64)
    label("Language", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["language"] = imgui.combo("##language", STATE["language"], LANGUAGES)
    label("Theme", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["theme"] = imgui.combo("##theme", STATE["theme"], THEMES)
    label("Auto save", field_x)
    _, STATE["auto_save"] = imgui.checkbox("##auto_save", STATE["auto_save"])
    label("Font size", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["font_size"] = imgui.slider_int("##font_size", STATE["font_size"], 9, 24)
    label("Advanced options", field_x)
    _, STATE["show_advanced"] = imgui.checkbox("##show_advanced", STATE["show_advanced"])
    imgui.pop_id()


def sync_region():
    with imgui.begin_child("sync", 0, SYNC_H, True):
        avail = imgui.get_content_region_available()
        start = imgui.get_cursor_pos()
        imgui.set_cursor_pos((start.x + max(0.0, (avail.x - STATE["measured_card_w"]) / 2),
                              start.y + max(0.0, (avail.y - STATE["measured_card_h"]) / 2)))
        with imgui.begin_group():
            imgui.text("Sync is on" if STATE["sync_on"] else "Sync is off")
            imgui.push_text_wrap_pos(imgui.get_cursor_pos().x + CARD_W)
            imgui.text_wrapped(SYNC_TEXT)
            imgui.pop_text_wrap_pos()
            imgui.spacing()
            if imgui.button("Turn off sync" if STATE["sync_on"] else "Turn on sync"):
                STATE["sync_on"] = not STATE["sync_on"]
        size = imgui.get_item_rect_size()
        STATE["measured_card_w"], STATE["measured_card_h"] = size.x, size.y


def editor(field_x):
    imgui.set_next_item_open(STATE["editor_open"])
    STATE["editor_open"], _ = imgui.collapsing_header("Editor", None)
    if not STATE["editor_open"]:
        return
    imgui.push_id("editor")
    label("Tab width", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["tab_width"] = imgui.input_int("##tab_width", STATE["tab_width"])
    label("Line endings", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["line_ending"] = imgui.combo("##line_ending", STATE["line_ending"], LINE_ENDINGS)
    if not STATE["shortcuts"]:
        label("Shortcuts", field_x)
        imgui.text_disabled("No shortcuts yet")
    removed = None
    for i, key in enumerate(STATE["shortcuts"]):
        imgui.push_id(str(i))
        label("Shortcut" if i else "Shortcuts", field_x)
        imgui.set_next_item_width(FIELD_W)
        _, STATE["shortcuts"][i] = imgui.input_text("##key", key, 64)
        imgui.same_line()
        if imgui.button("Remove"):
            removed = i
        imgui.pop_id()
    if removed is not None:
        del STATE["shortcuts"][removed]
    imgui.dummy(0, 0)
    imgui.set_cursor_pos((field_x, imgui.get_cursor_pos().y))
    if imgui.button("Add shortcut"):
        STATE["shortcuts"].append("Ctrl+K  Clear output")
    imgui.pop_id()


def advanced(field_x):
    if not STATE["show_advanced"]:
        return
    imgui.set_next_item_open(STATE["advanced_open"])
    STATE["advanced_open"], _ = imgui.collapsing_header("Advanced", None)
    if not STATE["advanced_open"]:
        return
    imgui.push_id("advanced")
    label("Log level", field_x)
    imgui.set_next_item_width(FIELD_W)
    _, STATE["log_level"] = imgui.combo("##log_level", STATE["log_level"], LOG_LEVELS)
    label("Telemetry", field_x)
    _, STATE["telemetry"] = imgui.checkbox("##telemetry", STATE["telemetry"])
    imgui.spacing()
    imgui.text_wrapped(STATE["note"])
    imgui.pop_id()


def footer():
    left = imgui.get_cursor_pos().x
    right_edge = left + imgui.get_content_region_available().x
    imgui.button("Restore defaults")
    imgui.same_line(right_edge - STATE["measured_buttons"])
    with imgui.begin_group():
        imgui.button("Cancel")
        imgui.same_line(0, BUTTON_GAP)
        imgui.button("Apply")
        imgui.same_line(0, BUTTON_GAP)
        imgui.button("OK")
    STATE["measured_buttons"] = imgui.get_item_rect_size().x


def draw():
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.separator()

    page_h = imgui.get_content_region_available().y - imgui.get_frame_height() - PAGE_GAP
    with imgui.begin_child("page", 0, page_h, False):
        field_x = imgui.get_cursor_pos().x + label_width() + LABEL_GAP
        general(field_x)
        imgui.spacing()
        sync_region()
        imgui.spacing()
        editor(field_x)
        imgui.spacing()
        advanced(field_x)
    footer()
