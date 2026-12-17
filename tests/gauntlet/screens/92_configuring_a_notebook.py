import meltygui_imgui as imgui

TITLE = "Configuring a Notebook"
SIZE = (1124, 925)

NAV_MIN_W = 60          # narrowest Prev / Next pane, px
NAV_MIN_H = 40          # shortest nav strip, px
NAV_MAX_H = 200         # tallest nav strip, px
BAR = 6                 # thickness of a drag bar, px
NAV_ROW = 22            # distance from the nav's title line to its link line, px
TITLE_GAP = 26          # space above the first heading under the chapter title, px
HEAD_GAP = 20           # space above the text under a heading, px
PARA_GAP = 14           # space above a paragraph, heading or bullet, px
BODY_PAD_X = 2          # the body pane's side padding, px: text starts at x 10
PAGE_BG = (0.98, 0.98, 0.98, 1.0)   # the page, as the original is white
INK = (0.05, 0.05, 0.05, 1.0)
BULLET_X = {0: 42, 1: 82}   # text indent of a bullet at each level, px
BULLET_DOT = (0.1, 0.1, 0.1, 1.0)
BULLET_DOT_R = 2.5      # radius of the bullet dot, px

INSTALL = ("Installation and configuration of the NVIDIA Linux Driver Set on a notebook is the same as for any "
           "desktop environment, with a few additions, as described below.")
POWER = ('All notebook NVIDIA GPUs support power management, both S3 (also known as "Standby" or "Suspend to RAM") '
         'and S4 (also known as "Hibernate", "Suspend to Disk" or "SWSUSP"). Power management is system-specific and '
         'is dependent upon all the components in the system; some systems may be more problematic than other systems.')
POWERMIZER = ("Most recent notebook NVIDIA GPUs also support PowerMizer, which monitors application work load to adjust "
              "system parameters to deliver the optimal balance of performance and battery life. However, PowerMizer is "
              "only enabled by default on some notebooks. Please see the known issues below for more details.")
HOTKEY_1 = ("Most laptops generate keyboard events when the display change hotkey is pressed. On some laptops, these are "
            "simply normal keyboard keys. On others, they generate ACPI events that may be translated into keyboard "
            "events by other system components.")
HOTKEY_2 = ("The NVIDIA driver does not handle ACPI display change hotkeys itself. Instead, it is expected for desktop "
            "environments to listen for these key-press events and respond by reconfiguring the display devices as necessary.")

STATE = {
    "nav_left": 120,        # width of the Prev pane; the bar after it drags this
    "nav_right": 120,       # width of the Next pane; the bar before it drags this
    "nav_h": 45,            # height of the nav strip; the bar under it drags this
    "docking": ("All notebook NVIDIA GPUs support docking, however support may be limited by the OS or system. There are "
                "three types of notebook docking (hot, warm, and cold), which refer to the state of the system when the "
                "docking event occurs. hot refers to a powered on system with a live desktop, warm refers to a system that "
                "has entered a suspended power management state, and cold refers to a system that has been powered off. "
                "Only warm and cold docking are supported by the NVIDIA driver."),
    # One bullet per entry, its tips nested under it. Edit, add or remove entries here.
    "issues": [
        {"text": ("In many cases, suspending and/or resuming will fail. As mentioned above, this functionality is very "
                  "system-specific. There are still many cases that are problematic. Here are some tips that may help:"),
         "tips": [
             ("In some cases, hibernation can have bad interactions with the PCI Express bus clocks, which can lead to "
              "system hangs when entering hibernation. This issue is still being investigated, but a known workaround is to "
              "leave an OpenGL application running when hibernating."),
             ("On notebooks with relatively little system memory, repetitive hibernation attempts may fail due to "
              "insufficient free memory. This problem can be avoided by running `echo 0 > /sys/power/image_size`, which "
              "reduces the image size to be stored during hibernation."),
             ("Some distributions use a tool called vbetool to save and restore VGA adapter state. This tool is incompatible "
              "with NVIDIA GPUs' Video BIOSes and is likely to lead to problems restoring the GPU and its state. Disabling "
              "calls to this tool in your distribution's init scripts may improve power management reliability."),
         ]},
        {"text": ("On some notebooks, PowerMizer is not enabled by default. This issue is being investigated, and there is "
                  "no known workaround."),
         "tips": []},
    ],
}


def clamp(value, low, high):
    return max(low, min(value, high))


def bar(name, width, height):
    """Invisible drag handle. Returns the pointer's movement while it is held, else nothing."""
    imgui.invisible_button(name, width, height)
    if imgui.is_item_active():
        return imgui.get_io().mouse_delta
    return 0, 0


def centred(text, width):
    x, y = imgui.get_cursor_pos()
    imgui.set_cursor_pos((x + (width - imgui.calc_text_size(text).x) / 2, y))
    imgui.text(text)


def right_aligned(text, width):
    x, y = imgui.get_cursor_pos()
    imgui.set_cursor_pos((x + width - imgui.calc_text_size(text).x, y))
    imgui.text(text)


def nav(avail):
    """Prev | title | Next side by side, the strip stacked above the body."""
    left = clamp(STATE["nav_left"], NAV_MIN_W, avail - NAV_MIN_W * 2 - BAR * 2)
    right = clamp(STATE["nav_right"], NAV_MIN_W, avail - left - NAV_MIN_W - BAR * 2)
    middle = avail - left - right - BAR * 2
    height = clamp(STATE["nav_h"], NAV_MIN_H, NAV_MAX_H)

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 2))
    with imgui.begin_child("nav_prev", left, height):
        imgui.dummy(0, NAV_ROW - 4)
        imgui.text("Prev")
    imgui.same_line(0, 0)
    dx, _ = bar("nav_bar_left", BAR, height)
    imgui.same_line(0, 0)
    with imgui.begin_child("nav_title", middle, height):
        centred("Chapter 16. Configuring a Notebook", middle)
        imgui.dummy(0, NAV_ROW - imgui.get_text_line_height() - 8)
        centred("Part I. Installation and Configuration Instructions", middle)
    imgui.same_line(0, 0)
    dx2, _ = bar("nav_bar_right", BAR, height)
    imgui.same_line(0, 0)
    with imgui.begin_child("nav_next", right, height):
        imgui.dummy(0, NAV_ROW - 4)
        right_aligned("Next", right)
    imgui.pop_style_var()

    if dx:
        STATE["nav_left"] = clamp(left + dx, NAV_MIN_W, avail - right - NAV_MIN_W - BAR * 2)
    if dx2:
        STATE["nav_right"] = clamp(right - dx2, NAV_MIN_W, avail - left - NAV_MIN_W - BAR * 2)

    _, dy = bar("nav_bar_bottom", avail, BAR)
    if dy:
        STATE["nav_h"] = clamp(height + dy, NAV_MIN_H, NAV_MAX_H)


def heading(text, gap):
    imgui.dummy(0, gap)
    imgui.text(text)


def para(text, gap):
    imgui.dummy(0, gap)
    imgui.text_wrapped(text)


def bullet(text, level, gap):
    imgui.dummy(0, gap)
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_circle_filled(x + BULLET_X[level] - 12, y + 8, BULLET_DOT_R, BULLET_DOT, 8)
    imgui.indent(BULLET_X[level])
    imgui.text_wrapped(text)
    imgui.unindent(BULLET_X[level])


def body():
    heading("Chapter 16. Configuring a Notebook", 12)
    heading("Installation and configuration", TITLE_GAP)
    para(INSTALL, HEAD_GAP)
    heading("Power Management", PARA_GAP)
    para(POWER, HEAD_GAP)
    para(POWERMIZER, PARA_GAP)
    heading("Hotkey Switching of Display Devices", PARA_GAP)
    para(HOTKEY_1, HEAD_GAP)
    para(HOTKEY_2, PARA_GAP)
    heading("Docking Events", PARA_GAP)
    para(STATE["docking"], HEAD_GAP)
    heading("Known Notebook Issues", PARA_GAP)
    para("There are a few known issues associated with notebooks:", HEAD_GAP)
    for issue in STATE["issues"]:
        bullet(issue["text"], 0, PARA_GAP)
        for tip in issue["tips"]:
            bullet(tip, 1, PARA_GAP)


def draw():
    x, y = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + SIZE[0], y + SIZE[1], PAGE_BG)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    avail = imgui.get_content_region_available().x
    nav(avail)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (BODY_PAD_X, 0))
    with imgui.begin_child("body", 0, 0):
        body()
    imgui.pop_style_var()
    imgui.pop_style_color()
