"""Trial F15, transfer: the look of examples/field_blend.py, frozen, on callers it was not tuned on.

    /home/lukas/Desktop/melty-wave1-results/F15/run.sh tests/trial_field_transfer.py

Pick a caller, a way and a mix at the top. The callers are gauntlet screens 126 Calendar, 152
Weather and 154 Node graph, hosted unchanged (`gui_module`) with the style around the call, and a
scrolling list of cards. `joined` places one field in the pass instead of one on each fill.
F15_SCENE, F15_WAY, F15_MIX and F15_JOINED (indices, 0 or 1) choose what a launch starts with.

Nothing here is saved: `Seen` is this run's choice. To add a caller, add its screen to `SCREENS`.

Hosting: 126 and 154 open children as `with imgui.begin_child(...)`, which ordinary hosting ends
twice (docs/DEVELOPMENT.md, "Hosting caveat"). `child_exits` routes that exit through the host, as
the gauntlet's hosted readout does: a diagnostic. F15_CHILD_EXITS=0 leaves ordinary hosting as it is.
"""
import os
from pathlib import Path

from meltygui import gui, gui_module, imgui, os_window, style
from meltygui.view.common.texture_fields import mixed

SCREENS = ('126_calendar_tiles', '152_weather_vector', '154_node_graph_vector')
SCENES = ('126 Calendar', '152 Weather', '154 Node graph', 'scrolling cards')
WAYS = ('plain', 'pictures', 'fields')
MIXES = (('METAL', (1, 0, 0, 0, 0)), ('GLASS', (0, 1, 0, 0, 0)), ('SOURCE_CODE', (0, 0, 1, 0, 0)), ('DISK', (0, 0, 0, 1, 0)),
         ('MEMORY', (0, 0, 0, 0, 1)), ('metal + glass', (0.5, 0.5, 0, 0, 0)), ('code + memory', (0, 0, 0.5, 0, 0.5)),
         ('all five', (0.2,) * 5), ('0.4 SOURCE_CODE', (0, 0, 0.4, 0, 0)))
BAR, FILL, TEXT, DIM = 34.0, (0.22, 0.22, 0.24, 1.0), (0.96, 0.96, 0.97, 1.0), (0.80, 0.82, 0.86, 1.0)
# What a screen needs to run as a module: the loop the gauntlet's hosted readout gives it.
LOOP = '\n\nimport glfw\nwhile True:\n    glfw.wait_events()\n    imgui.new_frame()\n    draw()\n'


def child_exits():
    """tests/gauntlet/readout.py `counted_children`, for as long as this app runs."""
    from meltygui.core.rendering import gui_module as hosting
    begin = hosting.Imgui.begin_child

    class Opened:
        def __init__(self, shim, visible):
            self.shim, self.visible = shim, visible

        def __bool__(self):
            return bool(self.visible)

        def __enter__(self):
            return self.visible

        def __exit__(self, *exc):
            self.shim.end_child()

        def __getattr__(self, name):
            return getattr(self.visible, name)

    hosting.Imgui.begin_child = lambda self, *args, **kwargs: Opened(self, begin(self, *args, **kwargs))


if os.environ.get('F15_CHILD_EXITS', '1') == '1':
    child_exits()


class Seen:
    scene = int(os.environ.get('F15_SCENE', 0))
    way = int(os.environ.get('F15_WAY', 2))
    mix = int(os.environ.get('F15_MIX', 5))
    joined = bool(int(os.environ.get('F15_JOINED', 0)))


def look(blend):
    return style(effect=mixed(lambda: MIXES[Seen.mix][1], joined=lambda: float(Seen.joined), blend=blend))


LOOKS = {'pictures': look(1.0), 'fields': look(0.0)}


def guests():
    """Each screen as a view, from a copy with its loop under the cache folder: the screens stay as they are."""
    screens = Path(__file__).parent / 'gauntlet/screens'
    folder = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'f15-transfer'
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name in SCREENS:
        source = (screens / f'{name}.py').read_text()
        (folder / f'{name}.py').write_text(source + LOOP)
        size = eval(source.split('SIZE = ', 1)[1].split('\n', 1)[0])
        made.append((gui_module(folder / f'{name}.py', background=False, live=False), size))
    return made


GUESTS = guests()


@gui
def tile(input_value: int, way='', mix=0, width=0.0, height=0.0):
    """One card of the list. `way` and `mix` are passed so that a new choice draws it again."""
    draw_list = imgui.get_window_draw_list()
    if way in LOOKS:
        with LOOKS[way]:
            draw_list.add_rect_filled(0.0, 0.0, width, height - 10.0, FILL, 10.0)
    else:
        draw_list.add_rect_filled(0.0, 0.0, width, height - 10.0, FILL, 10.0)
    draw_list.add_text(14.0, 10.0, TEXT, f'Card {input_value}')
    draw_list.add_text(14.0, 12.0 + imgui.get_text_line_height(), DIM, 'The quick brown fox jumps over the lazy dog. 0123456789')
    return False, input_value


@gui(scroll=True)
def cards(input_value: int, way='', mix=0, width=0.0, height=0.0):
    for at in range(input_value):
        tile(at, key=at, way=way, mix=mix, left=12.0, top=12.0 + at * 110.0, width=min(width - 24.0, 520.0), height=110.0)
    return False, input_value


@os_window(name='Field blend F15 transfer', app_id='meltygui-w1-f15-field-transfer', width=924, height=700)
def field_transfer(width=None, height=None):
    imgui.push_item_width(170.0)
    _, Seen.scene = imgui.combo('caller', Seen.scene, list(SCENES))
    imgui.same_line()
    _, Seen.way = imgui.combo('way', Seen.way, list(WAYS))
    imgui.same_line()
    _, Seen.mix = imgui.combo('mix', Seen.mix, [name for name, _ in MIXES])
    imgui.same_line()
    _, Seen.joined = imgui.checkbox('joined', Seen.joined)
    imgui.pop_item_width()
    way = WAYS[Seen.way]
    if Seen.scene == len(SCREENS):
        cards(40, name='cards', way=way, mix=Seen.mix, left=0.0, top=BAR, width=width, height=height - BAR)
        return
    guest, size = GUESTS[Seen.scene]
    if way in LOOKS:
        with LOOKS[way]:
            guest(name=f'guest {Seen.scene}', left=0.0, top=BAR, width=size[0], height=size[1])
    else:
        guest(name=f'guest {Seen.scene}', left=0.0, top=BAR, width=size[0], height=size[1])
