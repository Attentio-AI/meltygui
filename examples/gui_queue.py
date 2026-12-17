"""A batch monitor: `draw_queue` over a plain {job_name: fraction_done} dict that advances by itself.

    .venv/bin/python examples/gui_queue.py

Press Cancel on a job: it leaves the dict, the others keep counting and the Batch row is the mean
of what is left. A finished job loses its Cancel. When nothing is left to run, nothing runs.
Importing this file opens nothing: the window is declared in `main()`.
`RATES` are the levers: the share of a job done per second.
"""
import threading
import time

from meltygui import gui, os_window
from meltygui.rust import draw_queue

RATES = {'fetch': 0.20, 'tokenize': 0.12, 'train': 0.05, 'evaluate': 0.08, 'export': 0.30}
TICK = 1.0 / 30.0               # seconds between progress steps while a job runs

jobs = {name: 0.0 for name in RATES}


class Clock:
    """Wakes the view that shows it every TICK while `running`; the steps happen on the render thread."""
    running = False
    thread = None

    def start(self, wake):
        """Start ticking unless it already is; True when it started."""
        self.running = True
        if self.thread is not None and self.thread.is_alive():
            return False

        def tick():
            while self.running:
                time.sleep(TICK)
                wake()
        self.thread = threading.Thread(target=tick, daemon=True)
        self.thread.start()
        return True


clock = Clock()


def unfinished():
    return any(fraction < 1.0 for fraction in jobs.values())


@gui(listen=(), no_save=('last',))
def ticker(input_value: Clock, last=0.0, draw_state=None, cache=None):
    """Advances `jobs` by the time since its last run; the thread's wake is what runs it.
    Invalidate `ticker` after making a job unfinished again and it starts ticking again."""
    now = time.monotonic()
    if unfinished():
        node = cache.current
        if input_value.start(lambda: cache.wake(node)):
            last = now
    for name, fraction in jobs.items():
        if fraction < 1.0:
            jobs[name] = min(fraction + RATES[name] * (now - last), 1.0)
    draw_state.last = now
    input_value.running = unfinished()
    cache.invalidate(jobs)


def queue_monitor(width=None, height=None):
    ticker(clock, name='ticker', left=0.0, top=0.0, width=1.0, height=1.0)
    draw_queue(jobs, name='queue')


def main():
    os_window(min_width=320, min_height=160, use_cache=False)(queue_monitor)


if __name__ == '__main__':
    main()
