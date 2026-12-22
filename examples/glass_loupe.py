"""Run .venv/bin/python examples/glass_loupe.py and drag the loupe over the controls and the ramp.

What came after glass_windows.py: a floating window that inspects the live app under it. It
magnifies real pixels (texel-sharp, with a grid from 6x), and stripes whatever is brighter than
SDR white, read straight from the pass in linear light.
"""
import os
from pathlib import Path

if __name__ == '__main__':
    lab = Path(__file__).resolve().parents[1] / '.essential' / 'loupe'
    for directory in ('CONFIG', 'STATE', 'CACHE', 'DATA'):
        os.environ[f'XDG_{directory}_HOME'] = str(lab / directory.lower())

from meltygui import effect, gui, imgui, os_window, style
from meltygui.core.runtime.toggles import Toggles


LOUPE = effect("""
    vec2 centre = 0.5 * size;
    vec2 q = (p - centre) / zoom + centre;
    vec2 texel = floor(q) + 0.5;
    vec4 c = behind(texel);
    float peak = max(c.r, max(c.g, c.b));
    float stripe = step(0.5, fract((p.x + p.y) / 8.0));
    c.rgb = mix(c.rgb, vec3(1.0, 0.0, 0.6), zebra * stripe * step(1.02, peak) * 0.75);
    vec2 cell = abs(fract(q) - 0.5);
    float line = step(6.0, zoom) * step(0.5 - 0.5 / zoom, max(cell.x, cell.y));
    c.rgb = mix(c.rgb, vec3(0.5), 0.35 * line);
    float rim = smoothstep(-3.0, -1.0, shape(p));
    return mix(c, vec4(1.0), rim);
""", zoom=4., zebra=1.)

WHITE = (1., 1., 1.)
INK = (0.035, 0.052, 0.12, 0.86)


@gui(min_width=200, min_height=160)
def loupe(input_value: str, width=0., height=0., zoom=4., zebra=True, draw_state=None):
    dl = imgui.get_window_draw_list()
    with style(effect=LOUPE(zoom=zoom, zebra=float(zebra))):
        dl.add_rect_filled(0, 0, width, height, WHITE, 14.)
    dl.add_rect_filled(10, height - 44, width - 10, height - 10, INK, 10.)
    imgui.set_cursor_pos((20, height - 37))
    imgui.push_item_width(width - 190)
    edited, zoom = imgui.slider_float('Zoom', zoom, 1., 16., '%.1fx')
    imgui.pop_item_width()
    if edited:
        draw_state.zoom = zoom
    imgui.same_line()
    edited, zebra = imgui.checkbox('Over white', zebra)
    if edited:
        draw_state.zebra = zebra


if __name__ == '__main__':
    @os_window(name='Glass loupe', width=900, height=560, app_id='glass-replay-loupe')
    def glass_loupe(width=0., height=0., gain=4., original=False, draw_state=None):
        dl = imgui.get_window_draw_list()
        dl.add_rect_filled(0, 0, width, height, (0.05, 0.06, 0.09))
        imgui.set_cursor_pos((20, 18))
        imgui.push_item_width(210)
        changed, gain = imgui.slider_float('Peak', gain, 0.5, 8., '%.2fx white')
        imgui.pop_item_width()
        if changed:
            draw_state.gain = gain
        imgui.set_cursor_pos((330, 18))
        changed, original = imgui.checkbox('Isolated windows', original)
        if changed:
            draw_state.original = original
        Toggles.Rust.auto_cache = not original
        # A ramp from black to `gain` times white: the right part is HDR.
        steps = 48
        for i in range(steps):
            level = gain * (i + 1) / steps
            dl.add_rect_filled(20 + i * (width - 40) / steps, 70, 20 + (i + 1) * (width - 40) / steps, 150,
                               (level, level * 0.82, level * 0.6))
        for row in range(9):
            dl.add_text(24, 176 + row * 22, WHITE, f'{row:02}  the quick brown fox jumps over the lazy dog  0123456789')
        loupe('loupe', key='loupe', melty_window=True, content_offset=(0, 0),
              initial=dict(left=470, top=90, width=320, height=260))
        loupe('second', key='second', melty_window=True, content_offset=(0, 0),
              initial=dict(left=120, top=260, width=300, height=220, zoom=8., zebra=False))
