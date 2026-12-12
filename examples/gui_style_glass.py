"""A nested draw_any collection over a pattern. Run with --plain for the same tree without effects."""
from collections import namedtuple
from dataclasses import dataclass
import sys

from meltygui import effect, gui, imgui, os_window, style
from meltygui.rust import draw_any, draw_collection


@dataclass
class Channel:
    name: str
    gain: float
    muted: bool


Send = namedtuple('Send', 'bus amount')
session = {'Studio': {
    'Room A': {
        'Mixer': {'Main bus': {
            'channels': [Channel('Vocal', 0.85, False), Channel('Piano', 0.62, True)],
            'send': Send('Reverb', 0.24)}}}}}

shadow = effect("""
    float alpha = strength * (1.0 - smoothstep(-blur, blur, shape(p - offset)));
    return vec4(0.0, 0.0, 0.0, alpha * smoothstep(-1.0, 1.0, shape(p)));
""", strength=0.6, blur=9.0, offset=(0.0, 5.0), reach=18.0)
glass = effect("""
    vec4 frosted = mix(behind(p, blur), color, frost);
    float rim = 1.0 - smoothstep(0.0, 1.5, abs(shape(p)));
    return vec4(frosted.rgb + 0.12 * rim, 1.0);
""", blur=8.0, frost=0.10)
# Stock collection boxes share a draw list. Their margins expose the shadows between levels.
spacing = style(margin=lambda kind: 3.0 if kind == 'box' else None)
glazed = style(inside={draw_collection: style(effect=[shadow, glass], radius=lambda: 7.0, outline=0.0)})
plain = '--plain' in sys.argv


@gui()
def scene(width=0.0, height=0.0):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, (0.10, 0.17, 0.25, 1.0))
    for x, y, radius, tint in (
            (100, 160, 205, (0.12, 0.44, 0.46, 1.0)),
            (700, 250, 210, (0.33, 0.23, 0.45, 1.0)),
            (500, 610, 190, (0.60, 0.32, 0.20, 1.0))):
        draw.add_circle_filled(x, y, radius, tint, 96)
    for x in range(-640, 1000, 48):
        draw.add_line(x, 0, x + 390, height, (0.83, 0.94, 1.0, 0.24), 2.0)
    draw.add_text(35, 16, (1.0, 1.0, 1.0, 1.0), 'Recording session')
    with spacing:
        draw_any(session, name='session', left=34, top=52, width=width-68, height=height-78,
                 expand=10, tint=(0.10, 0.17, 0.23, 1.0))


if __name__ == '__main__':
    @os_window(name='Recording session', app_id='astra-deep-glass', width=796, height=748)
    def app():
        if plain:
            scene(name='scene')
        else:
            with glazed:
                scene(name='scene')
