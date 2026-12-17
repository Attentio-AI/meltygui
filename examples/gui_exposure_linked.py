"""Linked exposure: an edit to one photo moves every linked photo by the same number of stops.

    .venv/bin/python examples/gui_exposure_linked.py

An experiment beside gui_exposure.py, on the same `draw_exposure` rows, which it does not change.
Try it on a copy of this file in a folder of its own, so `LinkedPhotos.pkl` lands there.
What to look at:
- The chip before a photo links it. Drag a linked photo's field: the other linked photos follow,
  so their differences hold. Reverse the drag and they come back with it.
- A typed number and Neutral count the same way: Neutral on a linked photo brings it to 0 and the
  others along by as much.
- An unlinked photo moves alone.
"""
from meltygui import gui, imgui, os_window, rows, save
from meltygui.hdr_color import white
from meltygui.rust import draw_bool, draw_exposure
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, light in linear sRGB.
PAD = 8.0                               # space around the list
GAP = 6.0                               # space between two rows, and after the link chip
LINK = 70.0                             # width of the link chip
TONES = (0.03, 0.18, 0.7)               # a photo's shadow, mid grey and highlight at exposure 0
TONE = 18.0                             # width of one tone
TITLE = 130.0                           # room for a photo's title
TEXT = (0.92, 0.94, 0.96)


@save
class LinkedPhotos:
    """The app's model, kept between runs in LinkedPhotos.pkl: {title: exposure in stops} and
    {title: linked}."""
    exposure = {'Harbor at dusk': -1.5, 'Snow field': 1.25, 'Studio portrait': 0.0, 'Night market': -0.33}
    linked = {'Harbor at dusk': True, 'Snow field': False, 'Studio portrait': True, 'Night market': False}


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


def follow(exposure, linked, title, shift):
    """Move every other linked photo by `shift`, the stops `title` just moved. To link by another
    rule (a ratio, only darker photos), change this."""
    if not linked.get(title):
        return
    for other in exposure:
        if other != title and linked.get(other):
            exposure[other] += shift


@gui(scroll=True)
def photos(input_value: dict, linked: dict, width=0.0, height=0.0):
    """Every photo's link chip and row, keyed by its title."""
    changed = False
    step = row() + GAP
    for at, title in enumerate(input_value):
        top = at * step
        flipped, linked[title] = draw_bool(linked.get(title, False), key=('link', title), left=0.0, top=top,
                                           width=LINK, height=row())
        was = input_value[title]
        edited, input_value[title] = photo(was, title, key=title, left=LINK + GAP, top=top)
        if edited:
            follow(input_value, linked, title, input_value[title] - was)
        if flipped or edited:
            changed = True
    return changed, input_value


@os_window(min_width=420, min_height=120)
def exposure_linked():
    with rows(('photos',), padding=PAD) as frame:
        with frame.cell('photos'):
            photos(LinkedPhotos.exposure, linked=LinkedPhotos.linked, name='photos')
