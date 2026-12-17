"""The curator's desk with a comparison that shows what differs: a fact the candidates share is
dim, one no other candidate has is lit. Same model (Desk.pkl beside curator.py), so both apps
open the same shortlist; curator.py is the plain comparison to set beside it.

    .venv/bin/python examples/curator_differences.py

Lever: `LIT`, the colour of a fact that differs.
"""
from collections import Counter

from curator import DIM, FIELDS, SPECIMENS, Desk, find, listed, shortlist
from meltygui import columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_text

LIT = (1.0, 0.78, 0.35)


def unique(candidates):
    """{(specimen, field)} of each fact no other of `candidates` shares: what sets it apart."""
    seen = Counter((field, SPECIMENS[specimen][field]) for specimen in candidates for field in FIELDS)
    return frozenset((specimen, field) for specimen in candidates for field in FIELDS
                     if len(candidates) > 1 and seen[field, SPECIMENS[specimen][field]] == 1)


@gui
def contrast(input_value: type, specimen='', differ=frozenset()):
    """curator.candidate, with its facts in `differ` lit and the shared ones dim."""
    record = SPECIMENS[specimen]
    draw_text(record['name'], name='name')
    draw_text(specimen, name='id', color=DIM)
    for field in FIELDS:
        draw_text(f'{field.capitalize()}: {record[field]}', key=field, color=LIT if (specimen, field) in differ else DIM)
    draw_text(record['notes'], name='notes')
    shortlisted = False
    if specimen not in input_value.shortlist:
        shortlisted, _ = draw_button('Shortlist', name='shortlist', width=None)
        imgui.same_line()
    dropped, _ = draw_button('Drop', name='drop', width=None)
    if shortlisted:
        listed(input_value, specimen)
    if dropped:
        input_value.compare = tuple(other for other in input_value.compare if other != specimen)
    return shortlisted or dropped, input_value


def curator_differences(width=None, height=None):
    """curator.curator with `contrast` in the comparison."""
    with columns(('find', 'compare', 'shortlist'), sizes=Desk.split or None, mins=240, padding=8) as panes:
        with panes.cell('find'):
            find(Desk, name='find')
        with panes.cell('compare'):
            if not Desk.compare:
                draw_text('Pick a specimen and press Compare', name='empty', color=DIM)
            else:
                differ = unique(Desk.compare)
                with columns(Desk.compare, key='candidates', padding=6) as sides:
                    for specimen in Desk.compare:
                        with sides.cell(specimen):
                            contrast(Desk, key=specimen, specimen=specimen, differ=differ)
        with panes.cell('shortlist'):
            shortlist(Desk.shortlist, name='shortlist')
        Desk.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=900, min_height=480)(curator_differences)
