"""Four movable Melty windows with nested glass draw_any collections and saved studio settings.

Run with the Astra binding and MeltyGUI on PYTHONPATH. Drag a title to move a window,
right-drag it to resize, and use the collection chevrons to expand or collapse branches.
"""
from math import pi, sin

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_any
from gui_style_glass import glazed, spacing


@save
class Studio:
    panels = {
        'Input rack': {
            'Live room': {'Preamps': {
                'Vocal': {'gain (dB)': 18.0, 'phantom': True},
                'Piano': {'gain (dB)': 12.0, 'pad': False}}}},
        'Monitor mix': {
            'Control room': {'Speakers': {
                'Nearfield': {'level (dB)': -12.0, 'dim': False},
                'Headphones': {'level (dB)': -18.0, 'cue': 'Artist'}}}},
        'Effects rack': {
            'Main bus': {'Inserts': {
                'Plate': {'decay (s)': 2.6, 'pre-delay (ms)': 18},
                'Echo': {'delay (ms)': 375, 'feedback': 0.32}}}},
        'Recorder': {
            'Take 08': {'Session': {
                'Format': {'sample rate (Hz)': 48000, 'bit depth': 24},
                'Armed tracks': ['Vocal', 'Piano']}}}
    }


# Each window owns its data and draws the signal behind its collection in the same render pass.
colors = {
    'Input rack': ((0.045, 0.17, 0.18), (0.13, 0.52, 0.48), 2.0),
    'Monitor mix': ((0.07, 0.11, 0.21), (0.23, 0.40, 0.70), 3.0),
    'Effects rack': ((0.15, 0.08, 0.19), (0.52, 0.28, 0.56), 4.0),
    'Recorder': ((0.19, 0.12, 0.10), (0.65, 0.36, 0.18), 1.0)
}
positions = {
    name: {'left': 20 + (index % 2) * 600, 'top': 16 + (index // 2) * 392,
           'width': 578, 'height': 345}
    for index, name in enumerate(colors)
}


def signal(draw, width, height, label):
    dark, bright, frequency = colors[label]
    draw.add_rect_filled(0, 0, width, height, (*dark, 1.0))
    draw.add_circle_filled(width * 0.12, height * 0.55, height * 0.62, (*bright, 1.0), 72)
    draw.add_circle_filled(width * 0.85, height, height * 0.72, (*bright, 0.48), 72)
    previous = None
    for step in range(97):
        t = step / 96.0
        amplitude = sin(pi * t) * (0.65 + 0.35 * sin(3.0 * pi * t))
        y = height * (0.50 + 0.23 * amplitude * sin(t * 2.0 * pi * frequency))
        current = (t * width, y)
        if previous is not None:
            draw.add_line(*previous, *current, (0.88, 0.96, 1.0, 0.68), 2.0)
        previous = current


@gui(min_width=230, min_height=166)
def panel(input_value: dict, label='', width=0.0, height=0.0):
    draw = imgui.get_window_draw_list()
    signal(draw, width, height, label)
    draw.add_text(18, 12, (0.96, 0.98, 1.0, 1.0), label)
    with spacing:
        return draw_any(input_value, name='settings', left=16, top=42,
                        width=max(1.0, width - 32), height=max(1.0, height - 58),
                        expand=8, tint=(0.10, 0.13, 0.16, 1.0))


@os_window(name='Studio glass', app_id='astra-studio-glass', width=1220, height=830)
def workspace():
    with glazed:
        for name, data in Studio.panels.items():
            panel(data, key=name, label=name, melty_window=True, initial=positions[name])
