"""Open notes in a switcher, with the selected note's description below it.

    .venv/bin/python examples/switcher.py

Two notes are titled Groceries: each is its own tab. Close the current note with the button at the
left, pick another tab, close them all and open them again. `Desk` keeps which notes are open and
the current one in Desk.pkl beside this file.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button

from switcher_view import draw_switcher

PAD = 10.0
NOTES = {
    1: ('Groceries', 'Milk, eggs, rye bread and a bag of lemons.'),
    2: ('Groceries', 'For Saturday: charcoal, corn, limes and ice for the cooler.'),
    3: ('Ideas', 'A tensor view whose axes follow the variable under the cursor.'),
    4: ('Reading', 'Finish the chapter on adjoint methods before Thursday.'),
}


@save
class Desk:
    open = list(NOTES)
    current = 1


def title(note):
    return NOTES[note][0]


@gui(height=None, listen=())
def description(input_value: str, width=0.0):
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()


@os_window(min_width=240, min_height=120)
def switcher(width=0.0):
    _, Desk.current = draw_switcher(Desk.current, options=Desk.open, label=title, left=PAD, top=PAD,
                                    width=width - 2 * PAD)
    imgui.dummy(0.0, PAD)
    if Desk.current in NOTES:
        description(NOTES[Desk.current][1], left=PAD, width=width - 2 * PAD)
    else:
        reopen, _ = draw_button('Open all notes', name='reopen', left=PAD, width=None)
        if reopen:
            Desk.open[:] = list(NOTES)
            Desk.current = Desk.open[0]
