"""Exposure rows for a few photos: `draw_exposure` (meltygui/view/common/exposure_view.py).

    .venv/bin/python examples/gui_exposure.py

Try it on a copy of this file in a folder of its own, so `Photos.pkl` lands there.
What to look at:
- Each photo has a row: its tones at the photo's exposure, its title, Neutral and the field.
  Drag the field sideways, left past zero for a darker photo; click it to type a number.
- Brighten all and Darken all change every exposure from outside the rows, and each row shows it.
- The tones are linear light times 2 ** exposure: above +2 stops the brightest passes white (HDR).
"""
from meltygui import gui, imgui, os_window, rows, save
from meltygui.hdr_color import white
from meltygui.rust import draw_button, draw_exposure
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, light in linear sRGB.
PAD = 8.0                               # space around the toolbar and the list
GAP = 6.0                               # space between two rows
TONES = (0.03, 0.18, 0.7)               # a photo's shadow, mid grey and highlight at exposure 0
TONE = 18.0                             # width of one tone
TITLE = 130.0                           # room for a photo's title
STEP = 1.0                              # stops that Brighten all and Darken all add
TEXT = (0.92, 0.94, 0.96)


@save
class Photos:
    """The app's model, kept between runs in Photos.pkl: {title: exposure in stops}."""
    exposure = {'Harbor at dusk': -1.5, 'Snow field': 1.25, 'Studio portrait': 0.0, 'Night market': -0.33}


@gui(listen=(), height=None)
def photo(input_value: float, title='', width=0.0, height=0.0):
    """One photo: its tones, its title, then the exposure row in the rest of the width."""
    tall = row()
    draw_list = imgui.get_window_draw_list()
    for at, tone in enumerate(TONES):
        draw_list.add_rect_filled(at * TONE, 0.0, (at + 1) * TONE, tall, white(tone * 2.0 ** input_value))
    draw_list.add_text(len(TONES) * TONE + GAP, (tall - imgui.get_text_line_height()) * 0.5, TEXT, title)
    imgui.dummy(len(TONES) * TONE + GAP + TITLE, tall)     # the tones and title are draw list shapes
    imgui.same_line()
    return draw_exposure(input_value, name='exposure', height=tall)


@gui(scroll=True)
def photos(input_value: dict, width=0.0, height=0.0):
    """Every photo's row, keyed by its title."""
    changed = False
    step = row() + GAP
    for at, title in enumerate(input_value):
        edited, input_value[title] = photo(input_value[title], title, key=title, left=0.0, top=at * step)
        if edited:
            changed = True
    return changed, input_value


@gui(listen=(), height=None)
def toolbar(input_value: dict):
    """Brighten all and Darken all: every exposure changed from outside the rows."""
    brighter, _ = draw_button('Brighten all', name='brighter', width=None)
    imgui.same_line()
    darker, _ = draw_button('Darken all', name='darker', width=None)
    shift = 0.0
    if brighter:
        shift = STEP
    if darker:
        shift = -STEP
    if not shift:
        return False, input_value
    for title in input_value:
        input_value[title] += shift
    return True, input_value


@os_window(min_width=360, min_height=120)
def exposure_panel():
    with rows(('tools', 'photos'), fixed=(row() + 2.0 * PAD, None), padding=PAD) as frame:   # fixed includes padding
        with frame.cell('tools'):
            toolbar(Photos.exposure, name='tools')
        with frame.cell('photos'):
            photos(Photos.exposure, name='photos')
