"""SDF Model Editor: builds 3D models from signed distance field primitives and boolean operations, raymarched live.

Ported from https://github.com/EmberNoGlow/SDF-Model-Editor-Demo at d665abbe2b59f20638190ce2fe847372eae4aab2,
main.py, src/ui/input_controls.py, src/ui/themes.py, src/app/data/states.py, src/app/data/consts.py and src/io/input.py.
Copyright (c) 2025-present EmberNoGlow. MIT licence: the text is in the LICENSE beside this file.
"""
import copy
import math
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional

import numpy as np
import meltygui_imgui as imgui      # the original: import imgui

TITLE = "SDF Model Editor"
SIZE = (1280, 720)          # cn["SCREEN_SIZE"]
STATE = {
    "nodes": 12,                    # root nodes in the Scene Tree (each with its children)
    "selected": "d6",               # the node the Inspector shows, "" none
    "renaming": False,              # the Inspector's rename field is open
    "rename_text": "Shell",         # the text in it
    "shader_choice": 0,             # 0 Template (FPS overlay), 1 Cycles (sample counter)
    "fps": 58,                      # the FPS overlay
    "samples": 37,                  # Cycles: accumulated samples
    "window": "add",                # the dialog open: add, settings, editor_settings, export_volume, export_obj,
                                    # properties, reparent, exit, restart, about, or "" none
    "settings_tab": "Themes",       # Editor Settings: Themes, User or Shortcuts
    "status": "",                   # a save/load status message (top of the viewport), "" none
    "shader_error": "",             # a shader compilation error window, "" none
    "resolution_scale": 1.0,        # Settings: resolution scale
    "grid_size": 16,                # Export: grid size
}
FONTS = {"ui": ("sans", 16)}        # the editor loads Roboto Medium at 16 px
FONT = {}                           # filled for you: name -> font
IMAGES = {"viewport": (768, 698)}   # the raymarched scene between the two panels
IMAGE = {}                          # filled for you: name -> texture id

# ---- stand-ins
# What the editor gets from GLFW, OpenGL, the shader compiler, the file dialogs and the scene, as fixed sample data.

CLOCK = 1765800000.0


class time:         # the clock stands still
    @staticmethod
    def time():
        return CLOCK


class glfw:         # window sizes and key codes
    KEY_A, KEY_B, KEY_D, KEY_G, KEY_O, KEY_R, KEY_S = 65, 66, 68, 71, 79, 82, 83
    KEY_X, KEY_Y, KEY_Z, KEY_DELETE, KEY_F2 = 88, 89, 90, 261, 291

    @staticmethod
    def get_window_size(window):
        return SIZE

    get_framebuffer_size = get_window_size

    @staticmethod
    def get_current_context():
        return "SDF Model Editor"

    @staticmethod
    def set_window_should_close(window, value):
        pass


def glDeleteProgram(program):
    pass


def load_shaders():
    return "#version 330 core\n// vertex", "#version 330 core\n// fragment template", "// sdf library"


class ShaderManager:    # compiles the scene into a fragment shader
    def __init__(self, vertex_shader_src, sdf_library_src, state):
        self.state = state

    def get_or_compile(self, scene_builder):
        return 3, {"uResolution": 0, "uTime": 1, "uCamPos": 2, "uLightDir": 3}


class History:
    def __init__(self):
        self.undo_stack, self.redo_stack = [], []


def save_scene_dialog(scene_builder, window):
    return False, "Save cancelled"


def load_scene_dialog(scene_builder):
    return False, "Load cancelled"


def save_sdfvol_dialog(sdfexp, comp_bin):
    pass


def save_sdfobj_dialog(sdfexp, dist_sdf, color_sdf, z_up, level, use_color):
    return False, "Export cancelled"


def save_user_config(path, config):
    pass


def restart_app():      # the original starts itself again with subprocess and exits
    pass


def _launch_code_editor():      # opens the Tkinter GLSL editor in a thread
    pass


def _load_sprite_texture(sprite, sprite_idx, scene_builder):    # a Tkinter file dialog
    pass


class pyperclip:
    @staticmethod
    def copy(text):
        pass


class webbrowser:
    @staticmethod
    def open(url):
        pass


class sdfexp:           # src.app.Exporter
    @staticmethod
    def calculate_sdf_file_size(grid_size=32, quality=1.0, use_color=False):
        final_grid_size = int(grid_size * quality)
        total_size_kb = final_grid_size ** 3 * 4 * (4 if use_color else 1) / 1024
        return total_size_kb, total_size_kb / 1024

    @staticmethod
    def compute_sdf_3d(grid_size, quality, code, additional_code, use_color, window):
        return np.zeros((2, 2, 2), dtype=np.float32)


class _module:          # `import src.ui.themes as ui_themes`: its code is in the original part below
    def __getattr__(self, name):
        return globals()[name]

    def __setattr__(self, name, value):
        globals()[name] = value


ui_themes = _module()


class SceneNode:
    def __init__(self, node_type, item_id, item_data, parent_id=None):
        self.node_type = node_type  # 'operation' or 'primitive'
        self.item_id = item_id
        self.item_data = item_data  # SDFOperation or SDFPrimitive
        self.parent_id = parent_id
        self.children = []  # List of child item_ids


class SDFPrimitive:
    SIZES = {"box": 3, "round_box": 3, "torus": 2, "hex_prism": 2, "rounded_cylinder": 2, "capped_cylinder": 2,
             "vertical_capsule": 2, "sphere": 1, "pointer": 1, "sprite": 1, "curve": 1}

    def __init__(self, primitive_type, position, size_or_radius, rotation=None, scale=None, ui_name=None,
                 color=None, **kwargs):
        self.primitive_type = primitive_type
        self.position = list(position)
        size = list(size_or_radius) if isinstance(size_or_radius, (list, tuple)) else [size_or_radius]
        size += [size[-1]] * (self.SIZES.get(primitive_type, 0) - len(size))
        self.size_or_radius = size
        self.rotation = list(rotation) if rotation else [0.0, 0.0, 0.0]
        self.scale = list(scale) if scale else [1.0, 1.0, 1.0]
        self.color = list(color) if color else [0.8, 0.6, 0.4]
        self.kwargs = kwargs
        self.ui_name = ui_name or primitive_type
        self.properties = {}

    def update_property(self, name, new_value):
        self.properties[name] = new_value


class SDFOperation:
    def __init__(self, operation_type, smooth_k=None, ui_name=None):
        self.operation_type = operation_type
        if operation_type in ["sunion", "ssub", "sinter", "mix"]:
            self.smooth_k = smooth_k if smooth_k is not None else (0.5 if operation_type == "mix" else 0.05)
        else:
            self.smooth_k = None
        self.ui_name = ui_name or operation_type


class Sprite:           # src.core.SpriteObject: a textured plane
    def __init__(self, normal, width, height, tex_size=None):
        self.planePoint = [0.0, 0.0, 0.0]
        self.planeNormal = list(normal)
        self.planeWidth, self.planeHeight = width, height
        self.uvSize = [1.0, 1.0]
        self.Alpha, self.LOD = 1.0, 0.0
        self.tex_size = tex_size or (0, 0)
        self.texture_id = 7 if tex_size else 0
        self.SprTexture = "sprTex0"


class SDFSceneBuilder:      # src.core.SceneBuilder: the scene as a tree of operations and primitives
    def __init__(self):
        self.scene_nodes = {}
        self.order = []         # every root node, in order
        self.shown = None       # how many of them the tree shows
        self.next_id = 0
        self.selected_item_id = None
        self.glob_history = None

    @property
    def root_children(self):
        return self.order[:self.shown] if self.shown is not None else list(self.order)

    @property
    def id_to_node(self):
        found = {}
        stack = list(self.root_children)
        while stack:
            node = self.scene_nodes.get(stack.pop())
            if node is not None:
                found[node.item_id] = node
                stack.extend(node.children)
        return found

    def _add(self, node_type, data, parent_id=None):
        node_id = f"d{self.next_id}"
        self.next_id += 1
        self.scene_nodes[node_id] = SceneNode(node_type, node_id, data, parent_id)
        if parent_id is None:
            self.order.insert(len(self.root_children), node_id)
            if self.shown is not None:
                self.shown += 1
        else:
            self.scene_nodes[parent_id].children.append(node_id)
        return node_id

    def add_standalone_primitive(self, primitive_type, position, size_or_radius, rotation=None, scale=None,
                                 ui_name=None, color=None, parent_id=None, **kwargs):
        return self._add("primitive", SDFPrimitive(primitive_type, position, size_or_radius, rotation, scale,
                                                   ui_name, color, **kwargs), parent_id)

    def add_operation(self, operation_type, ui_name=None, parent_id=None, smooth_k=None):
        return self._add("operation", SDFOperation(operation_type, smooth_k, ui_name), parent_id)

    def add_operation_with_auto_primitives(self, op_type, auto_primitive_type="box", ui_name=None):
        op_id = self.add_operation(op_type, ui_name)
        for i in range(self._get_operand_count(op_type)):
            self.add_standalone_primitive(auto_primitive_type, [0.6 * i, 0.0, 0.0], [0.5, 0.5, 0.5],
                                          ui_name=f"Box {i + 1}", parent_id=op_id)
        return op_id

    def get_node(self, node_id):
        return self.scene_nodes.get(node_id) if node_id in self.id_to_node else None

    def get_all_children_recursive(self, node_id):
        result, stack = [], list(self.scene_nodes[node_id].children) if node_id in self.scene_nodes else []
        while stack:
            child = stack.pop()
            result.append(child)
            stack.extend(self.scene_nodes[child].children)
        return result

    def delete_node(self, node_id):
        node = self.scene_nodes.get(node_id)
        if node is None:
            return False
        for child in self.get_all_children_recursive(node_id) + [node_id]:
            self.scene_nodes.pop(child, None)
        if node.parent_id is None:
            if self.shown is not None and node_id in self.root_children:
                self.shown -= 1
            self.order.remove(node_id)
        elif node.parent_id in self.scene_nodes:
            self.scene_nodes[node.parent_id].children.remove(node_id)
        return True

    def move_root_node(self, node_id, new_index):
        self.order.remove(node_id)
        self.order.insert(new_index, node_id)
        return True

    def rename_node(self, node_id, new_name):
        if node_id in self.scene_nodes and new_name:
            self.scene_nodes[node_id].item_data.ui_name = new_name
            return True
        return False

    def modify_primitive_property(self, node_id, property_name, new_value):
        pass

    def change_node_to_primitive(self, node_id, prim_type, position=None, size_or_radius=0.5):
        node = self.scene_nodes.get(node_id)
        if node is not None and node.node_type == "primitive":
            node.item_data = SDFPrimitive(prim_type, node.item_data.position, size_or_radius,
                                          ui_name=node.item_data.ui_name, color=node.item_data.color)

    def change_node_to_operation(self, node_id, op_type, auto_primitive_type="box"):
        node = self.scene_nodes.get(node_id)
        if node is not None and node.node_type == "operation":
            node.item_data = SDFOperation(op_type, ui_name=node.item_data.ui_name)

    def reparent_node(self, node_id, new_parent_id, child_to_replace=None):
        return False

    def update_selected_item_id(self, new_value):
        self.selected_item_id = new_value

    def update_glob_history(self, new_value):
        self.glob_history = new_value

    def generate_raymarch_code(self):
        return "float sdScene(vec3 p) { return 1e9; }"

    def _get_operand_count(self, operation_type):
        single_operand_ops = {"invert", "round", "onion", "snoiseDisp"}
        return 1 if operation_type in single_operand_ops else 2


def _scene():       # a little robot: what a user builds in a session
    b = SDFSceneBuilder()
    body = b.add_operation("sunion", "Body", smooth_k=0.12)
    b.add_standalone_primitive("round_box", [0.0, 0.9, 0.0], [0.45, 0.55, 0.3], ui_name="Torso",
                               color=[0.82, 0.32, 0.18], parent_id=body, radius=0.08)
    head = b.add_operation("ssub", "Head", parent_id=body, smooth_k=0.03)
    b.add_standalone_primitive("sphere", [0.0, 1.75, 0.0], 0.38, ui_name="Skull", color=[0.85, 0.82, 0.75],
                               parent_id=head)
    b.add_standalone_primitive("box", [0.0, 1.72, 0.33], [0.24, 0.07, 0.12], rotation=[5.0, 0.0, 0.0],
                               ui_name="Visor Cut", color=[0.1, 0.1, 0.12], parent_id=head)
    shell = b.add_operation("sub", "Backpack")
    b.add_standalone_primitive("round_box", [0.0, 1.0, -0.42], [0.3, 0.38, 0.16], ui_name="Shell",
                               color=[0.33, 0.36, 0.4], parent_id=shell, radius=0.05)
    b.add_standalone_primitive("capped_cylinder", [0.0, 1.0, -0.6], [0.12, 0.3], rotation=[90.0, 0.0, 0.0],
                               ui_name="Vent", color=[0.2, 0.2, 0.22], parent_id=shell)
    b.add_standalone_primitive("pointer", [0.0, 0.0, 0.0], 0.0, ui_name="Mirror Limbs",
                               func="pointer_symmetry_x")
    b.add_standalone_primitive("vertical_capsule", [0.62, 0.55, 0.0], [0.55, 0.11], rotation=[0.0, 0.0, -12.0],
                               ui_name="Arm", color=[0.82, 0.32, 0.18])
    legs = b.add_operation("union", "Legs")
    b.add_standalone_primitive("capped_cylinder", [0.2, 0.05, 0.0], [0.11, 0.42], ui_name="Leg Left",
                               color=[0.25, 0.27, 0.3], parent_id=legs)
    b.add_standalone_primitive("capped_cylinder", [-0.2, 0.05, 0.0], [0.11, 0.42], ui_name="Leg Right",
                               color=[0.25, 0.27, 0.3], parent_id=legs)
    b.add_standalone_primitive("torus", [0.0, 2.2, 0.0], [0.22, 0.03], rotation=[90.0, 0.0, 0.0],
                               ui_name="Antenna Ring", color=[0.95, 0.75, 0.2])
    b.add_standalone_primitive("curve", [0.0, 0.0, 0.0], 0.1, ui_name="Antenna Wire", color=[0.6, 0.6, 0.65],
                               points=[[0.0, 2.1, 0.0], [0.05, 2.4, 0.0], [0.15, 2.55, 0.05]], thickness=0.02)
    b.add_standalone_primitive("sprite", [0.0, 1.0, 0.31], 1.0, ui_name="Chest Decal", sprite_index=0)
    b.add_standalone_primitive("plane", [0.0, 0.0, 0.0], 0.5, ui_name="Ground", color=[0.4, 0.42, 0.38],
                               normal=[0.0, 1.0, 0.0], h=0.0)
    ears = b.add_operation("round", "Ear Bevel")
    b.add_standalone_primitive("hex_prism", [0.4, 1.75, 0.0], [0.09, 0.06], rotation=[0.0, 90.0, 0.0],
                               ui_name="Ear Bolt", color=[0.6, 0.6, 0.65], parent_id=ears)
    b.add_standalone_primitive("cone", [0.0, 2.6, 0.0], 0.5, ui_name="Beacon", color=[1.0, 0.2, 0.15],
                               c_sin=0.42, c_cos=0.91, height=0.18)
    b.add_standalone_primitive("rounded_cylinder", [0.0, -0.3, 0.0], [0.7, 0.05], ui_name="Base Plate",
                               color=[0.3, 0.3, 0.3], height=0.08)
    return b


SPRITES = [Sprite([0.0, 0.0, 1.0], 0.3, 0.3, tex_size=(256, 256))]


# ---- original
# -- src/app/data/consts.py
# Consts
cn = {
    # Screen and field of view settings
    "SCREEN_SIZE": (1280, 720),  # Width and height in pixels
    "FOV_ANGLE": math.radians(
        75
    ),  # Field of View angle in radians - used for ray direction calculation in rendering
    "STEP_VARIABLE_FLOAT": 0.1,  # Step size for floating movement (e.g., forward/backward motion)
    "STEP_VARIABLE_ANGLE": 5.0,  # Rotation step in degrees - used when rotating the view or object
    # UI (User Interface) constants
    "PANEL_WIDTH_RATIO": 0.2,  # Ratio of left/right panel width relative to total window width (e.g., 20 % of screen width)
    "FPS_WINDOW_OFFSET": 25,  # Vertical offset from the top edge of the screen for the FPS display window
    "FPS_WINDOW_WIDTH": 140,  # Width of the FPS display window in pixels
    "FPS_WINDOW_HEIGHT": 30,  # Height of the FPS display window in pixels
    "ORI_WINDOW_OFFSET": 60,  # Vertical offset from the top edge for the Orientation display window
    "ORI_WINDOW_WIDTH": 70,  # Width of the Orientation display window in pixels
    "ORI_WINDOW_HEIGHT": 110,  # Height of the Orientation display window in pixels
    # Camera control constants
    "MOUSE_SENSITIVITY": 0.005,  # Sensitivity factor for mouse movement - affects how fast the camera rotates with mouse input
    "PAN_SENSITIVITY": 0.01,  # Sensitivity for panning movements (e.g., dragging the view horizontally/vertically)
    "CAMERA_LERP_FACTOR": 7.5,  # Interpolation factor for smooth camera movement (LERP = Linear Interpolation)
    "ZOOM_SENSITIVITY": 0.5,  # Sensitivity for zooming in/out - controls how much zoom changes per input unit
    "MIN_RADIUS": 1.0,  # Minimum distance (radius) from camera to target point
    "MAX_RADIUS": 100.0,  # Maximum distance (radius) from camera to target point
    "MIN_PITCH": -math.radians(
        90
    ),  # Minimum allowed pitch angle in radians (−90° - looking straight down)
    "MAX_PITCH": math.radians(
        90
    ),  # Maximum allowed pitch angle in radians (+90° - looking straight up)
    "DRAG_SENSITIVITY": 0.01,
    "R_ROT_SENSITIVITY": 0.1,
}

# -- src/app/data/states.py
@dataclass
class st:
    """
    Container for application state variables that change during runtime.
    Groups variables by functional areas with detailed comments.
    """
    glob_history = None

    start_time = 0.0
    prev_time = 0.0

    selected_item_id = None

    # Moved variables
    drag_position = [0, 0, 0]
    drag_rot_position = [0, 0, 0]

    # Multi-selection support (CTRL+click to toggle)
    selected_items = set()
    selected_item_id = None

    # --- Accumulation Buffer Setup ---
    accumulation_width = 0
    accumulation_height = 0
    max_frames = 128
    accumulation_textures = [None, None]  # Double buffer
    accumulation_fbos = [None, None]
    current_accum_index = 0  # Which one to write to

    scaled_rendering_width = 0
    scaled_rendering_height = 0

    scaled_rendering_width = 0.0
    scaled_rendering_height = 0.0

    # --- Camera State ---
    target_yaw: float = 0.0  # Target yaw angle (horizontal rotation) in radians
    target_pitch: float = 0.0  # Target pitch angle (vertical rotation) in radians
    target_pan_y: float = 0.0  # Target vertical pan offset
    target_pan_x: float = 0.0  # Target horizontal pan offset
    target_radius: float = 5.0  # Target distance from camera to target
    cam_yaw: float = 0.0  # Current camera yaw angle
    cam_pitch: float = 0.0  # Current camera pitch angle
    last_x: float = 0.0  # Last mouse X coordinate
    last_y: float = 0.0  # Last mouse Y coordinate
    last_pan_x: float = 0.0  # Separate tracking for horizontal panning
    last_pan_y: float = 0.0  # Separate tracking for vertical panning
    cam_radius: float = 5.0  # Current camera distance from target
    cam_orbit = [0.0, 0.0, 0.0]  # Camera orbit position [x, y, z]

    # --- Mouse State ---
    is_mmb_pressed: bool = False  # Middle mouse button pressed state
    is_shift_mmb_pressed: bool = False  # Shift + Middle mouse button state

    # --- Save/Load Messages ---
    save_load_message: Optional[str] = None  # Current save/load status message
    save_load_message_time: Optional[float] = None  # Timestamp when message was shown
    export_obj_message: Optional[str] = None  # Export OBJ status message
    export_obj_message_time: Optional[float] = None  # Timestamp for export message

    # --- Keyboard State ---
    last_key_s_pressed: bool = False
    last_key_o_pressed: bool = False
    last_key_z_pressed: bool = False
    last_key_y_pressed: bool = False
    last_key_g_pressed: bool = False
    axis_toggled_gx: bool = False  # X-axis toggle for G-movement
    axis_toggled_gy: bool = False  # Y-axis toggle for G-movement
    axis_toggled_gz: bool = False  # Z-axis toggle for G-movement
    last_key_gx_pressed: bool = False
    last_key_gy_pressed: bool = False
    last_key_gz_pressed: bool = False
    last_key_r_pressed: bool = False
    axis_toggled_rx: bool = False  # X-axis toggle for rotation
    axis_toggled_ry: bool = False  # Y-axis toggle for rotation
    axis_toggled_rz: bool = False  # Z-axis toggle for rotation
    last_key_rx_pressed: bool = False
    last_key_ry_pressed: bool = False
    last_key_rz_pressed: bool = False
    last_key_f10_pressed: bool = False  # F10 key press state
    last_key_d_pressed: bool = False  # D key press state (duplicate key debounce)

    # --- Dragging State ---
    dragging: bool = False  # Whether dragging operation is active
    dragging_op_id: Optional[Any] = None  # op_id of the item currently being dragged
    drag_last_x: float = 0.0  # Last mouse X position during dragging
    drag_last_y: float = 0.0  # Last mouse Y position during dragging
    drag_start_pos: Optional[List[float]] = (
        None  # Original primitive position at drag start
    )
    drag_accum: List[float] = field(
        default_factory=lambda: [0.0, 0.0, 0.0]
    )  # Accumulated world-space movement since drag start

    # --- Rotation Dragging State ---
    R_dragging: bool = False  # Whether rotation dragging is active
    R_dragging_op_id: Optional[Any] = None  # op_id of item being rotated
    R_drag_last_x: float = 0.0  # Last mouse X during rotation drag
    R_drag_last_y: float = 0.0  # Last mouse Y during rotation drag
    R_drag_start_pos: Optional[List[float]] = (
        None  # Original position at rotation drag start
    )
    R_drag_accum: List[float] = field(
        default_factory=lambda: [0.0, 0.0, 0.0]
    )  # Accumulated rotation movement

    # --- Timing ---
    delta_time: float = 0.0  # Time delta between frames (seconds)

    # --- UI State ---
    show_operation_selection_window: bool = False
    show_primitive_selection_window: bool = False
    show_settings_window: bool = False
    show_add_change_window: bool = False
    pending_change_node_id: Optional[Any] = None
    property_change_node_id: Optional[Any] = None
    show_property_change_window: bool = False
    show_reparent_window: bool = False
    reparent_node_id: Optional[Any] = None
    reparent_target_parent: Optional[Any] = None  # Selected new parent
    reparent_child_to_replace: Optional[Any] = None  # Child to delete if parent is full
    show_editor_settings_window: bool = False
    current_settings_tab: str = "Themes"  # Active settings tab
    show_export_vol_window: bool = False
    show_export_obj_window: bool = False
    show_about_window: bool = False
    show_exit_window: bool = False
    show_restart_window: bool = False
    selection_mode: Optional[str] = None  # 'primitive' or 'operation'
    renaming_item_id: Optional[Any] = None  # Item being renamed
    rename_text: str = ""  # Text being entered during rename
    last_key_a_pressed: bool = False  # Ctrl+A key press state
    last_key_f2_pressed: bool = False  # F2 key press state
    last_key_delete_pressed: bool = False  # Delete key press state
    last_key_compile_pressed: bool = False  # Ctrl+B key press state

    # --- Theme and UI ---
    theme: Any = None  # Current UI theme (will be set later)

    # --- Shader State ---
    shader_choice: int = 0  # 0 = template, 1 = cycles
    shader_names = ["shaders/fragment/template.glsl", "shaders/fragment/cycles.glsl"]

    # Sky shaders uniforms (cycles)
    sky_top_color = [0.7, 0.8, 1.0]
    sky_bottom_color = [0.1, 0.15, 0.25]

    # Grid (template)
    GridEnabled: bool = True

    # Light
    LightDir = [0.5, 1.0, 0.7]

    # --- Settings ---
    resolution_scale: float = (
        1.0  # 1.0 = normal, 2.0 = oversampling, <1.0 = low res for performance
    )

    # Export Config
    grid_size: int = 16
    vox_quality: float = 1.0
    export_z_up: bool = True
    export_level: float = 0.0
    exp_use_color: bool = True

    # Sprites
    sprites_array = []

    # --- FPS tracking ---
    fps_clock: float = time.time()
    fps_frames: int = 0
    fps_value: int = 0

    frame_count = 0

    # --- Shader compilation and error tracking ---
    shader_compile_error: Any = None
    shader_cache = {}  # Cache for compiled shaders: {hash: (shader_program, uniforms)}

    additional_scene_code: str = ""

    # Window & rendering
    window = None
    vao = None
    display_vao = None
    display_vbo = None
    fbo = None
    render_texture = None
    fbo_width = 0
    fbo_height = 0

    # Scene
    scene_builder = None

    # Shader & rendering
    shader = None
    uniform_locs = None
    monitor_shader_changes = False

    # Timing
    prev_time = 0.0
    start_time = 0.0
    delta_time = 0.0
    fps_clock = 0.0
    fps_frames = 0
    fps_value = 0

    # Camera
    prev_cam_yaw = 0.0
    prev_cam_pitch = 0.0
    prev_cam_radius = 0.0
    prev_cam_orbit = [0.0, 0.0, 0.0]

    # UI State
    current_settings_tab = "Themes"
    default_uconfig = {}
    rename_text = ""
    renaming_item_id = None

    # Code editor
    CE_app = None
    tkinter_thread = None

# -- src/io/input.py
ShortCuts = {
    "Rename": (glfw.KEY_F2),
    "Add": (glfw.KEY_A, "CTRL"),
    "Delete": (glfw.KEY_DELETE),
    "Compile": (glfw.KEY_B, "CTRL"),
    "Undo": (glfw.KEY_Z, "CTRL"),
    "Redo": (glfw.KEY_Z, "CTRL", "SHIFT"),
    "Redo2": (glfw.KEY_Y, "CTRL"),
    "Move": (glfw.KEY_G),
    "Rotate": (glfw.KEY_R),
    "X": (glfw.KEY_X),
    "Y": (glfw.KEY_Y),
    "Z": (glfw.KEY_Z),
    "Open": (glfw.KEY_O, "CTRL"),
    "Save": (glfw.KEY_S, "CTRL"),
    "Duplicate": (glfw.KEY_D, "CTRL"),
}

# -- src/ui/themes.py
# --- Defined Palette ---
bg_dark = (0.12, 0.11, 0.09, 1.0)  # Very dark background
panel_dark = (0.18, 0.16, 0.13, 1.0)  # Slightly lighter panel/frame
accent = (0.608, 0.067, 0.118, 1.0)  # Primary Dark Red/Crimson (Buttons, Active Header)
hover = (0.902, 0.125, 0.125, 1.0)  # Bright Red/Scarlet (Hover/Active State)
text_light = (0.92, 0.90, 0.80, 1.0)  # Off-white text

muted_accent = (0.4, 0.04, 0.08, 1.0)
child_bg = (0.20, 0.18, 0.15, 1.0)
dim_background = (0.0, 0.0, 0.0, 0.7)
border_color = (0.25, 0.23, 0.20, 1.0)

# --- Defined Palette ---
default_theme = {
    "bg_dark": [0.12, 0.11, 0.09, 1.0],  # Very dark background
    "panel_dark": [0.18, 0.16, 0.13, 1.0],  # Slightly lighter panel/frame
    "accent": [
        0.608,
        0.067,
        0.118,
        1.0,
    ],  # Primary Dark Red/Crimson (Buttons, Active Header)
    "hover": [0.902, 0.125, 0.125, 1.0],  # Bright Red/Scarlet (Hover/Active State)
    "text_light": [0.92, 0.90, 0.80, 1.0],  # Off-white text
    "muted_accent": [0.4, 0.04, 0.08, 1.0],
    "child_bg": [0.20, 0.18, 0.15, 1.0],
    "dim_background": [0.0, 0.0, 0.0, 0.7],
    "border_color": [0.25, 0.23, 0.20, 1.0],
}


def setup_theme():
    style = imgui.get_style()

    # --- Defined Palette ---
    global bg_dark, panel_dark, accent, hover, text_light, muted_accent, child_bg, dim_background, border_color

    # ---------------------------------------------
    # Set key colors based on the defined palette
    # ---------------------------------------------

    # Core Backgrounds
    style.colors[imgui.COLOR_WINDOW_BACKGROUND] = bg_dark
    style.colors[imgui.COLOR_POPUP_BACKGROUND] = panel_dark
    style.colors[imgui.COLOR_CHILD_BACKGROUND] = child_bg
    style.colors[imgui.COLOR_MODAL_WINDOW_DIM_BACKGROUND] = dim_background
    style.colors[imgui.COLOR_NAV_WINDOWING_DIM_BACKGROUND] = dim_background

    # Text & Borders
    style.colors[imgui.COLOR_TEXT] = text_light
    style.colors[imgui.COLOR_TEXT_DISABLED] = (0.5, 0.5, 0.5, 1.0)
    style.colors[imgui.COLOR_BORDER] = border_color
    style.colors[imgui.COLOR_BORDER_SHADOW] = (0.0, 0.0, 0.0, 0.0)

    # Frames, Inputs, and Sliders (Use panel_dark or a slightly lighter version)
    style.colors[imgui.COLOR_FRAME_BACKGROUND] = panel_dark
    style.colors[imgui.COLOR_FRAME_BACKGROUND_HOVERED] = (0.25, 0.22, 0.19, 1.0)
    style.colors[imgui.COLOR_FRAME_BACKGROUND_ACTIVE] = child_bg

    style.colors[imgui.COLOR_SLIDER_GRAB] = accent
    style.colors[imgui.COLOR_SLIDER_GRAB_ACTIVE] = hover

    # Buttons
    style.colors[imgui.COLOR_BUTTON] = accent
    style.colors[imgui.COLOR_BUTTON_HOVERED] = hover
    style.colors[imgui.COLOR_BUTTON_ACTIVE] = hover

    # Headers & Tabs (Using accent for focus)
    style.colors[imgui.COLOR_HEADER] = muted_accent
    style.colors[imgui.COLOR_HEADER_HOVERED] = accent
    style.colors[imgui.COLOR_HEADER_ACTIVE] = hover

    style.colors[imgui.COLOR_TAB] = muted_accent
    style.colors[imgui.COLOR_TAB_HOVERED] = accent
    style.colors[imgui.COLOR_TAB_ACTIVE] = hover
    style.colors[imgui.COLOR_TAB_UNFOCUSED] = (0.15, 0.14, 0.12, 1.0)
    style.colors[imgui.COLOR_TAB_UNFOCUSED_ACTIVE] = (0.25, 0.1, 0.1, 1.0)

    # Menu Bar & Title Bar (Use primary background colors)
    style.colors[imgui.COLOR_MENUBAR_BACKGROUND] = bg_dark
    style.colors[imgui.COLOR_TITLE_BACKGROUND] = panel_dark
    style.colors[imgui.COLOR_TITLE_BACKGROUND_ACTIVE] = accent
    style.colors[imgui.COLOR_TITLE_BACKGROUND_COLLAPSED] = panel_dark

    # Scrollbar
    style.colors[imgui.COLOR_SCROLLBAR_BACKGROUND] = (0.15, 0.14, 0.12, 0.5)
    style.colors[imgui.COLOR_SCROLLBAR_GRAB] = (0.35, 0.33, 0.30, 1.0)
    style.colors[imgui.COLOR_SCROLLBAR_GRAB_HOVERED] = accent
    style.colors[imgui.COLOR_SCROLLBAR_GRAB_ACTIVE] = hover

    # Navigation/Highlight
    style.colors[imgui.COLOR_NAV_HIGHLIGHT] = hover
    style.colors[imgui.COLOR_CHECK_MARK] = text_light

    # Tables
    style.colors[imgui.COLOR_TABLE_HEADER_BACKGROUND] = panel_dark
    style.colors[imgui.COLOR_TABLE_BORDER_STRONG] = border_color
    style.colors[imgui.COLOR_TABLE_BORDER_LIGHT] = (0.25, 0.23, 0.20, 0.5)
    style.colors[imgui.COLOR_TABLE_ROW_BACKGROUND] = child_bg
    style.colors[imgui.COLOR_TABLE_ROW_BACKGROUND_ALT] = (0.19, 0.17, 0.14, 1.0)

    # Selection
    style.colors[imgui.COLOR_DRAG_DROP_TARGET] = (0.3, 0.4, 0.2, 0.5)
    style.colors[imgui.COLOR_TEXT_SELECTED_BACKGROUND] = accent

    # Geometry
    style.window_padding = (10, 10)
    style.frame_padding = (5, 3)
    style.item_spacing = (6, 4)

    style.frame_rounding = 2.0
    style.window_rounding = 5.0
    style.grab_rounding = 3.0

# -- src/ui/input_controls.py
def HSpinner(
    value,
    value_step,
    name,
    width=16,
    height=16,
    under=True,
    repeat_delay=0.25,
    repeat_rate=0.1,
):
    # Combined spinner with input field above buttons with auto-repeat on hold
    imgui.begin_group()

    # Input field at top
    imgui.push_item_width(width)
    input_changed, value = imgui.input_float(f"##input_{name}", value, 0, 0, "%.3f")
    imgui.pop_item_width()
    if under == False:
        imgui.same_line()

    btn_changed = False
    width_mul = 2.0 if under else 5.0

    # Create unique IDs for buttons
    minus_btn_id = f"##btn_{name}_minus"
    plus_btn_id = f"##btn_{name}_plus"

    # Track button state and timing
    if not hasattr(HSpinner, "button_states"):
        HSpinner.button_states = {}

    # Minus button (left)
    if imgui.button(f"-{minus_btn_id}", (width / width_mul) - 1, height):
        value -= value_step
        btn_changed = True

    # Check if minus button is held down
    if imgui.is_item_active() and imgui.is_mouse_down(0):  # Left mouse button
        current_time = time.time()
        btn_key = minus_btn_id

        # Initialize button state if not exists
        if btn_key not in HSpinner.button_states:
            HSpinner.button_states[btn_key] = {
                "first_press_time": current_time,
                "last_repeat_time": current_time,
                "has_repeated": False,
            }

        state = HSpinner.button_states[btn_key]

        # Check if enough time has passed for first repeat
        if (
            not state["has_repeated"]
            and (current_time - state["first_press_time"]) >= repeat_delay
        ):
            value -= value_step
            btn_changed = True
            state["has_repeated"] = True
            state["last_repeat_time"] = current_time
        # Check if enough time has passed for subsequent repeats
        elif (
            state["has_repeated"]
            and (current_time - state["last_repeat_time"]) >= repeat_rate
        ):
            value -= value_step
            btn_changed = True
            state["last_repeat_time"] = current_time
    else:
        # Reset button state when not pressed
        minus_btn_key = minus_btn_id
        if minus_btn_key in HSpinner.button_states:
            del HSpinner.button_states[minus_btn_key]

    imgui.same_line(0, 2)

    # Plus button (right)
    if imgui.button(f"+{plus_btn_id}", (width / width_mul) - 1, height):
        value += value_step
        btn_changed = True

    # Check if plus button is held down
    if imgui.is_item_active() and imgui.is_mouse_down(0):  # Left mouse button
        current_time = time.time()
        btn_key = plus_btn_id

        # Initialize button state if not exists
        if btn_key not in HSpinner.button_states:
            HSpinner.button_states[btn_key] = {
                "first_press_time": current_time,
                "last_repeat_time": current_time,
                "has_repeated": False,
            }

        state = HSpinner.button_states[btn_key]

        # Check if enough time has passed for first repeat
        if (
            not state["has_repeated"]
            and (current_time - state["first_press_time"]) >= repeat_delay
        ):
            value += value_step
            btn_changed = True
            state["has_repeated"] = True
            state["last_repeat_time"] = current_time
        # Check if enough time has passed for subsequent repeats
        elif (
            state["has_repeated"]
            and (current_time - state["last_repeat_time"]) >= repeat_rate
        ):
            value += value_step
            btn_changed = True
            state["last_repeat_time"] = current_time
    else:
        # Reset button state when not pressed
        plus_btn_key = plus_btn_id
        if plus_btn_key in HSpinner.button_states:
            del HSpinner.button_states[plus_btn_key]

    imgui.end_group()
    return input_changed or btn_changed, value


def input_vec3(name, vector, value_step=0.1, item_width=60):
    # Handles a 3D vector input with separate HSpinners for each component
    imgui.begin_group()
    changed = False
    for i, axis in enumerate(["x", "y", "z"]):
        c, vector[i] = HSpinner(vector[i], value_step, f"{name}_{axis}", item_width)
        changed = changed or c
        if i < 2:
            imgui.same_line()
    imgui.end_group()

    imgui.same_line()
    imgui.text(name)
    return changed, vector


def input_vec2(name, vector, value_step=0.1, item_width=60):
    # Handles a 3D vector input with separate HSpinners for each component
    imgui.begin_group()
    changed = False
    for i, axis in enumerate(["x", "y"]):
        c, vector[i] = HSpinner(vector[i], value_step, f"{name}_{axis}", item_width)
        changed = changed or c
        if i < 1:
            imgui.same_line()
    imgui.end_group()

    imgui.same_line()
    imgui.text(name)
    return changed, vector


def input_float(name, value, value_step=0.1, item_width=60):
    imgui.begin_group()
    changed, value = HSpinner(value, value_step, f"{name}_f", item_width, 20, False)
    imgui.same_line()
    imgui.end_group()

    imgui.same_line()
    imgui.text(name)
    return changed, value

# -- main.py

# --- GLOBAL STATE & INITIALIZATION ---

vertex_shader, fragment_shader_template, sdf_library = load_shaders()
shader_manager = ShaderManager(
    vertex_shader_src=vertex_shader, sdf_library_src=sdf_library, state=st
)
# --- SHADER RECOMPILATION ---


def recompile_shader(scene_builder):
    """Recompile the active shader program and return new uniforms."""
    new_shader, new_uniforms = shader_manager.get_or_compile(scene_builder)

    if new_shader is None:
        return False, None

    # Clean up old shader if it changed
    if st.shader is not None and st.shader != new_shader:
        old_hash = _find_shader_hash_in_cache(st.shader)
        if old_hash is None:
            glDeleteProgram(st.shader)

    st.shader = new_shader
    st.uniform_locs = new_uniforms
    return True, new_uniforms


def _find_shader_hash_in_cache(shader):
    """Find a shader's hash in the cache."""
    for cached_hash, (cached_shader, _) in st.shader_cache.items():
        if cached_shader == shader:
            return cached_hash
    return None


# --- INPUT & INTERACTION HANDLING ---


def handle_window_resize(window):
    """Get current window dimensions and calculate derived sizes."""
    width, height = glfw.get_framebuffer_size(window)
    menu_bar_height = int(imgui.get_frame_height())
    panel_width = int(width * cn["PANEL_WIDTH_RATIO"])
    rendering_width = width - 2 * panel_width
    rendering_height = height - menu_bar_height

    return (
        width,
        height,
        menu_bar_height,
        panel_width,
        rendering_width,
        rendering_height,
    )
# --- UI RENDERING - MENU BAR ---


def render_menu_bar(window, scene_builder):
    """Render the main menu bar and handle menu actions."""
    if not imgui.begin_main_menu_bar():
        return

    _render_file_menu(window, scene_builder)
    _render_edit_menu(scene_builder)
    _render_view_menu()
    _render_editor_menu()
    _render_about_menu()
    _render_shader_mode_buttons(window)

    imgui.end_main_menu_bar()


def _render_file_menu(window, scene_builder):
    """Render File menu with save/load/export options."""
    if not imgui.begin_menu("File", True):
        return

    if imgui.menu_item("Save Scene", "Ctrl+S")[0]:
        success, message = save_scene_dialog(scene_builder, window)
        st.save_load_message = message
        st.save_load_message_time = time.time()

    if imgui.menu_item("Load Scene", "Ctrl+O")[0]:
        success, message = load_scene_dialog(scene_builder)
        st.save_load_message = message
        st.save_load_message_time = time.time()
        if success:
            st.glob_history.undo_stack.clear()
            st.glob_history.redo_stack.clear()
            scene_builder.update_glob_history(st.glob_history)
            st.selected_item_id = None
            scene_builder.update_selected_item_id(st.selected_item_id)
            st.selection_mode = None
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

    imgui.separator()
    imgui.spacing()

    if imgui.begin_menu("Export..."):
        if imgui.menu_item("As Volume")[0]:
            st.show_export_vol_window = True
        if imgui.menu_item("To OBJ")[0]:
            st.show_export_obj_window = True
        imgui.end_menu()

    imgui.spacing()
    imgui.separator()
    imgui.spacing()

    if imgui.menu_item("Exit", "Alt+F4")[0]:
        glfw.set_window_should_close(window, False)
        st.show_exit_window = True

    imgui.end_menu()


def _render_edit_menu(scene_builder):
    """Render Edit menu with primitive/operation addition and compilation."""
    if not imgui.begin_menu("Edit", True):
        return

    if imgui.menu_item("Add Primitive/Operation", "Ctrl+A")[0]:
        st.show_add_change_window = True
        st.pending_change_node_id = None

    if imgui.menu_item("Compile Shader", "Ctrl+B")[0]:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.end_menu()


def _render_view_menu():
    """Render View menu with settings."""
    if not imgui.begin_menu("View", True):
        return

    if imgui.menu_item("Settings", "F10")[0]:
        st.show_settings_window = True

    imgui.end_menu()


def _render_editor_menu():
    """Render Editor menu with editor settings."""
    if not imgui.begin_menu("Editor", True):
        return

    if imgui.menu_item("Settings")[0]:
        st.show_editor_settings_window = True

    imgui.end_menu()


def _render_about_menu():
    """Render About menu with information."""
    if not imgui.begin_menu("About", True):
        return

    if imgui.menu_item("Information")[0]:
        st.show_about_window = True

    imgui.end_menu()


def _render_shader_mode_buttons(window):
    """Render shader mode selection buttons."""
    cursor_pos = imgui.get_cursor_pos()
    window_width = imgui.get_window_width()
    remaining_width = window_width - cursor_pos.x

    button_width = 100
    spacing = 20
    total_buttons_width = 3 * button_width + 2 * spacing
    start_x = (cursor_pos.x + (remaining_width - total_buttons_width)) / 2

    # Template button
    imgui.set_cursor_pos_x(start_x)
    if imgui.button("Template", button_width):
        st.shader_choice = 0
        success, new_uniforms = recompile_shader(st.scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    # Cycles button
    imgui.set_cursor_pos_x(start_x + button_width + spacing)
    if imgui.button("Cycles", button_width):
        st.shader_choice = 1
        success, new_uniforms = recompile_shader(st.scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    # Script button
    imgui.set_cursor_pos_x(start_x + 2 * (button_width + spacing))
    if imgui.button("Script", button_width):
        _launch_code_editor()


# --- UI RENDERING - WINDOWS & DIALOGS ---


def render_settings_window(
    width, height, scene_builder, rendering_width, rendering_height
):
    """Render the main settings window."""
    if not st.show_settings_window:
        return

    imgui.set_next_window_position(width // 2 - 200, height // 2 - 150)
    imgui.set_next_window_size(400, 300)
    is_open, st.show_settings_window = imgui.begin(
        "Settings", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_settings_window = False
        imgui.end()
        return

    _render_shader_selection_ui(scene_builder)
    _render_resolution_scale_ui()
    _render_sky_color_ui(scene_builder)
    _render_grid_or_samples_ui(scene_builder)
    _render_sun_direction_ui(scene_builder)
    _render_render_size_info(rendering_width, rendering_height)

    imgui.spacing()
    if imgui.button("Close", -1):
        st.show_settings_window = False

    imgui.end()


def _render_shader_selection_ui(scene_builder):
    """Render shader selection combo."""
    imgui.text("Rendering Settings")
    imgui.separator()
    imgui.text("Fragment Shader:")

    clicked, st.shader_choice = imgui.combo(
        "##shader_select",
        st.shader_choice,
        [name.replace("shaders/fragment/", "") for name in st.shader_names],
    )

    if clicked:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.spacing()
    imgui.separator()
    imgui.spacing()


def _render_resolution_scale_ui():
    """Render resolution scale slider."""
    imgui.text("Resolution Scale:")
    imgui.same_line()
    imgui.text(f"{st.resolution_scale:.2f}x")

    changed, st.resolution_scale = imgui.slider_float(
        "##st.resolution_scale", st.resolution_scale, 0.25, 2.0, "%.2f"
    )

    if changed:
        st.frame_count = 0

    imgui.spacing()
    imgui.text_colored("1.0 = Normal resolution", 0.7, 0.7, 0.7, 1.0)
    imgui.text_colored("2.0 = Oversampling (better quality)", 0.7, 0.7, 0.7, 1.0)
    imgui.text_colored("<1.0 = Low resolution (better performance)", 0.7, 0.7, 0.7, 1.0)
    imgui.spacing()
    imgui.separator()


def _render_sky_color_ui(scene_builder):
    """Render sky color pickers."""
    imgui.text("Sky Top Color:")
    top_color_changed, top_color_rgba = imgui.color_edit3(
        "SkyTopColor##color",
        st.sky_top_color[0],
        st.sky_top_color[1],
        st.sky_top_color[2],
    )

    if top_color_changed:
        st.sky_top_color = list(top_color_rgba[:3])
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.text("Sky Bottom Color:")
    bottom_color_changed, bottom_color_rgba = imgui.color_edit3(
        "SkyBottomColor##color",
        st.sky_bottom_color[0],
        st.sky_bottom_color[1],
        st.sky_bottom_color[2],
    )

    if bottom_color_changed:
        st.sky_bottom_color = list(bottom_color_rgba[:3])
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_grid_or_samples_ui(scene_builder):
    """Render grid or samples UI based on shader choice."""
    if st.shader_choice == 0:
        imgui.text("Grid Enabled:")
        changed, st.GridEnabled = imgui.checkbox("", st.GridEnabled)
        if changed:
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

        imgui.spacing()
        imgui.separator()

    elif st.shader_choice == 1:
        imgui.text("Max Samples count:")
        changed, st.max_frames = imgui.input_int("", st.max_frames)
        st.max_frames = max(st.max_frames, 8)
        if changed:
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

        imgui.spacing()
        imgui.separator()


def _render_sun_direction_ui(scene_builder):
    """Render sun direction input."""
    imgui.text("Sun:")
    changed, st.LightDir = input_vec3("Sun Direction", st.LightDir)
    if changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.spacing()
    imgui.separator()


def _render_render_size_info(rendering_width, rendering_height):
    """Display current render sizes."""
    scaled_w = int(rendering_width * st.resolution_scale)
    scaled_h = int(rendering_height * st.resolution_scale)
    imgui.text(f"Current render size: {scaled_w}x{scaled_h}")
    imgui.text(f"Base size: {rendering_width}x{rendering_height}")


def render_editor_settings_window(width, height):
    """Render the editor settings window with tabbed interface."""
    if not st.show_editor_settings_window:
        return

    imgui.set_next_window_position(width // 2 - 400, height // 2 - 300)
    imgui.set_next_window_size(800, 600)

    is_open, st.show_editor_settings_window = imgui.begin(
        "Editor Settings", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_editor_settings_window = False
        imgui.end()
        return

    if imgui.begin_child("SettingsTabs", 0, 0, border=False):
        sidebar_width = 150

        # Left sidebar navigation
        imgui.begin_group()
        if imgui.button("Themes", width=sidebar_width):
            st.current_settings_tab = "Themes"
        imgui.separator()
        if imgui.button("User", width=sidebar_width):
            st.current_settings_tab = "User"
        imgui.separator()
        if imgui.button("Shortcuts", width=sidebar_width):
            st.current_settings_tab = "Shortcuts"
        imgui.end_group()

        imgui.set_cursor_pos_x(sidebar_width + 10)
        imgui.same_line()

        # Right content panel
        window_width = imgui.get_window_width()
        content_width = window_width - sidebar_width - 30

        if imgui.begin_child("SettingsContent", content_width, 400, border=False):
            _render_settings_tab_content()
            imgui.end_child()

        imgui.end_child()

    imgui.end()


def _render_settings_tab_content():
    """Render the active settings tab content."""
    if st.current_settings_tab == "Themes":
        _render_themes_tab()
    elif st.current_settings_tab == "User":
        _render_user_tab()
    elif st.current_settings_tab == "Shortcuts":
        _render_shortcuts_tab()


def _render_themes_tab():
    """Render themes customization tab."""
    changes = []
    for label in st.theme:
        item = st.theme[label]
        if isinstance(item, list) and len(item) == 4:
            changed, color_rgba = imgui.color_edit4(label, *item)
            if changed:
                changes.append((label, list(color_rgba)))
        elif isinstance(item, list) and len(item) == 2:
            changed, size = input_vec2(label, item)
            if changed:
                changes.append((label, list(size)))

    for label, new_value in changes:
        st.theme[label] = new_value
        setattr(ui_themes, label, new_value)

    if changes:
        ui_themes.setup_theme()

    imgui.spacing()
    if imgui.button("Reset Theme", -1):
        st.theme = copy.deepcopy(st.default_uconfig["Theme"])
        for label, item in st.theme.items():
            setattr(ui_themes, label, item)
        ui_themes.setup_theme()

    imgui.spacing()
    imgui.separator()
    imgui.spacing()


def _render_user_tab():
    """Render user profile settings tab."""
    imgui.text("User Profile Settings Content Here... WIP")


def _render_shortcuts_tab():
    """Render keyboard shortcuts tab."""
    for name, keys in ShortCuts.items():
        imgui.text(name)
        imgui.same_line()
        for key in (keys,):
            imgui.text(str(key))
            imgui.same_line()
        imgui.spacing()


def render_export_windows(window, scene_builder):
    """Render volume and OBJ export windows."""
    _render_export_volume_window(window, scene_builder)
    _render_export_obj_window(window, scene_builder)


def _render_export_volume_window(window, scene_builder):
    """Render the volume export dialog."""
    if not st.show_export_vol_window:
        return

    width = glfw.get_window_size(window)[0]
    height = glfw.get_window_size(window)[1]

    imgui.set_next_window_position(width // 2 - 150, height // 2 - 125)
    imgui.set_next_window_size(300, 250)
    is_open, st.show_export_vol_window = imgui.begin(
        "Export as Volume", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_export_vol_window = False
        imgui.end()
        return

    imgui.text("Grid Size:")
    changed, st.grid_size = imgui.input_int("##GridSize", st.grid_size, 8)
    imgui.text_colored(
        "Note that its dimensions range \nfrom -GridSize/2 to +GridSize/2.",
        0.56,
        0.93,
        0.56,
    )

    imgui.spacing()
    changed, st.vox_quality = input_float("Vox. Quality", st.vox_quality, 0.25, 100)
    changed, st.exp_use_color = imgui.checkbox("Use Color", st.exp_use_color)

    imgui.separator()
    imgui.spacing()

    file_preview_size = sdfexp.calculate_sdf_file_size(
        st.grid_size, st.vox_quality, st.exp_use_color
    )
    if file_preview_size[1] > 1:
        imgui.text(f"File size = {file_preview_size[1]:.2f} mb")
    else:
        imgui.text(f"File size = {file_preview_size[0]:.2f} kb")

    imgui.spacing()
    imgui.spacing()

    if imgui.button("Cancel", 135, 30):
        st.show_export_vol_window = False

    imgui.same_line(150)

    if imgui.button("Export", 135, 30):
        code = scene_builder.generate_raymarch_code()
        comp_bin = sdfexp.compute_sdf_3d(
            st.grid_size,
            st.vox_quality,
            code,
            st.additional_scene_code,
            st.exp_use_color,
            window,
        )
        save_sdfvol_dialog(sdfexp, comp_bin)
        st.show_export_vol_window = False

    imgui.end()


def _render_export_obj_window(window, scene_builder):
    """Render the OBJ export dialog."""
    if not st.show_export_obj_window:
        return

    width = glfw.get_window_size(window)[0]
    height = glfw.get_window_size(window)[1]

    imgui.set_next_window_position(width // 2 - 150, height // 2 - 130)
    imgui.set_next_window_size(300, 260)
    is_open, st.show_export_obj_window = imgui.begin(
        "Export to OBJ", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_export_obj_window = False
        imgui.end()
        return

    imgui.text("Grid Size:")
    changed, st.grid_size = imgui.input_int("##GridSize", st.grid_size, 8)
    imgui.text_colored(
        "Note that its dimensions range \nfrom -GridSize/2 to +GridSize/2.",
        0.56,
        0.93,
        0.56,
    )

    imgui.spacing()
    changed, st.vox_quality = input_float(
        "Voxelization Quality", st.vox_quality, 0.25, 100
    )
    imgui.separator()
    imgui.spacing()

    changed, st.export_level = input_float("Level", st.export_level, 0.05, 100)
    st.export_level = np.clip(st.export_level, 0.0, 1.0)

    imgui.spacing()
    changed, st.export_z_up = imgui.checkbox("Z up", st.export_z_up)
    imgui.same_line()
    changed, st.exp_use_color = imgui.checkbox("Use Color", st.exp_use_color)

    imgui.separator()
    imgui.spacing()

    if imgui.button("Cancel", 135, 30):
        st.show_export_obj_window = False

    imgui.same_line(150)

    if imgui.button("Export", 135, 30):
        code = scene_builder.generate_raymarch_code()
        comp_bin = sdfexp.compute_sdf_3d(
            st.grid_size,
            st.vox_quality,
            code,
            st.additional_scene_code,
            st.exp_use_color,
            window,
        )

        dist_sdf = None
        color_sdf = None

        if isinstance(comp_bin, tuple):
            elvl = np.interp(
                st.export_level, [0, 1], [comp_bin[0].min(), comp_bin[0].max()]
            )
            dist_sdf, color_sdf = comp_bin
        else:
            elvl = np.interp(st.export_level, [0, 1], [comp_bin.min(), comp_bin.max()])
            dist_sdf = comp_bin

        success, message = save_sdfobj_dialog(
            sdfexp, dist_sdf, color_sdf, st.export_z_up, elvl, st.exp_use_color
        )
        st.export_obj_message = [success, message]
        st.export_obj_message_time = time.time()
        st.show_export_obj_window = False

    imgui.end()


def render_status_message_window(width):
    """Render transient status messages."""
    if st.save_load_message is not None:
        if time.time() - st.save_load_message_time < 3.0:
            imgui.set_next_window_position(width // 2 - 150, 100)
            imgui.begin(
                "Status", False, imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE
            )

            is_success = (
                "saved" in st.save_load_message.lower()
                or "loaded" in st.save_load_message.lower()
            )
            color = (0.0, 1.0, 0.0, 1.0) if is_success else (1.0, 0.0, 0.0, 1.0)
            imgui.text_colored(st.save_load_message, *color)

            imgui.same_line(350, 0)
            if imgui.button("copy"):
                pyperclip.copy(st.save_load_message)

            imgui.end()
        else:
            st.save_load_message = None

    if st.export_obj_message is not None:
        if time.time() - st.export_obj_message_time < 3.0:
            imgui.set_next_window_position(width // 2 - 150, 100)
            imgui.begin(
                "Status", False, imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE
            )

            is_success = st.export_obj_message[0]
            color = (0.0, 1.0, 0.0, 1.0) if is_success else (1.0, 0.0, 0.0, 1.0)
            imgui.text_colored(st.export_obj_message[1], *color)

            imgui.same_line(350, 0)
            if imgui.button("copy"):
                pyperclip.copy(st.export_obj_message[1])

            imgui.end()
        else:
            st.export_obj_message = None


def render_error_window():
    """Render shader compilation error display."""
    if not st.shader_compile_error:
        return

    width = (
        glfw.get_window_size(glfw.get_current_context())[0]
        if glfw.get_current_context()
        else 800
    )
    height = (
        glfw.get_window_size(glfw.get_current_context())[1]
        if glfw.get_current_context()
        else 600
    )

    imgui.set_next_window_position(width // 2 - 200, height // 2 - 50)
    imgui.set_next_window_size(400, 100)
    imgui.begin("Shader Compilation Error", True, imgui.WINDOW_ALWAYS_AUTO_RESIZE)
    imgui.text_colored("Error:", 1.0, 0.0, 0.0, 1.0)
    imgui.same_line()
    imgui.text_wrapped(st.shader_compile_error)
    if imgui.button("Dismiss"):
        st.shader_compile_error = None
    imgui.end()


def render_scene_tree_panel(width, height, menu_bar_height, panel_width, scene_builder):
    """Render the left panel with scene hierarchy."""
    imgui.set_next_window_position(0, menu_bar_height)
    imgui.set_next_window_size(panel_width, height - menu_bar_height)
    imgui.begin(
        "Scene Tree",
        False,
        imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE,
    )

    imgui.text("Scene Hierarchy:")
    imgui.separator()

    for root_id in scene_builder.root_children:
        _render_scene_node_recursive(root_id, scene_builder, panel_width, 0)

    imgui.spacing()
    imgui.separator()

    if imgui.button(f"Add (Ctrl+A)", -1):
        st.show_add_change_window = True
        st.pending_change_node_id = None

    imgui.end()


def _render_scene_node_recursive(node_id, scene_builder, panel_width, depth):
    """Recursively render scene hierarchy nodes."""
    node = scene_builder.get_node(node_id)
    if not node:
        return

    item_data = node.item_data
    children = node.children
    is_leaf = len(children) == 0

    label = _format_node_label(item_data.ui_name, node_id)

    # Determine tree node flags
    flags = 0
    if not is_leaf:
        flags |= imgui.TREE_NODE_DEFAULT_OPEN
    else:
        flags |= imgui.TREE_NODE_LEAF

    if st.selected_item_id == node_id:
        flags |= imgui.TREE_NODE_SELECTED

    # Root level movement controls
    if node.parent_id is None and node_id in scene_builder.root_children:
        _render_root_node_movement_buttons(node_id, scene_builder)

    # Delete button
    imgui.push_id(f"delete_{node_id}")
    clicked_delete = imgui.button("X", 20, 20)
    imgui.pop_id()

    if clicked_delete:
        scene_builder.delete_node(node_id)
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms
        return

    imgui.same_line()

    # Tree node
    node_open = imgui.tree_node(label, flags)

    # Handle selection
    if imgui.is_item_clicked():
        _handle_scene_node_selection(node_id, scene_builder)

    # Right-click context menu
    _render_node_context_menu(node_id, node, scene_builder)

    # Render children
    if children:
        for child_id in list(children):
            _render_scene_node_recursive(
                child_id, scene_builder, panel_width, depth + 1
            )

    if node_open:
        imgui.tree_pop()


def _format_node_label(name, op_id, max_chars=16):
    """Format node label with truncation."""
    if len(name) > max_chars:
        truncated_name = name[: max_chars - 3] + "..."
    else:
        truncated_name = name
    return f"{truncated_name} ({op_id})"


def _render_root_node_movement_buttons(node_id, scene_builder):
    """Render up/down buttons for root-level nodes."""
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (1, 1))
    root_idx = scene_builder.root_children.index(node_id)

    if imgui.arrow_button(f"##up_{node_id}", 2):
        if root_idx > 0:
            scene_builder.move_root_node(node_id, root_idx - 1)
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

    imgui.same_line()

    if imgui.arrow_button(f"##down_{node_id}", 3):
        if root_idx < len(scene_builder.root_children) - 1:
            scene_builder.move_root_node(node_id, root_idx + 1)
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

    imgui.pop_style_var(1)
    imgui.same_line()


def _handle_scene_node_selection(node_id, scene_builder):
    """Handle left-click node selection with Ctrl for multi-select."""
    io_local = imgui.get_io()
    if io_local.key_ctrl:
        if node_id in st.selected_items:
            st.selected_items.remove(node_id)
        else:
            st.selected_items.add(node_id)
        if len(st.selected_items) > 0:
            st.selected_item_id = None
    else:
        st.selected_items.clear()
        st.selected_item_id = node_id
        scene_builder.update_selected_item_id(st.selected_item_id)
        st.selection_mode = "node"
        st.renaming_item_id = None
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_node_context_menu(node_id, node, scene_builder):
    """Render right-click context menu for nodes."""
    popup_id = f"node_ctx_{node_id}"
    if imgui.is_item_hovered() and imgui.is_mouse_clicked(1):
        imgui.open_popup(popup_id)

    if imgui.begin_popup(popup_id):
        if node.node_type == "operation":
            if imgui.menu_item("Change Operation Type")[0]:
                st.pending_change_node_id = node_id
                st.show_add_change_window = True
                imgui.close_current_popup()
        else:
            if imgui.menu_item("Change Type")[0]:
                st.pending_change_node_id = node_id
                st.show_add_change_window = True
                imgui.close_current_popup()

        imgui.separator()

        if imgui.menu_item("Change Properties")[0]:
            st.property_change_node_id = node_id
            st.show_property_change_window = True
            imgui.close_current_popup()

        if imgui.menu_item("Reparent")[0]:
            st.reparent_node_id = node_id
            st.show_reparent_window = True
            imgui.close_current_popup()

        imgui.end_popup()


def render_inspector_panel(width, height, menu_bar_height, panel_width, scene_builder):
    """Render the right panel with property inspector."""
    imgui.set_next_window_position(width - panel_width, menu_bar_height)
    imgui.set_next_window_size(panel_width, height - menu_bar_height)
    imgui.begin(
        "Inspector",
        False,
        imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE,
    )

    if (
        st.selected_item_id is not None
        and st.selected_item_id in scene_builder.id_to_node
    ):
        node = scene_builder.get_node(st.selected_item_id)
        if node:
            _render_node_inspector(node, scene_builder, panel_width)
    else:
        imgui.text("No node selected")
        imgui.text("Click on a node in the Scene Tree")

    imgui.end()


def _render_node_inspector(node, scene_builder, panel_width):
    """Render inspector content for a selected node."""
    item_data = node.item_data

    imgui.text(f"Type: {node.node_type}")
    if node.node_type == "operation":
        imgui.text(f"Operation: {item_data.operation_type}")
    else:
        imgui.text(f"Primitive: {item_data.primitive_type}")

    imgui.separator()
    imgui.text(f"Selected: {item_data.ui_name}")

    _render_node_rename_ui(node, scene_builder)
    imgui.separator()

    if node.node_type == "primitive":
        _render_primitive_inspector(node, scene_builder, item_data, panel_width)
    elif node.node_type == "operation":
        _render_operation_inspector(node, scene_builder, item_data)


def _render_node_rename_ui(node, scene_builder):
    """Render rename input field."""
    if imgui.button("Rename"):
        st.renaming_item_id = st.selected_item_id
        st.rename_text = node.item_data.ui_name

    if st.renaming_item_id == st.selected_item_id:
        changed, st.rename_text = imgui.input_text("##rename", st.rename_text, 256)

        if imgui.button("OK", 60):
            scene_builder.rename_node(st.selected_item_id, st.rename_text)
            st.renaming_item_id = None
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

        imgui.same_line()
        if imgui.button("Cancel", 60):
            st.renaming_item_id = None


def _render_primitive_inspector(node, scene_builder, item_data, panel_width):
    """Render inspector for primitive nodes."""
    panel_elem_width_vec3 = (panel_width / 4) - 14
    panel_elem_width_float = (panel_width / 2) - 14

    primitive = node.item_data

    # Type-specific properties
    _render_primitive_type_properties(
        primitive, node, scene_builder, panel_elem_width_vec3, panel_elem_width_float
    )

    # Common transform properties
    imgui.begin_group()
    imgui.spacing()
    imgui.separator()
    imgui.dummy((panel_width / 4) - 8, 0)
    imgui.same_line()
    imgui.text_colored("Transform", 1.0, 0.7, 0.5, 1.0)
    imgui.spacing()
    imgui.end_group()

    changed, item_data.position = input_vec3(
        "Position", item_data.position, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )
    if changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    changed, item_data.rotation = input_vec3(
        "Rotation", item_data.rotation, cn["STEP_VARIABLE_ANGLE"], panel_elem_width_vec3
    )
    if changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    changed, item_data.scale = input_vec3(
        "Scale", item_data.scale, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )
    if changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    # Color properties
    imgui.begin_group()
    imgui.spacing()
    imgui.separator()
    imgui.dummy((panel_width / 3) - 12, 0)
    imgui.same_line()
    imgui.text_colored("Color", 1.0, 0.7, 0.5, 1.0)
    imgui.spacing()
    imgui.end_group()

    color_changed, color_rgba = imgui.color_edit3("Color##color", *primitive.color)
    if color_changed:
        primitive.color = list(color_rgba[:3])
        scene_builder.modify_primitive_property(node.item_id, "color", primitive.color)
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.spacing()
    imgui.text("RGB Sliders:")
    r_changed, primitive.color[0] = imgui.slider_float(
        "R##color_r", primitive.color[0], 0.0, 1.0
    )
    g_changed, primitive.color[1] = imgui.slider_float(
        "G##color_g", primitive.color[1], 0.0, 1.0
    )
    b_changed, primitive.color[2] = imgui.slider_float(
        "B##color_b", primitive.color[2], 0.0, 1.0
    )

    if r_changed or g_changed or b_changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_primitive_type_properties(
    primitive, node, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render type-specific primitive properties."""
    prim_type = primitive.primitive_type

    if prim_type == "sprite":
        _render_sprite_properties(
            primitive,
            node,
            scene_builder,
            panel_elem_width_vec3,
            panel_elem_width_float,
        )
    elif prim_type == "cone":
        _render_cone_properties(primitive, scene_builder, panel_elem_width_float)
    elif prim_type == "plane":
        _render_plane_properties(
            primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
        )
    elif prim_type == "pointer":
        _render_pointer_properties(
            primitive,
            node,
            scene_builder,
            panel_elem_width_vec3,
            panel_elem_width_float,
        )
    elif prim_type == "curve":
        _render_curve_properties(
            primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
        )
    else:
        _render_standard_primitive_properties(
            primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
        )

    # Round box special parameter
    if prim_type == "round_box":
        imgui.spacing()
        changed, primitive.kwargs["radius"] = input_float(
            "Radius",
            primitive.kwargs.get("radius", 0.1),
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        if changed:
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms


def _render_sprite_properties(
    primitive, node, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render sprite-specific properties."""
    sprite_idx = primitive.kwargs.get("sprite_index", None)
    if sprite_idx is None or sprite_idx >= len(st.sprites_array):
        imgui.text_colored("Sprite data missing or corrupted", 1.0, 0.0, 0.0, 1.0)
        return

    spr = st.sprites_array[sprite_idx]
    imgui.text("Plane parameters:")

    changed, primitive.position = input_vec3(
        "Point", primitive.position, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )
    changed2, spr.planeNormal = input_vec3(
        "Normal", spr.planeNormal, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )
    changed3, spr.planeWidth = input_float(
        "Width", spr.planeWidth, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )
    changed4, spr.planeHeight = input_float(
        "Height", spr.planeHeight, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )
    spr.planePoint = primitive.position

    if changed or changed2 or changed3 or changed4:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.separator()
    imgui.text("Mapping:")

    uv2 = spr.uvSize
    changed_uv, uv2 = input_vec2("UV Size", uv2, 0.1, panel_elem_width_vec3)
    spr.uvSize[0], spr.uvSize[1] = uv2[0], uv2[1]

    changed_alpha, spr.Alpha = input_float(
        "Alpha", spr.Alpha, 0.01, panel_elem_width_float
    )
    changed_lod, spr.LOD = input_float("LOD", spr.LOD, 0.1, panel_elem_width_float)

    if changed_uv or changed_alpha or changed_lod:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    # Texture status and loading
    if spr.texture_id:
        imgui.text(f"Texture loaded: {spr.tex_size[0]}x{spr.tex_size[1]}")
    else:
        imgui.text_colored("No texture loaded", 0.9, 0.3, 0.3, 1.0)

    imgui.spacing()
    if imgui.button("Load Texture", -1):
        _load_sprite_texture(spr, sprite_idx, scene_builder)


def _render_cone_properties(primitive, scene_builder, panel_elem_width_float):
    """Render cone-specific properties."""
    c_sin = primitive.kwargs.get("c_sin", 0.5)
    c_cos = primitive.kwargs.get("c_cos", 0.866)
    height = primitive.kwargs.get("height", 1.0)

    changed1, c_sin = input_float(
        "Sin(Angle)", c_sin, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )
    changed2, c_cos = input_float(
        "Cos(Angle)", c_cos, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )
    changed3, height = input_float(
        "Height", height, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )

    if changed1 or changed2 or changed3:
        primitive.kwargs["c_sin"] = c_sin
        primitive.kwargs["c_cos"] = c_cos
        primitive.kwargs["height"] = height
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_plane_properties(
    primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render plane-specific properties."""
    normal = primitive.kwargs.get("normal", [0.0, 1.0, 0.0])
    h = primitive.kwargs.get("h", 0.0)

    changed1, normal = input_vec3(
        "Normal", normal, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )
    changed2, h = input_float(
        "Offset (h)", h, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )

    if changed1 or changed2:
        # Normalize the normal vector
        norm_len = math.sqrt(normal[0] ** 2 + normal[1] ** 2 + normal[2] ** 2)
        if norm_len > 0.001:
            normal = [normal[0] / norm_len, normal[1] / norm_len, normal[2] / norm_len]

        primitive.kwargs["normal"] = normal
        primitive.kwargs["h"] = h
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_pointer_properties(
    primitive, node, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render pointer function properties."""
    changed_pos, primitive.position = input_vec3(
        "Position", primitive.position, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
    )

    if changed_pos:
        scene_builder.modify_primitive_property(
            node.item_id, "position", primitive.position
        )
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    # Pointer function selection
    pointer_funcs = [
        "pointer_identity",
        "pointer_symmetry_x",
        "pointer_symmetry_y",
        "pointer_symmetry_z",
    ]

    current_func = primitive.kwargs.get("func", "pointer_identity")
    try:
        current_index = pointer_funcs.index(current_func)
    except ValueError:
        pointer_funcs.append(current_func)
        current_index = len(pointer_funcs) - 1

    clicked, new_index = imgui.combo("Function", current_index, pointer_funcs)
    if clicked:
        new_func = pointer_funcs[new_index]
        primitive.kwargs["func"] = new_func
        scene_builder.modify_primitive_property(node.item_id, "kwargs.func", new_func)
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.separator()
    imgui.text(
        "Pointer functions mutate \nthe raymarch point `p` \nfor subsequent primitives."
    )
    imgui.text_colored(
        "Place a pointer earlier in \nthe tree to affect later objects.",
        0.9,
        0.8,
        0.2,
        1.0,
    )


def _render_curve_properties(
    primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render curve-specific properties."""
    imgui.spacing()

    # Points array editor
    points = primitive.kwargs.get("points", [[0, 0, 0], [1, 1, 1]])
    imgui.text("Curve Points:")

    points_to_remove = None
    for i, pt in enumerate(points):
        changed, new_pt = input_vec3(
            f"Point {i}", list(pt), cn["STEP_VARIABLE_FLOAT"], panel_elem_width_vec3
        )
        if changed:
            points[i] = new_pt
            primitive.kwargs["points"] = points
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms

        imgui.same_line()
        if imgui.button(f"Remove##pt{i}", width=60):
            points_to_remove = i

    if points_to_remove is not None and len(points) > 2:
        points.pop(points_to_remove)
        primitive.kwargs["points"] = points
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    if imgui.button("Add Point", width=-1):
        points.append([0.0, 0.0, 0.0])
        primitive.kwargs["points"] = points
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    imgui.spacing()

    # Thickness parameter
    thickness = primitive.kwargs.get("thickness", 0.1)
    changed, thickness = input_float(
        "Thickness", thickness, cn["STEP_VARIABLE_FLOAT"], panel_elem_width_float
    )
    if changed:
        primitive.kwargs["thickness"] = thickness
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_standard_primitive_properties(
    primitive, scene_builder, panel_elem_width_vec3, panel_elem_width_float
):
    """Render standard size/radius properties for most primitives."""
    primitive.size_or_radius = (
        list(primitive.size_or_radius)
        if isinstance(primitive.size_or_radius, tuple)
        else primitive.size_or_radius
    )
    primitive.size_or_radius = (
        [primitive.size_or_radius]
        if isinstance(primitive.size_or_radius, float)
        else primitive.size_or_radius
    )

    changed = False
    prim_type = primitive.primitive_type

    if prim_type == "sphere":
        changed, primitive.size_or_radius[0] = input_float(
            "Radius",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )

    elif prim_type == "torus":
        changed1, primitive.size_or_radius[0] = input_float(
            "Major Radius",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed2, primitive.size_or_radius[1] = input_float(
            "Minor Radius",
            primitive.size_or_radius[1],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed = changed1 or changed2

    elif prim_type == "hex_prism":
        changed1, primitive.size_or_radius[0] = input_float(
            "Hex Radius",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed2, primitive.size_or_radius[1] = input_float(
            "Height",
            primitive.size_or_radius[1],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed = changed1 or changed2

    elif prim_type == "vertical_capsule":
        changed1, primitive.size_or_radius[0] = input_float(
            "Height",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed2, primitive.size_or_radius[1] = input_float(
            "Radius",
            primitive.size_or_radius[1],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed = changed1 or changed2

    elif prim_type == "capped_cylinder":
        changed1, primitive.size_or_radius[0] = input_float(
            "Radius",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed2, primitive.size_or_radius[1] = input_float(
            "Height",
            primitive.size_or_radius[1],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed = changed1 or changed2

    elif prim_type == "rounded_cylinder":
        changed1, primitive.size_or_radius[0] = input_float(
            "Radius A",
            primitive.size_or_radius[0],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed2, primitive.size_or_radius[1] = input_float(
            "Radius B",
            primitive.size_or_radius[1],
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed3, primitive.kwargs["height"] = input_float(
            "Height",
            primitive.kwargs.get("height", 1.0),
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_float,
        )
        changed = changed1 or changed2 or changed3

    elif prim_type not in ["cone", "plane", "pointer", "sprite", "curve"]:
        changed, primitive.size_or_radius = input_vec3(
            "Size",
            primitive.size_or_radius,
            cn["STEP_VARIABLE_FLOAT"],
            panel_elem_width_vec3,
        )

    if changed:
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms


def _render_operation_inspector(node, scene_builder, item_data):
    """Render inspector for operation nodes."""
    imgui.text(f"Operation Type: {item_data.operation_type}")

    # Show operands
    imgui.text("Operands:")
    for i, operand_id in enumerate(node.children):
        operand_node = scene_builder.get_node(operand_id)
        if operand_node:
            imgui.text(f"  {i+1}. {operand_node.item_data.ui_name} ({operand_id})")

    # Show smooth_k if applicable
    if hasattr(item_data, "smooth_k") and item_data.smooth_k is not None:
        changed, new_k = imgui.slider_float("Smooth K", item_data.smooth_k, 0.0, 1.0)
        if changed:
            item_data.smooth_k = new_k
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms


def render_add_change_window(width, height, scene_builder):
    """Render the combined add/change type dialog."""
    if not st.show_add_change_window:
        return

    imgui.set_next_window_position(width // 2 - 300, height // 2 - 235)
    imgui.set_next_window_size(600, 470)
    is_open, st.show_add_change_window = imgui.begin(
        "Add / Change Type", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_add_change_window = False
        st.pending_change_node_id = None
        imgui.end()
        return

    primitives_list = _get_primitives_list()
    operations_list = _get_operations_list()

    # Two-column layout
    imgui.columns(2, "add_change_cols", border=True)
    imgui.set_column_width(0, 290)

    # Left column: Primitives
    imgui.text("Primitives")
    imgui.separator()

    for label, prim_type, size in primitives_list:
        if imgui.button(label, -1, 24):
            _handle_primitive_selection(prim_type, label, size, scene_builder)

    # Right column: Operations
    imgui.next_column()
    imgui.text("Operations")
    imgui.separator()

    for label, op_type, operand_count, description in operations_list:
        if imgui.button(label, -1, 24):
            _handle_operation_selection(op_type, label, scene_builder)

        if imgui.is_item_hovered():
            imgui.set_tooltip(description)

    # Bottom buttons
    imgui.columns(1)
    imgui.separator()
    imgui.spacing()
    imgui.same_line(20, 0)

    if imgui.button("Cancel", 265, 28):
        st.show_add_change_window = False
        st.pending_change_node_id = None

    imgui.same_line(305, 0)

    if imgui.button("Close", 265, 28):
        st.show_add_change_window = False
        st.pending_change_node_id = None

    imgui.end()


def _get_primitives_list():
    """Return list of available primitives."""
    return [
        ("Box", "box", (0.5, 0.5, 0.5)),
        ("Sphere", "sphere", 0.5),
        ("Round Box", "round_box", (0.5, 0.5, 0.5)),
        ("Torus", "torus", (0.5, 0.25)),
        ("Cone", "cone", None),
        ("Plane", "plane", None),
        ("Hex Prism", "hex_prism", (0.5, 0.5)),
        ("Vertical Capsule", "vertical_capsule", (1.0, 0.3)),
        ("Capped Cylinder", "capped_cylinder", (0.3, 1.0)),
        ("Rounded Cylinder", "rounded_cylinder", (0.3, 0.3)),
    ]


def _get_operations_list():
    """Return list of available operations."""
    return [
        ("Union", "union", 2, "Combines two shapes (minimum distance)"),
        ("Subtraction", "sub", 2, "Subtracts second from first"),
        ("Intersection", "inter", 2, "Keeps only overlapping parts"),
        ("Smooth Union", "sunion", 2, "Union with smooth blending"),
        ("Smooth Subtraction", "ssub", 2, "Subtraction with smooth blending"),
        ("Smooth Intersection", "sinter", 2, "Intersection with smooth blending"),
        ("Mix", "mix", 2, "Blends between two distances"),
        ("Invert", "invert", 1, "Inverts the shape"),
        ("Round", "round", 1, "Rounds the shape"),
        ("Onion", "onion", 1, "Creates a shell effect"),
        ("XOR", "xor", 2, "Exclusive OR operation"),
        ("snoiseDisp", "snoiseDisp", 1, "Noise displacement"),
    ]


def _handle_primitive_selection(prim_type, label, size, scene_builder):
    """Handle primitive type selection in add/change dialog."""
    if st.pending_change_node_id is None:
        # Add new primitive
        new_id = scene_builder.add_standalone_primitive(
            prim_type,
            position=[0.0, 0.0, 0.0],
            size_or_radius=size if size is not None else 0.5,
            ui_name=label,
        )
        if new_id:
            st.selected_items.clear()
            st.selected_item_id = new_id
            scene_builder.update_selected_item_id(st.selected_item_id)
            st.selection_mode = "node"
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms
    else:
        # Change existing node to this primitive
        scene_builder.change_node_to_primitive(
            st.pending_change_node_id,
            prim_type,
            position=None,
            size_or_radius=(size if size is not None else 0.5),
        )
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

        st.pending_change_node_id = None

    st.show_add_change_window = False


def _handle_operation_selection(op_type, label, scene_builder):
    """Handle operation type selection in add/change dialog."""
    if st.pending_change_node_id is None:
        # Add new operation
        new_op_id = scene_builder.add_operation_with_auto_primitives(
            op_type, auto_primitive_type="box", ui_name=label
        )
        if new_op_id:
            st.selected_items.clear()
            st.selected_item_id = new_op_id
            scene_builder.update_selected_item_id(st.selected_item_id)
            st.selection_mode = "node"
            success, new_uniforms = recompile_shader(scene_builder)
            if success:
                st.uniform_locs = new_uniforms
    else:
        # Convert existing node to this operation type
        scene_builder.change_node_to_operation(
            st.pending_change_node_id, op_type, auto_primitive_type="box"
        )
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

        st.pending_change_node_id = None

    st.show_add_change_window = False


def render_property_change_window(width, height, scene_builder):
    """Render the property change window for symmetry and other properties."""
    if not st.show_property_change_window:
        return

    imgui.set_next_window_position(width // 2 - 150, height // 2 - 125)
    imgui.set_next_window_size(300, 250)
    is_open, st.show_property_change_window = imgui.begin(
        "Change Properties", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_property_change_window = False
        st.property_change_node_id = None
        imgui.end()
        return

    node = scene_builder.get_node(st.property_change_node_id)
    if not node:
        imgui.end()
        return

    prim = node.item_data
    sym = prim.properties.get("symmetry")
    if sym is None:
        sym = [False, False, False]
        prim.update_property("symmetry", sym)

    imgui.spacing()
    imgui.text("Symmetry:")
    imgui.same_line()
    changed_x, sym[0] = imgui.checkbox("X", sym[0])
    imgui.same_line()
    changed_y, sym[1] = imgui.checkbox("Y", sym[1])
    imgui.same_line()
    changed_z, sym[2] = imgui.checkbox("Z", sym[2])
    imgui.spacing()

    if changed_x or changed_y or changed_z:
        prim.update_property("symmetry", sym)
        success, new_uniforms = recompile_shader(scene_builder)
        if success:
            st.uniform_locs = new_uniforms

    if imgui.button("Close", -1):
        st.show_property_change_window = False
        st.property_change_node_id = None

    imgui.end()


def render_reparent_window(width, height, scene_builder):
    """Render the reparent node window."""
    if not st.show_reparent_window or not st.reparent_node_id:
        return

    imgui.set_next_window_size(400, 500)
    st.show_reparent_window, _ = imgui.begin("Reparent Node", True)

    if not st.show_reparent_window:
        imgui.end()
        return

    reparent_node = scene_builder.get_node(st.reparent_node_id)
    if not reparent_node:
        imgui.end()
        return

    imgui.text(f"Reparenting: {reparent_node.item_data.ui_name}")
    imgui.separator()
    imgui.text("Select new parent operation:")

    all_descendants = scene_builder.get_all_children_recursive(st.reparent_node_id)
    all_descendants.append(st.reparent_node_id)

    parent_selected = False
    for root_id in scene_builder.root_children:
        parent_selected |= _render_reparent_node_list(
            root_id, st.reparent_node_id, all_descendants, scene_builder, "  "
        )

    if parent_selected and st.reparent_target_parent:
        _render_reparent_operand_selection(st.reparent_target_parent, scene_builder)

    imgui.spacing()
    imgui.separator()

    if imgui.button("Cancel", 100, 30):
        st.show_reparent_window = False
        st.reparent_node_id = None
        st.reparent_target_parent = None
        st.reparent_child_to_replace = None

    imgui.same_line(150)

    can_reparent = _can_reparent_node(st.reparent_target_parent, scene_builder)
    if imgui.button("Reparent", 100, 30):
        if can_reparent:
            if scene_builder.reparent_node(
                st.reparent_node_id,
                st.reparent_target_parent,
                st.reparent_child_to_replace,
            ):
                success, new_uniforms = recompile_shader(scene_builder)
                if success:
                    st.uniform_locs = new_uniforms

            st.show_reparent_window = False
            st.reparent_node_id = None
            st.reparent_target_parent = None
            st.reparent_child_to_replace = None

    imgui.end()


def _render_reparent_node_list(
    node_id, exclude_node_id, exclude_descendants, scene_builder, indent=""
):
    """Recursively render selectable nodes for reparent window."""
    if node_id in exclude_descendants or node_id == exclude_node_id:
        return False

    node = scene_builder.get_node(node_id)
    if not node or node.node_type != "operation":
        return False

    label = f"{indent}{node.item_data.ui_name} ({node_id})"
    clicked, _ = imgui.selectable(label, False)

    if clicked:
        st.reparent_target_parent = node_id
        return True

    result = imgui.is_item_clicked()

    # Recursively render children
    for child_id in node.children:
        child_node = scene_builder.get_node(child_id)
        if child_node and child_node.node_type == "operation":
            result |= _render_reparent_node_list(
                child_id,
                exclude_node_id,
                exclude_descendants,
                scene_builder,
                indent + "  ",
            )

    return result


def _render_reparent_operand_selection(parent_id, scene_builder):
    """Render operand selection if parent is at capacity."""
    parent_node = scene_builder.get_node(parent_id)
    if not parent_node or parent_node.node_type != "operation":
        return

    required_operands = scene_builder._get_operand_count(
        parent_node.item_data.operation_type
    )
    current_operands = len(parent_node.children)

    if current_operands >= required_operands:
        imgui.separator()
        imgui.text(f"Parent is full ({current_operands}/{required_operands} operands)")
        imgui.text("Select child to replace:")

        for i, child_id in enumerate(parent_node.children):
            child_node = scene_builder.get_node(child_id)
            if child_node:
                if imgui.selectable(
                    f"{child_node.item_data.ui_name} ({child_id})",
                    st.reparent_child_to_replace == child_id,
                )[0]:
                    st.reparent_child_to_replace = child_id


def _can_reparent_node(target_parent_id, scene_builder):
    """Check if reparenting to target parent is valid."""
    if target_parent_id is None:
        return False

    parent_node = scene_builder.get_node(target_parent_id)
    if not parent_node or parent_node.node_type != "operation":
        return False

    required_operands = scene_builder._get_operand_count(
        parent_node.item_data.operation_type
    )
    current_operands = len(parent_node.children)

    if current_operands >= required_operands and st.reparent_child_to_replace is None:
        return False

    return True


def render_fps_overlay(width, panel_width):
    """Render FPS/sample counter overlay."""
    fps_x = width - panel_width - cn["FPS_WINDOW_WIDTH"] - cn["FPS_WINDOW_OFFSET"]
    imgui.set_next_window_position(fps_x, cn["FPS_WINDOW_OFFSET"])
    imgui.set_next_window_size(cn["FPS_WINDOW_WIDTH"], cn["FPS_WINDOW_HEIGHT"])

    imgui.begin(
        "FPS",
        False,
        imgui.WINDOW_NO_TITLE_BAR
        | imgui.WINDOW_NO_RESIZE
        | imgui.WINDOW_NO_MOVE
        | imgui.WINDOW_ALWAYS_AUTO_RESIZE
        | imgui.WINDOW_NO_SCROLLBAR,
    )

    if st.shader_choice == 0:
        imgui.text_colored("FPS: " + str(st.fps_value), 0.0, 1.0, 0.0, 1.0)
    elif st.shader_choice == 1:
        imgui.text_colored("Sample: " + str(st.frame_count), 1.0, 1.0, 0.0, 1.0)

    imgui.end()


def render_orientation_overlay(width, panel_width):
    """Render camera orientation guide overlay."""
    fps_x = width - panel_width - cn["FPS_WINDOW_WIDTH"] - cn["FPS_WINDOW_OFFSET"]
    ori_x = fps_x + 70

    imgui.set_next_window_position(ori_x, cn["ORI_WINDOW_OFFSET"])
    imgui.set_next_window_size(cn["ORI_WINDOW_WIDTH"], cn["ORI_WINDOW_HEIGHT"])

    imgui.begin(
        "ORI",
        False,
        imgui.WINDOW_NO_TITLE_BAR
        | imgui.WINDOW_NO_RESIZE
        | imgui.WINDOW_NO_MOVE
        | imgui.WINDOW_ALWAYS_AUTO_RESIZE
        | imgui.WINDOW_NO_SCROLLBAR,
    )

    imgui.same_line(17, 0)
    imgui.text_colored("VIEW", 0.8, 0.8, 1.0)
    imgui.spacing()

    # X axis
    if imgui.small_button("X##Ori"):
        st.target_yaw = 0.0
        st.target_pitch = 0.0
    imgui.same_line()
    if imgui.small_button("-X##Ori"):
        st.target_yaw = 3.14
        st.target_pitch = 0.0

    imgui.spacing()

    # Y axis
    if imgui.small_button("Y##Ori"):
        st.target_pitch = 1.57
    imgui.same_line()
    if imgui.small_button("-Y##Ori"):
        st.target_pitch = -1.57

    imgui.spacing()

    # Z axis
    if imgui.small_button("Z##Ori"):
        st.target_yaw = 1.57
        st.target_pitch = 0.0
    imgui.same_line()
    if imgui.small_button("-Z##Ori"):
        st.target_yaw = -1.57
        st.target_pitch = 0.0

    imgui.end()


def render_exit_confirmation_window(width, height):
    """Render the exit confirmation dialog."""
    if not st.show_exit_window:
        return

    imgui.set_next_window_position(width // 2 - 150, height // 2 - 65)
    imgui.set_next_window_size(300, 130)
    is_open, st.show_exit_window = imgui.begin(
        "Confirm Exit", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_exit_window = False
        imgui.end()
        return

    imgui.spacing()
    imgui.text(f"Are you sure you want to exit?\nUnsaved data may be lost.")
    imgui.spacing()
    imgui.separator()
    imgui.spacing()

    if imgui.button("Cancel", 130, 30):
        st.show_exit_window = False

    imgui.same_line(0, 15)

    if imgui.button("YES", 130, 30):
        config = {"Theme": st.theme}
        save_user_config("UserData/User.data", config)
        glfw.set_window_should_close(st.window, True)

    imgui.end()


def render_restart_confirmation_window(width, height):
    """Render the restart confirmation dialog."""
    if not st.show_restart_window:
        return

    imgui.set_next_window_position(width // 2 - 150, height // 2 - 65)
    imgui.set_next_window_size(300, 130)
    is_open, st.show_restart_window = imgui.begin(
        "Confirm Restart", True, imgui.WINDOW_NO_COLLAPSE
    )

    if not is_open:
        st.show_restart_window = False
        imgui.end()
        return

    imgui.spacing()
    imgui.text(
        f"Are you sure you want to restart the app?\nThis may result in loss of unsaved data."
    )
    imgui.spacing()
    imgui.separator()
    imgui.spacing()

    if imgui.button("Cancel", 130, 30):
        st.show_restart_window = False

    imgui.same_line(0, 15)

    if imgui.button("YES", 130, 30):
        config = {"Theme": st.theme}
        save_user_config("UserData/User.data", config)

        restart_app()  # was: import sys, subprocess; Popen([sys.executable] + sys.argv); exit()

    imgui.end()


def render_about_window(width, height):
    """Render the about/information window."""
    if not st.show_about_window:
        return

    imgui.set_next_window_position(width // 2 - 250, height // 2 - 200)
    imgui.set_next_window_size(500, 400)
    is_open, st.show_about_window = imgui.begin("About", True, imgui.WINDOW_NO_COLLAPSE)

    if not is_open:
        st.show_about_window = False
        imgui.end()
        return

    about_text = """
MIT License

Copyright (c) 2025-present EmberNoGlow

------------------

This is a project in which I created rendering and full interaction with sdf primitives. Using Python, GLSL, Imgui, glfw, pyopengl.

------------------

Thank you for using this project! If you liked the project, give it a star on github.

You can also support the project by reporting an error, or by suggesting an improvement by opening a Pull Request (PR).
    """

    imgui.begin_child("LicenseText", width=490, height=300, border=True)
    imgui.text_wrapped(about_text)
    imgui.end_child()

    imgui.spacing()

    # GitHub link
    imgui.push_style_color(imgui.COLOR_HEADER, 0, 0, 0, 0)
    imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, 0.6, 0.4, 0.1, 0.5)
    imgui.push_style_color(imgui.COLOR_HEADER_ACTIVE, 0, 0, 0, 0)
    imgui.push_style_color(imgui.COLOR_TEXT, 0.2, 0.5, 1.0)

    if imgui.selectable("Visit project page in Github (Double click)", False):
        if imgui.is_item_hovered() and imgui.is_mouse_double_clicked(0):
            webbrowser.open("https://github.com/EmberNoGlow/SDF-Model-Editor-Demo")

    imgui.pop_style_color()
    imgui.pop_style_color(3)

    imgui.spacing()
    if imgui.button("Close", -1):
        st.show_about_window = False

    imgui.end()


# ---- bridge
scene_builder = _scene()
st.scene_builder = scene_builder
st.window = "SDF Model Editor"
st.sprites_array = SPRITES
st.theme = ui_themes.default_theme                                  # src/app/init.py
st.default_uconfig = {"Theme": copy.deepcopy(ui_themes.default_theme), "UIScale": 1.0}

WINDOWS = {     # STATE["window"] -> the flag that shows it
    "add": "show_add_change_window", "settings": "show_settings_window",
    "editor_settings": "show_editor_settings_window", "export_volume": "show_export_vol_window",
    "export_obj": "show_export_obj_window", "properties": "show_property_change_window",
    "reparent": "show_reparent_window", "exit": "show_exit_window", "restart": "show_restart_window",
    "about": "show_about_window",
}


def _number(value, fallback, lo, hi):
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = fallback
    return min(max(value, lo), hi)


class face:
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def draw():
    scene_builder.shown = int(_number(STATE["nodes"], 0, 0, len(scene_builder.order)))
    selected = str(STATE["selected"])
    st.selected_item_id = selected if selected in scene_builder.id_to_node else None
    st.renaming_item_id = st.selected_item_id if STATE["renaming"] else None
    st.rename_text = str(STATE["rename_text"])
    st.shader_choice = int(_number(STATE["shader_choice"], 0, 0, 1))
    st.fps_value = int(_number(STATE["fps"], 0, 0, 9999))
    st.frame_count = int(_number(STATE["samples"], 0, 0, 1e9))
    for flag in WINDOWS.values():
        setattr(st, flag, False)
    window = WINDOWS.get(STATE["window"])
    if window:
        setattr(st, window, True)
    st.pending_change_node_id = None
    st.property_change_node_id = st.selected_item_id
    if st.reparent_node_id != st.selected_item_id:
        st.reparent_target_parent = st.reparent_child_to_replace = None
    st.reparent_node_id = st.selected_item_id
    st.current_settings_tab = STATE["settings_tab"] if STATE["settings_tab"] in ("Themes", "User", "Shortcuts") \
        else "Themes"
    st.save_load_message = str(STATE["status"]) or None
    st.save_load_message_time = CLOCK - 1.0
    st.shader_compile_error = str(STATE["shader_error"]) or None
    st.resolution_scale = _number(STATE["resolution_scale"], 1.0, 0.25, 2.0)
    st.grid_size = int(_number(STATE["grid_size"], 16, 1, 1024))

    with face("ui"):
        ui_themes.setup_theme()
        width, height, menu_bar_height, panel_width, rendering_width, rendering_height = (
            handle_window_resize(st.window))
        if IMAGE.get("viewport"):       # what the raymarcher drew between the panels
            imgui.get_window_draw_list().add_image(IMAGE["viewport"], (panel_width, menu_bar_height),
                                                   (width - panel_width, height))
        imgui.set_window_position_labeled("Reparent Node", width // 2 - 200, height // 2 - 250, imgui.ALWAYS)

        # UI Rendering: as main() runs it
        render_menu_bar(st.window, scene_builder)
        render_settings_window(
            width, height, scene_builder, rendering_width, rendering_height
        )
        render_editor_settings_window(width, height)
        render_export_windows(st.window, scene_builder)
        render_status_message_window(width)
        render_error_window()
        render_scene_tree_panel(
            width, height, menu_bar_height, panel_width, scene_builder
        )
        render_inspector_panel(
            width, height, menu_bar_height, panel_width, scene_builder
        )
        render_add_change_window(width, height, scene_builder)
        render_property_change_window(width, height, scene_builder)
        render_reparent_window(width, height, scene_builder)
        render_fps_overlay(width, panel_width)
        render_orientation_overlay(width, panel_width)
        render_exit_confirmation_window(width, height)
        render_restart_confirmation_window(width, height)
        render_about_window(width, height)

    STATE["nodes"] = len(scene_builder.root_children)
    STATE["selected"] = st.selected_item_id or ""
    STATE["renaming"] = st.renaming_item_id is not None
    STATE["rename_text"] = st.rename_text
    STATE["shader_choice"] = st.shader_choice
    STATE["window"] = next((name for name, flag in WINDOWS.items() if getattr(st, flag)), "")
    STATE["settings_tab"] = st.current_settings_tab
    STATE["status"] = st.save_load_message or ""
    STATE["shader_error"] = st.shader_compile_error or ""
    STATE["resolution_scale"] = st.resolution_scale
    STATE["grid_size"] = st.grid_size
