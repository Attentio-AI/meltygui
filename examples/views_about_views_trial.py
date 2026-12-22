"""Envelopes: what was planned, what was spent, and two views about those views.

Drag or type any amount. `leftover` joins the two amounts of one envelope, `alarm` reads `leftover`
next to `spent`. Drag the dividers or resize the window and both stay lined up.
"""
from meltygui import columns, gui, imgui, os_window, save, shown
from meltygui.rust import draw_float

INK, FINE, OVER = (0.85, 0.87, 0.9, 1.0), (0.2, 0.75, 0.5, 0.35), (1.6, 0.35, 0.2, 0.5)
CAPTION = 64


@save
class Envelopes:
    plan = {"rent": 90.0, "food": 45.0, "fun": 25.0, "bus": 12.0}
    spent = {"bus": 20.0, "fun": 18.0, "rent": 90.0, "food": 60.0}


@gui
def plan(input_value: dict):
    changed = False
    for name in input_value:
        imgui.text(name)
        imgui.same_line(CAPTION)
        edited, value = draw_float(input_value[name], key=name)
        if edited:
            input_value[name], changed = value, True
    return changed, input_value


@gui
def spent(input_value: dict):
    """An envelope is as tall as what came out of it."""
    changed = False
    for name in input_value:
        tall = 20 + max(input_value[name], 0.0)
        edited, value = draw_float(input_value[name], key=name, height=tall)
        if edited:
            input_value[name], changed = value, True
    return changed, input_value


@gui
def leftover(before, after, width=0.0):
    before, after = shown(before), shown(after)
    draw = imgui.get_window_draw_list()
    pairs = [(name, a, after.parts[name]) for name, a in before.parts.items() if name in after.parts]
    for name, a, b in pairs:        # ribbons first, so none covers an amount
        draw.add_quad_filled(a.rect.right, a.rect.top, b.rect.left, b.rect.top,
                             b.rect.left, b.rect.bottom, a.rect.right, a.rect.bottom,
                             OVER if a.value < b.value else FINE)
    for name, a, b in pairs:
        draw_float(a.value - b.value, editable=False, key=name,
                   left=width - 64, top=b.rect.center[1] - 10, width=60, height=20)


@gui
def alarm(rest, amounts, width=0.0):
    rest, amounts = shown(rest), shown(amounts)
    draw = imgui.get_window_draw_list()
    for name, left in rest.parts.items():
        box = amounts.parts[name].rect
        if left.value < 0:
            draw.add_rect_filled(0, box.top, width, box.bottom, OVER, 4)
            draw.add_text(8, box.center[1] - 8, INK, f"{name} over by {-left.value:.1f}")


@os_window(name="Envelopes", app_id="meltygui-views-about-views-trial", width=900, height=420)
def app(split: list):
    with columns(("plan", "leftover", "spent", "alarm"), sizes=split or None, padding=8) as panes:
        with panes.cell("plan"):
            plan(Envelopes.plan)
        with panes.cell("spent"):
            spent(Envelopes.spent)
        with panes.cell("leftover"):
            leftover(plan, spent)
        with panes.cell("alarm"):
            alarm(leftover, spent)
        split[:] = panes.sizes()
