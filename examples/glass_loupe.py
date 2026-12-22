"""Move the pointer anywhere to look through the loupe. Drag it over the other lens to raise it."""
import os
from pathlib import Path

if __name__ == '__main__':
    lab = Path(__file__).resolve().parents[1] / '.essential' / 'loupe'
    for directory in ('CONFIG', 'STATE', 'CACHE', 'DATA'):
        os.environ[f'XDG_{directory}_HOME'] = str(lab / directory.lower())

from glass_windows import SILK, INK, WHITE, lens
from meltygui import effect, gui, imgui, os_window, style


LOUPE = effect("""
    vec2 d = p - size * .5;
    vec4 view = behind(mouse + d / zoom);
    view += (1. - view.a) * vec4(.009, .013, .038, 1.);
    float ring = 1. - smoothstep(.4, 1.5, abs(length(d) - 10.));
    float edge = smoothstep(-2., 0., shape(p));
    return mix(view, vec4(1., 1., 1., 1.), .7 * max(ring, edge));
""", zoom=3.)


@gui(min_width=240, min_height=180)
def loupe(width=0., height=0., zoom=3., draw_state=None):
    dl = imgui.get_window_draw_list()
    with style(effect=LOUPE(zoom=zoom)):
        dl.add_rect_filled(0, 0, width, height, WHITE, 26.)
    dl.add_rect_filled(12, height - 50, width - 12, height - 12, INK, 14.)
    imgui.set_cursor_pos((26, height - 41))
    imgui.push_item_width(width - 108)
    changed, value = imgui.slider_float('Zoom', zoom, .25, 12., '%.2fx')
    if changed:
        draw_state.zoom = value
    imgui.pop_item_width()


if __name__ == '__main__':
    @os_window(name='Pointer loupe', app_id='glass-regions-loupe', width=1080, height=704)
    def inspect_glass(width=0., height=0.):
        dl = imgui.get_window_draw_list()
        with style(effect=SILK):
            dl.add_rect_filled(0, 0, width, height, WHITE)
        for x in range(40, int(width), 80):
            dl.add_line(x, 0, x, height, (1., 1., 1., .16))
            dl.add_text(x + 6, height * .49, WHITE, f'{x:04}')
        dl.add_rect_filled(0, 0, width, 56, INK)
        dl.add_text(20, 18, WHITE, 'Pointer loupe     Move over Frost or the scale to inspect a detail')
        lens('01   Frost', key='frost', melty_window=True, content_offset=(0, 0),
             initial=dict(left=52, top=130, width=416, height=350, blur=6.))
        loupe(key='loupe', melty_window=True, content_offset=(0, 0),
              initial=dict(left=538, top=108, width=480, height=432))
