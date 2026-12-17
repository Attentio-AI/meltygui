"""Open with .venv/bin/python examples/style_walk.py in either Essential style worktree.
The same lessons run in both. Each copy keeps its own session below .essential.
"""
import os
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT.name == "meltygui-style-layer-flow-essential"
ENGINE = "Layer Flow" if FLOW else "R2B"
HOME = ROOT / ".essential" / "style-walk" / ("review" if os.getenv("STYLE_REVIEW") else "local")
for key, directory in (("HOME", "home"), ("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                       ("XDG_CACHE_HOME", "cache"), ("XDG_STATE_HOME", "state"), ("TMPDIR", "tmp")):
    folder = HOME / directory
    folder.mkdir(exist_ok=True, parents=True)
    os.environ[key] = str(folder)
os.environ["MELTY_STYLE"] = "layers"

import meltygui
from meltygui import Source, gui, imgui, os_window, save, style
from meltygui.core.rendering import _gui_native
from meltygui.rust import draw_button, draw_editor


def identify():
    engine = "layers" if FLOW else "relative_style"
    paths = (meltygui.__file__, imgui.core.__file__, _gui_native.__file__)
    print(ENGINE, style.__module__, *paths, sep="\n", flush=True)
    if (not all(Path(p).resolve().is_relative_to(ROOT) for p in paths)
            or not Path(paths[1]).resolve().is_relative_to(ROOT / ".venv")
            or style.__module__ != "meltygui.core.styling." + engine):
        raise RuntimeError(f"Use {ROOT}/.venv/bin/python for this experiment.")


PAGES = ("Text size", "Spacing", "Clicks", "Color", "Wrapping")
ACTION = (0.04, 0.29, 0.25)
MINT = (0.40, 0.93, 0.78)
GOLD = (1.0, 0.75, 0.43)
FAINT = (0.65, 0.73, 0.82)
ACCENT = MINT if FLOW else (0.62, 0.76, 1.0)
NAMES = ("Estuary", "Canopy", "Solstice", "Dusk", "Orchid", "Horizon", "Canyon", "Cascade", "Prairie", "Glacier")
FACES = (0xff59452e, 0xff685137, 0xff78593b, 0xff624233, 0xff6b4b40,
         0xff675137, 0xff65553c, 0xff74543f, 0xff694432, 0xff50564a)
ALL = tuple(range(len(NAMES)))
DEFAULTS = ((2, None), (0, 0, False), (ALL[::-1], -12, None, (0,) * len(ALL)), (True, 0), (None, True))


@save(HOME / "walk.pkl")
class Walk:
    page = 0
    adjust = False
    python = False
    lessons: ClassVar[list] = list(DEFAULTS)


@lru_cache(maxsize=12)
def snippet(body):
    return Source(body, "rule.py")


def rule(body):
    if Walk.python:
        imgui.dummy(0, 10)
        draw_editor(snippet(body), key=body, editable=False, line_numbers=False, widgets=False,
                    scopes=False, complete=False, errors=(), imports={}, marks={}, height=24 * (body.count("\n") + 1) + 14)


def guide(question, hint):
    imgui.dummy(0, 20)
    with style(font_size=lambda: 26):
        imgui.text_wrapped(question)
    imgui.dummy(0, 4)
    imgui.text_wrapped(hint)
    imgui.dummy(0, 16)


def details():
    imgui.dummy(0, 18)
    imgui.separator()
    imgui.dummy(0, 8)
    if draw_button("Hide controls" if Walk.adjust else "More controls", width=144, height=30, name="controls")[0]:
        Walk.adjust = not Walk.adjust
    imgui.same_line(spacing=10)
    if draw_button("Hide Python" if Walk.python else "Show Python", width=130, height=30, name="code")[0]:
        Walk.python = not Walk.python
    imgui.dummy(0, 8)
    return Walk.adjust


def choices(labels, current):
    for i, label in enumerate(labels):
        if i:
            imgui.same_line(spacing=8)
        with style(background=(0.02, 0.20, 0.18)) if i == current else nullcontext():
            if draw_button(label, width=None, height=32, key=label)[0]:
                current = i
    return current


def slider(label, value, low, high, width=250):
    imgui.set_next_item_width(width)
    fmt = "%+d" if low < 0 else "%d px"
    return imgui.slider_int(label, value, low, high, fmt, imgui.SLIDER_FLAGS_ALWAYS_CLAMP)[1]


def type_layers(lift):
    base = style(font_size=[lambda: 24, lambda: 16])
    outer = style(font_size=[lambda: 24 + lift, lambda parent, delta: parent + delta])
    return base, outer


@gui(height=None)
def caption(input_value: str, goal: int):
    size = imgui.get_font_size()
    if input_value == "Second":
        imgui.text_colored(f"Second caption     {size:g} pt", *FAINT)
    else:
        note = "    (unchanged)" if input_value == "Zero" else ""
        if size != goal:
            note = f"    (expected {goal} pt)"
        imgui.text_colored(f"First caption          {size:g} pt{note}", *(MINT if size == goal else GOLD))


@gui(height=None)
def specimen(input_value: int, local):
    base, outer = type_layers(input_value)
    with base, outer:
        imgui.text(f"Northern light    {imgui.get_font_size():g} pt")
        imgui.dummy(0, 6)
        with style(font_size=local) if local is not None else nullcontext():
            caption("Zero" if local == 0 else "First", 16 + input_value + (local or 0), name="edited")
        caption("Second", 16 + input_value, name="reference")


def typography(lift, local):
    guide("What happens if you add zero?", "The first caption should stay the same size as the second.")
    with style(background=ACTION):
        if draw_button("Add 0 pt to the first caption" if local is None else "Remove the edit",
                       name="edit", width=248, height=40)[0]:
            local = 0 if local is None else None
    imgui.dummy(0, 20)
    specimen(lift, local)
    if details():
        lift = slider("Change both sizes", lift, -4, 10)
        imgui.dummy(0, 6)
        values = (None, 0, 2)
        local = values[choices(("No edit", "Add 0 pt", "Add 2 pt"), values.index(local))]
        imgui.dummy(0, 6)
        imgui.text_wrapped(f"The heading starts at 24 pt and the caption at 16 pt. After {lift:+d} pt, the caption should still be 8 pt smaller before its own edit.")
    rule("base = style(font_size=[lambda: 24, lambda: 16])\n"
         "outer = style(font_size=[lambda: 24 + lift,\n"
         "                         lambda parent, delta: parent + delta])\n"
         "with base, outer:\n"
         "    with style(font_size=local):  # skip for No edit\n"
         "        caption('Zero' if local == 0 else 'First', goal)")
    return lift, local


@gui(height=None)
def pair(input_value: int, shift: int, erase: bool, show: bool):
    clear = style(margin=lambda parent, delta: (parent + delta) * (1, 1, 0, 0))
    double = style(margin=lambda parent, delta: (parent + delta) * (2, 2, 1, 1))
    move = style(margin=lambda parent, delta: parent + delta + (shift, shift, 0, 0))
    cut = style(margin=lambda parent, delta: (parent + delta) * (0, 0, 1, 1))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (12, 12))
    with clear if input_value else nullcontext(), double if input_value == 2 else nullcontext(), move, cut if erase else nullcontext():
        imgui.push_style_color(imgui.COLOR_BUTTON, 0.19, 0.33, 0.51)
        imgui.button("A", 144, 44)
        imgui.pop_style_color()
        origin = imgui.get_item_rect_min()
        edge = imgui.get_item_rect_max()
        imgui.same_line()
        imgui.push_style_color(imgui.COLOR_BUTTON, 0.08, 0.46, 0.42)
        imgui.button("B", 144, 44)
        across = imgui.get_item_rect_min().x - edge.x
        imgui.button("C", 144, 44)
        down = imgui.get_item_rect_min().y - edge.y
        imgui.pop_style_color()
    imgui.pop_style_var()
    imgui.set_cursor_pos((0, 145))
    if across == down:
        label = f"{-across:g} px overlap" if across < 0 else f"{across:g} px gap"
        imgui.text_colored(label if across else "The edges touch", *MINT)
    else:
        imgui.text_colored(f"Horizontal gap {across:g} px     Vertical gap {down:g} px", *GOLD)
    if show:
        imgui.text_colored(f"A starts at ({origin.x:g}, {origin.y:g})", *FAINT)


def spacing(stage, shift, erase):
    guide("Who owns the gap?", "Watch the blue button as you give the whole gap to green.")
    steps = ("Remove blue's share", "Double green's share", "Remove green's share")
    with style(background=ACTION):
        if draw_button("Start again" if erase else steps[stage], name="share", width=248, height=40)[0]:
            if erase:
                stage, shift, erase = DEFAULTS[1]
            elif stage < 2:
                stage += 1
            else:
                erase = True
    imgui.dummy(0, 16)
    pair(stage, shift, erase, Walk.adjust)
    blue = 6 if stage == 0 else 0
    green = 0 if erase else (12 if stage == 2 else 6) + shift
    if stage == 2 and not shift and not erase:
        imgui.text("Same gap as before. Now green owns all 12 px.")
    else:
        imgui.text(f"Blue share    {blue} px       Green share    {green} px")
    if details():
        stage = choices(("Both halves", "Green only", "Double green"), stage)
        imgui.dummy(0, 6)
        shift = slider("Move green", shift, -28, 16)
        _, erase = imgui.checkbox("Remove green last", erase)
        imgui.text_wrapped("Try Both halves and Double green with the slider at zero. Both give 12 px. Remove green to see which one leaves a gap.")
    rule("clear  = style(margin=lambda parent, delta:\n"
         "    (parent + delta) * (1, 1, 0, 0))\n"
         "double = style(margin=lambda parent, delta:\n"
         "    (parent + delta) * (2, 2, 1, 1))\n"
         "move   = style(margin=lambda parent, delta:\n"
         "    parent + delta + (shift, shift, 0, 0))\n"
         "cut = style(margin=lambda parent, delta:\n"
         "    (parent + delta) * (0, 0, 1, 1))")
    return stage, shift, erase


@gui
def list_rows(input_value: tuple, reset=False):
    order, last, counts = input_value
    selected = last[0] if last else None
    picked = None
    hovered = []
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, 0.0))
    imgui.begin_child("results", 240, 184)
    if reset:
        imgui.set_scroll_y(0)
    draw = imgui.get_window_draw_list()
    for at, index in enumerate(order):
        size = 48
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        clicked = imgui.invisible_button(str(index), width, size)
        hot = imgui.is_item_hovered()
        if hot:
            hovered.append(index)
        if clicked:
            picked = index
        if imgui.is_item_visible():
            draw.add_rect_filled(x, y, x + width, y + size, FACES[index])
            ink = 0xff99ffac if index == selected else 0xffffffff
            if at == 1:
                draw.add_line(x + 5, y + 2, x + width - 5, y + 2, GOLD, 3.0)
            count = f"   {counts[index]:+d}" if counts[index] else ""
            draw.add_text(x + 10, y + 10, ink, NAMES[index] + count)
            if hot:
                draw.add_text(x + width - 68, y + 10, 0xff69c5ff, "HOVER")
    imgui.end_child()
    imgui.pop_style_var()
    if picked is None:
        return False, input_value
    receipt = picked, tuple(hovered)
    return receipt != last, (order, receipt, counts)


@lru_cache(maxsize=1)
def model(order, last, counts):
    return order, last, counts


def targets(order, gap, last, counts, reset):
    if isinstance(last, int):
        last = last, ()  # Earlier sessions kept just the picked ID.
    aim = order[1] if len(order) > 1 else None
    hint = (f"Click the gold line at the top of {NAMES[aim]}."
            if aim is not None else "Only one row left. Click it or reset the list." if order else "Reset to bring the rows back.")
    guide("Which row gets the click?", hint)
    with style(margin=[0, (0, 0, 0, gap)]) if gap else nullcontext():
        _, (_, last, _) = list_rows(model(order, last, counts), reset, width=240, height=184)
    imgui.same_line(spacing=22)
    imgui.begin_group()
    if last:
        picked, hovered = last
        imgui.text_colored(f"Picked {NAMES[picked]}", *(MINT if picked == aim or aim is None else GOLD))
        if hovered:
            imgui.text("Hover    " + ", ".join(NAMES[i] for i in hovered))
        imgui.dummy(0, 8)
        with style(background=ACTION):
            if draw_button(f"Add 1 to {NAMES[picked]}", width=202, height=34, name="add")[0]:
                counts = tuple(n + (i == picked) for i, n in enumerate(counts))
        if draw_button(f"Remove {NAMES[picked]}", name="remove", width=202, height=30)[0]:
            order = tuple(i for i in order if i != picked)
            last = None
    elif aim is not None:
        imgui.text_colored(f"Expected    {NAMES[aim]}", *FAINT)
    imgui.end_group()
    imgui.dummy(0, 10)
    if last and len(last[1]) > 1:
        imgui.text_wrapped("Two rows claimed the pointer. Only the picked row will change.")
    else:
        imgui.text_wrapped("Where rows overlap, the row in front should get the click.")
    if details():
        if draw_button("Reverse order", width=None)[0]:
            order, last = order[::-1], None
        imgui.same_line()
        for label, preset in (("Overlap 4 px", -4), ("Overlap 12 px", -12), ("No overlap", 0)):
            if draw_button(label, key=label, width=None)[0]:
                gap = preset
            if preset:
                imgui.same_line()
        imgui.dummy(0, 6)
        gap = slider("Gap", gap, -20, 12)
        if last:
            picked, hovered = last
            if draw_button(f"Subtract 1 from {NAMES[picked]}", width=None)[0]:
                counts = tuple(n - (i == picked) for i, n in enumerate(counts))
    rule("with style(margin=[0, (0, 0, 0, gap)]):\n"
         "    list_rows(model(order, last, counts), width=240, height=184)\n"
         "# Inside each 48 px row\n"
         "clicked = imgui.invisible_button(str(index), width, 48)\n"
         "hot = imgui.is_item_hovered()")
    return order, gap, last, counts


@gui(height=72)
def inks(input_value: tuple, width=0.0):
    step = width / len(input_value)
    draw = imgui.get_window_draw_list()
    for i, color in enumerate(input_value):
        draw.add_rect_filled(i * step, 0, (i + 1) * step - 8, 68, color, 6)


SWATCHES = ((1.28, 0.46, -0.08), (-0.08, 0.78, 0.96), (0.72, 0.48, 1.12))


@gui(height=25)
def channels(input_value: tuple, width=0.0):
    draw = imgui.get_window_draw_list()
    for i, color in enumerate(input_value):
        draw.add_text(i * width / len(input_value), 0, FAINT, "   ".join(f"{v:.2f}" for v in color))


def palette(flat, amount):
    guide("Where did the colors go?", "One layer gives all three swatches the same color. Try removing it.")
    with style(background=ACTION):
        if draw_button("Remove the layer" if flat else "Put the layer back", name="flatten", width=248, height=40)[0]:
            flat = not flat
    imgui.dummy(0, 16)
    imgui.text_colored("Original colors", *FAINT)
    inks(SWATCHES, name="source")
    imgui.dummy(0, 10)
    lift = amount / 100
    imgui.text_colored("With the layer" if flat else "Without the layer", *MINT)
    flatten = style(background=lambda: (0.38, 0.44, 0.55))
    raise_ink = style(background=lambda parent, delta: parent + delta + lift)
    with flatten if flat else nullcontext(), raise_ink:
        inks(SWATCHES, name="result")
    if details():
        amount = slider("Brightness", amount, -35, 50)
        imgui.text_wrapped("Brightening three identical colors keeps them identical. Remove the layer to brighten each original color instead.")
        imgui.dummy(0, 8)
        imgui.text_colored(f"Original extended sRGB values     /     lift {amount / 100:+.2f}", *FAINT)
        channels(SWATCHES)
    rule("flatten = style(background=lambda: (0.38, 0.44, 0.55))\n"
         "raise_ink = style(background=lambda parent, delta:\n"
         "                  parent + delta + lift)\n"
         "with flatten if flat else nullcontext(), raise_ink:\n"
         "    inks(SWATCHES)")
    return flat, amount


LINE = "The last ferry leaves at dusk."


@gui(height=None)
def ferry(input_value: int, width=0.0):
    imgui.push_text_wrap_pos(input_value)
    imgui.text(LINE)
    imgui.pop_text_wrap_pos()
    height = imgui.get_item_rect_size().y
    lines = round(height / imgui.get_text_line_height())
    imgui.get_window_draw_list().add_line(input_value, 0, input_value, height, FAINT, 1.0)
    unit = "line" if lines == 1 else "lines"
    imgui.text_colored(f"{imgui.get_font_size():g} pt   /   {lines} {unit}", *(MINT if lines == 1 else GOLD))


@gui(height=None)
def proof(input_value: int, zero: bool):
    base, outer = type_layers(2)
    with base, outer:
        imgui.text("Departures")
        ferry(input_value, name="before")
        imgui.dummy(0, 10)
        with style(font_size=0) if zero else nullcontext():
            ferry(input_value, name="after")


def threshold(offset, zero):
    guide("Can one pixel cost a whole line?", "Watch 'dusk'. Only the second sample has a 0 pt edit." if zero else "Watch 'dusk' as the right edge moves.")
    with style(font_size=lambda: 18):
        fit = round(imgui.calc_text_size(LINE).x)
    width = fit if offset is None else offset
    with style(background=ACTION):
        action = "Take away 1 px" if width == fit else "Give back 1 px" if width == fit - 1 else "Fit the first line"
        if draw_button(action, name="pixel", width=248, height=40)[0]:
            offset = fit - 1 if width == fit else None
            width = fit if offset is None else offset
    imgui.dummy(0, 18)
    proof(width, zero)
    if details():
        size = slider("Width", width, 120, 500)
        if size != width:
            offset = size
        _, zero = imgui.checkbox("Add 0 pt to the second departure", zero)
        imgui.text_wrapped("At the same width, both departures should wrap alike. A change in font size can move the last word to a new line.")
    rule("with base, outer:\n"
         "    ferry(width)\n"
         "    with style(font_size=0):\n"
         "        ferry(width)")
    return offset, zero


LESSONS = (typography, spacing, targets, palette, threshold)


@gui(scroll=True)
def walk(input_value: type, cache=None):
    imgui.indent(22)
    imgui.dummy(0, 16)
    imgui.text_colored(f"{ENGINE}    /    Relative style", *ACCENT)
    imgui.dummy(0, 8)
    before = input_value.page
    panel = input_value.adjust, input_value.python
    page = choices(PAGES, before)
    imgui.same_line(spacing=22)
    reset = draw_button("Reset", width=None, height=32)[0]
    if page != before or reset:
        input_value.adjust = input_value.python = False
    current = input_value.lessons[page]
    lesson = LESSONS[page]
    values = DEFAULTS[page] if reset else current
    result = targets(*values, reset) if lesson is targets else lesson(*values)
    if page != before or result != current or reset or panel != (input_value.adjust, input_value.python):
        input_value.page = page
        input_value.lessons[page] = result
        cache.wake_next(cache.current)
        return True, input_value


if __name__ == "__main__":
    identify()

    @os_window(name=f"Relative style   /   {ENGINE}", app_id="style-walk", width=660, height=558, min_width=585)
    def style_walk():
        walk(Walk)
