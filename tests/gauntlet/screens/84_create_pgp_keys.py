import meltygui_imgui as imgui

TITLE = "Create PGP keys"
SIZE = (612, 1285)

STATE = {
    "column_width": 592.0,     # the reading column; drag the thin bar at its right edge
    "show_note": True,         # the note about the user ID
    "steps": [
        "Press the + button in the top-left corner of the window.",
        "Select GPG Key from the list.",
        "Enter your full name in the Full Name field.",
        "Optionally, add your email address and a comment to describe the key.",
        "Press Create.",
        "In the password dialog, enter a password for the key. Retype the password to confirm your choice.",
        "Press OK to finish.",
    ],
    "strength_text": "The key strength is measured in terms of the size of the key in bits. It is difficult and more "
                     "time consuming to break a strong key, but strong keys will slow down the encryption and signing "
                     "process. You should choose your key strength in Passwords and Keys depending on how long you want "
                     "to use the key. A small key is sufficient for short term use while a large key is more suitable "
                     "for long term use.",
}

MARGIN = 10                # page margin on the left and top
BAR_WIDTH = 6              # the draggable bar after the column
RIGHT_MARGIN = 4           # window space kept right of the bar
MIN_COLUMN = 160
LINE_GAP = 9               # item spacing: body lines 22 px apart
BLOCK_GAP = 16             # between paragraphs and list items, from the last line's top
SECTION_GAP = 21           # before a heading or a bullet
HEADING_GAP = 18           # heading to its text
HEADING_SCALE = 1.9
MARKER_X = 24              # list number
TEXT_X = 40                # list text
NOTE_X = 28                # the indented note

PASSWORDS_TEXT = ("Passwords and Keys will take some time to generate your key. While your key is being created, move your "
                  "mouse around, press some keys on your keyboard, or browse the web. This will help Passwords and Keys "
                  "to create a truly random key. The key will be listed under GnuPG keys.")
NOTE_TEXT = ("The Full Name, Email Address and Comment details of a GnuPG key are called the user ID of the key.")


def wrap(text, width):
    """Words broken to fit the width ImGui gives the column, one line each."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def bullet():
    """An empty list item: the bullet dot, on a line of its own."""
    imgui.bullet_text("")


def gap(extra):
    """Space beyond the normal item spacing (a dummy adds its own spacing too)."""
    imgui.dummy(0, extra - LINE_GAP)


def heading(text):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)
    gap(HEADING_GAP)


def paragraph(text, width, indent=0):
    """indent(0) would still move the text by ImGui's default indent, so only indent when asked."""
    if indent:
        imgui.indent(indent)
    for line in wrap(text, width - indent):
        imgui.text(line)
    if indent:
        imgui.unindent(indent)


def item(text, width, number=""):
    for i, line in enumerate(wrap(text, width - TEXT_X)):
        if i == 0 and number:
            imgui.indent(MARKER_X)
            imgui.text(number)
            imgui.unindent(MARKER_X)
            imgui.same_line(TEXT_X)
            imgui.text(line)
        else:
            imgui.indent(TEXT_X)
            imgui.text(line)
            imgui.unindent(TEXT_X)


def page(width):
    heading(TITLE)
    paragraph("To make a new PGP key:", width)
    gap(BLOCK_GAP)
    for number, step in enumerate(STATE["steps"], 1):
        item(step, width, f"{number}.")
        gap(BLOCK_GAP)
    paragraph(PASSWORDS_TEXT, width)
    if STATE["show_note"]:
        gap(BLOCK_GAP)
        paragraph(NOTE_TEXT, width, NOTE_X)
    gap(SECTION_GAP)

    heading("Advanced PGP key options")
    paragraph("Under Advanced key options, you can choose custom values for encryption type, key strength and key "
              "expiration date.", width)
    gap(BLOCK_GAP)
    bullet()
    gap(SECTION_GAP)

    heading("Encryption type")
    paragraph("Depending on your needs, create keys that can be used for signing only or for both encryption and "
              "signing. The RSA and DSA-Elgamal algorithms generate equally secure keys.", width)
    gap(BLOCK_GAP)
    bullet()
    gap(SECTION_GAP)

    heading("Key Strength")
    paragraph(STATE["strength_text"], width)
    gap(BLOCK_GAP)
    bullet()
    gap(SECTION_GAP)

    heading("Expiration Date")
    paragraph("When a key expires, certain actions no longer work. In Passwords and Keys, you can either set your key "
              "to Never Expire or select an expiration date for it.", width)
    gap(BLOCK_GAP)
    paragraph("It is recommended that you set an expiration date in case you lose access to the key. Even if your key "
              "expires, you can change the expiration to a later date.", width)


def draw():
    width = max(MIN_COLUMN, min(STATE["column_width"], imgui.get_window_width() - MARGIN - BAR_WIDTH - RIGHT_MARGIN))
    imgui.set_cursor_pos((MARGIN, MARGIN))
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_GAP))
    with imgui.begin_child("column", width, 0):
        page(width)
    imgui.pop_style_var(2)

    imgui.same_line(0, 0)
    imgui.invisible_button("column_bar", BAR_WIDTH, imgui.get_window_height() - 2 * MARGIN)
    if imgui.is_item_active():
        STATE["column_width"] = max(MIN_COLUMN, width + imgui.get_io().mouse_delta.x)
