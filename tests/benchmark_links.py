"""What the link pass costs a presented frame, in a hidden window.

    .venv/bin/python tests/benchmark_links.py

Each row is `links.present` on a settled scene with a draw list that paints nothing, so the time is
the lookup of every place, not the pixels. `gate` is what a frame without anything to link pays in
`RetainedGui.present`. Levers: `FIELDS` (rows in the collection), `ROUNDS`.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from editor_host import Host
from meltygui import Source, columns, gui
from meltygui.core.rendering import links
from meltygui.model.comparison_model import Comparison
from meltygui.rust import draw_any, draw_editor

FIELDS = 30
ROUNDS = 2000
TEXT = ''.join(f'value_{at} = {at}.5\n' for at in range(FIELDS))
plain = {f'value_{at}': at + .5 for at in range(FIELDS)}
source = Source(TEXT, 'fields.py')
before = Source(TEXT.replace('value_3 = 3.5\n', '').replace('value_9 = 9.5', 'value_9 = 0.5'), 'before.py')
held = Comparison(before, source)


class Silent:
    """A draw list that paints nothing."""
    flags = 0

    def __getattr__(self, name):
        return lambda *arguments: None


@gui
def one(input_value: dict):
    draw_any(input_value)


@gui
def two(input_value: dict):
    with columns(('whole', 'copy')) as panes:
        with panes.cell('whole'):
            draw_any(input_value)
        with panes.cell('copy'):
            draw_any(input_value, name='copy')


@gui
def code(input_value: Source):
    with columns(('code', 'fields')) as panes:
        with panes.cell('code'):
            draw_editor(input_value)
        with panes.cell('fields'):
            draw_any(input_value)


@gui
def sides(input_value: Source):
    with columns(('old', 'new')) as panes:
        with panes.cell('old'):
            draw_editor(before, name='old')
        with panes.cell('new'):
            draw_editor(input_value, name='new')


def cost(view, value, settled):
    host = Host(view, input_value=value, name='host', left=0., top=0., width=780., height=580.)
    painted, pencil = [], Silent()
    seen = {name: getattr(links, name) for name in ('curve', 'ribbon')}
    for name, paint in seen.items():
        setattr(links, name, lambda *arguments, name=name: painted.append(name))
    try:
        stop = time.monotonic() + 5.
        while time.monotonic() < stop:
            host.frame()
            del painted[:]
            links.present(host.cache, pencil, (0., 0.))
            if settled(painted):
                break
        start = time.perf_counter()
        for _ in range(ROUNDS):
            links.present(host.cache, pencil, (0., 0.))
        spent = (time.perf_counter() - start) / ROUNDS
        return spent * 1e6, len(host.cache.fields), len(painted) // ROUNDS
    finally:
        for name, paint in seen.items():
            setattr(links, name, paint)
        host.close()


def main():
    fields = {}
    start = time.perf_counter()
    for _ in range(ROUNDS * 50):
        if len(fields) > 1:
            pass
    print(f'gate, nothing to link        {(time.perf_counter() - start) / ROUNDS / 50 * 1e9:8.0f} ns')
    for name, view, value, settled in (
            ('one collection alone', one, plain, lambda painted: True),
            ('two collections of one dict', two, plain, lambda painted: len(painted) > 3),
            ('editor and its collection', code, source, lambda painted: len(painted) > 3),
            ('two editors, two changes', sides, source, lambda painted: len(painted) > 1)):
        spent, kept, links_painted = cost(view, value, settled)
        print(f'{name:28s} {spent:8.1f} us   {kept:3d} fields kept   {links_painted:3d} links painted')


if __name__ == '__main__':
    main()
