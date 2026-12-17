"""The batch of batch_queue.py, with Undo for the last Cancel: an experiment beside the original.

    .venv/bin/python examples/batch_queue_undo.py

A Cancel removes the job, as in draw_queue; the Undo button under the queue puts it back with
the share it had, so the worker picks it up again. Only the last cancel is kept.
"""
from batch_queue import batch, work

import threading

from meltygui import gui, os_window
from meltygui.rust import draw_button, draw_queue


@gui(listen=(), no_save=('started', 'last', 'seen'))
def undoable(input_value: dict, started=False, last=None, seen=None, draw_state=None, cache=None, width=0.0,
             height=0.0):
    """draw_queue, and an Undo for the job its last Cancel removed: `last` is (name, share). `seen` is
    the batch at the end of the last run: a Cancel has already edited the dict when this body runs."""
    if not started:
        node = cache.current
        threading.Thread(target=work, args=(input_value, lambda: cache.wake(node)), daemon=True).start()
        draw_state.started = True
    changed, _ = draw_queue(input_value, name='queue')
    gone = [job for job in seen or () if job not in input_value]
    if changed and gone:
        draw_state.last = last = (gone[0], seen[gone[0]])
    if last is not None:
        undo, _ = draw_button(f'Undo cancel {last[0]}', name='undo', width=None)
        if undo:
            input_value[last[0]] = last[1]
            draw_state.last, changed = None, True
    draw_state.seen = dict(input_value)
    return changed, input_value


def queue_undo(width=None, height=None):
    undoable(batch, name='undoable', left=8.0, top=8.0, width=width - 16.0, height=None)


if __name__ == '__main__':
    os_window(queue_undo)
