"""Run .venv/bin/python examples/glass_loupe.py and move the pointer anywhere in the app.

What the layers make possible next (core/rendering/gui_layers.py): the scene under a floating
window is the whole app, not the window's rectangle, so a window can show any part of it. The
loupe magnifies the app around the pointer, lenses included, pixel for pixel, wherever it is parked.
The original scene is examples/glass_windows.py, unchanged.
"""
import os
from pathlib import Path

if __name__ == '__main__':
    lab = Path(__file__).resolve().parents[1] / '.essential' / 'loupe'
    for directory in ('CONFIG', 'STATE', 'CACHE', 'DATA'):
        os.environ[f'XDG_{directory}_HOME'] = str(lab / directory.lower())

from meltygui import effect, gui, imgui, os_window, style

from glass_windows import INK, SHADOW, SILK, WHITE, lens

# `mouse` is the pointer in the shape's pixels, inside it or not: `at` is the app pixel under this one.
LOUPE = effect("""
    vec2 at = mouse + (p - 0.5 * size) / zoom;
    vec4 bg = behind(floor(at) + 0.5);
    vec2 cell = abs(fract(at) - 0.5);
    float grid = zoom >= 6.0 ? 0.22 * smoothstep(0.5 - 1.0 / zoom, 0.5, max(cell.x, cell.y)) : 0.0;
    vec2 c = abs(p - 0.5 * size);
    float cross = min(c.x, c.y) < 0.75 && max(c.x, c.y) > 0.5 * zoom + 2.0 && max(c.x, c.y) < 0.5 * zoom + 14.0 ? 0.85 : 0.0;
    float rim = 0.6 * smoothstep(-2.5, 0.0, shape(p));
    return mix(bg, vec4(1.0), max(max(grid, cross), rim));
""", zoom=8.)


@gui(min_width=180, min_height=150)
def loupe(input_value: str, width=0., height=0., zoom=8., draw_state=None):
    dl = imgui.get_window_draw_list()
    with style(effect=[SHADOW, LOUPE(zoom=zoom)]):
        dl.add_rect_filled(0, 0, width, height, (0.02, 0.03, 0.06), 18.)
    dl.add_rect_filled(10, height - 40, width - 10, height - 10, INK, 12.)
    imgui.push_item_width(width - 96)
    imgui.set_cursor_pos((22, height - 36))
    edited, zoom = imgui.slider_float(input_value, zoom, 1., 24., '%.0fx')
    if edited:
        draw_state.zoom = zoom
    imgui.pop_item_width()


if __name__ == '__main__':
    @os_window(name='Glass loupe', width=1080, height=704, app_id='glass-layers-loupe')
    def glass_loupe(width=0., height=0., phase=0., draw_state=None):
        dl = imgui.get_window_draw_list()
        with style(effect=SILK(phase=phase)):
            dl.add_rect_filled(0, 0, width, height, WHITE)
        for x in range(40, int(width), 80):
            dl.add_line(x, 0, x, height, (1., 1., 1., 0.16))
            dl.add_text(x + 6, height * 0.49, WHITE, f'{x:04}')
        dl.add_rect_filled(0, 0, width, 56, (0.045, 0.06, 0.115))
        imgui.set_cursor_pos((20, 18))
        imgui.push_item_width(210)
        changed, phase = imgui.slider_float('Pattern', phase, -6.28, 6.28, '%.2f')
        imgui.pop_item_width()
        if changed:
            draw_state.phase = phase
        dl.add_text(max(520, width - 350), 18, WHITE, 'The loupe shows the app under the pointer')
        lens('01   Frost', key='frost', melty_window=True, content_offset=(0, 0),
             initial=dict(left=110, top=119, width=430, height=326, blur=14., bend=8.))
        loupe('Loupe', key='loupe', melty_window=True, content_offset=(0, 0),
              initial=dict(left=760, top=380, width=280, height=280))
