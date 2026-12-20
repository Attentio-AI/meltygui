"""Effect previews for the selected Style Studio layer."""
from types import ModuleType

from meltygui import effects, gui, imgui, style
from meltygui.rust import draw_button

WHITE = (1., 1., 1.)
FACE = (0.43, 0.54, 0.77)
ACCENT = (0.22, 0.87, 1.05)


def library(document, run):
    module = ModuleType("studio_effects")
    module.__file__ = document.path
    run(module, document)
    for name in effects.__all__:
        if not isinstance(getattr(module, name), type(effects.glass)):
            raise TypeError(f"{name} must be an effect")
    return module


def parameters(look):
    values = {name: v[0] if len(v) == 1 else v for name, v in look.values.items()}
    if look.reach is not None:
        values["reach"] = look.reach
    return values


def pattern(draw, width, height, phase):
    from glass_windows import SILK
    with style(effect=SILK(phase=phase)):
        draw.add_rect_filled(0, 0, width, height, WHITE)
    for x in range(24, int(width), 52):
        draw.add_line(x, 0, x, height, (1., 1., 1., 0.24))


@gui(height=128)
def swatch(input_value: bool, label, look, selected=False, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    edge = height - 34
    draw.add_rect_filled_multicolor(0, 0, width, edge, (0.07, 0.18, 0.40), (0.33, 0.20, 0.56),
                                    (0.96, 0.43, 0.36), (0.09, 0.73, 0.84))
    radius = min(32., width * .2)
    draw.add_circle_filled(width * .25, 35, radius, (1.15, 0.52, 0.22), 48)
    draw.add_circle_filled(width * .75, 60, radius, (0.13, 0.88, 1.05), 48)
    for x in range(8, int(width), 16):
        draw.add_line(x - 20, edge, x + 20, 0, (1., 1., 1., 0.5), 1.5)
    with style(effect=look):
        draw.add_rect_filled(.18 * width, 16, .82 * width, edge - 16, (0.18, 0.24, 0.40), 15)
    draw.add_rect_filled(0, edge, width, height, (0.10, 0.17, 0.24) if selected else (0.075, 0.09, 0.13))
    pressed = imgui.invisible_button("sample", width, edge)
    hot = imgui.is_item_hovered()
    imgui.set_cursor_pos((8, edge + 7))
    changed, enabled = imgui.checkbox(label, input_value)
    if selected or hot:
        draw.add_rect(1, 1, width - 1, height - 1, ACCENT if selected else WHITE, thickness=2.)
    return pressed or changed, pressed or enabled


@gui
def sample(input_value: str, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, FACE, 24)
    draw.add_text(24, 20, WHITE, input_value)


@gui
def backdrop(input_value: bool, phase=0., width=0., height=0., draw_state=None):
    draw = imgui.get_window_draw_list()
    pattern(draw, width, height, phase)
    if input_value:
        for x in range(24, int(width) - 38, 52):
            draw.add_text(x + 5, height * 0.48, WHITE, str(x))
        imgui.set_cursor_pos((20, 18))
        imgui.set_next_item_width(width - 120)
        changed, value = imgui.slider_float("Pattern", phase, -6.28, 6.28, "%.2f")
        if changed:
            draw_state.phase = value
    else:
        draw.add_rect_filled(0, 0, width, height, (0.04, 0.06, 0.12, 0.52))


@gui
def samples(input_value: str, layer, revision=0, width=0., strength=0.35, radius=8., draw_state=None):
    from style_controls import shaders

    glass, fx = layer.glass, layer.effects
    enabled = {"glass": glass.enabled, "shadow": bool(fx.shadow), "blur": bool(fx.backdrop_blur)}
    looks = {"glass": glass.effect(), "shadow": fx.shade(fx.shadow or strength),
             "blur": shaders.blur(radius=fx.backdrop_blur or radius)}
    changed, selected = False, input_value
    for index, (name, look) in enumerate(looks.items()):
        if index:
            imgui.same_line(spacing=4)
        hit, active = swatch(enabled[name], label=name.title(), look=look, selected=selected == name,
                             key=name, width=(width - 8) / 3)
        if hit:
            selected = name
            enabled[name] = active
            changed = True

    for index, action in enumerate(("Solo", "First", "Last", "Reset " + selected)):
        if index:
            imgui.same_line()
        if draw_button(action, key=index, width=None, height=32)[0]:
            changed = True
            if action == "Solo":
                enabled = {name: name == selected for name in looks}
            elif action in ("First", "Last"):
                enabled[selected] = True
                if selected != "shadow":
                    fx.blur_last = (selected == "blur") == (action == "Last")
            elif selected == "glass":
                layer.glass = type(glass)()
            elif selected == "blur":
                fx.backdrop_blur = radius = draw_state.radius = 8.
            else:
                fx.shadow = strength = draw_state.strength = 0.35
                fx.shift, fx.drop, fx.blur, fx.reach, fx.shadow_tint = 0., 6., 12., 32., (0., 0., 0.)

    if changed:
        layer.enabled = True
        layer.glass.enabled = enabled["glass"]
        if fx.shadow:
            draw_state.strength = fx.shadow
        if fx.backdrop_blur:
            draw_state.radius = fx.backdrop_blur
        fx.shadow = (fx.shadow or strength) if enabled["shadow"] else 0.
        fx.backdrop_blur = (fx.backdrop_blur or radius) if enabled["blur"] else 0.
    return changed, selected
