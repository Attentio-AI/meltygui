import meltygui_imgui as imgui

TITLE = "Release notes"
SIZE = (880, 680)

COLUMN_TOP = 16            # distance of the page column from the window top
BLOCK_GAP = 18             # space after each release
TITLE_SCALE = 1.5          # page heading size
HEADING_SCALE = 1.25       # version heading size
BULLET_INDENT = 16         # bullet text offset from the column edge
BULLET_RADIUS = 2.5
NOTE_PAD = 8               # padding inside the boxed upgrade note
NOTE_ROUNDING = 4

ACCENT = (0.47, 0.73, 1.00, 1.00)
MUTED = (0.66, 0.68, 0.74, 1.00)
NOTE_FILL = (0.33, 0.25, 0.08, 0.60)
NOTE_EDGE = (0.95, 0.70, 0.25, 1.00)

STATE = {
    "width": 600,                   # the page column, the region that wraps
    "show_warnings": True,          # hides every boxed upgrade note
    "intro": ("These notes cover every release of the 4.x line, newest first. "
              "Items marked as upgrade notes change what you have to do before "
              "moving a project to the new version. They can be hidden with the "
              "switch at the top of the page."),
    "versions": [
        {
            "version": "4.2.0",
            "date": "2026-11-30",
            "summary": ("The biggest release of the year. Rendering moves to a new "
                        "frame scheduler, and the editor gets a live preview for every "
                        "view while you type."),
            "changes": [
                "Frames are scheduled from input, so an idle window draws nothing and a busy one holds 120 fps on a 512-view page.",
                "Views can be previewed in the editor while you type, without saving the file first.",
                "Tables keep their column widths when the window is resized, and remember them after a restart.",
                "Fixed a crash when a list was emptied while a popup was open.",
                "Shader cache entries are rebuilt when their source file changes, not on every launch, which cuts startup time on large projects by about a third.",
            ],
            "warning": ("Upgrade note: views written for the 4.1 scheduler must call "
                        "invalidate() after changing a value from a background thread. "
                        "Calls made without it are dropped in this release."),
        },
        {
            "version": "4.1.3",
            "date": "2026-10-14",
            "summary": "A small fix release for the tile view and the color picker.",
            "changes": [
                "The tile view no longer drops the last row when it is scrolled to the bottom.",
                "The color picker accepts hex input with or without the leading #.",
            ],
            "warning": None,
        },
        {
            "version": "4.1.0",
            "date": "2026-09-02",
            "summary": ("Adds a second font size for dense panels and a new built-in help "
                        "page. Hotswapping now keeps the state of every open window."),
            "changes": [
                "Dense panels can use a 1.5 font scale on request; the default is unchanged.",
                "Hotswap keeps the scroll position and the open or collapsed state of each window.",
                "The help page lists every shortcut and can be searched from the command bar.",
                "Renamed draw_grid to draw_table. The old name still works and prints a deprecation notice once per run.",
                "Removed the experimental GPU picker. Use the device setting in the settings file instead.",
            ],
            "warning": ("Upgrade note: removing the GPU picker also removes its saved "
                        "preference. Check the device setting before upgrading a shared machine."),
        },
        {
            "version": "4.0.0",
            "date": "2026-06-21",
            "summary": ("First release on the new binding. Dear ImGui 1.9 and the "
                        "pyimgui-style API are now the only supported surface."),
            "changes": [
                "Python 3.9 is no longer supported.",
            ],
            "warning": None,
        },
    ],
}

# The page reflows where a line wraps, so its height jumps as the column changes width.
BREAKS = ("width",)


def bullet(text):
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    dl.add_circle_filled(x + BULLET_INDENT / 2, y + imgui.get_text_line_height() / 2,
                         BULLET_RADIUS, ACCENT, 12)
    imgui.indent(BULLET_INDENT)
    imgui.text_wrapped(text)
    imgui.unindent(BULLET_INDENT)


def note(text):
    # The box is painted behind its text: the text goes in channel 1, the box in channel 0.
    dl = imgui.get_window_draw_list()
    dl.channels_split(2)
    dl.channels_set_current(1)
    left = imgui.get_cursor_pos().x
    width = imgui.get_content_region_available().x
    with imgui.begin_group():
        imgui.dummy(0, NOTE_PAD)
        imgui.indent(NOTE_PAD)
        imgui.push_text_wrap_pos(left + width - NOTE_PAD)
        imgui.text_wrapped(text)
        imgui.pop_text_wrap_pos()
        imgui.unindent(NOTE_PAD)
        imgui.dummy(0, NOTE_PAD)
    top_left = imgui.get_item_rect_min()
    bottom = imgui.get_item_rect_max().y
    dl.channels_set_current(0)
    x0, y0 = top_left.x, top_left.y
    dl.add_rect_filled(x0, y0, x0 + width, bottom, NOTE_FILL, NOTE_ROUNDING)
    dl.add_rect(x0, y0, x0 + width, bottom, NOTE_EDGE, NOTE_ROUNDING)
    dl.channels_merge()


def release(version):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text_colored(version["version"], *ACCENT)
    imgui.set_window_font_scale(1.0)
    imgui.same_line()
    imgui.text_disabled(version["date"])
    imgui.text_wrapped(version["summary"])
    imgui.spacing()
    for change in version["changes"]:
        bullet(change)
    if STATE["show_warnings"] and version["warning"]:
        imgui.spacing()
        note(version["warning"])
    imgui.dummy(0, BLOCK_GAP)


def draw():
    width = STATE["width"]
    left = (imgui.get_window_width() - width) / 2
    imgui.set_cursor_pos((left, COLUMN_TOP))
    with imgui.begin_child("page", width, 0, False):
        imgui.set_window_font_scale(TITLE_SCALE)
        imgui.text(TITLE)
        imgui.set_window_font_scale(1.0)
        _, STATE["show_warnings"] = imgui.checkbox("Show warnings", STATE["show_warnings"])
        imgui.separator()
        imgui.spacing()
        imgui.push_style_color(imgui.COLOR_TEXT, *MUTED)
        imgui.text_wrapped(STATE["intro"])
        imgui.pop_style_color()
        imgui.spacing()
        if not STATE["versions"]:
            imgui.text_disabled("No releases yet.")
        for version in STATE["versions"]:
            release(version)
