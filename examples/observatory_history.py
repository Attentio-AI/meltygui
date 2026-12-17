"""observatory.py with the picked target's history: the log pane is split, the events that name the
picked target's ID on top, the whole night below. Pick a target and its night is there, no search.

    .venv/bin/python examples/observatory_history.py

The same night as observatory.py (its `Night`, kept in Night.pkl beside both); that file stays the
plain comparison. `HISTORY` is the top pane's share of the log column.
"""
from meltygui import columns, os_window, rows, run
from meltygui.rust import draw_finder, draw_log

from observatory import CATALOG, Night, plan, readers, title

HISTORY = 0.35
_held = {}                      # (events, target) -> the events that name it: one tuple while neither changes


def history(events, target):
    key = (events, target)
    if key not in _held:
        _held.clear()
        _held[key] = tuple(event for event in events if f'({target})' in event)
    return _held[key]


def observatory_history():
    with columns(('catalog', 'plan', 'log'), sizes=Night.split or None, mins=260, padding=8) as panes:
        with panes.cell('catalog'):
            _, Night.target = draw_finder(Night.target, name='catalog', options=CATALOG, label=title)
        with panes.cell('plan'):
            plan(Night.target, name='plan')
        with panes.cell('log'):
            readers.note()
            with rows(('history', 'night'), sizes=[HISTORY, 1.0 - HISTORY], padding=0) as stack:
                with stack.cell('history'):
                    draw_log(history(Night.events, Night.target), name='history', page_size=20)
                with stack.cell('night'):
                    draw_log(Night.events, name='log', page_size=40)
        Night.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(observatory_history)
    run()
