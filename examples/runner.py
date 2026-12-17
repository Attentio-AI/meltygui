"""A simulated render manager: launch batches of shots, watch them render, cancel one, search the history.

    .venv/bin/python examples/runner.py

Launch queues the next sample scene as a batch. A thread advances its shots; some fail with a sample
error, at the same share on every run of that batch number, so a session can be replayed. Cancel on a
shot stops it. The history on the right keeps every start, finish, failure and cancel between runs;
type `ERROR` or a scene name to search it. Clear empties the history; with nothing running, batches number from 1 again.

The model is `Renders` (@save, `Renders.pkl` beside this file) and `Farm` (runtime only: the jobs in
flight). The views are the library's `draw_queue` and `draw_log`. Levers: `SCENES`, `ERRORS`, `FAIL`,
`TICK`, `SPEED`.
"""
import random
import threading
import time

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_log, draw_queue, draw_text

# Sample data: each scene is a batch of shots.
SCENES = (('forest', ('sh010', 'sh020', 'sh030', 'sh040', 'sh050')),
          ('harbor', ('sh100', 'sh110', 'sh120')),
          ('canyon', ('sh200', 'sh210', 'sh220', 'sh230', 'sh240', 'sh250', 'sh260')))
ERRORS = ('out of GPU memory', 'missing texture rock_albedo.exr', 'shader compile failed: volume.osl',
          'license server timeout')
FAIL = 0.2                      # chance a shot fails, decided by the batch number
TICK = 0.1                      # seconds between simulation steps
SPEED = (0.01, 0.05)            # done share a shot gains per step, low and high
GAP = 6.0                       # pixels between batches and around the toolbar


@save
class Renders:
    """What the app keeps between runs: the history, oldest first, and the last batch number."""
    history = ()
    launched = 0
    split = []                  # the batches and history column sizes


class Farm:
    """The jobs in flight, {batch: {shot: share}}, advanced by a thread while any exist.
    `step` is one tick and is what a test drives; the thread only calls it on a timer."""

    keep = False                    # True: a finished shot stays in its row at 100% until its batch ends

    def __init__(self):
        self.lock = threading.Lock()
        self.batches = {}           # batch: {shot: share}
        self.plans = {}             # (batch, shot): (speed, fail_at or None, error)
        self.tally = {}             # batch: {'done': n, 'failed': n, 'cancelled': n}
        self.lines = []             # history lines not yet taken by `drain`
        self.view = {}              # the snapshot the views draw, a new dict after each change
        self.wake = None            # thread safe: asks for a frame
        self.thread = None

    def say(self, text):
        self.lines.append(f'{time.strftime("%H:%M:%S")}  {text}')

    def launch(self, number):
        scene, shots = SCENES[(number - 1) % len(SCENES)]
        luck = random.Random(number)
        with self.lock:
            self.batches[number] = {f'{scene}/{shot}': 0.0 for shot in shots}
            self.tally[number] = {'done': 0, 'failed': 0, 'cancelled': 0}
            for shot in self.batches[number]:
                fail = luck.uniform(0.1, 0.9) if luck.random() < FAIL else None
                self.plans[number, shot] = (luck.uniform(*SPEED), fail, luck.choice(ERRORS))
            self.say(f'batch {number} started: {scene}, {len(shots)} shots')
            self.snapshot()
        if self.wake and not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def cancel(self, number, shot):
        with self.lock:
            jobs = self.batches.get(number, {})
            if shot in jobs:
                self.say(f'batch {number} {shot} cancelled at {jobs.pop(shot):.0%}')
                self.tally[number]['cancelled'] += 1
                self.close(number)
                self.snapshot()

    def shots(self, number):
        with self.lock:
            return set(self.batches.get(number, ()))

    def step(self):
        with self.lock:
            for number, jobs in list(self.batches.items()):
                for shot, done in list(jobs.items()):
                    if done >= 1.0:
                        continue            # finished and kept (`keep`)
                    speed, fail, error = self.plans[number, shot]
                    done = jobs[shot] = min(done + speed, 1.0)
                    if fail is not None and done >= fail:
                        del jobs[shot]
                        self.tally[number]['failed'] += 1
                        self.say(f'ERROR batch {number} {shot} at {done:.0%}: {error}')
                    elif done >= 1.0:
                        if not self.keep:
                            del jobs[shot]
                        self.tally[number]['done'] += 1
                        self.say(f'batch {number} {shot} done')
                self.close(number)
            self.snapshot()
            return bool(self.batches)

    def close(self, number):
        """Retire a batch with no shots left, under the lock."""
        if all(done >= 1.0 for done in self.batches[number].values()):
            del self.batches[number]
            tally = self.tally.pop(number)
            self.say(f'batch {number} finished: ' + ', '.join(f'{n} {what}' for what, n in tally.items()))

    def snapshot(self):
        self.view = {number: dict(jobs) for number, jobs in self.batches.items()}

    def run(self):
        while True:
            time.sleep(TICK)
            busy = self.step()
            self.wake()
            if not busy:
                return              # nothing in flight: the thread ends, the app idles

    def drain(self):
        """The history lines since the last call, and the snapshot to draw."""
        with self.lock:
            lines, self.lines = tuple(self.lines), []
            return lines, self.view


@gui(scroll=True, no_save=('farm',))
def batches(input_value: dict, farm: Farm = None):
    """Each batch in flight: its number, then `draw_queue`. A Cancel there cancels the shot in `farm`."""
    cancelled = False
    if not input_value:
        draw_text('No batches running. Launch one.', name='empty')
    for number, jobs in input_value.items():
        draw_text(f'Batch {number}', key=('title', number))
        if draw_queue(jobs, key=number)[0]:
            cancelled = True
            # Diff against the farm: a run after the press finds `jobs` already edited by draw_queue.
            for shot in farm.shots(number) - set(jobs):
                farm.cancel(number, shot)
        imgui.dummy(0.0, GAP)
    return cancelled, input_value       # the root runs again and takes the cancel into the history


farm = Farm()


@gui(listen=())
def toolbar(input_value: str = ''):
    """Launch and Clear on one line. Returns (True, 'launch' or 'clear') in the run one is pressed."""
    imgui.set_cursor_pos((GAP, GAP))
    launch, _ = draw_button('Launch batch', name='launch', width=None)
    imgui.same_line(spacing=GAP)
    clear, _ = draw_button('Clear history', name='clear', width=None)
    action = 'launch' if launch else 'clear' if clear else ''
    return bool(action), action


def runner(cache=None):
    """The root: cached, run by its buttons and by the farm's thread through `cache.wake`."""
    if farm.wake is None:
        node = cache.current
        farm.wake = lambda: cache.wake(node)
    with rows(('tools', 'body'), fixed=(40, None), padding=0) as frame:
        with frame.cell('tools'):
            _, action = toolbar('', name='toolbar')
        if action == 'launch':
            Renders.launched += 1
            farm.launch(Renders.launched)
        if action == 'clear':
            Renders.history, Renders.launched = (), max(farm.batches, default=0)   # running batches keep their numbers
        lines, view = farm.drain()
        Renders.history += lines
        with frame.cell('body'):
            with columns(('jobs', 'history'), sizes=Renders.split or None, mins=240, padding=GAP) as panes:
                with panes.cell('jobs'):
                    batches(view, name='batches', farm=farm)
                with panes.cell('history'):
                    draw_log(Renders.history, name='history')
                Renders.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=560, min_height=320)(runner)
