"""Try .venv/bin/python examples/style_links.py

Hover either end, drag a property or edit a literal. F8 over a control
reveals it in the code, even inside a folded class. Press F7 over each
of two controls to add a relationship, again on either end to remove it.
Unmodified apps can cycle All, Hover and Off with F6.
"""
import os
from pathlib import Path

home = Path(__file__).resolve().parents[1] / '.essential' / 'style-links'
for key in ('STATE', 'CACHE', 'DATA', 'CONFIG'):
    os.environ[f'XDG_{key}_HOME'] = str(home / key.lower())

from meltygui import Source, columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_editor, draw_tabs


STUDY = """# Evening light
class Sky:
    elevation = 24.0
    haze = 0.35
    tint = (0.20, 0.52, 0.96)
    intensity = 1.25
    enabled = True


class Water:
    depth = 24.0
    ripple = 0.35
    tint = (0.15, 0.84, 0.80)
    reflection = 0.85
    caustics = False


class Lens:
    focal_length = 50
    aperture = 2.8
    exposure = 1.25
    bloom = 0.35
    grain = 0.04
    vignette = True


class Output:
    width = 1920
    height = 1080
    samples = 24
    denoise = True
    quality = 'medium'
    profile = 'evening'
    layers = ['sky', 'water', 'foam']
"""
AFTER = (STUDY.replace('24.0', '42.0', 1)
         .replace('    intensity', '    sun_disk = True\n    intensity')
         .replace('    caustics = False\n', '')
         .replace('0.84', '0.51')
         .replace('50\n', '85\n')
         .replace('    bloom', '    autofocus = False\n    bloom')
         .replace('    grain = 0.04\n', '')
         .replace('medium', 'high'))
sky, before, after = (Source(text, version=1) for text in (STUDY, STUDY, AFTER))

LOOKS = ('Dawn', 'Noon', 'Dusk')
MOODS = ('Calm', 'Wind', 'Storm')
CASES = ('Properties', 'Revisions', 'Presets')
MODES = {'All links': 'all', 'On hover': 'hover', 'Off': 'off'}
preset = {'Shutter': 125, 'Focal length': 50, 'Aperture': 2.8, 'Exposure': 1.25,
          'Bloom': 0.35, 'Grain': 0.04, 'Vignette': True, 'Profile': 'evening'}
second = {'Focal length': 85, 'Aperture': 2.8, 'Shutter': 250, 'Exposure': 0.85,
          'Bloom': 0.35, 'Vignette': False, 'Grain': 0.04, 'Profile': 'evening'}


@save(home / 'Desk.pkl')
class Desk:
    case = CASES[0]
    mode = 'all'
    split = []
    light = ['Dawn', 'Dusk']
    weather = ['Calm', 'Calm']


@gui
def toolbar(input_value: str, mode='', width=0.):
    a, Desk.case = draw_tabs(input_value, options=CASES, width=min(296, width * .52), height=34, name='scene')
    imgui.same_line(spacing=16)
    b, Desk.mode = draw_tabs(mode, options=MODES, width=max(1, min(243, width * .48 - 16)), height=34, name='style')
    if width > 910:
        imgui.same_line(spacing=24)
        imgui.set_cursor_pos_y(7.)
        hint = 'F7  Pair views'
        if Desk.case != 'Presets':
            hint += '      F8  Reveal in code'
        imgui.text_colored(hint, .62, .72, .82)
    return a or b, Desk.case


@os_window(name="Relationships", app_id="meltygui-style-links", width=1320, height=820)
def app():
    with rows(('tools', 'body'), fixed=(46, None), padding=0) as frame:
        with frame.cell('tools'):
            toolbar(Desk.case, mode=Desk.mode)
        with frame.cell('body'), style(links=Desk.mode):
            with columns(('left', 'right'), sizes=Desk.split or (660, None), mins=(120, 120)) as panes:
                for i, side in enumerate(('left', 'right')):
                    with panes.cell(side):
                        if Desk.case == 'Properties':
                            if i:
                                draw_any(sky, expand=2, name='properties')
                            else:
                                draw_editor(sky, name='light')
                        elif Desk.case == 'Revisions':
                            draw_editor((before, after)[i], name=side)
                        else:
                            with rows(('light', 'weather', 'camera'), fixed=(48, 48, None), key=side) as stack:
                                with stack.cell('light'):
                                    _, Desk.light[i] = draw_tabs(Desk.light[i], options=LOOKS, name='light'+side)
                                with stack.cell('weather'):
                                    _, Desk.weather[i] = draw_tabs(Desk.weather[i], options=MOODS, name='weather'+side)
                                with stack.cell('camera'):
                                    draw_any((preset, second)[i], name='camera'+side)
                Desk.split[:] = panes.sizes()
