"""Drag x or type a number. Point at either side, or pin a formula in the floating panel."""
APP_ID = 'meltygui-trace-squares'

if __name__ == '__main__':
    import os
    from pathlib import Path

    home = Path(__file__).resolve().parents[1] / '.essential' / APP_ID
    home.mkdir(parents=True, exist_ok=True)
    for folder in ('CONFIG', 'CACHE', 'STATE', 'DATA'):
        os.environ.setdefault(f'XDG_{folder}_HOME', str(home / folder.lower()))
    os.environ.setdefault('TMPDIR', str(home))

from collections import Counter
from math import atan, pi

from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_float
from meltygui.core.rendering.rendered import Scene, observe

PAPER = (.012, .018, .030)
CARD = (.035, .049, .071)
TEXT = (.86, .90, .97)
MUTED = (.42, .53, .68)
MINT = (.21, .94, .72)
GOLD = (1., .55, .21)
INK = (.26, .54, .98)
SAMPLES = (('A', -2.), ('B', 2.), ('C', -.5), ('D', -3.), ('E', 1.5), ('F', .5))


@gui
def sample(input_value: float, name='', width=0., height=0.):
    """Edit a signed sample and see it relative to zero."""
    draw = imgui.get_window_draw_list()
    mid = height / 2
    draw.add_rect_filled(0, 0, width, height, CARD, 7.)
    draw.add_text(14, mid - 9, TEXT, name)
    changed, x = draw_float(input_value, left=40, top=mid - 15, width=82, height=30)
    span = max(0., (width - 166) / 2)
    center = 140 + span
    point = center + span * atan(x / 2) * 2 / pi
    draw.add_line(center - span, mid, center + span, mid, (*MUTED, .32), 2.)
    draw.add_line(center, mid - 7, center, mid + 7, MUTED)
    draw.add_circle_filled(point, mid, 5., GOLD if x < 0 else MINT)
    return changed, x


@gui(listen=())
def level(input_value: float, peak=1., width=0., height=0.):
    """Compare a magnitude to the largest in the series."""
    draw = imgui.get_window_draw_list()
    run = max(1., width - 110)
    fill = run * (input_value / peak if peak else 0.)
    left, mid = 18, height / 2
    draw.add_rect_filled(left, mid - 8, left + run, mid + 8, CARD, 4.)
    if fill > 0:
        draw.add_rect_filled(left, mid - 8, left + fill, mid + 8, INK, 4.)
    draw.add_text(left + run + 14, mid - 9, TEXT, f'{input_value:.5g}')


@gui
def bank(input_value: tuple = SAMPLES, width=0., height=0.):
    imgui.get_window_draw_list().add_text(2, 19, MUTED, 'SAMPLES     x')
    pitch = (height - 54) / max(1, len(input_value))
    current = []
    for i, (key, value) in enumerate(input_value):
        _, x = sample(value, name=key, left=0, top=54 + i * pitch, width=width, height=pitch - 8)
        current.append((key, x))
    edited = tuple(current)
    return edited != input_value, edited


@gui
def ranked(input_value: dict, width=0., height=0.):
    imgui.get_window_draw_list().add_text(14, 19, MUTED, 'RANKED     x²')
    powers = sorted(((y, key) for key, y in input_value.items()), reverse=True)
    peak = powers[0][0] if powers else 0.
    pitch = (height - 54) / max(1, len(powers))
    for i, (y, key) in enumerate(powers):
        level(y, name=key, peak=peak, left=0, top=54 + i * pitch, width=width, height=pitch - 8)


@gui
def series(width=0., height=0.):
    imgui.get_window_draw_list().add_rect_filled(0, 0, width, height, PAPER)
    wide, tall = width * .3, min(396., max(246., height - 156))
    _, values = bank(left=24, top=0, width=wide, height=tall)
    powers = {key: x * x for key, x in values}
    ranked(powers, left=width - wide - 24, top=0, width=wide, height=tall)


@gui
def equation(input_value: str, x=0., y=0., width=0., height=0., event=None):
    draw = imgui.get_window_draw_list()
    hot = event.is_hovered()
    tint = GOLD if x < 0 else MINT
    draw.add_rect_filled(0, 0, width, height, (*tint, .16) if hot else PAPER, 6.)
    draw.add_text(12, 9, tint, input_value)
    draw.add_text(44, 9, TEXT, f'{x:.4g} × {x:.4g}  =  {y:.5g}')
    return event.left_mouse_clicked(), input_value


@gui
def formulas(input_value: tuple, ties=False, pin='', width=0., height=0., draw_state=None):
    """Only declare the formulas that fit, in descending result order."""
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, CARD, 10.)
    draw.add_rect(0, 0, width, height, (*MUTED, .42), 10.)
    draw.add_text(17, 14, TEXT, 'Equal results' if ties else 'Formulas')
    if draw_button('Show all' if ties else 'Ties only', left=width - 118, top=9, width=104, height=27)[0]:
        ties = draw_state.ties = not ties
    repeat = Counter(y for _, _, y in input_value)
    visible = [(k, x, y) for k, x, y in input_value if not ties or repeat[y] > 1]
    if not visible:
        draw.add_text(17, 55, MUTED, 'No equal results')
    across = max(1, int((width - 20) // 255))
    step = (width - 20) / across
    markers = {}
    for i, (key, x, y) in enumerate(visible):
        row, col = divmod(i, across)
        if 90 + row * 44 > height:
            break
        left, top = 14 + col * step, 46 + row * 44
        pressed, _ = equation(key, name=key, x=x, y=y, left=left, top=top, width=step - 8, height=36)
        markers[key] = left + step - 21, top + 18, GOLD if x < 0 else MINT
        if pressed:
            pin = draw_state.pin = '' if pin == key else key
    if pin in markers:
        x, y, tint = markers[pin]
        draw.add_circle_filled(x, y, 4., tint)


def inside(view, point):
    x, y = point
    l, t, r, b = view.clip
    return l <= x < r and t <= y < b


def port(view, right):
    l, t, r, b = view.clip
    return (r if right else l), (t + b) / 2


def connect(draw, start, finish, color, weight):
    x, y = start
    u, v = finish
    m = (x + u) / 2
    draw.add_bezier_cubic(x, y, m, y, m, v, u, v, color, weight)
    for point in (start, finish):
        draw.add_circle_filled(*point, weight + 2, color)


@gui(no_save=('snapshot',))
def links(scene: Scene, snapshot=None, draw_state=None, width=0., height=0.):
    scene.app()
    sources = {call.name: call for call in scene.views(sample)}
    outputs = sorted((v for v in scene.views(level) if v.name in sources), key=lambda v: v.origin[1])
    pairs = tuple((v.name, sources[v.name].result, v.value) for v in outputs)
    if snapshot != pairs:
        snapshot = draw_state.snapshot = pairs
    formulas(snapshot, melty_window=True, content_offset=(0, 0), name='Formulas',
             initial=dict(left=24, top=min(410., max(0., height - 156)), width=max(280., width - 48), height=148))
    panel = next(scene.views(formulas))
    cards = {card.value: card for card in scene.views(equation)}
    # A hidden pin has no destination. The fourth view follows what the third actually drew.
    target = next((card for card in cards.values() if inside(card, scene.mouse)), cards.get(panel.state.pin))
    hot = next((v.name for v in outputs if inside(v, scene.mouse) or inside(sources[v.name], scene.mouse)), None)
    if scene.covered:
        hot = None
    focus = hot or (target.value if target else None)
    draw = imgui.get_window_draw_list()
    for out in sorted(outputs, key=lambda v: v.name == focus):
        source = sources[out.name]
        tint = GOLD if source.result < 0 else MINT
        start, finish = port(source, True), port(out, False)
        if out.name != focus:
            connect(draw, start, finish, (*tint, .12 if focus else .36), 1.5)
            continue
        connect(draw, start, finish, tint, 2.5)
        for item in (source, out):
            draw.add_rect(*item.clip, tint, 7.)
        if target and target.value == focus:
            x, y, r, b = target.clip
            left, top, right, bottom = panel.clip
            if top <= start[1] <= bottom:
                end = (left if start[0] < left else right), (y + b) / 2
            else:
                end = (x + r) / 2, top if start[1] < top else bottom
            connect(draw, start, end, (*tint, .80), 2.)
        label = f'{focus}      {source.result:.5g}   →   {out.value:.5g}'
        draw.add_text((width - imgui.calc_text_size(label).x) / 2, 19, tint, label)


if __name__ == '__main__':
    @os_window(name='Square pairs', app_id=APP_ID, width=1060, height=608, use_cache=False)
    def demo():
        observe(series, links)
