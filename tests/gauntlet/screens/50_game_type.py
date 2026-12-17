import meltygui_imgui as imgui

TITLE = "Game type"
SIZE = (606, 649)

PAGE_PADDING = 10        # margin around the page
ITEM_SPACING_X = 8
ITEM_SPACING_Y = 9       # 13 px line plus 9: one line every 22 px, as in the target
TITLE_GAP = 3            # space under the title, the target has it wider
BLOCK_GAP = 11           # extra space between paragraphs, steps and tables (dummy height, adds 9 more)
TITLE_SCALE = 2.0        # font scale of the page title
HEADING_SCALE = 1.5      # font scale of the section heading
SECTION_INDENT = 40      # heading and steps sit this far in
STEP_NUMBER_WIDTH = 18   # column for "1." to "4." in front of each step
TABLE_INSET = 5          # tables sit this far in from the step text
ROW_PADDING_Y = 2.5      # table rows 22 px apart: 17 px text plus this above and below
TABLE_HEADER_WIDTHS = [62, 94, 108, 110]        # fixed columns, the last one takes the rest
TABLE_ROW_WIDTHS = [180, 13, 22, 12]

STATE = {
    "intro": "You can play Robots in different ways by choosing a different game type. "
             "This changes the level of difficulty involved in playing Robots.",
    "section_indent": SECTION_INDENT,
    "safe_moves_step": True,                    # step 4, the safe moves note
    "rows": [
        ["nightmare", "2", "2", "8", "Yes"],
        ["robots2", "1", "8", "2", "Yes, but only if robots are killed while waiting"],
        ["robots with safe teleport", "0", "10", "0", "Yes, but only if robots are killed while waiting"],
        ["classic robots", "0", "10", "0", "No"],
        ["robots2 easy", "3", "8", "2", "Yes"],
    ],
}

HEADING = "To change the level of difficulty:"
STEPS_BEFORE_TABLE = [
    "Press the menu button in the top-right corner of the window and select Preferences.",
    "Select the Game tab.",
    "From the drop down menu next to Game Type, choose your option.",
]
SAFE_MOVES_STEP = (
    "If you check the Use safe moves checkbox, the game will prevent you from moving if the move would "
    "cause a robot to kill you, unless the only way to survive is to teleport. If you check the Use super "
    "safe moves checkbox, the game will prevent you from making any move in this case, so that you are "
    "forced to teleport. This reduces the level of difficulty. You can always uncheck these if you find "
    "the game too easy."
)
TABLE_HEADER = ["Game Type", "Initial safe teleports", "Initial low-risk enemy robots",
                "Initial high-risk enemy robots", "Do safe teleports increase in successive levels?"]


def draw_steps(steps, first_number, name):
    imgui.columns(2, name, False)
    imgui.set_column_width(0, STEP_NUMBER_WIDTH)
    for number, step in enumerate(steps, first_number):
        imgui.text(f"{number}.")
        imgui.next_column()
        imgui.text_wrapped(step)
        imgui.dummy(0, BLOCK_GAP)
        imgui.next_column()
    imgui.columns(1)


def draw_table(name, widths, rows):
    # The last column takes the rest of the line, so the table follows the window width.
    rest = imgui.get_content_region_available().x - sum(widths)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (0, ROW_PADDING_Y))
    if imgui.begin_table(name, len(widths) + 1, imgui.TABLE_SIZING_FIXED_FIT):
        for width in widths + [rest]:
            imgui.table_setup_column("", 0, width)
        for row in rows:
            imgui.table_next_row()
            for cell in row:
                imgui.table_next_column()
                imgui.text_wrapped(cell)
        imgui.end_table()
    imgui.pop_style_var()


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_PADDING, PAGE_PADDING))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_SPACING_X, ITEM_SPACING_Y))
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, TITLE_GAP)
    imgui.text_wrapped(STATE["intro"])
    imgui.dummy(0, BLOCK_GAP)

    section = STATE["section_indent"]
    imgui.indent(section)
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(HEADING)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, BLOCK_GAP)

    imgui.unindent(STEP_NUMBER_WIDTH)  # step numbers hang in front of the step text
    draw_steps(STEPS_BEFORE_TABLE, 1, "steps_before")

    imgui.indent(STEP_NUMBER_WIDTH + TABLE_INSET)
    draw_table("game_types_header", TABLE_HEADER_WIDTHS, [TABLE_HEADER])
    if STATE["rows"]:
        draw_table("game_types", TABLE_ROW_WIDTHS, STATE["rows"])
    imgui.dummy(0, BLOCK_GAP)
    imgui.unindent(STEP_NUMBER_WIDTH + TABLE_INSET)

    if STATE["safe_moves_step"]:
        draw_steps([SAFE_MOVES_STEP], 4, "steps_after")
    imgui.unindent(section - STEP_NUMBER_WIDTH)
    imgui.pop_style_var()
    imgui.pop_style_var()
