"""Pictures and numbers of the F14 blend (meltygui/core/styling/texture_blend.py), drawn offscreen.

    .venv/bin/python tests/texture_blend_shots.py OUT            # on a reserved desktop

Every picture is one root view on a bare surface (the `Stage` of tests/test_style_effect.py),
read back as linear floats and written as an sRGB PNG. Rows of a strip: the fills as written,
the nearest stock look (the texture of the largest weight alone: one effect, no mixing), and the
blend. `CASES` are the columns: the five endpoints, the ten pair midpoints, the five way mix.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy

CARD_W, CARD_H, GAP, RADIUS = 96, 64, 8, 10.0
CARD = (0.2, 0.2, 0.2, 1.0)
NEUTRAL = (0.35, 0.35, 0.35, 1.0)
WARM, COOL = (0.85, 0.45, 0.20, 1.0), (0.15, 0.35, 0.75, 1.0)      # the two colour gradient
SHORT = ('ME', 'GL', 'CO', 'DI', 'MM')


def unit(at, count=5):
    return tuple(1.0 if i == at else 0.0 for i in range(count))


def mixed(*places, count=5):
    return tuple(1.0 / len(places) if i in places else 0.0 for i in range(count))


ENDS = [(SHORT[at], unit(at)) for at in range(5)]
PAIRS = [(f'{SHORT[a]}+{SHORT[b]}', mixed(a, b)) for a, b in itertools.combinations(range(5), 2)]
CASES = ENDS + PAIRS + [('ALL', mixed(0, 1, 2, 3, 4))]


def winner(weights):
    """The stock look nearest a vector: its largest weight alone, or nothing for all zero."""
    from meltygui.core.styling.texture_blend import blend
    if not any(weights):
        return None
    return blend(unit(max(range(len(weights)), key=lambda at: weights[at]), len(weights)))


def straight(weights):
    """The losing variant, kept for its reason: colours mixed unpremultiplied and alpha apart, so the
    nearly clear GLASS tints an opaque texture at its full strength and the mixture darkens."""
    from meltygui.core.styling import effect as effects
    from meltygui.core.styling.texture_blend import BASE, BASIS, GLASS, VALUES
    body = GLASS.body.replace(' * a, a) + rim', ', a) + rim')
    assert body != GLASS.body
    stages = [effects.effect(body, **VALUES) if one is GLASS else one for one in BASIS]
    return ([BASE(rest=1.0 - sum(weights))] + [one(w=w) for one, w in zip(stages, weights)]
            + [effects.effect('return vec4(color.rgb * color.a, color.a);')])


def scaled(weights, total):
    return tuple(round(w * total, 4) for w in weights)

def stage():
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from test_style_effect import Stage
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    _ensure_gl_context()
    Toggles.Rust.auto_cache = True
    made = Stage(RetainedGui(calibration=False))
    made.cache.melty_colors()
    imgui.forget_styles()
    return made


def ground(draw_list, width, height, backdrop):
    """What the cards lie on: nothing more than the root's tint, or the gradient in 32 plain steps."""
    if backdrop != 'gradient':
        return
    steps = 32
    for at in range(steps):
        t = at / (steps - 1)
        colour = tuple(a + (b - a) * t for a, b in zip(WARM, COOL))
        draw_list.add_rect_filled(width * at / steps, 0, width * (at + 1) / steps, height, colour)


def card(draw_list, x, y, look, label, width=CARD_W, height=CARD_H):
    from meltygui.core.styling.relative_style import style
    if look is None:
        draw_list.add_rect_filled(x, y, x + width, y + height, CARD, RADIUS)
    else:
        with style(effect=look):
            draw_list.add_rect_filled(x, y, x + width, y + height, CARD, RADIUS)
    if label:
        draw_list.add_text(x + 8, y + 6, (1.0, 1.0, 1.0, 1.0), label)


def strip(cases, backdrop='neutral', rows=('plain', 'winner', 'blend'), labels=True, **more):
    """A picture of `cases` [(label, weights)] side by side, one row per treatment: linear floats."""
    from meltygui.core.styling.texture_blend import blend
    width, height = GAP + len(cases) * (CARD_W + GAP), GAP + len(rows) * (CARD_H + GAP)

    def paint(draw_list):
        ground(draw_list, width, height, backdrop)
        for column, (label, weights) in enumerate(cases):
            for row, treatment in enumerate(rows):
                look = (None if treatment == 'plain' else winner(weights) if treatment == 'winner'
                        else straight(weights) if treatment == 'straight' else blend(weights, **more))
                card(draw_list, GAP + column * (CARD_W + GAP), GAP + row * (CARD_H + GAP), look, label if labels else '')
    made = stage()
    try:
        return made.show(paint, width, height, NEUTRAL).copy()
    finally:
        made.cache.close()


def cell(image, column, row=0):
    """The pixels of one card of a strip."""
    x, y = GAP + column * (CARD_W + GAP), GAP + row * (CARD_H + GAP)
    return image[y:y + CARD_H, x:x + CARD_W]


def save(image, path, zoom=1):
    """Linear floats as an sRGB PNG."""
    from PIL import Image
    rgb = numpy.clip(image[..., :3], 0.0, 1.0)
    rgb = numpy.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    picture = Image.fromarray((rgb * 255.0 + 0.5).astype('uint8'))
    if zoom != 1:
        picture = picture.resize((picture.width * zoom, picture.height * zoom), Image.NEAREST)
    picture.save(path)


def path_cases(stops, steps):
    """`steps` vectors along straight legs through `stops`, ends included, labelled by how far along."""
    cases = []
    for at in range(steps):
        along = at / (steps - 1) * (len(stops) - 1)
        leg = min(int(along), len(stops) - 2)
        t = along - leg
        cases.append((f'{at / (steps - 1):.2f}', tuple(a + (b - a) * t for a, b in zip(stops[leg], stops[leg + 1]))))
    return cases


def contrast(pixels):
    """How much pattern a card holds: the standard deviation of its luminance, in linear light."""
    luminance = pixels[..., :3] @ numpy.array([0.2126, 0.7152, 0.0722], dtype='float32')
    return float(luminance.std())


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for backdrop in ('neutral', 'gradient'):
        image = strip(CASES, backdrop)
        save(image, out / f'strip_{backdrop}.png')
        save(image, out / f'strip_{backdrop}_2x.png', zoom=2)
        if backdrop == 'neutral':
            image = strip(CASES, backdrop, labels=False)
            ends = [cell(image, at, 2) for at in range(5)]
            rows = {}
            for column, (label, weights) in enumerate(CASES):
                got = cell(image, column, 2)
                summed = sum(w * end for w, end in zip(weights, ends))
                rows[label] = {'contrast': round(contrast(got), 4),
                               'endpoint contrast': [round(contrast(ends[at]), 4) for at, w in enumerate(weights) if w],
                               'worst difference from the sum of endpoint pictures': round(float(abs(got - summed).max()), 5)}
            report['neutral'] = rows
    unitv = [unit(at) for at in range(5)]
    for name, stops, steps in (('sweep_metal_glass', (unitv[0], unitv[1]), 9), ('sweep_code_memory', (unitv[2], unitv[4]), 9),
                               ('loop_metal_glass_code', (unitv[0], unitv[1], unitv[2], unitv[0]), 13)):
        for backdrop in ('neutral', 'gradient'):
            save(strip(path_cases(stops, steps), backdrop), out / f'{name}_{backdrop}.png')
    # The range of one dial: two mixtures at a total of 0.4, 1 and 2, and weights below zero and past one.
    pair, every = mixed(0, 1), mixed(0, 1, 2, 3, 4)
    reach = [('ME+GL .4', scaled(pair, 0.4)), ('ME+GL 1', pair), ('ME+GL 2', scaled(pair, 2.0)),
             ('ALL .4', scaled(every, 0.4)), ('ALL 1', every), ('ALL 2', scaled(every, 2.0)),
             ('ME1 GL-.5', (1.0, -0.5, 0.0, 0.0, 0.0)), ('GL 2', (0.0, 2.0, 0.0, 0.0, 0.0)), ('CO 1.5', (0.0, 0.0, 1.5, 0.0, 0.0))]
    for backdrop in ('neutral', 'gradient'):
        save(strip(reach, backdrop, rows=('plain', 'blend')), out / f'range_{backdrop}.png')
    # The losing variant beside the blend, where GLASS takes part.
    glassy = [case for case in CASES if case[1][1]]
    image = strip(glassy, 'gradient', rows=('blend', 'straight'), labels=False)
    save(image, out / 'losing_straight_alpha_gradient.png')
    report['straight alpha, mean luminance against the blend'] = {
        label: round(float(cell(image, at, 1)[..., :3].mean() / cell(image, at, 0)[..., :3].mean()), 3)
        for at, (label, _) in enumerate(glassy)}
    # Pattern scale, for aliasing: the blend row alone.
    for scale in (0.75, 1.0, 1.5, 2.0):
        save(strip(CASES, 'neutral', rows=('blend',), scale=scale), out / f'scale_{scale}.png')
    # Each card its own pattern, and one field shared by the cards of the pass.
    for name, field in (('own', 0.0), ('shared', 1.0)):
        save(strip(CASES, 'neutral', rows=('blend', 'blend'), labels=False, field=field), out / f'field_{name}.png')
    (out / 'numbers.json').write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/tmp/texture-blend')
