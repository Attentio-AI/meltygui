"""observatory.py with one idea added: an "Up now" tab over the catalog.

    .venv/bin/python examples/observatory_up_now.py

"Up now" keeps the targets above LOW at the night clock, highest first, with each one's altitude
beside its title. The list is worked out again every STEP of simulated time. Everything else
is observatory.py. This copy keeps its night in observatory_up_now.pkl, apart from the original's.

Everything is local and made up from fixed seeds: no credentials, no hardware. The catalog holds
about 9000 records, many sharing a title (three Veil Nebulas, two Horseheads) or nearly an ID
(NGC 224, NGC 2244, NGC 2240). The finder shows the ID beside each title. The log starts with
last night's session, so there is something to search.

Pick a target, choose band, length and frames and press Queue. The camera exposes one frame at a
time on a simulated clock (SPEED). Each start, finish, cancel and note is logged. Type into the
log's search to find one later. Night.pkl beside this file keeps the plan, the queue and the log.
Delete it to start the sample night again.

Levers: SPEED, TICK, SITE, BANDS, the FAMOUS list, `sample` (last night) and `finish` (what a
frame records).
"""
import math
import random
import re
import threading
import time
from collections import namedtuple
from datetime import datetime, timedelta

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import (draw_button, draw_tabs, draw_dropdown, draw_finder, draw_float, draw_log, draw_queue,
                           draw_stepper, draw_str, draw_text)

SPEED = 60.0                    # simulated seconds per real second
TICK = 1 / 20                   # real seconds between camera steps while a frame is exposing
SITE = 40.0                     # latitude in degrees north
LST0 = 5.73                     # local sidereal time at midnight, hours (mid December)
DITHER = 8.0                    # simulated seconds between frames: readout and dither
MIDNIGHT = datetime(2026, 12, 18)
START = MIDNIGHT - timedelta(hours=3)       # Night.clock counts seconds from here
BANDS = ('L', 'R', 'G', 'B', 'Ha', 'OIII', 'SII')
LOW = 30.0                      # degrees: the lowest a target in Up now
STEP = 600.0                    # simulated seconds between two Up now lists
SKIES = ('All', 'Up now')

Target = namedtuple('Target', 'id title kind constellation ra dec mag')

# ID, title, kind, constellation, RA hours, Dec degrees, magnitude
FAMOUS = (
    ('NGC 2237', 'Rosette Nebula', 'Emission nebula', 'Monoceros', 6.54, 5.03, 9.0),
    ('NGC 2244', 'Rosette Nebula', 'Open cluster', 'Monoceros', 6.54, 4.95, 4.8),
    ('NGC 2246', 'Rosette Nebula', 'Emission nebula', 'Monoceros', 6.55, 5.13, 9.0),
    ('NGC 6960', 'Veil Nebula', 'Supernova remnant', 'Cygnus', 20.76, 30.71, 7.0),
    ('NGC 6979', 'Veil Nebula', 'Supernova remnant', 'Cygnus', 20.85, 32.00, 7.0),
    ('NGC 6992', 'Veil Nebula', 'Supernova remnant', 'Cygnus', 20.94, 31.72, 7.0),
    ('NGC 869', 'Double Cluster', 'Open cluster', 'Perseus', 2.32, 57.13, 3.7),
    ('NGC 884', 'Double Cluster', 'Open cluster', 'Perseus', 2.37, 57.15, 3.8),
    ('M 31', 'Andromeda Galaxy', 'Galaxy', 'Andromeda', 0.71, 41.27, 3.4),
    ('M 32', 'Andromeda Satellite', 'Galaxy', 'Andromeda', 0.71, 40.87, 8.1),
    ('M 110', 'Andromeda Satellite', 'Galaxy', 'Andromeda', 0.67, 41.69, 8.5),
    ('M 42', 'Orion Nebula', 'Emission nebula', 'Orion', 5.59, -5.39, 4.0),
    ('M 43', "De Mairan's Nebula", 'Emission nebula', 'Orion', 5.59, -5.27, 9.0),
    ('NGC 1977', 'Running Man Nebula', 'Reflection nebula', 'Orion', 5.59, -4.83, 7.0),
    ('IC 434', 'Horsehead Nebula', 'Emission nebula', 'Orion', 5.68, -2.46, 7.3),
    ('B 33', 'Horsehead Nebula', 'Dark nebula', 'Orion', 5.68, -2.46, 6.8),
    ('NGC 2024', 'Flame Nebula', 'Emission nebula', 'Orion', 5.70, -1.85, 10.0),
    ('M 78', 'M 78', 'Reflection nebula', 'Orion', 5.78, 0.08, 8.3),
    ('M 45', 'Pleiades', 'Open cluster', 'Taurus', 3.79, 24.12, 1.6),
    ('M 1', 'Crab Nebula', 'Supernova remnant', 'Taurus', 5.58, 22.01, 8.4),
    ('NGC 1499', 'California Nebula', 'Emission nebula', 'Perseus', 4.00, 36.42, 6.0),
    ('IC 405', 'Flaming Star Nebula', 'Emission nebula', 'Auriga', 5.27, 34.27, 6.0),
    ('IC 410', 'Tadpoles Nebula', 'Emission nebula', 'Auriga', 5.38, 33.50, 7.5),
    ('M 81', "Bode's Galaxy", 'Galaxy', 'Ursa Major', 9.93, 69.07, 6.9),
    ('M 82', 'Cigar Galaxy', 'Galaxy', 'Ursa Major', 9.93, 69.68, 8.4),
    ('M 65', 'Leo Triplet', 'Galaxy', 'Leo', 11.31, 13.09, 10.3),
    ('M 66', 'Leo Triplet', 'Galaxy', 'Leo', 11.34, 12.99, 8.9),
    ('NGC 3628', 'Leo Triplet', 'Galaxy', 'Leo', 11.34, 13.59, 9.5),
    ('M 51', 'Whirlpool Galaxy', 'Galaxy', 'Canes Venatici', 13.50, 47.20, 8.4),
    ('NGC 5195', 'Whirlpool Galaxy', 'Galaxy', 'Canes Venatici', 13.50, 47.27, 9.6),
    ('M 101', 'Pinwheel Galaxy', 'Galaxy', 'Ursa Major', 14.05, 54.35, 7.9),
    ('M 33', 'Triangulum Pinwheel', 'Galaxy', 'Triangulum', 1.56, 30.66, 5.7),
    ('NGC 7000', 'North America Nebula', 'Emission nebula', 'Cygnus', 20.98, 44.33, 4.0),
    ('IC 5070', 'Pelican Nebula', 'Emission nebula', 'Cygnus', 20.84, 44.37, 8.0),
    ('IC 1805', 'Heart Nebula', 'Emission nebula', 'Cassiopeia', 2.55, 61.45, 6.5),
    ('IC 1848', 'Soul Nebula', 'Emission nebula', 'Cassiopeia', 2.85, 60.43, 6.5),
    ('NGC 281', 'Pacman Nebula', 'Emission nebula', 'Cassiopeia', 0.88, 56.62, 7.4),
    ('NGC 7635', 'Bubble Nebula', 'Emission nebula', 'Cassiopeia', 23.34, 61.20, 10.0),
    ('NGC 457', 'Owl Cluster', 'Open cluster', 'Cassiopeia', 1.33, 58.33, 6.4),
    ('M 97', 'Owl Nebula', 'Planetary nebula', 'Ursa Major', 11.25, 55.02, 9.9),
    ('M 27', 'Dumbbell Nebula', 'Planetary nebula', 'Vulpecula', 20.00, 22.72, 7.4),
    ('M 76', 'Little Dumbbell Nebula', 'Planetary nebula', 'Perseus', 1.70, 51.58, 10.1),
    ('NGC 2392', 'Eskimo Nebula', 'Planetary nebula', 'Gemini', 7.48, 20.91, 9.1),
    ('NGC 891', 'Silver Sliver Galaxy', 'Galaxy', 'Andromeda', 2.38, 42.35, 10.0),
    ('NGC 4565', 'Needle Galaxy', 'Galaxy', 'Coma Berenices', 12.60, 25.99, 9.6),
    ('NGC 2264', 'Christmas Tree Cluster', 'Open cluster', 'Monoceros', 6.68, 9.90, 3.9),
    ('IC 2177', 'Seagull Nebula', 'Emission nebula', 'Monoceros', 7.10, -10.70, 8.0),
    ('Sh2-155', 'Cave Nebula', 'Emission nebula', 'Cepheus', 22.95, 62.60, 7.7),
    ('Sh2-157', 'Lobster Claw Nebula', 'Emission nebula', 'Cassiopeia', 23.27, 60.30, 8.0),
    ('NGC 7023', 'Iris Nebula', 'Reflection nebula', 'Cepheus', 21.02, 68.17, 6.8),
    ('M 13', 'Great Hercules Cluster', 'Globular cluster', 'Hercules', 16.69, 36.46, 5.8),
    ('M 35', 'M 35', 'Open cluster', 'Gemini', 6.15, 24.33, 5.3),
    ('M 36', 'Pinwheel Cluster', 'Open cluster', 'Auriga', 5.60, 34.14, 6.3),
    ('M 37', 'M 37', 'Open cluster', 'Auriga', 5.87, 32.55, 6.2),
    ('M 38', 'Starfish Cluster', 'Open cluster', 'Auriga', 5.48, 35.85, 7.4),
)

CONSTELLATIONS = ('Andromeda', 'Aquarius', 'Aries', 'Auriga', 'Camelopardalis', 'Cancer', 'Canis Major',
                  'Cassiopeia', 'Cepheus', 'Cetus', 'Cygnus', 'Draco', 'Eridanus', 'Gemini', 'Hydra', 'Leo',
                  'Lynx', 'Monoceros', 'Orion', 'Pegasus', 'Perseus', 'Pisces', 'Taurus', 'Ursa Major', 'Virgo')


def catalog():
    """FAMOUS, then seeded NGC, IC and HD fill to make the list busy. Sorted by catalog and number."""
    found = {row[0]: Target(*row) for row in FAMOUS}
    rng = random.Random(2026)
    for prefix, last, kinds, faint in (('NGC ', 7840, ('Galaxy', 'Galaxy', 'Open cluster', 'Nebula'), 10.0),
                                       ('IC ', 5386, ('Galaxy', 'Galaxy', 'Nebula'), 12.0),
                                       ('HD ', 225300, ('Double star', 'Variable star'), 6.0)):
        for number in sorted(rng.sample(range(1, last), {'NGC ': 5200, 'IC ': 2600, 'HD ': 1200}[prefix])):
            name = f'{prefix}{number}'
            if name not in found:
                found[name] = Target(name, name, rng.choice(kinds), rng.choice(CONSTELLATIONS),
                                     rng.uniform(0, 24), math.degrees(math.asin(rng.uniform(-1, 1))),
                                     round(faint + rng.uniform(0, 5), 1))

    def order(name):
        prefix, number = re.match(r'(\D+)(\d+)', name).groups()
        return prefix, int(number)
    return {name: found[name] for name in sorted(found, key=order)}


CATALOG = catalog()
IDS = tuple(CATALOG)            # one object: the finder works out its rows only when this changes


def title(name):
    return CATALOG[name].title


# --- the sky ---------------------------------------------------------------
def hours(clock):
    """Hours after midnight at `clock` seconds of Night.clock."""
    return clock / 3600.0 - 3.0


def altitude(target, clock):
    lst = LST0 + hours(clock) * 1.00273791
    hour = math.radians((lst - target.ra) * 15.0)
    lat, dec = math.radians(SITE), math.radians(target.dec)
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour)))


def transit(target):
    """Hours after midnight when `target` crosses the meridian, from -12 to 12."""
    after = ((target.ra - LST0) % 24.0) / 1.00273791
    return after - 24.0 if after > 12.0 else after


def stamp(clock):
    return f'{START + timedelta(seconds=clock):%b %d %H:%M}'


def sky(text):
    """RA hours or Dec degrees as h m or degrees and arc minutes."""
    whole = int(abs(text))
    return whole, int((abs(text) - whole) * 60)


# --- last night ------------------------------------------------------------
INCIDENTS = ('satellite trail across the lower half', 'passing cloud, star count down to 40%',
             'guiding RMS 1.9" during a gust', 'frame rejected: tracking jump in RA',
             'airplane lights through the corner', 'dew on the corrector, heater raised to 70%')


def sample():
    """Last night's session, seeded: what the log holds on the first launch."""
    rng = random.Random(1216)
    clock = -86400.0 - 2.4 * 3600.0                     # Dec 16, 18:36
    lines = [f'{stamp(clock)}  Roof opened. 2.4 °C, humidity 58%, wind NW 9 km/h']
    clock += 600.0
    lines.append(f'{stamp(clock)}  Focus run in L: best position 14 230, HFR 1.9 px')
    plan = (('NGC 6992', 'Ha', 300, 8), ('NGC 6960', 'Ha', 300, 6), ('NGC 6979', 'OIII', 300, 6),
            ('IC 1805', 'Ha', 300, 12), ('IC 1848', 'Ha', 300, 12), ('NGC 869', 'L', 30, 40),
            ('NGC 884', 'L', 30, 40), ('M 31', 'L', 120, 30), ('M 110', 'L', 120, 12), ('IC 434', 'Ha', 300, 10),
            ('B 33', 'L', 120, 12), ('NGC 2244', 'OIII', 300, 12), ('NGC 2237', 'Ha', 300, 12),
            ('M 81', 'L', 180, 20), ('M 82', 'Ha', 300, 10))
    for name, band, seconds, frames in plan:
        target = CATALOG[name]
        clock += 90.0
        lines.append(f'{stamp(clock)}  Slewed to {name} ({target.title}), altitude {altitude(target, clock + 86400):.0f}°')
        lines.append(f'{stamp(clock)}  Plate solve: {rng.uniform(0.2, 2.5):.1f}\' from center, synced')
        for frame in range(1, frames + 1):
            clock += seconds + DITHER
            note = f': {rng.choice(INCIDENTS)}' if rng.random() < 0.12 else ''
            lines.append(f'{stamp(clock)}  Frame {frame} of {frames} of {name} ({target.title}){note}, {band} '
                         f'{seconds} s, FWHM {rng.uniform(1.8, 3.2):.1f}"')
        if rng.random() < 0.4:
            lines.append(f'{stamp(clock)}  Refocus after a {rng.uniform(0.8, 1.6):.1f} °C drop: HFR 2.4 to 1.9 px')
    lines.append(f'{stamp(clock)}  Roof closed: cloud bank from the west')
    lines.append(f'{stamp(0.0)}  Roof opened. 1.1 °C, humidity 64%, wind W 6 km/h')
    return tuple(lines)


@save('observatory_up_now.pkl')
class Night:
    """The night: what is picked, the next exposure, the queue and the log. Kept in Night.pkl.
    `batch` is {job: fraction done, None while waiting}; `jobs` is {job: (ID, band, seconds, frame, frames)}."""
    target = 'NGC 2244'
    band = 'Ha'
    seconds = 300.0
    frames = 5
    note = ''
    clock = 0.0
    batch = {}
    jobs = {}
    log = sample()
    sky = 'All'


# --- the camera ------------------------------------------------------------
class Camera:
    """Exposes the first waiting frame of Night.batch on the render thread. While a frame runs,
    a thread wakes the window every TICK; with nothing to expose it waits and nothing runs."""

    def __init__(self):
        self.running = threading.Event()
        self.last = None
        self.thread = None

    def start(self, wake):
        def loop():
            while True:
                self.running.wait()
                time.sleep(TICK)
                wake()
        self.thread = threading.Thread(target=loop, daemon=True, name='camera')
        self.thread.start()

    def step(self):
        """Advance the exposing frame by the real time since the last step. Returns whether
        Night changed. Called once per run of the window, before drawing."""
        changed = False
        for job in [job for job in Night.jobs if job not in Night.batch]:
            name, band, seconds, frame, frames = Night.jobs.pop(job)
            log(f'Cancelled frame {frame} of {frames} of {name} ({title(name)}) in {band}')
            changed = True
        job = next((job for job, done in Night.batch.items() if done is None or done < 1.0), None)
        now = time.monotonic()
        if job is None:
            self.last = None
            self.running.clear()
            return changed
        name, band, seconds, frame, frames = Night.jobs[job]
        if Night.batch[job] is None:
            Night.batch[job] = 0.0
            log(f'Started frame {frame} of {frames} of {name} ({title(name)}) in {band}, {seconds:g} s, '
                f'altitude {altitude(CATALOG[name], Night.clock):.0f}°')
        elif self.last is not None:
            spent = min(now - self.last, 0.5) * SPEED          # a stall, a suspend: no jump
            done = Night.batch[job] + spent / seconds
            Night.clock += min(spent, (1.0 - Night.batch[job]) * seconds)
            Night.batch[job] = min(done, 1.0)
            if done >= 1.0:
                finish(job)
        self.last = now
        self.running.set()
        return True


camera = Camera()


def log(text):
    Night.log += (f'{stamp(Night.clock)}  {text}',)


def finish(job):
    """What a finished frame records: seeing from the altitude, now and then an incident."""
    name, band, seconds, frame, frames = Night.jobs.pop(job)
    target = CATALOG[name]
    high = altitude(target, Night.clock)
    rng = random.Random(f'{job}{Night.clock}')
    if high <= 0.0:
        note, seeing = ': target below the horizon, frame is sky', ''
    else:
        airmass = 1.0 / math.sin(math.radians(max(high, 5.0)))
        note = f': {rng.choice(INCIDENTS)}' if rng.random() < 0.12 else ''
        seeing = f', FWHM {rng.uniform(1.8, 2.4) * airmass ** 0.6:.1f}"'
    log(f'Frame {frame} of {frames} of {name} ({target.title}){note}, {band} {seconds:g} s, '
        f'altitude {high:.0f}°{seeing}')
    Night.clock += DITHER


def enqueue(name, band, seconds, frames):
    for frame in range(1, frames + 1):
        job = f'{name} {band} {seconds:g}s {frame}/{frames}'
        while job in Night.batch:
            job += "'"
        Night.batch[job] = None
        Night.jobs[job] = (name, band, seconds, frame, frames)


# --- views -----------------------------------------------------------------
@gui(height=None, listen=())
def details(input_value: str, clock=0.0):
    """The picked target and where it is in the sky at `clock`."""
    target = CATALOG.get(input_value)
    if target is None:
        draw_text('Pick a target in the catalog.', name='empty')
        return
    rh, rm = sky(target.ra)
    dd, dm = sky(target.dec)
    sign = '-' if target.dec < 0 else '+'
    peak = 90.0 - abs(SITE - target.dec)
    now = altitude(target, clock)
    seen = 'never rises here' if peak <= 0 else (
        f'transits {MIDNIGHT + timedelta(hours=transit(target)):%H:%M} at {peak:.0f}°')
    draw_text(f'{target.title}   {target.id}', name='title')
    draw_text(f'{target.kind} in {target.constellation}, magnitude {target.mag:.1f}, '
              f'RA {rh}h {rm:02d}m, Dec {sign}{dd}° {dm:02d}\'', name='where')
    draw_text(f'{stamp(clock)}: altitude {now:.0f}°, {seen}', name='when')


class Up:
    """The targets above LOW at one STEP of the clock, highest first, and their altitudes."""
    def __init__(self):
        self.step, self.ids, self.high = None, (), {}

    def at(self, clock):
        step = int(clock // STEP)
        if step != self.step:
            high = {name: altitude(target, step * STEP) for name, target in CATALOG.items()}
            self.step, self.high = step, high
            self.ids = tuple(sorted((name for name in high if high[name] > LOW), key=high.get, reverse=True))
        return self.ids


up = Up()


def placed(name):
    return f'{CATALOG[name].title}   {up.high[name]:.0f}°'


@gui
def targets(input_value: str, clock=0.0):
    """All targets, or those up now: a tab strip over the finder. Returns (changed, ID)."""
    _, Night.sky = draw_tabs(Night.sky, options=SKIES, name='sky', width=None)
    if Night.sky == 'Up now':
        return draw_finder(input_value, options=up.at(clock), label=placed, name='finder')
    return draw_finder(input_value, options=IDS, label=title, name='finder')


@gui
def plan(input_value: str, clock=0.0, cache=None):
    """The picked target, then the next exposures and a note for the log. Returns (True, target)
    when it queued frames or logged a note: Night changed and the window steps the camera."""
    details(input_value, clock=clock, name='details')
    queued, _ = draw_button('Queue', name='enqueue', width=None)
    imgui.same_line()
    _, Night.band = draw_dropdown(Night.band, choices=BANDS, name='band', width=90)
    imgui.same_line()
    _, seconds = draw_float(Night.seconds, name='seconds', width=90)
    Night.seconds = max(seconds, 1.0)
    imgui.same_line()
    _, frames = draw_stepper(Night.frames, name='frames')
    Night.frames = max(frames, 1)
    noted, _ = draw_button('Note', name='log note', width=None)
    imgui.same_line()
    _, Night.note = draw_str(Night.note, name='note')
    queued = queued and input_value in CATALOG
    if queued:
        enqueue(input_value, Night.band, Night.seconds, Night.frames)
    noted = noted and bool(Night.note.strip())
    if noted:
        log(Night.note.strip())
        Night.note = ''
        cache.wake(cache.current)       # draw the field again, empty
    return queued or noted, input_value


@gui(scroll=True)
def jobs(input_value: dict):
    return draw_queue(input_value, name='queue')


@gui
def queue(input_value: dict):
    """Clear finished, then the frames. Edits the batch in place."""
    cleared, _ = draw_button('Clear finished', name='clear', width=None)
    if cleared:
        for job in [job for job, done in input_value.items() if done is not None and done >= 1.0]:
            del input_value[job]
    cancelled, _ = jobs(input_value, name='jobs')
    return cleared or cancelled, input_value


@os_window
def observatory(split: list, stack: list, cache=None):
    if camera.thread is None:
        node = cache.current
        camera.start(lambda: cache.wake(node))
    if camera.step():
        cache.invalidate(Night.batch)
    with columns(('catalog', 'night'), sizes=split or None, padding=8) as panes:
        with panes.cell('catalog'):
            _, Night.target = targets(Night.target, clock=Night.clock, name="catalog")
        with panes.cell('night'):
            with rows(('plan', 'queue', 'log'), sizes=stack or None, padding=8) as frame:
                with frame.cell('plan'):
                    if plan(Night.target, clock=Night.clock, name='plan')[0]:
                        cache.invalidate(Night.batch)
                        cache.wake(cache.current)
                with frame.cell('queue'):
                    queue(Night.batch, name='queue')
                with frame.cell('log'):
                    draw_log(Night.log, name='log')
                stack[:] = frame.sizes()
        split[:] = panes.sizes()
