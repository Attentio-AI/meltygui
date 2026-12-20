"""Page through a result set that changes while you type.

    .venv/bin/python examples/pager.py

Type in the filter: the results and the page count change, and a page past the end is pulled
back to the last. The arrows step a page; drag the number sideways or click it and type to jump.
`Results` (Results.pkl beside this file) keeps the filter and the page between runs.
"""
import builtins

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_pager, draw_str

PER = 8                                     # results on a page
NAMES = sorted(dir(builtins), key=str.lower)


@save
class Results:
    query = ''
    page = 1


@gui(listen=(), height=None)
def listing(input_value: tuple):
    """The results of one page, read only."""
    if not input_value:
        imgui.text_disabled('No results')
    for name in input_value:
        imgui.text(name)


@os_window
def pager():
    found = tuple(name for name in NAMES if Results.query.lower() in name.lower())
    pages = -(-len(found) // PER)
    _, Results.page = draw_pager(Results.page, total=pages)
    imgui.same_line()
    _, Results.query = draw_str(Results.query, name='filter')
    start = (Results.page - 1) * PER
    listing(found[start:start + PER])
