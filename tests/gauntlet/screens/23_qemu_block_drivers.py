import meltygui_imgui as imgui

TITLE = "QEMU block drivers reference"
SIZE = (1102, 895)

LINE_GAP = 5            # px between lines of one paragraph (text is 13 px, so pitch is 18)
BODY_INDENT = 40        # body text and option names sit this far in
OPTION_INDENT = 40      # option descriptions sit one more step in
H1, H2, H3 = 2.1, 1.6, 1.2   # heading font scales
ANCHOR = "#"            # the link mark after a heading or term
TRANSPARENT = (0, 0, 0, 0)

STATE = {
    "gap": 11,           # px between blocks of text, the page rhythm
    "qcow2_open": True,  # the qcow2 section body is shown
    "raw_text": "Raw disk image format. This format has the advantage of being simple and easily exportable to all "
                "other emulators. If your file system supports holes (for example in ext2 or ext3 on Linux or NTFS "
                "on Windows), then only the written sectors will reserve space. Use qemu-img info to know the real "
                "size used by the image or ls -ls on Unix/Linux.",
    "qcow2_options": [
        ("compat", "Determines the qcow2 version to use. compat=0.10 uses the traditional image format that can be "
                   "read by any QEMU since 0.10. compat=1.1 enables image format extensions that only QEMU 1.1 and "
                   "newer understand (this is the default). Amongst others, this includes zero clusters, which allow "
                   "efficient copy-on-read for sparse images."),
        ("backing_file", "File name of a base image, see qemu-img create."),
    ],
}

PREALLOCATION = ("Preallocation mode (allowed values: off, falloc, full). falloc mode preallocates space for image "
                 "by calling posix_fallocate(). full mode preallocates space for image by writing data to underlying "
                 "storage. This data may or may not be zero, depending on the storage location.")
QCOW2 = ("QEMU image format, the most versatile format. Use it to have smaller images (useful if your filesystem "
         "does not supports holes, for example on Windows), zlib based compression and support of multiple VM "
         "snapshots.")


def paragraph(text):
    """Word-wraps into one text line per row, so lines take the same LINE_GAP pitch as other text."""
    width = imgui.get_content_region_available().x
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(candidate).x > width:
            imgui.text(line)
            line = word
        else:
            line = candidate
    imgui.text(line)


def gap():
    imgui.dummy(0, STATE["gap"])


def heading(text, scale, after, before=0):
    if before:
        imgui.dummy(0, before)
    imgui.set_window_font_scale(scale)
    imgui.text(text + ANCHOR)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, after)


def term(name):
    imgui.text(name)
    imgui.same_line(0, 0)
    imgui.text(ANCHOR)


def toggle_term(key, name):
    """A term that shows or hides its body when clicked. The highlight is transparent so it reads as plain text."""
    imgui.push_style_color(imgui.COLOR_HEADER, *TRANSPARENT)
    imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, *TRANSPARENT)
    clicked, _ = imgui.selectable(name, STATE[key], width=imgui.calc_text_size(name).x)
    imgui.pop_style_color(2)
    if clicked:
        STATE[key] = not STATE[key]
    imgui.same_line(0, 0)
    imgui.text(ANCHOR)


def option(name, text):
    term(name)
    gap()
    imgui.indent(OPTION_INDENT)
    paragraph(text)
    imgui.unindent(OPTION_INDENT)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_GAP))

    imgui.indent(BODY_INDENT)
    imgui.text("QEMU block drivers reference")
    imgui.text("Edit on GitLab")
    imgui.unindent(BODY_INDENT)

    imgui.dummy(0, 32)
    heading("QEMU block drivers reference", H1, 23)
    heading("Synopsis", H2, 16)
    imgui.text("QEMU block driver reference manual")
    heading("Description", H2, 18, before=15)
    heading("Disk image file formats", H3, 15)

    paragraph("QEMU supports many image file formats that can be used with VMs as well as with any of the "
              "tools (like qemu-img). This includes the preferred formats raw and qcow2 as well as formats "
                       "that are supported for compatibility with older QEMU versions or other hypervisors.")
    gap()
    paragraph("Depending on the image format, different options can be passed to qemu-img create and "
              "qemu-img convert using the -o option. This section describes each format and the options "
              "that are supported for it.")
    gap()

    term("raw")
    gap()
    imgui.indent(BODY_INDENT)
    paragraph(STATE["raw_text"])
    gap()
    imgui.text("Supported options:")
    gap()
    term("preallocation")
    gap()
    imgui.indent(OPTION_INDENT)
    paragraph(PREALLOCATION)
    imgui.unindent(OPTION_INDENT)
    imgui.unindent(BODY_INDENT)
    gap()

    toggle_term("qcow2_open", "qcow2")
    if STATE["qcow2_open"]:
        imgui.indent(BODY_INDENT)
        gap()
        paragraph(QCOW2)
        gap()
        imgui.text("Supported options:")
        for name, text in STATE["qcow2_options"]:
            gap()
            option(name, text)
        imgui.unindent(BODY_INDENT)

    imgui.pop_style_var()
