"""An observing night: pick targets in a busy sample catalog, queue simulated exposures, search the night log.

    .venv/bin/python examples/observatory.py

Three panes (`columns`): the catalog is `draw_finder` (similar names are told apart by the ID at
each row's right end), the plan is the picked target with Expose and the exposure queue
(`draw_queue`), the log is `draw_log` (type a few words of an event's description to find it).
Everything is local and simulated: no credentials, no hardware. `Night` is the app's state, kept in
`Night.pkl` beside this file; run a copy from a temp folder to keep this checkout's clean.

Levers: `SPEED` (simulated seconds per real second), `TICK` (how often a running exposure
redraws), `DUSK` (the night's clock at 0), `FILTERS`, `SEED` and `COUNT` (the sample catalog).
"""
import random
import threading
import time

from meltygui import columns, gui, imgui, os_window, run, save
from meltygui.core.rendering.gui_readers import Readers
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_log, draw_queue, draw_stepper, draw_text

SPEED = 30.0                    # simulated seconds per real second: a 300 s frame takes 10 s
TICK = 0.25                     # real seconds between redraws while an exposure runs
DUSK = 20 * 3600 + 30 * 60      # 20:30, where the night's clock starts
FILTERS = ('L', 'R', 'G', 'B', 'Ha', 'OIII')
LENGTHS = (30, 60, 120, 300, 600)
SEED, COUNT = 7, 1500
GAP = 6.0


# --- the sample catalog: {id: record}, deterministic, with names that look alike on purpose ---
KINDS = ('galaxy', 'open cluster', 'globular', 'emission nebula', 'planetary nebula', 'double star')
SKIES = ('Andromeda', 'Auriga', 'Cassiopeia', 'Cepheus', 'Cygnus', 'Draco', 'Hercules', 'Lyra',
         'Orion', 'Perseus', 'Sagittarius', 'Ursa Major', 'Virgo', 'Vulpecula')
NAMED = ('Veil Nebula', 'Veil Nebula East', 'Veil Nebula West', 'Double Cluster', 'Double Cluster',
         'Heart Nebula', 'Heart and Soul', 'Soul Nebula', 'Pinwheel', 'Pinwheel Galaxy', 'Owl Cluster',
         'Owl Nebula', 'Crescent Nebula', 'Cocoon Nebula', 'Cocoon Galaxy', 'Wizard Nebula')


def catalog():
    shuffle = random.Random(SEED)
    names = [f'M {n}' for n in range(1, 111)] + list(NAMED)
    while len(names) < COUNT:
        number = shuffle.randint(1, 7840)
        names += [f'NGC {number}', f'NGC {number}A', f'IC {number}'][:shuffle.choice((1, 1, 2, 3))]
    records = {}
    for at, name in enumerate(names[:COUNT]):
        records[f'T{at:04d}'] = {
            'name': name, 'kind': shuffle.choice(KINDS), 'sky': shuffle.choice(SKIES),
            'mag': round(shuffle.uniform(3.0, 14.5), 1), 'ra': round(shuffle.uniform(0.0, 24.0), 2),
            'dec': round(shuffle.uniform(-30.0, 89.0), 1), 'altitude': round(shuffle.uniform(5.0, 88.0)),
        }
    return records


CATALOG = catalog()


def title(record):
    """A catalog row: what tells two NGC 7000s apart before their IDs do."""
    return f"{record['name']}   {record['kind']}, {record['sky']}, mag {record['mag']}"


def clock(seconds):
    seconds = int(DUSK + seconds) % 86400
    return f'{seconds // 3600:02d}:{seconds // 60 % 60:02d}'


SAMPLE = (
    '20:30 Dome open, sky clear, seeing 2.1 arcsec',
    '20:41 Focus run with L filter, HFR 2.4 at position 18210',
    '20:55 Plate solve on M 31 off by 3 arcmin, re-centred',
    '21:12 M 31 frame 1/4 done, 300 s, L',
    '21:30 Guiding lost for 40 s, thin cloud from the west',
    '21:47 Satellite trail across M 31 frame 3, keep but mark',
    '22:05 Meridian flip on Veil Nebula East, guide star found again',
    '22:31 Dew heater raised to 60 percent, humidity 88 percent',
    '23:02 Bright meteor crossed the Double Cluster (T0113) frame, kept',
    '23:40 Wind gusts, star shapes elongated, frames 5 to 7 rejected',
    '00:15 Owl Nebula Ha frame 2/6 done, 600 s, Ha',
    '00:52 Clouds over the north, paused the queue for 12 minutes',
    '01:30 Flats with the OIII filter, 20 frames',
)


@save
class Night:
    """The app's state, kept in Night.pkl: what a first launch starts from."""
    target = 'T0030'                # the picked catalog ID
    frames = 3
    length = 300
    filter = 'L'
    exposures = {}                  # {'M 31 (T0030) L 300 s 1/3': done share}, in queue order
    plan = {}                       # the same keys: (target id, seconds, filter)
    events = SAMPLE
    seconds = 5.5 * 3600.0          # the night's simulated clock since DUSK: 02:00, after the sample
    split = []


class Camera:
    """The simulated camera: exposes the first unfinished frame of the queue. Its thread only wakes
    the view that shows the queue; the shares are advanced on the render thread, from the clock."""

    def __init__(self):
        self.ticking = False        # the thread runs; False stops it at its next tick
        self.last = None            # the clock at the last advance

    def start(self, wake):
        if self.ticking:
            return
        self.ticking, self.last = True, time.monotonic()

        def tick():
            while self.ticking:
                time.sleep(TICK)
                wake()
        threading.Thread(target=tick, daemon=True).start()

    def advance(self, exposures, plan):
        """Move the night's clock and the running frame on; return the log lines of frames that finished."""
        now = time.monotonic()
        step, self.last = (now - (self.last or now)) * SPEED, now
        done = []
        for job, share in exposures.items():
            if share >= 1.0 or job not in plan:
                continue
            seconds = plan[job][1]
            exposures[job] = min(1.0, share + step / seconds)
            if exposures[job] >= 1.0:
                done.append(job)
            break
        return step, done


@gui(no_save=('camera',))
def plan(input_value: str, camera: Camera, cache=None):
    """The picked target `input_value` (a catalog ID), Expose and the exposure queue. Edits Night in place."""
    record = CATALOG.get(input_value)
    if record is None:
        draw_text('Pick a target in the catalog', name='none')
        return False, input_value
    draw_text(f"{record['name']}  ({input_value})", name='name')
    draw_text(f"{record['kind']} in {record['sky']}, mag {record['mag']}, RA {record['ra']} h, "
              f"Dec {record['dec']}, altitude {record['altitude']} deg", name='where')
    imgui.dummy(0.0, GAP)
    expose, _ = draw_button('Expose', name='expose', width=None)
    imgui.same_line(spacing=GAP)
    _, Night.filter = draw_dropdown(Night.filter, name='filter', choices=FILTERS, width=70.0)
    imgui.same_line(spacing=GAP)
    _, Night.length = draw_dropdown(Night.length, name='length', choices=LENGTHS, label=lambda s: f'{s} s',
                                    width=80.0)
    imgui.same_line(spacing=GAP)
    _, Night.frames = draw_stepper(max(1, Night.frames), name='frames')
    Night.frames = max(1, Night.frames)
    if expose:
        for frame in range(1, Night.frames + 1):
            job = f"{record['name']} ({input_value}) {Night.filter} {Night.length} s {frame}/{Night.frames}"
            while job in Night.exposures:
                job += '+'
            Night.exposures[job] = 0.0
            Night.plan[job] = (input_value, Night.length, Night.filter)
        log(f"Queued {Night.frames} x {Night.length} s {Night.filter} on {record['name']} ({input_value})")
        cache.invalidate(Night.exposures)
    if camera.ticking:
        step, done = camera.advance(Night.exposures, Night.plan)
        Night.seconds += step
        for job in done:
            log(f'{job} done')
        cache.invalidate(Night.exposures)
    if any(share < 1.0 for share in Night.exposures.values()):
        node = cache.current
        camera.start(lambda: cache.wake(node))      # also after a restart with frames left
    else:
        camera.ticking = False
    imgui.dummy(0.0, GAP)
    draw_queue(Night.exposures, name='queue')
    # A Cancel deletes its job from the queue, maybe in a run of the queue before this one: plan still has it.
    for job in [job for job in Night.plan if job not in Night.exposures]:
        del Night.plan[job]
        log(f'Cancelled {job}')
    clear, _ = draw_button('Clear finished', name='clear', width=None)
    if clear:
        for job in [job for job, share in Night.exposures.items() if share >= 1.0]:
            del Night.exposures[job]
            del Night.plan[job]
        cache.invalidate(Night.exposures)
    return False, input_value


readers = Readers()             # the views that pass Night.events on: a new event runs them again


def log(text):
    Night.events = Night.events + (f'{clock(Night.seconds)} {text}',)
    readers.wake()


def observatory():
    with columns(('catalog', 'plan', 'log'), sizes=Night.split or None, mins=260, padding=8) as panes:
        with panes.cell('catalog'):
            _, Night.target = draw_finder(Night.target, name='catalog', options=CATALOG, label=title)
        with panes.cell('plan'):
            plan(Night.target, name='plan')
        with panes.cell('log'):
            readers.note()
            draw_log(Night.events, name='log', page_size=40)
        Night.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(observatory)
    run()
