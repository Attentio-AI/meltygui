import meltygui_imgui as imgui

TITLE = "Index"
SIZE = (690, 789)
# Opening fraction per letter section: 0 closed, 1 open, between is mid-opening.
STATE = {"dash": 1.0, "colon": 1.0, "bang": 1.0, "question": 1.0, "dot": 1.0, "star": 1.0}

TITLE_SCALE = 1.8        # the page heading is the largest text
TITLE_POS = (8, 8)
JUMP_POS = (13, 69)      # "Jump to:" label, between the two link rows
BAR_POS = (87, 60)       # first symbol of the jump bar
BAR_PITCH = 18           # symbol row to letter row
SYMBOL_GAP = 13          # space between symbols in the jump bar
LETTER_GAP = 14          # space between letters
HEADER_Y = 102           # "Index Entry" / "Section" row
CODE_X = 33              # index entry column
SECTION_X = 279          # section column
HEAD_X = 17              # section letter
FIRST_HEAD_Y = 146
ROW_PITCH = 22           # one index row to the next
HEAD_TO_ROW = 24         # section letter to its first row
SECTION_GAP = 20         # last row of a section to the next letter
LINK = (0.0, 0.0, 0.93, 1.0)

SYMBOLS = "- : ! ? . * / & # % ^ + < = > | 2 3".split()
LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]

SECTIONS = [
    ("dash", "-", [
        ("-", "Arithmetic & logical"), ("--", "Paths"), ("--", "Self & prefix operators"),
        ("---", "Bezier curves"), ("-=", "Self & prefix operators"), ("-c", "Options"),
        ("-l", "Options"), ("-u", "Options"), ("-v", "Configuring"), ("-V", "Drawing in batch mode"),
    ]),
    ("colon", ":", [(":", "Arithmetic & logical"), ("::", "Bezier curves")]),
    ("bang", "!", [("!", "Arithmetic & logical"), ("!=", "Structures"), ("!=", "Arithmetic & logical")]),
    ("question", "?", [("?", "Arithmetic & logical")]),
    ("dot", ".", [("..", "Paths"), (".asy", "Search paths")]),
    ("star", "*", [("*", "Pens"), ("*", "Arithmetic & logical"), ("**", "Arithmetic & logical")]),
]


def link_row(words, gap):
    for i, word in enumerate(words):
        if i:
            imgui.same_line(0, gap)
        imgui.text(word)


def heading(key, letter, y):
    # The invisible button makes the letter clickable; the text is drawn over it at the same spot.
    imgui.set_cursor_pos((HEAD_X, y))
    size = imgui.calc_text_size(letter)
    if imgui.invisible_button(key, size.x, size.y):
        STATE[key] = 0.0 if STATE[key] > 0.5 else 1.0
    imgui.set_cursor_pos((HEAD_X, y))
    imgui.text(letter)


def section(key, letter, rows):
    top = imgui.get_cursor_pos().y
    screen = imgui.get_cursor_screen_pos()
    origin_x, origin_y = screen.x - imgui.get_cursor_pos().x, screen.y - top
    heading(key, letter, top)

    body_top = top + HEAD_TO_ROW
    full = ROW_PITCH * len(rows) + SECTION_GAP
    shown = full * min(1.0, max(0.0, STATE[key]))

    # The rows are laid out at full height and only the reserved part shows: the rest slides in as it opens.
    imgui.push_clip_rect(origin_x, origin_y + body_top, origin_x + imgui.get_window_width(),
                         origin_y + body_top + shown, True)
    imgui.set_cursor_pos((CODE_X, body_top))
    imgui.push_style_color(imgui.COLOR_TEXT, *LINK)
    for code, where in rows:
        imgui.set_cursor_pos_x(CODE_X)
        imgui.text(code)
        imgui.same_line(SECTION_X)
        imgui.text(where)
    imgui.pop_style_color()
    imgui.pop_clip_rect()
    imgui.set_cursor_pos((HEAD_X, body_top + shown))


def draw():
    imgui.set_cursor_pos(TITLE_POS)
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, ROW_PITCH - imgui.get_text_line_height()))
    imgui.push_style_color(imgui.COLOR_TEXT, *LINK)
    imgui.set_cursor_pos(BAR_POS)
    link_row(SYMBOLS, SYMBOL_GAP)
    imgui.set_cursor_pos((BAR_POS[0], BAR_POS[1] + BAR_PITCH))
    link_row(LETTERS, LETTER_GAP)
    imgui.pop_style_color()

    imgui.set_cursor_pos(JUMP_POS)
    imgui.text("Jump to:")

    imgui.set_cursor_pos((CODE_X, HEADER_Y))
    imgui.text("Index Entry")
    imgui.same_line(SECTION_X)
    imgui.text("Section")

    imgui.set_cursor_pos((HEAD_X, FIRST_HEAD_Y))
    for key, letter, rows in SECTIONS:
        section(key, letter, rows)
    imgui.pop_style_var()
