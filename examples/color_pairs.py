"""Drag across the blend, or click a type sample to reverse its inks. Edit either edge."""

if __name__ == "__main__":
    import os
    from pathlib import Path

    for kind in ("CACHE", "CONFIG", "DATA", "STATE"):
        home = Path(__file__).resolve().parents[1] / ".essential" / "pairs" / kind
        os.environ.setdefault(f"XDG_{kind}_HOME", str(home))

from meltygui import columns, gui, imgui, os_window, rows, style
from meltygui.core.rendering.retained_gui_prototype import _alias
from meltygui.rust import draw_button, draw_color, draw_str, draw_tabs

HEAD = 42.


def subjects(value, cache):
    """Other siblings showing this input, in no particular order."""
    graph, here = cache.graph, cache.current
    for peer in graph.peers(_alias(value)):
        if peer != here and graph.parent(peer) == graph.parent(here) and cache.invocations[peer][0] is value:
            yield peer


def published(value, cache):
    """A data edit may reach readers before the final geometry of its controls."""
    graph, here = cache.graph, cache.current
    for peer in graph.peers(_alias(value)):
        if graph.parent(peer) == graph.parent(here) and cache.invocations[peer][0] is not value:
            cache.wake_next(peer)


def shown(value, cache):
    """Named child rectangles of siblings showing this value, in this view's coordinates."""
    for peer in subjects(value, cache):
        x, y = cache.position(peer, relative_to=cache.current)
        for child, left, top, width, height in cache.graph.visible_children(peer):
            name = cache.invocations[child][1].get("name")
            if name:
                yield name, (x + left, y + top, width, height)


# The palette is a standalone editor. Each color gets its share of the available height.
@gui
def palette(input_value: dict, weights=(), name="", width=0., height=0.):
    label(imgui.get_window_draw_list(), width / 2, HEAD / 2 - 3, WHITE, name)
    changed = False
    weights = weights or (1,) * len(input_value)
    scale = (height - HEAD) / (sum(weights) or 1)
    y = HEAD
    for name, weight in zip(input_value, weights):
        h = weight * scale
        edited, input_value[name] = draw_color(input_value[name], name=name, top=y + 3, height=max(1., h - 6))
        changed |= edited
        y += h
    return changed, input_value


def pairs(inks, papers, cache):
    def spans(colors):
        return {name: (y, y + h) for name, (_, y, _, h) in shown(colors, cache)}

    left, right = spans(inks), spans(papers)
    for name, ink in inks.items():
        if name in papers and name in left and name in right:
            yield name, ink, papers[name], left[name], right[name]


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def luminance(color):
    r, g, b = color
    return max(0., .2627 * r + .6780 * g + .0593 * b)


WHITE = (1., 1., 1.)
BLACK = (.003, .004, .008)


def label(draw, x, y, color, text):
    size = imgui.calc_text_size(text)
    draw.add_text(round(x - size.x / 2), round(y - size.y / 2), color, text)


@gui
def blend(input_value: dict, papers: dict, settings: dict, width=0., height=0., event=None, cache=None):
    event.reach(0., HEAD, width, height)
    t = settings.setdefault("t", .42)
    if event.left_mouse_down() or event.left_mouse_drag():
        settings["t"] = t = max(0., min(1., event.x / max(width, 1.)))
    copy, _ = draw_button(f"Copy {t:.0%} blend", width=168., height=32., left=(width - 168.) / 2)
    draw = imgui.get_window_draw_list()
    colors = {}
    steps = max(3, int(width / 35))
    gap = min(1.5, width / (4 * steps))
    for name, ink, paper, start, end in pairs(input_value, papers, cache):
        def edges(x):
            return mix(start, end, x * x * (3 - 2 * x))

        a, b = start
        for n in range(steps):
            u, v = n / steps, (n + 1) / steps
            x, x2 = width * u + gap, width * v - gap
            c, d = edges(v)
            draw.add_quad_filled(x, a, x2, c, x2, d, x, b, mix(ink, paper, (u + v) / 2))
            a, b = c, d

        swatch = colors[name] = mix(ink, paper, t)
        top, bottom = edges(t)
        radius = min(25., width * .14, (bottom - top) * .42)
        x = max(radius + 2., min(width - radius - 2., t * width))
        y = (top + bottom) / 2
        draw.add_circle_filled(x, y, radius + 2., BLACK)
        draw.add_circle_filled(x, y, radius, WHITE)
        draw.add_circle_filled(x, y, radius - 2., swatch)
    if copy:
        imgui.set_clipboard_text(repr(colors))


@gui
def proof(input_value: dict, papers: dict, settings: dict, width=0., height=0., cache=None, event=None):
    event.reach(0., HEAD, width, height)
    clicked = event.left_mouse_clicked()
    reversed_rows = settings.setdefault("reversed", [])
    _, settings["text"] = draw_str(settings.get("text", ""), height=32.)
    draw = imgui.get_window_draw_list()
    samples = list(pairs(input_value, papers, cache))
    step = (height - HEAD) / max(1, len(samples))
    pad = min(60., .12 * width)
    for i, (name, ink, paper, left, right) in enumerate(samples):
        y = HEAD + step * (i + .5)
        if clicked and abs(event.y - y) < step / 2:
            if name in reversed_rows:
                reversed_rows.remove(name)
            else:
                reversed_rows.append(name)
        draw.add_line(0., sum(left) / 2, pad, y, ink, 5.)
        draw.add_line(width - pad, y, width, sum(right) / 2, paper, 5.)
        if name in reversed_rows:
            ink, paper = paper, ink
        low, high = sorted((luminance(ink), luminance(paper)))
        ratio = (high + .05) / (low + .05)
        top, bottom = y - step / 2 + 3., y + step / 2 - 3.
        draw.add_rect_filled(pad, top, width - pad, bottom, paper, 5.)
        room = width - 2 * pad - 84.
        draw.push_clip_rect(pad, top, pad + room, bottom, True)
        text = settings["text"] or name
        size = min(45., step * .55, 14. * (room - 10.) / max(1., imgui.calc_text_size(text).x))
        with style(font_size=max(10., size) - 18, weight=220):
            label(draw, pad + room / 2, y, ink, text)
        draw.pop_clip_rect()
        label(draw, width - pad - 45., y, BLACK if luminance(paper) > .2 else WHITE, f"{ratio:.1f} : 1")


MODES = {"Blend": "blend", "Type proof": "proof"}
INK = {"Oslo": (.018, .049, .16), "Arles": (.01, .15, .18), "Kyoto": (.022, .11, .058),
       "Havana": (.34, .052, .032), "Lima": (.21, .02, .105), "Seoul": (.10, .044, .31)}
PAPER = {"Oslo": (.36, .64, 1.15), "Arles": (.2, .87, .77), "Kyoto": (.75, .89, .27),
         "Havana": (1.1, .62, .25), "Lima": (1., .48, .51), "Seoul": (.72, .55, 1.1)}


@gui
def study(draw_state, inks: dict, papers: dict, split: list, settings: dict, mode="blend"):
    if not inks:
        inks.update(INK)
    if not papers:
        papers.update(PAPER)
    with rows(("bar", "body"), fixed=(50, None), mins=(50, 290), padding=0) as layout:
        with layout.cell("bar"):
            _, mode = draw_tabs(mode, options=MODES, height=36.)
            draw_state.mode = mode
        with layout.cell("body"), columns(("ink", "view", "paper"), sizes=split or (1, 5, 1),
                                          mins=(60, 205, 60), padding=7) as panes:
            with panes.cell("ink"):
                palette(inks, weights=(4, 3, 2, 3, 2, 3), name="Ink")
            with panes.cell("paper"):
                palette(papers, weights=(2, 3, 2, 3, 3, 4), name="Paper")
            with panes.cell("view"):
                present = blend if mode == "blend" else proof
                present(inks, papers, settings.setdefault(mode, {}))
            split[:] = panes.sizes()


if __name__ == "__main__":
    @os_window(name="Color pairs", app_id="meltygui-relate-presentation", width=860, height=632)
    def color_pairs():
        study()
