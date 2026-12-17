"""observatory.py with a log search that finds every word of the query, in any order.

    .venv/bin/python examples/observatory_words.py

The trial: `1018 31s finished` finds '#2 NGC 940 [1018] L 31s finished', which the stock log
(one literal substring, log_view.matches) does not. Same night, same Night.pkl: run
observatory.py beside it to compare. The lever is `words` below.
"""
from meltygui import os_window
from meltygui.view.common import log_view

import observatory


def words(log, query):
    """The indices of the entries that hold each word of `query`, in any case and order."""
    needles = query.casefold().split()
    if not needles:
        return range(len(log))
    return [at for at, text in enumerate(log) if all(needle in text.casefold() for needle in needles)]


if __name__ == '__main__':
    log_view.matches = words            # draw_log looks it up on each run

    @os_window(min_width=640, min_height=420, initial={'width': 1100, 'height': 720})
    def observatory_words():
        observatory.night(name='night')
