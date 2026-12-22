"""How far the links between views carry: existing Melty views side by side, one case a tab.

    .venv/bin/python examples/links_transfer.py

Point at a row, rest on it, scroll, click the knot on the divider. What each case took is said
above it: `client` is code the app wrote, `view` is code a view needs to take part.
State is kept in a temporary folder.
"""
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault('XDG_STATE_HOME', str(Path(tempfile.gettempdir()) / 'melty-links-transfer'))

from meltygui import LiveDict, columns, gui, imgui, os_window, rows
from meltygui.core.rendering.gui_links import Address, link
from meltygui.rust import draw_any, draw_color_picker, draw_float, draw_str, draw_tabs, draw_tiles


def scene(**camera):
    return {
        'name': 'harbour', 'seed': 7, 'enabled': True, 'exposure': 1.25,
        'camera': {'fov': 42., 'near': .1, 'far': 900., 'position': {'x': 1.5, 'y': 2., 'z': -6.},
                   'lens': {'aperture': 2.8, 'focus': 4.2, 'blades': 7}, **camera},
        'sky': (.12, .34, .9), 'ground': (.32, .2, .08),
        'lights': {'key': {'color': (1.8, 1.4, .9), 'power': 900., 'angle': 35.},
                   'fill': {'color': (.3, .5, 1.), 'power': 240., 'angle': 110.},
                   'rim': {'color': (1., .2, .5), 'power': 400., 'angle': 200.}},
        **{f'layer {at}': at * .25 for at in range(18)},
        'render': {'width': 1920, 'height': 1080, 'samples': 256,
                   'denoise': {'on': True, 'strength': .6}},
        **{f'note {at}': f'text {at}' for at in range(14)},
    }


@dataclass
class Lens:
    name: str
    focal: float
    tint: tuple = (.4, .5, .7)
    tags: list = field(default_factory=lambda: ['prime', 'sharp'])


settings = scene()

# Case `versions`. CLIENT, one line: the two dicts are versions of each other.
old, new = scene(), scene(fov=50., near=.2)
new['lights']['fill']['power'] = 300.
new['layer 9'] = 9.
new['render']['samples'] = 1024
del new['seed']
new['fog'] = .3
link(old, new)

lenses = [Lens(f'lens {at}', 14. + at * 9., (.1 + at * .07, .5, 1. - at * .07)) for at in range(12)]
stock = LiveDict({'gears': 5, 'belts': 3, 'bins': {'left': {'bolts': 40, 'nuts': 38}, 'right': {'bolts': 12, 'nuts': 9}},
                  **{f'part {at}': at for at in range(30)}})


# --- what a view that is not a collection has to say ------------------------------
class Shown:
    """VIEW: the one thing a whole view shows. Generic, so it could live beside `Links`."""

    def __init__(self, cache, address):
        self.cache, self.address, self.node = cache, address, 0

    def box(self):
        return 0., 0., *self.cache.graph.rect(self.node)[2:]

    def stamp(self):
        return self.address, self.box()

    def layout(self):
        return self.stamp()        # not in the protocol of gui_links.py, but a zip with rows asks for it

    def scroll(self):
        return 0., 0.

    def reach(self):
        return 0.

    def scroll_to(self, y):
        pass

    def focus(self):
        return None

    def visible(self, margin):
        return [(self.address, self.box())]

    def locate(self, address):
        return (self.box(), True) if address == self.address else None


class Stacked(Shown):
    """VIEW: the items of a list, one below the other in a scrolling view, `pitch` apart."""

    def __init__(self, cache, items, pitch, tall):
        super().__init__(cache, None)
        self.items, self.pitch, self.tall = items, pitch, tall

    def size(self):
        return self.cache.graph.rect(self.node)[2:]

    def stamp(self):
        return self.layout(), self.scroll()

    def layout(self):
        return id(self.items), len(self.items), self.size()

    def scroll(self):
        return self.cache.states[self.node].scroll_offset

    def reach(self):
        return max((len(self.items) - 1) * self.pitch + self.tall - self.size()[1], 0.)

    def scroll_to(self, y):
        state = self.cache.states[self.node]
        state.scroll_offset = (state.scroll_offset[0], float(int(y)))
        self.cache.wake(self.node)

    def box(self, at):
        return 0., at * self.pitch, self.size()[0], self.tall

    def visible(self, margin):
        top, tall = self.scroll()[1], self.size()[1]
        first, last = int(max(top - margin, 0.) // self.pitch), int((top + tall + margin) // self.pitch) + 1
        return [(Address(self.items, at), self.box(at)) for at in range(first, min(last, len(self.items)))]

    def locate(self, address):
        if address.subject is not self.items or not 0 <= address.key < len(self.items):
            return None
        return self.box(address.key), True


CARD, PITCH = 92., 100.


@gui
def card(input_value: Lens, within=None, at=0, width=0., height=0., cache=None):
    if within is not None:
        cache.links.locator(cache.current, Shown(cache, Address(within, at)))          # VIEW, the line it takes
    imgui.get_window_draw_list().add_rect_filled(0., 0., width, height, input_value.tint, 8.)
    named, name = draw_str(input_value.name, left=10., top=10., width=width - 20.)
    zoomed, focal = draw_float(input_value.focal, left=10., top=44., width=width - 20.)
    if named:
        input_value.name = name
    if zoomed:
        input_value.focal = focal
    return named or zoomed, input_value


@gui(scroll=True)
def deck(input_value: list, told=False, width=0., cache=None):
    if told:
        cache.links.locator(cache.current, Stacked(cache, input_value, PITCH, CARD))   # VIEW, the line it takes
    changed = False
    for at, lens in enumerate(input_value):
        edited, _ = card(lens, key=at, at=at, within=None if told else input_value,
                         left=0., top=at * PITCH, width=width, height=CARD)
        changed = changed or edited
    return changed, input_value


@gui
def picker(input_value: dict, entry='', cache=None):
    """A colour of a dict in the public picker, which is only given the colour: the wrapper names it."""
    cache.links.locator(cache.current, Shown(cache, Address(input_value, entry)))      # VIEW, the line it takes
    changed, color = draw_color_picker(input_value[entry])
    if changed:
        input_value[entry] = color
    return changed, input_value


# --- the cases ---------------------------------------------------------------------
def same(panes):
    with panes.cell('left'):
        draw_any(settings, key='same outline', expand=1)
    with panes.cell('right'):
        draw_any(settings, key='same all', expand=3)


def part(panes):
    with panes.cell('left'):
        draw_any(settings, key='part all', expand=3)
    with panes.cell('right'):
        draw_any(settings['camera'], key='part camera', expand=2)


def versions(panes):
    with panes.cell('left'):
        draw_any(old, key='versions old', expand=3)
    with panes.cell('right'):
        draw_any(new, key='versions new', expand=3)


def records(panes):
    with panes.cell('left'):
        draw_any(lenses, key='records outline', expand=1)
    with panes.cell('right'):
        draw_any(lenses, key='records all', expand=3)


def record(panes):
    with panes.cell('left'):
        draw_any(lenses, key='record all', expand=3)
    with panes.cell('right'):
        draw_any(lenses[3], key='record one', expand=2)


def cards(panes):
    with panes.cell('left'):
        draw_any(lenses, key='cards all', expand=2)
    with panes.cell('right'):
        deck(lenses, key='cards cards')


def stack(panes):
    with panes.cell('left'):
        draw_any(lenses, key='stack all', expand=1)
    with panes.cell('right'):
        deck(lenses, key='stack stack', told=True)


def color(panes):
    with panes.cell('left'):
        draw_any(settings, key='color all', expand=3)
    with panes.cell('right'):
        picker(settings, key='color sky', entry='sky')


def live(panes):
    with panes.cell('left'):
        draw_any(stock, key='live outline', expand=1)
    with panes.cell('right'):
        draw_any(stock, key='live all', expand=3)


def floating(panes):
    with panes.cell('left'):
        draw_any(settings, key='floating all', expand=3)
    with panes.cell('right'):
        draw_any(settings['lights'], key='floating lights', expand=2)
    draw_any(settings['camera'], key='floating float', name='camera', expand=2, melty_window=True,
             initial={'left': 500, 'top': 360, 'width': 340, 'height': 300})


def outside(panes):
    with panes.cell('left'):
        draw_any(settings, key='outside all', expand=3)
    with panes.cell('right'):
        draw_any(settings['lights'], key='outside lights', expand=2)
    draw_any(settings['camera'], key='outside out', name='camera', expand=2, os_window=True, initial={'width': 420, 'height': 420})


@gui
def everything(input_value: dict):
    draw_any(settings, expand=3)


@gui
def camera(input_value: dict):
    draw_any(settings['camera'], expand=2)


@gui
def lights(input_value: dict):
    draw_any(settings['lights'], expand=2)


VIEWS = everything, camera, lights

CASES = {'same': same, 'part': part, 'versions': versions, 'records': records, 'record': record, 'cards': cards,
         'stack': stack, 'color': color, 'live': live, 'floating': floating, 'outside': outside, 'tiles': None}
TOOK = {
    'same': 'no code: one dict, closed and open',
    'part': 'no code: a dict and the dict inside it',
    'versions': 'client, 1 line: link(old, new)',
    'records': 'no code: a list of dataclass instances, twice',
    'record': 'no code: the list and one of its instances',
    'cards': 'view, 1 line in the card and the class Shown: each card names its record',
    'stack': 'view, 1 line in the deck and the class Stacked: the scrolling view names them all',
    'color': 'view, 1 line in a wrapper and the class Shown: the picker is only given a colour',
    'live': 'no code: a LiveDict, twice',
    'floating': 'no code: a floating child over the panes',
    'outside': 'no code: the camera in a desktop window of its own',
    'tiles': 'no code: draw_any in three tiles',
}


class Lab:
    def __init__(self):
        self.tab = 'same'
        self.splits = {}
        self.tiles = {'cells': [{'view': 'everything'}, {'view': 'camera'}, {'view': 'lights'}]}


@os_window(name='Links, transferred', app_id='meltygui-links-transfer', width=1240, height=820)
def app(state: Lab):
    with rows(('tabs', 'took', 'body'), fixed=(40, 30, None), padding=4) as frame:
        with frame.cell('tabs'):
            _, state.tab = draw_tabs(state.tab, options=tuple(CASES))
        with frame.cell('took'):
            imgui.text(TOOK[state.tab])
        with frame.cell('body'):
            if state.tab == 'tiles':
                draw_tiles(state.tiles, views=VIEWS)
            else:
                with columns(('left', 'right'), key=state.tab, sizes=state.splits.get(state.tab), mins=160, padding=4) as panes:
                    CASES[state.tab](panes)
                    state.splits[state.tab] = panes.sizes()
