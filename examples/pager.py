"""Page through names that match a filter.

    .venv/bin/python examples/pager.py

Type in the filter: the result count changes and the pager keeps its page within it.
Step with the arrows, click the number to type a page, or drag across it.
The filter and the page are kept in examples/Results.pkl.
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
class Results:
    query = ""
    page = 1


@functools.lru_cache(maxsize=64)
def matches(query):
    return tuple(name for name in NAMES if query.lower() in name.lower())


@functools.lru_cache(maxsize=64)
def page_of(query, page):
    found = matches(query)
    return found[(page - 1) * SIZE:page * SIZE]


@gui(listen=(), height=None)
def listing(input_value: tuple, first=1, found=0):
    """The names of one page, numbered from `first`, under the count of all that matched."""
    imgui.text_disabled(f"{found} names" if found else "No names match")
    for at, name in enumerate(input_value, first):
        imgui.text(f"{at}  {name}")


@os_window
def pager():
    _, Results.query = draw_str(Results.query, name="query")
    found = matches(Results.query)
    pages = -(-len(found) // SIZE)
    _, Results.page = draw_pager(Results.page, total=pages)
    listing(page_of(Results.query, Results.page), first=(Results.page - 1) * SIZE + 1, found=len(found))

