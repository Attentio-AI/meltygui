"""Linked exposure: one drag moves a group of photos together. The try at "what next" for
examples/gui_exposure.py, built only from `draw_exposure` and `draw_button`.

    .venv/bin/python examples/gui_exposure_linked.py

Try it on a copy of this file in a folder of its own, so `Linked.pkl` lands there.
What to look at:
- Press a photo's name to link it (the chain) or unlink it.
- Drag a linked row: every linked photo moves by the same amount, so their differences stay.
  Neutral on a linked row moves the group until that photo is at 0.0.
- An unlinked row moves alone, as in gui_exposure.py.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_exposure

# Levers: sizes in logical pixels.
NAME = 130.0                    # width of a photo's name button
LINK = f' '               # in front of a linked photo's name


@save
class Linked:
    """The app's model, kept between runs in Linked.pkl."""
    exposure = {'beach.jpg': 0.0, 'forest.jpg': -0.7, 'night.jpg': 1.5, 'snow.jpg': 0.3}
    linked = ['beach.jpg', 'snow.jpg']


@gui(listen=())
def strip(input_value: dict, linked: list = None):
    """One row per photo: its name (a press links or unlinks it), then its exposure. An edit to a
    linked photo moves every linked photo by the same amount."""
    changed = False
    moved = None
    shift = 0.0
    for name in input_value:
        mark = name
        if name in linked:
            mark = LINK + name
        pressed, _ = draw_button(mark, key=name, width=NAME)
        if pressed:
            if name in linked:
                linked.remove(name)
            else:
                linked.append(name)
            changed = True
        imgui.same_line()
        was = input_value[name]
        edited, input_value[name] = draw_exposure(was, key=name)
        if edited:
            changed = True
            if name in linked:
                moved = name
                shift = input_value[name] - was
    if moved is not None:
        for name in linked:
            if name != moved:
                input_value[name] += shift
    return changed, input_value


@os_window
def linked_photos():
    strip(Linked.exposure, linked=Linked.linked)
