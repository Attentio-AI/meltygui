import meltygui_imgui as imgui

TITLE = "QEMU User Documentation"
SIZE = (947, 912)

# Sizes in pixels. Font scales multiply the 13 px default font.
ROW_GAP = 21                 # space under each peripheral row, a row is 13 px of text
BULLET_X = 14                # bullet centre, left of the text
BULLET_RADIUS = 2.5
HEADING_SCALE = 2.4          # h1
SUBHEADING_SCALE = 1.7       # h2
ANCHOR_GAP = 2               # space between a heading and its anchor mark
COLUMN_INSET = 12            # the column starts text this far in, so it is cut short without this
SECTION_GAP = 25             # heading to the text under it
BLOCK_GAP = 22               # text to the next heading
HIDDEN_GAP = 10              # heading to the next heading when the synopsis is hidden
RULE_GAP = 20                # last link to the rule, rule to the next heading
INK = (1.0, 1.0, 1.0, 1.0)     # the text colour of the theme
LINK = (0.45, 0.65, 1.0, 1.0)

PERIPHERALS = [
    "i440FX host PCI bridge and PIIX3 PCI to ISA bridge",
    "Cirrus CLGD 5446 PCI VGA card or dummy VGA card with Bochs VESA extensions (hardware level, including all non standard modes).",
    "PS/2 mouse and keyboard",
    "2 PCI IDE interfaces with hard disk and CD-ROM support",
    "Floppy disk",
    "PCI and ISA network adapters",
    "Serial ports",
    "IPMI BMC, either and internal or external one",
    "Creative SoundBlaster 16 sound card",
    "ENSONIQ AudioPCI ES1370 sound card",
    "Intel 82801AA AC97 Audio compatible sound card",
    "Intel HD Audio Controller and HDA codec",
    "Adlib (OPL2) - Yamaha YM3812 compatible chip",
    "Gravis Ultrasound GF1 sound card",
    "CS4231A compatible sound card",
    "PC speaker",
    "PCI UHCI, OHCI, EHCI or XHCI USB controller and a virtual USB-1.1 hub.",
]

# What the widgets read and write. Change the list length, the indent or the text and the layout follows.
STATE = {
    "show_synopsis": True,
    "list_indent": 40,
    "peripherals": list(PERIPHERALS),
    "intro": "The QEMU PC System emulator simulates the following peripherals:",
}


def bullet_row(text, color=INK):
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_circle_filled(x - BULLET_X, y + 7, BULLET_RADIUS, INK, 12)
    if color is INK:
        imgui.text(text)
    else:
        imgui.text_colored(text, *color)


def heading(text, scale, toggle=False):
    """A heading with its anchor mark beside it; `toggle` makes the heading itself a button."""
    imgui.set_window_font_scale(scale)
    imgui.columns(2, "heading " + text, False)
    imgui.set_column_width(0, imgui.calc_text_size(text).x + ANCHOR_GAP + COLUMN_INSET)
    clicked = False
    if toggle:
        clicked, _ = imgui.selectable(text, False)
    else:
        imgui.text(text)
    imgui.next_column()
    imgui.text_colored("#", *LINK)
    imgui.columns(1)
    imgui.set_window_font_scale(1.0)
    return clicked


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 0))
    with imgui.begin_child("page", 0, 0, False):
        imgui.indent(STATE["list_indent"])
        bullet_row("QEMU User Documentation")
        imgui.dummy(0, 5)
        bullet_row("Edit on GitLab", LINK)
        imgui.unindent(STATE["list_indent"])
        imgui.dummy(0, RULE_GAP)
        imgui.separator()
        imgui.dummy(0, RULE_GAP + 2)

        heading("QEMU User Documentation", HEADING_SCALE)
        imgui.dummy(0, 28)

        if heading("Synopsis", SUBHEADING_SCALE, toggle=True):
            STATE["show_synopsis"] = not STATE["show_synopsis"]
        if STATE["show_synopsis"]:
            imgui.dummy(0, SECTION_GAP)
            imgui.text("qemu-system-x86_64 [options] [disk_image]")
            imgui.dummy(0, BLOCK_GAP)
        else:
            imgui.dummy(0, HIDDEN_GAP)

        heading("Description", SUBHEADING_SCALE)
        imgui.dummy(0, SECTION_GAP)
        imgui.text_wrapped(STATE["intro"])
        imgui.dummy(0, 21)

        imgui.indent(STATE["list_indent"])
        for peripheral in STATE["peripherals"]:
            bullet_row(peripheral)
            imgui.dummy(0, ROW_GAP)
        imgui.unindent(STATE["list_indent"])

        imgui.text("SMP is supported with up to 255 CPUs.")
    imgui.pop_style_var()
