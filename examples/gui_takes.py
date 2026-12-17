"""Recorders and their takes: the worked example of `draw_takes` (meltygui/view/common/takes_view.py).

    .venv/bin/python examples/gui_takes.py

Each recorder is a `deck` view keyed by its name, so each has its own strip. Record adds a take
named by the next of CAPTIONS, so captions repeat; Reverse turns the order around; a press on a
take makes it the active one. The session is `Session`, kept in Session.pkl beside this file: try
it on a copy in a folder of its own.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button
from meltygui.view.common.takes_view import draw_takes

PAD = 8.0                       # around the decks, and between them
GAP = 4.0                       # between Record and Reverse
CAPTIONS = ('Intro', 'Verse', 'Chorus', 'Verse', 'Bridge', 'Chorus', 'Outro')   # what Record names a take, in turn


@save
class Session:
    """`captions` is {take id: caption} for every take of every recorder; a deck holds its takes' ids
    in the order shown, and the active one."""
    captions = {1: 'Intro', 2: 'Verse', 3: 'Verse', 4: 'Chorus', 5: 'Riff', 6: 'Riff', 7: 'Solo'}
    decks = {'Vocals': {'takes': (1, 2, 3, 4), 'active': 3},
             'Guitar': {'takes': (5, 6, 7), 'active': 5},
             'Drums': {'takes': (), 'active': 0}}


def caption(take):
    """The `label` of every strip: a module function, so it is the same argument on every run."""
    return Session.captions[take]


@gui(height=None, listen=())
def deck(input_value: dict, title='', captions: dict = None, width=0.0):
    """One recorder: its title, Record and Reverse, and its strip of takes."""
    imgui.text(title)
    imgui.same_line(spacing=PAD)
    recorded, _ = draw_button('Record', name='record', width=None)
    imgui.same_line(spacing=GAP)
    flipped, _ = draw_button('Reverse', name='reverse', width=None)
    if recorded:
        take = max(captions, default=0) + 1
        captions[take] = CAPTIONS[take % len(CAPTIONS)]
        input_value['takes'] = input_value['takes'] + (take,)      # a new tuple: the strip runs again
        input_value['active'] = take
    if flipped:
        input_value['takes'] = input_value['takes'][::-1]
    picked, input_value['active'] = draw_takes(input_value['active'], name='takes', options=input_value['takes'],
                                               label=caption)
    return recorded or flipped or picked, input_value


@gui(scroll=True, listen=())
def decks(input_value: dict, captions: dict = None, width=0.0):
    """Every recorder, one under the other."""
    changed = False
    for name, value in input_value.items():
        edited, _ = deck(value, key=name, title=name, captions=captions, left=PAD, width=width - 2.0 * PAD)
        imgui.dummy(0.0, PAD)
        if edited:
            changed = True
    return changed, input_value


@os_window(min_width=320, min_height=200, use_cache=False)
def recorders(width=None, height=None):
    decks(Session.decks, name='decks', captions=Session.captions, left=0.0, top=PAD, width=width, height=height - PAD)
