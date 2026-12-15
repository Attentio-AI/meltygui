"""F2 fit trial: the checks of docs/GUI_STYLING_TRIALS.md "Fit" on one screen, stock styled against the candidate.

    cd ~/Desktop/meltygui-w1-f2
    HOME=$OUT/home PYOPENGL_PLATFORM=osmesa .venv/bin/python -B trials/f2/evaluate.py 169 $OUT/eval/169

Writes eval.json and pictures. Parts: `owners` (one stop at a time, which region moves), `sweep` (k 0.880 to 1.080
in 0.002 steps and back, one frame a step, with reversal and a fresh start), `room` (surplus and missing room per
box, from the binding's report), `hits` (what a press reaches, row by row). Times are wall clock on a shared
machine: labelled, not a benchmark.
Levers: REGIONS (what is looked at per screen), CANDIDATE, STEP.
"""
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import sweep as lab

CANDIDATE = 'anchor'
STEP = 0.002
# Regions of the screen at k=1 as (left, top, right, bottom): what an owner probe looks at.
REGIONS = {
    169: {'page title': (0, 0, 480, 24), 'scene buttons': (0, 28, 420, 58), 'card text': (14, 84, 320, 132),
          'power label': (44, 132, 320, 158), 'slider value': (100, 160, 250, 190), 'device table': (670, 110, 990, 470),
          'note': (672, 530, 990, 672), 'automation': (12, 500, 640, 660)},
    121: {'toolbar': (0, 0, 480, 26), 'row lines': (10, 44, 290, 98), 'tags': (10, 98, 290, 122),
          'reading title': (310, 36, 800, 76), 'reading tags': (310, 76, 800, 100), 'reading text': (310, 100, 800, 300)},
    123: {'whole': (0, 0, 940, 600)},
    134: {'whole': (0, 0, 1000, 700)},
}


def pixels(screen):
    return np.asarray(screen.picture(), dtype=np.int16)


def settle(screen, frames=3):
    for _ in range(frames):
        digest = screen.draw()
    return digest


def owners(screen, number):
    """Each stop alone moved by +2 and -2 points under the stock style: the share of each region's pixels that change."""
    screen.set('stock', 1.0)
    settle(screen)
    base, found = pixels(screen), {}
    for stop in range(lab.STOPS):
        for by in (2.0, -2.0):
            screen.set('stock', only=stop, by=by)
            settle(screen)
            now = pixels(screen)
            changed = np.abs(now - base).max(axis=2) > 24
            found[f'stop {stop} {by:+.0f}pt'] = {
                name: round(float(changed[t:b, l:r].mean()), 3) for name, (l, t, r, b) in REGIONS[number].items()}
    return found


def room(screen, ks, modes):
    """Per k and mode: what each held child and each label on its own fill lacks or has spare."""
    found = {}
    for mode in modes:
        for k in ks:
            screen.set(mode, k)
            screen.rows = []
            settle(screen, 4)
            screen.picture().save(screen.out / f'{mode}-{k:.3f}.png')
            children = [r for r in screen.rows if r['kind'] == 'child']
            texts = [r for r in screen.rows if r['kind'] == 'text']
            labels = [r for r in texts if r['box'][3] - r['box'][1] < 2 * max(r['authored'][1], r['styled'][1])]
            found[f'{mode} {k:.3f}'] = {
                'children': [{'box': [round(v) for v in r['box']], 'room': r['authored'][1], 'content': r['styled'][1],
                              'missing': r['missing'][1], 'surplus': r['surplus'][1], 'gaps': r['level'],
                              'start_raised': round(r['from'][1] - r['to'][1], 2), 'spacing': [r['from'][0], r['to'][0]]}
                             for r in children],
                'labels': len(labels),
                'label_missing_x': round(sum(r['missing'][0] for r in labels), 1),
                'label_missing_y': round(sum(r['missing'][1] for r in labels), 1),
                'label_moved': sum(1 for r in labels if r['from'] != r['to']),
                'label_examples': [{'box': [round(v) for v in r['box']], 'from': r['from'], 'to': r['to'],
                                    'authored': [round(v, 1) for v in r['authored']], 'styled': [round(v, 1) for v in r['styled']],
                                    'missing': [round(v, 1) for v in r['missing']], 'surplus': [round(v, 1) for v in r['surplus']]}
                                   for r in labels[:4]],
                'texts': len(texts), 'text_moved': sum(1 for r in texts if r['from'] != r['to']),
            }
    return found


def motion(screen, mode):
    """The Type sweep as a drag gives it: one frame a step up and back, a pause at 1, a reversal near 0.903, a fresh start."""
    up = [round(0.880 + STEP * i, 3) for i in range(101)]
    screen.set(mode, up[0])
    settle(screen, 4)
    rising, falling, times, late = {}, {}, [], 0
    for path, ks in ((rising, up), (falling, up[::-1])):
        for k in ks:
            screen.set(mode, k)
            start = time.perf_counter()
            first = screen.draw()
            times.append((time.perf_counter() - start) * 1e3)
            again = screen.draw()       # no new input: a frame that still changes the picture is a late one
            late += first != again
            path[k] = again
    screen.set(mode, 1.0)
    paused = settle(screen, 4)
    screen.set('plain')
    plain = settle(screen, 4)
    marks = {}
    for at in (0.904, 1.0, 1.06):
        screen.set(mode, 0.880)
        settle(screen, 4)
        screen.set(mode, at)
        below = settle(screen, 4)
        screen.set(mode, 1.080)
        settle(screen, 4)
        screen.set(mode, at)
        above = settle(screen, 4)
        screen.set('plain')
        settle(screen, 4)
        screen.set(mode, at)
        fresh = settle(screen, 4)
        marks[f'{at:.3f}'] = {'from below == from above': below == above, 'from below == fresh': below == fresh}
    differs = [k for k in up if rising[k] != falling[k]]
    return {'steps': len(up) * 2, 'distinct pictures': len(set(rising.values())),
            'up differs from down at': differs, 'late frames': int(late),
            'pause at 1 equals plain': paused == plain, 'settled marks': marks,
            'frame ms median': round(statistics.median(times), 2), 'frame ms p95': round(float(np.percentile(times, 95)), 2),
            'timing': 'wall clock of host.frame under concurrent load from the other slots, OSMesa, not a benchmark'}


def press(screen, x, y):
    """A press and release at a point, each a frame, as a pointer gives them."""
    for down in (False, True, False):
        screen.draw(force=True, position=(x, y), down=down)
    screen.draw(force=True, position=(-100, -100), down=False)


def hits_169(screen, ks, modes):
    """The first room card: which rows of pixels a press reaches the check box and the slider through, and where
    the slider's frame is painted. A control cut by the card's edge is harder to hit."""
    found = {}
    for mode in modes:
        for k in ks:
            screen.set(mode, k)
            screen.rows = []
            settle(screen, 4)
            card = next(r for r in screen.rows if r['kind'] == 'child')['box']
            left, top, bottom = int(card[0]), int(card[1]), int(card[3])
            image = pixels(screen)
            field = np.array([23, 26, 31])
            painted = [y for y in range(top, bottom) if np.abs(image[y, left + 80] - field).max() < 9]
            room_ = screen.state['rooms'][0]
            check, slide = [], []
            for y in range(top, bottom):
                room_['on'], room_['level'] = True, 70
                press(screen, left + 24, y)
                if room_['on'] is not True:
                    check.append(y - top)
                room_['on'], room_['level'] = True, 70
                press(screen, left + 80, y)
                if room_['level'] != 70:
                    slide.append(y - top)
            room_['on'], room_['level'] = True, 70
            found[f'{mode} {k:.3f}'] = {
                'card height': bottom - top, 'check box rows hit': len(check), 'check box hit span': [check[0], check[-1]] if check else None,
                'slider rows hit': len(slide), 'slider hit span': [slide[0], slide[-1]] if slide else None,
                'slider frame rows painted': len(painted),
                'slider frame painted span': [painted[0] - top, painted[-1] - top] if painted else None}
    return found


def hits_121(screen, ks, modes):
    """Which mail a press selects, row by row down the list at x=100: the map must be the stock one (rows keep
    their place), and the last pixels of a row still select it."""
    found, maps = {}, {}
    for mode in modes:
        for k in ks:
            screen.set(mode, k)
            settle(screen, 4)
            picked = []
            for y in range(40, 400, 2):
                screen.state['selected'] = -1
                press(screen, 100, y)
                picked.append(screen.state['selected'])
            screen.state['selected'] = 0
            maps[mode, k] = picked
            edges = [40 + 2 * i for i in range(1, len(picked)) if picked[i] != picked[i - 1]]
            found[f'{mode} {k:.3f}'] = {'row changes at y': edges, 'rows reached': sorted(set(picked) - {-1})}
    for k in ks:
        found[f'same hit map as stock {k:.3f}'] = {mode: maps[mode, k] == maps['stock', k] for mode in modes}
    return found


def main():
    number, out = int(sys.argv[1]), sys.argv[2]
    parts = sys.argv[3].split(',') if len(sys.argv) > 3 else ['owners', 'room', 'sweep', 'hits']
    screen = lab.Screen(number, out)
    modes = ['stock', 'hold', 'center', CANDIDATE]
    found = {'binding': lab.imgui.core.__file__, 'python': sys.executable, 'screen': screen.name, 'candidate': CANDIDATE}
    if lab.FIT:
        lab.imgui.core.style_fit_report()       # rows are kept from here on
    if 'owners' in parts:
        found['owners'] = owners(screen, number)
    if 'room' in parts:
        found['room'] = room(screen, [0.88, 1.0, 1.08, 1.16, 1.24], modes)
    if 'sweep' in parts:
        found['sweep'] = {mode: motion(screen, mode) for mode in ('stock', CANDIDATE)}
    if 'hits' in parts and number == 169:
        found['hits'] = hits_169(screen, [1.0, 1.16, 1.24], ['stock', CANDIDATE])
    if 'hits' in parts and number == 121:
        found['hits'] = hits_121(screen, [1.0, 1.08, 1.16], ['stock', CANDIDATE])
    (screen.out / 'eval.json').write_text(json.dumps(found, indent=1))
    screen.close()
    print(json.dumps({k: v for k, v in found.items() if k in ('sweep', 'hits')}, indent=1))


if __name__ == '__main__':
    main()
