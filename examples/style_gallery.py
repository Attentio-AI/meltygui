"""Style Studio's live samples and parameters for meltygui.effects."""
from types import ModuleType

from meltygui import Source, effects, gui, imgui, rows, style
from meltygui.model.tree_model import Code
from meltygui.rust import draw_any, draw_button

NAMES = tuple(effects.__all__)
WHITE = (1., 1., 1.)
FACE = (0.43, 0.54, 0.77)
ACCENT = (0.22, 0.87, 1.05)


def parameters(look):
    values = {name: v[0] if len(v) == 1 else v for name, v in look.values.items()}
    if look.reach is not None:
        values["reach"] = look.reach
    return values


class Gallery:
    def __init__(self, document):
        self.source = document
        self.original = Source(effects)
        self.original.file.ready(reading=True)
        self.stack = ()
        self.set_library(effects)

    def set_library(self, module):
        looks = {name: getattr(module, name) for name in NAMES}
        fields = {name: parameters(look) for name, look in looks.items()}
        self.looks, self.fields = looks, fields

    def active(self, desk):
        stack = () if desk.bypass else tuple(self.looks[name] for name in desk.stack)
        if stack != self.stack:
            self.stack = stack
        return self.stack

    def run(self, compile_module):
        library = ModuleType("studio_effects")
        library.__file__ = self.source.path
        compile_module(library, self.source)
        self.set_library(library)

    def tune(self, name):
        values = self.fields[name]
        if "reach" in values:
            values["reach"] = max(0., values["reach"])
        old = self.looks[name]
        try:
            new = old(**values)
            for key, previous in parameters(old).items():
                if previous != values[key]:
                    self.source.tree[name][key] = values[key]
        except (KeyError, TypeError, ValueError):
            self.fields[name] = parameters(old)
            raise
        self.looks[name] = new

    def reset(self, name):
        self.source.tree[name] = Code(self.original.tree[name].text)
        self.looks[name] = getattr(effects, name)
        self.fields[name] = parameters(self.looks[name])


def pattern(draw, width, height, phase):
    from glass_windows import SILK
    with style(effect=SILK(phase=phase)):
        draw.add_rect_filled(0, 0, width, height, WHITE)
    for x in range(24, int(width), 52):
        draw.add_line(x, 0, x, height, (1., 1., 1., 0.24))


@gui(height=116)
def swatch(input_value: bool, label, look, selected=False, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    wide = width - 146
    draw.add_rect_filled_multicolor(0, 0, wide, height, (0.07, 0.18, 0.40), (0.33, 0.20, 0.56),
                                    (0.96, 0.43, 0.36), (0.09, 0.73, 0.84))
    draw.add_circle_filled(wide * 0.24, 43, 38, (1.15, 0.52, 0.22), 48)
    draw.add_circle_filled(wide * 0.74, 72, 42, (0.13, 0.88, 1.05), 48)
    for x in range(8, int(wide), 16):
        draw.add_line(x - 20, height, x + 20, 0, (1., 1., 1., 0.5), 1.5)
    with style(effect=look):
        draw.add_rect_filled(0.18 * wide, 18, 0.82 * wide, height - 18, (0.18, 0.24, 0.40), 18)
    draw.add_rect_filled(wide, 0, width, height, (0.10, 0.17, 0.24) if selected else (0.075, 0.09, 0.13))
    draw.add_text(wide + 16, 25, ACCENT if selected else WHITE, label)
    pressed = imgui.invisible_button("sample", wide, height)
    hot = imgui.is_item_hovered()
    imgui.set_cursor_pos((wide, 0))
    pressed |= imgui.invisible_button("title", width - wide, 55)
    hot |= imgui.is_item_hovered()
    imgui.set_cursor_pos((wide + 16, 61))
    changed, enabled = imgui.checkbox("In stack", input_value)
    if selected or hot:
        draw.add_rect(1, 1, width - 1, height - 1, ACCENT if selected else WHITE, thickness=2.)
    return pressed or changed, pressed or enabled


@gui
def sample(input_value: tuple, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    with style(effect=input_value):
        draw.add_rect_filled(0, 0, width, height, FACE, 30)
    draw.add_rect(0, 0, width, height, (1., 1., 1., 0.45), 30)
    draw.add_text(24, 20, WHITE, "MeltyGUI")


@gui
def preview(input_value: tuple, view, data, phase=0., width=0., height=0., draw_state=None):
    draw = imgui.get_window_draw_list()
    pattern(draw, width, height, phase)
    if view is None:
        for x in range(24, int(width) - 38, 52):
            draw.add_text(x + 5, height * 0.48, WHITE, str(x))
        imgui.set_cursor_pos((20, 18))
        imgui.set_next_item_width(width - 120)
        changed, value = imgui.slider_float("Pattern", phase, -6.28, 6.28, "%.2f")
        if changed:
            draw_state.phase = value
        sample(input_value, melty_window=True, content_offset=(0, 0),
               initial=dict(left=width * 0.12, top=height * 0.29, width=width * 0.76, height=height * 0.38))
    else:
        draw.add_rect_filled(0, 0, width, height, (0.04, 0.06, 0.12, 0.52))
        with style(effect=input_value, inside={object: style(effect=input_value)}):
            view(data)


@gui
def stack_bar(input_value: bool, label):
    pressed, _ = draw_button("Apply" if input_value else "Bypass", width=84, height=32)
    imgui.set_cursor_pos((96, 6))
    imgui.text(label)
    return pressed, not input_value if pressed else input_value


@gui
def actions(input_value: str):
    action = None
    for index, name in enumerate(("Solo", "First", "Last", "Reset " + input_value)):
        if index:
            imgui.same_line()
        if draw_button(name, key=index, height=32, width=None)[0]:
            action = name
    return action is not None, action or input_value


def controls(gallery, desk):
    with rows(("Stack", *NAMES, "Edit", "Parameters"), fixed=(40, *((120,) * len(NAMES)), 40, None),
              key="gallery", padding=0) as parts:
        with parts.cell("Stack"):
            label = " + ".join(s.title() for s in desk.stack) or "No effects"
            changed, desk.bypass = stack_bar(desk.bypass, label=label)
        locate = False
        for name in NAMES:
            with parts.cell(name):
                hit, enabled = swatch(name in desk.stack, label=name.title(), look=gallery.looks[name],
                                      selected=desk.effect == name, key=name)
                if hit:
                    desk.effect = name
                    if enabled and name not in desk.stack:
                        desk.stack.append(name)
                    elif not enabled and name in desk.stack:
                        desk.stack.remove(name)
                    desk.bypass = False
                    locate = changed = True

        with parts.cell("Edit"):
            pressed, action = actions(desk.effect)
            if pressed:
                rest = [s for s in desk.stack if s != desk.effect]
                if action == "Solo":
                    desk.stack = [desk.effect]
                elif action == "First":
                    desk.stack = [desk.effect, *rest]
                elif action == "Last":
                    desk.stack = [*rest, desk.effect]
                else:
                    gallery.reset(desk.effect)
                desk.bypass = False
                changed = True
        with parts.cell("Parameters"):
            edited, _ = draw_any(gallery.fields[desk.effect], key=desk.effect, expand=2)
            if edited:
                gallery.tune(desk.effect)
                changed = True
    return changed, locate
