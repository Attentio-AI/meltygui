import meltygui_imgui as imgui

TITLE = "Character Set Support"
TITLE_TEXT = "Annapurna SIL - Character Set Support"
SIZE = (1084, 891)

# Sizes: change these to restyle the page. STATE holds what changes at run time.
BODY_SCALE = 0.85            # the reference font is narrower than ImGui's default: this matches its line widths
TITLE_SCALE = 2.0            # the page heading
HEADING_SCALE = 1.5          # "Supported characters"
ITEM_SPACING = (8, 6)        # 17 px a text line, as in the reference
TABLE_INDENT = 10            # the table sits this far right of the text column
TABLE_RIGHT_GAP = 30         # the table stops this far short of the window edge
CELL_PAD_X = 4

INTRO = ("This font supports over 500 characters from The Unicode Standard. In total, over 1,080 glyphs are included, "
         "supporting character variants for a number of characters as well as a large number of ligated sequences, "
         "half forms and conjuncts.")

FOOTER = ("This guide is from the Annapurna SIL project version 2.000 and is copyright © 1997-2023 SIL International.")

RANGES = [
    ("C0 Controls and Basic Latin", "U+0020..U+007E"),
    ("C1 Controls and Latin-1 Supplement", "U+00A0..U+00FF"),
    ("Latin Extended-A", "U+0101, U+0113, U+0129, U+012B, U+0131, U+014B, U+014D, U+0152..U+0153, U+0160, U+0161, U+0169, U+016B, U+0178, U+017D, U+017E"),
    ("Latin Extended-B", "U+0192"),
    ("IPA Extensions", "U+0251, U+0254..U+0256, U+0259, U+025B, U+026A, U+0272..U+0273, U+0282, U+0288, U+028A, U+028C, U+0291, U+0294"),
    ("Spacing Modifier Letters", "U+02B0, U+02BC, U+02C6..U+02C7, U+02C9, U+02D0, U+02D8..U+02DD"),
    ("Combining Diacritical Marks", "U+0300..U+0305, U+0307..U+0308, U+030A, U+030C, U+0310, U+0323, U+0325, U+0327, U+034F"),
    ("Greek and Coptic", "U+03C0"),
    ("Devanagari", "U+0900..U+097F"),
    ("Latin Extended Additional", "U+1EBB"),
    ("General Punctuation", "U+2000..U+200D, U+2010..U+201E, U+2020..U+2022, U+2026..U+2027, U+202F..U+2030, U+2039..U+203A, U+2044, U+2060"),
    ("Superscripts and Subscripts", "U+2070, U+2074..U+2079"),
    ("Currency Symbols", "U+20A8, U+20AC, U+20B9"),
    ("Letterlike Symbols", "U+2122, U+2126"),
    ("Mathematical Operators", "U+2202, U+2206, U+220F, U+2211..U+2212, U+2215, U+2219, U+221A, U+221E, U+222B, U+2248, U+2260, U+2264..U+2265"),
    ("Control Pictures", "U+2423"),
    ("Geometric Shapes", "U+25CA, U+25CC"),
    ("Common Indic Number Forms", "U+A830..U+A839"),
    ("Devanagari Extended", "U+A8E0..U+A8FF"),
    ("Alphabetic Presentation Forms", "U+FB01..U+FB02"),
    ("Variation Selectors", "U+FE00..U+FE0F"),
    ("Arabic Presentation Forms-B", "U+FEFF (zero-width no-break space)"),
    ("Specials", "U+FFFC, U+FFFD"),
]

STATE = {
    "split": 502.0,            # width of the name column
    "cell_pad": 7,             # vertical cell padding: row pitch, 25 px a row and 42 for two lines
    "rows": [list(row) for row in RANGES],
    "show_footer": True,
    "footer": FOOTER,
}


def wrap_lines(text, width):
    # Word wrap with one text line per entry, so lines stack at the 17 px pitch of the reference.
    lines, line = [], ''
    for word in text.split(' '):
        test = word if not line else line + ' ' + word
        if line and imgui.calc_text_size(test).x > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


def centered(text):
    offset = (imgui.get_content_region_available().x - imgui.calc_text_size(text).x) / 2
    imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + offset)
    imgui.text(text)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE_TEXT)
    imgui.set_window_font_scale(BODY_SCALE)
    imgui.dummy(0, 12)

    for line in wrap_lines(INTRO, imgui.get_content_region_available().x):
        imgui.text(line)
    imgui.dummy(0, 6)
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text("Supported characters")
    imgui.dummy(0, 5)
    imgui.set_window_font_scale(BODY_SCALE)
    imgui.text("The following character ranges are supported by this font:")
    imgui.dummy(0, 3)

    imgui.indent(TABLE_INDENT)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (CELL_PAD_X, STATE["cell_pad"]))
    width = imgui.get_content_region_available().x - TABLE_RIGHT_GAP
    if imgui.begin_table("ranges", 2, imgui.TABLE_ROW_BACKGROUND, width):
        imgui.table_setup_column("Unicode block", imgui.TABLE_COLUMN_WIDTH_FIXED, STATE["split"])
        imgui.table_setup_column("Annapurna SIL support", imgui.TABLE_COLUMN_WIDTH_STRETCH)
        imgui.table_next_row()
        imgui.table_next_column()
        centered("Unicode block")
        imgui.table_next_column()
        centered("Annapurna SIL support")
        for name, codes in STATE["rows"]:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(name)
            imgui.table_next_column()
            for line in wrap_lines(codes, imgui.get_content_region_available().x):
                imgui.text(line)
        imgui.end_table()
    imgui.pop_style_var()
    imgui.unindent(TABLE_INDENT)

    if STATE["show_footer"]:
        imgui.dummy(0, 14)
        imgui.text_wrapped(STATE["footer"])
    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()
