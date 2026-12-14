import meltygui_imgui as imgui

TITLE = "Strategy"
SIZE = (617, 715)

TITLE_POS = (10, 10)
TITLE_SCALE = 1.7          # heading size, relative to the body font
TITLE_GAP = 31             # space from the heading's bottom to the intro
LINE = 22                  # one line of running text: the step from a line to the next
PARA_GAP = 16              # space between paragraphs and steps
NOTE_HEAD_GAP = 3          # room under the "Other rows" branch before its text
TEXT_COLOR = (1, 1, 1, 1)

LEFT = 10                  # intro and title
STEP_TEXT_X = 50           # step text; its number sits STEP_NUMBER_OFFSET to the left
STEP_NUMBER_OFFSET = -20
STEP_MARGIN = 4            # running text wraps this far from the window's right edge
NOTE_X = 78
NOTE_INDENT = 28           # the branch's content indent, as the note's place
NOTE_MARGIN = 6
FINAL_X = 38               # the closing paragraph is outdented from the steps

TABLE_X = 46
TABLE_FIRST_COLUMN = 197   # sized for the wider heading
TABLE_ROW_HEIGHT = 22
TABLE_HEADINGS = ("Lights Left on the fifth Row", "Tiles to Click on the First Row")

INTRO_MARGIN = 8
STEP_1 = ("Chase the lights starting from the first row. To chase the lights in the first row, click the tile "
          "on the second row corresponding to the light in the first row. This will turn off that light in "
          "the first row.")
NOTE = ("This method can be used in the same way to chase the lights in other rows as well, i.e., if you want "
        "to chase the lights in the second row, click the corresponding tile in the third row.")
STEP_2 = ("In the same way continue to chase the lights in the second, third and fourth row. At the end of this "
          "you will be only left with the lights in the fifth row.")
STEP_3 = ("Now depending on which lights are remaining in the fifth row, click the tiles in the first row using "
          "the table given below.")
STEP_4 = ("Now again chase the lights starting from the first row. After chasing the lights this time your puzzle "
          "will be solved.")
FINAL = "This strategy doesn't always produce the optimal solution, it may take more moves."

# What changes at run time. A branch click writes note_open back here.
STATE = {
    "intro": 'This is a simple strategy to solve the Lights Off puzzle by using the method called "Chase the Lights".',
    "note_open": True,
    "rows": [("1, 2, 3", "2"), ("1, 2, 4, 5", "3"), ("1, 3, 4", "5"), ("1, 5", "1, 2"),
             ("2, 3, 5", "1"), ("2, 4", "1, 4"), ("3, 4, 5", "4")],
}


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def paragraph(text, x, margin, number=None):
    # Lines are painted one LINE apart, wrapped to the room left in the window.
    imgui.set_cursor_pos_x(x)
    left, top = imgui.get_cursor_screen_pos()
    lines = wrap(text, imgui.get_content_region_available().x - margin)
    draw = imgui.get_window_draw_list()
    if number is not None:
        draw.add_text(left + STEP_NUMBER_OFFSET, top, TEXT_COLOR, f"{number}.")
    for i, line in enumerate(lines):
        draw.add_text(left, top + i * LINE, TEXT_COLOR, line)
    imgui.dummy(0, len(lines) * LINE)


def note():
    # STATE owns the branch: it opens and closes as STATE says, and a click writes back.
    imgui.push_style_var(imgui.STYLE_INDENT_SPACING, NOTE_INDENT)
    imgui.set_cursor_pos_x(STEP_TEXT_X)
    imgui.set_next_item_open(STATE["note_open"])
    STATE["note_open"] = imgui.tree_node("Other rows")
    imgui.dummy(0, NOTE_HEAD_GAP)
    if STATE["note_open"]:
        paragraph(NOTE, NOTE_X, NOTE_MARGIN)
        imgui.tree_pop()
    imgui.pop_style_var()


def tiles_table(rows):
    imgui.set_cursor_pos_x(TABLE_X)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (4, 2))
    if imgui.begin_table("tiles", 2, imgui.TABLE_SIZING_FIXED_FIT):
        imgui.table_setup_column("lights", imgui.TABLE_COLUMN_WIDTH_FIXED, TABLE_FIRST_COLUMN)
        imgui.table_setup_column("tiles")
        imgui.table_next_row(0, TABLE_ROW_HEIGHT)
        imgui.table_next_column()
        imgui.text(TABLE_HEADINGS[0])
        imgui.table_next_column()
        imgui.text(TABLE_HEADINGS[1])
        for left, right in rows:
            imgui.table_next_row(0, TABLE_ROW_HEIGHT)
            imgui.table_next_column()
            imgui.text(left)
            imgui.table_next_column()
            imgui.text(right)
        imgui.end_table()
    imgui.pop_style_var()


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, 0))
    imgui.set_cursor_pos(TITLE_POS)
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, TITLE_GAP)

    paragraph(STATE["intro"], LEFT, INTRO_MARGIN)
    imgui.dummy(0, PARA_GAP)
    paragraph(STEP_1, STEP_TEXT_X, STEP_MARGIN, number=1)
    note()
    imgui.dummy(0, PARA_GAP)
    paragraph(STEP_2, STEP_TEXT_X, STEP_MARGIN, number=2)
    imgui.dummy(0, PARA_GAP)
    paragraph(STEP_3, STEP_TEXT_X, STEP_MARGIN, number=3)
    imgui.dummy(0, PARA_GAP)
    tiles_table(STATE["rows"])
    imgui.dummy(0, PARA_GAP)
    paragraph(STEP_4, STEP_TEXT_X, STEP_MARGIN, number=4)
    imgui.dummy(0, PARA_GAP)
    paragraph(FINAL, FINAL_X, STEP_MARGIN)
    imgui.pop_style_var()
