"""Plan an observing night: pick targets from a busy catalog, run simulated exposures, search the log.

    .venv/bin/python examples/observatory.py

A sample night at a sample site, with no hardware and no account. The first launch opens at 21:30
with three jobs already run, so the log has something to find: type `cloud`, `flip` or `M 42`
into its search. Pick a target on the left, read its altitude across the night in the middle, add
exposures and press Run on the right. The sky clock runs SPEED times faster than the wall clock.

Levers: SITE, NIGHT, LIMIT and SPEEDS for the sky, NAMED for the catalog (the field stars are
made up, `field`), `frame` for what a finished exposure logs, `Sky` colours and HEIGHT for the
curve. State is kept in Night.pkl beside this file; Reset brings the sample back.
"""
import math
import random
import threading
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_int, draw_log, draw_queue, draw_text

SITE = 'Juniper Ridge (sample)', 34.2, -118.2       # name, latitude, longitude in degrees
NIGHT = datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc)   # dusk, 18:00 local at UTC-8
LOCAL = -8                                          # hours from UTC for the clock shown
HOURS = 12.0                                        # dusk to dawn
LIMIT = 30.0                                        # degrees: a job holds below this
FILTERS = ('L', 'R', 'G', 'B', 'Ha', 'OIII', 'SII')
SPEEDS = {'1x': 1.0, '60x': 60.0, '300x': 300.0, '1200x': 1200.0}   # sky seconds per wall second
TICK = 0.1                                          # wall seconds between steps while running
FLIP = 240.0                                        # seconds a meridian flip costs
HEIGHT = 170.0                                      # the altitude curve
PAGE = 10                                           # log entries a page, so the newest fit in sight

# designation: (name, kind, RA hours, Dec degrees, magnitude). J2000, rounded.
NAMED = {
    'M 1': ('Crab Nebula', 'supernova remnant', 5.575, 22.01, 8.4),
    'M 13': ('Hercules Cluster', 'globular cluster', 16.695, 36.46, 5.8),
    'M 27': ('Dumbbell Nebula', 'planetary nebula', 19.993, 22.72, 7.5),
    'M 31': ('Andromeda Galaxy', 'galaxy', 0.712, 41.27, 3.4),
    'M 32': ('Andromeda satellite', 'galaxy', 0.711, 40.87, 8.1),
    'M 110': ('Andromeda satellite', 'galaxy', 0.673, 41.69, 8.5),
    'M 33': ('Triangulum Galaxy', 'galaxy', 1.564, 30.66, 5.7),
    'M 35': ('Shoe-Buckle Cluster', 'open cluster', 6.149, 24.33, 5.3),
    'M 37': ('Salt and Pepper Cluster', 'open cluster', 6.274, 32.55, 6.2),
    'M 42': ('Orion Nebula', 'emission nebula', 5.588, -5.39, 4.0),
    'M 43': ("De Mairan's Nebula", 'emission nebula', 5.593, -5.27, 9.0),
    'M 44': ('Beehive Cluster', 'open cluster', 8.67, 19.67, 3.7),
    'M 45': ('Pleiades', 'open cluster', 3.79, 24.12, 1.6),
    'M 51': ('Whirlpool Galaxy', 'galaxy', 13.498, 47.2, 8.4),
    'M 57': ('Ring Nebula', 'planetary nebula', 18.893, 33.03, 8.8),
    'M 65': ('Leo Triplet', 'galaxy', 11.316, 13.09, 10.3),
    'M 66': ('Leo Triplet', 'galaxy', 11.338, 12.99, 8.9),
    'NGC 3628': ('Leo Triplet', 'galaxy', 11.338, 13.59, 9.5),
    'M 74': ('Phantom Galaxy', 'galaxy', 1.611, 15.78, 9.4),
    'M 76': ('Little Dumbbell', 'planetary nebula', 1.705, 51.58, 10.1),
    'M 78': ('Casper the Friendly Ghost', 'reflection nebula', 5.779, 0.08, 8.3),
    'M 81': ("Bode's Galaxy", 'galaxy', 9.926, 69.07, 6.9),
    'M 82': ('Cigar Galaxy', 'galaxy', 9.931, 69.68, 8.4),
    'M 97': ('Owl Nebula', 'planetary nebula', 11.246, 55.02, 9.9),
    'M 101': ('Pinwheel Galaxy', 'galaxy', 14.054, 54.35, 7.9),
    'M 104': ('Sombrero Galaxy', 'galaxy', 12.666, -11.62, 8.0),
    'NGC 253': ('Sculptor Galaxy', 'galaxy', 0.793, -25.29, 7.1),
    'NGC 281': ('Pacman Nebula', 'emission nebula', 0.88, 56.6, 7.4),
    'NGC 457': ('Owl Cluster', 'open cluster', 1.32, 58.29, 6.4),
    'NGC 869': ('Double Cluster', 'open cluster', 2.32, 57.13, 5.3),
    'NGC 884': ('Double Cluster', 'open cluster', 2.373, 57.15, 6.1),
    'NGC 891': ('Silver Sliver Galaxy', 'galaxy', 2.375, 42.35, 10.0),
    'NGC 1499': ('California Nebula', 'emission nebula', 4.05, 36.42, 6.0),
    'NGC 2024': ('Flame Nebula', 'emission nebula', 5.698, -1.85, 10.0),
    'NGC 2237': ('Rosette Nebula', 'emission nebula', 6.53, 5.0, 9.0),
    'NGC 2244': ('Rosette Cluster', 'open cluster', 6.54, 4.95, 4.8),
    'NGC 2264': ('Christmas Tree Cluster', 'open cluster', 6.68, 9.9, 3.9),
    'NGC 2392': ('Eskimo Nebula', 'planetary nebula', 7.486, 20.91, 9.1),
    'NGC 6334': ("Cat's Paw Nebula", 'emission nebula', 17.34, -35.95, 10.0),
    'NGC 6543': ("Cat's Eye Nebula", 'planetary nebula', 17.976, 66.63, 8.1),
    'NGC 6960': ('Veil Nebula, western', 'supernova remnant', 20.76, 30.71, 7.0),
    'NGC 6979': ("Veil Nebula, Pickering's Triangle", 'supernova remnant', 20.85, 32.0, 7.0),
    'NGC 6992': ('Veil Nebula, eastern', 'supernova remnant', 20.94, 31.72, 7.0),
    'NGC 7000': ('North America Nebula', 'emission nebula', 20.98, 44.33, 4.0),
    'NGC 7293': ('Helix Nebula', 'planetary nebula', 22.494, -20.84, 7.6),
    'NGC 7635': ('Bubble Nebula', 'emission nebula', 23.34, 61.2, 10.0),
    'IC 434': ('Horsehead Nebula', 'dark nebula', 5.68, -2.46, 7.3),
    'IC 1805': ('Heart Nebula', 'emission nebula', 2.55, 61.45, 6.5),
    'IC 1848': ('Soul Nebula', 'emission nebula', 2.85, 60.43, 6.5),
    'IC 2118': ('Witch Head Nebula', 'reflection nebula', 5.08, -7.2, 13.0),
    'IC 5070': ('Pelican Nebula', 'emission nebula', 20.84, 44.35, 8.0),
    'Sh2-155': ('Cave Nebula', 'emission nebula', 22.95, 62.6, 7.7),
}


def field(count=4000, seed=7):
    """Made-up field stars in catalog-style designations, scattered over the sky: the crowd that
    makes picking by name hard."""
    dice = random.Random(seed)
    stars = {}
    while len(stars) < count:
        ra, dec = dice.uniform(0., 24.), math.degrees(math.asin(dice.uniform(-1., 1.)))
        if dice.random() < .5:
            key, mag = f'HD {dice.randint(1000, 225300)}', dice.uniform(6., 9.5)
        else:
            key, mag = f'TYC {dice.randint(1, 9537)}-{dice.randint(1, 2000)}-1', dice.uniform(9., 12.)
        stars[key] = ('', 'star, sample', ra, dec, round(mag, 1))
    return stars


CATALOG = {**NAMED, **field()}


ROWS = {key: f'{key}   {name}' if name else key for key, (name, *_) in CATALOG.items()}


# --- the sky -----------------------------------------------------------------
def altitude(key, hours):
    """Degrees above the horizon of `key` at `hours` after dusk, at SITE."""
    _, _, ra, dec, _ = CATALOG[key]
    _, lat, lon = SITE
    days = (NIGHT - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400. + hours / 24.
    sidereal = (280.46061837 + 360.98564736629 * days + lon) % 360.
    hour_angle = math.radians(sidereal - ra * 15.)
    lat, dec = math.radians(lat), math.radians(dec)
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour_angle)))


def hour_angle(key, hours):
    """Hours from the meridian, -12 to 12: negative rising, positive setting."""
    days = (NIGHT - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400. + hours / 24.
    sidereal = (280.46061837 + 360.98564736629 * days + SITE[2]) % 360.
    return ((sidereal / 15. - CATALOG[key][2]) + 12.) % 24. - 12.


def clock(hours, seconds=False):
    shown = NIGHT + timedelta(hours=hours + LOCAL)
    return shown.strftime('%H:%M:%S' if seconds else '%H:%M')


def airmass(alt):
    return 1. / math.sin(math.radians(alt)) if alt > 1. else math.inf


# --- the simulation: every step runs on the render thread ---------------------
def log(night, text):
    night.events += (f'{clock(night.hours, True)}  {text}',)


def plan(night, key, filter, seconds, count):
    """Add a job to the end of the queue. Returns its name."""
    base = f'{key} {filter} {count} x {seconds} s'
    name, more = base, 2
    while name in night.jobs:
        name, more = f'{base} ({more})', more + 1
    night.jobs[name] = {'target': key, 'filter': filter, 'seconds': seconds, 'count': count,
                        'frames': 0, 'shot': 0, 'into': 0., 'wait': 0., 'side': None, 'held': False, 'spans': []}
    night.queue[name] = 0.
    log(night, f'Planned {name}, {ROWS[key]}')
    return name


def frame(night, name, job):
    """What a finished exposure did: kept or rejected, with the conditions that decided it."""
    key, alt = job['target'], altitude(job['target'], night.hours)
    dice = random.Random(f'{name}/{job["shot"]}/{night.hours:.4f}')
    seeing = dice.gauss(2.3, .4) * airmass(alt) ** .6
    job['shot'] += 1
    shot = f'{key} {job["filter"]} {job["seconds"]} s, frame {job["shot"]}'
    if dice.random() < .05:
        log(night, f'Cloud passed over {key}: {shot} rejected, transparency {dice.randint(25, 60)}%')
    elif dice.random() < .03:
        log(night, f'Guiding lost for {dice.randint(5, 40)} s on {key}: {shot} rejected, trailed stars')
    elif seeing > 3.8:
        log(night, f'Seeing too soft on {key}: {shot} rejected, FWHM {seeing:.1f} arcsec')
    else:
        job['frames'] += 1
        dew = '  dew heater raised to 60%' if dice.random() < .03 else ''
        log(night, f'Saved {shot}, {job["frames"]} of {job["count"]} kept, FWHM {seeing:.1f} arcsec, '
                   f'altitude {alt:.0f} deg, airmass {airmass(alt):.2f}{dew}')
    night.queue[name] = job['frames'] / job['count']


def advance(night, seconds):
    """Run the sky `seconds` forward: expose the first job whose target is above LIMIT, hold the rest."""
    while seconds > 0. and night.running:
        if night.hours >= HOURS:
            night.running = False
            log(night, 'Dawn: roof closed, night over')
            return
        open_jobs = [(name, job) for name, job in night.jobs.items() if job['frames'] < job['count'] and name in night.queue]
        if not open_jobs:
            night.running = False
            log(night, 'Queue finished: nothing left to expose')
            return
        active = None
        for name, job in open_jobs:
            alt = altitude(job['target'], night.hours)
            if alt < LIMIT and not job['held']:
                job['held'] = True
                log(night, f'Holding {name}: {job["target"]} at {alt:.1f} deg, under the {LIMIT:.0f} deg limit')
            elif alt >= LIMIT:
                if job['held']:
                    job['held'] = False
                    log(night, f'Resuming {name}: {job["target"]} up to {alt:.1f} deg')
                active = active or (name, job)
        if active is None:
            if not night.waiting:
                night.waiting = True
                log(night, f'Waiting: no queued target above {LIMIT:.0f} deg')
            step = min(seconds, 60.)                    # waiting for a target to rise
        else:
            night.waiting = False
            name, job = active
            side = hour_angle(job['target'], night.hours) >= 0.
            if job['side'] is not None and side != job['side']:
                lost = f', frame {job["shot"] + 1} restarted' if job['into'] else ''
                log(night, f'Meridian flip on {job["target"]}{lost}, {FLIP / 60:.0f} min to settle')
                job['into'], job['wait'] = 0., FLIP
            job['side'] = side
            if job['wait'] > 0.:
                step = min(seconds, job['wait'])
                job['wait'] -= step
            else:
                if job['into'] == 0.:
                    job['spans'].append([night.hours, night.hours])
                step = min(seconds, 60., job['seconds'] - job['into'])
                job['into'] += step
                job['spans'][-1][1] = night.hours + step / 3600.
        night.hours += step / 3600.
        seconds -= step
        if active is not None and active[1]['into'] >= active[1]['seconds']:
            active[1]['into'] = 0.
            frame(night, *active)


def sample():
    """The sample night: dusk at SITE, three jobs planned and run until 21:30."""
    night = SimpleNamespace(hours=0., running=True, waiting=False, jobs={}, queue={}, events=())
    log(night, f'Dusk at {SITE[0]}, {SITE[1]:.1f} N {-SITE[2]:.1f} W, roof open')
    plan(night, 'M 31', 'L', 180, 20)
    plan(night, 'NGC 7000', 'Ha', 300, 8)
    plan(night, 'M 42', 'OIII', 300, 12)
    advance(night, 3.5 * 3600.)
    night.running = False
    log(night, 'Paused by the observer')
    return night


START = sample()


@save
class Night:
    """The app's state, kept in Night.pkl: the sky clock in hours after dusk, the jobs and the log."""
    target = 'M 42'
    filter = 'Ha'
    seconds = 300
    count = 10
    speed = '300x'
    hours = START.hours
    running = False
    waiting = False
    jobs = START.jobs           # {job name: its plan and progress}
    queue = START.queue         # {job name: share kept}, what draw_queue shows and cancels from
    events = START.events       # log lines, oldest first


def reset():
    fresh = sample()
    Night.hours, Night.running, Night.waiting, Night.events = fresh.hours, False, False, fresh.events
    Night.jobs.clear(); Night.jobs.update(fresh.jobs)
    Night.queue.clear(); Night.queue.update(fresh.queue)


# --- the views -----------------------------------------------------------------
class Sky:
    back = (.05, .07, .10, 1.)
    grid = (1., 1., 1., .08)
    low = (.55, .18, .12, .25)              # under LIMIT
    curve = (.55, .80, 1.0, 1.)
    shot = (.25, .62, .55, .55)             # spans exposed
    now = (1.6, 1.25, .55, 1.)              # above white on an HDR display
    text = (.70, .74, .80, 1.)


def chart(key, hours, spans, width, height):
    """Draw the altitude of `key` from dusk to dawn, the LIMIT, the spans exposed and the time now.
    Returns the y of the horizon."""
    ink = imgui.get_window_draw_list()
    pitch = imgui.get_text_line_height()
    left, bottom = 0., height - pitch - 4.
    x = lambda h: left + h / HOURS * (width - left)
    y = lambda alt: bottom - max(alt, 0.) / 90. * bottom
    ink.add_rect_filled(0., 0., width, height, Sky.back, 4.)
    ink.add_rect_filled(0., y(LIMIT), width, bottom, Sky.low)
    for alt in (30, 60):
        ink.add_line(0., y(alt), width, y(alt), Sky.grid)
        ink.add_text(4., y(alt) - pitch, Sky.text, f'{alt} deg')
    for h in range(0, int(HOURS) + 1, 2):
        ink.add_line(x(h), 0., x(h), bottom, Sky.grid)
        if x(h) + imgui.calc_text_size(clock(h)).x + 2. < width:     # the last one only where it fits
            ink.add_text(x(h) + 2., bottom + 2., Sky.text, clock(h))
    for start, end in spans:
        ink.add_rect_filled(x(start), 0., max(x(end), x(start) + 1.), bottom, Sky.shot)
    points = [(x(h / 6.), y(altitude(key, h / 6.))) for h in range(int(HOURS * 6) + 1)]
    for a, b in zip(points, points[1:]):
        ink.add_line(*a, *b, Sky.curve, 2.)
    ink.add_line(x(hours), 0., x(hours), bottom, Sky.now, 2.)
    imgui.dummy(width, height)
    return bottom


@gui(listen=(), height=HEIGHT)
def sky(input_value: str, hours=0., spans=(), width=0., height=0.):
    """The night of the target `input_value`, read only."""
    chart(input_value, hours, spans, width, height)


def describe(key, hours):
    name, kind, ra, dec, mag = CATALOG[key]
    alt = altitude(key, hours)
    best = max(range(int(HOURS * 12) + 1), key=lambda step: altitude(key, step / 12.)) / 12.
    up = sum(altitude(key, step / 12.) >= LIMIT for step in range(int(HOURS * 12))) / 12.
    return '\n'.join([
        f'{key}   {name}' if name else key,
        f'{kind}, magnitude {mag}, RA {ra:.2f} h, Dec {dec:+.1f} deg',
        f'Now {clock(hours)}: altitude {alt:.0f} deg' + (f', airmass {airmass(alt):.2f}' if alt > 0 else ', below the horizon'),
        f'Highest at {clock(best)}, {altitude(key, best):.0f} deg. Above {LIMIT:.0f} deg for {up:.1f} h tonight.'])


@gui(scroll=True)
def target(input_value: str, hours=0., width=0., cache=None):
    """The picked target: what it is, its night, and the controls that add exposures of it."""
    if input_value not in CATALOG:
        draw_text('Pick a target on the left', height=None)
        return False, input_value
    draw_text(describe(input_value, hours), height=None, name='about')
    imgui.dummy(0., 6.)
    spans = tuple(tuple(span) for job in Night.jobs.values() if job['target'] == input_value for span in job['spans'])
    sky(input_value, hours=hours, spans=spans)
    imgui.dummy(0., 6.)
    _, Night.filter = draw_dropdown(Night.filter, choices=FILTERS, name='filter', width=80.)
    imgui.same_line()
    _, Night.count = draw_int(Night.count, name='count', width=60.)
    imgui.same_line()
    draw_text('x', width=None, height=None, name='times')
    imgui.same_line()
    _, Night.seconds = draw_int(Night.seconds, name='seconds', width=70.)
    imgui.same_line()
    draw_text('s', width=None, height=None, name='unit')
    imgui.same_line()
    added, _ = draw_button('Add to queue', name='add', width=None)
    if added:
        Night.count, Night.seconds = max(Night.count, 1), max(Night.seconds, 1)
        plan(Night, input_value, Night.filter, Night.seconds, Night.count)
        cache.invalidate(Night.queue)           # changed in place, outside the queue view
    return added, input_value


class Metronome:
    """Wakes the controls every TICK while the night runs, and marks the run it asks for as `due`.
    Idle, it waits on `go` and wakes nothing."""
    def __init__(self):
        self.go, self.started, self.due, self.last = threading.Event(), False, False, 0.

    def start(self, wake):
        def beat():
            while True:
                self.go.wait()
                time.sleep(TICK)
                self.due = True
                wake()
        threading.Thread(target=beat, daemon=True).start()
        self.started = True


@gui(height=None, no_save=('metronome',))
def controls(input_value: float, metronome: Metronome, cache=None):
    """Run, pause, the speed, Clear done and Reset, then the sky clock `input_value`. Steps the night
    by the wall time since the last tick, only in a run the metronome asked for, so a rerun for any
    other reason moves nothing. Returns (True, hours) when the night changed."""
    if not metronome.started:
        node = cache.current
        metronome.start(lambda: cache.wake(node))
    moved = False
    toggled, _ = draw_button('Pause' if Night.running else 'Run', name='run', width=None)
    if toggled:
        Night.running = not Night.running
        log(Night, 'Resumed by the observer' if Night.running else 'Paused by the observer')
        metronome.last, moved = time.monotonic(), True
    imgui.same_line()
    _, Night.speed = draw_dropdown(Night.speed, choices=tuple(SPEEDS), name='speed', width=80.)
    imgui.same_line()
    if draw_button('Clear done', name='clear', width=None)[0]:
        for name in [name for name, share in Night.queue.items() if share >= 1.]:
            del Night.queue[name]
        moved = True
    imgui.same_line()
    if draw_button('Reset', name='reset', width=None)[0]:
        reset()
        moved = True
    imgui.same_line()
    draw_text(clock(Night.hours, True), width=None, height=None, name='clock')
    if metronome.due:
        metronome.due = False
        if Night.running and not toggled:
            now = time.monotonic()
            advance(Night, (now - metronome.last) * SPEEDS.get(Night.speed, 60.))
            metronome.last, moved = now, True
    metronome.go.set() if Night.running else metronome.go.clear()
    return moved, Night.hours


@gui(scroll=True)
def jobs(input_value: dict):
    """The queue, scrolling when it outgrows its cell. Returns (True, queue) after a Cancel."""
    return draw_queue(input_value)


@gui
def exposures(cache=None):
    """The controls over the queue. Takes no value, so stepping the queue in place reruns `jobs` and
    not this. Returns (True, None) when the night changed, so the log and the curve follow."""
    moved, _ = controls(Night.hours)
    if moved:
        cache.invalidate(Night.queue)           # changed in place by the step
    imgui.dummy(0., 4.)
    if jobs(Night.queue)[0]:                    # a Cancel: log what it took out before it finished
        for name, job in Night.jobs.items():
            if name not in Night.queue and job['frames'] < job['count'] and not job.get('cancelled'):
                job['cancelled'] = True
                log(Night, f'Cancelled {name} with {job["frames"]} of {job["count"]} kept')
        moved = True
    return moved, None


@os_window(min_width=900, min_height=520)
def observatory(split: list, side: list):
    with columns(('targets', 'target', 'night'), sizes=split or None, mins=(240, 320, 400)) as panes:
        with panes.cell('targets'):
            _, Night.target = draw_finder(Night.target, options=ROWS)
        with panes.cell('target'):
            target(Night.target, hours=Night.hours)
        with panes.cell('night'):
            with rows(('run', 'log'), sizes=side or None, mins=(120, 160)) as stack:
                with stack.cell('run'):
                    exposures()
                with stack.cell('log'):
                    draw_log(Night.events, page_size=PAGE)
                side[:] = stack.sizes()
        split[:] = panes.sizes()
