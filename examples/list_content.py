"""Find a job among 10,000 whose titles repeat, star a few, then show only the starred ones.

Run .venv/bin/python examples/list_content.py. Type in the search, press a row's True/False chip
to star it (it does not open the job), press the rest of the row (it does), toggle Starred. Up, Down, Page Up, Page Down, Home and End move
the selection once the list has the keyboard.
"""
import meltygui_imgui as imgui

from meltygui import FILL, gui, os_window
from meltygui.rust import draw_bool, draw_list, draw_str
from meltygui.view.common.value_view import PAD, SLATE, look

TASKS = tuple(range(10_000))
STAR = 60.0                     # width of a row's star chip: the title starts after it


def title(task):
    return f"Job {task // 2}"


class Jobs:
    selected = 0
    query = ""
    starred_only = False
    stars = set()
    shown = ()                  # the starred IDs, rebuilt when a star changes: a constant argument otherwise


@gui(height=None)
def job_row(input_value: int, width=0.0, height=0.0):
    """One job: its star as a bool chip, its title and its ID, dim. To restyle the row, change this body."""
    starred, _ = draw_bool(input_value in Jobs.stars, width=STAR, height=height)
    if starred:
        Jobs.stars ^= {input_value}
        Jobs.shown = tuple(sorted(Jobs.stars))
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    y = (height - imgui.get_text_line_height()) * .5
    draw_list.add_text(STAR + PAD, y, table.text, title(input_value))
    draw_list.add_text(width - 70.0, y, table.dim, f"ID {input_value}")
    return starred, input_value


@os_window
def list_content():
    _, Jobs.query = draw_str(Jobs.query, width=200)
    imgui.same_line()
    _, Jobs.starred_only = draw_bool(Jobs.starred_only)
    imgui.same_line()
    imgui.text("Starred")
    options = Jobs.shown if Jobs.starred_only else TASKS
    _, Jobs.selected = draw_list(Jobs.selected, options=options, label=title, search_text=Jobs.query,
                                 item=job_row, width=FILL, height=300)
    imgui.text(f"Open    {title(Jobs.selected)}    ID {Jobs.selected}    {len(Jobs.stars)} starred")
