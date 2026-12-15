"""Wave one A6. Launch through the isolated run.sh in melty-wave1-results/A6."""
from contextlib import nullcontext
from copy import deepcopy
import sys

from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_int

MODE = sys.argv[1] if len(sys.argv) > 1 else 'candidate'
SHOT = {
    'Scene': 'Blue hour',
    'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
    'Grade': {'Exposure': 0.65}
}
STOPS = ('Original', 'Aperture', 'Lens', 'Both', 'No camera', 'Empty')


@save
class Shots:
    a = deepcopy(SHOT)
    b = deepcopy(SHOT)
    dial = 20
    wrapped = False
    pressed = 'Ready'


def omit(input_value, **kwargs):
    return False, input_value


def recipe(stop, wrapped=False, names=('Exposure', 'Aperture', 'Focus')):
    if MODE == 'plain' or stop == 0:
        return nullcontext()
    if MODE == 'styled':
        hide = style(view=omit)
        lens = style(radius=lambda: 11.0, background=lambda: (0.10, 0.25, 0.32))
    else:
        hide = style(hidden=True)
        lens = style(branch='Lens')
    hidden, first, second = names
    rows = {hidden: hide, first: lens}
    if stop >= 2:
        rows[second] = lens
    if wrapped:
        rows = {hidden: hide, 'Optics': lens}
    if stop >= 4:
        rows['Camera'] = hide
        rows[first] = rows[second] = hide
        rows['Optics'] = hide
    if stop >= 5:
        rows.update(Scene=hide, Grade=hide, Apply=hide)
    return style(inside=rows)


@gui
def inspector(input_value: dict):
    return draw_any(input_value, name='shot', expand=3)


@gui(height=None)
def optics(input_value: str):
    value = input_value
    if draw_button('Aperture', name='Aperture')[0]:
        value = 'Aperture'
    if draw_button('Focus', name='Focus')[0]:
        value = 'Focus'
    return value != input_value, value


@gui
def actions(input_value: str, wrapped=False):
    value = input_value
    if draw_button('Exposure', name='Exposure')[0]:
        value = 'Exposure'
    if wrapped:
        _, value = optics(value, name='Optics')
    else:
        if draw_button('Aperture', name='Aperture')[0]:
            value = 'Aperture'
        if draw_button('Focus', name='Focus')[0]:
            value = 'Focus'
    if draw_button('Apply', name='Apply')[0]:
        value = 'Apply'
    return value != input_value, value


def label(x, y, text, color=(0.63, 0.78, 0.91)):
    imgui.get_window_draw_list().add_text(x, y, color, text)


@os_window(name=f'A6   /   {MODE}', app_id='wave-a6-' + MODE, width=830, height=552)
def app(width=0.0, height=0.0, cache=None):
    label(14, 13, 'Sweep')
    _, Shots.dial = draw_int(Shots.dial, name='dial', left=83, top=9, width=67, height=28)
    span = (width - 170) / 6
    stops = STOPS if span >= 102 else ('Off', 'One', 'Lens', 'Both', 'Hide', 'Empty')
    for index, stop in enumerate(stops):
        if draw_button(stop, key=index, left=162 + index * span, top=9, width=span - 5, height=28)[0]:
            Shots.dial = index * 10
    stop = max(0, min(5, (Shots.dial + 5) // 10))
    col = (width - 40) * 0.5
    tall = min(285, max(104, height - 299))
    label(14, 51, 'A   /   ' + (STOPS[stop] if MODE != 'plain' else STOPS[0]))
    label(26 + col, 51, 'B   /   ' + (STOPS[stop] if stop >= 3 and MODE != 'plain' else STOPS[0]))
    for i, shot in enumerate((Shots.a, Shots.b)):
        scope = stop if i == 0 or stop >= 3 else 0
        x = 14 + i * (col + 12)
        with recipe(scope):
            inspector(shot, name='Camera ' + str(i), left=x, top=78, width=col, height=tall)
        label(x, tall + 88, 'Named calls' if not Shots.wrapped else 'Named subview')
        with recipe(scope, Shots.wrapped):
            _, Shots.pressed = actions(Shots.pressed, wrapped=Shots.wrapped, name='Calls ' + str(i),
                                        left=x, top=tall + 115, width=col, height=142)

    y = tall + 263
    if draw_button('Reorder A', name='reorder', left=14, top=y, width=120)[0]:
        camera = Shots.a['Camera']
        Shots.a['Camera'] = dict(reversed(camera.items()))
        cache.invalidate(Shots.a)
    if draw_button('Insert A', name='insert', left=140, top=y, width=115)[0]:
        camera = Shots.a['Camera']
        if 'ISO' in camera:
            del camera['ISO']
        else:
            camera['ISO'] = 250
        cache.invalidate(Shots.a)
    if draw_button('Use calls' if Shots.wrapped else 'Use wrapper', name='wrap', left=261, top=y, width=148)[0]:
        Shots.wrapped = not Shots.wrapped
        cache.wake_next(cache.current)
    label(425, y + 1, Shots.pressed)
