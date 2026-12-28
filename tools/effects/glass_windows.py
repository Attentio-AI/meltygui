"""Run .venv/bin/python tools/effects/glass_windows.py and drag the two lenses together."""
from meltygui import effect, gui, imgui, os_window, style, toggles
from meltygui.effects import glass, shadow


SILK = effect("""
    vec2 uv = p / size;
    float x = uv.x * 5.8 + phase;
    float y = (uv.y - 0.52) * 4.6;
    float d = y + 0.65 * sin(x + 0.9 * y) + 0.27 * cos(1.7 * x - y);
    float a = 0.5 + 0.5 * cos(x - 1.2 * d);
    vec3 ink = mix(vec3(0.018, 0.18, 0.87), vec3(1.08, 0.09, 0.21), a);
    vec3 light = mix(vec3(0.07, 1.09, 1.0), vec3(1.23, 0.62, 0.15), a);
    vec3 base = vec3(0.009, 0.013, 0.038);
    base += ink * exp(-2.2 * abs(d)) + light * exp(-9.0 * abs(d - 0.18));
    float line = abs(fract(7.0 * d) - 0.5);
    base += (0.12 + 0.25 * ink) * (1.0 - smoothstep(0.0, 0.045, line));
    return vec4(base, 1.0);
""", phase=0.)

GLASS = glass(bevel=26., frost=0.09)
SHADOW = shadow(offset=(0., 10.), blur=20., strength=0.33, reach=36)

WHITE = (1., 1., 1.)
INK = (0.035, 0.052, 0.12, 0.78)


@gui(min_width=238, min_height=180)
def lens(input_value: str, width=0., height=0., blur=0., bend=28., zoom=1., draw_state=None):
    dl = imgui.get_window_draw_list()
    with style(effect=[SHADOW, GLASS(blur=blur, bend=bend, zoom=zoom)]):
        dl.add_rect_filled(0, 0, width, height, (0.59, 0.76, 0.98), 28.)
    dl.add_rect(0, 0, width, height, (1., 1., 1., 0.42), 28.)
    dl.add_rect_filled(15, 14, 131, 44, INK, 15.)
    dl.add_text(29, 19, WHITE, input_value)
    dl.add_rect_filled(14, height - 103, width - 14, height - 14, INK, 16.)
    imgui.push_item_width(width - 126)
    for i, (label, value, low, high, fmt) in enumerate((
            ('Blur', blur, 0., 36., '%.1f px'),
            ('Bend', bend, -80., 80., '%.0f px'),
            ('Zoom', zoom, 0.5, 3., '%.2fx'))):
        imgui.set_cursor_pos((32, height - 96 + i * 25))
        edited, value = imgui.slider_float(label, value, low, high, fmt)
        if edited:
            setattr(draw_state, label.lower(), value)
    imgui.pop_item_width()


if __name__ == '__main__':
    @os_window(name='Glass windows', width=1080, height=704, app_id='meltygui-glass-windows')
    def glass_windows(width=0., height=0., phase=0., original=False, draw_state=None):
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
        imgui.set_cursor_pos((326, 18))
        changed, original = imgui.checkbox('Isolated windows', original)
        if changed:
            draw_state.original = original
        # This demo has its own process. Compare the original per-view textures live.
        toggles.Rust.auto_cache = not original
        dl.add_text(max(520, width - 350), 18, WHITE, 'Left drag to move    Right drag to resize')
        lens('01   Frost', key='frost', melty_window=True, content_offset=(0, 0),
             initial=dict(left=110, top=119, width=430, height=326, blur=14., bend=8.))
        lens('02   Prism', key='prism', melty_window=True, content_offset=(0, 0),
             initial=dict(left=530, top=235, width=430, height=350, zoom=1.45))
