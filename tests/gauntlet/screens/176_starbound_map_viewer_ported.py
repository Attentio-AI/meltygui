"""Starbound Map Viewer: browses the worlds of a Starbound game folder as a zoomable tile map.

Ported from https://github.com/txxia/starbound-map at a0231cbc0d14aed072246061280084bb7eaf5d04,
gui/common.py, gui/core.py, gui/widgets/job_overlay.py, gui/windows/about.py, gui/windows/mapcontrol.py,
gui/windows/mapview.py, gui/windows/usage.py and gui/app.py.
Copyright (c) 2016 Blixt, Copyright (c) 2018 txxia. MIT licence: the text is in the LICENSE beside this file.
"""
import abc
import collections
import dataclasses as dc
import enum
import math
import typing as tp

import numpy as np
import meltygui_imgui as imgui      # the original: import imgui

TITLE = "Starbound Map"
SIZE = (800, 600)           # the window's size from config.ini, 800 x 600 by default
STATE = {
    "world": "-476569056_-794373228_-29561417_4_2",     # the world shown, "" none (the map and its controls go)
    "worlds": 9,                    # worlds found in the game folder (the Select World list)
    "zoom": 0.8,                    # the Zoom slider, log scale: 0 is one tile per pixel
    "focus": [941, 1062],           # the tile at the middle of the map, Focus.X and Focus.Y
    "hover_tile": [930, 962],       # the tile under the pointer: its details tooltip, [] none
    "show_tile_details": True,      # the tooltip lists the tile's materials, liquid, biome
    "show_user_guide": True,        # the User Guide window (Help menu)
    "show_about": False,            # the About window (Help menu)
    "popup": "select_world",                    # "settings" or "select_world": the pop up the buttons open, "" none
    "game_root": "C:/Program Files (x86)/Steam/steamapps/common/Starbound",    # Settings: Game Root
    "job": "",                      # a background job's name: the Work In Progress modal, "" none
    "job_done": 48,                 # regions the job has processed, of 128
}
IMAGES = {"map": (384, 364)}        # the map rendered by the world renderer, the size of its canvas
IMAGE = {}                          # filled for you: name -> texture id

# ---- stand-ins
# What the viewer gets from GLFW, the world renderer, config.ini, the background jobs and the game's world files.

class glfw:     # the clock and the key codes
    KEY_A, KEY_D, KEY_S, KEY_W = 65, 68, 83, 87
    KEY_RIGHT, KEY_LEFT, KEY_DOWN, KEY_UP = 262, 263, 264, 265

    @staticmethod
    def get_time():
        return 734.25


class logging:      # the log goes nowhere
    @staticmethod
    def debug(*args):
        pass

    info = warning = error = debug


class Config(dict):     # utils.config: config.ini, kept in memory
    def has_section(self, name):
        return name in self

    def add_section(self, name):
        self[name] = {}

    def save(self):
        pass


CONFIG = Config(map_viewer={"starbound_root": ""})

REGION_DIM = 32


class TileMaterialLayer:
    BACKGROUND = 1 << 0
    FOREGROUND = 1 << 1


Tile = collections.namedtuple('RawTile', [
    'foreground_material', 'foreground_hue_shift', 'foreground_variant',
    'foreground_mod', 'foreground_mod_hue_shift', 'is_valid',
    'background_material', 'background_hue_shift', 'background_variant',
    'background_mod', 'background_mod_hue_shift', 'liquid',
    'liquid_level', 'liquid_pressure',
    'liquid_infinite', 'collision', 'dungeon_id',
    'biome', 'biome_2', 'indestructible',
])

MATERIALS = (0x0008, 0x0007, 0x0010, 0x0035, 0x0008, 0x0042)    # dirt, cobblestone, sand, ..., the ground


class World:    # map.model.World over a .world file
    def __init__(self, coordinates, t_width, t_height, player_start, dungeon=0xFFFF, biome=0x11):
        self.coordinates = coordinates
        self.t_width, self.t_height = t_width, t_height
        self.t_size = np.array([t_width, t_height])
        self.r_size = np.array([math.ceil(t_width / REGION_DIM), math.ceil(t_height / REGION_DIM)])
        self.metadata = {'playerStart': player_start, 'worldTemplate': {'size': [t_width, t_height]}}
        self._dungeon, self._biome = dungeon, biome

    def is_valid_tile_coord(self, tx, ty):
        return 0 <= tx < self.t_width and 0 <= ty < self.t_height

    def get_tile(self, tx, ty):
        surface = self.metadata['playerStart'][1] - 4 + 6 * math.sin(tx / 23.)
        if ty > surface:                                    # air
            return Tile(0xFFFF, 0, 0, 0xFFFF, 0, True, 0xFFFF, 0, 0, 0xFFFF, 0, 0,
                        0., 0., False, 0, 0xFFFF, self._biome, 0x10, False)
        depth = int(surface - ty)
        material = MATERIALS[(tx * 7 + ty * 3) // 11 % len(MATERIALS)] if depth > 3 else 0x0008
        liquid = 1 if (depth > 40 and (tx // 17 + ty // 9) % 5 == 0) else 0
        return Tile(material, 0, tx % 4, 0xFFFF, 0, True, material, 12, ty % 3, 0xFFFF, 0, liquid,
                    1. if liquid else 0., 1.25 if liquid else 0., False, 5 if depth > 0 else 0,
                    self._dungeon if depth > 30 else 0xFFFF, self._biome + (depth > 60), 0x10,
                    depth > 900)


WORLDS = {w.coordinates: w for w in (
    World("-476569056_-794373228_-29561417_4_2", 4000, 3000, [941., 989.]),
    World("-476569056_-794373228_-29561417_4", 6000, 3000, [3120., 1180.], biome=0x14),
    World("-476569056_-794373228_-29561417_7", 2000, 2000, [1001., 822.], biome=0x09),
    World("-476569056_-794373228_-29561417_2_1", 1000, 1000, [512., 470.], dungeon=0x0010, biome=0x21),
    World("118374025_-23981204_-71228390_6", 4000, 3000, [2048., 1120.], biome=0x05),
    World("118374025_-23981204_-71228390_6_3", 1000, 1000, [498., 520.], biome=0x2A),
    World("-9302744_401265832_-50891237_1", 6000, 3000, [4410., 1310.], biome=0x18),
    World("-9302744_401265832_-50891237_3", 8000, 4000, [2711., 2002.], biome=0x0C),
    World("unique-outpost", 3000, 2000, [1480., 1007.], dungeon=0x0021, biome=0x01),
    World("unique-ancientgateway", 2000, 1500, [730., 640.], dungeon=0x0031, biome=0x03),
)}


class GameDirectory:    # map.directory: the worlds in <game root>/storage/universe/*.world
    count = 9

    def __init__(self):
        self.game_root = None

    @property
    def world_list(self):
        return list(WORLDS)[:max(0, self.count)] if self.game_root else []

    def get_world(self, coord):
        return WORLDS.get(coord)


class WorldView:        # map.model.WorldView
    MAX_ZOOM = 1.e4
    MIN_ZOOM = -1.e4

    def __init__(self, world):
        self.world = world
        self.focus = np.zeros(2)
        self.zoom = 0


Rect = collections.namedtuple("Rect", "position size")


class WorldViewController:  # map.controller, with float and int for np.float and np.int
    def __init__(self, m):
        self._m = m
        self._canvas_size = np.ones(2)

    @property
    def canvas_size(self):
        return self._canvas_size

    @canvas_size.setter
    def canvas_size(self, value):
        self._canvas_size = value

    @property
    def world(self):
        return self._m.world

    @property
    def focus(self):
        return self._m.focus

    @focus.setter
    def focus(self, value):
        self._m.focus = np.clip(value, np.zeros(2), self.world.t_size - 1)

    @property
    def min_focus(self):
        return np.zeros(2, dtype=float)

    @property
    def max_focus(self):
        return self.world.t_size - 1

    @property
    def zoom(self):
        return self._m.zoom

    @zoom.setter
    def zoom(self, value):
        self._m.zoom = min(max(WorldView.MIN_ZOOM, value), WorldView.MAX_ZOOM)

    @property
    def max_zoom(self):
        return math.log(np.min(self.canvas_size) / REGION_DIM)

    @property
    def min_zoom(self):
        return math.log(np.min(self.canvas_size) / np.max(self._m.world.t_size))

    def control_focus(self, delta):
        self._m.focus = np.clip(self.focus + delta, np.zeros(2), self.world.t_size)

    def control_zoom(self, delta, pivot=None):
        prev_zoom = self.zoom
        new_zoom = min(max(self.min_zoom, self.zoom + delta), self.max_zoom)
        if pivot is not None:
            exp_zoom_diff = math.exp(prev_zoom - new_zoom) - 1
            self.focus += (self.focus - pivot) * exp_zoom_diff
        self._m.zoom = new_zoom

    def trace(self, coord01):
        rect = self.clip_rect()
        return (rect.position + coord01 * rect.size).astype(int)

    def clip_rect(self):
        rect_size = self.canvas_size / math.exp(self.zoom)
        return Rect(self.focus - rect_size / 2, rect_size)


@dc.dataclass(eq=False)
class RenderParameters:     # map.renderer.RenderParameters
    showGrid: bool = True
    canvas_size: np.ndarray = dc.field(default_factory=lambda: np.ones(2, dtype=int))
    time_in_seconds: float = 0
    tile_selected: tp.Optional[np.ndarray] = None
    tile_mat_layer_mask: int = TileMaterialLayer.FOREGROUND | TileMaterialLayer.BACKGROUND


class _RenderTarget:
    @property
    def render_texture(self):
        return IMAGE.get("map", 0)


class WorldRenderer:        # map.renderer: draws the world's tiles into a texture with OpenGL
    def __init__(self):
        self.target = _RenderTarget()
        self.view = None

    def change_view(self, view):
        self.view = view

    def draw(self, params):
        pass


@dc.dataclass(frozen=True)
class JobProgress:          # utils.asyncjob
    processed_count: int
    total_count: int

    @property
    def percentage(self) -> float:
        return self.processed_count / self.total_count * 100


@dc.dataclass(frozen=True)
class AsyncJobParameters:
    name: str = ""
    input_size: int = 128


class AsyncJob:
    def __init__(self, params, processed):
        self.params = params
        self.progress = JobProgress(processed, params.input_size)


class asyncjob:
    AsyncJob = AsyncJob
    job = None

    @staticmethod
    def current_job():
        return asyncjob.job


GUIBase = GUIElement = object   # named in annotations before they are defined (the original postpones annotations)


# ---- original
# -- gui/common.py

class AutoNameEnum(enum.Enum):
    def _generate_next_value_(name, start, count, last_values):
        return name


class GUIEventType(AutoNameEnum):
    CONFIG_UPDATED = enum.auto()
    WORLD_CHANGED = enum.auto()

    OPEN_WINDOW = enum.auto()


class GUIEventScope(AutoNameEnum):
    ROOT = enum.auto()
    SELF = enum.auto()
    CHILDREN = enum.auto()


class WindowName(enum.Enum):
    USER_GUIDE = "User Guide"
    ABOUT = "About"

    POPUP_JOB = "Work In Progress"


@dc.dataclass
class GUIState:
    """
    GUI run-time state.
    """
    root: GUIBase
    view: WorldViewController = None

    config_changed: bool = False
    current_job: tp.Optional[AsyncJob] = None

    render_params: RenderParameters = RenderParameters()
    tile_selected: tp.Tuple[np.array, Tile] = None
    show_tile_details: bool = True  # TODO remember this


class GUIBase(abc.ABC):
    CONFIG_SECTION = 'map_viewer'

    def __init__(self, state: GUIState):
        if not CONFIG.has_section(self.CONFIG_SECTION):
            CONFIG.add_section(self.CONFIG_SECTION)
        self.config = CONFIG[self.CONFIG_SECTION]
        self.io = imgui.get_io()
        self.state: GUIState = state

# -- gui/core.py
# ImGUI IO reference:
# https://github.com/ocornut/imgui/blob/e623be998d008abed89f260010469c4f6210bb20/imgui.h#L1085


class GUIElement(GUIBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.children: tp.List[GUIElement] = list()

    def add_child(self, child: GUIElement):
        self.children.append(child)

    def send_event(self, event: GUIEventType,
                   scope: GUIEventScope = GUIEventScope.ROOT,
                   arg: tp.Any = None):
        targets = None
        if scope == GUIEventScope.ROOT:
            targets = (self.state.root,)
        elif scope == GUIEventScope.SELF:
            targets = (self,)
        elif scope == GUIEventScope.CHILDREN:
            targets = self.children

        for target in targets:
            target._receive_event(event, arg)

    @abc.abstractmethod
    def gui(self):
        pass

    def handle_event(self, event: GUIEventType, arg: tp.Any = None):
        pass

    def _receive_event(self, event: GUIEventType, arg: tp.Any):
        self.handle_event(event, arg)
        for child in self.children:
            child._receive_event(event, arg)


class GUIWindow(GUIElement):
    @abc.abstractmethod
    def begin_gui(self) -> bool:
        return False

    def end_gui(self):
        imgui.end()

    def gui(self):
        if self.begin_gui():
            for child in self.children:
                child.gui()
            self.end_gui()

# -- gui/widgets/job_overlay.py
class JobOverlay(GUIElement):

    def gui(self):
        job = asyncjob.current_job()
        if self.state.current_job != job:
            self.state.current_job = job
            if job:
                imgui.open_popup(WindowName.POPUP_JOB.value)
        self.popup_job(job)

    def popup_job(self, job: asyncjob.AsyncJob):
        if imgui.begin_popup_modal(WindowName.POPUP_JOB.value,
                                   flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE |
                                         imgui.WINDOW_NO_RESIZE |
                                         imgui.WINDOW_NO_MOVE)[0]:
            if job is None:
                logging.debug("Job no longer exist, closing popup")
                imgui.close_current_popup()
            else:
                imgui.label_text("Job Name", job.params.name or "N/A")
                imgui.separator()
                imgui.label_text("Progress", f"{job.progress.percentage:.0f}%")
            imgui.end_popup()

# -- gui/windows/about.py
class AboutWindow(GUIWindow):
    FIELD_COLOR = (0.7, 0.7, 0.7)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.opened = False

    def handle_event(self, event: GUIEventType, arg: WindowName = None):
        if event == GUIEventType.OPEN_WINDOW and arg == WindowName.ABOUT:
            self.opened = True
            self.gui()

    def begin_gui(self) -> bool:
        if self.opened:
            self.begin_window()
            return True
        return False

    def begin_window(self):
        imgui.set_next_window_size(300, 150)
        imgui.set_next_window_position(imgui.get_io().display_size.x / 2, imgui.get_io().display_size.y / 2, imgui.ALWAYS, 0.5, 0.5)
        _, self.opened = imgui.begin(WindowName.ABOUT.value, closable=True,
                                     flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE |
                                           imgui.WINDOW_NO_COLLAPSE |
                                           imgui.WINDOW_NO_SCROLLBAR)
        if self.opened:
            imgui.text("Starbound Map")
            imgui.columns(2, border=True)
            imgui.set_column_offset(1, 60)
            imgui.separator()
            imgui.text("Author")
            imgui.next_column()
            imgui.text_colored("txxia", *self.FIELD_COLOR)
            imgui.next_column()

            imgui.text("Source")
            imgui.next_column()
            imgui.text_colored("github.com/txxia/starbound-map", *self.FIELD_COLOR)

            imgui.columns(1)
            imgui.separator()

# -- gui/windows/mapcontrol.py
class MapControllerWindow(GUIWindow):
    CONFIG_GAME_ROOT = 'starbound_root'
    POPUP_SETTINGS = 'Settings'
    POPUP_SELECT_WORLD = 'Select World'

    ZOOM_SPEED = 0.1
    PAN_SPEED = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.gamedata = GameDirectory()
        self.gamedata.game_root = self.config.get(self.CONFIG_GAME_ROOT)

    def handle_event(self, event: GUIEventType, arg=None):
        if event == GUIEventType.CONFIG_UPDATED:
            self.gamedata.game_root = self.config[self.CONFIG_GAME_ROOT]

    def begin_gui(self) -> bool:
        imgui.set_next_window_position(400, 100, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size(400, 400, imgui.FIRST_USE_EVER)
        if not imgui.begin("Map Info", closable=False):
            return False
        if self.state.view is not None:

            # Zooming
            if imgui.button("-"):
                self.state.view.control_zoom(-self.ZOOM_SPEED)
            imgui.same_line()
            if imgui.button("+"):
                self.state.view.control_zoom(+self.ZOOM_SPEED)
            imgui.same_line()
            zoom_slided, zoom_newval = imgui.slider_float(
                "Zoom",
                value=self.state.view.zoom,
                min_value=self.state.view.min_zoom,
                max_value=self.state.view.max_zoom,
                format='%.1f')
            if zoom_slided:
                self.state.view.zoom = zoom_newval

            # Panning
            focus_x, focus_y = self.state.view.focus
            focus_v = np.zeros(2)
            if imgui.button("<"):
                focus_v[0] -= self.PAN_SPEED
            imgui.same_line()
            if imgui.button(">"):
                focus_v[0] += self.PAN_SPEED
            imgui.same_line()
            _, focus_x = imgui.slider_int("Focus.X", focus_x,
                                          min_value=self.state.view.min_focus[0],
                                          max_value=self.state.view.max_focus[0])
            if imgui.button("v"):
                focus_v[1] -= self.PAN_SPEED
            imgui.same_line()
            if imgui.button("^"):
                focus_v[1] += self.PAN_SPEED
            imgui.same_line()
            _, focus_y = imgui.slider_int("Focus.Y", focus_y,
                                          min_value=self.state.view.min_focus[1],
                                          max_value=self.state.view.max_focus[1])

            self.state.view.focus = np.array((focus_x, focus_y), dtype=np.float64)
            self.state.view.control_focus(focus_v)
            imgui.separator()

        if imgui.collapsing_header("Material")[0]:
            _, self.state.render_params.tile_mat_layer_mask = imgui.checkbox_flags(
                "Foreground",
                self.state.render_params.tile_mat_layer_mask,
                TileMaterialLayer.FOREGROUND)
            _, self.state.render_params.tile_mat_layer_mask = imgui.checkbox_flags(
                "Background",
                self.state.render_params.tile_mat_layer_mask,
                TileMaterialLayer.BACKGROUND
            )

        if imgui.collapsing_header("Misc")[0]:
            _, self.state.render_params.showGrid = imgui.checkbox(
                "Grid",
                self.state.render_params.showGrid)
            imgui.same_line()
            _, self.state.show_tile_details = imgui.checkbox(
                "Tile Details",
                self.state.show_tile_details)

        imgui.separator()
        if imgui.tree_node("World", flags=imgui.TREE_NODE_DEFAULT_OPEN):
            if self.state.view is not None:
                imgui.label_text('Coordinates', self.state.view.world.coordinates)
                imgui.label_text('Size', str(
                    np.array((self.state.view.world.t_width, self.state.view.world.t_height))))
            else:
                imgui.text('Select a world to start')
            imgui.tree_pop()

        imgui.separator()
        if imgui.button("Settings.."):
            imgui.open_popup(self.POPUP_SETTINGS)
        self.popup_settings()
        imgui.same_line()
        if imgui.button("Select World.."):
            imgui.open_popup(self.POPUP_SELECT_WORLD)
        self.popup_select_world()
        return True

    def change_world(self, world_coord):
        world = None
        try:
            world = self.gamedata.get_world(world_coord)
            logging.info("Loaded world")
        except Exception as e:
            logging.error(e)
        if world is not None:
            logging.info(f"Changed world to {world_coord} ({world})")

            self.state.view = WorldViewController(WorldView(world))
            self.state.view.focus = np.array(world.metadata['playerStart'],
                                             dtype=np.float64)
            self.send_event(GUIEventType.WORLD_CHANGED)

    def popup_settings(self):
        if imgui.begin_popup_modal(self.POPUP_SETTINGS,
                                   flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
            changed, self.config[self.CONFIG_GAME_ROOT] = imgui.input_text(
                "Game Root",
                self.config.get(self.CONFIG_GAME_ROOT, ''),
                255)
            self.state.config_changed |= changed

            imgui.separator()
            if imgui.button('OK'):
                if self.state.config_changed:
                    self.state.config_changed = False
                    logging.info('Detected config change, saving the file...')
                    CONFIG.save()
                    self.send_event(GUIEventType.CONFIG_UPDATED)
                imgui.close_current_popup()
            imgui.end_popup()

    def popup_select_world(self):
        if imgui.begin_popup(self.POPUP_SELECT_WORLD):
            for world_coord in self.gamedata.world_list:
                _, selected = imgui.selectable(world_coord)
                if selected:
                    logging.info(f"Changing world to {world_coord}")
                    self.change_world(world_coord)
            imgui.end_popup()

# -- gui/windows/mapview.py
class MapWindow(GUIWindow):
    WINDOW_NAME = "Map View"
    WINDOW_SIZE_ADJUSTMENT = np.array((-16, -36))
    BORDER_COLOR = (0.5, 0.5, 0.5, 1.0)

    ZOOM_SPEED = 0.1
    PAN_SPEED = 10

    def __init__(self, *args, renderer: WorldRenderer = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.renderer = renderer

    def handle_event(self, event: GUIEventType, arg=None):
        if event == GUIEventType.WORLD_CHANGED:
            self.renderer.change_view(self.state.view)

    def begin_gui(self) -> bool:
        imgui.set_next_window_position(0, 100, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size(400, 400, imgui.FIRST_USE_EVER)
        if not imgui.begin(self.WINDOW_NAME, closable=False,
                           flags=imgui.WINDOW_NO_SCROLLBAR):
            return False

        window_size = np.array(imgui.get_window_size(), dtype=np.int_)
        if self.state.view:
            self.state.view.canvas_size = window_size

        if np.all(window_size >= 1):
            # TODO When imgui==1.0.0, use get_cursor_pos()
            canvas_size = window_size + self.WINDOW_SIZE_ADJUSTMENT
            if np.all(canvas_size >= 1):
                self.state.render_params.canvas_size = canvas_size
                self.renderer.draw(self.state.render_params)
                imgui.image(self.renderer.target.render_texture,
                            width=canvas_size[0],
                            height=canvas_size[1],
                            uv0=(0, 1),
                            uv1=(1, 0),
                            border_color=self.BORDER_COLOR)
        if self.state.view:
            if imgui.is_item_hovered():
                image_rect = np.array((
                    imgui.get_item_rect_min(),
                    imgui.get_item_rect_size()
                ))
                # Find the selected tile
                self.state.tile_selected = None
                tile_coord = self._get_selected_tile_coord(image_rect)
                if tile_coord is not None:
                    self.state.tile_selected = (
                        tile_coord,
                        self.state.view.world.get_tile(*tile_coord)
                    )
                    self.state.render_params.tile_selected = tile_coord
                self._show_tooltip()

                # Zooming
                if self.io.mouse_wheel:
                    zoom_pivot = self.state.tile_selected[0].astype(np.float64) \
                        if self.state.tile_selected \
                        else None
                    self.state.view.control_zoom(self.io.mouse_wheel * self.ZOOM_SPEED, zoom_pivot)

            # Panning
            if imgui.is_item_hovered() or imgui.is_window_focused():
                focus_v = np.zeros(2)
                if self.get_keys(glfw.KEY_A, glfw.KEY_LEFT):
                    focus_v[0] -= self.PAN_SPEED
                if self.get_keys(glfw.KEY_D, glfw.KEY_RIGHT):
                    focus_v[0] += self.PAN_SPEED
                if self.get_keys(glfw.KEY_S, glfw.KEY_DOWN):
                    focus_v[1] -= self.PAN_SPEED
                if self.get_keys(glfw.KEY_W, glfw.KEY_UP):
                    focus_v[1] += self.PAN_SPEED
                self.state.view.control_focus(focus_v)
        return True

    def _get_selected_tile_coord(self, canvas_rect: np.ndarray) -> \
            tp.Optional[np.ndarray]:
        if not self.state.view:
            return None
        mouse_pos = np.array(self.io.mouse_pos, dtype=np.float64)
        mouse_in_map01 = (mouse_pos - canvas_rect[0]) / canvas_rect[1]
        mouse_in_map01[1] = 1.0 - mouse_in_map01[1]

        if imgui.is_window_hovered():
            tile_coord = self.state.view.trace(coord01=mouse_in_map01)
            if self.state.view.world.is_valid_tile_coord(*tile_coord):
                return tile_coord
        return None

    def get_keys(self, *keys):
        return any(self.io.keys_down[k] for k in keys)

    def _show_tooltip(self):
        if self.state.view is None:
            return
        if self.state.tile_selected:
            coord, tile = self.state.tile_selected
            imgui.begin_tooltip()
            imgui.push_item_width(100)
            imgui.label_text('tile', str(coord))

            # tile details
            if self.state.show_tile_details:
                imgui.label_text('fg.material', f"0x{tile.foreground_material & 0xffff:04X}")
                imgui.label_text('bg.material', f"0x{tile.background_material & 0xffff:04X}")
                imgui.label_text('liquid', f"{tile.liquid & 0xff:02X}")
                imgui.label_text('liquid.level', f"{tile.liquid_level:.2f}")
                imgui.label_text('liquid.pressure', f"{tile.liquid_pressure:.2f}")
                imgui.label_text('collision', f"{tile.collision}")
                imgui.label_text('dungeon_id', f"0x{tile.dungeon_id & 0xffff:04X}")
                imgui.label_text('biome', f"0x{tile.biome & 0xff:02X}")
                imgui.label_text('biome_2', f"0x{tile.biome_2 & 0xff:02X}")
                imgui.label_text('indestructible', f"{tile.indestructible}")

            imgui.pop_item_width()
            imgui.end_tooltip()

# -- gui/windows/usage.py
class UsageWindow(GUIWindow):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.opened = False

    def handle_event(self, event: GUIEventType, arg: WindowName = None):
        if event == GUIEventType.OPEN_WINDOW and arg == WindowName.USER_GUIDE:
            self.opened = True
            self.gui()

    def begin_gui(self) -> bool:
        if self.opened:
            self.begin_window()
            return True
        return False

    def begin_window(self):
        imgui.set_next_window_position(30, 30, imgui.FIRST_USE_EVER)
        _, self.opened = imgui.begin(
            WindowName.USER_GUIDE.value, closable=True,
            flags=imgui.WINDOW_NO_RESIZE |
                  imgui.WINDOW_ALWAYS_AUTO_RESIZE |
                  imgui.WINDOW_NO_SAVED_SETTINGS |
                  imgui.WINDOW_NO_FOCUS_ON_APPEARING)
        if self.opened:
            imgui.bullet_text("Navigate with WASD/arrow-keys")
            imgui.bullet_text("Zoom in/out with mouse wheel")
            # TODO imgui.bullet_text("Right-click on a tile to see details")

# -- gui/app.py
class StarboundMap(GUIElement):

    def __init__(self, world_renderer: WorldRenderer):
        state = GUIState(root=self)
        super().__init__(state)

        self.set_styles()

        self.add_child(MapWindow(self.state, renderer=world_renderer))
        self.add_child(MapControllerWindow(self.state))
        self.add_child(UsageWindow(self.state))
        self.add_child(AboutWindow(self.state))
        self.add_child(JobOverlay(self.state))

    def gui(self):
        self.show_menu_bar()
        self.state.render_params.time_in_seconds = glfw.get_time()  # TODO remove glfw calls

        for child in self.children:
            child.gui()

        # imgui.show_test_window()
        # self.show_debug_window()

    def show_menu_bar(self):
        if imgui.begin_main_menu_bar():
            if imgui.begin_menu("Help"):
                if imgui.menu_item("User Guide")[0]:
                    self.send_event(GUIEventType.OPEN_WINDOW, arg=WindowName.USER_GUIDE)
                if imgui.menu_item("About")[0]:
                    self.send_event(GUIEventType.OPEN_WINDOW, arg=WindowName.ABOUT)
                imgui.end_menu()
            imgui.end_main_menu_bar()

    def show_debug_window(self):
        imgui.label_text("time", '{:.1f}'.format(glfw.get_time()))
        imgui.label_text("fps", '{:.1f}'.format(self.io.framerate))
        imgui.label_text("mouse", '{:.1f}, {:.1f}'.format(self.io.mouse_pos.x,
                                                          self.io.mouse_pos.y))

    def set_styles(self):
        pass


# ---- bridge
app = None
_popup = ""         # the pop up the bridge opened
SELECT_WORLD_AT = (494, 340)     # under the button that opens it: it opens at the pointer


def _child(cls):
    return next(c for c in app.children if isinstance(c, cls))


def _number(value, fallback):
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def draw():
    global app, _popup
    if app is None:
        app = StarboundMap(WorldRenderer())
    state = app.state
    control = _child(MapControllerWindow)
    mapview = _child(MapWindow)
    usage = _child(UsageWindow)
    about = _child(AboutWindow)

    CONFIG[control.CONFIG_SECTION][control.CONFIG_GAME_ROOT] = str(STATE["game_root"])
    control.gamedata.game_root = str(STATE["game_root"])
    control.gamedata.count = int(_number(STATE["worlds"], 0))
    coord = str(STATE["world"])
    if coord and coord not in WORLDS:
        coord = next(iter(WORLDS))
    if coord != (state.view.world.coordinates if state.view else ""):
        if coord:
            control.change_world(coord)             # the original: load it, centre on the player start
        else:
            state.view = None
            mapview.renderer.change_view(None)
    view = state.view
    if view is not None:
        zoom = _number(STATE["zoom"], 0.)
        view.zoom = min(max(view.min_zoom, zoom), view.max_zoom) if np.all(view.canvas_size > 1) else zoom
        focus = STATE["focus"] if isinstance(STATE["focus"], (list, tuple)) and len(STATE["focus"]) == 2 else ()
        start = view.world.metadata['playerStart']
        view.focus = np.array((_number(focus[0], start[0]) if focus else start[0],
                               _number(focus[1], start[1]) if focus else start[1]), dtype=float)
    state.show_tile_details = bool(STATE["show_tile_details"])
    usage.opened = bool(STATE["show_user_guide"])
    about.opened = bool(STATE["show_about"])
    name = str(STATE["job"])
    done = int(min(max(_number(STATE["job_done"], 0), 0), 128))
    job = asyncjob.job
    if not name:
        asyncjob.job = None
    elif job is None or job.params.name != name or job.progress.processed_count != done:
        asyncjob.job = AsyncJob(AsyncJobParameters(name=name), done)

    popup = {"settings": control.POPUP_SETTINGS, "select_world": control.POPUP_SELECT_WORLD}.get(STATE["popup"], "")
    imgui.begin("Map Info")                         # the pop ups belong to the Map Info window
    if popup != _popup and _popup and (imgui.begin_popup_modal(_popup)[0] if _popup == control.POPUP_SETTINGS
                                       else imgui.begin_popup(_popup)):
        imgui.close_current_popup()
        imgui.end_popup()
    _popup = popup
    shown = bool(popup) and imgui.is_popup_open(popup)     # open for a whole frame already
    if popup and not shown:
        imgui.open_popup(popup)     # (again: in the first frame the new windows take the focus and close it)
    if _popup == control.POPUP_SELECT_WORLD:
        imgui.set_next_window_position(*SELECT_WORLD_AT)
        if imgui.begin_popup(_popup):               # the original fills it below
            imgui.end_popup()
    imgui.end()

    app.gui()                                       # the original

    tile = STATE["hover_tile"]
    if view is not None and isinstance(tile, (list, tuple)) and len(tile) == 2 \
            and view.world.is_valid_tile_coord(int(_number(tile[0], -1)), int(_number(tile[1], -1))):
        coord = np.array((int(_number(tile[0], 0)), int(_number(tile[1], 0))))
        state.tile_selected = (coord, view.world.get_tile(*coord))
        state.render_params.tile_selected = coord
        rect = view.clip_rect()                     # where the tile is on the map: the pointer is there
        at01 = np.clip((coord - rect.position) / rect.size, 0., 1.)
        tall = 266 if state.show_tile_details else 40     # the tooltip stays on the screen
        imgui.set_next_window_position(min(8 + at01[0] * 384 + 16, SIZE[0] - 230),
                                       min(127 + (1. - at01[1]) * 364 + 8, SIZE[1] - tall))
        mapview._show_tooltip()                     # the original's tooltip
    imgui.begin("Map Info")
    if shown and not imgui.is_popup_open(_popup):
        _popup = ""                                 # closed in the frame: OK, or a click outside
    imgui.end()

    STATE["popup"] = {control.POPUP_SETTINGS: "settings", control.POPUP_SELECT_WORLD: "select_world"}.get(_popup, "")
    STATE["world"] = state.view.world.coordinates if state.view else ""
    if state.view is not None:
        STATE["zoom"] = round(float(state.view.zoom), 3)
        STATE["focus"] = [int(state.view.focus[0]), int(state.view.focus[1])]
    STATE["show_tile_details"] = state.show_tile_details
    STATE["show_user_guide"] = usage.opened
    STATE["show_about"] = about.opened
    STATE["game_root"] = CONFIG[control.CONFIG_SECTION].get(control.CONFIG_GAME_ROOT, "")
