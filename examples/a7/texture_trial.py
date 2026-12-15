"""A7 signed texture comparison. Run examples/a7/texture_trial.py."""
import argparse
from contextlib import nullcontext
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from runpy import run_path

from meltygui import checkpoint, gui, imgui, os_window, save, style
from meltygui.rust import draw_any
from dial import Dial

CANDIDATE = hasattr(imgui, 'STYLE_TEXTURE')
if CANDIDATE:
    from meltygui.core.styling import texture as fixture
else:
    import fixture

BASIS = fixture.TEST_BASIS[:5]
LABELS = ('Metal', 'Glass', 'Source code', 'Disk', 'Memory')
ZERO = (0.,) * 5
CODE = (0., 0., .4, 0., 0.)
BASE = (.22, .28, .36)
INK = (.96, .97, 1.)
DIM = (.63, .72, .81)
ACCENT = (.33, .88, .79)
SCREENS = Path(__file__).resolve().parents[2] / 'tests/gauntlet/screens'
PAGES = ('Cards', 'Palette', 'Dashboard', 'Camera', 'Basis')
MODES = ('Plain', 'Split', 'Signed', 'Soft') if CANDIDATE else ('Plain', 'Split')


@save
class Display:
    page = 'Cards'
    mode = 'Signed' if CANDIDATE else 'Split'
    relay = False
    once = False
    check = 'Correct'
    camera = {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
              'Grade': {'Exposure': .65}}


parser = argparse.ArgumentParser()
parser.add_argument('--page', choices=PAGES)
parser.add_argument('--mode', choices=MODES)
args = parser.parse_args()
Display.page = args.page or Display.page
Display.mode = args.mode or Display.mode


def add(parent, delta):
    return parent + delta + Dial.weights


def relay(parent, delta):
    # Move the inherited source contribution into the fifth channel.
    return parent + delta + Dial.weights + (0., 0., -parent[2], 0., parent[2])


def comparison():
    if Display.mode == 'Plain':
        return nullcontext()
    if Display.once:
        return fixed(Dial.weights)
    if Display.mode == 'Split':
        shader = fixture.generator(BASIS)
        return style(effect=shader(w0=lambda parent: parent + Dial.weights[:4],
                                   w1=lambda parent: parent + Dial.weights[4]))
    palette = fixture.Palette(BASIS, soft=True) if Display.mode == 'Soft' else BASIS
    return style(textures=palette, texture=relay if Display.relay else add)


def fixed(weights, basis=BASIS, reset=False):
    if Display.mode == 'Plain':
        return nullcontext()
    if Display.mode == 'Split':
        return style(effect=fixture.generator(BASIS)(w0=weights[:4], w1=weights[4]))
    return style(textures=fixture.Palette(basis, soft=Display.mode == 'Soft', reset=reset), texture=weights)


def text(x, y, label, color=INK):
    imgui.get_window_draw_list().add_text(x, y, color, label)


def rect(x, y, w, h, base=BASE):
    imgui.get_window_draw_list().add_rect_filled(x, y, x+w, y+h, base, 8.)


def button(x, y, w, label, selected=False):
    imgui.set_cursor_pos((x, y))
    if selected:
        imgui.push_style_color(imgui.COLOR_BUTTON, .07, .41, .39, 1.)
    hit = imgui.button(label, w, 30)
    if selected:
        imgui.pop_style_color()
    return hit


def controls(width):
    for i, label in enumerate(PAGES):
        if button(18+i*119, 14, 111, label, label == Display.page):
            Display.page = label
    for i, label in enumerate(MODES):
        if button(width-18-(len(MODES)-i)*98+6, 14, 92, label, label == Display.mode):
            Display.mode = label
    stride = (width-28)/5
    for i, label in enumerate(LABELS):
        x = 18+i*stride
        text(x, 60, label, ACCENT if Dial.weights[i] else DIM)
        imgui.set_cursor_pos((x, 85))
        imgui.set_next_item_width(stride-10)
        moved, value = imgui.drag_float('##'+label, Dial.weights[i], .01, format='%+.2f')
        if moved:
            Dial.weights = Dial.weights[:i] + (round(value, 3),) + Dial.weights[i+1:]
    presets = (('Zero', ZERO), ('Code 0.4', CODE), ('80 / 20', (.8, .2, 0., 0., 0.)),
               ('160 / 40', (1.6, .4, 0., 0., 0.)), ('All five', (.2,)*5))
    for i, (label, v) in enumerate(presets):
        if button(18+i*100, 126, 92, label, Dial.weights == v):
            Dial.weights = v
    if button(width-449, 126, 98, 'Once', Display.once):
        Display.once = not Display.once
        Display.relay = False
    if button(width-133, 126, 115, 'Write dial'):
        checkpoint()
    if Display.mode in ('Signed', 'Soft'):
        if button(width-342, 126, 200, 'Code to memory', Display.relay):
            Display.relay = not Display.relay
            Display.once = False


def cards(width):
    with comparison():
        for i, tone in enumerate(((.19,.26,.36), (.32,.23,.24), (.18,.32,.29))):
            rect(18+i*39, 207+i*53, width-36-i*78, 224-i*70, tone)
            text(36+39*i, 221+i*53, ('Source', 'Revision', 'Live value')[i])
    text(18, 172, 'Nested fills', DIM)
    info = 'Inherited code moves into memory' if Display.relay and Display.mode in ('Signed','Soft') else 'One contribution per fill'
    if Display.once:
        info = 'One contribution across all fills'
    if Display.mode == 'Plain':
        info = 'Original backgrounds'
    text(194, 172, info, ACCENT)

    stride = (width-28)/5
    text(18, 450, 'Pure channels', DIM)
    text(212, 450, 'Seed 42', DIM)
    text(18, 579, 'Equal mixtures', DIM)
    for i, label in enumerate(LABELS):
        x = 18+i*stride
        v = tuple(float(j == i) for j in range(5))
        with fixed(v):
            rect(x, 481, stride-10, 65)
        text(x, 549, label)
    for i, (a,b) in enumerate(combinations(range(5), 2)):
        x, y = 18+(i%5)*stride, 612+(i//5)*98
        v = tuple(.5 if j in (a,b) else 0. for j in range(5))
        with fixed(v):
            rect(x, y, stride-10, 60)
        text(x, y+64, LABELS[a].split()[0]+' + '+LABELS[b].split()[0])
    text(18, 820, 'Dial.weights', DIM)
    text(165, 820, '   '.join(f'{v:+.2f}' for v in Dial.weights), ACCENT)


def bases(width):
    h = (width-46)/2
    v = (0., 0., 0., .7, .25)
    text(18, 177, 'Disk + memory     0.70 / 0.25', DIM)
    text(28+h, 177, 'Reversed palette and coordinates', DIM)
    for i in range(2):
        with fixed(v[::-1], BASIS[::-1]) if i and Display.mode != 'Split' else fixed(v):
            rect(18+i*(h+10), 207, h, 92)

    text(18, 318, 'Local palette     Memory, disk', DIM)
    with fixed(v):
        rect(18, 348, width-36, 130, (.24, .19, .15))
        for i, label in enumerate(('Map by identity', 'Reset')):
            x = 34+i*(h+10)
            if Display.mode == 'Plain':
                context = nullcontext()
            elif Display.mode == 'Split':
                context = fixed(v if i == 0 else ZERO)
            else:
                context = style(textures=fixture.Palette(BASIS[-2:][::-1], soft=Display.mode=='Soft', reset=bool(i)))
            with context:
                rect(x, 364, h-32, 98)
                text(x+13, 378, label)

    text(18, 496, 'Cancellation     Dial added three times, then subtracted', DIM)
    stride = (width-28)/4
    for i in range(4):
        x = 18 + i*stride
        scale = (1, 2, 3, 2)[i]
        if Display.mode in ('Signed', 'Soft'):
            palette = fixture.Palette(BASIS, soft=Display.mode=='Soft')
            with style(textures=palette, texture=lambda parent, delta: parent + delta + Dial.weights):
                for j in range(min(3, i+1)):
                    rect(x+j, 533+j, stride-10-2*j, 108-2*j)
                if i == 3:
                    with style(texture=lambda parent, delta: parent + delta - Dial.weights):
                        rect(x+3, 536, stride-16, 102)
        else:
            with fixed(tuple(scale*w for w in Dial.weights)):
                rect(x, 533, stride-10, 108)
        text(x, 652, ('1x', '2x', '3x', '3x minus 1x')[i])

    if Display.mode in ('Signed', 'Soft'):
        edits = {'Wrong length': (BASIS, (0., 0.)), 'Empty': ((), ()), 'Duplicate': ((BASIS[0],)*2, (0., 0.)),
                 'Missing': (('missing',), (0.,)), 'Correct': (BASIS, Dial.weights)}
        for i, label in enumerate(edits):
            if button(18 + i*153, 708, 145, label, Display.check == label):
                Display.check = label
        names, value = edits[Display.check]
        try:
            fixture.layer(names, value)
        except ValueError as error:
            text(18, 764, str(error), (1., .58, .43))
        else:
            with style(textures=names, texture=value):
                rect(18, 752, width-36, 56)
                text(32, 769, f'{len(names)} coordinates')


@lru_cache(maxsize=2)
def screen(page):
    number = '128' if page == 'Palette' else '130'
    return run_path(str(next(SCREENS.glob(number+'_*.py'))))['draw']


@gui
def guest(input_value: str):
    screen(input_value)()
    return False, input_value


@os_window(name='A7   /   '+('Texture values' if CANDIDATE else 'Reference'), app_id='a7-trial', width=1080, height=872)
def trial(width=None, height=None):
    controls(width)
    if Display.page == 'Cards':
        cards(width)
    elif Display.page == 'Basis':
        bases(width)
    elif Display.page == 'Camera':
        with comparison():
            draw_any(Display.camera, name='camera', expand=3, left=18., top=182., width=460., height=310.)
    else:
        with comparison():
            guest(Display.page, name=Display.page, left=18., top=182., width=1000., height=680.)
