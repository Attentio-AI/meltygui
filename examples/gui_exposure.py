"""Photo exposure: one `draw_exposure` row per photo (meltygui/view/common/exposure_view.py).

    .venv/bin/python examples/gui_exposure.py

Try it on a copy of this file in a folder of its own, so `Shoot.pkl` lands there.
What to look at:
- A row: drag its field sideways, below zero as freely as above; click it to type; Neutral sets 0.0.
- `Darker` and `Brighter` change every photo from outside the rows, and the rows follow.
- The inspector on the right (`draw_any`) edits the same dict: an edit in either shows in the other.
"""
from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_any, draw_button, draw_exposure

# Levers: sizes in logical pixels.
NAME = 110.0                    # room for a photo's name left of its row
TOOLS = 34.0                    # height of the toolbar
STOP = 1.0 / 3.0                # what Darker and Brighter take away and add


@save
class Shoot:
    """The app's model, kept between runs in Shoot.pkl: each photo's exposure in stops."""
    exposure = {'beach.jpg': 0.0, 'forest.jpg': -0.7, 'night.jpg': 1.5, 'snow.jpg': 0.3}
    split = []


@gui(listen=())
def strip(input_value: dict):
    """One row per photo: its name, then its exposure."""
    changed = False
    for name in input_value:
        imgui.align_text_to_frame_padding()
        imgui.text(name)
        imgui.same_line(NAME)
        edited, input_value[name] = draw_exposure(input_value[name], key=name)
        if edited:
            changed = True
    return changed, input_value


@gui(listen=())
def toolbar(input_value: dict):
    """Darker and Brighter: every photo's exposure down or up by STOP, from outside its row."""
    darker, _ = draw_button('Darker', width=None)
    imgui.same_line()
    brighter, _ = draw_button('Brighter', width=None)
    if not (darker or brighter):
        return False, input_value
    step = STOP if brighter else -STOP
    for name in input_value:
        input_value[name] += step
    return True, input_value


@os_window
def photos():
    with rows(('tools', 'body'), fixed=(TOOLS, None), padding=0) as frame:
        with frame.cell('tools'):
            toolbar(Shoot.exposure)
        with frame.cell('body'):
            with columns(('strip', 'inspector'), sizes=Shoot.split or None, padding=8) as panes:
                with panes.cell('strip'):
                    strip(Shoot.exposure)
                with panes.cell('inspector'):
                    draw_any(Shoot.exposure, name='inspector')
                Shoot.split[:] = panes.sizes()
