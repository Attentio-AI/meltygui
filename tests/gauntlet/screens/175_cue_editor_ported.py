"""On-Cue Editor: the map editor of the Cue engine, a small Python 3D game engine (pygame, PyOpenGL, pyimgui).

Ported from https://github.com/caszuu/cue at b39b12f01864a4674e3d255cb4ea3d7b3aa8f345,
cue/editor/on_cue.py and cue/cue_utils.py.
Copyright (c) 2024 caszuu. MIT licence: the text is in the LICENSE beside this file.
"""
import copy
from typing import Callable, Any

import numpy as np
import meltygui_imgui as imgui      # the original: import imgui

TITLE = "On-Cue Editor"
SIZE = (1280, 720)          # CueRenderer((1280, 720)) in start_editor
STATE = {
    "entities": 24,                                 # entities in the open map (the Entity Tree's rows)
    "selected": ["crate_0", "crate_1"],             # selected entities (Collider Tool works on them)
    "editing": ["floor_main", "exit_trigger"],      # entities with an Entity Editor window open
    "filter": "",                                   # the Entity Tree's filter text
    "dev_errors": ["lamp_post_1"],                  # entities whose dev tick raised (red rows, error report)
    "show_entity_tree": True,
    "show_asset_browser": True,
    "show_collider_tool": True,
    "show_model_importer": True,
    "show_dev_console": True,
    "show_perf_overlay": True,
    "edit_mode": 1,                                 # 0 none, 1 move, 2 rotate, 3 scale (the overlay top right)
    "edit_mode_axis": 1,                            # 0 free, 1 X, 2 Y, 3 Z
    "wall_mode": 0,                                 # Collider Tool: 0 none, 1..6 +x +y +z -x -y -z
    "subscene": "r1",                               # Collider Tool: phys subscene id
    "import_meshes": ["Crate_Body", "Crate_Lid", "Crate_Planks"],   # meshes of the imported model, [] none loaded
    "import_mesh": 0,                               # the mesh picked in the Model Importer
    "command": "",                                  # the Dev Console's command input
    "error_msg": "",                                # a message in the "An Error" modal, "" none
}

# ---- stand-ins
# What the editor gets from the engine, pygame, the asset folder and the open map, as fixed sample data.

class Vec3:     # pygame.math.Vector3, the parts the editor uses
    __slots__ = ("x", "y", "z")

    def __init__(self, *v):
        if len(v) == 1:
            v = tuple(v[0])
        self.x, self.y, self.z = (float(c) for c in v) if v else (0., 0., 0.)

    def __iter__(self):
        return iter((self.x, self.y, self.z))

    def __len__(self):
        return 3

    def __getitem__(self, i):
        return (self.x, self.y, self.z)[i]

    def __setitem__(self, i, value):
        setattr(self, "xyz"[i], float(value))

    def __add__(self, o):
        return Vec3(self.x + o[0], self.y + o[1], self.z + o[2])

    def __sub__(self, o):
        return Vec3(self.x - o[0], self.y - o[1], self.z - o[2])

    def __mul__(self, k):
        return Vec3(self.x * k, self.y * k, self.z * k)

    def __truediv__(self, k):
        return Vec3(self.x / k, self.y / k, self.z / k)

    def __repr__(self):
        return f"<Vector3({self.x:g}, {self.y:g}, {self.z:g})>"


class Vec2:     # pygame.math.Vector2
    __slots__ = ("x", "y")

    def __init__(self, *v):
        if len(v) == 1:
            v = tuple(v[0])
        self.x, self.y = (float(c) for c in v) if v else (0., 0.)

    def __iter__(self):
        return iter((self.x, self.y))

    def __repr__(self):
        return f"<Vector2({self.x:g}, {self.y:g})>"


class pg:       # pygame: no modifier key is held
    KMOD_SHIFT = 0x3

    class key:
        @staticmethod
        def get_mods():
            return 0


class Transform:    # cue.components.cue_transform: translate * rotate * scale
    def __init__(self, pos, rot, scale):
        x, y, z = rot
        sx, cx = np.sin(x), np.cos(x)
        sy, cy = np.sin(-y), np.cos(-y)
        sz, cz = np.sin(z), np.cos(z)
        r = np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz, 0],
                      [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz, 0],
                      [-sy, sx * cy, cx * cy, 0],
                      [0, 0, 0, 1]], dtype=np.float32)
        t = np.eye(4, dtype=np.float32)
        t[:3, 3] = tuple(pos)
        s = np.diag((*tuple(scale), 1.)).astype(np.float32)
        self._trans_matrix = t @ r @ s


class CueImguiContext:
    def set_as_current_context(self):
        pass


class FreecamController:
    free_accel = 30

    def __init__(self, camera=None):
        self.camera = camera


class CueSequencer:
    def __init__(self, t):
        self.t = t


class RenderScene:
    pass


class Camera:
    def __init__(self, aspect, fov):
        self.aspect, self.fov = aspect, fov


class _Texture:
    texture_handle = 0
    texture_size = (512, 512)


class _AssetManager:
    asset_dir = "assets/"

    def reset(self):
        pass

    def load_texture(self, path):
        return _Texture()


class _EntityStorage:
    def reset(self):
        pass


class _Renderer:
    fullscreen_imgui_ctx = CueImguiContext()
    draw_call_count = 38
    win_aspect = 1280 / 720
    cpu_frame_time = .00321


class GameState:    # cue.cue_state.GameState, one frame of the editor's loop
    renderer = _Renderer()
    asset_manager = _AssetManager()
    entity_storage = _EntityStorage()
    delta_time = .01668
    cpu_tick_time = .00187
    cpu_render_time = .00321


class _module:      # `from .. import cue_utils as utils`: its functions are in the original part below
    def __getattr__(self, name):
        return globals()[name]


utils = _module()


class filedialpy:   # the native file dialog: always cancelled
    @staticmethod
    def openFile(*args, **kwargs):
        return ""

    @staticmethod
    def saveFile(*args, **kwargs):
        return ""


class map:          # cue.cue_map
    MAP_LOADER_VERSION = 3

    @staticmethod
    def compile_map(path, entity_export_buf):
        pass

    @staticmethod
    def load_en_param_types(data):
        return data


class gizmo:        # cue.rendering.cue_gizmos: lines drawn into the 3D viewport
    @staticmethod
    def draw_box(min_p, max_p, col):
        pass

    @staticmethod
    def draw_line(a, b, col_a, col_b):
        pass


def editor_load_map(path=None):     # on_cue.editor_load_map reads a map file from a file dialog: not here
    pass


def _static_mesh_data():
    return {
        "t_pos": None, # will be filled by "suggested_initial_pos"
        "t_rot": Vec3([0.0, 0.0, 0.0]),
        "t_scale": Vec3([1.0, 1.0, 1.0]),
        "a_model_mesh": "models/icosph.npz",
        "a_model_vshader": "shaders/base_cam.vert",
        "a_model_fshader": "shaders/unlit.frag",
        "a_model_albedo": "textures/def_white.png",
        "a_model_transparent": False,
        "a_model_uniforms": {},
    }


def _phys_aabb_data():
    return {
        "t_pos": None, # will be filled by "suggested_initial_pos"
        "t_scale": Vec3(1., 1., 1.),
        "phys_subscene_id": "",
    }


def _map_trigger_data():
    return {
        "t_pos": None,
        "t_scale": Vec3(2., 2., 2.),
        "next_map": "",
        "enabled_at_start": True,
    }


class _EntityType:
    def __init__(self, default_data):
        self.default_data = default_data


class EntityTypeRegistry:   # the built-in entity types (cue/entities/built_in_manifest.py)
    entity_types = {
        "bt_static_mesh": _EntityType(_static_mesh_data),
        "bt_phys_aabb": _EntityType(_phys_aabb_data),
        "bt_map_trigger": _EntityType(_map_trigger_data),
    }
    entity_names = ["bt_static_mesh", "bt_phys_aabb", "bt_map_trigger"]


class OrderedSet(dict):     # a set that keeps its order, so the Entity Editor windows open in STATE's order
    def __init__(self, items=()):
        super().__init__((i, None) for i in items)

    def add(self, item):
        self[item] = None

    def discard(self, item):
        self.pop(item, None)


def _mesh(path, pos, rot, scale, albedo, fshader="shaders/lit_basic.frag", uniforms=None, transparent=False):
    return ("bt_static_mesh", {
        "t_pos": Vec3(pos), "t_rot": Vec3(rot), "t_scale": Vec3(scale),
        "a_model_mesh": path,
        "a_model_vshader": "shaders/base_cam.vert",
        "a_model_fshader": fshader,
        "a_model_albedo": albedo,
        "a_model_transparent": transparent,
        "a_model_uniforms": {} if uniforms is None else uniforms,
    })


def _aabb(pos, scale, subscene):
    return ("bt_phys_aabb", {"t_pos": Vec3(pos), "t_scale": Vec3(scale), "phys_subscene_id": subscene})


# the open map: maps/level_01.json
MAP_ENTITIES = {
    "floor_main": _mesh("models/cube.npz", (0., -.5, 0.), (0., 0., 0.), (16., 1., 16.), "textures/concrete_01.jpg",
                        uniforms={"u_tint": Vec3(.92, .9, .88), "u_uv_scale": Vec2(8., 8.), "u_roughness": .85}),
    "wall_north": _mesh("models/cube.npz", (0., 2., -8.), (0., 0., 0.), (16., 5., .4), "textures/brick_wall.png"),
    "wall_south": _mesh("models/cube.npz", (0., 2., 8.), (0., 0., 0.), (16., 5., .4), "textures/brick_wall.png"),
    "wall_east": _mesh("models/cube.npz", (8., 2., 0.), (0., 1.5708, 0.), (16., 5., .4), "textures/brick_wall.png"),
    "wall_west": _mesh("models/cube.npz", (-8., 2., 0.), (0., 1.5708, 0.), (16., 5., .4), "textures/brick_wall.png"),
    "crate_0": _mesh("models/crate.npz", (3.2, .5, -4.1), (0., .35, 0.), (1., 1., 1.), "textures/crate_albedo.png"),
    "crate_1": _mesh("models/crate.npz", (4.3, .5, -4.4), (0., -.2, 0.), (1., 1., 1.), "textures/crate_albedo.png"),
    "crate_2": _mesh("models/crate.npz", (3.7, 1.5, -4.2), (0., .9, 0.), (1., 1., 1.), "textures/crate_albedo.png"),
    "stairs_01": _mesh("models/stairs_01.npz", (-5., 0., -5.5), (0., 3.1416, 0.), (1., 1., 1.), "textures/concrete_01.jpg"),
    "door_frame": _mesh("models/door_frame.npz", (0., 0., -7.8), (0., 0., 0.), (1.2, 1.2, 1.2), "textures/def_white.png",
                        fshader="shaders/unlit.frag"),
    "lamp_post_0": _mesh("models/lamp_post.npz", (-6., 0., 6.), (0., 0., 0.), (1., 1., 1.), "textures/lamp_glow.png",
                         uniforms={"u_emission": 2.5, "u_glow": True}),
    "lamp_post_1": _mesh("models/lamp_post_v2.npz", (6., 0., 6.), (0., 0., 0.), (1., 1., 1.), "textures/lamp_glow.png",
                         uniforms={"u_emission": 2.5, "u_glow": True}),
    "terrain_chunk_a": _mesh("models/terrain_chunk_a.npz", (0., -1., 24.), (0., 0., 0.), (4., 1., 4.), "textures/grass_tile.webp",
                             uniforms={"u_uv_scale": Vec2(16., 16.)}),
    "window_glass": _mesh("models/cube.npz", (8., 2.5, 2.), (0., 1.5708, 0.), (2., 1.4, .05), "textures/def_white.png",
                          fshader="shaders/unlit.frag", uniforms={"u_alpha": .35}, transparent=True),
    "floor_main_coll": _aabb((0., -.5, 0.), (16., 1., 16.), ""),
    "wall_north_coll": _aabb((0., 2., -8.), (16., 5., .5), "r1"),
    "wall_south_coll": _aabb((0., 2., 8.), (16., 5., .5), "r1"),
    "wall_east_coll": _aabb((8., 2., 0.), (.5, 5., 16.), "r1"),
    "wall_west_coll": _aabb((-8., 2., 0.), (.5, 5., 16.), "r1"),
    "crates_coll": _aabb((3.75, 1., -4.25), (2.3, 2., 1.4), "r1"),
    "stairs_coll": _aabb((-5., .75, -5.5), (2., 1.5, 3.), "r1.stairs"),
    "exit_trigger": ("bt_map_trigger", {"t_pos": Vec3(0., 1., -7.4), "t_scale": Vec3(1.6, 2.4, .8),
                                        "next_map": "maps/level_02.json", "enabled_at_start": True}),
    "secret_trigger": ("bt_map_trigger", {"t_pos": Vec3(-5., 3., -6.5), "t_scale": Vec3(2., 2., 2.),
                                          "next_map": "maps/secret_01.json", "enabled_at_start": False}),
    "spawn_area_coll": _aabb((0., 1., 5.), (3., 2., 3.), "r1.spawn"),
}

DEV_TICK_ERRORS = {
    "lamp_post_1": "<class 'FileNotFoundError'> exception raised in dev tick: [Errno 2] No such file or directory: "
                   "'assets/models/lamp_post_v2.npz'\nTraceback (most recent call last):\n"
                   "  File \"cue/editor/on_cue.py\", line 1366, in start_editor\n"
                   "  File \"cue/entities/bt_static_mesh.py\", line 36, in dev_tick\n"
                   "  File \"cue/components/cue_model.py\", line 41, in __init__\n"
                   "  File \"cue/cue_assets.py\", line 77, in load_mesh\n"
                   "FileNotFoundError: [Errno 2] No such file or directory: 'assets/models/lamp_post_v2.npz'\n",
}


def _icosphere():
    t = (1. + 5. ** .5) / 2.
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
         (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    return (np.array(v, dtype=np.float32) / np.float32((1. + t * t) ** .5) * .5).flatten()


class MeshCache(dict):      # EditorState.coll_tool_mesh_cache, filled: every model is read as the same small mesh
    def get(self, key, default=None):
        return super().get(key, _icosphere())


class _AiMesh:
    def __init__(self, name, verts, faces):
        self.name = name
        self.vertices = np.zeros((verts, 3), dtype=np.float32)
        self.faces = np.zeros((faces, 3), dtype=np.uint32)

    def __str__(self):
        return self.name


IMPORT_MESH_SIZES = {"Crate_Body": (1248, 624), "Crate_Lid": (312, 156), "Crate_Planks": (2016, 1008),
                     "Crate_Nails": (960, 480), "Crate_Rope": (744, 372)}


class _AiScene:
    def __init__(self, names):
        self.meshes = [_AiMesh(n, *IMPORT_MESH_SIZES.get(n, (480, 240))) for n in names]


class PYASSIMP:     # pyassimp
    class AssimpError(Exception):
        pass

    class postprocess:
        aiProcess_Triangulate = 0x8

    @staticmethod
    def load(path, file_type=None, processing=0):
        raise PYASSIMP.AssimpError("no model files here")


ASSET_TREE = {      # the editor's assets/ folder
    "assets": ["models", "shaders", "textures", "maps", "sounds", "cue_logo.png", "README.txt"],
    "assets/models": ["icosph.npz", "cube.npz", "crate.npz", "stairs_01.npz", "door_frame.npz", "lamp_post.npz",
                      "terrain_chunk_a.npz"],
    "assets/shaders": ["base_cam.vert", "unlit.frag", "lit_basic.frag", "skybox.vert", "skybox.frag"],
    "assets/textures": ["def_white.png", "concrete_01.jpg", "brick_wall.png", "crate_albedo.png", "lamp_glow.png",
                        "grass_tile.webp"],
    "assets/maps": ["test_room.json", "level_01.json", "level_02.json", "secret_01.json"],
    "assets/sounds": ["footstep_01.wav", "footstep_02.wav", "door_open.ogg"],
}


def _norm(p):
    return "/".join(part for part in p.split("/") if part)


class os:           # the asset folder, read from ASSET_TREE
    class path:
        @staticmethod
        def exists(p):
            p = _norm(p)
            return p in ASSET_TREE or os.path.isfile(p)

        @staticmethod
        def isfile(p):
            d, _, name = _norm(p).rpartition("/")
            return name in ASSET_TREE.get(d, ()) and (d + "/" + name) not in ASSET_TREE

        @staticmethod
        def basename(p):
            return p.replace("\\", "/").rpartition("/")[2]

        @staticmethod
        def splitext(p):
            base = os.path.basename(p)
            i = base.rfind(".")
            return (p, "") if i <= 0 else (p[:len(p) - len(base) + i], base[i:])

        @staticmethod
        def join(*parts):
            return "/".join(parts)

    @staticmethod
    def listdir(p):
        return list(ASSET_TREE.get(_norm(p), ()))


LOG = [     # what the engine and the editor logged so far: (colour, line) as cue_utils.log_buffer holds it
    (None, "[info] [bootstrap] starting the On-Cue Editor"),
    (None, "[info] [renderer] OpenGL 4.6 (Core Profile) Mesa 24.0.5, GLSL 4.60"),
    (None, "[info] [renderer] created a 1280x720 window, vsync on"),
    ((.2, .2, .8), "[debug] [assets] shader cache: 5 programs, 0 rebuilt"),
    (None, "[info] [editor] Loading map file assets/maps/level_01.json.."),
    ((.8, .8, .2), "[warn] [assets] texture textures/grass_tile.webp has no mipmaps, generating"),
    (None, "[info] [assets] loaded 7 meshes, 6 textures (14.2 MiB)"),
    ((1., .35, .35), "[error] [dev] lamp_post_1: No such file or directory: 'assets/models/lamp_post_v2.npz'"),
    ((.7, .7, .7), "[user] phys_debug 1"),
    (None, "[info] [phys] debug draw on (9 aabbs, 3 subscenes)"),
    ((.7, .7, .7), "[user] list_ents bt_map_trigger"),
    (None, "[info] exit_trigger -> maps/level_02.json (enabled)"),
    (None, "[info] secret_trigger -> maps/secret_01.json (disabled)"),
    (None, "[info] [editor] Compiling map file assets/maps/level_01.json.."),
    ((.8, .8, .2), "[warn] [editor] Test mode cannot be used before the map is saved to disk, please save map first"),
    ((.2, .2, .8), "[debug] [seq] 3 sequences scheduled, 0 overdue"),
    ((.7, .7, .7), "[user] reload_assets"),
    (None, "[info] [assets] reloaded 2 changed files"),
]


# ---- original
# -- cue/cue_utils.py
# == Cue Utilities ==

bold_escape = "\x1b[1m"
error_escape = f"{bold_escape}\x1b[31m"
warning_escape = f"{bold_escape}\x1b[33m"
debug_escape = f"{bold_escape}\x1b[94m"
reset_escape = "\x1b[0m"

debug_col = (.2, .2, .8)
con_col = (.7, .7, .7)
warn_col = (.8, .8, .2)
error_col = (1., .35, .35)

log_buffer: list[tuple[tuple | None, str]] = []

def debug(message: str) -> None:
    print(f"[{debug_escape}debug{reset_escape}] {message}")
    log_buffer.append((debug_col, f"[debug] {message}"))

def console(cmd: str) -> None:
    print(f"[{bold_escape}user{reset_escape}] {cmd}")
    log_buffer.append((con_col, f"[user] {cmd}"))

def info(message: str) -> None:
    print(f"[{bold_escape}info{reset_escape}] {message}")
    log_buffer.append((None, f"[info] {message}"))

def warn(message: str) -> None:
    print(f"[{warning_escape}warn{reset_escape}] {message}")
    log_buffer.append((warn_col, f"[warn] {message}"))

def error(message: str) -> None:
    print(f"[{error_escape}error{reset_escape}] {message}")
    log_buffer.append((error_col, f"[error] {message}"))

# matrix transform utils
# again everything is sourced from https://songho.ca/index.html or https://en.wikipedia.org/wiki/Rotation_matrix
# == dev utils ==


# a imgui.begin helper that will add "overlay-like" attribs, can be used inplace of a imgui.begin
def begin_dev_overlay(id: str, corner: int = 0, flags: int = 0):
    overlay_flags = imgui.WINDOW_NO_DECORATION | imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_SAVED_SETTINGS | imgui.WINDOW_NO_FOCUS_ON_APPEARING | imgui.WINDOW_NO_NAV | imgui.WINDOW_NO_MOVE
    pad = 10

    viewport = imgui.get_main_viewport()
    win_pos_x = viewport.work_pos.x + viewport.work_size.x - pad if (corner & 1) else viewport.work_pos.x + pad
    win_pos_y = viewport.work_pos.y + viewport.work_size.y - pad if (corner & 2) else viewport.work_pos.y + pad

    imgui.set_next_window_position(win_pos_x, win_pos_y, pivot_x=1. if (corner & 1) else 0., pivot_y=1. if (corner & 2) else 0.)
    imgui.set_next_window_bg_alpha(.35)

    return imgui.begin(id, flags=overlay_flags | flags)

from typing import Callable

cmd_buffer: str = ""
cmd_callbacks: dict[str, Callable[[list[str]], None]] = {}

# a simple developer console, returns if the console is still open
def show_developer_console() -> bool:
    global cmd_buffer
    GameState.renderer.fullscreen_imgui_ctx.set_as_current_context()

    imgui.set_next_window_size(450, 350, condition=imgui.FIRST_USE_EVER)

    if not imgui.begin("Dev Console", closable=True)[1]:
        imgui.end()
        return False
    
    # scroll box

    height_reserve = imgui.get_style().item_spacing.y + imgui.get_frame_height_with_spacing()
    with imgui.begin_child("ScrollBox", height=-height_reserve, border=True, flags=imgui.WINDOW_HORIZONTAL_SCROLLING_BAR):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, 2))

        for line in log_buffer:            
            if line[0] is not None:
                imgui.push_style_color(imgui.COLOR_TEXT, *line[0])

            imgui.text_unformatted(line[1])

            if line[0] is not None:
                imgui.pop_style_color()
            
        if imgui.get_scroll_y() >= imgui.get_scroll_max_y():
            imgui.set_scroll_here_y(1.)

        imgui.pop_style_var()

    imgui.separator()

    # console prompt

    input_flags = imgui.INPUT_TEXT_ENTER_RETURNS_TRUE | imgui.INPUT_TEXT_CALLBACK_COMPLETION | imgui.INPUT_TEXT_CALLBACK_HISTORY
    enter_input, cmd_buffer = imgui.input_text("Command Input", cmd_buffer, flags=input_flags)

    if enter_input:
        cmd_parts = cmd_buffer.strip().split(' ')

        if cmd_buffer.strip() != "":
            cb = cmd_callbacks.get(cmd_parts[0], None)
            if cb is None:
                error(f"No command named \"{cmd_parts[0]}\" found")
            else:
                console(f"{cmd_buffer}")
                cb(cmd_parts[1:])

            cmd_buffer = ""
    
    imgui.set_item_default_focus()
    if enter_input:
        imgui.set_keyboard_focus_here(-1)

    imgui.end()
    return True

def add_dev_command(cmd: str, cb: Callable[[list[str]], None]):
    if cmd in cmd_callbacks:
        raise ValueError(f"The command \"{cmd}\" was already added!")
    
    cmd_callbacks[cmd] = cb

def show_perf_overlay(corner: int = 0):
    win_flags = imgui.WINDOW_NO_DECORATION | imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_SAVED_SETTINGS | imgui.WINDOW_NO_FOCUS_ON_APPEARING | imgui.WINDOW_NO_NAV | imgui.WINDOW_NO_MOVE
    pad = 10

    viewport = imgui.get_main_viewport()
    win_pos_x = viewport.work_pos.x + viewport.work_size.x - pad if (corner & 1) else viewport.work_pos.x + pad
    win_pos_y = viewport.work_pos.y + viewport.work_size.y - pad if (corner & 2) else viewport.work_pos.y + pad

    imgui.set_next_window_position(win_pos_x, win_pos_y, pivot_x=1. if (corner & 1) else 0., pivot_y=1. if (corner & 2) else 0.)
    imgui.set_next_window_bg_alpha(.35)

    with imgui.begin("Perf overlay", flags=win_flags):
        imgui.text("Performace overlay")
        imgui.separator()

        imgui.text(f"Frame time: {round(GameState.delta_time * 1000, 2)}ms")

        imgui.spacing(); imgui.spacing()

        imgui.text(f"Tick time: {round(GameState.cpu_tick_time * 1000, 2)}ms")
        imgui.text(f"Cpu render time: {round(GameState.cpu_render_time * 1000, 2)}ms")

        imgui.spacing(); imgui.spacing()

        imgui.text(f"Draw call count: {GameState.renderer.draw_call_count}")

# -- cue/editor/on_cue.py
# == On-Cue Editor ==

EDITOR_ASSET_DIR = "assets/"
EDITOR_TEST_PLAY_CALLBACK = lambda map_path: utils.error("[editor] Test play callback not provided by launch script, can't Test play.")

# editors global state
class EditorState:
    # == viewport state ==
        
    ui_ctx: CueImguiContext
    editor_freecam: FreecamController
    
    error_msg: str | None = None

    # mode enum:
    #  0 - normal / none
    #  1 - move (key g)
    #  -1 - undo move
    #  2 - rotate (key r)
    #  -2 - undo rotate
    #  3 - scale (key f)
    #  -3 - undo scale
    edit_mode: int = 0

    # initial mouse position on edit mode change
    edit_mode_initial_mouse: tuple[int, int] | None = None

    # axis mode enum:
    #  0 - no axis / free
    #  1 - x axis
    #  2 - y axis
    #  3 - z axis
    edit_mode_axis: int = 0

    # == ui state ==

    is_settings_win_open: bool = False
    is_model_importer_open: bool = False
    is_entity_tree_open: bool = False
    is_asset_browser_open: bool = False
    is_collider_tool_open: bool = False

    is_perf_overlay_open: bool = False
    is_dev_con_open: bool = False

    on_ensure_saved_success: Callable[[], None] | None = None
    entity_tree_filter: str = ""

    drag_drop_payload_buffer: dict[int, Any] = {}
    next_payload_id: int = 0

    # == model import state ==

    assimp_scene: Any | None = None
    assimp_path: str | None = None

    assimp_sel_mesh: int = 0
    assimp_mesh_scale: np.ndarray = np.array([1., 1., 1.], dtype=np.float32)
    assimp_saved_msg: str | None = None

    # == tool states ==

    coll_tool_padding: Vec3 = Vec3()
    coll_tool_preview_enabled: bool = True
    coll_tool_coll_name: str = "new_entity_coll"
    coll_tool_wall_axis: int = 0
    coll_tool_subscene_id: str = ""
    
    coll_tool_mesh_cache: dict[str, np.ndarray] = {}

    # == map state ==

    map_file_path: str | None = None
    has_unsaved_changes: bool = False

    # == entity state ==

    # stores the maps entity datas; dict[en_name, tuple[en_type, en_data]]
    entity_data_storage: dict[str, tuple[str, dict]]

    # storage for entity type specific editor states
    dev_tick_storage: dict[str, Any]
    # stores dev tick error messages they may come up
    dev_tick_errors: dict[str, str]

    # currently editor-wide selected entity
    selected_entities: set[str] = set()
    focus_entity: str | None = None

    # entities currently with a editor panel open, don't have to be selected
    entities_in_editing: set[str] = set()
    # the editor panel (imgui window) ids map from entity names (persistent only for the current session; isn't saved)
    entity_editor_ids: dict[str, int] = {}
    next_editor_id: int = 0

def reset_editor_ui():
    EditorState.is_settings_win_open = False
    EditorState.on_ensure_saved_success = None

# the last data dump before crashing, trying to lose minimal data here...
def editor_error(msg: str) -> None:
    utils.error(msg)

    EditorState.error_msg = msg

# == editor map defs ==

def ensure_map_saved(on_success: Callable[[], None]) -> bool:
    if EditorState.has_unsaved_changes == False:
        on_success()
        return False

    imgui.open_popup("Unsaved Changes")
    EditorState.on_ensure_saved_success = on_success

    return True

# init a default map to act as a background or as a new map
def editor_new_map():
    EditorState.map_file_path = None
    EditorState.has_unsaved_changes = False
    EditorState.entity_data_storage = {}
    EditorState.dev_tick_storage = {}
    EditorState.dev_tick_errors = {}
    EditorState.selected_entities = set()
    EditorState.focus_entity = None
    EditorState.entities_in_editing = set()
    
    reset_editor_ui()
    
    GameState.entity_storage.reset()
    GameState.asset_manager.reset() # catch asset changes on map reloads
    GameState.sequencer = CueSequencer(0.) # to del all scheduled seqs
    GameState.active_scene = RenderScene()
    GameState.active_camera = Camera(GameState.renderer.win_aspect, 70)

    EditorState.editor_freecam = FreecamController(GameState.active_camera)

def editor_save_map(path: str | None = None) -> None:
    if path == None:
        path = filedialpy.saveFile(title="Save map file", filter=["*.json"])
        
        if not path: # cancel
            return

        EditorState.map_file_path = path
    
    utils.info(f"[editor] Compiling map file {path}..")

    # create entity exports

    entity_export_buf = {}

    for en_name, en in EditorState.entity_data_storage.items():
        entity_export_buf[en_name] = (en[0], en[1])

    # compile map file

    map.compile_map(path, entity_export_buf)

    EditorState.has_unsaved_changes = False

# == editor entity defs ==

def handle_entity_rename(old_name: str, new_name: str) -> bool:
    # validate rename

    if not new_name: # no empty names
        return False

    if new_name in EditorState.entity_data_storage: # name conflict
        return False

    # handle renaming in all places where this entity might be refered to
    EditorState.entity_data_storage[new_name] = EditorState.entity_data_storage.pop(old_name)
    EditorState.entity_editor_ids[new_name] = EditorState.entity_editor_ids.pop(old_name)
    EditorState.dev_tick_storage.pop(old_name, None) # just discard it to be sure
    EditorState.dev_tick_errors.pop(old_name, None)

    EditorState.entities_in_editing.discard(old_name)
    EditorState.entities_in_editing.add(new_name)

    if old_name in EditorState.selected_entities:
        EditorState.selected_entities.discard(old_name)
        EditorState.selected_entities.add(new_name)
    
    return True

def add_new_prop(en_data: dict[str, Any], start_name: str, start_value: Any):
    if not start_name in en_data:
        en_data[start_name] = start_value
        return
    
    i = 1
    while True:
        start_name_extended = f"{start_name}_{i}"
        if not start_name_extended in en_data:
            en_data[start_name_extended] = start_value
            return
        
        i += 1

def props_editor_ui(props_id: str, props_to_edit: dict) -> bool:
    imgui.push_id(props_id)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0., 0., 0., 0.)

    imgui.spacing()

    changed_data = False
    with imgui.begin_table("Entity Properties", 2, imgui.TABLE_BORDERS | imgui.TABLE_RESIZABLE):
        imgui.table_next_row()
        imgui.table_next_column()
        imgui.text("prop")
        
        imgui.table_next_column()
        imgui.text("value")

        for prop, value in dict(props_to_edit).items():
            imgui.push_id(prop)

            # prop name
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.push_item_width(-imgui.FLOAT_MIN)

            changed_name, new_prop = imgui.input_text("##prop", prop, flags=imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
            if changed_name and not (new_prop in props_to_edit or not new_prop):
                    # new prop name, rename it
                    props_to_edit[new_prop] = props_to_edit.pop(prop)
                    imgui.pop_id()
                    imgui.push_id(new_prop)
                    prop = new_prop

            changed_data |= changed_name

            imgui.pop_item_width()

            # prop value
            imgui.table_next_column()
            imgui.push_item_width(-imgui.FLOAT_MIN)

            if isinstance(value, bool):
                imgui.pop_style_color()
                imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + imgui.get_content_region_available_width() * .5 - imgui.get_style().frame_padding[0] * 2.)

                changed_val, val = imgui.checkbox("##val", value)
                props_to_edit[prop] = val

                imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0., 0., 0., 0.)
            elif isinstance(value, int | float):
                changed_val, val = imgui.drag_float("##val", value, .01)
                props_to_edit[prop] = val
            elif isinstance(value, Vec2):
                changed_val, val = imgui.drag_float2("##val", value.x, value.y, .01)
                props_to_edit[prop] = Vec2(val)
            elif isinstance(value, Vec3):
                changed_val, val = imgui.drag_float3("##val", value.x, value.y, value.z, .01)
                props_to_edit[prop] = Vec3(val)
            elif isinstance(value, str):
                changed_val, val = imgui.input_text("##val", value)
                props_to_edit[prop] = val
            # elif isinstance(value, list):
            elif isinstance(value, dict):
                imgui.pop_style_color()
                changed_val = props_editor_ui(prop, value)
                imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0., 0., 0., 0.)
            else:
                imgui.text_disabled(repr(value))
                changed_val = False

            # prop drag n drop

            # with imgui.begin_drag_drop_source() as drag_drop_src:
            #         if drag_drop_src.dragging:
            #             # store into drag_drop buffer
            #             EditorState.drag_drop_payload_buffer[EditorState.next_payload_id] = props_to_edit[prop]
            # 
            #             imgui.set_drag_drop_payload("any_arbit", EditorState.next_payload_id.to_bytes(4, 'little'))
            #             imgui.text_disabled(repr(props_to_edit[prop]))
            # 
            #             EditorState.next_payload_id += 1

            with imgui.begin_drag_drop_target() as drag_drop_dst:
                if drag_drop_dst.hovered:
                    payload = imgui.accept_drag_drop_payload("any_arbit")
                    if payload is not None:
                        payload_id = int.from_bytes(payload, 'little')
                        props_to_edit[prop] = EditorState.drag_drop_payload_buffer.pop(payload_id)
                        changed_val = True

            changed_data |= changed_val

            imgui.pop_item_width()
            imgui.pop_id()

    imgui.pop_style_color()

    # add button

    if imgui.small_button("add prop"):
        imgui.open_popup("##add_prop")

    if imgui.is_item_hovered():
        imgui.begin_tooltip()
        imgui.text("Adds a new prop to entity props.")
        imgui.end_tooltip()

    # delete button

    imgui.same_line()
    if imgui.small_button("delete prop"):
        imgui.open_popup("##delete_prop")

    if imgui.is_item_hovered():
        imgui.begin_tooltip()
        imgui.text("Deletes a prop from entity props.")
        imgui.end_tooltip()
    
    # add menu

    if imgui.begin_popup("##add_prop"):
        imgui.text("Select prop type to add")
        imgui.separator()

        if imgui.selectable("Boolean")[0]:
            add_new_prop(props_to_edit, "new_bool", False)
            imgui.close_current_popup()

        if imgui.selectable("Number")[0]:
            add_new_prop(props_to_edit, "new_float", 0.)
            imgui.close_current_popup()

        if imgui.selectable("Vector 2")[0]:
            add_new_prop(props_to_edit, "new_vec2", Vec2())
            imgui.close_current_popup()

        if imgui.selectable("Vector 3")[0]:
            add_new_prop(props_to_edit, "new_vec3", Vec3())
            imgui.close_current_popup()

        if imgui.selectable("String / Path")[0]:
            add_new_prop(props_to_edit, "new_str", "")
            imgui.close_current_popup()

        if imgui.selectable("Sub-Properties")[0]:
            add_new_prop(props_to_edit, "new_props", {})
        
        imgui.end_popup()

    # delete menu
    
    if imgui.begin_popup("##delete_prop"):
        imgui.text("Select prop to delete")
        imgui.separator()

        for prop in props_to_edit.keys():
            if imgui.selectable(prop)[0]:
                props_to_edit.pop(prop)
                imgui.close_current_popup()
                break
        
        imgui.end_popup()

    imgui.spacing()
    imgui.pop_id()
    return changed_data

def entity_edit_ui(en_name: str):
    edit_id = EditorState.entity_editor_ids.setdefault(en_name, EditorState.next_editor_id)
    if edit_id == EditorState.next_editor_id:
        EditorState.next_editor_id += 1

    imgui.set_next_window_size(500, 350, imgui.FIRST_USE_EVER)

    expanded, opened = imgui.begin(f"Entity Editor - {en_name}###entity_edit_{edit_id}", closable=True, flags=imgui.WINDOW_NO_SAVED_SETTINGS)
    if opened:
        if not expanded:
            imgui.end()
            return # unless we return here, imgui crashes

        if EditorState.focus_entity is not None and EditorState.focus_entity == en_name:
            imgui.set_window_focus()
            EditorState.focus_entity = None

        # entity header

        en_type, en_data = EditorState.entity_data_storage[en_name]

        imgui.push_item_width(imgui.get_content_region_available()[0] * .3)
        changed_name, new_en_name = imgui.input_text("entity name", en_name); imgui.same_line()
        changed_type, new_en_type_id = imgui.combo("entity type", EntityTypeRegistry.entity_names.index(en_type), EntityTypeRegistry.entity_names)
        imgui.pop_item_width()

        if changed_name:
            if handle_entity_rename(en_name, new_en_name):
                EditorState.has_unsaved_changes = True
                en_name = new_en_name

        if changed_type:
            # handle cleanup and change of the entity type
            new_en_type = EntityTypeRegistry.entity_names[new_en_type_id]
            en_data = EntityTypeRegistry.entity_types[new_en_type].default_data()

            EditorState.entity_data_storage[en_name] = (new_en_type, en_data)
            EditorState.dev_tick_storage.pop(en_name, None) # discard probably uncompatable editor state
            EditorState.dev_tick_errors.pop(en_name, None)

            EditorState.has_unsaved_changes = True
            en_type = new_en_type

        imgui.separator()

        # entity props

        imgui.text("entity props:")
        imgui.indent()

        changed_data = props_editor_ui("__entity_data", en_data)
        imgui.spacing()
        imgui.unindent()

        dev_error = EditorState.dev_tick_errors.get(en_name, None)
        if dev_error is not None:
            imgui.text("entity status:")
            imgui.same_line()
            with imgui.begin_child("dev_tick_report", border=True):
                imgui.push_style_color(imgui.COLOR_TEXT, 1., .35, .35, 1.)
                imgui.text_wrapped(dev_error)
                imgui.pop_style_color()
        else:
            imgui.text("entity status: no entity errors.")

        if changed_data:
            EditorState.dev_tick_storage.pop(en_name, None) # delete previos state to reload entity with changes
            EditorState.dev_tick_errors.pop(en_name, None)
            EditorState.has_unsaved_changes = True

    else:
        # editor panel closed
        EditorState.entities_in_editing.discard(en_name)

    imgui.end()

def get_new_entity_name(initial_name: str = "new_entity") -> str:
    en_name = initial_name
    
    if en_name in EditorState.entity_data_storage:
        stripped_name = initial_name.strip("0123456789")
        
        if stripped_name.endswith("_"):
            stripped_name = stripped_name[:-1]
        else:
            stripped_name = initial_name

        i = 0
        while True:
            en_name = f"{stripped_name}_{i}"
            if not en_name in EditorState.entity_data_storage:
                break

            i += 1
    
    return en_name

def editor_create_entity():
    new_en = ("bt_static_mesh", EntityTypeRegistry.entity_types["bt_static_mesh"].default_data())
    en_name = get_new_entity_name()

    EditorState.has_unsaved_changes = True

    EditorState.entity_data_storage[en_name] = new_en
    EditorState.selected_entities = {en_name}

    # immidatelly open an editor for the entity
    EditorState.entities_in_editing.add(en_name)

def editor_duplicate_entity():
    if not EditorState.selected_entities:
        return

    new_sel = set()

    for en in EditorState.selected_entities:
        orig_en = EditorState.entity_data_storage[en]

        new_en = (orig_en[0], copy.deepcopy(orig_en[1]))
        en_name = get_new_entity_name(en)

        EditorState.entity_data_storage[en_name] = new_en
        new_sel.add(en_name)

        # immidatelly open an editor for the entity
        EditorState.entities_in_editing.add(en_name)

    EditorState.selected_entities = new_sel
    EditorState.has_unsaved_changes = True

def editor_delete_entity(next_to_select: str | None = None):
    if not EditorState.selected_entities:
        return

    EditorState.has_unsaved_changes = True

    for en in EditorState.selected_entities:
        EditorState.entity_data_storage.pop(en)
        
        EditorState.entities_in_editing.discard(en) # close the entities editing panel if was open
        EditorState.dev_tick_storage.pop(en, None) # cleanup dev state (if any) to save memory
    
    if next_to_select is not None:
        EditorState.selected_entities = {next_to_select}
    else:
        EditorState.selected_entities = set()

def entity_tree_ui():
    imgui.set_next_window_size(305, 350, condition=imgui.FIRST_USE_EVER)

    with imgui.begin("Entity Tree", None):
        add_en = imgui.button("+")
        if imgui.is_item_hovered():
            imgui.begin_tooltip()
            imgui.text("Create an entity"); imgui.same_line()
            # imgui.text_colored("(Ctrl+a)", .5, .5, .5, 1.)
            imgui.end_tooltip()

        imgui.same_line()
        
        del_en = imgui.button("-")
        if imgui.is_item_hovered():
            imgui.begin_tooltip()
            imgui.text("Delete an entity"); imgui.same_line()
            # imgui.text_colored("(Ctrl+Del)", .5, .5, .5, 1.)
            imgui.end_tooltip()

        imgui.same_line()

        dup_en = imgui.button("d")
        if imgui.is_item_hovered():
            imgui.begin_tooltip()
            imgui.text("Duplicate an entity"); imgui.same_line()
            # imgui.text_colored("(Ctrl+d)", .5, .5, .5, 1.)
            imgui.end_tooltip()

        imgui.same_line()

        imgui.push_item_width(imgui.get_content_region_available()[0] * .8)
        _, EditorState.entity_tree_filter = imgui.input_text("filter", value=EditorState.entity_tree_filter)
        filter_state = EditorState.entity_tree_filter
        imgui.pop_item_width()

        next_in_filter: str | None = None
        last_was_selected: bool = False

        if imgui.begin_child("entity_tree_list", 0, 0, True):
            for name, en in EditorState.entity_data_storage.items():
                if filter_state not in name:
                    continue

                has_error = EditorState.dev_tick_errors.get(name, None) is not None
                if has_error:
                    imgui.push_style_color(imgui.COLOR_TEXT, 1., .35, .35, 1.)

                clicked, selected = imgui.selectable(name, selected=name in EditorState.selected_entities)
                if clicked:
                    EditorState.focus_entity = name

                    if pg.key.get_mods() & pg.KMOD_SHIFT:
                        EditorState.selected_entities.add(name)
                    else:
                        EditorState.selected_entities = {name}
                
                if has_error:
                    imgui.pop_style_color()

                # open entities editor on double click
                if imgui.is_item_hovered() and imgui.is_mouse_double_clicked(imgui.MOUSE_BUTTON_LEFT):
                    EditorState.entities_in_editing.add(name)

                # check for getting next selection in order
                if selected:
                    last_was_selected = True
                elif last_was_selected:
                    last_was_selected = False
                    next_in_filter = name

                imgui.same_line()
                imgui.text_colored(f"({en[0]})", .5, .5, .5, 1.)
            
            imgui.end_child()
        
        if add_en:
            editor_create_entity()
        
        if del_en:
            editor_delete_entity(next_in_filter)

        if dup_en:
            editor_duplicate_entity()

# == editor asset importer ==

try:
    assimp = PYASSIMP  # was: import pyassimp as assimp
    assimp_supported = True
except:
    utils.warn("Failed to import assimp, Model Importer will not work!")
    assimp_supported = False

def model_import_ui() -> None:
    with imgui.begin("Model Importer", None):
        if not assimp_supported:
            imgui.text("Failed to import Assimp, make sure Assimp is properly\ninstalled before using the Model Importer!")
            return

        if imgui.button("Import External Model"):
            # import a model file using assimp

            EditorState.assimp_path = filedialpy.openFile(title="Open a model file")
            
            if not EditorState.assimp_path:
                return

            try:
                # try load the model scene
                with assimp.load(EditorState.assimp_path, None, processing=assimp.postprocess.aiProcess_Triangulate) as scene:
                    utils.info(f"[editor] Imported an external model file: {EditorState.assimp_path}")
                    EditorState.assimp_scene = scene

            except assimp.AssimpError as e:
                utils.error(f"Failed to load a model file {EditorState.assimp_path}: {e}")
                EditorState.assimp_scene = None
            except ValueError as e:
                utils.error(f"Failed to load a model file {EditorState.assimp_path}: {e}")
                EditorState.assimp_scene = None
            
            except: # all-catch to prevent editor crash
                utils.error(f"Failed to load a model file {EditorState.assimp_path}")
                EditorState.assimp_scene = None

            EditorState.assimp_saved_msg = None
            EditorState.assimp_sel_mesh = 0
            EditorState.assimp_mesh_scale = np.array([1., 1., 1.], dtype=np.float32)
            
        imgui.same_line()
        imgui.text(f"Model File: {None if EditorState.assimp_path is None else os.path.basename(EditorState.assimp_path)}")
        
        imgui.separator()

        with imgui.begin_tab_bar("Model Importer Tab Bar"):
            if imgui.begin_tab_item("Mesh Data")[0]:
                # mesh importer

                if EditorState.assimp_scene is not None:
                    reload_model, EditorState.assimp_sel_mesh = imgui.combo("selected mesh", EditorState.assimp_sel_mesh, [str(m) for m in EditorState.assimp_scene.meshes])
                    reload_scale, scale = imgui.drag_float3("mesh scale", *EditorState.assimp_mesh_scale)
                    if reload_scale:
                        EditorState.assimp_mesh_scale = np.array(scale, dtype=np.float32)

                    imgui.spacing(); imgui.spacing()

                    imgui.text(f"Mesh vertex count: {len(EditorState.assimp_scene.meshes[EditorState.assimp_sel_mesh].vertices)}")
                    imgui.text(f"Mesh index count: {len(EditorState.assimp_scene.meshes[EditorState.assimp_sel_mesh].faces) * 3}")
                else:
                    reload_model, EditorState.assimp_sel_mesh = imgui.combo("selected mesh", 0, [])
                    reload_scale, scale = imgui.drag_float3("mesh scale", *EditorState.assimp_mesh_scale)
                    if reload_scale:
                        EditorState.assimp_mesh_scale = np.array(scale, dtype=np.float32)

                    imgui.spacing(); imgui.spacing()

                    imgui.text(f"Mesh vertex count: No mesh")
                    imgui.text(f"Mesh index count: No mesh")

                if reload_model:
                    EditorState.assimp_saved_msg = None
                    EditorState.assimp_mesh_scale = np.array([1., 1., 1.], dtype=np.float32)

                imgui.spacing(); imgui.spacing()

                if imgui.button("Save as a Cue Mesh") and not EditorState.assimp_path is None and not EditorState.assimp_scene is None:
                    save_path = filedialpy.saveFile(os.path.splitext(os.path.basename(EditorState.assimp_path))[0])
                    
                    mesh = EditorState.assimp_scene.meshes[EditorState.assimp_sel_mesh]
                    vert_count = len(mesh.vertices)
                    face_count = len(mesh.faces)

                    if not save_path:
                        imgui.end_tab_item()
                        return

                    vert_buf = np.empty((3 * vert_count,), dtype=np.float32)
                    norm_buf = np.empty((3 * vert_count,), dtype=np.float32)
                    uv_buf = np.empty((2 * vert_count,), dtype=np.float32)

                    elem_buf = np.empty((3 * face_count,), dtype=np.uint32)

                    # fill vert_buf

                    if not mesh.normals.any():
                        raise ValueError("No mesh normal components!")

                    if not mesh.texturecoords.any():
                        raise ValueError("No UV components!")

                    vert_buf[:] = (mesh.vertices * EditorState.assimp_mesh_scale).flatten()
                    norm_buf[:] = mesh.normals.flatten()

                    for vi in range(vert_count):
                        uv_buf[vi * 2:vi * 2 + 2] = mesh.texturecoords[0][vi][:2] # only using the first uv coords array, assuming this is correct?

                    # fill elem_buf
                    elem_buf[:] = mesh.faces.flatten()

                    # export to a game ready numpy archive
                    np.savez(save_path, vert_data=vert_buf, norm_data=norm_buf, uv_data=uv_buf, elem_data=elem_buf)

                    utils.info(f"[editor] Saved a new mesh file to {save_path}!")
                    EditorState.assimp_saved_msg = f"Saved to {os.path.basename(save_path)}!"
                
                if EditorState.assimp_saved_msg is not None:
                    imgui.same_line()
                    imgui.text(EditorState.assimp_saved_msg)

                imgui.end_tab_item()

# == specific editor tool ui ==

# currently only supports any entity with standard ModelRenderer and Transform entity data params, assuming Transform is world space
def compute_model_bounds(en_data: dict) -> tuple[Vec3, Vec3]:
    # fetch relevant data from model entity
    test_trans = Transform(en_data["t_pos"], en_data["t_rot"], en_data["t_scale"])
    
    vert_data = EditorState.coll_tool_mesh_cache.get(en_data["a_model_mesh"], None)
    if vert_data is None:
        with np.load(os.path.join(GameState.asset_manager.asset_dir, en_data["a_model_mesh"])) as mesh_data:
            vert_data = mesh_data["vert_data"]
            EditorState.coll_tool_mesh_cache[en_data["a_model_mesh"]] = vert_data

    vert_count = vert_data.shape[0] // 3
    axis_bins = np.zeros((3, vert_count))

    # transform the vertex data
    for i in range(vert_count):
        world_vert = test_trans._trans_matrix @ np.array((*vert_data[i * 3: i * 3 + 3], 1.), dtype=np.float32)

        axis_bins[0,i] = world_vert[0]
        axis_bins[1,i] = world_vert[1]
        axis_bins[2,i] = world_vert[2]

    # minmax transformed data
    min_p = Vec3(np.min(axis_bins[0]), np.min(axis_bins[1]), np.min(axis_bins[2]))
    max_p = Vec3(np.max(axis_bins[0]), np.max(axis_bins[1]), np.max(axis_bins[2]))

    return (min_p, max_p)

def collider_tool_ui():
    with imgui.begin("Collider Tool"):
        _, tool_mode = imgui.combo("tool mode", 0, ["AABBs"])

        # none or invalid selected
        # box scale or padding

        imgui.separator()

        if tool_mode == 0: # AABB wrapping mode
            selected_count = len(EditorState.selected_entities)

            for en in EditorState.selected_entities:
                t = EditorState.entity_data_storage[en][0]

                if t != "bt_static_mesh":
                    selected_count = -1
                    break

            if EditorState.focus_entity is not None:
                EditorState.coll_tool_coll_name = EditorState.focus_entity
                
                stripped_name = EditorState.coll_tool_coll_name.strip("0123456789")
                if stripped_name.endswith("_"):
                    EditorState.coll_tool_coll_name = stripped_name[:-1]

                EditorState.coll_tool_coll_name += "_coll"

            _, padding = imgui.drag_float3("aabb padding", *EditorState.coll_tool_padding, change_speed=.01)
            EditorState.coll_tool_padding = Vec3(padding)

            _, EditorState.coll_tool_wall_axis = imgui.combo("wall mode", EditorState.coll_tool_wall_axis, ["none", "+x", "+y", "+z", "-x", "-y", "-z"])
            _, EditorState.coll_tool_subscene_id = imgui.input_text("subscene id", EditorState.coll_tool_subscene_id); imgui.same_line()
            imgui.text_disabled("(?)")

            if imgui.is_item_hovered():
                imgui.set_tooltip("Phys subscenes are a manual optimalization for grouping spacially adjacent colliders.\nit allows high collider detail areas to not affect performace when not near the test ray.\n\nuse any string as the subscene id and separate by dots for multi-level subscenes\n(eg. `r1`, `r1.f2`, `r1.stairs.top`; `` for top-level scene / don't use subscenes)")

            imgui.spacing(); imgui.spacing()

            # calc AABB
            if selected_count > 0:
                min_p = Vec3(float('inf'), float('inf'), float('inf'))
                max_p = Vec3(-float('inf'), -float('inf'), -float('inf'))

                try:
                    for en in EditorState.selected_entities:
                        box = compute_model_bounds(EditorState.entity_data_storage[en][1])

                        min_p.x = min(min_p.x, box[0].x)
                        min_p.y = min(min_p.y, box[0].y)
                        min_p.z = min(min_p.z, box[0].z)

                        max_p.x = max(max_p.x, box[1].x)
                        max_p.y = max(max_p.y, box[1].y)
                        max_p.z = max(max_p.z, box[1].z)
                
                except:
                    selected_count = -2

                min_p -= EditorState.coll_tool_padding / 2
                max_p += EditorState.coll_tool_padding / 2

                # wall mode

                if EditorState.coll_tool_wall_axis > 0:
                    axis_index = (EditorState.coll_tool_wall_axis - 1) % 3

                    wall_edge_coord = (min_p[axis_index] + max_p[axis_index]) / 2
                    wall_thickness = .05

                    if (EditorState.coll_tool_wall_axis - 1) < 3: # if positive dir:
                        max_p[axis_index] = wall_edge_coord
                        min_p[axis_index] = wall_edge_coord - wall_thickness
                    else: # else negative dir:
                        max_p[axis_index] = wall_edge_coord + wall_thickness
                        min_p[axis_index] = wall_edge_coord

            # preview and export

            if selected_count <= 0:
                imgui.push_style_var(imgui.STYLE_ALPHA, .5)

            create_coll = imgui.button("add aabb"); imgui.same_line(spacing=8.)
            _, preview = imgui.checkbox("preview", EditorState.coll_tool_preview_enabled)

            if selected_count <= 0:
                imgui.pop_style_var()

                imgui.push_style_color(imgui.COLOR_TEXT, 1., .35, .35)
                imgui.same_line()
                
                if selected_count == -2:
                    imgui.text("error while calculating bounds."); imgui.same_line()
                    imgui.text_disabled("(?)"); imgui.pop_style_color()

                    if imgui.is_item_hovered():
                        imgui.set_tooltip("a python exception was raised during boundary calculation.\nmake sure all selected entities are without errors.")
                elif selected_count == -1:
                    imgui.text("invalid entities selected."); imgui.same_line()
                    imgui.text_disabled("(?)"); imgui.pop_style_color()

                    if imgui.is_item_hovered():
                        imgui.set_tooltip("some selected entities (any that are not bt_static_mesh)\ncan't be used for boundary calculations.")
                elif selected_count == 0:
                    imgui.text("no entities selected."); imgui.same_line()
                    imgui.text_disabled("(?)"); imgui.pop_style_color()

                    if imgui.is_item_hovered():
                        imgui.set_tooltip("to auto-create an AABB, one or more entities (of type bt_static_mesh) must be selected\nas the wanted elements and guideline to be covered by the AABB.")

            else:
                EditorState.coll_tool_preview_enabled = preview

                if EditorState.coll_tool_preview_enabled:
                    gizmo.draw_box(min_p, max_p, Vec3(.35, 1., .9))
    
                if create_coll:
                    imgui.open_popup("create_coll_popup")
                
                with imgui.begin_popup("create_coll_popup") as create_popup:
                    if create_popup.opened:
                        entered, EditorState.coll_tool_coll_name = imgui.input_text("new entity name", EditorState.coll_tool_coll_name, flags=imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
                        imgui.text_disabled("enter to confirm, click outside to cancel")

                        if entered:
                            coll_data = {
                                "t_pos": (min_p + max_p) / 2,
                                "t_scale": max_p - min_p,
                                "phys_subscene_id": EditorState.coll_tool_subscene_id,
                            }

                            new_en = ("bt_phys_aabb", coll_data)
                            en_name = get_new_entity_name(EditorState.coll_tool_coll_name)

                            EditorState.has_unsaved_changes = True

                            EditorState.entity_data_storage[en_name] = new_en
                            EditorState.selected_entities = {en_name}

                            # immidatelly open an editor for the entity
                            EditorState.entities_in_editing.add(en_name)

                            imgui.close_current_popup()

# == ui defs ==

asset_preview_tex = None

def asset_browser_item(name: str, path: str):
    imgui.bullet(); imgui.same_line()
    imgui.selectable(name)

    # drag n drop source

    with imgui.begin_drag_drop_source() as drag_drop_src:
        if drag_drop_src.dragging:
            # store into drag_drop buffer
            EditorState.drag_drop_payload_buffer[EditorState.next_payload_id] = path

            imgui.set_drag_drop_payload("any_arbit", EditorState.next_payload_id.to_bytes(4, 'little'))
            imgui.text_disabled(path)

            EditorState.next_payload_id += 1

    # tooltip preview

    if imgui.is_item_hovered():
        filename, fileext = os.path.splitext(name)

        if fileext in image_formats:
            with imgui.begin_tooltip():
                global asset_preview_tex
                asset_preview_tex = GameState.asset_manager.load_texture(EDITOR_ASSET_DIR + "/" + path)

                imgui.image(asset_preview_tex.texture_handle, 256 * (asset_preview_tex.texture_size[0] / asset_preview_tex.texture_size[1]), 256)

def recurse_asset_subdir(dirpath: str, dirname: str):
    imgui.push_id(dirpath)
    if imgui.tree_node(dirname):
        for name in os.listdir(dirpath):
            if os.path.isfile(dirpath + "/" + name):
                asset_browser_item(name, (dirpath + "/" + name).removeprefix(EDITOR_ASSET_DIR + "/"))
            else:
                recurse_asset_subdir(dirpath + "/" + name, name + "/")

        imgui.tree_pop()

    imgui.pop_id()

image_formats = [".jpg", ".png", ".webp", ".bmp", ".tiff", ".gif"]

def asset_browser_ui():
    with imgui.begin("Asset Browser"):
        if not os.path.exists(EDITOR_ASSET_DIR):
            imgui.text_disabled(f"Asset path \"{EDITOR_ASSET_DIR}\" doesn't exists")
            return

        for name in os.listdir(EDITOR_ASSET_DIR):
            if os.path.isfile(EDITOR_ASSET_DIR + "/" + name):
                asset_browser_item(name, name)
            else:
                recurse_asset_subdir(EDITOR_ASSET_DIR + "/" + name, name + "/")
        
        imgui.separator()
        imgui.text_disabled("drag your assets out of the browser to\nyour entity editors")

# this is the `main` editor func where we dispatch work based on user's input
def editor_process_ui():
    EditorState.ui_ctx.set_as_current_context()

    # == main menu bar ==

    unsaved_open = False

    if imgui.begin_main_menu_bar():
        if imgui.begin_menu("File"):
            if imgui.menu_item("New map", None)[0]:
                unsaved_open = ensure_map_saved(lambda: editor_new_map())

            if imgui.menu_item("Open map")[0]:
                unsaved_open = ensure_map_saved(lambda: editor_load_map())

            if imgui.menu_item("Save map", "Ctrl+s")[0]:
                editor_save_map(EditorState.map_file_path)

            if imgui.menu_item("Save map as..")[0]:
                editor_save_map()

            imgui.separator()

            if imgui.menu_item("Test play", "Ctrl+t")[0] and EditorState.map_file_path:
                EDITOR_TEST_PLAY_CALLBACK(EditorState.map_file_path)

            # imgui.separator()

            # clicked, EditorState.is_settings_win_open = imgui.menu_item("Map Settings", None, EditorState.is_settings_win_open)
            # if EditorState.is_settings_win_open:
            #     ui_map_settings()
            
            imgui.end_menu()

        if imgui.begin_menu("Tools"):
            _, EditorState.is_entity_tree_open = imgui.menu_item("Entity Tree", selected=EditorState.is_entity_tree_open)
            _, EditorState.is_asset_browser_open = imgui.menu_item("Asset Browser", selected=EditorState.is_asset_browser_open)

            imgui.separator()

            _, EditorState.is_collider_tool_open = imgui.menu_item("Collider Tool", selected=EditorState.is_collider_tool_open)
            _, EditorState.is_model_importer_open = imgui.menu_item("Model Importer", selected=EditorState.is_model_importer_open)
            _, EditorState.is_dev_con_open = imgui.menu_item("Developer Console", selected=EditorState.is_dev_con_open)

            imgui.separator()

            _, EditorState.is_perf_overlay_open = imgui.menu_item("Perf overlay", selected=EditorState.is_perf_overlay_open)

            imgui.end_menu()
        
        imgui.end_main_menu_bar()

    # workaround for imgui issue #331
    if unsaved_open:
        imgui.open_popup("Unsaved Changes")

    # == editor windows and overlays ==
    
    if EditorState.is_entity_tree_open:
        entity_tree_ui()

    if EditorState.is_model_importer_open:
        model_import_ui()

    if EditorState.is_asset_browser_open:
        asset_browser_ui()

    if EditorState.is_collider_tool_open:
        collider_tool_ui()

    for en in list(EditorState.entities_in_editing): # note: doing a copy here, as [entities_in_editing] might change mid iteration 
        entity_edit_ui(en)

    if EditorState.is_dev_con_open:
        EditorState.is_dev_con_open = utils.show_developer_console()

    if EditorState.is_perf_overlay_open:
        utils.show_perf_overlay()

    if EditorState.edit_mode > 0:
        with utils.begin_dev_overlay("edit_mode_info", 1):
            imgui.text("Editing Mode")
            imgui.separator()

            if EditorState.edit_mode == 1:
                imgui.text("mode: move")
            elif EditorState.edit_mode == 2:
                imgui.text("mode: rotate")
            elif EditorState.edit_mode == 3:
                imgui.text("mode: scale")

            if EditorState.edit_mode_axis == 0:
                imgui.text("axis: free")
            elif EditorState.edit_mode_axis == 1:
                imgui.text("axis: X")
            elif EditorState.edit_mode_axis == 2:
                imgui.text("axis: Y")
            elif EditorState.edit_mode_axis == 3:
                imgui.text("axis: Z")

            imgui.spacing(); imgui.spacing()

            imgui.push_style_color(imgui.COLOR_TEXT, .6, .6, .6, 1.)
            imgui.text("left-click to apply\nescape to cancel")
            imgui.pop_style_color()

    # == popup modals ==

    if imgui.begin_popup_modal("Unsaved Changes", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_SAVED_SETTINGS)[0]:
        imgui.text("The current map has some unsaved changes which will be lost.\nDo you want to continue?")
        imgui.separator()

        if imgui.button("Ok"):
            EditorState.on_ensure_saved_success()
            imgui.close_current_popup()
            EditorState.on_ensure_saved_success = None

        imgui.same_line()

        if imgui.button("Cancel"):
            imgui.close_current_popup()
            EditorState.on_ensure_saved_success = None

        imgui.end_popup()
    
    if not EditorState.error_msg is None:
        imgui.open_popup("An Error")

    if imgui.begin_popup_modal("An Error", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_SAVED_SETTINGS)[0]:
        imgui.text(EditorState.error_msg)
        imgui.separator()

        if imgui.button("Ok"):
            EditorState.error_msg = None
            imgui.close_current_popup()

        imgui.end_popup()


# ---- bridge
_all = dict(MAP_ENTITIES)       # the map: edits made in the editor stay here from frame to frame
log_buffer[:] = LOG             # the log so far; the console only grows it on input
EditorState.ui_ctx = CueImguiContext()
EditorState.editor_freecam = FreecamController()
EditorState.dev_tick_storage = {}
EditorState.coll_tool_mesh_cache = MeshCache()
EditorState.entity_editor_ids = {name: i for i, name in enumerate(MAP_ENTITIES)}    # one window id per entity
EditorState.next_editor_id = len(MAP_ENTITIES)

PLACES = {      # window -> (x, y, width, height): the editor leaves them where the user dragged them
    "Entity Tree": (10, 190, 300, 300),
    "Asset Browser": (10, 496, 300, 214),
    "Collider Tool": (806, 176, 464, 158),
    "Model Importer": (806, 340, 464, 196),
    "Dev Console": (806, 542, 464, 168),
}
EDITOR_PLACES = [(316, 29, 484, 330), (316, 365, 484, 345)]     # the Entity Editor windows, then cascaded


def _int(value, lo, hi):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = lo
    return max(lo, min(hi, value))


def _names(values, storage):
    return [str(v) for v in (values if isinstance(values, (list, tuple)) else ()) if str(v) in storage]


def _place():
    for name, (x, y, w, h) in PLACES.items():
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
        imgui.set_window_size_named(name, w, h, imgui.ALWAYS)
    for i, en_name in enumerate(EditorState.entities_in_editing):
        x, y, w, h = EDITOR_PLACES[min(i, 1)]
        step = 24 * max(0, i - 1)
        window = f"###entity_edit_{EditorState.entity_editor_ids.get(en_name, -1)}"
        imgui.set_window_position_labeled(window, x + step, y + step, imgui.ALWAYS)
        imgui.set_window_size_named(window, w, h - step, imgui.ALWAYS)


def draw():
    global cmd_buffer
    n = _int(STATE["entities"], 0, len(_all))
    storage = {name: _all[name] for name in list(_all)[:n]}
    EditorState.entity_data_storage = storage
    EditorState.selected_entities = set(_names(STATE["selected"], storage))
    EditorState.entities_in_editing = OrderedSet(_names(STATE["editing"], storage))
    EditorState.dev_tick_errors = {
        name: DEV_TICK_ERRORS.get(name, f"<class 'KeyError'> exception raised in dev tick: 'a_model_mesh'\n")
        for name in _names(STATE["dev_errors"], storage)}
    EditorState.entity_tree_filter = str(STATE["filter"])
    EditorState.is_entity_tree_open = bool(STATE["show_entity_tree"])
    EditorState.is_asset_browser_open = bool(STATE["show_asset_browser"])
    EditorState.is_collider_tool_open = bool(STATE["show_collider_tool"])
    EditorState.is_model_importer_open = bool(STATE["show_model_importer"])
    EditorState.is_dev_con_open = bool(STATE["show_dev_console"])
    EditorState.is_perf_overlay_open = bool(STATE["show_perf_overlay"])
    EditorState.edit_mode = _int(STATE["edit_mode"], -3, 3)
    EditorState.edit_mode_axis = _int(STATE["edit_mode_axis"], 0, 3)
    EditorState.coll_tool_wall_axis = _int(STATE["wall_mode"], 0, 6)
    EditorState.coll_tool_subscene_id = str(STATE["subscene"])
    meshes = [str(m) for m in STATE["import_meshes"]] if isinstance(STATE["import_meshes"], (list, tuple)) else []
    if not meshes:
        EditorState.assimp_scene, EditorState.assimp_path = None, None
    elif EditorState.assimp_scene is None or [str(m) for m in EditorState.assimp_scene.meshes] != meshes:
        EditorState.assimp_scene = _AiScene(meshes)
        EditorState.assimp_path = "C:/Users/sam/Downloads/crate_pack/crate_pack.fbx"
    EditorState.assimp_sel_mesh = _int(STATE["import_mesh"], 0, max(0, len(meshes) - 1))
    cmd_buffer = str(STATE["command"])
    EditorState.error_msg = str(STATE["error_msg"]) or None
    if EditorState.error_msg is None and imgui.is_popup_open("An Error"):
        imgui.open_popup("##closed")    # closes the error modal without drawing it: nothing to show any more

    _place()
    seen = _view()
    editor_process_ui()                                 # the original

    storage = EditorState.entity_data_storage
    rest = [(name, en) for name, en in list(_all.items())[n:] if name not in storage]
    _all.clear()
    _all.update(storage)
    _all.update(rest)
    for key, value in _view().items():                  # only what the frame changed goes back
        if value != seen[key]:
            STATE[key] = value


def _view():        # the editor's state, as STATE names it
    storage = EditorState.entity_data_storage
    return {
        "entities": len(storage),
        "selected": [name for name in storage if name in EditorState.selected_entities],
        "editing": [name for name in EditorState.entities_in_editing if name in storage],
        "dev_errors": [name for name in storage if name in EditorState.dev_tick_errors],
        "filter": EditorState.entity_tree_filter,
        "show_entity_tree": EditorState.is_entity_tree_open,
        "show_asset_browser": EditorState.is_asset_browser_open,
        "show_collider_tool": EditorState.is_collider_tool_open,
        "show_model_importer": EditorState.is_model_importer_open,
        "show_dev_console": EditorState.is_dev_con_open,
        "show_perf_overlay": EditorState.is_perf_overlay_open,
        "wall_mode": EditorState.coll_tool_wall_axis,
        "subscene": EditorState.coll_tool_subscene_id,
        "import_mesh": EditorState.assimp_sel_mesh,
        "command": cmd_buffer,
        "error_msg": EditorState.error_msg or "",
    }
