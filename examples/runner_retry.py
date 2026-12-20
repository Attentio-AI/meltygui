"""runner.py with one idea added: Retry failed. A failed job goes back in the queue and, being
fixed, renders through on its second try. Kept in runner_retry.pkl, apart from runner.py's Farm.pkl.

    .venv/bin/python examples/runner_retry.py

Pick a sample batch and press Launch (again for a second copy). SLOTS jobs render at once, the
rest wait with an empty bar. Cancel stops a job; on a failed one it dismisses the row. The log
on the right holds every start, finish, cancel and error: type `error` or `forest #2` to search,
click an entry to read it in full. Speed multiplies the clock and 0 pauses it. Reset clears
everything for the next try.

The samples are the data below and fail in the same places every run. `Farm` is kept in
Farm.pkl beside this file, so a batch left running carries on after a restart.
Levers: SAMPLES, SLOTS, the speed field (renders per second of the clock), STEP.
"""
import time

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_dropdown, draw_float, draw_log, draw_queue, draw_text

# {sample: {job: (seconds to render, fraction it fails at or None, error)}}
SAMPLES = {
    'Forest flythrough': {
        'shot_010 f1-48': (4.0, None, ''),
        'shot_020 f1-96': (7.0, None, ''),
        'shot_030 f1-60': (5.0, .62, 'CUDA out of memory at frame 38\n'
                                    'Tried to allocate 2.4 GiB (GPU 0: 23.6 GiB total, 0.9 GiB free)\n'
                                    'scene: forest_v12.blend, layer canopy, samples 1024'),
        'shot_040 f1-24': (3.0, None, ''),
    },
    'Product turntable': {
        'turn_front f1-120': (6.0, None, ''),
        'turn_back f1-120': (6.0, .25, 'Missing texture: textures/bark_albedo.exr\n'
                                       'Referenced by material Walnut on mesh speaker_body\n'
                                       'Search paths: //textures, /mnt/assets/shared'),
        'turn_top f1-60': (3.5, None, ''),
    },
    'Ocean sim': {
        'cache f1-200': (9.0, None, ''),
        'whitewater f1-200': (8.0, .9, 'Simulation diverged at frame 181\n'
                                       'Velocity exceeded CFL limit 4.0 (got 11.7) in cell 412, 88, 30\n'
                                       'Lower the time step or raise substeps'),
        'beauty f1-200': (10.0, None, ''),
        'mist f1-200': (5.0, None, ''),
    },
}
NAMES = tuple(SAMPLES)
SLOTS = 3                           # jobs rendering at once
STEP = .25                          # the longest jump of the clock in seconds, so a pause or a restart resumes
FAILED = ' failed'                  # appended to a job's name when it fails
PAD = 8.
MINS = (380., 240.)                 # pane widths in pixels a divider stops at: room for a bar, for a log line


@save('runner_retry.pkl')
class Farm:
    """`batches` is {batch: {job: fraction done or None while queued}}, what draw_queue shows;
    `kinds` names each batch's sample, `history` is the log, one entry per event."""
    batches = {}
    kinds = {}
    history = ()
    sample = 'Forest flythrough'
    launched = 0
    speed = 1.0
    retried = {}                    # {batch: jobs sent again}: they do not fail twice


def now():
    return time.strftime('%H:%M:%S')


def note(*entries):
    Farm.history += tuple(f'{now()}  {entry}' for entry in entries)


def jobs(batch):
    """The batch's jobs still rendering or waiting: what the clock advances."""
    spec = SAMPLES[Farm.kinds[batch]]
    return [job for job, done in Farm.batches[batch].items() if job in spec and (done is None or done < 1.)]


def launch(sample):
    Farm.launched += 1
    batch = f'{sample.split()[0].lower()} #{Farm.launched}'
    Farm.batches[batch] = dict.fromkeys(SAMPLES[sample])
    Farm.kinds[batch] = sample
    note(f'{batch}  launched {len(SAMPLES[sample])} jobs of {sample}')


def step(seconds, cache):
    """Advance every running job by `seconds` of the clock, start queued ones in free slots and
    log what happened. Returns whether anything is still rendering or waiting."""
    pending = [(batch, job) for batch in Farm.batches for job in jobs(batch)]
    free = SLOTS - sum(Farm.batches[batch][job] is not None for batch, job in pending)
    for batch, job in pending:
        frames = Farm.batches[batch]
        done = frames[job]
        if done is None:
            if free <= 0:
                continue
            free, done = free - 1, 0.
            note(f'{batch}  {job}  started')
        length, fails, error = SAMPLES[Farm.kinds[batch]][job]
        done = min(done + seconds * Farm.speed / length, 1.)
        if fails is not None and done >= fails and job not in Farm.retried.get(batch, ()):
            rename(frames, job, f'{job}{FAILED}', fails)
            note(f'{batch}  {job}  ERROR {error}')
        else:
            frames[job] = done
            if done >= 1.:
                note(f'{batch}  {job}  finished')
        cache.invalidate(frames)
        if not jobs(batch):
            note(f'{batch}  done')
    return any(jobs(batch) for batch in Farm.batches)


def rename(frames, old, new, value):
    """Rename `old` in place, keeping the order and the dict."""
    items = [((new, value) if name == old else (name, done)) for name, done in frames.items()]
    frames.clear()
    frames.update(items)


def retry():
    """Every failed job back in its place in the queue, under its own name. Returns how many."""
    sent = 0
    for batch, frames in Farm.batches.items():
        for name in [name for name in frames if name.endswith(FAILED)]:
            job = name[:-len(FAILED)]
            rename(frames, name, job, None)
            Farm.retried.setdefault(batch, []).append(job)
            note(f'{batch}  {job}  retry')
            sent += 1
    return sent


@gui(height=None)
def toolbar(input_value: type, cache=None):
    """The sample to launch, the actions and the speed, edited on the Farm class in place.
    Returns (True, Farm) on any edit, which reruns the root and so starts or pauses the clock."""
    farm = input_value
    before, sent = (len(farm.batches), farm.launched, farm.speed), 0
    _, farm.sample = draw_dropdown(farm.sample, choices=NAMES, name='sample', width=190.)
    imgui.same_line()
    if draw_button('Launch', name='launch', width=None)[0]:
        launch(farm.sample)
    imgui.same_line()
    if draw_button('Retry failed', name='retry', width=None)[0]:
        sent = retry()
    imgui.same_line()
    if draw_button('Clear finished', name='clear', width=None)[0]:
        for batch in [batch for batch in farm.batches if not jobs(batch)]:
            del farm.batches[batch], farm.kinds[batch]
    imgui.same_line()
    if draw_button('Reset', name='reset', width=None)[0]:
        farm.batches.clear()
        farm.kinds.clear()
        farm.retried.clear()
        farm.history, farm.launched = (), 0
    imgui.same_line()
    draw_text('Speed', name='speed label', width=None)
    imgui.same_line()
    _, farm.speed = draw_float(farm.speed, name='speed', width=70.)
    changed = (len(farm.batches), farm.launched, farm.speed) != before or sent > 0
    if changed:
        cache.invalidate(farm.batches)
    return changed, farm


@gui(scroll=True)
def queues(input_value: dict, known: dict):
    """Every batch: its name, its bar and its jobs. A cancel runs draw_queue alone, so it is found
    against `known`, the names of the last run, and logged. Returns (changed, batches)."""
    changed = False
    for batch, frames in input_value.items():
        gone = [job for job in known.get(batch, ()) if job not in frames and f'{job}{FAILED}' not in frames
                and job.removesuffix(FAILED) not in frames]               # failed, or sent again
        if gone:
            note(*(f'{batch}  {job}  {"dismissed" if job.endswith(FAILED) else "cancelled"}' for job in gone))
            changed = True
        draw_text(f'{batch}  {Farm.kinds[batch]}', key=('title', batch), width=None)
        draw_queue(frames, key=batch)
        known[batch] = tuple(frames)
        imgui.dummy(0., PAD)
    for batch in [batch for batch in known if batch not in input_value]:
        del known[batch]
    if not input_value:
        draw_text('Nothing rendering. Pick a sample and press Launch.', name='empty')
    return changed, input_value


class Clock:
    """The last time the simulation stepped; None while nothing renders."""
    def __init__(self):
        self.last = None


@os_window(min_width=640, min_height=360, no_save=('clock',))
def runner_retry(split: list, clock: Clock, cache=None):
    if Farm.speed and any(jobs(batch) for batch in Farm.batches):     # consume the clock before drawing
        moment = time.monotonic()
        seconds = 0. if clock.last is None else min(moment - clock.last, STEP)
        clock.last = moment if step(seconds, cache) else None
        if clock.last is not None:
            cache.wake_next(cache.current)                  # animate only while a job is pending
    else:
        clock.last = None
    with rows(('tools', 'body'), fixed=(44, None), padding=0) as frame:
        with frame.cell('tools'):
            toolbar(Farm)
        with frame.cell('body'):
            with columns(('queue', 'log'), sizes=split or None, mins=MINS, padding=8) as panes:
                with panes.cell('queue'):
                    queues(Farm.batches)
                with panes.cell('log'):
                    draw_log(Farm.history, name='log')
                split[:] = panes.sizes()
