import meltygui_imgui as imgui

TITLE = "Chapter 40. OpenGL, Vulkan and VDPAU on Xwayland"
SIZE = (1121, 914)

STATE = {
    "reporting_open": True,         # the "Reporting Issues" section, opened and closed by its heading
    "trackers": [                   # sub bullets under the compositor line: (url, name)
        ("https://gitlab.gnome.org/GNOME/mutter/-/issues/", "GNOME"),
        ("https://bugs.kde.org/", "KDE"),
    ],
    "list_indent": 21,              # offset of the bullet list from the page text
}

# Sizes and spacings measured on the source page. Change them here.
TITLE_SCALE = 1.72            # chapter title, 26 px tall
SECTION_SCALE = 1.35            # section headings
BODY_SCALE = 0.9              # page text; the source font is narrower than ImGui's, this matches its line lengths
LINE_SPACING = 6                # y spacing inside a paragraph: lines 18 px apart
SUB_INDENT = 40                 # sub bullets sit this far right of the list text
BULLET_TEXT_OFFSET = 20         # bullet_text puts its text this far right of the bullet's x
FOOTER_GAP = 20                 # space above the footer rule
INK = (0.0, 0.0, 0.0, 1.0)
LINK = (0.0, 0.0, 0.93, 1.0)
CLEAR = (0.0, 0.0, 0.0, 0.0)

HEADER_TITLE = "Chapter 40. OpenGL, Vulkan and VDPAU on Xwayland"
HEADER_PART = "Part I. Installation and Configuration Instructions"

CHAPTER_OVERVIEW = [
    "Xwayland is an X11 server implemented as a Wayland client, allowing one to run X11 applications on a Wayland desktop in a relatively seamless fashion. The NVIDIA",
    "driver is able to facilitate accelerated 3D rendering for such applications, but there are some particular considerations compared to a typical X11 configuration which are",
    "outlined in this chapter.",
]
OVERVIEW_NOTE = "Note that some NVIDIA driver features may not be available, see Appendix L, Wayland Known Issues for details."

REQUIREMENTS_LEAD = "The following are necessary to enable accelerated rendering on Xwayland with the NVIDIA driver:"
REQUIREMENTS = [
    ["DRM KMS must be enabled. See Chapter 36, Direct Rendering Manager Kernel Modesetting (DRM KMS) for details."],
    ["The installed copy of Xwayland should be a build from the master branch of https://gitlab.freedesktop.org/xorg/xserver at least as recent as commit c468d34c. Note",
     "that if this requirement is not satisfied, the NVIDIA GPU can still be used for rendering, however it will fall back to a suboptimal path for presentation resulting in",
     "degraded performance."],
    ["libxcb version 1.13 or later must be present."],
    ["egl-wayland version 1.1.7 or later must be present (if installed separately from the the NVIDIA driver)."],
    ["If using the GNOME desktop environment, kms-modifiers must be enabled through gsettings. This can be done with the following command",
     'gsettings set org.gnome.mutter experimental-features ["kms-modifiers"]'],
]

REPORTING_LEAD = [
    "The Wayland desktop relies on the close interaction of several components to function correctly. Because of this, it can be tricky to determine exactly which one is",
    "responsible for a suspected bug.",
]
NVIDIA_REPORT = ["If the issue only reproduces on NVIDIA hardware with the proprietary driver, see Chapter 46, NVIDIA Contact Info and Additional Resources for links to the",
                 "appropriate channels to report the bug to us."]
COMPOSITOR_REPORT = "If the issue only reproduces with a particular compositor, it can be reported on that project's bug tracker, for example:"
XSERVER_REPORT = ["If the issue is specific to X11 applications running on Xwayland, it can be reported on the X.org xserver issue tracker",
                  "https://gitlab.freedesktop.org/xorg/xserver/-/issues."]


def line_width(text):
    return imgui.calc_text_size(text).x


def nav_row(left=None, middle=None, right=None):
    """One row of links: left at the start, middle centred, right at the end. Positions are window x."""
    start = imgui.get_cursor_pos_x()
    width = imgui.get_content_region_available().x
    cells = []
    if left:
        cells.append((left, start, LINK))
    if middle:
        cells.append((middle, start + (width - line_width(middle)) / 2, INK))
    if right:
        cells.append((right, start + width - line_width(right), LINK))
    for n, (text, x, color) in enumerate(cells):
        if n == 0:
            imgui.set_cursor_pos_x(x)
        else:
            imgui.same_line(position=x)
        imgui.text_colored(text, *color)


def heading(text, scale):
    imgui.set_window_font_scale(scale)
    imgui.text(text)
    imgui.set_window_font_scale(BODY_SCALE)


def paragraph(lines):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_SPACING))
    for line in lines:
        imgui.text(line)
    imgui.pop_style_var()


def bullet(lines):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_SPACING))
    imgui.bullet_text(lines[0])
    imgui.indent(BULLET_TEXT_OFFSET)
    for line in lines[1:]:
        imgui.text(line)
    imgui.unindent(BULLET_TEXT_OFFSET)
    imgui.pop_style_var()


def tracker_bullets(trackers):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_SPACING))
    imgui.indent(SUB_INDENT)
    for n, (url, name) in enumerate(trackers):
        if n:
            imgui.dummy(0, 9)
        imgui.bullet_text(f"{url} for {name}")
    imgui.unindent(SUB_INDENT)
    imgui.pop_style_var()


def reporting_section():
    for idx in (imgui.COLOR_HEADER, imgui.COLOR_HEADER_HOVERED, imgui.COLOR_HEADER_ACTIVE):
        imgui.push_style_color(idx, *CLEAR)
    imgui.set_window_font_scale(SECTION_SCALE)
    imgui.set_next_item_open(STATE["reporting_open"])
    STATE["reporting_open"], _ = imgui.collapsing_header("Reporting Issues", None)
    imgui.set_window_font_scale(BODY_SCALE)
    imgui.pop_style_color(3)
    if not STATE["reporting_open"]:
        return
    imgui.dummy(0, 10)
    paragraph(REPORTING_LEAD)
    imgui.dummy(0, 13)
    imgui.indent(STATE["list_indent"])
    bullet(NVIDIA_REPORT)
    imgui.dummy(0, 13)
    bullet([COMPOSITOR_REPORT])
    imgui.dummy(0, 12)
    tracker_bullets(STATE["trackers"])
    imgui.dummy(0, 13)
    bullet(XSERVER_REPORT)
    imgui.unindent(STATE["list_indent"])


def draw():
    imgui.set_window_font_scale(1.0)
    nav_row(middle=HEADER_TITLE)
    imgui.dummy(0, 0)
    nav_row(left="Prev", middle=HEADER_PART, right="Next")
    imgui.separator()

    imgui.set_window_font_scale(BODY_SCALE)
    imgui.dummy(0, 30)
    heading(TITLE, TITLE_SCALE)
    imgui.dummy(0, 16)
    heading("Overview", SECTION_SCALE)
    imgui.dummy(0, 19)
    paragraph(CHAPTER_OVERVIEW)
    imgui.dummy(0, 13)
    imgui.text(OVERVIEW_NOTE)
    imgui.dummy(0, 15)
    heading("Requirements", SECTION_SCALE)
    imgui.dummy(0, 15)
    imgui.text(REQUIREMENTS_LEAD)
    imgui.dummy(0, 13)
    imgui.indent(STATE["list_indent"])
    for i, lines in enumerate(REQUIREMENTS):
        if i:
            imgui.dummy(0, 13)
        bullet(lines)
    imgui.unindent(STATE["list_indent"])
    imgui.dummy(0, 9)

    reporting_section()

    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, FOOTER_GAP)
    imgui.separator()
    nav_row(left="Prev", middle="Up", right="Next")
