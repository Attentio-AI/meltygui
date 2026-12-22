"""Hover a number or result. Drag in either copy. All edits are in memory."""
from meltygui import columns, gui, imgui, os_window
from meltygui.rust import draw_any

image = {"Width": 1024, "Height": 1024, "Channels": 4, "Bits": 16, "Offset": {"X": 0, "Y": 0}}


@gui(height=44, listen=())
def readout(input_value: int, owner: dict, label="", fields=(), cache=None, width=0., height=0.):
    cache.link(owner, *fields)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0., 0., width, height, (.025, .045, .063), 5.)
    draw.add_text(10., 12., (.50, .71, .81), label)
    text = f"{input_value:,}"
    draw.add_text(width - imgui.calc_text_size(text).x - 10., 12., (.8, .94, 1.), text)


@gui
def results(input_value: dict):
    width = input_value["Width"]
    pixels = width * input_value["Height"]
    bits = pixels * input_value["Channels"] * input_value["Bits"]
    readout(width, input_value, "Columns", ("Width",))
    readout(pixels, input_value, "Pixels", ("Width", "Height"))
    readout(bits, input_value, "Total bits", ("Width", "Height", "Channels", "Bits"))


@os_window(name="Field links", app_id="meltygui-field-links", width=1080, height=328)
def demo(split: list):
    with columns(("image", "copy", "results"), padding=20, sizes=split or None) as panes:
        with panes.cell("image"):
            draw_any(image, name="Image", expand=2)
        with panes.cell("copy"):
            draw_any(image, name="Copy")
        with panes.cell("results"):
            results(image)
        split[:] = panes.sizes()
