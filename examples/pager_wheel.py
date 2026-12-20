"""examples/pager.py, plus the wheel: turn it over the pager to flip pages.

    .venv/bin/python examples/pager_wheel.py

The idea under test: paging through a long result set is a repeated gesture, and the wheel is
already under the finger. Away from you is the previous page, as scrolling up shows earlier rows.
"""
import builtins

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_pager, draw_str

PER = 8                                     # results on a page
NAMES = sorted(dir(builtins), key=str.lower)


@save
class WheelResults:
    query = ''
    page = 1


@gui(listen=(), height=None)
def listing(input_value: tuple):
    if not input_value:
        imgui.text_disabled('No results')
    for name in input_value:
        imgui.text(name)


@gui(width=None, height=None)
def wheel_pager(input_value: int = 1, total=1, event=None):
    turned = round(event.mouse_wheel())
    changed, page = draw_pager(input_value, total=total)
    page = min(max(page - turned, 1), max(total, 1))
    return page != input_value, page


@os_window
def pager_wheel():
    found = tuple(name for name in NAMES if WheelResults.query.lower() in name.lower())
    pages = -(-len(found) // PER)
    _, WheelResults.page = wheel_pager(WheelResults.page, total=pages)
    imgui.same_line()
    _, WheelResults.query = draw_str(WheelResults.query, name='filter')
    start = (WheelResults.page - 1) * PER
    listing(found[start:start + PER])
