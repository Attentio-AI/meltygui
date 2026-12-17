"""A simulated render manager: launch batches of shots, watch them render, cancel one, search what happened.

    .venv/bin/python examples/runner.py

- Launch batch: queues every shot of SHOTS as `b<batch> <shot>`. The same shots fail at the same share
  every batch, so a run can be repeated and compared.
- Cancel on a job stops it (`draw_queue`). A failed job leaves the queue with an ERROR entry.
- History is `draw_log`: type `ERROR`, `b2` or a shot name to filter, press an entry to read it in full.
- Clear history starts the log over. The history and the batch counter are `Runner` (Runner.pkl
  beside this file); running jobs are not kept, a restart starts with an empty queue.

Levers: SHOTS is the sample data, SPEED how fast simulated frames go, TICK how often the queue moves.
"""
import threading
import time

from meltygui import gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_log, draw_queue

SPEED = 24.0            # simulated frames rendered per second, per job
TICK = 0.1              # seconds between progress updates while a job runs
TOOLS = 44.0            # height of the toolbar row

# (shot, frames, share at which it fails or None, the error it fails with)
SHOTS = (
    ('sh010_intro', 48, None, ''),
    ('sh020_forest', 96, None, ''),
    ('sh030_river', 72, 0.45, 'Out of GPU memory\nframe 33: allocating 6.2 GiB for volume cache\n  at render/volume.py:118'),
    ('sh040_cave', 60, None, ''),
    ('sh050_storm', 120, 0.8, 'Missing texture\nframe 97: textures/lightning_v3.exr not found\n  at shade/textures.py:52'),
    ('sh060_outro', 36, None, ''),
)


@save
class Runner:
    """What the app keeps between runs: the history, oldest first, and the next batch's number."""
    history = ()
    batch = 1


class Farm:
    """The simulated render farm. `jobs` is {name: share done} for `draw_queue`; `plan` holds how each
    one runs. `step` moves them on the render thread; the ticker thread only wakes the window."""

    def __init__(self):
        self.jobs = {}
        self.plan = {}                  # name: (started, frames, fail_at, error)
        self.running = threading.Event()     # set while a job runs; the ticker waits on it
        self.ticker = None

    def busy(self):
        return any(share < 1.0 for share in self.jobs.values())

    def launch(self, batch):
        for name in [name for name, share in self.jobs.items() if share >= 1.0]:
            self.forget(name)           # a new batch clears the finished rows
        for shot, frames, fail_at, error in SHOTS:
            name = f'b{batch} {shot}'
            self.jobs[name] = 0.0
            self.plan[name] = (None, frames, fail_at, error)   # started on its first step
        log(f'batch {batch} launched: {len(SHOTS)} shots')

    def forget(self, name):
        self.jobs.pop(name, None)
        self.plan.pop(name, None)

    def step(self, now):
        """Move each running job to `now`. Returns whether `jobs` changed."""
        moved = False
        for name, (started, frames, fail_at, error) in list(self.plan.items()):
            if started is None:
                started = now
                self.plan[name] = (now, frames, fail_at, error)
            if name not in self.jobs:   # Cancel in draw_queue deleted it
                log(f'{name} cancelled at frame {int(min((now - started) * SPEED, frames))} of {frames}')
                del self.plan[name]
                continue
            if self.jobs[name] >= 1.0:
                continue
            moved = True
            share = min((now - started) * SPEED / frames, 1.0)
            if fail_at is not None and share >= fail_at:
                log(f'ERROR {name} at frame {int(fail_at * frames)} of {frames}: {error}')
                self.forget(name)
            elif share >= 1.0:
                log(f'{name} done: {frames} frames in {frames / SPEED:.1f} s')
                self.jobs[name] = 1.0
            else:
                self.jobs[name] = share
        return moved

    def tick(self, wake):
        """Wake the window every TICK while `running` is set; idle, the thread waits and wakes nothing.
        Only the render thread touches `jobs` and `plan`."""
        if self.ticker is None:
            def run():
                while True:
                    self.running.wait()
                    time.sleep(TICK)
                    wake()
            self.ticker = threading.Thread(target=run, daemon=True)
            self.ticker.start()


def log(text):
    Runner.history = Runner.history + (f'{time.strftime("%H:%M:%S")}  {text}',)


@gui(listen=())
def tools(input_value: Farm):
    """The toolbar: Launch batch queues the next batch on the farm, Clear history empties the log."""
    launched, _ = draw_button('Launch batch', name='launch', width=None)
    imgui.same_line()
    cleared, _ = draw_button('Clear history', name='clear', width=None)
    if launched:
        input_value.launch(Runner.batch)
        Runner.batch += 1
    if cleared:
        Runner.history = ()
    return launched or cleared, input_value


@gui(no_save=('farm', 'clock'))
def manager(farm: Farm, clock=time.monotonic, cache=None):
    """The window's content. `farm` is built once per view; `clock` gives the time, a test passes its own."""
    now = clock()
    if farm.step(now):
        cache.invalidate(farm.jobs)         # moved in place: the queue shows the same dict
    with rows(('tools', 'queue', 'history'), fixed=(TOOLS, None, None), padding=8) as layout:
        with layout.cell('tools'):
            launched, _ = tools(farm)
            if launched:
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


def runner():
    manager(name='manager')


if __name__ == '__main__':
    # Decorated here, not at the top level: an @os_window anywhere in an imported module starts its
    # window when the importing script returns, so importing this file would open one.
    os_window(runner, min_width=420, min_height=320)
