"""The note switcher with undo: reopen the last closed note where it was.

    .venv/bin/python examples/switcher_reopen.py

Close a few notes with the times button, then press the undo button beside it: each press brings
the latest closed note back at its old place and selects it. The app learns about a close from the
switcher's return alone, so `draw_switcher` is unchanged. `Shelf` keeps the open notes, the current
one and the closed stack in Shelf.pkl beside this file, apart from switcher.py's Desk.pkl.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button

from switcher_view import GAP, draw_switcher

PAD = 10.0
UNDO = f''            # Font Awesome's undo
NOTES = {
    1: ('Groceries', 'Milk, eggs, rye bread and a bag of lemons.'),
    2: ('Groceries', 'For Saturday: charcoal, corn, limes and ice for the cooler.'),
    3: ('Ideas', 'A tensor view whose axes follow the variable under the cursor.'),
    4: ('Reading', 'Finish the chapter on adjoint methods before Thursday.'),
}


@save
class Shelf:
    open = list(NOTES)
    current = 1
    closed = []             # (index, note), latest last


def title(note):
    return NOTES[note][0]


@gui(height=None, listen=())
def description(input_value: str, width=0.0):
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()


@gui(height=None)
def bar(input_value: object, seen: list, options=(), closed=()):
    """Undo, then the switcher. Records each close on `closed` and pops it back on undo.
    `seen` is the list as this view last drew it: the switcher edits `options` before this body
    runs again, so the place of a closed note is read from here."""
    value = input_value
    undo, _ = draw_button(UNDO, name='undo', width=None)     # always there, so close never moves
    imgui.same_line(spacing=GAP)
    if undo and closed:
        index, value = closed.pop()
        options.insert(min(index, len(options)), value)
    changed, picked = draw_switcher(value, options=options, label=title)
    if changed:
        if input_value in seen and input_value not in options:
            closed.append((seen.index(input_value), input_value))
        value = picked
    seen[:] = options
    return value != input_value, value


@os_window(min_width=240, min_height=120)
def switcher_reopen(width=0.0):
    _, Shelf.current = bar(Shelf.current, options=Shelf.open, closed=Shelf.closed, left=PAD, top=PAD,
                           width=width - 2 * PAD)
    imgui.dummy(0.0, PAD)
    if Shelf.current in NOTES:
        description(NOTES[Shelf.current][1], left=PAD, width=width - 2 * PAD)
