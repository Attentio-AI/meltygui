"""curator.py with the stage on the candidate's card: once shortlisted, the card's Shortlist button
becomes that item's stage, so preparation moves forward while reading the notes.

    .venv/bin/python examples/curator_inline_stage.py

Everything but the root is curator.py's, and so is the saved `Bench`: both windows show the same work.
"""
from meltygui import columns, gui, imgui, os_window, rows
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_text
from meltygui.view.common.value_view import box_row

from curator import DIM, LABEL, MINS, SPECIMENS, STAGES, STAGE_WIDTH, Bench, actions, card, shortlist


@gui(height=None)
def listed(input_value: str, width=0.0):
    """A shortlisted candidate's buttons: its stage, and Remove. Returns (True, stage) or (True, '')."""
    moved, stage = draw_dropdown(input_value, name='stage', choices=STAGES, width=STAGE_WIDTH)
    imgui.same_line()
    dropped, _ = draw_button('Remove', name='drop', width=None)
    if dropped:
        return True, ''
    return moved, stage


def curator_inline_stage(width=None, height=None, cache=None):
    with columns(('find', 'compare', 'shortlist'), sizes=Bench.split or None, mins=MINS) as panes:
        with panes.cell('find'):
            picked, Bench.picked = draw_finder(Bench.picked, options=SPECIMENS, label=LABEL, name='finder')
            if picked and Bench.picked in SPECIMENS and Bench.picked not in Bench.compare:
                Bench.compare.append(Bench.picked)
        with panes.cell('compare'):
            ids = tuple(id for id in Bench.compare if id in SPECIMENS)
            if not ids:
                draw_text('Pick specimens to compare them', name='empty', color=DIM)
            with columns(ids or ('none',), key='cards', mins=140.0) as cards:
                for id in ids:
                    with cards.cell(id), rows(('tools', 'card'), key=('stack', id), fixed=(box_row(), None),
                                              padding=0) as stack:
                        with stack.cell('tools'):
                            if id in Bench.shortlist:
                                acted, stage = listed(Bench.shortlist[id], key=('listed', id))
                                action = ('drop' if stage == '' else 'stage') if acted else ''
                            else:
                                acted, action = actions('', key=id)
                        with stack.cell('card'):
                            card(SPECIMENS[id], key=id)
                        if action == 'list':
                            Bench.shortlist.setdefault(id, STAGES[0])
                        if action == 'stage':
                            Bench.shortlist[id] = stage
                        if action == 'drop':
                            Bench.compare.remove(id)
                        if action in ('list', 'stage'):
                            cache.invalidate(Bench.shortlist)
        with panes.cell('shortlist'):
            shortlist(Bench.shortlist, name='shortlist')
        Bench.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(curator_inline_stage, min_width=800, min_height=360)
