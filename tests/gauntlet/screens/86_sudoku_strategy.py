import meltygui_imgui as imgui

TITLE = "Strategy"
SIZE = (616, 1222)

BODY_SCALE = 1.3          # body text: the source's type size; wrapped lines fill the window width
HEADING_SCALE = 1.7       # section headings
BLOCK_GAP = 21            # space between blocks of text (their tops sit 38 px apart)
NUMBER_INDENT = 24        # the step numbers start this far in from the page margin
NUMBER_WIDTH = 18         # width of the number column
NOTE_INDENT = 22          # paragraphs under a list sit this far in
STEP_NOTE_INDENT = 28     # a step's own note sits this far right of its text

STATE = {
    "show_examples": True,
    "intro": "There is only one possibility for each cell in a Sudoku puzzle. The following strategies "
             "will help you systematically discover the solution for every cell.",
    "strategy_1": [
        ("Choose the row with the most numbers in it.",
         "You should choose the row or column with the most numbers. For simplicity, these instructions "
         "are written as if a row had the most numbers in it."),
        ("Determine which numbers in the row are missing.", ""),
        ("Choose one of the empty cells in this row. Determine which of the missing numbers are in that "
         "column or in that 3×3 box.", ""),
        ("Using earmarks, enter the missing numbers which are not in that column or 3×3 box. These "
         "numbers are candidate solutions for that cell.", ""),
        ("Go to the next empty cell of the chosen row and repeat the above method. Repeat this for every row "
         "and column, starting at those with the most numbers and continuing through to the least. Always "
         "look carefully for the numbers and don't forget the 3×3 boxes.", ""),
    ],
    "strategy_2": [
        ("Find the number which appears most often.", ""),
        ("Now look at the left vertical alignment of the 3×3 boxes and locate the column(s) in which "
         "this number appears.", ""),
        ("In this alignment, go to a 3×3 box which does not contain this number in any of its cells. Using "
         "earmarks, enter this number in every empty cell of the column in which this number does not appear. "
         "If the number appears in the row of one of these cells, do not enter it in that cell's earmarks.", ""),
        ("Repeat the last two steps for the center and right vertical alignments.", ""),
        ("Find the next number which appears most, and repeat until you have done this for all 9 numbers.", ""),
    ],
}

STRATEGY_NOTE = ("This strategy will help reveal the cells which have only one possible choice. When revealed, "
                 "you can fill those cells in with that choice, and repeat the strategy again until the entire "
                 "puzzle is solved.")
CLOSING_NOTE = ("If neither of the above strategies solves the puzzle on its own, you can alternate strategies. "
                "You can also combine the strategies.")


def heading(text):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(BODY_SCALE)


def note(text):
    imgui.indent(NOTE_INDENT)
    imgui.text_wrapped(text)
    imgui.unindent(NOTE_INDENT)


def steps(name, items):
    imgui.indent(NUMBER_INDENT)
    imgui.columns(2, name, False)
    imgui.set_column_width(0, NUMBER_WIDTH)
    for number, (body, detail) in enumerate(items, 1):
        imgui.text(f"{number}.")
        imgui.next_column()
        imgui.text_wrapped(body)
        if detail:
            imgui.indent(STEP_NOTE_INDENT)
            imgui.text_wrapped(detail)
            imgui.unindent(STEP_NOTE_INDENT)
        imgui.next_column()
    imgui.columns(1)
    imgui.unindent(NUMBER_INDENT)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, BLOCK_GAP))
    imgui.set_window_font_scale(BODY_SCALE)
    heading(TITLE)
    imgui.text_wrapped(STATE["intro"])

    heading("Strategy 1:")
    steps("strategy_1", STATE["strategy_1"])
    note(STRATEGY_NOTE)
    if STATE["show_examples"]:
        imgui.text("Example use of strategy 1.")

    heading("Strategy 2:")
    steps("strategy_2", STATE["strategy_2"])
    note(STRATEGY_NOTE)
    if STATE["show_examples"]:
        imgui.text("Example use of strategy 2.")
    note(CLOSING_NOTE)

    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()
