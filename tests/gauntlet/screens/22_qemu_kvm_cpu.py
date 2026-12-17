import meltygui_imgui as imgui

TITLE = "QEMU / KVM CPU model configuration"
SIZE = (1102, 903)

LINE = 17            # height of one text line
PITCH = 18           # distance between the lines of a paragraph
GAP = 17             # gap between a header and what follows it
PARA_GAP = 16        # gap after a paragraph, measured from its last line's top
SECTION_GAP = 21     # gap between sections
PAGE_PAD = 3         # a group outline ends this far below its last line
INK = (0.13, 0.13, 0.16, 1.0)
PAPER = (0.98, 0.98, 0.99, 1.0)
EDGE = (0.45, 0.45, 0.50, 0.12)    # faint outline of a page group, the alpha sets its strength

PASSTHROUGH = ("This passes the host CPU model features, model, stepping, exactly to the guest. Note that KVM may filter "
               "out some host CPU model features if they cannot be supported with virtualization. Live migration is "
               "unsafe when this mode is used as libvirt / QEMU cannot guarantee a stable CPU is exposed to the guest "
               "across hosts. This is the recommended CPU to use, provided live migration is not required.")
NAMED = ("QEMU comes with a number of predefined named CPU models, that typically refer to specific generations of "
         "hardware released by Intel and AMD. These allow the guest VMs to have a degree of isolation from the host CPU.")
INTRO = ("The information that follows provides recommendations for configuring CPU models on x86 hosts. The goals are "
         "to maximise performance, while protecting guest OS against various CPU hardware flaws, and optionally enabling "
         "live migration between hosts with heterogeneous CPU models.")
LIBVIRT = ("Libvirt supports a third way to configure CPU models known as \"Host model\". This uses the QEMU \"Named "
           "model\" feature, automatically picking a CPU model that is similar to the host CPU, and then adding extra "
           "features to approximate the host model as closely as possible. This does not guarantee the CPU family, "
           "stepping, etc will precisely match the host CPU, but gives much of the benefit of passthrough, while making "
           "live migration safe.")
MODELS = [
    "Haswell-v4 and Broadwell-v4 satisfy the baseline, v2, v3 and v4 ABI levels, the long term stable CPU model versions used on this host.",
    "Skylake-Server-v4 and Cascadelake-Server-v2 satisfy the baseline, v2, v3 and v4 levels on this QEMU build, shown as a compatibility level.",
    "Westmere-v2 satisfies the baseline and v2 levels only.",
]

STATE = {
    "query": "",                    # docs search box
    "passthrough_open": True,       # "Host passthrough" section, clicked to fold
    "named_open": True,             # "Named model" section
    "models": list(MODELS),         # rows of the ABI table
    "libvirt_note": LIBVIRT,        # wraps onto more lines as it grows
}


def piece(pen, x, y, w, text, h=LINE):
    """One text run at window x, y, in a w by h box. Returns True when clicked."""
    imgui.set_cursor_pos((x, y))
    clicked = imgui.invisible_button(f"{x}:{y}", w, h)
    at = imgui.get_item_rect_min()
    pen.add_text(at.x, at.y + (h - LINE) / 2, INK, text)
    return clicked


def paragraph(pen, x, y, w, text):
    """Word-wrapped text in width w. Returns the y just below its last line."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > w:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    for i, row in enumerate(lines):
        piece(pen, x, y + i * PITCH, w, row)
    return y + len(lines) * PITCH


def outline(pen, origin, x0, y0, x1, y1):
    pen.add_rect(origin.x + x0, origin.y + y0, origin.x + x1, origin.y + y1, EDGE)


def draw():
    pen = imgui.get_window_draw_list()
    origin = imgui.get_window_position()
    pen.add_rect_filled(origin.x, origin.y, origin.x + SIZE[0], origin.y + SIZE[1], PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)

    # Header and search row
    piece(pen, 50, 10, 266, "QEMU docs: CPU model configuration")
    piece(pen, 50, 28, 96, "Version 8.2.2")
    outline(pen, origin, 46, 6, 320, 50)

    imgui.set_cursor_pos((10, 85))
    imgui.set_next_item_width(561)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 1.0, 1.0, 1.0, 1.0)
    _, STATE["query"] = imgui.input_text("##docs_search", STATE["query"], 120)
    imgui.pop_style_color()
    imgui.set_cursor_pos((571, 85))
    imgui.push_style_color(imgui.COLOR_BUTTON, 0.9, 0.9, 0.93, 1.0)
    imgui.button("Go", 25, 36)
    imgui.pop_style_color()
    outline(pen, origin, 6, 81, 601, 126)

    # Model and option selectors
    piece(pen, 10, 144, 89, "Host model", 26)
    piece(pen, 99, 144, 19, "v", 26)
    piece(pen, 10, 191, 295, "Choose the CPU model the guest will see")
    outline(pen, origin, 6, 140, 310, 212)

    piece(pen, 10, 229, 119, "Passthrough", 26)
    piece(pen, 129, 229, 18, "v", 26)
    outline(pen, origin, 6, 225, 151, 259)

    piece(pen, 10, 276, 538, "The x86-64 architecture has a number of ABI compatibility levels defined.", 21)
    piece(pen, 548, 276, 14, "#", 21)
    outline(pen, origin, 6, 272, 566, 301)

    end = paragraph(pen, 10, 316, 1079, INTRO)
    outline(pen, origin, 6, 312, 1084, end + PAGE_PAD)

    piece(pen, 10, 374, 381, "Two ways to configure CPU models with QEMU / KVM")
    piece(pen, 391, 374, 13, "#")
    outline(pen, origin, 6, 370, 409, 396)

    # Passthrough and named model sections, each folds with a click on its header
    top = 409
    y = 413
    if piece(pen, 50, y, 120, "Host passthrough"):
        STATE["passthrough_open"] = not STATE["passthrough_open"]
    y += LINE + GAP
    end = y
    if STATE["passthrough_open"]:
        end = y = paragraph(pen, 50, y, 1016, PASSTHROUGH) + PARA_GAP

    if piece(pen, 50, y, 95, "Named model"):
        STATE["named_open"] = not STATE["named_open"]
    y += LINE + GAP
    end = y
    if STATE["named_open"]:
        end = y = paragraph(pen, 50, y, 1028, NAMED) + PARA_GAP
    outline(pen, origin, 46, top, 1083, end + PAGE_PAD)

    piece(pen, 10, y, 830, "In both cases, it is possible to optionally add or remove individual CPU features, "
                           "to alter what is presented to the guest.")
    y += LINE + GAP
    top = y
    y = paragraph(pen, 10, y, 1082, STATE["libvirt_note"]) + SECTION_GAP
    outline(pen, origin, 6, top - 3, 1096, y - SECTION_GAP + PAGE_PAD)

    # ABI table
    top = y
    piece(pen, 10, y, 277, "ABI compatibility levels for CPU models")
    piece(pen, 287, y, 13, "#")
    y += LINE + SECTION_GAP
    piece(pen, 10, y, 266, "Model")
    piece(pen, 276, y, 158, "baseline")
    piece(pen, 434, y, 644, "v2  v3  v4  (eg Haswell-v4)")
    rows = y + PITCH
    for i, row in enumerate(STATE["models"]):
        piece(pen, 10, rows + i * PITCH, 1070, row)
    end = rows + len(STATE["models"]) * PITCH
    outline(pen, origin, 6, top - 3, 1085, end + PAGE_PAD)

    # Filter and buttons
    y = end + PARA_GAP
    piece(pen, 97, y, 207, "Filter: all CPU features")
    piece(pen, 304, y, 12, "v")
    buttons = y + 37
    for x, w, label in ((66, 44, "Apply"), (167, 55, "Reset"), (246, 16, "#"), (305, 16, "?"), (364, 16, "x")):
        piece(pen, x, buttons, w, label)
    outline(pen, origin, 62, y - 4, 384, buttons + 21)

    imgui.pop_style_color()
