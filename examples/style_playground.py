"""Feel relative styling: three presets, a second layer and the original beside them.

    .venv/bin/python examples/style_playground.py

Pick a preset and drag its fields in the inspector. Each preset is a class
below and keeps its edits in this file. Layer adds a second style on top.
Original bypasses both. Beside keeps the original next to the styled
preview. Add a field to a class to get its control.
The caller is style_playground() at the bottom.
"""
from meltygui import Source, columns, gui, imgui, os_window, rows, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_float


@save(to_code=True)
class Compact:
    font_size = -3
    weight = -100
    background = (0.02, 0.03, 0.05)
    radius = -4
    margin = -1


@save(to_code=True)
class Glow:
    font_size = 2
    weight = 200
    background = (0.3, 0.16, -0.04)
    radius = 10
    margin = 4


@save(to_code=True)
class Dusk:
    font_size = 0
    weight = -200
    background = (0.12, 0.04, 0.18)
    radius = 3
    margin = 2


@save(to_code=True)
class Layer:
    font_size = 1
    weight = 100
    background = (0.0, 0.05, 0.08)
    radius = 6
    margin = 1


PRESETS = {"Compact": Compact, "Glow": Glow, "Dusk": Dusk}
# One Source per class: draw_any edits the class and its literals above.
SOURCES = {name: Source(preset) for name, preset in PRESETS.items()}
LAYER = Source(Layer)
TABS = ("Collection", "Cards")
# Lever: the selected tab's offset from the button colour.
PICKED = (0.03, 0.27, 0.30)
# Levers: the card face, its inset, its corners and the space between two.
CARD = (0.13, 0.16, 0.21, 1.0)
PAD = 12.0
ROUND = 6.0
GAP = 8.0
# Lever: the height of the tab row above the preview.
BAR = 34


@save
class Playground:
    options = {"preset": "Dusk", "layer": False, "original": False, "beside": False, "tab": "Collection"}
    split = []  # noqa: RUF012 - @save keeps these lists on the class.
    pair = []  # noqa: RUF012
    shot = {
        "Scene": "Blue hour",
        "Camera": {"Aperture": 2.8, "Focus": {"Tracking": True, "Distance": 4.25}},
        "Grade": {"Exposure": 0.65, "Tint": (0.15, 0.62, 1.4)}
    }
    cards = {
        "Render": {"on": True, "amount": 0.6, "runs": 0},
        "Export": {"on": False, "amount": 0.25, "runs": 0},
        "Review": {"on": True, "amount": 1.5, "runs": 0}
    }


@gui(height=None)
def tabs(input_value: str, choices=()):
    value = input_value
    for i, choice in enumerate(choices):
        if i:
            imgui.same_line()
        with style(background=PICKED) if choice == input_value else style():
            pressed, _ = draw_button(choice, key=choice, width=None)
        if pressed:
            value = choice
    return value != input_value, value


@gui(scroll=True)
def controls(input_value: dict):
    options = input_value
    changed, options["preset"] = tabs(options["preset"], choices=tuple(PRESETS), name="preset")
    imgui.dummy(0.0, 6.0)
    draw_any(SOURCES[options["preset"]], key=options["preset"], height=None)

    for field in ("layer", "original", "beside"):
        imgui.dummy(0.0, 10.0)
        imgui.text(field.capitalize())
        imgui.same_line(90)
        flipped, options[field] = draw_bool(options[field], key=field, width=80)
        if flipped:
            changed = True
        if field == "layer" and options["layer"]:
            draw_any(LAYER, name="layer fields", height=None)
    return changed, options


@gui(height=None)
def card(input_value: dict, title="", tall=0.0, width=0.0, draw_state=None, cache=None):
    job = input_value
    # The face is a fill of its own so radius and background reach it. Its height is last frame's.
    imgui.get_window_draw_list().add_rect_filled(0.0, 0.0, width, tall, CARD, ROUND)
    imgui.dummy(0.0, PAD)
    imgui.indent(PAD)
    imgui.text(title)
    flipped, job["on"] = draw_bool(job["on"], width=80)
    dragged, job["amount"] = draw_float(job["amount"], width=width - 2.0 * PAD)
    pressed, _ = draw_button("Run", width=None)
    if pressed:
        job["runs"] += 1
    imgui.same_line()
    imgui.text(f"{job['runs']} runs")
    imgui.unindent(PAD)
    imgui.dummy(0.0, PAD)
    bottom = imgui.get_cursor_pos_y()
    if bottom != tall:
        draw_state.tall = bottom
        cache.wake_next(cache.current)
    return flipped or dragged or pressed, job


@gui(scroll=True)
def cards(input_value: dict):
    changed = False
    for i, (title, job) in enumerate(input_value.items()):
        if i:
            imgui.dummy(0.0, GAP)
        edited, _ = card(job, title=title, key=title)
        if edited:
            changed = True
    return changed, input_value


@gui
def preview(input_value: dict, tab="Collection"):
    if tab == "Cards":
        return cards(input_value)
    return draw_any(input_value, name="shot", expand=3)


@os_window(name="Style playground", width=1080, height=640)
def style_playground():
    options = Playground.options
    tab = options["tab"]
    model = Playground.shot
    if tab == "Cards":
        model = Playground.cards
    look = style()
    layer = style()
    if not options["original"]:
        look = style(PRESETS[options["preset"]])
        if options["layer"]:
            layer = style(Layer)
    with columns(("Style", "Preview"), sizes=Playground.split or None, mins=260) as panes:
        with panes.cell("Style"):
            controls(options)
        with panes.cell("Preview"):
            with rows(("tabs", "view"), fixed=(BAR, None), padding=0) as stack:
                with stack.cell("tabs"):
                    _, options["tab"] = tabs(tab, choices=TABS, name="tab")
                with stack.cell("view"):
                    if options["beside"]:
                        # The original shares the model, so an edit on either side shows on both.
                        with columns(("styled", "plain"), key="beside", sizes=Playground.pair or None, padding=0) as pair:
                            with pair.cell("styled"), look, layer:
                                preview(model, tab=tab, name="styled")
                            with pair.cell("plain"):
                                preview(model, tab=tab, name="plain")
                            Playground.pair[:] = pair.sizes()
                    else:
                        with look, layer:
                            preview(model, tab=tab, name="styled")
        Playground.split[:] = panes.sizes()
