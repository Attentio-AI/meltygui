"""Trial F15, blend fields before shading: the pictures and numbers of its evaluation.

    run.sh tests/trial_texture_fields.py                 # every part but the film
    run.sh tests/trial_texture_fields.py pairs cost      # some of them
    run.sh tests/trial_texture_fields.py film            # sheets/sweep_three_panes.mp4, ten seconds

Run on an agent desktop (it opens a hidden GL window). Writes sheets/*.png and metrics/*.json
under `OUT` (F15_OUT, or the trial's results folder). Each part is a function named in `PARTS`.

The four ways a card is drawn, each from the same five coordinates:
- plain: the fill as written, no style.
- stock: what the current build can say, a baked `draw_texture` tile per material, weight as alpha (`STOCK`).
- pictures: the control, each material lit alone and the pictures mixed (`blend=1.0`: trial F14's way).
- fields: the candidate, the materials' fields mixed and lit once.
"""
import itertools
import json
import os
import sys
import time
from pathlib import Path

import numpy
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from field_stage import EDGE, FILL, HEIGHT, NEUTRAL, ROUND, WIDTH, Stage, encoded     # noqa: E402
from test_relative_style import pixels                                              # noqa: E402
from meltygui.view.common.texture_fields import BASIS, mixed                         # noqa: E402

OUT = Path(os.environ.get('F15_OUT', '/home/lukas/Desktop/melty-wave1-results/F15'))
SHORT = ('metal', 'glass', 'code', 'disk', 'memory')
# The closest tile of the current build for each material: (kind, arguments, tint), alpha scaled by the weight.
STOCK = (('lines', dict(scale=3.0, size=1.0, color=(0.80, 0.82, 0.86, 0.55)), (0.40, 0.41, 0.44, 1.0)),
         ('noise', dict(scale=48.0, color=(1.0, 1.0, 1.0, 0.08)), (0.30, 0.66, 0.86, 0.45)),
         ('lines', dict(scale=9.0, size=3.0, color=(0.50, 0.72, 0.95, 0.85)), (0.02, 0.023, 0.03, 1.0)),
         ('rings', dict(scale=24.0, size=1.5, color=(0.80, 0.50, 0.18, 0.8)), (0.30, 0.29, 0.35, 1.0)),
         ('grid', dict(scale=5.0, size=1.0, color=(0.025, 0.06, 0.055, 1.0)), (0.06, 0.19, 0.15, 1.0)))


def one(at):
    return tuple(1.0 if i == at else 0.0 for i in range(5))


def between(a, b, t):
    return tuple((1.0 - t) * x + t * y for x, y in zip(a, b))


def named(weights):
    return ' + '.join(f'{w:.2g} {SHORT[i]}' for i, w in enumerate(weights) if w) or 'zero'


PAIRS = [(a, b) for a, b in itertools.combinations(range(5), 2)]
MIDS = [between(one(a), one(b), 0.5) for a, b in PAIRS]
FIVE = (0.2,) * 5


class Stock:
    """The stock comparator: a real `@gui` view that lays `STOCK` tiles over the card, in the test host."""

    def __init__(self):
        from editor_host import Host
        from meltygui import gui, imgui
        from meltygui.rust import draw_texture
        self.weights, self.gradient = (0.0,) * 5, False

        @gui(listen=())
        def stock_card(input_value=None, width=0.0, height=0.0):
            draw_list = imgui.get_window_draw_list()
            if self.gradient:
                from field_stage import COOL, WARM
                draw_list.add_rect_filled_multicolor(0, 0, width, height, WARM, COOL, COOL, WARM)
            draw_list.add_rect_filled(EDGE, EDGE, width - EDGE, height - EDGE, FILL, ROUND)
            for at, (kind, arguments, tint) in enumerate(STOCK):
                weight = min(max(self.weights[at], 0.0), 1.0)
                if weight > 0.0:
                    color = arguments['color']
                    draw_texture(kind, name=f'tile {at}', left=EDGE, top=EDGE, width=width - 2 * EDGE, height=height - 2 * EDGE,
                                 **{**arguments, 'color': (*color[:3], color[3] * weight)}, tint=(*tint[:3], tint[3] * weight))
            return False, input_value
        self.view = stock_card
        self.host = Host(lambda: stock_card(name='stock', left=0, top=0, width=WIDTH, height=HEIGHT, tint=NEUTRAL))
        self.host.cache.melty_colors()                      # colours as an app's: the stage reads them so too

    def show(self, weights, gradient=False):
        self.weights, self.gradient = tuple(weights), gradient
        cache = self.host.cache
        node, = [n for n, (_, _, fn) in cache.records.items() if fn is self.view.__gui_definition__[0]]
        for _ in range(3):
            cache.graph.invalidate_node(node)
            self.host.frame()
        return pixels(cache, node, WIDTH, HEIGHT).copy()

    def close(self):
        self.host.close()


def face(size=12):
    for path in ('/usr/share/fonts/TTF/DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def sheet(name, rows, columns, title=''):
    """A labelled grid: `rows` is [(label, [picture, ...])], pictures sRGB bytes of one size; `columns` their heads."""
    height, width = rows[0][1][0].shape[:2]
    side, head, font = 150, 22 + (20 if title else 0), face()
    canvas = Image.new('RGB', (side + width * len(columns), head + height * len(rows)), (24, 24, 26))
    draw = ImageDraw.Draw(canvas)
    if title:
        draw.text((6, 3), title, fill=(235, 235, 235), font=font)
    for at, text in enumerate(columns):
        draw.text((side + at * width + 6, head - 18), text, fill=(200, 200, 205), font=font)
    for row, (label, pictures) in enumerate(rows):
        for line, text in enumerate(label.split('\n')):
            draw.text((6, head + row * height + 8 + 15 * line), text, fill=(200, 200, 205), font=font)
        for at, picture in enumerate(pictures):
            canvas.paste(Image.fromarray(picture), (side + at * width, head + row * height))
    path = OUT / 'sheets' / f'{name}.png'
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)
    return str(path)


def note(name, data):
    path = OUT / 'metrics' / f'{name}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1))
    print(f'{name}: {json.dumps(data)[:600]}', flush=True)


def card(image):
    """The card's own pixels of a default picture."""
    return image[EDGE:HEIGHT - EDGE, EDGE:WIDTH - EDGE]


def luma(image):
    """Perceptual lightness of linear pixels, 0 to 1: what an eye compares."""
    grey = numpy.clip(image[..., :3], 0.0, 4.0) @ numpy.array([0.2126, 0.7152, 0.0722], dtype='float32')
    return numpy.cbrt(grey)


def blurred(grid, radius):
    """A box blur, three times: near a Gaussian."""
    for _ in range(3):
        for axis in (0, 1):
            padded = numpy.concatenate((numpy.repeat(grid.take([0], axis), radius, axis), grid,
                                        numpy.repeat(grid.take([-1], axis), radius, axis)), axis)
            total = numpy.cumsum(padded, axis)
            total = numpy.concatenate((numpy.zeros_like(total.take([0], axis)), total), axis)
            grid = (total.take(range(2 * radius + 1, total.shape[axis]), axis)
                    - total.take(range(0, total.shape[axis] - 2 * radius - 1), axis)) / (2 * radius + 1)
    return grid


def detail(image):
    """What is left of a card's lightness without its slow gradients: the pattern, the cue an eye recognises."""
    light = luma(card(image))
    return light - blurred(light, 5)


def likeness(a, b):
    """How alike two patterns are, -1 to 1."""
    return float((a * b).sum() / max(numpy.sqrt((a * a).sum() * (b * b).sum()), 1e-9))


def rms(a, b=0.0):
    return float(numpy.sqrt(numpy.mean((numpy.asarray(a, dtype='float64') - b) ** 2)))


# --- The parts ------------------------------------------------------------------------------------

def strip(stage, stock):
    """The five endpoints, four ways, over the neutral backdrop and the gradient. Zero is the background."""
    data = {}
    for gradient in (False, True):
        ways = {'plain\n(no style)': [], 'stock\n(draw_texture tiles)': [], 'pictures\n(lit apart, mixed)': [],
                'fields\n(mixed, lit once)': []}
        worst = 0.0
        for at in range(5):
            plain = stage.show(None, gradient=gradient)
            apart = stage.show(mixed(one(at), blend=1.0), gradient=gradient)
            once = stage.show(mixed(one(at)), gradient=gradient)
            worst = max(worst, float(numpy.abs(apart - once).max()))
            for row, image in zip(ways.values(), (plain, stock.show(one(at), gradient), apart, once)):
                row.append(encoded(image))
        back = 'gradient' if gradient else 'neutral'
        data[f'{back}: endpoints, largest difference of fields from pictures'] = worst
        zero = stage.show(mixed((0.0,) * 5), gradient=gradient)
        data[f'{back}: all zero, largest difference from plain'] = float(numpy.abs(zero - stage.show(None, gradient=gradient)).max())
        data[f'{back} sheet'] = sheet(f'strip_{back}', list(ways.items()), BASIS, f'Five endpoints, seed 42, {back} backdrop')
    note('strip', data)


def pairs(stage, stock):
    """All ten pair midpoints and the five way mix. How much of each ingredient's pattern is left, and of the others'."""
    ends = [detail(stage.show(mixed(one(at)))) for at in range(5)]
    strong = [rms(end) for end in ends]
    rows = {'stock\n(tiles, alpha)': [], 'pictures\n(lit apart, mixed)': [], 'fields\n(mixed, lit once)': [],
            'fields, keep=1\n(relief kept)': []}
    data = {}
    for weights, parts in [*zip(MIDS, PAIRS), (FIVE, tuple(range(5)))]:
        apart = stage.show(mixed(weights, blend=1.0))
        once = stage.show(mixed(weights))
        kept = stage.show(mixed(weights, keep=1.0))
        for row, image in zip(rows.values(), (stock.show(weights), apart, once, kept)):
            row.append(encoded(image))
        entry = {'fields differ from pictures by (rms of lightness)': rms(luma(card(once)), luma(card(apart)))}
        for label, image in (('pictures', apart), ('fields', once), ('fields keep=1', kept)):
            alike = [likeness(detail(image), end) for end in ends]
            entry[label] = {'ingredients': {SHORT[at]: round(alike[at], 3) for at in parts},
                            'largest other': round(max([alike[at] for at in range(5) if at not in parts] or [0.0]), 3),
                            'pattern left, of the ingredients\' mean': round(
                                rms(detail(image)) / float(numpy.mean([strong[at] for at in parts])), 3)}
        data[named(weights)] = entry
    heads = [f'{SHORT[a]} + {SHORT[b]}' for a, b in PAIRS] + ['all five']
    half = 6
    data['sheets'] = [sheet('pairs_a', [(label, row[:half]) for label, row in rows.items()], heads[:half],
                            'Pair midpoints (0.5 + 0.5), neutral backdrop'),
                      sheet('pairs_b', [(label, row[half:]) for label, row in rows.items()], heads[half:],
                            'Pair midpoints (0.5 + 0.5) and the five way mix (0.2 each), neutral backdrop')]
    # The same two that the brief names, large, over the gradient: the midpoint judged as a material.
    large = []
    for label, values in (('pictures', dict(blend=1.0)), ('fields', {}), ('fields, keep=1', dict(keep=1.0))):
        large.append((label, [encoded(stage.show(mixed(weights, zoom=2.0, **values), 2 * WIDTH, 2 * HEIGHT, gradient=True,
                                                 card=(2 * EDGE, 2 * EDGE, 2 * (WIDTH - EDGE), 2 * (HEIGHT - EDGE)), radius=2 * ROUND))
                              for weights in (MIDS[0], MIDS[PAIRS.index((2, 4))], FIVE)]))
    data['sheets'].append(sheet('midpoints_large', large, ('metal + glass', 'code + memory', 'all five'),
                                'Midpoints at twice the size (zoom 2), gradient backdrop'))
    note('pairs', data)


PATHS = {'metal_to_glass': (one(0), one(1)), 'code_to_memory': (one(2), one(4)),
         'loop_metal_glass_disk': (one(0), one(1), one(3), one(0))}


def along(stops, t):
    """The point `t` (0 to 1) of the way through `stops`, straight from each to the next."""
    place = min(t, 1.0 - 1e-9) * (len(stops) - 1)
    return between(stops[int(place)], stops[int(place) + 1], place - int(place))


def sweeps(stage, stock):
    """The three named ways, in stills, and driven as a dial: by a rule, with no body run. Steps are
    even, and the way back must be the way there."""
    from meltygui.core.styling import effect as effects
    data = {}
    for name, stops in PATHS.items():
        count = 2 * (len(stops) - 1) + 1
        marks = [at / (count - 1) for at in range(count)] if len(stops) > 2 else [0.0, 0.25, 0.5, 0.75, 1.0]
        rows = [(label, [encoded(show(along(stops, t))) for t in marks]) for label, show in (
            ('stock\n(tiles, alpha)', stock.show),
            ('pictures\n(lit apart, mixed)', lambda w: stage.show(mixed(w, blend=1.0))),
            ('fields\n(mixed, lit once)', lambda w: stage.show(mixed(w))))]
        entry = {'sheet': sheet(f'sweep_{name}', rows, [f't = {t:.3g}' for t in marks], name.replace('_', ' '))}
        # The dial: one look whose coordinates are a rule. 100 steps there, 100 back.
        dial = [0.0]
        stage.show(mixed(lambda: along(stops, dial[0])))
        programs, runs, frames = len(effects.PROGRAMS), 0, []
        ticks = [at / 100 for at in range(101)]
        for t in ticks + ticks[-2::-1]:
            dial[0] = t
            runs += stage.frame()
            frames.append(stage.image())
        steps = [float(numpy.abs(a - b).max()) for a, b in zip(frames, frames[1:])]
        entry['bodies run in 200 dial steps'] = runs
        entry['programs before and after the sweep'] = [programs, len(effects.PROGRAMS)]
        entry['largest change of any pixel in one step of 0.01'] = round(max(steps), 4)
        entry['mean largest change in a step'] = round(float(numpy.mean(steps)), 4)
        # The step that changed most, cut in ten: a jump would stay as large, a steep slope shrinks with the step.
        worst = ticks[min(int(numpy.argmax(steps)), 99)] if int(numpy.argmax(steps)) < 100 else ticks[199 - int(numpy.argmax(steps))]
        fine = []
        for part in range(11):
            dial[0] = worst + part / 1000
            stage.frame()
            fine.append(stage.image())
        entry['that step cut in ten: largest change in a step of 0.001'] = round(max(
            float(numpy.abs(a - b).max()) for a, b in zip(fine, fine[1:])), 4)
        entry['way back differs from way there by at most'] = max(
            float(numpy.abs(frames[at] - frames[200 - at]).max()) for at in range(100))
        # A named stop reached from below, from above and fresh must be one picture.
        fresh = stage.show(mixed(along(stops, 0.5)))
        entry['t = 0.5 from below, from above, fresh: largest difference'] = float(max(
            numpy.abs(frames[50] - fresh).max(), numpy.abs(frames[150] - fresh).max()))
        # Reversal before the end: up to 0.7, back to 0.5.
        stage.show(mixed(lambda: along(stops, dial[0])))
        for t in [at / 100 for at in range(71)] + [at / 100 for at in range(69, 49, -1)]:
            dial[0] = t
            stage.frame()
        entry['reversed at 0.7, back at 0.5: difference from fresh'] = float(numpy.abs(stage.image() - fresh).max())
        data[name] = entry
    # A coordinate that is almost nothing must do almost nothing: no direction flips in.
    base = stage.show(mixed(one(0)))
    data['metal with a trace of disk: largest pixel change'] = {
        str(trace): float(numpy.abs(stage.show(mixed((1.0, 0.0, 0.0, trace, 0.0))) - base).max()) for trace in (1e-4, 1e-3, 1e-2)}
    grain = [stage.show(mixed(weights, show=4.0))[EDGE:-EDGE, EDGE:-EDGE] for weights in (one(0), one(3), MIDS[PAIRS.index((0, 3))])]
    data['grain strength, mean over the card'] = {label: round(float(numpy.hypot(g[..., 0], g[..., 1]).mean()), 3)
                                                  for label, g in zip(('metal', 'disk', 'metal + disk'), grain)}
    data['metal + disk: share of the card with under 0.1 grain left'] = round(float(
        (numpy.hypot(grain[2][..., 0], grain[2][..., 1]) < 0.1).mean()), 3)
    note('sweeps', data)


def motion(stage, stock):
    """The same card moved, resized, and beside a neighbour in one joined field."""
    data, weights = {}, (0.3, 0.2, 0.2, 0.15, 0.15)
    wide, high = 320, 220
    home = (10, 10, 210, 122)
    first = stage.show(mixed(weights), wide, high, card=home)[10:122, 10:210]
    for dx, dy in ((37, 11), (0.5, 0.5)):
        moved = stage.show(mixed(weights), wide, high, card=(10 + dx, 10 + dy, 210 + dx, 122 + dy))
        whole = moved[10 + int(dy):122 + int(dy), 10 + int(dx):210 + int(dx)]
        data[f'moved by ({dx}, {dy}): pixel change inside the card (largest, mean)'] = [
            float(numpy.abs(whole - first)[2:-2, 2:-2].max()), round(float(numpy.abs(whole - first)[2:-2, 2:-2].mean()), 5)]
    grown = stage.show(mixed(weights), wide, high, card=(10, 10, 290, 200))[10:122, 10:210]
    data['resized from the bottom right: largest change, away from the old edge'] = float(numpy.abs(grown - first)[:-10, :-10].max())
    data['resized: largest change in the old edge band (the glass bevel moved, as it should)'] = float(
        numpy.abs(grown - first)[-8:, :].max())
    solid = (0.4, 0.0, 0.2, 0.2, 0.2)                           # no glass: its bevel belongs to each shape
    def split(joined):
        def paint(draw_list):
            from meltygui.core.styling.relative_style import style
            with style(effect=mixed(solid, joined=joined)):
                draw_list.add_rect_filled(10, 10, 160, 210, FILL)
                draw_list.add_rect_filled(160, 10, 310, 210, FILL)
        return stage.draw(paint, wide, high)
    whole = stage.show(mixed(solid, joined=1.0), wide, high, card=(10, 10, 310, 210), radius=0.0)
    apart, joined = split(0.0), split(1.0)
    data['two neighbours, joined field: largest difference from one card over both'] = float(numpy.abs(joined - whole)[12:208, 12:308].max())
    data['two neighbours, own fields: the right one differs from one card over both by (lightness, mean)'] = round(float(
        numpy.abs(luma(apart[12:208, 162:308]) - luma(whole[12:208, 162:308])).mean()), 4)
    data['sheet'] = sheet('neighbours', [('own fields\n(attached to each card)', [encoded(apart)]),
                                         ('joined field\n(joined=1)', [encoded(joined)]),
                                         ('one card over both', [encoded(whole)])], ['metal 0.4, code, disk, memory 0.2'],
                          'Two cards side by side: coordinates of each card, or one field in the pass')
    note('motion', data)


def scales(stage, stock):
    """The same card at one and two times the density, against a reference drawn four times as large."""
    def at(weights, zoom, **values):
        size = (int(WIDTH * zoom), int(HEIGHT * zoom))
        return stage.show(mixed(weights, zoom=float(zoom), **values), *size, radius=ROUND * zoom,
                          card=(EDGE * zoom, EDGE * zoom, (WIDTH - EDGE) * zoom, (HEIGHT - EDGE) * zoom))

    def shrunk(image, by):
        rows, columns = image.shape[0] // by, image.shape[1] // by
        return image[:rows * by, :columns * by].reshape(rows, by, columns, by, -1).mean((1, 3))
    data, rows = {}, {'1x': [], '2x (shown at half)': [], 'reference (4x, at a quarter)': []}
    cases = [*[one(i) for i in range(5)], MIDS[0], MIDS[PAIRS.index((2, 4))], FIVE]
    for weights in cases:
        unit, double, fine = at(weights, 1), at(weights, 2), at(weights, 4)
        truth, half = shrunk(fine, 4), shrunk(fine, 2)
        data[named(weights)] = {'1x against the reference (rms of lightness)': round(rms(luma(card(unit)), luma(card(truth))), 4),
                                '2x against the reference': round(rms(luma(double), luma(half)), 4)}
        for row, image in zip(rows.values(), (unit, shrunk(double, 2), truth)):
            row.append(encoded(image))
    data['sheet'] = sheet('scales', list(rows.items()), [named(w) if len(named(w)) < 22 else 'all five' for w in cases],
                          'Aliasing: one and two times the density against a 4x reference')
    note('scales', data)


def cost(stage, stock):
    """What a frame costs with one and with five coordinates active, on a card of 1240 by 680.
    `redraw` runs the body in every frame; `dial` moves a coordinate by a rule and runs none."""
    from statistics import median, quantiles
    from OpenGL import GL as gl
    from meltygui.core.styling import effect as effects
    wide, high, frames, warm = 1280, 720, 240, 20
    live = [0.0]
    looks = {'plain': None, 'fields, 1 active': mixed(one(0)), 'fields, 2 active': mixed(MIDS[0]),
             'fields, 5 active': mixed(FIVE), 'pictures, 5 active': mixed(FIVE, blend=1.0),
             'fields, 5 active, dial': mixed(lambda: (0.2 + live[0], 0.2 - live[0], 0.2, 0.2, 0.2))}
    renderer = gl.glGetString(gl.GL_RENDERER)
    data = {'renderer': renderer.decode() if isinstance(renderer, bytes) else str(renderer), 'card': [wide - 2 * EDGE, high - 2 * EDGE],
            'frames': frames, 'load': os.getloadavg(), 'note': 'measured while other trial slots were building and rendering on this machine'}
    stages = {name: Stage() for name in looks}
    try:
        for name, look in looks.items():
            stages[name].show(look, wide, high)
        programs = len(effects.PROGRAMS)
        times = {name: ([], []) for name in looks}
        runs = {name: 0 for name in looks}
        for frame in range(warm + frames):
            live[0] = 0.05 * (frame % 2)
            for name, one_stage in stages.items():
                if not name.endswith('dial'):
                    one_stage.cache.invalidate_id(one_stage.nodes[wide, high])
                gl.glFinish()
                start = time.perf_counter_ns()
                ran = one_stage.frame(wide, high)
                sent = time.perf_counter_ns()
                gl.glFinish()
                done = time.perf_counter_ns()
                if frame >= warm:
                    runs[name] += ran
                    times[name][0].append((sent - start) / 1e6)
                    times[name][1].append((done - start) / 1e6)
        for name, (cpu, whole) in times.items():
            data[name] = {'cpu median ms': round(median(cpu), 3), 'finished median ms': round(median(whole), 3),
                          'finished p95 ms': round(quantiles(whole, n=20)[18], 3), 'bodies run': runs[name]}
        data['programs before and after'] = [programs, len(effects.PROGRAMS)]
    finally:
        for one_stage in stages.values():
            one_stage.close()
    note('cost', data)


def idle(stage, stock):
    """With nothing moving, no body runs and no frame is asked for, also under a look that is a rule."""
    data = {}
    for label, look in (('fixed coordinates', mixed(FIVE)), ('coordinates by a rule', mixed(lambda: FIVE))):
        stage.show(look)
        ran = [stage.frame() for _ in range(5)]
        data[label] = {'bodies run in 5 idle frames': sum(ran), 'frames asked for in the last': stage.asked}
    note('idle', data)


def legible(stage, stock):
    """Could text be read on it? The share of a card where the app's two text colours fall under the
    usual contrast of 4.5 to 1 (and 3 to 1) against the pixel under them."""
    inks = {'text (0.96)': 0.96, 'dim text (0.82)': 0.82}

    def light(value):
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    def under(image, ink):
        ground = numpy.clip(card(image)[..., :3], 0.0, 1.0) @ numpy.array([0.2126, 0.7152, 0.0722], dtype='float32')
        ratio = (numpy.maximum(light(ink), ground) + 0.05) / (numpy.minimum(light(ink), ground) + 0.05)
        return [round(float((ratio < 4.5).mean()), 3), round(float((ratio < 3.0).mean()), 3)]
    data = {'columns': 'share of the card under 4.5 to 1, under 3 to 1'}
    cases = [('plain', None), *[(BASIS[at], mixed(one(at))) for at in range(5)],
             ('metal + glass, fields', mixed(MIDS[0])), ('metal + glass, pictures', mixed(MIDS[0], blend=1.0)),
             ('code + memory, fields', mixed(MIDS[PAIRS.index((2, 4))])), ('all five, fields', mixed(FIVE)),
             ('all five, pictures', mixed(FIVE, blend=1.0)), ('0.4 SOURCE_CODE, fields', mixed((0.0, 0.0, 0.4, 0.0, 0.0)))]
    for label, look in cases:
        image = stage.show(look)
        data[label] = {name: under(image, ink) for name, ink in inks.items()}
    note('legible', data)


def film(stage, stock):
    """Ten seconds of one dial over three panes (stock, pictures, fields), drawn off screen at 30
    frames a second: metal to glass and back, code to memory and back, metal out to all five and back."""
    import subprocess
    legs = ((one(0), one(1)), (one(2), one(4)), (one(0), FIVE))
    wide, high, head, font = 2 * WIDTH, 2 * HEIGHT, 30, face(15)
    big = dict(width=wide, height=high, card=(2 * EDGE, 2 * EDGE, wide - 2 * EDGE, high - 2 * EDGE), radius=2 * ROUND)
    path = OUT / 'sheets' / 'sweep_three_panes.mp4'
    encoder = subprocess.Popen(['/usr/bin/ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                                '-s', f'{3 * wide}x{high + head}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                                '-crf', '16', str(path)], stdin=subprocess.PIPE, close_fds=False)
    for frame in range(300):
        leg, part = divmod(frame, 100)
        t = 1.0 - abs(part / 50.0 - 1.0)                    # there in 50 frames, back in 50
        weights = between(*legs[leg], t * t * (3.0 - 2.0 * t))
        small = numpy.repeat(numpy.repeat(encoded(stock.show(weights)), 2, 0), 2, 1)      # the stock pane is drawn at 1x
        panes = [small, encoded(stage.show(mixed(weights, zoom=2.0, blend=1.0), **big)), encoded(stage.show(mixed(weights, zoom=2.0), **big))]
        canvas = Image.new('RGB', (3 * wide, high + head), (24, 24, 26))
        canvas.paste(Image.fromarray(numpy.concatenate(panes, 1)), (0, head))
        draw = ImageDraw.Draw(canvas)
        for at, label in enumerate(('stock (draw_texture tiles)', 'pictures (lit apart, mixed)', 'fields (mixed, lit once)')):
            draw.text((at * wide + 10, 6), label, fill=(225, 225, 228), font=font)
        draw.text((wide + 230, 6), named(tuple(round(w, 2) for w in weights)), fill=(160, 200, 255), font=font)
        encoder.stdin.write(canvas.tobytes())
    encoder.stdin.close()
    note('film', {'file': str(path), 'frames': 300, 'ffmpeg exit': encoder.wait()})


PARTS = {'film': film, 'legible': legible, 'strip': strip, 'pairs': pairs, 'sweeps': sweeps, 'motion': motion, 'scales': scales, 'idle': idle, 'cost': cost}


def main():
    chosen = sys.argv[1:] or [name for name in PARTS if name != 'film']
    stage, stock = Stage(), Stock()
    try:
        for name in chosen:
            started = time.perf_counter()
            PARTS[name](stage, stock)
            print(f'{name} took {time.perf_counter() - started:.1f} s', flush=True)
    finally:
        stock.close()
        stage.close()


if __name__ == '__main__':
    main()
