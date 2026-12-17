"""Trial: a log that follows its tail, beside examples/log.py (which does not).

    .venv/bin/python examples/log_follow.py

A ticker appends an event every `EVERY` seconds. While the reader is on the last page of matches,
an append moves them to the new last page; on any earlier page they stay put. Built from the
caller's side only: `draw_log(..., return_extras=True)` hands back the view's state, and a page
past the end is held to the last page by the pager. Nothing in log_view.py changes for it.
"""
import threading
import time

from meltygui import os_window
from meltygui.rust import draw_log

EVERY = 0.5                     # seconds between ticker events
SIZE = 20                       # entries on a page
END = 10 ** 9                   # a page past any end: the pager holds it to the last
seen = {'lines': tuple(f'start {at}' for at in range(95)), 'state': None}


def ticker(wake):
    while True:
        time.sleep(EVERY)
        seen['lines'] += (f'tick {len(seen["lines"])} at {time.strftime("%H:%M:%S")}',)
        wake()


def history(cache=None):
    """Read the reader's place from the last frame, then pass the longer log."""
    state = seen['state']
    if state is not None:
        reading = state.reading
        if reading.page * SIZE >= len(reading.matches) and reading.searched is not seen['lines']:
            reading.page = END
    _, _, seen['state'] = draw_log(seen['lines'], name='log', page_size=SIZE, return_extras=True)
    if not seen.get('started'):
        seen['started'] = True
        root = cache.current
        threading.Thread(target=ticker, args=(lambda: cache.wake(root),), daemon=True).start()


if __name__ == '__main__':
    os_window(history, min_width=320, min_height=240)
