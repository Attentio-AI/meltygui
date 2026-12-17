"""runner.py plus Retry: the shots that failed or were cancelled go back in the queue with one press.

    .venv/bin/python examples/runner_retry.py

Launch a batch and wait for sh030 and sh050 to fail (or cancel one); `Retry 2` appears beside Clear
history and queues them again as `b<batch>r <shot>`. A retry does not fail: the simulated errors are
the transient kind. runner.py is untouched and still runs alone; both keep their history in Runner.pkl.
"""
import time

from meltygui import gui, imgui, os_window, rows
from meltygui.rust import draw_button, draw_log, draw_queue
from runner import Farm, Runner, log

RETRY = 'Retry {}'      # the button's caption, with the number of shots it queues


class RetryFarm(Farm):
    """A Farm that remembers which of its jobs ended without finishing: `failed` is [(name, frames)]."""

    def __init__(self):
        super().__init__()
        self.failed = []

    def step(self, now):
        before = dict(self.plan)
        moved = super().step(now)
        for name in before.keys() - self.plan.keys():
            if self.jobs.get(name, 0.0) < 1.0:      # errored or cancelled, not done
                self.failed.append((name, before[name][1]))
        return moved

    def retry(self):
        for name, frames in self.failed:
            again = name.replace(' ', 'r ', 1) if 'r ' not in name else name
            self.jobs[again] = 0.0
            self.plan[again] = (None, frames, None, '')
        log(f'retry: {", ".join(name for name, _ in self.failed)}')
        self.failed = []


@gui(listen=())
def tools(input_value: RetryFarm):
    launched, _ = draw_button('Launch batch', name='launch', width=None)
    imgui.same_line()
    cleared, _ = draw_button('Clear history', name='clear', width=None)
    retried = False
    if input_value.failed:
        imgui.same_line()
        retried, _ = draw_button(RETRY.format(len(input_value.failed)), name='retry', width=None)
    if launched:
        input_value.launch(Runner.batch)
        Runner.batch += 1
    if cleared:
        Runner.history = ()
    if retried:
        input_value.retry()
    return launched or cleared or retried, input_value


@gui(no_save=('farm', 'clock'))
def manager(farm: RetryFarm, clock=time.monotonic, cache=None):
    """runner.manager with the Retry toolbar; the queue and history are the same calls."""
    failed = len(farm.failed)
    if farm.step(clock()):
        cache.invalidate(farm.jobs)
    if len(farm.failed) != failed:
        cache.invalidate(farm)              # the toolbar shows the count
    with rows(('tools', 'queue', 'history'), fixed=(44.0, None, None), padding=8) as layout:
        with layout.cell('tools'):
            changed, _ = tools(farm)
            if changed:
                cache.invalidate(farm.jobs)
        with layout.cell('queue'):
            draw_queue(farm.jobs, name='queue', title='Running', height=1e8, scroll=True)
        with layout.cell('history'):
            draw_log(Runner.history, name='history')
    node = cache.current
    farm.tick(lambda: cache.wake(node))
    if farm.busy():
        farm.running.set()
    else:
        farm.running.clear()


def runner_retry():
    manager(name='manager')


if __name__ == '__main__':
    os_window(runner_retry, min_width=420, min_height=320)
