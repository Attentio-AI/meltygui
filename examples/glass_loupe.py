"""Move over the silk or the glass to inspect it in the other window."""
import os
from pathlib import Path

if __name__ == '__main__':
    lab = Path(__file__).resolve().parents[1] / '.essential' / 'loupe'
    for directory in ('CONFIG', 'STATE', 'CACHE', 'DATA'):
        os.environ[f'XDG_{directory}_HOME'] = str(lab / directory.lower())

from glass_windows import INK, SILK, WHITE, lens
from meltygui import effect, gui, imgui, os_window, style


LOUPE = effect("""
    vec2 centre = size * 0.5;
    vec2 delta = p - centre;
    vec2 target = any(greaterThan(abs(mouse), vec2(10000.))) ? centre : mouse;
    vec2 q = floor(target + delta / zoom) + 0.5;
    vec3 pixel = behind(q).rgb;
    vec3 exposed = pixel * exp2(ev);
    // Zebra stripes identify values above reference white before exposure.
    float peak = max(pixel.r, max(pixel.g, pixel.b));
    if (zebra > 0. && peak > 1. && fract((p.x + p.y) / 12.) < 0.38)
        exposed = mix(exposed, vec3(1., 0.62, 0.02), 0.7);
    float d = abs(length(delta) - 14.);
    exposed = mix(exposed, vec3(0.01), 1. - smoothstep(1., 2., d));
    exposed = mix(exposed, vec3(1.), 1. - smoothstep(0., 1., d));
    if (shape(p) > -1.5) exposed = vec3(0.7);
    return vec4(exposed, 1.);
""", zoom=5., ev=-1., zebra=1.)


@gui(min_width=318, min_height=236)
def loupe(input_value: str, width=0., height=0., zoom=5., ev=-1., zebra=True, draw_state=None):
    dl = imgui.get_window_draw_list()
    with style(effect=LOUPE(zoom=zoom, ev=ev, zebra=float(zebra))):
        dl.add_rect_filled(0, 0, width, height, WHITE, 22.)
    dl.add_rect_filled(12, 12, width - 12, 46, INK, 14.)
    dl.add_text(24, 19, WHITE, input_value)
    imgui.set_cursor_pos((width - 136, 19))
    changed, value = imgui.checkbox('HDR stripes', zebra)
    if changed:
        draw_state.zebra = value
    dl.add_rect_filled(12, height - 79, width - 12, height - 12, INK, 14.)
    imgui.push_item_width(width - 102)
    imgui.set_cursor_pos((24, height - 70))
    changed, value = imgui.slider_float('Zoom', zoom, 1., 24., '%.1fx')
    if changed:
        draw_state.zoom = value
    imgui.set_cursor_pos((24, height - 44))
    changed, value = imgui.slider_float('EV', ev, -6., 6., '%+.2f')
    if changed:
        draw_state.ev = value
    imgui.pop_item_width()


if __name__ == '__main__':
    @os_window(name='HDR loupe', width=1080, height=704, app_id='glass-stack-loupe')
    def inspect_scene(width=0., height=0.):
        dl = imgui.get_window_draw_list()
        with style(effect=SILK):
            dl.add_rect_filled(0, 0, width, height, WHITE)
        dl.add_text(28, 24, WHITE, 'Move the pointer over a highlight or the glass')
        lens('01   Prism', melty_window=True, content_offset=(0, 0),
             initial=dict(left=60, top=104, width=420, height=364, zoom=1.6))
        loupe('02   Loupe', melty_window=True, content_offset=(0, 0),
              initial=dict(left=552, top=176, width=462, height=412))
