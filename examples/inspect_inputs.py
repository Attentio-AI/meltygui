"""Right-click a channel to edit its inputs or solo it. The first two share a gain."""
import meltygui
from meltygui import context_menu, gui, imgui, os_window, save
from meltygui.rust import draw_any, draw_button


@save(to_code=True)
class Mix:
    gain = 36.0
    monitor = 36.0
    accent = (0.12, 0.66, 0.52)


@save
class Playback:
    solo = ""


@gui(width=None, height=None)
def draw_inspection_popover_fintents(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


meltygui.inspection_gui(draw_inspection_popover_fintents)


def boost(gain):
    return gain * 1.5 + 4.0


def solo(input_value):
    Playback.solo = input_value


def listen_all():
    Playback.solo = ""


@context_menu({"Solo": solo})
@gui(height=50)
def channel(input_value: str, level: float, accent: tuple, width=0.0):
    paint = imgui.get_window_draw_list()
    paint.add_rect_filled(0, 0, width, 48, (0.055, 0.068, 0.09), 6)
    paint.add_text(12, 5, (0.9, 0.94, 1.0), input_value)
    paint.add_text(width - 72, 5, accent, f"{level:.1f}")
    paint.add_rect_filled(12, 32, 12 + (width - 24) * level / 100, 38, accent, 3)
    return False, input_value


@context_menu({"Listen to all": listen_all})
@gui(height=None)
def channels(input_value: str):
    imgui.text(input_value)
    channel("Keys", level=Mix.gain, accent=Mix.accent)
    channel("Lead", level=boost(Mix.gain), accent=Mix.accent)
    channel("Monitor", level=Mix.monitor, accent=(0.96, 0.5, 0.22))
    return False, input_value


@os_window(width=520, height=380)
def mixer():
    channels("Channels")
    reset, _ = draw_button("Clear solo", width=150, height=34)
    if reset:
        listen_all()
    imgui.same_line()
    imgui.text(f"Solo   {Playback.solo}" if Playback.solo else "All channels")
