import contextlib

import meltygui_imgui as imgui

TITLE = "Split an audio track"
SIZE = (618, 965)

PAGE_PADDING = 2        # the page child adds this to the window's 8 px margin: text starts at 10
HEADING_SCALE = 1.6     # headings and the title are the body font scaled up
STEP_LEFT = 40          # step text, from the page's left edge
NOTE_LEFT = 68          # notes sit 28 px further in than the step text
TITLE_GAP = 22          # room under the title, before the intro
NOTE_GAP = 4            # extra room before a step's note, on top of the item spacing

INTRO = ("You can split a single audio track into multiple tracks when you put together an audio project.")

STATE = {
    "notes": True,      # the checkbox in the title row: hides the notes under steps 8 and 9
    "gap": 18,          # room between steps: the slider in the title row
    "steps": [
        {"text": "Start an audio project and add the tracks you wish to use."},
        {"text": "Select the track you wish to split by clicking on it, then click either EditSplit Track... "
                 "or right click on the track and select Split Track... from the menu."},
        {"text": "Select your preferred method of splitting the tracks:"},
        {"head": "Split track manually",
         "text": "This option allows you to select the exact length of each new section of the track manually."},
        {"head": "Split track in parts with a fixed length",
         "text": "Use this method to split the track into multiple sections of equal length."},
        {"head": "Split track in a fixed number of parts",
         "text": "This method allows you to split the track into a set number of sections, all of which "
                 "will be of the same length."},
        {"head": "Split track for each silence",
         "text": "Select this method for Brasero to auto-detect silences in the recording and to split the "
                 "track at those points."},
        {"text": "Proceed to split the track by clicking Slice.",
         "note": "If you try to split a track into a section less than six seconds long, the new section "
                 "will be padded to make it 6 seconds long."},
        {"text": "Click OK to confirm your track splits and apply the changes.",
         "note": "You can split and merge the same track as many times as you like while you are viewing the "
                 "split track dialog. Once you confirm your track splitting by clicking OK, you will no longer be "
                 "able to merge the sections you have already split off. To revert the changes, remove the split "
                 "sections of the track from your project and re-add the track."},
    ],
}


@contextlib.contextmanager
def indented(width):
    imgui.indent(width)
    try:
        yield
    finally:
        imgui.unindent(width)


def heading(text):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)


def title_row(room):
    heading(TITLE)
    imgui.same_line(room - 230)
    _, STATE["notes"] = imgui.checkbox("Notes", STATE["notes"])
    imgui.same_line()
    imgui.set_next_item_width(120)
    _, STATE["gap"] = imgui.slider_int("Gap", STATE["gap"], 0, 30)


def step_block(number, step):
    with imgui.begin_group():
        imgui.text(f"{number}.")
        imgui.same_line(STEP_LEFT)
        if step.get("head"):
            heading(step["head"])
            with indented(STEP_LEFT):
                imgui.text_wrapped(step["text"])
        else:
            imgui.text_wrapped(step["text"])
        if STATE["notes"] and step.get("note"):
            imgui.dummy(0, NOTE_GAP)
            with indented(NOTE_LEFT):
                imgui.text_wrapped(step["note"])


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_PADDING, PAGE_PADDING))
    with imgui.begin_child("page", 0, 0, False):
        imgui.pop_style_var()
        title_row(imgui.get_content_region_available().x)
        imgui.dummy(0, TITLE_GAP)
        imgui.text_wrapped(INTRO)
        imgui.dummy(0, STATE["gap"])
        for number, step in enumerate(STATE["steps"], 1):
            step_block(number, step)
            imgui.dummy(0, STATE["gap"])
