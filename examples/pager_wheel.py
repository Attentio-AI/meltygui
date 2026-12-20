"""examples/pager.py, plus one idea: turn the wheel over the pager to flip pages.

    .venv/bin/python examples/pager_wheel.py

Wheel toward you for the next page, away for the previous one. A touchpad's small steps add up.
The filter and the page are kept in examples/Wheel.pkl, apart from pager.py's.
"""
import builtins
import functools
import itertools
import math

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_str
from meltygui.view.common.pager_view import draw_pager

SIZE = 12                                               # names on a page
NAMES = tuple(sorted({name for module in (builtins, math, itertools, str, list, dict)
                      for name in dir(module) if not name.startswith("_")}))


@save
class Wheel:
    query = ""
    page = 1


@functools.lru_cache(maxsize=64)
def matches(query):
    return tuple(name for name in NAMES if query.lower() in name.lower())


@functools.lru_cache(maxsize=64)
def page_of(query, page):
    return matches(query)[(page - 1) * SIZE:page * SIZE]


@gui(width=None, height=None, no_save=("spin",))
def wheel_pager(input_value: int, total=1, spin=0.0, draw_state=None, event=None):
    """draw_pager, and the wheel over it steps the page."""
    spin -= event.mouse_wheel()
    steps = int(spin)
    draw_state.spin = spin - steps
    changed, value = draw_pager(input_value, total=total)
    if steps:
        value = min(max(value + steps, 1), max(total, 1))
    return value != input_value, value


@gui(listen=(), height=None)
def listing(input_value: tuple, first=1, found=0):
    imgui.text_disabled(f"{found} names" if found else "No names match")
    for at, name in enumerate(input_value, first):
        imgui.text(f"{at}  {name}")


@os_window
def pager_wheel():
    _, Wheel.query = draw_str(Wheel.query, name="query")
    found = matches(Wheel.query)
    _, Wheel.page = wheel_pager(Wheel.page, total=-(-len(found) // SIZE))
    listing(page_of(Wheel.query, Wheel.page), first=(Wheel.page - 1) * SIZE + 1, found=len(found))
