"""Find one job among 10,000 where titles repeat: `draw_list` with a row of your own.

    .venv/bin/python examples/gui_job_list.py

Type in the search box (words match in any order), click a row or use the arrows, Page Up / Down,
Home and End. The star toggles a favorite without selecting the job. Press "Custom row" to see the
same list with the default row. Selection, favorites and the search are kept in Board.pkl beside
this file.
"""
import math
import random
from dataclasses import dataclass

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_list, draw_str
from meltygui.view.common.list_view import draw_list_item
from meltygui.view.common.value_view import PAD, ROUND, SLATE, look

GAP = 4.0                       # above, between and below the two lines of a row
GOLD = (1.0, 0.78, 0.25, 1.0)    # a favorite's star
STAR = 0.42                     # the star's outer radius, a share of its box


@dataclass(frozen=True)
class Job:
    id: int
    title: str
    company: str
    city: str


def make_jobs(count=10_000):
    pick = random.Random(7)
    titles = [f'{level} {role}' for level in ('Junior', 'Senior', 'Staff', 'Lead')
              for role in ('Rust Engineer', 'Python Developer', 'Data Scientist', 'Designer', 'Product Manager',
                           'GPU Engineer', 'Technical Writer', 'Site Reliability Engineer', 'QA Engineer', 'Recruiter')]
    companies = ('Northwind', 'Contoso', 'Initech', 'Globex', 'Hooli', 'Umbrella', 'Stark', 'Wayne', 'Acme', 'Tyrell')
    cities = ('Berlin', 'Lisbon', 'Austin', 'Toronto', 'Osaka', 'Remote')
    return tuple(Job(n, pick.choice(titles), pick.choice(companies), pick.choice(cities)) for n in range(count))


JOBS = make_jobs()              # module constants: a new tuple or function each run would filter again


def title(job):
    return job.title


@save
class Board:
    job = None
    favorites = set()
    query = ''
    custom = True


@gui(cursor=mouse_cursor.HAND, width=None, height=None)
def favorite(input_value: bool, width=0.0, height=0.0, canvas=None, event=None):
    """A star that a press toggles: filled when True. Returns (True, starred) in the run of the press."""
    pressed = event.left_mouse_down()
    side = imgui.get_text_line_height() + 2.0 * GAP
    if canvas.width is None:
        width = min(width, side)
    if canvas.height is None:
        height = min(height, side)
    imgui.dummy(width, height)
    starred = input_value != pressed
    x, y, r = width * 0.5, height * 0.5, min(width, height) * STAR
    points = [(x + math.sin(n * math.pi / 5) * r * (1.0 if n % 2 == 0 else 0.4),
               y - math.cos(n * math.pi / 5) * r * (1.0 if n % 2 == 0 else 0.4)) for n in range(10)]
    ink = imgui.get_window_draw_list()
    if starred:
        for n in range(10):
            ink.add_triangle_filled(x, y, *points[n], *points[(n + 1) % 10], GOLD)
    else:
        ink.add_polyline(points, look(SLATE).text if event.is_hovered() else look(SLATE).dim, 1, 1.5)
    return pressed, starred


@gui(cursor=mouse_cursor.HAND, height=None)
def job_row(input_value: Job, selected=False, width=0.0, height=0.0, canvas=None, cache=None, event=None):
    """Two lines and a star. A press on the row returns (True, job); the star is a button of its own
    and toggles the favorite without it."""
    pressed = event.left_mouse_down()
    line = imgui.get_text_line_height()
    if canvas.height is None:
        height = min(height, 2.0 * line + 3.0 * GAP)
    imgui.dummy(width, height)
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    if selected:
        ink.add_rect_filled(0.0, 0.0, width, height, table.select, ROUND)
    elif event.is_hovered():
        ink.add_rect_filled(0.0, 0.0, width, height, table.field, ROUND)
    ink.add_text(PAD, GAP, table.text, input_value.title)
    ink.add_text(PAD, 2.0 * GAP + line, table.dim, f'{input_value.company}, {input_value.city}   #{input_value.id}')
    side = line + 2.0 * GAP
    toggled, _ = favorite(input_value.id in Board.favorites, name='star', left=width - side - PAD,
                          top=(height - side) * 0.5)
    if toggled:
        Board.favorites ^= {input_value.id}
        cache.invalidate(Board.favorites)       # edited in place: the views passed it run again
    return pressed, input_value


@gui(listen=())
def detail(input_value: Job, favorites=None, width=0.0, height=0.0):
    text = 'Nothing selected' if input_value is None else \
        f'{input_value.title} at {input_value.company}, {input_value.city}   #{input_value.id}'
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    y = (height - imgui.get_text_line_height()) * 0.5
    ink.add_text(PAD, y, table.text, text)
    count = f'{len(favorites)} starred'
    ink.add_text(width - PAD - imgui.calc_text_size(count).x, y, table.dim, count)


@os_window
def gui_job_list():
    line = imgui.get_text_line_height()
    with rows(('search', 'jobs', 'detail'), fixed=(line + 2.0 * PAD + 4.0, None, line + 2.0 * PAD), padding=0) as layout:
        with layout.cell('search'):
            with columns(('query', 'row'), fixed=(None, 110.0)) as search:
                with search.cell('query'):
                    _, Board.query = draw_str(Board.query, name='query')
                with search.cell('row'):
                    if draw_button('Custom row' if Board.custom else 'Default row', name='row')[0]:
                        Board.custom = not Board.custom
        with layout.cell('jobs'):
            _, Board.job = draw_list(Board.job, name='jobs', options=JOBS, label=title, search_text=Board.query,
                                     item=job_row if Board.custom else draw_list_item)
        with layout.cell('detail'):
            detail(Board.job, name='detail', favorites=Board.favorites)

