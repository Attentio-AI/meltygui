"""runner.py plus Retry: a failed or cancelled job renders again from the frame where it stopped.

    .venv/bin/python examples/runner_retry.py

A transient error (marked `True` in `SCENES`) clears on retry; a lasting one fails again at the same
frame, as a missing texture would until someone supplies it. Kept in `RunnerRetry.pkl`.

Pick a scene and press Launch: the scene is split into jobs of `Frames per job` frames, and the
farm's nodes render them in order. Cancel stops one job. The history on the right keeps every
launch, start, finish, cancel and error; type words to search it (`error`, `ocean`, `B2.3`).
Every word must match. The sample scenes fail at known frames, so a launch repeats its errors.

Levers: `SCENES` (the sample data and its errors), `NODES` (how many jobs render at once),
`TICK` (how often the farm moves). `Farm.step` is the whole simulation and runs without a window.
State is kept in `Runner.pkl` beside this file: delete it to start fresh. Jobs that were rendering
when the app closed carry on when it opens.
"""
import threading
import time

from meltygui import columns, gui, imgui, os_window, save
from meltygui.core.rendering.gui_readers import Readers
from meltygui.rust import draw_button, draw_int, draw_str, draw_tabs

# scene -> (frame count, {frame: (error, transient)}). A transient error fails only a job's first attempt.
SCENES = {
    'forest_flyby': (240, {131: ('out of GPU memory (24.3 of 24 GB)', True)}),
    'kitchen_turntable': (96, {}),
    'ocean_storm': (360, {58: ('missing texture tex/foam_mask.exr', False), 301: ('NaN radiance in volume "spray"', True)}),
    'title_cards': (48, {}),
}
SCENE_NAMES = tuple(SCENES)
NODES = ('ash', 'birch', 'cedar')     # one job renders on each at a time
TICK = 1 / 30                         # seconds between farm steps while anything renders
ACTIVE = ('queued', 'running')

# Colors by job state (linear, Rec. 2020 framework default); the bar, then its text.
FILL = {'queued': (0.22, 0.24, 0.28), 'running': (0.20, 0.42, 0.80), 'done': (0.20, 0.55, 0.32),
        'failed': (0.80, 0.22, 0.20), 'cancelled': (0.60, 0.48, 0.18)}
TRACK = (0.12, 0.13, 0.16)
TEXT = (0.92, 0.94, 0.96)
DIM = (0.58, 0.62, 0.68)
ERROR = (1.0, 0.42, 0.38)


@save('RunnerRetry.pkl')
class Runner:
    """The app's data. `jobs` are dicts in launch order, `history` is (time, job, kind, text)."""
    jobs = []
    history = []
    batch = 1             # the number of the next batch
    scene = 'forest_flyby'
    chunk = 24            # frames per job
    fps = 8               # frames each node renders per second
    split = []


class Farm:
    """Moves `Runner.jobs` on a worker thread while any job is active and stops when none are.
    Each job dict has its own readers, so a step runs only the rows it changed."""

    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.rows = {}            # job id -> Readers of that row
        self.board = Readers()    # views that show the list of jobs
        self.log = Readers()      # views that show the history

    def seen(self, job):
        self.rows.setdefault(job['id'], Readers()).note()

    def note(self, job, kind, text):
        Runner.history.append((time.time(), job, kind, text))

    def launch(self, scene, chunk):
        frames, _ = SCENES[scene]
        chunk = max(1, chunk)
        with self.lock:
            name = f'B{Runner.batch}'
            Runner.batch += 1
            for at, first in enumerate(range(1, frames + 1, chunk)):
                Runner.jobs.append({'id': f'{name}.{at + 1}', 'batch': name, 'scene': scene, 'first': first,
                                    'last': min(first + chunk - 1, frames), 'done': 0.0, 'state': 'queued',
                                    'node': '', 'error': ''})
            self.note(name, 'launch', f'{scene}, {frames} frames in jobs of {chunk}')
        self.board.wake()
        self.log.wake()
        self.start()

    def cancel(self, job):
        with self.lock:
            if job['state'] not in ACTIVE:
                return
            job['state'] = 'cancelled'
            self.note(job['id'], 'cancel', f'at frame {job["first"] + int(job["done"])} on {job["node"] or "no node"}')
            self.finish(job['batch'])
        self.wake(job)
        self.log.wake()

    def retry(self, job):
        """Queue a failed or cancelled job again, from the frame where it stopped."""
        with self.lock:
            if job['state'] in ACTIVE:
                return
            job['state'], job['error'], job['node'] = 'queued', '', ''
            job['attempt'] = job.get('attempt', 1) + 1
            self.note(job['id'], 'retry', f'attempt {job["attempt"]} from frame {job["first"] + int(job["done"])}')
        self.wake(job)
        self.log.wake()
        self.start()

    def clear(self):
        """Forget finished jobs. The history keeps what they did."""
        with self.lock:
            Runner.jobs[:] = [job for job in Runner.jobs if job['state'] in ACTIVE]
        self.board.wake()

    def finish(self, batch):
        """Log the batch's tally once its last job ended."""
        jobs = [job for job in Runner.jobs if job['batch'] == batch]
        if all(job['state'] not in ACTIVE for job in jobs):
            tally = {state: sum(job['state'] == state for job in jobs) for state in ('done', 'failed', 'cancelled')}
            self.note(batch, 'finish', ', '.join(f'{count} {state}' for state, count in tally.items() if count))

    def step(self, seconds):
        """Advance every running job by `seconds` of rendering and give free nodes queued jobs.
        Returns the jobs that changed and whether the history grew."""
        changed, logged = [], False
        with self.lock:
            busy = set()
            for job in Runner.jobs:
                if job['state'] != 'running':
                    continue
                count = job['last'] - job['first'] + 1
                before = int(job['done'])
                job['done'] = min(job['done'] + Runner.fps * seconds, count)
                changed.append(job)
                errors = {frame: text for frame, (text, transient) in SCENES[job['scene']][1].items()
                          if not (transient and job.get('attempt', 1) > 1)}
                bad = next((f for f in range(job['first'] + before, job['first'] + int(job['done'])) if f in errors), None)
                if bad is not None:
                    job['done'] = bad - job['first']
                    job['state'], job['error'] = 'failed', errors[bad]
                    self.note(job['id'], 'error', f'frame {bad} on {job["node"]}: {errors[bad]}')
                elif job['done'] >= count:
                    job['state'] = 'done'
                    self.note(job['id'], 'done', f'frames {job["first"]}-{job["last"]} on {job["node"]}')
                else:
                    busy.add(job['node'])
                    continue
                logged = True
                self.finish(job['batch'])
            free = [node for node in NODES if node not in busy]
            for job in Runner.jobs:
                if not free:
                    break
                if job['state'] == 'queued':
                    job['state'], job['node'] = 'running', free.pop(0)
                    self.note(job['id'], 'start', f'{job["scene"]} frames {job["first"]}-{job["last"]} on {job["node"]}')
                    changed.append(job)
                    logged = True
        return changed, logged

    def wake(self, job):
        readers = self.rows.get(job['id'])
        if readers is not None:
            readers.wake()

    def active(self):
        return any(job['state'] in ACTIVE for job in Runner.jobs)

    def start(self):
        with self.lock:
            if self.thread is not None or not self.active():
                return
            self.thread = threading.Thread(target=self.run, name='render farm', daemon=True)
            self.thread.start()

    def run(self):
        last = time.monotonic()
        while True:
            time.sleep(TICK)
            now = time.monotonic()
            changed, logged = self.step(now - last)
            last = now
            for job in changed:
                self.wake(job)
            if logged:
                self.log.wake()
            with self.lock:
                if not self.active():
                    self.thread = None
                    self.board.wake()
                    return


farm = Farm()


@gui(height=None)
def launch():
    """The scene, the job size and the speed, then Launch."""
    _, Runner.scene = draw_tabs(Runner.scene, options=SCENE_NAMES)
    frames, errors = SCENES[Runner.scene]
    imgui.text_colored(f'{frames} frames, {len(errors)} known errors', *DIM)
    imgui.text('Frames per job')
    imgui.same_line()
    _, Runner.chunk = draw_int(Runner.chunk, name='chunk', width=80)
    imgui.same_line()
    imgui.text('Frames per second')
    imgui.same_line()
    _, Runner.fps = draw_int(Runner.fps, name='fps', width=80)
    Runner.chunk, Runner.fps = max(1, Runner.chunk), max(1, Runner.fps)
    go, _ = draw_button('Launch', name='launch', width=None)
    imgui.same_line()
    clear, _ = draw_button('Clear finished', name='clear', width=None)
    if go:
        farm.launch(Runner.scene, Runner.chunk)
    if clear:
        farm.clear()


def caption(job):
    return f'{job["id"]}  {job["scene"]}'


@gui(height=None)        # one line: a row that grows does not move the rows under it
def job_row(input_value: dict, column=0.0, width=0.0):
    """One job: its name, its progress bar from `column`, then Cancel while it is active."""
    farm.seen(input_value)
    job = input_value
    imgui.text(caption(job))
    imgui.same_line(column)
    left, top = imgui.get_cursor_pos()
    tall = imgui.get_text_line_height() + 6.0
    button = max(imgui.calc_text_size(text).x for text in ('Cancel', 'Retry')) + 16.0
    count = job['last'] - job['first'] + 1
    share = job['done'] / count
    right = max(width - button - 6.0, left + 1.0)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(left, top, right, top + tall, TRACK, 4.0)
    draw.add_rect_filled(left, top, left + (right - left) * share, top + tall, FILL[job['state']], 4.0)
    label = f'{job["state"]} {int(job["done"])}/{count}' + (f' on {job["node"]}' if job['node'] else '')
    if job.get('attempt', 1) > 1 and not job['error']:
        label += f', attempt {job["attempt"]}'
    if job['error']:
        label = f'failed at frame {job["first"] + int(job["done"])}: {job["error"]}'
    draw.add_text(left + 6.0, top + 3.0, TEXT, label)
    imgui.dummy(right - left, tall)
    if job['state'] in ACTIVE:
        imgui.same_line()
        cancel, _ = draw_button('Cancel', name='cancel', width=button, height=tall)
        if cancel:
            farm.cancel(job)
    elif job['state'] != 'done':
        imgui.same_line()
        retry, _ = draw_button('Retry', name='retry', width=button, height=tall)
        if retry:
            farm.retry(job)


@gui(scroll=True)
def jobs(input_value: list, width=0.0):
    farm.board.note()
    if not input_value:
        imgui.text_colored('No jobs', *DIM)
    column = max((imgui.calc_text_size(caption(job)).x for job in input_value), default=0.0) + 12.0
    for job in reversed(input_value):     # newest first
        job_row(job, key=job['id'], column=column, width=width - 12.0)


@gui
def batches():
    launch()
    jobs(Runner.jobs, name='jobs')


@gui(scroll=True)
def lines(input_value: list, query=''):
    """The history, newest first, filtered to lines holding every word of `query`."""
    farm.log.note()
    words = query.lower().split()
    shown = 0
    for stamp, job, kind, text in reversed(input_value):
        line = f'{time.strftime("%H:%M:%S", time.localtime(stamp))}  {job:<7} {kind:<7} {text}'
        if all(word in line.lower() for word in words):
            if kind == 'error':
                imgui.text_colored(line, *ERROR)
            else:
                imgui.text(line)
            shown += 1
    if not shown:
        imgui.text_colored('No history' if not input_value else 'No match', *DIM)


@gui
def history(input_value: list, query='', draw_state=None):
    imgui.text('Search')
    imgui.same_line()
    _, query = draw_str(query, name='search', height=None)
    draw_state.query = query
    lines(input_value, name='lines', query=query)
    return False, input_value


@os_window(min_width=640, min_height=320)
def runner():
    farm.start()                          # carry on with jobs saved while rendering
    with columns(('batches', 'history'), sizes=Runner.split or None, padding=6) as panes:
        with panes.cell('batches'):
            batches()
        with panes.cell('history'):
            history(Runner.history)
        Runner.split = panes.sizes()
