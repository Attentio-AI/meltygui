"""Each amplitude feeds a square. Click an equation to isolate it or ± to flip its input."""

if __name__ == "__main__":
    import os
    from pathlib import Path

    for kind in ("CACHE", "CONFIG", "DATA", "STATE"):
        home = Path(__file__).resolve().parents[1] / ".essential" / "squares" / kind
        os.environ.setdefault(f"XDG_{kind}_HOME", str(home))

from meltygui import columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_int, draw_tabs

if __package__:
    from .color_pairs import label, published, shown
else:
    from color_pairs import label, published, shown


WHITE = (.85, .9, 1.)
DIM = (.37, .46, .58)
COLORS = {"Bass": (.24, .59, 1.15), "Keys": (.97, .31, .58), "Drums": (.09, .88, .63),
          "Guitar": (1.12, .59, .17), "Vocals": (.65, .41, 1.07)}
START = {"Bass": -2, "Keys": 2, "Drums": -3, "Guitar": 1, "Vocals": 4}
ORDERS = ("Inputs", "Power")
TOP = 54.


@gui
def levels(input_value: dict, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    label(draw, width / 2, 26, WHITE, "Amplitude")
    changed = False
    step = (height - TOP) / max(1, len(input_value))
    for i, (name, x) in enumerate(input_value.items()):
        y = TOP + (i + .5) * step
        label(draw, 47, y, WHITE, name)
        edit, input_value[name] = draw_int(x, name=name, left=92., top=y - 17., width=width - 100., height=34.)
        changed |= edit
    return changed, input_value


@gui(listen=())
def meter(input_value: int, name="", peak=1, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0., 0., width, height, (.022, .037, .055), 6.)
    draw.add_text(10., 6., WHITE, name)
    value = str(input_value)
    draw.add_text(max(width - 10 - imgui.calc_text_size(value).x, width * .5), 6., WHITE, value)
    for i in range(20):
        color = (.06, .09, .12) if i >= 20 * input_value / peak else (.15, .79, .65)
        x = 10. + i * (width - 20.) / 20
        draw.add_rect_filled(x, 30., x + (width - 20.) / 20 - 2., height - 7., color, 1.)


@gui
def ranking(input_value: dict, width=0., height=0.):
    label(imgui.get_window_draw_list(), width / 2, 26, WHITE, "Power")
    order = sorted(input_value, key=lambda k: (input_value[k], k), reverse=True)
    step = (height - TOP) / max(1, len(order))
    peak = max(1, max(input_value.values(), default=0))
    for i, name in enumerate(order):
        h = min(63., step - 8.)
        meter(input_value[name], name=name, peak=peak, left=8., top=TOP + (i + .5) * step - h / 2,
              width=width - 16., height=h)


def centers(value, cache):
    return {name: y + h / 2 for name, (_, y, _, h) in shown(value, cache)}


def wire(draw, x, a, end, b, color):
    mid = (x + end) / 2
    for ink, size in (((.005, .008, .016), 9.), (color, 3.)):
        draw.add_bezier_cubic(x, a, mid, a, mid, b, end, b, ink, size)


@gui
def equations(input_value: dict, amps: dict, power: dict, width=0., height=0., cache=None):
    """Locate both ends independently, then choose which equations to show and where."""
    mode = input_value.get("mode", "Power")
    solo = input_value.get("solo")
    changed, mode = draw_tabs(mode, options=ORDERS, left=10., top=10., height=32.)
    if changed:
        input_value["mode"] = mode
    draw = imgui.get_window_draw_list()
    left, right = centers(amps, cache), centers(power, cache)
    size = min(188., width * .68)
    for name, x in amps.items():
        if name not in left or name not in right or (solo and name != solo):
            continue
        y = left[name] if mode == "Inputs" else right[name]
        if solo:
            y = (height + TOP) / 2
        color = COLORS[name]
        wire(draw, size, y, width, right[name], color)
        draw.add_line(0., y, 12., y, color, 3.)
        draw.add_rect(11., y - 20., size + 1., y + 20., color, 6., 0, 2.)
        text = f"{name}   ({x})² = {power[name]}"
        if draw_button(text, name=name, left=13., top=y - 18., width=size - 14., height=36.)[0]:
            input_value["solo"] = None if solo else name
            changed = True
    published(input_value, cache)
    return changed, input_value


@gui
def polarity(input_value: dict, routes: dict, width=0., cache=None):
    """Only visible equations get a switch. Their locations come from the third view."""
    draw = imgui.get_window_draw_list()
    label(draw, width / 2, 26, DIM, "Flip sign")
    sources = centers(input_value, cache)
    changed = False
    for name, y in centers(routes, cache).items():
        if name not in sources:
            continue
        wire(draw, 0., sources[name], width - 40., y, COLORS[name])
        draw.add_line(width - 40., y, width, y, COLORS[name], 3.)
        if draw_button("±", key=name, left=width - 42., top=y - 15., width=34., height=30.)[0]:
            x = input_value[name]
            input_value[name] = -x
            changed |= x != 0
    return changed, input_value


def squares(values):
    result = {}
    for name, x in values.items():
        y = x * x
        result[name] = y
    return result


@gui
def patch(draw_state, amps: dict, routes: dict, split: list):
    if not amps:
        amps.update(START)
    with columns(("inputs", "switches", "links", "outputs"), padding=0, sizes=split or (205, 198, 342, 230),
                 mins=(156, 100, 236, 158)) as panes:
        with panes.cell("inputs"):
            levels(amps)
        power = squares(amps)
        with panes.cell("outputs"):
            ranking(power)
        with panes.cell("links"):
            equations(routes, amps, power)
        with panes.cell("switches"):
            polarity(amps, routes)
        split[:] = panes.sizes()


if __name__ == "__main__":
    @os_window(name="Signal power", app_id="meltygui-relate-squares", width=965, height=525)
    def signal_power():
        patch()
