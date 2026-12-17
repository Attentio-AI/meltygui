"""Observatory: plan a night on a busy sample catalog, run simulated exposures, find an event later.

    .venv/bin/python examples/observatory.py

Left, the catalog (`draw_finder`): type to narrow, look-alike names keep their catalog ID at the right.
Right, the plan for the picked target (filter, seconds, Expose), the exposures running
(`draw_queue`, Cancel stops one) and the night's log (`draw_log`): search it by any words of an event.

Everything is local and made up: the catalog is generated from SEED, exposures are a clock that
runs SPEED times faster than real time. `Night` keeps the plan, the exposures and the log in
Night.pkl beside this file. Importing this module opens nothing; the window is under the main guard.
"""
import random
import threading
import time

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.core.rendering.gui_layout_prototype import anchor
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_log, draw_queue, draw_stepper, draw_text
from meltygui.view.common.value_view import row

# Levers
SEED = 2026                     # the sample catalog; another seed, another sky
SPEED = 10.0                    # simulated seconds per real second
TICK = 0.1                      # real seconds between exposure updates while one runs
DUSK = 20 * 3600 + 30 * 60      # the night clock starts at 20:30
FILTERS = ('L', 'R', 'G', 'B', 'Ha', 'OIII')
GAP = 6.0


def catalog(seed=SEED):
    """{id: record} of about 400 targets. Names collide on purpose: one number in several catalogs
    (NGC 2264, IC 2264, UGC 2264) and one object in parts (M 42 core, M 42 outer)."""
    rng = random.Random(seed)
    kinds = ('galaxy', 'open cluster', 'globular', 'nebula', 'planetary', 'double star')
    found, at = {}, 1000
    for number in rng.sample(range(100, 7900), 120):
        for prefix in rng.sample(('NGC', 'IC', 'UGC', 'PGC'), rng.randint(1, 4)):
            found[at] = {'name': f'{prefix} {number}', 'kind': rng.choice(kinds),
                         'mag': round(rng.uniform(5.0, 15.5), 1), 'alt': rng.randint(5, 88)}
            at += 1
    for messier in range(1, 111):
        parts = ('',) if rng.random() < 0.7 else (' core', ' outer', ' north', ' south')[:rng.randint(2, 4)]
        for part in parts:
            found[at] = {'name': f'M {messier}{part}', 'kind': rng.choice(kinds),
                         'mag': round(rng.uniform(3.0, 10.5), 1), 'alt': rng.randint(5, 88)}
            at += 1
    # The same object twice, as two imported lists name it: one name, two IDs.
    for record in rng.sample(list(found.values()), 25):
        found[at] = {**record, 'alt': rng.randint(5, 88)}
        at += 1
    return found


def clock(seconds):
    seconds = int(seconds) % 86400
    return f'{seconds // 3600:02d}:{seconds // 60 % 60:02d}'


def sample_log():
    """What happened before the app opened: setup, a weather note, a few frames."""
    notes = ('Dome opened, mount homed', 'Focus run on HD 12871, best at 18342 steps (HFR 2.1)',
             'Thin cirrus from the west, guiding RMS 0.9 arcsec', 'Flat frames done for L R G B',
             'Dew heater raised to 60 %', 'Cirrus gone, transparency good', 'Polar alignment error 1.2 arcmin')
    rng = random.Random(SEED)
    return tuple(f'{clock(DUSK - 7200 + at * 1000)}  {note}' for at, note in enumerate(rng.sample(notes, len(notes))))


CATALOG = catalog()             # one object: the finder reads a new dict again


def title(record):
    return f"{record['name']}   {record['kind']}, mag {record['mag']}, alt {record['alt']} deg"


@save
class Night:
    """The night: what is picked, how it is exposed, the exposures {label: fraction} and the log."""
    target = None
    filter = 'L'
    seconds = 30
    exposures = {}
    durations = {}              # label -> simulated seconds
    targets = {}                # label -> catalog id
    events = sample_log()
    elapsed = 0.0               # simulated seconds since DUSK
    count = 0


class Sim:
    """Advances the exposures on the render thread; a thread only wakes the view while one runs."""

    def __init__(self):
        self.last = None
        self.busy = False
        self.thread = None

    def advance(self, now):
        """Move every running exposure on by the time since the last call. Returns True when anything moved."""
        dt = 0.0 if self.last is None else (now - self.last) * SPEED
        self.last = now
        running = {label: fraction for label, fraction in Night.exposures.items() if fraction < 1.0}
        self.busy = bool(running)
        if not running or dt <= 0.0:
            return False
        Night.elapsed += dt
        # One camera: the first unfinished exposure takes the time, what is left over goes to the next.
        exposures, done = dict(Night.exposures), []
        for label, fraction in running.items():
            length = max(Night.durations.get(label, 1.0), 1e-3)
            used = min(dt, (1.0 - fraction) * length)
            exposures[label] = min(fraction + used / length, 1.0)
            dt -= used
            if exposures[label] >= 1.0:
                done.append(label)
            if dt <= 0.0:
                break
        Night.exposures = exposures
        for label in done:
            log(f'Exposure {label} finished, saved as {label.split()[0][1:]}.fits')
        self.busy = any(fraction < 1.0 for fraction in exposures.values())
        return True

    def start(self, wake):
        self.busy = True
        if self.thread is not None and self.thread.is_alive():
            return

        def run():
            while self.busy:
                time.sleep(TICK)
                wake()
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def stop(self):
        self.busy = False


def log(text):
    Night.events = Night.events + (f'{clock(DUSK + Night.elapsed)}  {text}',)


def expose(target):
    """Queue one exposure of the catalog record `target` with the current filter and seconds."""
    record = CATALOG[target]
    Night.count += 1
    label = f"#{Night.count} {record['name']} [{target}] {Night.filter} {Night.seconds}s"
    Night.exposures = {**Night.exposures, label: 0.0}
    Night.durations = {**Night.durations, label: float(Night.seconds)}
    Night.targets = {**Night.targets, label: target}
    log(f"Exposure {label} started: {title(record)}")


@gui(height=None)
def plan(input_value: object = None, width=0.0, height=0.0):
    """The picked target and how to expose it. Returns (True, target) on Expose."""
    record = CATALOG.get(input_value)
    draw_text(title(record) if record else 'Pick a target on the left', name='title')
    tall = row()
    _, Night.filter = draw_dropdown(Night.filter, name='filter', choices=FILTERS, width=80.0, height=tall)
    imgui.same_line(spacing=GAP)
    _, seconds = draw_stepper(Night.seconds, name='seconds', width=120.0, height=tall)
    Night.seconds = max(int(seconds), 1)
    imgui.same_line(spacing=GAP)
    pressed, _ = draw_button('Expose', name='expose', height=tall)
    return bool(pressed and record), input_value


@gui(no_save=('sim',))
def night(input_value: object = None, sim: Sim = None, width=0.0, height=0.0, cache=None, draw_state=None):
    """The whole app: catalog left, plan, exposures and log right."""
    if sim is None:
        sim = draw_state.sim = Sim()
        node = cache.current
        sim.wake = lambda: cache.wake(node)
        cache.on_retire(node, sim.stop)
    sim.advance(time.monotonic())
    if sim.busy:
        sim.start(sim.wake)
    anchor()
    with columns(('catalog', 'night'), sizes=None, mins=240, padding=GAP) as panes:
        with panes.cell('catalog'):
            picked, Night.target = draw_finder(Night.target, name='targets', options=CATALOG, label=title)
            if picked:
                log(f"Picked {title(CATALOG[Night.target])} [{Night.target}]")
        with panes.cell('night'):
            with rows(('plan', 'queue', 'log'), fixed=(2 * row() + GAP, None, None), mins=row(), padding=GAP) as parts:
                with parts.cell('plan'):
                    exposed, _ = plan(Night.target, name='plan')
                    if exposed:
                        expose(Night.target)
                        sim.last = time.monotonic()
                        sim.start(sim.wake)
                with parts.cell('queue'):
                    before = set(Night.exposures)
                    cancelled, _ = draw_queue(Night.exposures, name='exposures', title='Tonight')
                    if cancelled:
                        for label in before - set(Night.exposures):
                            log(f'Exposure {label} cancelled')
                        Night.exposures = dict(Night.exposures)
                with parts.cell('log'):
                    draw_log(Night.events, name='events', page_size=50)
    return False, input_value


if __name__ == '__main__':
    @os_window(min_width=640, min_height=420, initial={'width': 1100, 'height': 720})
    def observatory():
        night(name='night')
