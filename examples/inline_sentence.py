"""Run .venv/bin/python examples/inline_sentence.py (A1 follow-up: fields inside a sentence).

Every value is edited where it is read: each field wraps its own text (`width=None`), so the
words after it follow as you type or drag. `min_width` keeps an emptied field clickable. Switch
Larger to see the same sentence follow the font. The values are kept between runs (`@save`).
"""
from meltygui import imgui, os_window, save, style
from meltygui.rust import draw_bool, draw_button, draw_dropdown, draw_float, draw_int, draw_str

MODES = ("Source", "Preview", "Both")


@save
class Sentence:
    name = "Sunrise"
    size = 42
    gain = .75
    mode = "Source"
    loop = True
    large = False


def keep(name, edit):
    """Write a field's value back only when it reports an edit: an unchanged return never
    overwrites what Reset wrote in the same frame."""
    changed, value = edit
    if changed:
        setattr(Sentence, name, value)


def words(text):
    imgui.same_line()
    imgui.text(text)
    imgui.same_line()


def inline_sentence():
    s = Sentence
    if draw_button("Reset", width=None)[0]:
        s.name, s.size, s.gain, s.mode, s.loop = "Sunrise", 42, .75, "Source", True
    imgui.same_line()
    keep("large", draw_bool(s.large, width=None, key="large"))
    imgui.same_line()
    imgui.text("Larger")
    with style(font_size=5, margin=3) if s.large else style():
        imgui.text("Render")
        imgui.same_line()
        keep("name", draw_str(s.name, width=None, min_width=24, key="name"))
        words("at")
        keep("size", draw_int(s.size, width=None, key="size"))
        words("px with gain")
        keep("gain", draw_float(s.gain, width=None, key="gain"))
        words("in")
        keep("mode", draw_dropdown(s.mode, MODES, width=None, key="mode"))
        words("mode, looping")
        keep("loop", draw_bool(s.loop, width=None, key="loop"))
        imgui.same_line()
        imgui.text(".")
    imgui.text(f"{s.name!r}  {s.size!r}  {s.gain!r}  {s.mode!r}  {s.loop!r}")


if __name__ == "__main__":
    os_window(name="Inline sentence", width=760, height=200)(inline_sentence)
