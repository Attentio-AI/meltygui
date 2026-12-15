"""aitviewer: a viewer for sequences of 3D data (SMPL bodies, meshes, point clouds, Gaussian splats).

Ported from https://github.com/eth-ait/aitviewer at db1a4fc, aitviewer/viewer.py, aitviewer/scene/node.py,
scene/scene.py, scene/camera.py, scene/light.py, renderables/meshes.py, renderables/smpl.py,
renderables/point_clouds.py, renderables/gaussian_splats.py, renderables/plane.py, renderables/rigid_bodies.py,
renderables/spheres.py, renderables/coordinate_system.py, renderables/lines.py, renderables/skeletons.py and
utils/decorators.py.
Copyright (C) 2022-2026 ETH Zurich, Manuel Kaufmann, Velko Vechev, Dario Mylonopoulos. MIT licence: the text is in
the LICENSE beside this file.
"""
from abc import ABC, abstractmethod
from array import array
from collections import namedtuple
from functools import lru_cache
from typing import Dict, List, Tuple, Union

import numpy as np

import meltygui_imgui as imgui

TITLE = "aitviewer"
SIZE = (1600, 900)          # window_width x window_height of aitvconfig.yaml
STATE = {
    "objects": ["Walking", "Stanford Bunny", "LiDAR Sweep", "Garden"],   # the sequences loaded into the scene
    "selected": "Walking",          # the node shown in the property panel of the Editor
    "mode": "edit",                 # the selected node's tool mode: view, or edit for an SMPL sequence
    "edit_joint": 16,               # the joint picked in edit mode, -1 for the joint tree
    "viewport_mode": "single",      # single, split_v, split_h or split_vh: one camera row per viewport
    "frame": 42,                    # the scene's current frame
    "playback_fps": 60.0,
    "run_animations": False,
    "viewer_mode": "view",          # view or inspect: inspect opens the Inspect window
    "show_shortcuts": True,         # Help > Keyboard shortcuts
    "dialog": "none",               # none, export_video, screenshot, export_usd, exit or go_to_frame
    "render_gui": True,             # View > Render GUI
    "light_mode": "default",        # View > Light modes: default, dark or diffuse
    "fps": 58.4,                    # the frame rate the Playback window plots
}

FONTS = {"custom": ("mono", 13)}    # Custom.ttf: ProggyVector with aitviewer's icons at U+0080 to U+009F
FONT = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data.


class _Config:
    """aitviewer.configuration.CONFIG with the defaults of aitvconfig.yaml."""

    window_width = 1600
    window_height = 900
    fullscreen = False
    resizable = True
    vsync = True
    export_dir = "../export"
    playback_fps = 60
    scene_fps = 60
    run_animations = False
    dark_mode = False
    shadows_enabled = True
    auto_set_floor = True
    auto_set_camera_target = True
    backface_culling = True
    background_color = [1.0, 1.0, 1.0, 1.0]
    window_type = "pyqt6"
    font_size = 13
    z_up = False
    znear = 0.01
    zfar = 1000.0
    device = "cuda:0"
    f_precision = 32
    server_enabled = False
    server_port = 8417

    def __init__(self):
        self._gui_counter = 0

    def next_gui_id(self):
        self._gui_counter += 1
        return self._gui_counter


C = _Config()


class Material(object):
    """Per object material properties."""

    def __init__(self, diffuse=0.5, ambient=0.5, specular=0.5, color=(0.5, 0.5, 0.5, 1.0)):
        self.diffuse = diffuse
        self.ambient = ambient
        self.specular = specular
        self.color = color


def normalize(x):
    return x / np.linalg.norm(x)


def look_at(position, target, up):
    forward = normalize(position - target)
    right = normalize(np.cross(up, forward))
    camera_up = np.cross(forward, right)
    rot = np.eye(4)
    rot[0, :3] = right
    rot[1, :3] = camera_up
    rot[2, :3] = forward
    trans = np.eye(4)
    trans[:3, 3] = -position
    return rot @ trans


def orthographic_projection(scale_x, scale_y, znear, zfar):
    P = np.zeros((4, 4))
    P[0][0] = 1.0 / scale_x
    P[1][1] = 1.0 / scale_y
    P[2][2] = 2.0 / (znear - zfar)
    P[2][3] = (zfar + znear) / (znear - zfar)
    P[3][3] = 1.0
    return P


def perspective_projection(fov, aspect_ratio, znear, zfar):
    t = np.tan(fov / 2.0)
    P = np.zeros((4, 4))
    P[0][0] = 1.0 / (aspect_ratio * t)
    P[1][1] = 1.0 / t
    P[3][2] = -1.0
    P[2][2] = (zfar + znear) / (znear - zfar)
    P[2][3] = (2 * zfar * znear) / (znear - zfar)
    return P


def spherical_coordinates_from_direction(v, degrees=False):
    theta = np.arcsin(v[1])
    phi = np.remainder(np.arctan2(v[2], v[0]), np.pi * 2.0)
    return (np.degrees(theta), np.degrees(phi)) if degrees else (theta, phi)


def direction_from_spherical_coordinates(theta, phi, degrees=False):
    if degrees:
        theta, phi = np.radians(theta), np.radians(phi)
    return np.array([np.cos(theta) * np.cos(phi), np.sin(theta), np.cos(theta) * np.sin(phi)])


def compute_union_of_bounds(nodes):
    if len(nodes) == 0:
        return np.zeros((3, 2))
    bounds = np.array([[np.inf, -np.inf], [np.inf, -np.inf], [np.inf, -np.inf]])
    for n in nodes:
        child = n.bounds
        bounds[:, 0] = np.minimum(bounds[:, 0], child[:, 0])
        bounds[:, 1] = np.maximum(bounds[:, 1], child[:, 1])
    return bounds


def compute_union_of_current_bounds(nodes):
    if len(nodes) == 0:
        return np.zeros((3, 2))
    bounds = np.array([[np.inf, -np.inf], [np.inf, -np.inf], [np.inf, -np.inf]])
    for n in nodes:
        child = n.current_bounds
        bounds[:, 0] = np.minimum(bounds[:, 0], child[:, 0])
        bounds[:, 1] = np.maximum(bounds[:, 1], child[:, 1])
    return bounds


def _rx(a):
    return np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])


def _ry(a):
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def _rz(a):
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])


def euler2rot_numpy(euler_angles, degrees=False):
    e = np.radians(euler_angles) if degrees else np.asarray(euler_angles, dtype=np.float64)
    flat = e.reshape(-1, 3)
    out = np.stack([_rz(z) @ _ry(y) @ _rx(x) for x, y, z in flat])
    return out.reshape(e.shape[:-1] + (3, 3))


def rot2euler_numpy(rotation_matrices, degrees=False):
    r = np.asarray(rotation_matrices, dtype=np.float64)
    x = np.arctan2(r[..., 2, 1], r[..., 2, 2])
    y = np.arcsin(np.clip(-r[..., 2, 0], -1.0, 1.0))
    z = np.arctan2(r[..., 1, 0], r[..., 0, 0])
    e = np.stack([x, y, z], -1)
    return np.degrees(e) if degrees else e


def _aa2rot(aa):
    angle = np.linalg.norm(aa)
    if angle < 1e-8:
        return np.eye(3)
    k = aa / angle
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * K @ K


def aa2euler_numpy(rotation_vectors, degrees=False):
    return rot2euler_numpy(_aa2rot(np.asarray(rotation_vectors, dtype=np.float64)), degrees)


def euler2aa_numpy(euler_angles, degrees=False):
    r = euler2rot_numpy(euler_angles, degrees)
    angle = np.arccos(np.clip((np.trace(r) - 1) / 2, -1.0, 1.0))
    if angle < 1e-8:
        return np.zeros(3)
    axis = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]) / (2 * np.sin(angle))
    return axis * angle


class _Tensor(np.ndarray):
    """The torch tensors an SMPL sequence keeps, on numpy."""

    def cpu(self):
        return self

    def numpy(self):
        return np.asarray(self)

    def clone(self):
        return self.copy()


class torch:
    float32 = np.float32

    @staticmethod
    def cat(tensors, dim=-1):
        return np.concatenate(tensors, axis=dim).view(_Tensor)

    @staticmethod
    def from_numpy(a):
        return np.asarray(a).view(_Tensor)

    @staticmethod
    def zeros(shape):
        return np.zeros(shape, np.float32).view(_Tensor)


def to_torch(x, dtype=None, device=None):
    return None if x is None else np.asarray(x, np.float32).view(_Tensor)


def c2c(x):
    return np.asarray(x)


def local_to_global(poses, parents, output_format="rotmat"):
    """Forward kinematics of the joint rotations; the stand-in chains each joint's rotation onto its parent's."""
    n = poses.shape[-1] // 3
    out = np.zeros(poses.shape[:-1] + (n, 3, 3))
    for f in range(poses.shape[0]):
        for j in range(n):
            local = _aa2rot(np.asarray(poses[f, j * 3:(j + 1) * 3], dtype=np.float64))
            p = int(parents[j]) if j < len(parents) else -1
            out[f, j] = local if p < 0 else out[f, p] @ local
    return out


# The first joint names of smplx.joint_names.
JOINT_NAMES = [
    "pelvis", "left_hip", "right_hip", "spine1", "left_knee", "right_knee", "spine2", "left_ankle", "right_ankle",
    "spine3", "left_foot", "right_foot", "neck", "left_collar", "right_collar", "head", "left_shoulder",
    "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist", "jaw", "left_eye_smplhf",
    "right_eye_smplhf", "left_index1", "left_index2", "left_index3",
]
SMPLH_JOINT_NAMES = JOINT_NAMES[:22] + ["left_index1", "left_index2", "left_index3", "left_middle1"]


class SMPLLayer:
    """The SMPL body model: a neutral body of 6890 vertices and 24 joints, its kinematic tree and a T-pose."""

    PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19, 20, 21]
    T_POSE = [
        (0.0, 0.0, 0.0), (0.06, -0.09, 0.0), (-0.06, -0.09, 0.0), (0.0, 0.11, -0.03), (0.1, -0.47, 0.0),
        (-0.1, -0.47, 0.0), (0.0, 0.25, -0.02), (0.09, -0.87, -0.04), (-0.09, -0.87, -0.04), (0.0, 0.3, 0.0),
        (0.11, -0.93, 0.08), (-0.11, -0.93, 0.08), (0.0, 0.51, -0.02), (0.08, 0.42, -0.01), (-0.08, 0.42, -0.01),
        (0.0, 0.6, 0.03), (0.18, 0.44, -0.02), (-0.18, 0.44, -0.02), (0.44, 0.42, -0.04), (-0.44, 0.42, -0.04),
        (0.69, 0.43, -0.04), (-0.69, 0.43, -0.04), (0.78, 0.42, -0.05), (-0.78, 0.42, -0.05),
    ]

    def __init__(self, model_type="smpl", gender="neutral"):
        self.model_type = model_type
        self.gender = gender
        self.num_betas = 10

    def skeletons(self):
        tree = np.stack([np.array(self.PARENTS), np.arange(24)])
        return {"all": torch.from_numpy(tree), "body": torch.from_numpy(tree)}

    def fk(self, poses_body, poses_root, trans):
        """Joints follow the T-pose and the root translation; the surface is a fixed vertex cloud around them."""
        n = poses_body.shape[0]
        joints = np.repeat(np.array(self.T_POSE, np.float32)[np.newaxis], n, axis=0) + np.asarray(trans)[:, None]
        t = np.linspace(0.0, 1.0, 6890, dtype=np.float32)
        ring = np.stack([0.15 * np.cos(t * 97.0), 1.7 * t - 0.95, 0.12 * np.sin(t * 97.0)], -1)
        vertices = ring[np.newaxis] + np.asarray(trans)[:, None]
        faces = np.stack([np.arange(13776) % 6888, np.arange(13776) % 6888 + 1, np.arange(13776) % 6888 + 2], -1)
        skeleton = np.stack([np.array(self.PARENTS), np.arange(24)], -1)
        return vertices, joints, faces, skeleton


def _create_sphere(radius=1.0, rings=16, sectors=32):
    v = np.array([[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]], np.float32) * radius
    f = np.array([[0, 2, 4], [0, 4, 3], [0, 3, 5], [0, 5, 2], [1, 4, 2], [1, 3, 4], [1, 5, 3], [1, 2, 5]], np.int32)
    return v, f


class trimesh:
    class Trimesh:
        def __init__(self, vertices=None, faces=None, process=False):
            self.vertices, self.faces = vertices, faces

        def export(self, path):
            return path


class os:
    """Paths of the exports, as strings: nothing is written."""

    class path:
        @staticmethod
        def join(*parts):
            return "/".join(parts)

    @staticmethod
    def makedirs(path, exist_ok=False):
        return path


class _Keys:
    ESCAPE, SPACE, PERIOD, COMMA = "ESCAPE", "SPACE", "PERIOD", "COMMA"
    B, C, D, E, F, G, I, K, L, O, P, S, T, V, X, Z = "BCDEFGIKLOPSTVXZ"


class _Window:
    """The Qt window moderngl_window opens: its title, size and keys."""

    keys = _Keys

    def __init__(self, title="aitviewer", size=(1600, 900), **kwargs):
        self.title = title
        self.width, self.height = size
        self.buffer_size = size
        self.buffer_height = size[1]
        self.pixel_ratio = 1.0
        self.ctx = None
        self.exit_key = None
        self.is_closing = False

    def print_context_info(self):
        pass

    def close(self):
        self.is_closing = True


def get_local_window_cls(window_type):
    return _Window


def activate_context(window=None):
    pass


class PerfTimer:
    time = 12.5


class _ImGuiIO:
    want_capture_mouse = False


class ImGuiRenderer:
    """The moderngl renderer of the ImGui draw data."""

    def __init__(self, wnd, window_type):
        self.io = _ImGuiIO()


class moderngl_window:
    class WindowConfig:
        """The window, and what the renderer and exporters did with it: here they only note the request."""

        def __init__(self, ctx=None, wnd=None, timer=None):
            self.ctx = ctx
            self.wnd = wnd
            self.timer = timer
            self.requests = []

        def select_object(self, x, y):
            return False

        def take_screenshot(self, file_name=None, transparent_background=False):
            self.requests.append(("screenshot", file_name))

        def export_video(self, output_path, **kwargs):
            self.requests.append(("video", output_path))

        def export_usd(self, path, export_as_directory=False, verbose=False, ascii=False):
            self.requests.append(("usd", path))


class Viewport:
    def __init__(self, extents, camera):
        self.extents = extents
        self._camera = camera
        self._using_temp_camera = not isinstance(camera, ViewerCamera)

    @property
    def camera(self):
        return self._camera

    @camera.setter
    def camera(self, camera):
        self._camera = camera
        self._using_temp_camera = not isinstance(camera, ViewerCamera)

    @property
    def using_temp_camera(self):
        return self._using_temp_camera

    def reset_camera(self):
        self._using_temp_camera = False


def _walk_poses(n_frames):
    """A walking cycle in SMPL's 23 body joints: hips, knees and shoulders swing, one stride per 40 frames."""
    t = np.arange(n_frames)[:, None] * (2 * np.pi / 40.0)
    poses = np.zeros((n_frames, 69), np.float32)
    swing = np.sin(t)[:, 0]
    poses[:, 0] = 0.45 * swing          # left hip, x
    poses[:, 3] = -0.45 * swing         # right hip, x
    poses[:, 9] = 0.6 * np.maximum(0.0, -swing)   # left knee
    poses[:, 12] = 0.6 * np.maximum(0.0, swing)   # right knee
    poses[:, 45] = -0.25 * swing        # left shoulder, x
    poses[:, 48] = 0.25 * swing         # right shoulder, x
    poses[:, 47] = -1.2                 # left shoulder down
    poses[:, 50] = 1.2                  # right shoulder down
    return poses


def _walk_trans(n_frames):
    t = np.arange(n_frames, dtype=np.float32)
    return np.stack([np.zeros_like(t), 0.02 * np.abs(np.sin(t * np.pi / 20.0)), 0.012 * t], -1)


def _bunny():
    """A closed surface of the size of the Stanford bunny (35947 vertices, 69451 faces), as a sampled sphere."""
    u = np.linspace(0, np.pi, 120)
    v = np.linspace(0, 2 * np.pi, 300)
    uu, vv = np.meshgrid(u, v)
    verts = np.stack([0.08 * np.sin(uu) * np.cos(vv), 0.07 * np.cos(uu) + 0.1, 0.06 * np.sin(uu) * np.sin(vv)], -1)
    verts = verts.reshape(-1, 3)[:35947]
    idx = np.arange(69451) % 35900
    return verts, np.stack([idx, idx + 1, idx + 2], -1)


def _lidar(n_frames):
    """Sweeps of a 16 beam LiDAR, 2048 returns each."""
    a = np.linspace(0, 2 * np.pi, 128)
    beams = np.linspace(-0.26, 0.26, 16)
    aa, bb = np.meshgrid(a, beams)
    r = 6.0 + np.cos(3 * aa)
    frame = np.stack([r * np.cos(aa), r * np.tan(bb) + 1.2, r * np.sin(aa)], -1).reshape(-1, 3)
    return np.stack([frame + np.array([0.0, 0.0, 0.05 * f]) for f in range(n_frames)]).astype(np.float32)


def _splats(n):
    """A scene of n Gaussians on a hemisphere, with SH degree 3 colours."""
    k = np.arange(n)
    phi = k * 2.399963
    z = 1 - k / max(1, n - 1)
    r = np.sqrt(np.maximum(0.0, 1 - z * z))
    positions = np.stack([2.5 * r * np.cos(phi), 2.5 * z, 2.5 * r * np.sin(phi)], -1).astype(np.float32)
    shs = np.zeros((n, 48), np.float32)
    opacities = np.full((n,), 0.8, np.float32)
    scales = np.full((n, 3), 0.01, np.float32)
    rotations = np.tile(np.array([1.0, 0.0, 0.0, 0.0], np.float32), (n, 1))
    return positions, shs, opacities, scales, rotations


# ---- original
# The application's interface code, as published.

class hooked:
    def __init__(self, fn):
        self.fn = fn

    def __set_name__(self, owner, name):
        func = self.fn

        def _decorator(self, *args, **kwargs):
            super_obj = super(owner, self)
            super_fn = getattr(super_obj, func.__name__)
            super_fn(*args, **kwargs)
            return func(self, *args, **kwargs)

        setattr(owner, name, _decorator)

    def __call__(self):
        assert (
            False
        ), "@hooked decorator object should never be called directly. This can happen if you apply this decorator to a function that is not a method."



class Node(object):
    """Interface for nodes."""

    def __init__(
        self,
        name=None,
        icon=None,
        position=None,
        rotation=None,
        scale=1.0,
        color=(0.5, 0.5, 0.5, 1.0),
        material=None,
        is_selectable=True,
        gui_affine=True,
        gui_material=True,
        enabled_frames=None,
        n_frames=1,
    ):
        """
        :param name: Name of the node
        :param icon: Custom Node Icon using custom Icon font
        :param position: Starting position in the format (X,Y,Z) or np array of positions with shape (F, 3)
        :param rotation: Starting rotation in rotation matrix representation (3,3) or np array of rotations with shape (F, 3, 3)
        :param scale: Starting scale (scalar) or np array of scale values with shape (F)
        :param color: (R,G,B,A) 0-1 formatted color value.
        :param material: Object material properties. The color specified in the material will override node color
        :param is_selectable: If True the node is selectable when clicked on, otherwise the parent node will be selected.
        :param gui_affine: If True the node will have transform controls (position, rotation, scale) in the GUI.
        :param gui_material: If True the node will have material controls in the GUI.
        :param enabled_frames: Numpy array of boolean values, the object will be enabled only in frames where the value is True,
         the number of ones in the mask must match the number of frames of the object.
        :param n_frames: How many frames this renderable has.
        """
        # Transform & Animation
        position = np.zeros(3, dtype=np.float32) if position is None else np.array(position, dtype=np.float32)
        rotation = np.eye(3, dtype=np.float32) if rotation is None else np.array(rotation, dtype=np.float32)

        self._positions = position if len(position.shape) != 1 else position[np.newaxis]
        self._rotations = rotation if len(rotation.shape) != 2 else rotation[np.newaxis]
        self._scales = (scale if isinstance(scale, np.ndarray) else np.array([scale])).astype(np.float32)

        n_positions = self._positions.shape[0]
        n_rotations = self._rotations.shape[0]
        n_scales = self._scales.shape[0]

        if n_frames > 1:
            assert n_positions == 1 or n_frames == n_positions, (
                f"Number of position frames" f" ({n_positions}) must be 1 or match number of Node frames {n_frames}"
            )
            assert n_rotations == 1 or n_frames == n_rotations, (
                f"Number of rotations frames" f" ({n_rotations}) must be 1 or match number of Node frames {n_frames}"
            )
            assert n_scales == 1 or n_frames == n_scales, (
                f"Number of scales frames" f" ({n_scales}) must be 1 or match number of Node frames {n_frames}"
            )
        else:
            n_frames = max(n_positions, n_rotations, n_scales)
            assert (
                (n_positions == 1 or n_positions == n_frames)
                and (n_rotations == 1 or n_rotations == n_frames)
                and (n_scales == 1 or n_scales == n_frames)
            ), (
                f"Number of position"
                f"({n_positions}), rotation ({n_rotations}) and scale ({n_scales})"
                "frames must be 1 or match."
            )

        # Parent/children relationships
        self.nodes: List[Node] = []
        self.parent: Node = None

        # Frames
        self._n_frames = n_frames
        self._current_frame_id = 0
        self.model_matrix = self.get_local_transform()
        self.enabled_frames = enabled_frames

        # Material
        self.material = Material(color=color) if material is None else material

        # Renderable Attributes
        self.is_renderable = False
        self.backface_culling = True
        self.backface_fragmap = False
        self.draw_outline = False

        # Flags to enable rendering passes
        self.cast_shadow = False
        self.depth_prepass = False
        self.fragmap = False
        self.outline = False

        # Keep a reference to the OpenGL context passed into `make_renderable`.
        # Each subclass decides if she needs that.
        self.ctx = None

        # Programs for render passes. Subclasses are responsible for setting these.
        self.depth_only_program = None  # Required for depth_prepass and cast_shadow passes
        self.fragmap_program = None  # Required for fragmap pass
        self.outline_program = None  # Required for outline pass

        # GUI
        self.name = name if name is not None else type(self).__name__
        self.uid = C.next_gui_id()
        self.unique_name = self.name + "{}".format(self.uid)
        self.icon = icon if icon is not None else "\u0082"
        self._enabled = True
        self._expanded = False
        self.gui_controls = {
            "affine": {
                "fn": self.gui_affine,
                "icon": "\u009b",
                "is_visible": gui_affine,
            },
            "material": {
                "fn": self.gui_material,
                "icon": "\u0088",
                "is_visible": gui_material,
            },
            "animation": {
                "fn": self.gui_animation,
                "icon": "\u0098",
                "is_visible": (lambda: self._n_frames > 1)(),
            },
            "io": {
                "fn": self.gui_io,
                "icon": "\u009a",
                "is_visible": (lambda: self.gui_io.__func__ is not Node.gui_io)(),
            },
        }
        self.gui_modes = {"view": {"title": " View", "fn": self.gui_mode_view, "icon": "\u0099"}}
        self._selected_mode = "view"
        self._show_in_hierarchy = True
        self.is_selectable = is_selectable
        self.export_usd_enabled = True
        self.export_usd_expanded = True

    @property
    def enabled_frames(self):
        return self._enabled_frames

    @enabled_frames.setter
    def enabled_frames(self, value):
        # Check if we've set this before via recursion.
        if hasattr(self, "_enabled_frames") and self._enabled_frames is value:
            return

        self._enabled_frames = value

        if self._enabled_frames is not None:
            n_frames = self._n_frames
            assert np.count_nonzero(self._enabled_frames) == n_frames, (
                f"Number of non-zero elements in enabled_frames"
                f" ({np.count_nonzero(self._enabled_frames)}) must match number of frames in sequence ({n_frames})"
            )
            # Create an array that maps from the true frame id (counting also disabled frames) to the index of the
            # first existing frame in the sequence.
            self._enabled_frame_id = np.cumsum(self._enabled_frames) - 1

            # Stores the true frame id (counting also disabled frames) we use this to allow going
            # through both enabled and disabled frames from the GUI.
            self._internal_frame_id = 0

            # Now set it on all children. Depending on how this Node is initialized, this might
            # not be necessary, but for convenience and correctness we set it again.
            for n in self.nodes:
                n.enabled_frames = self._enabled_frames

    # Selected Mode
    @property
    def selected_mode(self):
        return self._selected_mode

    @selected_mode.setter
    def selected_mode(self, selected_mode):
        self._selected_mode = selected_mode

    # Transform
    @property
    def position(self):
        idx = self.current_frame_id if self._positions.shape[0] > 1 else 0
        return self._positions[idx]

    @position.setter
    def position(self, position):
        idx = self.current_frame_id if self._positions.shape[0] > 1 else 0
        self._positions[idx] = np.array(position, dtype=np.float32).copy()
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @property
    def positions(self):
        return self._positions

    @positions.setter
    def positions(self, positions):
        self._positions = positions
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @property
    def rotation(self):
        idx = self.current_frame_id if self._rotations.shape[0] > 1 else 0
        return self._rotations[idx]

    @rotation.setter
    def rotation(self, rotation):
        idx = self.current_frame_id if self._rotations.shape[0] > 1 else 0
        self._rotations[idx] = rotation
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @property
    def rotations(self):
        return self._rotations

    @rotations.setter
    def rotations(self, rotations):
        self._rotations = rotations
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @property
    def scale(self):
        idx = self.current_frame_id if self._scales.shape[0] > 1 else 0
        return self._scales[idx]

    @scale.setter
    def scale(self, scale):
        idx = self.current_frame_id if self._scales.shape[0] > 1 else 0
        self._scales[idx] = scale
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @property
    def scales(self):
        return self._scales

    @scales.setter
    def scales(self, scales):
        self._scales = scales
        self.update_transform(None if self.parent is None else self.parent.model_matrix)

    @staticmethod
    @lru_cache()
    def _compute_transform(pos, rot, scale):
        rotation = np.eye(4)
        rotation[:3, :3] = np.array(rot)

        trans = np.eye(4)
        trans[:3, 3] = np.array(pos)

        scale = np.diag([scale, scale, scale, 1])

        return (trans @ rotation @ scale).astype("f4")

    def get_local_transform(self):
        """Construct local transform as a 4x4 matrix from this node's position, orientation and scale."""
        return self._compute_transform(tuple(self.position), tuple(map(tuple, self.rotation)), self.scale)

    def update_transform(self, parent_transform=None):
        """Update the model matrix of this node and all of its descendants."""
        if parent_transform is None:
            self.model_matrix = self.get_local_transform()
        else:
            self.model_matrix = parent_transform.astype("f4") @ self.get_local_transform()

        for n in self.nodes:
            n.update_transform(self.model_matrix)

    @property
    def color(self):
        return self.material.color

    @color.setter
    def color(self, color):
        self.material.color = color

    @property
    def bounds(self):
        """The bounds in the format ((x_min, x_max), (y_min, y_max), (z_min, z_max))"""
        return np.array([[0, 0], [0, 0], [0, 0]])

    @property
    def current_bounds(self):
        return np.array([[0, 0], [0, 0], [0, 0]])

    @property
    def current_center(self):
        return self.current_bounds.mean(-1)

    @property
    def center(self):
        return self.bounds.mean(-1)

    def get_local_bounds(self, points):
        if len(points.shape) == 2 and points.shape[-1] == 3:
            points = points[np.newaxis]
        assert len(points.shape) == 3

        # Compute min and max coordinates of the bounding box ignoring NaNs.
        val = np.array(
            [
                [np.nanmin(points[:, :, 0]), np.nanmax(points[:, :, 0])],
                [np.nanmin(points[:, :, 1]), np.nanmax(points[:, :, 1])],
                [np.nanmin(points[:, :, 2]), np.nanmax(points[:, :, 2])],
            ]
        )

        # If any of the elements is NaN return an empty bounding box.
        if np.isnan(val).any():
            return np.array([[0, 0], [0, 0], [0, 0]])
        else:
            return val

    def get_bounds(self, points):
        val = self.get_local_bounds(points)

        # Transform bounding box with the model matrix.
        val = (self.model_matrix @ np.vstack((val, np.array([1.0, 1.0]))))[:3]

        # If any of the elements is NaN return an empty bounding box.
        if np.isnan(val).any():
            return np.array([[0, 0], [0, 0], [0, 0]])
        else:
            return val

    @property
    def n_frames(self):
        return self._n_frames

    @n_frames.setter
    def n_frames(self, n_frames):
        self._n_frames = n_frames

    def __len__(self):
        return self.n_frames

    @property
    def current_frame_id(self):
        return self._current_frame_id

    @current_frame_id.setter
    def current_frame_id(self, frame_id):
        # Check if the frame changed.
        last_frame_id = self._current_frame_id if self.enabled_frames is None else self._internal_frame_id

        updated = self.n_frames != 1 and frame_id != last_frame_id
        if updated:
            self.on_before_frame_update()
            if self.enabled_frames is None:
                if frame_id < 0:
                    self._current_frame_id = 0
                elif frame_id >= len(self):
                    self._current_frame_id = len(self) - 1
                else:
                    self._current_frame_id = frame_id
            else:
                # If an enabled_frames is present use it to get the current frame.
                if frame_id < 0:
                    self._internal_frame_id = 0
                elif frame_id >= self.enabled_frames.shape[0]:
                    self._internal_frame_id = self.enabled_frames.shape[0] - 1
                else:
                    self._internal_frame_id = frame_id
                self._current_frame_id = self._enabled_frame_id[self._internal_frame_id]

        # Update frame id of all children nodes.
        for n in self.nodes:
            n.current_frame_id = frame_id

        if updated:
            self.on_frame_update()
            if self.parent and (
                self._positions.shape[0] > 1 or self._rotations.shape[0] > 1 or self._scales.shape[0] > 1
            ):
                self.update_transform(self.parent.model_matrix)

    def next_frame(self):
        self.current_frame_id = self.current_frame_id + 1 if self.current_frame_id < len(self) - 1 else 0

    def previous_frame(self):
        self.current_frame_id = self.current_frame_id - 1 if self.current_frame_id > 0 else len(self) - 1

    def on_before_frame_update(self):
        """Called when the current frame is about to change, 'self.current_frame_id' still has the id of the
        previous frame."""
        pass

    def on_frame_update(self):
        """Called when the current frame is changed."""
        pass

    def add(self, *nodes, **kwargs):
        self._add_nodes(*nodes, **kwargs)

    def _add_node(self, n: "Node", show_in_hierarchy=True, expanded=False, enabled=True):
        """
        Add a single node
        :param show_in_hierarchy: Whether to show the node in the scene hierarchy.
        :param expanded: Whether the node is initially expanded in the GUI.
        """
        if n is None:
            return
        if self.enabled_frames is not None:
            # We set this here because it's possible that the initializer of self did not set it
            # if enabled_frames was not passed into it. This can happen if a Node does not pass
            # the enabled_frames array to a child that it creates in its initializer.
            n.enabled_frames = self.enabled_frames
        n._show_in_hierarchy = show_in_hierarchy
        n._expanded = expanded
        n._enabled = enabled
        self.nodes.append(n)
        n.parent = self
        n.update_transform(self.model_matrix)

    def _add_nodes(self, *nodes, **kwargs):
        """Add multiple nodes"""
        for n in nodes:
            self._add_node(n, **kwargs)

    def remove(self, *nodes):
        for n in nodes:
            n.release()
            try:
                self.nodes.remove(n)
            except:
                pass

    @property
    def show_in_hierarchy(self):
        return self._show_in_hierarchy

    @property
    def enabled(self):
        return self._enabled

    @enabled.setter
    def enabled(self, enabled):
        self._enabled = enabled

    @property
    def is_active(self):
        # This is required to distinguish whether the node should be shown/not shown
        # because the user has set it or because it's a missing frame.
        if self.enabled_frames is not None:
            return self.enabled and self.enabled_frames[self._internal_frame_id]
        else:
            return self.enabled

    @property
    def expanded(self):
        return self._expanded

    @expanded.setter
    def expanded(self, expanded):
        self._expanded = expanded

    def is_transparent(self):
        """
        Returns true if the object is transparent and should thus be sorted when rendering.
        Subclassess that use a different color should implement this method to be rendered correctly when transparent.
        """
        return self.material.color[3] < 1.0

    def gui(self, imgui):
        """
        Render GUI for custom node properties and controls. Implementation optional.
        Elements rendered here will show up in the scene hierarchy
        :param imgui: imgui context.
        See https://pyimgui.readthedocs.io/en/latest/reference/imgui.core.html for available elements to render
        """
        pass

    def gui_stats(self, imgui):
        """
        Render GUI for stats about the node, rendered at the bottom of the scene hierarchy.
        Should be implemented with @hooked decorator to print stats from parent classes.
        :param imgui: imgui context.
        See https://pyimgui.readthedocs.io/en/latest/reference/imgui.core.html for available elements to render
        """
        imgui.text(f"Frames: {self.n_frames}")

    def gui_modes(self, imgui):
        """Render GUI with toolbar (tools) for this particular node"""

    def gui_animation(self, imgui):
        """Render GUI for animation related settings"""

        if self.enabled_frames is None:
            if self.n_frames > 1:
                u, fid = imgui.slider_int(
                    "Frame##r_{}".format(self.unique_name),
                    self.current_frame_id,
                    min_value=0,
                    max_value=self.n_frames - 1,
                )
                if u:
                    self.current_frame_id = fid
        else:
            u, fid = imgui.slider_int(
                "Frame##r_{}".format(self.unique_name),
                self._internal_frame_id,
                min_value=0,
                max_value=self.enabled_frames.shape[0] - 1,
            )
            if u:
                self.current_frame_id = fid

    def gui_affine(self, imgui):
        """Render GUI for affine transformations"""
        # Position controls
        up, pos = imgui.drag_float3(
            "Position##pos{}".format(self.unique_name),
            *self.position,
            1e-2,
            format="%.2f",
        )
        if up:
            self.position = pos

        # Rotation controls
        euler_angles = rot2euler_numpy(self.rotation[np.newaxis], degrees=True)[0]
        ur, euler_angles = imgui.drag_float3(
            "Rotation##pos{}".format(self.unique_name),
            *euler_angles,
            1e-2,
            format="%.2f",
        )
        if ur:
            self.rotation = euler2rot_numpy(np.array(euler_angles)[np.newaxis], degrees=True)[0]

        # Scale controls
        us, scale = imgui.drag_float(
            "Scale##scale{}".format(self.unique_name),
            self.scale,
            1e-2,
            min_value=0.001,
            max_value=100.0,
            format="%.3f",
        )
        if us:
            self.scale = scale

    def gui_material(self, imgui):
        """Render GUI with material properties"""

        # Color Control
        uc, color = imgui.color_edit4("Color##color{}'".format(self.unique_name), *self.material.color)
        if uc:
            self.color = color

        # Diffuse
        ud, diffuse = imgui.slider_float(
            "Diffuse##diffuse{}".format(self.unique_name),
            self.material.diffuse,
            0.0,
            1.0,
            "%.2f",
        )
        if ud:
            self.material.diffuse = diffuse

        # Ambient
        ua, ambient = imgui.slider_float(
            "Ambient##ambient{}".format(self.unique_name),
            self.material.ambient,
            0.0,
            1.0,
            "%.2f",
        )
        if ua:
            self.material.ambient = ambient

    def gui_io(self, imgui):
        """Render GUI for import/export"""
        pass

    def gui_mode_view(self, imgui):
        """Render custom GUI for view mode"""
        pass

    def gui_context_menu(self, imgui, x: int, y: int):
        _, self.enabled = imgui.checkbox("Enabled", self.enabled)
        if any([n._show_in_hierarchy for n in self.nodes]):
            imgui.spacing()
            imgui.separator()
            imgui.spacing()
            for n in self.nodes:
                if not n._show_in_hierarchy:
                    continue
                if imgui.begin_menu(f"{n.name}##{n.uid}"):
                    n.gui_context_menu(imgui, x, y)
                    imgui.end_menu()


    def redraw(self, **kwargs):
        """Perform update and redraw operations. Push to the GPU when finished. Recursively redraw child nodes"""
        for n in self.nodes:
            n.redraw(**kwargs)

    def release(self):
        """
        Release all OpenGL resources used by this node and any of its children. Subclasses that instantiate OpenGL
        objects should implement this method with '@hooked' to avoid leaking resources.
        """
        for n in self.nodes:
            n.release()

    def on_selection(self, node, instance_id, tri_id):
        """
        Called when the node is selected

        :param node:  the node which was clicked (can be None if the selection wasn't a mouse event)
        :param instance_id: the id of the instance that was clicked, 0 if the object is not instanced
                            (can be None if the selection wasn't a mouse event)
        :param tri_id: the id of the triangle that was clicked from the 'node' mesh
                       (can be None if the selection wasn't a mouse event)
        """
        pass



class Spheres(Node):
    """Render some simple spheres."""

    def __init__(
        self,
        positions,
        radius=0.01,
        color=(0.0, 0.0, 1.0, 1.0),
        rings=16,
        sectors=32,
        icon="\u008d",
        cast_shadow=False,
        **kwargs,
    ):
        """
        Initializer.
        :param positions: A numpy array of shape (F, N, 3) or (N, 3) containing N sphere positions for F time steps.
        :param radius: Radius of the spheres.
        :param color: Color of the spheres.
        :param rings: Longitudinal resolution.
        :param sectors: Latitudinal resolution.
        """
        if len(positions.shape) == 2:
            positions = positions[np.newaxis]
        assert len(positions.shape) == 3

        # Define a default material in case there is None.
        if isinstance(color, tuple) or len(color.shape) == 1:
            kwargs["material"] = kwargs.get("material", Material(color=color, ambient=0.2))
            self.sphere_colors = kwargs["material"].color
        else:
            assert color.shape[1] == 4 and positions.shape[1] == color.shape[0]
            self.sphere_colors = color

        if "n_frames" not in kwargs:
            kwargs["n_frames"] = positions.shape[0]
        super().__init__(icon=icon, **kwargs)

        self._sphere_positions = positions
        self.radius = radius

        self.vertices, self.faces = _create_sphere(radius=1.0, rings=rings, sectors=sectors)
        self.n_vertices = self.vertices.shape[0]
        self.n_spheres = self.sphere_positions.shape[1]

        self.draw_edges = False
        self._need_upload = True

        # Render passes.
        self.outline = True
        self.fragmap = True
        self.depth_prepass = True
        self.cast_shadow = cast_shadow


    @property
    def sphere_colors(self):
        if len(self._sphere_colors.shape) == 1:
            t = np.tile(np.array(self._sphere_colors), (self.n_spheres, 1))
            return t
        else:
            return self._sphere_colors

    @sphere_colors.setter
    def sphere_colors(self, color):
        if isinstance(color, tuple):
            color = np.array(color)
        self._sphere_colors = color
        self.redraw()

    @property
    def current_sphere_positions(self):
        idx = self.current_frame_id if self.sphere_positions.shape[0] > 1 else 0
        return self.sphere_positions[idx]

    @current_sphere_positions.setter
    def current_sphere_positions(self, positions):
        assert len(positions.shape) == 2
        idx = self.current_frame_id if self.sphere_positions.shape[0] > 1 else 0
        self.sphere_positions[idx] = positions
        self.redraw()

    @property
    def sphere_positions(self):
        return self._sphere_positions

    @sphere_positions.setter
    def sphere_positions(self, pos):
        if len(pos.shape) == 2:
            pos = pos[np.newaxis]
        self._sphere_positions = pos
        self.n_frames = len(self._sphere_positions)
        self.redraw()

    def on_frame_update(self):
        self.redraw()

    def redraw(self, **kwargs):
        self._need_upload = True
    def gui(self, imgui):
        _, self.radius = imgui.drag_float("Radius", self.radius, 0.01, min_value=0.001, max_value=10.0, format="%.3f")
        super().gui(imgui)



class RigidBodies(Node):
    """
    A sequence of N 3D positions and orientations in space.
    """

    def __init__(
        self,
        rb_pos,
        rb_ori,
        radius=0.02,
        length=0.2,
        radius_cylinder=None,
        color=(0.0, 1.0, 0.5, 1.0),
        icon="\u0086",
        **kwargs,
    ):
        """
        Initializer.
        :param rb_pos: A np array of shape (F, N, 3) containing N rigid-body centers over F time steps.
        :param rb_ori: A np array of shape (F, N, 3, 3) containing N rigid-body orientations over F time steps.
        :param radius: Radius of the sphere at the origin of the rigid body.
        :param length: Length of arrows representing the orientation of the rigid body.
        :param radius_cylinder: Radius of the cylinder representing the orientation, default is length / 50
        :param color: Color of the rigid body centers (4-tuple).
        """
        self._rb_pos = rb_pos[np.newaxis] if rb_pos.ndim == 2 else rb_pos
        self._rb_ori = rb_ori[np.newaxis] if rb_ori.ndim == 3 else rb_ori
        super(RigidBodies, self).__init__(n_frames=self.rb_pos.shape[0], color=color, icon=icon, **kwargs)

        self.radius = radius
        self.length = length

        self.spheres = Spheres(rb_pos, radius=radius, color=color, is_selectable=False)
        self._add_node(self.spheres, show_in_hierarchy=False)


    @Node.color.setter
    def color(self, color):
        self.material.color = color
        self.spheres.color = color

    @property
    def rb_pos(self):
        return self._rb_pos

    @rb_pos.setter
    def rb_pos(self, rb_pos):
        self._rb_pos = rb_pos if len(rb_pos.shape) == 3 else rb_pos[np.newaxis]
        self.n_frames = self._rb_pos.shape[0]

    @property
    def rb_ori(self):
        return self._rb_ori

    @rb_ori.setter
    def rb_ori(self, rb_ori):
        self._rb_ori = rb_ori if len(rb_ori.shape) == 4 else rb_ori[np.newaxis]
        self.n_frames = self._rb_ori.shape[0]

    def gui(self, imgui):
        _, self.spheres.radius = imgui.drag_float(
            "Sphere Radius".format(self.unique_name),
            self.spheres.radius,
            0.01,
            min_value=0.001,
            max_value=10.0,
            format="%.3f",
        )
        super(RigidBodies, self).gui(imgui)


class CoordinateSystem(RigidBodies):
    """
    Render a coordinate system using shaded cylinders.
    """

    def __init__(self, length=1.0, icon="\u008a", **kwargs):
        r = length / 50
        l = length
        super(CoordinateSystem, self).__init__(
            np.array([[[0.0, 0.0, 0.0]]]),
            np.eye(3)[np.newaxis, np.newaxis],
            radius=r,
            length=l,
            icon=icon,
            **kwargs,
        )


class Lines2D(Node):
    """Render 2D lines."""

    def __init__(
        self,
        lines,
        color=(0.0, 0.0, 1.0, 1.0),
        mode="line_strip",
        **kwargs,
    ):
        """
        Initializer.
        :param lines: Set of 3D coordinates as a np array of shape (F, L, 3) or (L, 3).
        :param color: Color of the line (4-tuple) or array of color (N_LINES, 4), one for each line.
        :param mode: 'lines' or 'line_strip'.
            'lines': a line is drawn from point 0 to 1, from 2 to 3, and so on, number of lines is L / 2.
            'line_strip': a line is drawn between all adjacent points, 0 to 1, 1 to 2 and so on, number of lines is L - 1.
        """
        if len(lines.shape) == 2:
            lines = lines[np.newaxis]
        assert len(lines.shape) == 3
        assert mode == "lines" or mode == "line_strip"
        if mode == "lines":
            assert lines.shape[1] % 2 == 0

        self._lines = lines
        self.mode = mode
        self.n_lines = self.lines.shape[1] // 2 if mode == "lines" else self.lines.shape[1] - 1
        self.is_renderable = False

        # Define a default material in case there is None.
        if isinstance(color, tuple) or len(color.shape) == 1:
            kwargs["material"] = kwargs.get("material", Material(color=color, ambient=0.2))
            self.line_colors = kwargs["material"].color
        else:
            assert (
                color.shape[1] == 4 and color.shape[0] == self.n_lines
            ), "Color must be a tuple of 4 values or a numpy array of shape (N_LINES, 4)"
            self.line_colors = color

        super(Lines2D, self).__init__(n_frames=self.lines.shape[0], **kwargs)


    @property
    def lines(self):
        return self._lines

    @lines.setter
    def lines(self, value):
        self._lines = value if len(value.shape) == 3 else value[np.newaxis]
        self.n_frames = self.lines.shape[0]
        self.redraw()


class Skeletons(Node):
    """
    Render a skeleton as a set of spheres that are connected with cone-shaped lines.
    """

    def __init__(
        self,
        joint_positions,
        joint_connections,
        radius=0.01,
        color=(1.0, 177 / 255, 1 / 255, 1.0),
        icon="\u0089",
        **kwargs,
    ):
        """
        Initializer.
        :param joint_positions: A np array of shape (F, J, 3) containing J joint positions over F many time steps.
        :param joint_connections: The definition of the skeleton as a numpy array of shape (N_LINES, 2) where each row
          defines one connection between joints. The max entry in this array must be < J.
        :param radius: Radius of the sphere located at each joint's position.
        :param color: 4-tuple color, yellow by default.
        :param kwargs: Remaining render arguments.
        """
        if not isinstance(joint_connections, np.ndarray):
            joint_connections = np.array(joint_connections)

        super(Skeletons, self).__init__(n_frames=joint_positions.shape[0], color=color, icon=icon, **kwargs)

        self._joint_positions = joint_positions
        self.joint_connections = joint_connections

        # Root nodes are not connected to any other joints, so ignore those.
        non_root = ~np.any(joint_connections == -1, axis=-1)
        self.skeleton = joint_connections[non_root]
        self.joint_idxs = np.unique(self.skeleton)

        # Nodes.
        material = Material(color=color)
        self.spheres = Spheres(joint_positions, radius=radius, material=material, is_selectable=False)
        self._add_nodes(self.spheres, show_in_hierarchy=False)


class Light(Node):
    """Simple point light."""

    def __init__(
        self,
        light_color=(1.0, 1.0, 1.0),
        elevation=-90.0,
        azimuth=0.0,
        strength=1.0,
        shadow_enabled=True,
        **kwargs,
    ):
        kwargs["gui_material"] = False
        super(Light, self).__init__(icon="\u0085", **kwargs)

        self._light_color = light_color
        self.strength = strength
        self._azimuth = azimuth
        self._elevation = elevation
        self.update_rotation()

        self.shadow_enabled = shadow_enabled
        self.shadow_map = None
        self.shadow_map_framebuffer = None

        self.shadow_map_size = 15.0
        self.shadow_map_near = 5.0
        self.shadow_map_far = 50.0

        self._debug_lines = None
        self._show_debug_lines = False

        rot = np.eye(3)
        rot[2, 2] = -1
        self.mesh = RigidBodies(
            np.array([[0, 0, 0]], dtype=np.float32),
            np.array([rot], dtype=np.float32),
            radius=0.08,
            length=0.4,
            is_selectable=False,
        )
        self.mesh.spheres.material.diffuse = 0.0
        self.mesh.spheres.material.ambient = 1.0
        self.mesh.spheres.color = (*tuple(light_color), 1.0)
        self.mesh.export_usd_enabled = False
        self.add(self.mesh, show_in_hierarchy=False, enabled=False)

    @classmethod
    def facing_origin(cls, **kwargs):
        pos = np.array(kwargs["position"])
        dir = -pos / np.linalg.norm(pos)
        theta, phi = spherical_coordinates_from_direction(dir, degrees=True)
        return cls(elevation=theta, azimuth=phi, **kwargs)

    @property
    def elevation(self):
        return self._elevation

    @elevation.setter
    def elevation(self, elevation):
        self._elevation = elevation
        self.update_rotation()

    @property
    def azimuth(self):
        return self._azimuth

    @azimuth.setter
    def azimuth(self, azimuth):
        self._azimuth = azimuth
        self.update_rotation()

    @property
    def light_color(self):
        return self._light_color

    @light_color.setter
    def light_color(self, light_color):
        self._light_color = light_color
        self.mesh.spheres.color = (*tuple(light_color), 1.0)

    def update_rotation(self):
        self.rotation = look_at(np.array([0, 0, 0]), self.direction, np.array([0.0, 1.0, 0.0]))[:3, :3].T

    @property
    def direction(self):
        return direction_from_spherical_coordinates(self.elevation, self.azimuth, degrees=True)

    def gui_affine(self, imgui):  # Position controls
        up, pos = imgui.drag_float3(
            "Position##pos{}".format(self.unique_name),
            *self.position,
            1e-2,
            format="%.2f",
        )
        if up:
            self.position = pos

    def gui(self, imgui):
        uc, light_color = imgui.color_edit3("Color", *self.light_color)
        if uc:
            self.light_color = light_color
        _, self.strength = imgui.drag_float(
            "Strength",
            self.strength,
            0.01,
            min_value=0.0,
            max_value=10.0,
            format="%.2f",
        )
        u_el, elevation = imgui.drag_float(
            "Elevation",
            self.elevation,
            0.1,
            min_value=-90,
            max_value=90.0,
            format="%.2f",
        )
        if u_el:
            self.elevation = elevation
        u_az, azimuth = imgui.drag_float(
            "Azimuth",
            self.azimuth,
            0.1,
            min_value=-360.0,
            max_value=360.0,
            format="%.2f",
        )
        if u_az:
            self.azimuth = np.remainder(azimuth, 360.0)

        imgui.spacing()
        _, self.shadow_enabled = imgui.checkbox("Enable Shadows", self.shadow_enabled)
        u_size, self.shadow_map_size = imgui.drag_float(
            "Shadowmap size",
            self.shadow_map_size,
            0.1,
            format="%.2f",
            min_value=0.01,
            max_value=100.0,
        )
        u_near, self.shadow_map_near = imgui.drag_float(
            "Shadowmap Near",
            self.shadow_map_near,
            0.1,
            format="%.2f",
            min_value=0.01,
            max_value=100.0,
        )
        u_far, self.shadow_map_far = imgui.drag_float(
            "Shadowmap Far",
            self.shadow_map_far,
            0.1,
            format="%.2f",
            min_value=0.01,
            max_value=100.0,
        )
        _, self.mesh.enabled = imgui.checkbox("Show light", self.mesh.enabled)
        u_show, self._show_debug_lines = imgui.checkbox("Show Frustum", self._show_debug_lines)

        if self._show_debug_lines:
            if self._debug_lines:
                self._debug_lines.enabled = True

            if u_size or u_near or u_far or u_show:
                self._update_debug_lines()
        else:
            if self._debug_lines:
                self._debug_lines.enabled = False



class ChessboardPlane(Node):
    """A plane that is textured like a chessboard."""

    def __init__(
        self,
        side_length,
        n_tiles,
        color1=(0.0, 0.0, 0.0, 1.0),
        color2=(1.0, 1.0, 1.0, 1.0),
        plane="xz",
        height=0.0,
        tiling=True,
        icon="\u008b",
        **kwargs,
    ):
        """
        Initializer.
        :param side_length: Length of one side of the plane.
        :param n_tiles: Number of tiles for the chessboard pattern.
        :param color1: First color of the chessboard pattern.
        :param color2: Second color of the chessboard pattern.
        :param plane: In which plane the chessboard lies. Allowed are 'xz', 'xy', 'yz'.
        :param height: The height of the plane.
        :param kwargs: Remaining kwargs.
        """
        assert plane in ["xz", "xy", "yz"]
        super(ChessboardPlane, self).__init__(icon=icon, **kwargs)
        self.side_length = side_length
        self.n_tiles = n_tiles
        self.c1 = np.array(color1)
        self.c2 = np.array(color2)
        self.plane = plane
        self.height = height
        self.tiling = tiling

        if plane == "xz":
            v1 = np.array([1, 0, 0], dtype=np.float32)
            v2 = np.array([0, 0, 1], dtype=np.float32)
        elif plane == "xy":
            v1 = np.array([0, 1, 0], dtype=np.float32)
            v2 = np.array([1, 0, 0], dtype=np.float32)
        else:
            # plane == "yz"
            v1 = np.array([0, 1, 0], dtype=np.float32)
            v2 = np.array([0, 0, 1], dtype=np.float32)

        self.vertices, self.normals, self.uvs = self._get_renderable_data(v1, v2, side_length)
        self.backface_culling = False

    def _get_renderable_data(self, v1, v2, size):
        p0 = v1 * (size * 0.5) - v2 * (size * 0.5)
        p1 = v1 * (size * 0.5) + v2 * (size * 0.5)
        p2 = -v1 * (size * 0.5) + v2 * (size * 0.5)
        p3 = -v1 * (size * 0.5) - v2 * (size * 0.5)

        normals = np.tile(np.cross(v2, v1), (4, 1))

        uvs = np.array([0, 0, 0, 1, 1, 0, 1, 1], dtype=np.float32)

        return np.vstack([p1, p0, p2, p3]), normals, uvs


    @property
    def current_bounds(self):
        return self.bounds

    def gui(self, imgui):
        _, self.c1 = imgui.color_edit4("Color 1##color{}'".format(self.unique_name), *self.c1)
        _, self.c2 = imgui.color_edit4("Color 2##color{}'".format(self.unique_name), *self.c2)
        _, self.tiling = imgui.checkbox("Toggle Tiling", self.tiling)
        _, self.n_tiles = imgui.drag_int("Number of tiles", self.n_tiles, 1.0, 1, 200)



class CameraInterface(ABC):
    """
    An abstract class which describes the interface expected by the viewer for using this object as a camera
    """

    def __init__(self):
        self.projection_matrix = None
        self.view_matrix = None
        self.view_projection_matrix = None

    def get_projection_matrix(self):
        if self.projection_matrix is None:
            raise ValueError("update_matrices() must be called before to update the projection matrix")
        return self.projection_matrix

    def get_view_matrix(self):
        if self.view_matrix is None:
            raise ValueError("update_matrices() must be called before to update the view matrix")
        return self.view_matrix

    def get_view_projection_matrix(self):
        if self.view_projection_matrix is None:
            raise ValueError("update_matrices() must be called before to update the view-projection matrix")
        return self.view_projection_matrix

    @abstractmethod
    def update_matrices(self, width, height):
        pass

    @property
    @abstractmethod
    def position(self):
        pass

    @property
    @abstractmethod
    def forward(self):
        pass

    @property
    @abstractmethod
    def up(self):
        pass

    @property
    @abstractmethod
    def right(self):
        pass

    def gui(self, imgui):
        pass


class ViewerCamera(CameraInterface):
    """
    The camera used by the Viewer. It can be either a Pinhole or Orthographic camera.
    This camera also supports orbiting, panning and generating camera rays.
    """

    def __init__(self, fov=45, orthographic=None, znear=None, zfar=None, width=None, height=None):
        super(ViewerCamera, self).__init__()
        self.fov = fov
        self.is_ortho = orthographic is not None
        self.ortho_size = 1.0 if orthographic is None else orthographic

        # Default camera settings.
        self._position = np.array([0.0, 2.5, 0.0]) if C.z_up else np.array([0.0, 0.0, 2.5])
        self._target = np.array([0.0, 0.0, 0.0])
        self._up = np.array([0.0, 0.0, 1.0]) if C.z_up else np.array([0.0, 1.0, 0.0])

        self.ZOOM_FACTOR = 4
        self.ROT_FACTOR = 0.0025
        self.PAN_FACTOR = 0.01

        self.near = znear if znear is not None else C.znear
        self.far = zfar if zfar is not None else C.zfar

        # Controls options.
        self.constant_speed = 1.0
        self._control_modes = ["turntable", "trackball", "first_person"]
        self._control_mode = "turntable"
        self._trackball_start_view_inverse = None
        self._trackball_start_hit = None
        self._trackball_start_position = None
        self._trackball_start_up = None

        # GUI options.
        self.name = "Camera"
        self.icon = "\u0084"

        # Animation.
        self.animating = False
        self._animation_t = 0.0
        self._animation_time = 0.0
        self._animation_start_position = None
        self._animation_end_position = None
        self._animation_start_target = None
        self._animation_end_target = None

        # If width and height are given, initialize the matrices.
        if width is not None and height is not None:
            self.update_matrices(width, height)

    @property
    def control_mode(self):
        return self._control_mode

    @control_mode.setter
    def control_mode(self, mode):
        if mode not in self._control_modes:
            raise ValueError(f"Invalid camera mode: {mode}")
        if mode == "first_person" or mode == "turntable":
            self.up = (0, 0, 1) if C.z_up else (0, 1, 0)
        self._control_mode = mode

    def copy(self):
        camera = ViewerCamera(self.fov, self.ortho_size, self.near, self.far)
        camera.is_ortho = self.is_ortho
        camera.position = self.position
        camera.target = self.target
        camera.up = self.up
        camera.constant_speed = self.constant_speed
        camera.control_mode = self.control_mode
        return camera

    @property
    def position(self):
        return self._position

    @position.setter
    def position(self, position):
        self._position = np.array(position, dtype=np.float32).copy()

    @property
    def forward(self):
        return normalize(self.target - self.position)

    @property
    def up(self):
        return self._up

    @up.setter
    def up(self, up):
        self._up = np.array(up, dtype=np.float32).copy()

    @property
    def right(self):
        return normalize(np.cross(self.up, self.forward))

    @property
    def target(self):
        return self._target

    @target.setter
    def target(self, t):
        self._target = np.array(t, np.float32).copy()


    def update_matrices(self, width, height):
        # Compute projection matrix.
        if self.is_ortho:
            yscale = self.ortho_size
            xscale = width / height * yscale
            P = orthographic_projection(xscale, yscale, self.near, self.far)
        else:
            P = perspective_projection(np.deg2rad(self.fov), width / height, self.near, self.far)

        # Compute view matrix.
        V = look_at(self.position, self.target, self.up)

        # Update camera matrices.
        self.projection_matrix = P.astype("f4")
        self.view_matrix = V.astype("f4")
        self.view_projection_matrix = np.matmul(P, V).astype("f4")

    def move_with_animation(self, end_position, end_target, time=0.25):
        self._animation_start_position = self.position.copy()
        self._animation_end_position = np.array(end_position)
        self._animation_start_target = self.target.copy()
        self._animation_end_target = np.array(end_target)
        self._animation_total_time = time
        self._animation_t = 0.0
        self.animating = True

    def gui(self, imgui):
        _, self.is_ortho = imgui.checkbox("Orthographic Camera", self.is_ortho)
        _, self.fov = imgui.slider_float("Camera FOV##fov", self.fov, 0.1, 180.0, "%.1f")
        _, self.position = imgui.drag_float3("Position", *self.position)
        _, self.target = imgui.drag_float3("Target", *self.target)
        _, self.up = imgui.drag_float3("Up", *self.up)

        imgui.spacing()
        # Note: must be kept in sync with self._control_modes.
        control_modes_labels = ["Turntable", "Trackball", "First Person"]
        u, idx = imgui.combo("Control mode", self._control_modes.index(self.control_mode), control_modes_labels)
        if u and idx >= 0 and idx <= len(self._control_modes):
            self.control_mode = self._control_modes[idx]


class Scene(Node):
    """Generic scene node"""

    def __init__(self, **kwargs):
        """Create a scene with a name."""
        kwargs["gui_material"] = False
        super(Scene, self).__init__(**kwargs)

        # References resources in the scene
        self.lights = []
        self.camera = None

        # Scene has a reference to ctx
        self.ctx = None

        self.backface_culling = True
        self.fps = C.scene_fps
        self.background_color = C.background_color

        # Default Setup
        # If you update the number of lights, make sure to change the respective `define` statement in
        # directional_lights.glsl as well!
        # Influence of diffuse lighting is controlled globally for now, but should eventually be a material property.
        self.lights.append(
            Light.facing_origin(
                light_color=(1.0, 1.0, 1.0),
                name="Back Light",
                position=(0.0, -15.0, 10.0) if C.z_up else (0.0, 10.0, -15.0),
                shadow_enabled=False,
            )
        )
        self.lights.append(
            Light.facing_origin(
                light_color=(1.0, 1.0, 1.0),
                name="Front Light",
                position=(0.0, 15.0, 10.0) if C.z_up else (0.0, 10.0, 15.0),
            )
        )
        self.add(*self.lights)

        self.ambient_strength = 2.0

        # Scene items
        self.origin = CoordinateSystem(name="Origin", length=0.1, gui_affine=False, gui_material=False)
        self.add(self.origin)

        self.floor = ChessboardPlane(
            100.0, 200, (0.9, 0.9, 0.9, 1.0), (0.82, 0.82, 0.82, 1.0), "xy" if C.z_up else "xz", name="Floor"
        )
        self.floor.material.diffuse = 0.1
        self.add(self.floor)

        # Camera cursor rendered at the camera target.
        self.camera_target = Lines2D(
            np.array(
                [
                    [-1, 0, 0],
                    [1, 0, 0],
                    [0, -1, 0],
                    [0, 1, 0],
                    [0, 0, -1],
                    [0, 0, 1],
                ]
            ),
            color=(0.2, 0.2, 0.2, 1),
            mode="lines",
        )
        self.camera_target.export_usd_enabled = False
        self.add(self.camera_target, show_in_hierarchy=False, enabled=False)

        # Camera trackball.
        N = 50
        t = np.empty(N * 2, dtype=np.float32)
        t[0::2] = np.linspace(0, 2.0 * np.pi, N)
        t[1::2] = np.roll(np.linspace(0, 2.0 * np.pi, N), 1)
        z = np.zeros_like(t)
        c = np.cos(t)
        s = np.sin(t)
        trackball_vertices = np.concatenate(
            (
                np.vstack((z, c, s)).T,
                np.vstack((c, z, s)).T,
                np.vstack((c, s, z)).T,
            )
        )
        trackball_colors = np.concatenate(
            (
                np.tile((1, 0, 0, 1), (N, 1)),
                np.tile((0, 0.8, 0, 1), (N, 1)),
                np.tile((0, 0, 1, 1), (N, 1)),
            )
        )

        self.trackball = Lines2D(
            trackball_vertices,
            trackball_colors,
            mode="lines",
        )
        self.trackball.export_usd_enabled = False
        self.add(self.trackball, show_in_hierarchy=False, enabled=False)

        self.custom_font = None
        self.properties_icon = "\u0094"

        # Currently selected object, None if no object is selected
        self.selected_object = None
        # Object shown in the property panel
        self.gui_selected_object = None

        # The scene node in the GUI is expanded at the start.
        self.expanded = True

    @property
    def bounds(self):
        return compute_union_of_bounds([n for n in self.nodes if n not in self.lights])

    @property
    def current_bounds(self):
        return compute_union_of_current_bounds(
            [n for n in self.nodes if n not in self.lights and n != self.camera_target and n != self.trackball]
        )

    @property
    def bounds_without_floor(self):
        return compute_union_of_current_bounds([n for n in self.nodes if n not in self.lights and n != self.floor])

    @property
    def light_mode(self):
        return self._light_mode

    @light_mode.setter
    def light_mode(self, mode):
        if mode == "default":
            self._light_mode = mode
            self.ambient_strength = 2.0
            for l in self.lights:
                l.strength = 1.0
        elif mode == "dark":
            self._light_mode = mode
            self.ambient_strength = 0.4
            for l in self.lights:
                l.strength = 1.0
        elif mode == "diffuse":
            self._light_mode = mode
            self.ambient_strength = 1.0
            for l in self.lights:
                l.strength = 2.0
        else:
            raise ValueError(f"Invalid light mode: {mode}")

    def collect_nodes(self, req_is_active=True, obj_type=Node):
        nodes = []

        # Use head recursion in order to collect the most deep nodes first
        # These are likely to be nodes which should be rendered first (i.e. transparent parent nodes should be last)
        def rec_collect_nodes(nn):
            if not req_is_active or nn.is_active:
                if isinstance(nn, obj_type):
                    nodes.append(nn)
                for n_child in nn.nodes:
                    rec_collect_nodes(n_child)

        for n in self.nodes:
            rec_collect_nodes(n)
        return nodes

    def get_node_by_name(self, name):
        assert name != ""
        ns = self.collect_nodes()
        for n in ns:
            if n.name == name:
                return n
        return None

    def get_node_by_uid(self, uid):
        ns = self.collect_nodes()
        for n in ns:
            if n.uid == uid:
                return n
        return None

    def select(self, obj, selected_node=None, selected_instance=None, selected_tri_id=None):
        """Set 'obj' as the selected object"""
        self.selected_object = obj
        if isinstance(obj, Node):
            self.selected_object.on_selection(selected_node, selected_instance, selected_tri_id)
        # Always keep the last selected object in the property panel
        if obj is not None:
            self.gui_selected_object = obj

    def is_selected(self, obj):
        """Returns true if obj is currently selected"""
        return obj == self.selected_object

    def gui_selected(self, imgui):
        """GUI to edit the selected node"""
        if self.gui_selected_object:
            s = self.gui_selected_object

            # Custom GUI Elements
            imgui.indent(22)
            imgui.push_font(self.custom_font)
            imgui.text(f"{s.icon} {s.name}")
            imgui.pop_font()

            # Modes
            if hasattr(s, "gui_modes") and len(s.gui_modes) > 1:
                imgui.push_font(self.custom_font)
                imgui.spacing()
                for i, (gm_key, gm_val) in enumerate(s.gui_modes.items()):
                    if s.selected_mode == gm_key:
                        imgui.push_style_color(imgui.COLOR_BUTTON, 0.26, 0.59, 0.98, 1.0)
                    mode_clicked = imgui.button(f" {gm_val['icon']}{gm_val['title']} ")
                    if s.selected_mode == gm_key:
                        imgui.pop_style_color()
                    if mode_clicked:
                        s.selected_mode = gm_key
                    if i != len(s.gui_modes) - 1:
                        imgui.same_line()
                imgui.pop_font()

                # Mode specific GUI
                imgui.spacing()
                if "fn" in s.gui_modes[s.selected_mode]:
                    s.gui_modes[s.selected_mode]["fn"](imgui)

            # Custom GUI (i.e. Camera specific params)
            s.gui(imgui)
            imgui.unindent()

            # General GUI elements
            if hasattr(s, "gui_controls"):
                imgui.spacing()
                imgui.spacing()
                imgui.spacing()
                for i, (gc_key, gc_val) in enumerate(s.gui_controls.items()):
                    if not gc_val["is_visible"]:
                        continue
                    imgui.begin_group()
                    imgui.push_font(self.custom_font)
                    imgui.text(f"{gc_val['icon']}")
                    imgui.pop_font()
                    imgui.end_group()
                    imgui.same_line(spacing=8)
                    imgui.begin_group()
                    gc_val["fn"](imgui)
                    imgui.end_group()
                    imgui.spacing()
                    imgui.spacing()
                    imgui.spacing()

            imgui.spacing()
            imgui.spacing()
            imgui.spacing()
            imgui.same_line(spacing=8)
            imgui.begin_group()
            if imgui.collapsing_header("Stats")[0]:
                s.gui_stats(imgui)
            imgui.end_group()

    def gui(self, imgui):
        imgui.text(f"FPS: {self.fps:.1f}")
        # Background color
        uc, color = imgui.color_edit4("Background", *self.background_color)
        if uc:
            self.background_color = color

        _, self.ambient_strength = imgui.drag_float(
            "Ambient strength",
            self.ambient_strength,
            0.01,
            min_value=0.0,
            max_value=10.0,
            format="%.2f",
        )

    def gui_editor(self, imgui, viewports, viewport_mode):
        """GUI to control scene settings."""
        # Also include the camera GUI in the scene node.
        self.gui_camera(imgui, viewports, viewport_mode)
        imgui.spacing()
        imgui.separator()
        imgui.spacing()
        self.gui_hierarchy(imgui, [self])
        imgui.spacing()
        imgui.separator()
        imgui.spacing()
        imgui.spacing()
        self.gui_selected(imgui)

    def gui_camera(self, imgui, viewports, viewport_mode):
        # Label for the viewport position, if using multiple viewports.
        if viewport_mode == "single":
            suffixes = [""]
        elif viewport_mode == "split_v":
            suffixes = ["(left)", "(right)"]
        elif viewport_mode == "split_h":
            suffixes = ["(top)", "(bottom)"]
        else:
            suffixes = [
                "(top left)",
                "(top right)",
                "(bottom left)",
                "(bottom right)",
            ]

        for suffix, v in zip(suffixes, viewports):
            camera = v.camera

            # Camera GUI
            imgui.push_font(self.custom_font)
            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 2))

            flags = imgui.TREE_NODE_LEAF | imgui.TREE_NODE_FRAME_PADDING
            if self.is_selected(camera):
                flags |= imgui.TREE_NODE_SELECTED

            if isinstance(camera, ViewerCamera):
                name = camera.name
            else:
                name = f"Camera: {camera.name}"

            camera_expanded = imgui.tree_node(f"{camera.icon}  {name}##tree_node_r_camera", flags)
            if imgui.is_item_clicked():
                self.select(camera)

            # Add a right justified label with the viewport position.
            if suffix:
                imgui.same_line()
                pos = imgui.get_cursor_pos_x()
                avail = imgui.get_content_region_available()[0] - 3
                # Only put the label if enough space is available for it.
                if avail > imgui.calc_text_size(suffix)[0]:
                    imgui.same_line()
                    avail -= imgui.calc_text_size(suffix)[0]
                    imgui.set_cursor_pos_x(pos + avail)
                    imgui.text(suffix)
                else:
                    # Put an empty label to go to the next line.
                    imgui.text("")

            imgui.pop_style_var()
            imgui.pop_font()
            if camera_expanded:
                imgui.tree_pop()

    def gui_hierarchy(self, imgui, rs):
        # Nodes GUI
        for r in rs:
            # Skip nodes that shouldn't appear in the hierarchy.
            if not r.show_in_hierarchy:
                continue

            # Visibility
            curr_enabled = r.enabled
            if not curr_enabled:
                imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 1.0, 1.0, 0.4)

            # Title
            imgui.push_font(self.custom_font)
            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 2))

            flags = imgui.TREE_NODE_OPEN_ON_ARROW | imgui.TREE_NODE_FRAME_PADDING
            if r.expanded:
                flags |= imgui.TREE_NODE_DEFAULT_OPEN
            if self.is_selected(r):
                flags |= imgui.TREE_NODE_SELECTED
            if not any(c.show_in_hierarchy for c in r.nodes):
                flags |= imgui.TREE_NODE_LEAF
            r.expanded = imgui.tree_node("{} {}##tree_node_{}".format(r.icon, r.name, r.unique_name), flags)
            if imgui.is_item_clicked():
                self.select(r)

            imgui.pop_style_var()
            imgui.pop_font()

            if r != self:
                # Aligns checkbox to the right side of the window
                # https://github.com/ocornut/imgui/issues/196
                imgui.same_line(position=imgui.get_window_content_region_max().x - 25)
                eu, enabled = imgui.checkbox("##enabled_r_{}".format(r.unique_name), r.enabled)
                if eu:
                    r.enabled = enabled

            if r.expanded:
                # Recursively render children nodes
                self.gui_hierarchy(imgui, r.nodes)
                imgui.tree_pop()

            if not curr_enabled:
                imgui.pop_style_color(1)

    def add_light(self, light):
        self.lights.append(light)

    @property
    def n_lights(self):
        return len(self.lights)

    @property
    def n_frames(self):
        n_frames = 1
        ns = self.collect_nodes(req_is_active=False)
        for n in ns:
            if n._enabled_frames is None:
                n_frames = max(n_frames, n.n_frames)
            else:
                n_frames = max(n_frames, n._enabled_frames.shape[0])
        return n_frames


class Meshes(Node):
    """A sequence of triangle meshes. This assumes that the mesh topology is fixed over the sequence."""

    def __init__(
        self,
        vertices,
        faces,
        vertex_normals=None,
        face_normals=None,
        vertex_colors=None,
        face_colors=None,
        uv_coords=None,
        path_to_texture=None,
        cast_shadow=True,
        pickable=True,
        flat_shading=False,
        draw_edges=False,
        draw_outline=False,
        instance_transforms=None,
        z_up=False,
        icon="\u008d",
        **kwargs,
    ):
        """
        Initializer.
        :param vertices: A np array of shape (N, V, 3) or (V, 3).
        :param faces: A np array of shape (F, 3).
        :param vertex_normals: A np array of shape (N, V, 3). If not provided, the vertex normals will be computed,
          which incurs some overhead.
        :param face_normals: A np array of shape (N, F, 3). If not provided, the face normals will be computed, which
          incurs some overhead.
        :param vertex_colors: A np array of shape (N, V, 4) overriding the uniform color.
        :param face_colors: A np array of shape (N, F, 4) overriding the uniform or vertex colors.
        :param uv_coords: A np array of shape (V, 2) if the mesh is to be textured.
        :param path_to_texture: Path to an image file that serves as the texture.
        :param cast_shadow: If True the mesh casts a shadow on other objects.
        :param pickable: If True the mesh can be selected with a mouse click.
        :param flat_shading: If True the each face of the mesh is shaded with a constant normal.
        :param draw_edges: If True the normals the edges of the mesh is drawn on top of the mesh.
        :param draw_outline: If true an outline is drawn around the mesh.
        :instance_transforms: np array of size (N, I, 4, 4) or (I, 4, 4) or None. If not None, 'I' instances of
            the same mesh will be rendered, each with its own transformation matrix.
        """
        if len(vertices.shape) == 2 and vertices.shape[-1] == 3:
            vertices = vertices[np.newaxis]
        assert len(vertices.shape) == 3
        assert len(faces.shape) == 2
        n_frames = vertices.shape[0]

        # Instancing.
        if instance_transforms is not None:
            # Check shape of transforms.
            if len(instance_transforms.shape) == 3:
                instance_transforms = instance_transforms[np.newaxis]
            assert len(instance_transforms.shape) == 4

            # Number of instance frames must match number of frames or be 1.
            assert n_frames == 1 or instance_transforms.shape[0] == 1 or n_frames == instance_transforms.shape[0]
            n_frames = max(n_frames, instance_transforms.shape[0])

            self._instance_transforms = instance_transforms
        else:
            self._instance_transforms = None

        super(Meshes, self).__init__(n_frames=n_frames, icon=icon, **kwargs)

        self._vertices = vertices
        self._faces = faces.astype(np.int32)

        # Create these first because other setters can call redraw() which uses this fields.
        self._face_colors = None
        self._vertex_colors = None
        self._has_transparent_vertex_or_face_colors = False

        def _maybe_unsqueeze(x):
            return x[np.newaxis] if x is not None and x.ndim == 2 else x

        self._vertex_normals = _maybe_unsqueeze(vertex_normals)
        self._face_normals = _maybe_unsqueeze(face_normals)
        self.vertex_colors = _maybe_unsqueeze(vertex_colors)
        self.face_colors = _maybe_unsqueeze(face_colors)

        # Texture handling.
        self.has_texture = (uv_coords is not None) and (path_to_texture is not None)
        self.uv_coords = uv_coords
        self.texture_path = path_to_texture

        self.texture_image = None

        # Enable rendering passes
        self.cast_shadow = cast_shadow
        self.fragmap = pickable
        self.depth_prepass = True
        self.outline = True

        # Misc.
        self._flat_shading = flat_shading
        self.draw_edges = draw_edges
        self.draw_outline = draw_outline
        self.show_texture = self.has_texture
        self.norm_coloring = False
        self.normals_r = None
        self.need_upload = True
        self._use_uniform_color = self._vertex_colors is None and self._face_colors is None

        self.clip_control = np.array((0, 0, 0), np.int32)
        self.clip_value = np.array((0, 0, 0), np.float32)

        if z_up:
            self.rotation = np.matmul(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]), self.rotation)

    @property
    def vertices(self):
        return self._vertices

    @vertices.setter
    def vertices(self, vertices):
        if len(vertices.shape) == 2:
            vertices = vertices[np.newaxis]

        # Update vertices and redraw
        self._vertices = vertices
        self.n_frames = len(vertices)

        # If vertex or face normals were supplied, they are no longer valid.
        self._vertex_normals = None
        self._face_normals = None

        # Must clear all LRU caches where the vertices are used.
        self.compute_vertex_and_face_normals.cache_clear()

        self.redraw()

    @property
    def faces(self):
        return self._faces
    @property
    def n_vertices(self):
        return self.vertices.shape[1]

    @property
    def vertex_colors(self):
        if self._vertex_colors is None:
            self._vertex_colors = np.full((self.n_frames, self.n_vertices, 4), self.material.color)
        return self._vertex_colors

    @vertex_colors.setter
    def vertex_colors(self, vertex_colors):
        # If vertex_colors are None, we resort to the material color.
        if vertex_colors is None:
            self._vertex_colors = None
            self._use_uniform_color = True
        elif isinstance(vertex_colors, tuple) and len(vertex_colors) == 4:
            self.vertex_colors = None
            self._use_uniform_color = True
            self.material.color = vertex_colors
        else:
            if len(vertex_colors.shape) == 2:
                assert vertex_colors.shape[0] == self.n_vertices
                vertex_colors = np.repeat(vertex_colors[np.newaxis], self.n_frames, axis=0)
            assert len(vertex_colors.shape) == 3
            self._vertex_colors = vertex_colors
            self._use_uniform_color = False
            self.redraw()

    @property
    def current_vertex_colors(self):
        if self._use_uniform_color:
            return np.full((self.n_vertices, 4), self.material.color)
        else:
            idx = self.current_frame_id if self.vertex_colors.shape[0] > 1 else 0
            return self.vertex_colors[idx]

    @property
    def face_colors(self):
        return self._face_colors

    @face_colors.setter
    def face_colors(self, face_colors):
        if face_colors is not None:
            if len(face_colors.shape) == 2:
                face_colors = face_colors[np.newaxis]
            self._face_colors = face_colors
            self._use_uniform_color = False
        else:
            self._face_colors = None
        self.redraw()

    @property
    def flat_shading(self):
        return self._flat_shading

    @flat_shading.setter
    def flat_shading(self, flat_shading):
        if self._flat_shading != flat_shading:
            self._flat_shading = flat_shading
            self.redraw()

    def gui(self, imgui):
        super(Meshes, self).gui(imgui)

        _, self.show_texture = imgui.checkbox(
            "Render Texture##render_texture{}".format(self.unique_name),
            self.show_texture,
        )
        _, self.norm_coloring = imgui.checkbox(
            "Norm Coloring##norm_coloring{}".format(self.unique_name),
            self.norm_coloring,
        )
        _, self.flat_shading = imgui.checkbox(
            "Flat shading [F]##flat_shading{}".format(self.unique_name),
            self.flat_shading,
        )
        _, self.draw_edges = imgui.checkbox("Draw edges [E]##draw_edges{}".format(self.unique_name), self.draw_edges)
        _, self.draw_outline = imgui.checkbox(
            "Draw outline##draw_outline{}".format(self.unique_name), self.draw_outline
        )

        if self.normals_r is None:
            if imgui.button("Show Normals ##show_normals{}".format(self.unique_name)):
                self._show_normals()

    @hooked
    def gui_stats(self, imgui):
        for k, v in {
            "Vertices": self.vertices.shape[1],
            "Faces": self.faces.shape[0],
            "Vertex colors": "yes" if self._vertex_colors is not None else "no",
            "UVs": "yes" if self.uv_coords is not None else "no",
            "Face normals": "yes" if self._face_normals is not None else "no",
            "Face colors": "yes" if self._face_colors is not None else "no",
            "Texture": "yes" if self.has_texture else "no",
        }.items():
            imgui.text(f"{k}: {v}")

    def gui_context_menu(self, imgui, x: int, y: int):
        _, self.flat_shading = imgui.menu_item("Flat shading", "F", selected=self.flat_shading, enabled=True)
        _, self.draw_edges = imgui.menu_item("Draw edges", "E", selected=self.draw_edges, enabled=True)
        _, self.draw_outline = imgui.menu_item("Draw outline", selected=self.draw_outline)

        imgui.spacing()
        imgui.separator()
        imgui.spacing()
        super().gui_context_menu(imgui, x, y)

    def gui_io(self, imgui):
        if imgui.button("Export OBJ##export_{}".format(self.unique_name)):
            mesh = trimesh.Trimesh(vertices=self.current_vertices, faces=self.faces, process=False)
            mesh.export("../export/" + self.name + ".obj")



class SMPLSequence(Node):
    """
    Represents a temporal sequence of SMPL poses. Can be loaded from disk or initialized from memory.
    """

    def __init__(
        self,
        poses_body,
        smpl_layer,
        poses_root=None,
        betas=None,
        trans=None,
        poses_left_hand=None,
        poses_right_hand=None,
        poses_jaw=None,
        poses_leye=None,
        poses_reye=None,
        expression=None,
        device=None,
        dtype=torch.float32,
        include_root=True,
        normalize_root=False,
        is_rigged=True,
        show_joint_angles=False,
        z_up=False,
        post_fk_func=None,
        icon="\u0093",
        skeleton_radius=0.01,
        rb_radius=0.02,
        rb_length=0.1,
        **kwargs,
    ):
        """
        Initializer.
        :param poses_body: An array (numpy ar pytorch) of shape (F, N_JOINTS*3) containing the pose parameters of the
          body, i.e. without hands or face parameters.
        :param smpl_layer: The SMPL layer that maps parameters to joint positions and/or dense surfaces.
        :param poses_root: An array (numpy or pytorch) of shape (F, 3) containing the global root orientation.
        :param betas: An array (numpy or pytorch) of shape (N_BETAS, ) containing the shape parameters.
        :param trans: An array (numpy or pytorch) of shape (F, 3) containing a global translation that is applied to
          all joints and vertices.
        :param device: The pytorch device for computations.
        :param dtype: The pytorch data type.
        :param include_root: Whether or not to include root information. If False, no root translation and no root
          rotation is applied.
        :param normalize_root: Whether or not to normalize the root. If True, the global root translation in the first
          frame is zero and the global root orientation is the identity.
        :param is_rigged: Whether or not to display the joints as a skeleton.
        :param show_joint_angles: Whether or not the coordinate frames at the joints should be visualized.
        :param z_up: Whether or not the input data assumes Z is up. If so, the data will be rotated such that Y is up.
        :param post_fk_func: User specified postprocessing function that is called after evaluating the SMPL model,
          the function signature must be: def post_fk_func(self, vertices, joints, current_frame_only),
          and it must return new values for vertices and joints with the same shapes.
          Shapes are:
            if current_frame_only is False: vertices (F, V, 3) and joints (F, N_JOINTS, 3)
            if current_frame_only is True:  vertices (1, V, 3) and joints (1, N_JOINTS, 3)
        :skeleton_radius: Size indication for spheres used to represent the skeleton.
        :rb_radius: Size indication for sphere of rigid bodies used to represent the joints.
        :rb_length: Size indication for arrow length of rigid bodies used to represent the joints.
        :param kwargs: Remaining arguments for rendering.
        """
        assert len(poses_body.shape) == 2

        if device is None:
            device = C.device
        if dtype is None:
            dtype = C.f_precision

        super(SMPLSequence, self).__init__(n_frames=poses_body.shape[0], icon=icon, gui_material=False, **kwargs)

        self.smpl_layer = smpl_layer
        self.post_fk_func = post_fk_func
        self.dtype = dtype
        self.device = device

        self.poses_body = to_torch(poses_body, dtype=dtype, device=device)
        self.poses_left_hand = to_torch(poses_left_hand, dtype=dtype, device=device)
        self.poses_right_hand = to_torch(poses_right_hand, dtype=dtype, device=device)
        self.poses_jaw = to_torch(poses_jaw, dtype=dtype, device=device)
        self.poses_leye = to_torch(poses_leye, dtype=dtype, device=device)
        self.poses_reye = to_torch(poses_reye, dtype=dtype, device=device)

        poses_root = poses_root if poses_root is not None else torch.zeros([len(poses_body), 3])
        betas = betas if betas is not None else torch.zeros([1, self.smpl_layer.num_betas])
        trans = trans if trans is not None else torch.zeros([len(poses_body), 3])

        self.poses_root = to_torch(poses_root, dtype=dtype, device=device)
        self.betas = to_torch(betas, dtype=dtype, device=device)
        self.trans = to_torch(trans, dtype=dtype, device=device)
        self.expression = to_torch(expression, dtype=dtype, device=device)

        if len(self.betas.shape) == 1:
            self.betas = self.betas.unsqueeze(0)

        self._include_root = include_root
        self._normalize_root = normalize_root
        self._show_joint_angles = show_joint_angles
        self._is_rigged = is_rigged or show_joint_angles
        self._render_kwargs = kwargs
        self._z_up = z_up

        if not self._include_root:
            self.poses_root = torch.zeros_like(self.poses_root)
            self.trans = torch.zeros_like(self.trans)

        if self._normalize_root:
            root_ori = aa2rot(self.poses_root)
            first_root_ori = torch.inverse(root_ori[0:1])
            root_ori = torch.matmul(first_root_ori, root_ori)
            self.poses_root = rot2aa(root_ori)

            trans = torch.matmul(first_root_ori.unsqueeze(0), self.trans.unsqueeze(-1)).squeeze()
            self.trans = trans - trans[0:1]

        # Edit mode
        self.gui_modes.update({"edit": {"title": " Edit", "fn": self.gui_mode_edit, "icon": "\u0081"}})

        self._edit_joint = None
        self._edit_pose = None
        self._edit_pose_dirty = False
        self._edit_local_axes = True

        # Nodes
        self.vertices, self.joints, self.faces, self.skeleton = self.fk()

        if self._is_rigged:
            self.skeleton_seq = Skeletons(
                self.joints,
                self.skeleton,
                radius=skeleton_radius,
                gui_affine=False,
                color=(1.0, 177 / 255, 1 / 255, 1.0),
                name="Skeleton",
            )
            self._add_node(self.skeleton_seq)

        # First convert the relative joint angles to global joint angles in rotation matrix form.
        poses_body = self.to_joint_angles(self.poses_body)
        global_oris = local_to_global(
            torch.cat([self.poses_root, poses_body], dim=-1),
            self.skeleton[:, 0],
            output_format="rotmat",
        )
        global_oris = c2c(global_oris.reshape((self.n_frames, -1, 3, 3)))

        if self._z_up and not C.z_up:
            self.rotation = np.matmul(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]), self.rotation)

        self.rbs = RigidBodies(
            self.joints, global_oris, radius=rb_radius, length=rb_length, gui_affine=False, name="Joint Angles"
        )
        self._add_node(self.rbs, enabled=self._show_joint_angles)

        self.mesh_seq = Meshes(
            self.vertices,
            self.faces,
            is_selectable=False,
            gui_affine=False,
            color=kwargs.get("color", (160 / 255, 160 / 255, 160 / 255, 1.0)),
            name="Mesh",
        )
        self._add_node(self.mesh_seq)

        # Save view mode state to restore when exiting edit mode.
        self._view_mode_color = self.mesh_seq.color
        self._view_mode_joint_angles = self._show_joint_angles


    @property
    def color(self):
        return self.mesh_seq.color

    @color.setter
    def color(self, color):
        self.mesh_seq.color = color

    @property
    def bounds(self):
        return self.mesh_seq.bounds

    @property
    def current_bounds(self):
        return self.mesh_seq.current_bounds

    @property
    def vertex_normals(self):
        return self.mesh_seq.vertex_normals

    @property
    def poses(self):
        return torch.cat((self.poses_root, self.poses_body), dim=-1)

    @property
    def _edit_mode(self):
        return self.selected_mode == "edit"

    def to_joint_angles(self, poses):
        """
        Makes sure poses are in joint angles for visualization purposes. This is not required by
        the base class, but might be required by subclasses when they represent poses not as
        joint angles but for instance as PCA components.
        :param poses: A torch tensor of shape (N, D) where D is the joint angle dimension, e.g. N_JOINTS * 3 for SMPL body poses or N_PCA_COMP for MANO hand poses.
        """
        return poses

    def to_joint_angles_inv(self, poses):
        """
        Does the inverse of `to_joint_angles`.
        :param poses: A torch tensor of shape (N, N_JOINTS*3).
        """
        return poses

    def fk(self, current_frame_only=False):
        """Get joints and/or vertices from the poses (the SMPL layer)."""
        return self.smpl_layer.fk(self.poses_body, self.poses_root, self.trans)

    @property
    def edit_mode(self):
        return self._edit_mode

    @property
    def selected_mode(self):
        return self._selected_mode

    @selected_mode.setter
    def selected_mode(self, selected_mode):
        if self._selected_mode == selected_mode:
            return
        self._selected_mode = selected_mode

        if self.selected_mode == "edit":
            self.rbs.enabled = True
            self.rbs.is_selectable = False
            self._edit_pose = self.poses[self.current_frame_id].clone()

            # Disable picking for the mesh
            self.mesh_seq.backface_fragmap = True
            self.rbs.color = (1, 0, 0.5, 1.0)
            self._view_mode_color = self.mesh_seq.color
            self.mesh_seq.color = (
                *self._view_mode_color[:3],
                min(self._view_mode_color[3], 0.5),
            )
        else:
            self.mesh_seq.backface_fragmap = False
            self.mesh_seq.color = self._view_mode_color

            self.rbs.color = (0, 1, 0.5, 1.0)
            self.rbs.enabled = self._view_mode_joint_angles
            self.rbs.is_selectable = True

        self.redraw(current_frame_only=True)

    def _gui_joint(self, imgui, j, tree=None):
        name = "unknown"
        if self.smpl_layer.model_type == "smplh":
            if j < len(SMPLH_JOINT_NAMES):
                name = SMPLH_JOINT_NAMES[j]
        else:
            if j < len(JOINT_NAMES):
                name = JOINT_NAMES[j]

        if tree:
            e = imgui.tree_node(f"{j} - {name}")
        else:
            e = True
            imgui.text(f"{j} - {name}")

        if e:
            # Euler angles sliders.
            aa = self._edit_pose[j * 3 : (j + 1) * 3].cpu().numpy()
            euler = aa2euler_numpy(aa, degrees=True)

            _, self._edit_local_axes = imgui.checkbox("Local axes", self._edit_local_axes)

            # If we are editing local axes generate an empty slider on top
            # of the euler angle sliders to capture the input of the slider
            # without modifying the euler angle values.
            if self._edit_local_axes:
                # Get the current draw position.
                pos = imgui.get_cursor_position()

                # Make the next widget transparent.
                imgui.push_style_var(imgui.STYLE_ALPHA, 0.0)
                u, new_euler = imgui.drag_float3(f"", 0, 0, 0, 0.003, format="")
                imgui.pop_style_var()

                if u:
                    base = Rotation.from_rotvec(aa)
                    for i in range(3):
                        delta = new_euler[i]
                        if delta == 0:
                            continue

                        # Get the world coordinates of the current axis from the
                        # respective column of the rotation matrix.
                        axis = Rotation.as_matrix(base)[:, i]

                        # Create a rotation of 'delta[i]' radians around the axis.
                        rot = Rotation.from_rotvec(axis * delta)

                        # Rotate the current joint and convert back to axis angle.
                        aa = Rotation.as_rotvec(rot * base)

                        self._edit_pose[j * 3 : (j + 1) * 3] = torch.from_numpy(aa)
                        self._edit_pose_dirty = True
                        self.redraw(current_frame_only=True)

                # Reset the draw position so that the next slider is drawn on top of this.
                imgui.set_cursor_pos(pos)

            name = "Local XYZ" if self._edit_local_axes else "Euler XYZ"
            u, euler = imgui.drag_float3(f"{name}##joint{j}", *euler, 0.1, format="%.3f")
            if not self._edit_local_axes and u:
                aa = euler2aa_numpy(np.array(euler), degrees=True)
                self._edit_pose[j * 3 : (j + 1) * 3] = torch.from_numpy(aa)
                self._edit_pose_dirty = True
                self.redraw(current_frame_only=True)

            if tree:
                for c in tree.get(j, []):
                    self._gui_joint(imgui, c, tree)
                imgui.tree_pop()

    def gui_mode_edit(self, imgui):
        skel = self.smpl_layer.skeletons()["body"].cpu().numpy()

        tree = {}
        for i in range(skel.shape[1]):
            if skel[0, i] != -1:
                tree.setdefault(skel[0, i], []).append(skel[1, i])

        if not tree:
            return

        if self._edit_joint is None:
            self._gui_joint(imgui, 0, tree)
        else:
            self._gui_joint(imgui, self._edit_joint)

        if imgui.button("Apply"):
            self.poses_root[self.current_frame_id] = self._edit_pose[:3]
            self.poses_body[self.current_frame_id] = self.to_joint_angles_inv(self._edit_pose[3:])
            self._edit_pose_dirty = False
            self.redraw(current_frame_only=True)

        imgui.same_line()

        if imgui.button("Apply to all"):
            edit_rots = Rotation.from_rotvec(np.reshape(self._edit_pose.cpu().numpy(), (-1, 3)))
            base_rots = Rotation.from_rotvec(np.reshape(self.poses[self.current_frame_id].cpu().numpy(), (-1, 3)))
            relative = edit_rots * base_rots.inv()
            poses_body_ja = self.to_joint_angles(self.poses_body)
            for i in range(self.n_frames):
                root = Rotation.from_rotvec(np.reshape(self.poses_root[i].cpu().numpy(), (-1, 3)))
                self.poses_root[i] = torch.from_numpy((relative[0] * root).as_rotvec().flatten())

                body = Rotation.from_rotvec(np.reshape(poses_body_ja[i].cpu().numpy(), (-1, 3)))
                poses_body_ja[i] = torch.from_numpy((relative[1:] * body).as_rotvec().flatten())
            self.poses_body = self.to_joint_angles_inv(poses_body_ja)
            self._edit_pose_dirty = False
            self.redraw()

        imgui.same_line()

        if imgui.button("Reset"):
            self._edit_pose = self.poses[self.current_frame_id]
            self._edit_pose_dirty = False
            self.redraw(current_frame_only=True)

    def gui_io(self, imgui):
        if imgui.button("Export sequence to NPZ"):
            dir = os.path.join(C.export_dir, "SMPL")
            os.makedirs(dir, exist_ok=True)
            path = os.path.join(dir, self.name + ".npz")
            self.export_to_npz(path)
            print(f'Exported SMPL sequence to "{path}"')

    def gui_context_menu(self, imgui, x: int, y: int):
        if self.edit_mode and self._edit_joint is not None:
            self._gui_joint(imgui, self._edit_joint)
        else:
            if imgui.radio_button("View mode", not self.edit_mode):
                self.selected_mode = "view"
                imgui.close_current_popup()
            if imgui.radio_button("Edit mode", self.edit_mode):
                self.selected_mode = "edit"
                imgui.close_current_popup()

            imgui.spacing()
            imgui.separator()
            imgui.spacing()
            super().gui_context_menu(imgui, x, y)



class PointClouds(Node):
    """
    Draw a point clouds man!
    """

    def __init__(
        self,
        points,
        colors=None,
        point_size=50.0,
        min_point_size=5.0,
        max_point_size=100.0,
        color=(0.0, 0.0, 1.0, 1.0),
        z_up=False,
        icon="\u008c",
        pickable=True,
        **kwargs,
    ):
        """
        A sequence of point clouds. Each point cloud can have a varying number of points.
        Points are rendered with adaptive sizing using a dedicated shader.
        :param points: Sequence of points (F, P, 3)
        :param colors: Sequence of Colors (F, C, 4) or None. If None, all points are colored according to `color`.
        :param point_size: Initial point size.
        :param min_point_size: Minimum point size (in pixels) for adaptive rendering.
        :param max_point_size: Maximum point size (in pixels) for adaptive rendering.
        :param color: Default color applied to all points of all frames if `colors` is not provided.
        :param z_up: If true the point cloud rotation matrix is initialized to convert from z-up to y-up data.
        """
        assert isinstance(points, list) or isinstance(points, np.ndarray)
        assert len(points.shape) == 3
        if colors is not None:
            assert len(colors) == len(points)

        self.points = points
        super(PointClouds, self).__init__(n_frames=len(self.points), color=color, icon=icon, **kwargs)

        self.fragmap = pickable

        # Render passes
        self.outline = True

        self.colors = colors
        self.point_size = point_size
        self.min_point_size = min_point_size
        self.max_point_size = max_point_size
        if not (self.min_point_size > 0.0 and self.max_point_size > self.min_point_size):
            raise ValueError("Adaptive point sizes require 0 < min_point_size < max_point_size.")

        self.max_n_points = max([p.shape[0] for p in self.points])


        if z_up and not C.z_up:
            self.rotation = np.matmul(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]), self.rotation)

    @property
    def points(self):
        return self._points

    @points.setter
    def points(self, points):
        self._points = points
        self.n_frames = len(points)
        self.max_n_points = max([p.shape[0] for p in self.points])

    @property
    def colors(self):
        return self._colors

    @colors.setter
    def colors(self, colors):
        # Colors cannot be empty
        if colors is None:
            self._colors = [self.color]
        elif isinstance(colors, tuple) and len(colors) == 4:
            self._colors = [colors]
        elif isinstance(colors, list) or isinstance(colors, np.ndarray):
            assert len(colors) == self.n_frames
            assert colors[0].shape[-1] == 4
            self._colors = colors
        else:
            raise ValueError("Invalid colors: {}".format(colors))
    def gui(self, imgui):
        changed, point_size = imgui.drag_float(
            "Point Size##{}".format(self.unique_name),
            self.point_size,
            0.1,
            min_value=0.1,
            max_value=500.0,
            format="%.2f",
        )
        if changed:
            self.point_size = point_size
            if self.ctx is not None and self.is_renderable:
                self.ctx.point_size = self.point_size

        changed_min, min_point_size = imgui.drag_float(
            "Min Point Size##{}".format(self.unique_name),
            self.min_point_size,
            0.1,
            min_value=0.1,
            max_value=max(self.min_point_size + 0.1, self.max_point_size),
            format="%.2f",
        )
        if changed_min:
            self.min_point_size = max(0.1, min(min_point_size, self.max_point_size - 0.1))

        changed_max, max_point_size = imgui.drag_float(
            "Max Point Size##{}".format(self.unique_name),
            self.max_point_size,
            0.1,
            min_value=max(self.min_point_size + 0.1, 0.2),
            max_value=1000.0,
            format="%.2f",
        )
        if changed_max:
            self.max_point_size = max(self.min_point_size + 0.1, max_point_size)

        super().gui(imgui)


class GaussianSplats(Node):
    PREPARE_GROUP_SIZE = 128

    def __init__(self, splat_positions, splat_shs, splat_opacities, splat_scales, splat_rotations, **kwargs):
        super().__init__(**kwargs)

        self.num_splats = splat_positions.shape[0]
        self.splat_positions: np.ndarray = splat_positions
        self.splat_shs: np.ndarray = splat_shs
        self.splat_opacities: np.ndarray = splat_opacities
        self.splat_scales: np.ndarray = splat_scales
        self.splat_rotations: np.ndarray = splat_rotations

        self.splat_opacity_scale = 1.0
        self.splat_size_scale = 1.0

        self.backface_culling = False

        self._debug_gui = False

    def is_transparent(self):
        return True

    @property
    def bounds(self):
        return self.current_bounds

    @property
    def current_bounds(self):
        return self.get_bounds(self.splat_positions)

    def gui(self, imgui):
        if self._debug_gui:
            # Draw debugging stats about marching cubes and rendering time.
            total = 0
            for k, v in self.time_queries.items():
                imgui.text(f"{k}: {v.elapsed * 1e-6:5.3f}ms")
                total += v.elapsed * 1e-6
            imgui.text(f"Total: {total: 5.3f}ms")

        _, self.splat_size_scale = imgui.drag_float(
            "Size",
            self.splat_size_scale,
            1e-2,
            min_value=0.001,
            max_value=10.0,
            format="%.3f",
        )

        _, self.splat_opacity_scale = imgui.drag_float(
            "Opacity",
            self.splat_opacity_scale,
            1e-2,
            min_value=0.001,
            max_value=10.0,
            format="%.3f",
        )

        super().gui(imgui)


MeshMouseIntersection = namedtuple(
    "MeshMouseIntersection",
    "node instance_id tri_id vert_id point_world point_local bc_coords",
)


SHORTCUTS = {
    "SPACE": "Start/stop playing animation.",
    ".": "Go to next frame.",
    ",": "Go to previous frame.",
    "G": "Open a window to change frame by typing the frame number.",
    "X": "Center view on the selected object.",
    "O": "Enable/disable orthographic camera.",
    "T": "Show the camera target in the scene.",
    "B": "Show the camera trackball in the scene.",
    "C": "Save the camera position and orientation to disk.",
    "L": "Load the camera position and orientation from disk.",
    "K": "Lock the selection to the currently selected object.",
    "S": "Show/hide shadows.",
    "D": "Enabled/disable dark mode.",
    "P": "Save a screenshot to the the 'export/screenshots' directory.",
    "I": "Change the viewer mode to 'inspect'",
    "V": "Change the viewer mode to 'view'",
    "E": "If a mesh is selected, show the edges of the mesh.",
    "F": "If a mesh is selected, switch between flat and smooth shading.",
    "Z": "Show a debug visualization of the object IDs.",
    "ESC": "Exit the viewer.",
}


class Viewer(moderngl_window.WindowConfig):
    size_mult = 1.0
    samples = 4
    gl_version = (4, 5)
    window_type = None

    def __init__(
        self,
        title="aitviewer",
        size: Tuple[int, int] = None,
        samples: int = None,
        **kwargs,
    ):
        """
        Initializer.
        :param title: Window title
        :param size: Window size as (width, height) tuple, if None uses the size from the configuration file
        :param kwargs: kwargs.
        """
        # Window Setup (Following `moderngl_window.run_window_config`).
        if self.window_type is None:
            self.window_type = C.window_type
        base_window_cls = get_local_window_cls(self.window_type)

        # If no size is provided use the size from the configuration file.
        if size is None:
            size = C.window_width, C.window_height

        # Update nubmer of samples to use if specified as a parameter.
        if samples is not None:
            self.samples = samples

        # Calculate window size
        size = int(size[0] * self.size_mult), int(size[1] * self.size_mult)

        self.window = base_window_cls(
            title=title,
            size=size,
            fullscreen=C.fullscreen,
            resizable=C.resizable,
            gl_version=self.gl_version,
            aspect_ratio=None,  # Have to set this to None otherwise the window will enforce this aspect ratio.
            vsync=C.vsync,  # Set to False for some performance gains.
            samples=self.samples,
            cursor=True,
        )

        self.window_size = size
        self.window.print_context_info()
        activate_context(window=self.window)

        self.timer = PerfTimer()
        self.ctx = self.window.ctx
        super().__init__(self.ctx, self.window, self.timer)

        self.custom_font = FONT.get("custom")

        self.imgui = ImGuiRenderer(self.wnd, self.window_type)
        self.imgui_user_interacting = False

        self.modes = {
            "view": {"title": " View", "shortcut": "V"},
            "inspect": {"title": " Inspect", "shortcut": "I"},
        }

        self.gui_controls = {
            "menu": self.gui_menu,
            "scene": self.gui_scene,
            "playback": self.gui_playback,
            "inspect": self.gui_inspect,
            "shortcuts": self.gui_shortcuts,
            "exit": self.gui_exit,
            "go_to_frame": self.gui_go_to_frame,
        }

        # Initialize viewer
        self.scene = None
        self.reset()

        # Key Shortcuts
        self._exit_key = self.wnd.keys.ESCAPE
        self._pause_key = self.wnd.keys.SPACE
        self._next_frame_key = self.wnd.keys.PERIOD
        self._previous_frame_key = self.wnd.keys.COMMA
        self._shadow_key = self.wnd.keys.S
        self._orthographic_camera_key = self.wnd.keys.O
        self._center_view_on_selection_key = self.wnd.keys.X
        self._dark_mode_key = self.wnd.keys.D
        self._screenshot_key = self.wnd.keys.P
        self._middle_mouse_button = 3  # middle
        self._right_mouse_button = 2  # right
        self._left_mouse_button = 1  # left
        self._save_cam_key = self.wnd.keys.C
        self._load_cam_key = self.wnd.keys.L
        self._show_camera_target_key = self.wnd.keys.T
        self._show_camera_trackball_key = self.wnd.keys.B
        self._visualize_key = self.wnd.keys.Z
        self._lock_selection_key = self.wnd.keys.K
        self._mode_inspect_key = self.wnd.keys.I
        self._mode_view_key = self.wnd.keys.V
        self._go_to_frame_key = self.wnd.keys.G
        self._shortcut_names = {
            self.wnd.keys.SPACE: "Space",
            self.wnd.keys.B: "B",
            self.wnd.keys.C: "C",
            self.wnd.keys.D: "D",
            self.wnd.keys.I: "I",
            self.wnd.keys.L: "L",
            self.wnd.keys.K: "K",
            self.wnd.keys.O: "O",
            self.wnd.keys.P: "P",
            self.wnd.keys.S: "S",
            self.wnd.keys.T: "T",
            self.wnd.keys.X: "X",
            self.wnd.keys.G: "G",
            self.wnd.keys.Z: "Z",
        }

        # Disable exit on escape key
        self.window.exit_key = None

        # GUI
        self._render_gui = True
        self._exit_popup_open = False
        self._screenshot_popup_open = False
        self._screenshot_popup_just_opened = False
        self._export_usd_popup_open = False
        self._export_usd_popup_just_opened = False
        self._go_to_frame_popup_open = False
        self._go_to_frame_string = ""
        self._show_shortcuts_window = False
        self._mouse_position = (0, 0)
        self._modal_focus_count = 0

        self.server = None
        if C.server_enabled:
            self.server = ViewerServer(self, C.server_port)

    # noinspection PyAttributeOutsideInit
    def reset(self):
        if self.scene is not None:
            self.scene.release()

        # Setup scene
        w, h = self.wnd.buffer_size
        self.scene = Scene()
        # Pass width and height to make sure matrices are initialized.
        self.scene.camera = ViewerCamera(45.0, width=w, height=h)
        self.scene.custom_font = self.custom_font

        # Settings
        self.run_animations = C.run_animations
        self.playback_fps = C.playback_fps
        self.playback_without_skipping = False
        self.shadows_enabled = C.shadows_enabled
        self.auto_set_floor = C.auto_set_floor
        self.auto_set_camera_target = C.auto_set_camera_target
        self.backface_culling = C.backface_culling
        self.scene.light_mode = "dark" if C.dark_mode else "default"
        self.lock_selection = False
        self.visualize = False

        self._pan_camera = False
        self._rotate_camera = False
        self._past_frametimes = np.zeros([60]) - 1.0
        self._last_frame_rendered_at = 0

        # Outline colors
        self.outline_color = (0.3, 0.7, 1.0, 1)
        self.light_outline_color = (0.4, 0.4, 0.4, 1)
        self.selected_outline_color = (1.0, 0.86, 0.35, 1.0)

        # Mouse mesh intersection in inspect mode.
        self.mmi = None

        # Mouse selection
        self._move_threshold = 3
        self._mouse_moved = False
        self._mouse_down_position = np.array([0, 0])

        # Export settings
        self.export_animation = True
        self.export_animation_range = [0, -1]
        self.export_duration = 10
        self.export_format = "mp4"
        self.export_rotate_camera = False
        self.export_rotation_degrees = 360
        self.export_fps = self.playback_fps
        self.export_scale_factor = 1.0
        self.export_transparent = False
        self.export_quality = "medium"

        # Screenshot settings
        self.screenshot_transparent = False
        self.screenshot_name = None

        # Export usd settings
        self.export_usd_name = None
        self.export_usd_directory = False

        # Setup viewports
        self.viewports: List[Viewport] = []
        self._viewport_mode = None
        self.viewport_mode = "single"

        # Set the mode once the viewer has been completely initialized
        self.selected_mode = "view"

    @property
    def render_gui(self):
        return self._render_gui

    @render_gui.setter
    def render_gui(self, value):
        self._render_gui = value

    def _resize_viewports(self):
        """
        Computes the size of the viewports depending on the current mode.
        Uses the window buffer size to update the extents of all existing viewports.
        """
        mode = self.viewport_mode

        w, h = self.wnd.buffer_size
        if mode == "single":
            self.viewports[0].extents = [0, 0, w, h]
        elif mode == "split_v":
            self.viewports[0].extents = [0, 0, w // 2 - 1, h]
            self.viewports[1].extents = [w // 2 + 1, 0, w - w // 2 - 1, h]
        elif mode == "split_h":
            self.viewports[0].extents = [0, h // 2 + 1, w, h - h // 2 - 1]
            self.viewports[1].extents = [0, 0, w, h // 2 - 1]
        elif mode == "split_vh":
            self.viewports[0].extents = [0, h // 2 + 1, w // 2 - 1, h - h // 2 - 1]
            self.viewports[1].extents = [w // 2 + 1, h // 2 + 1, w - w // 2 - 1, h - h // 2 - 1]
            self.viewports[2].extents = [0, 0, w // 2 - 1, h // 2 - 1]
            self.viewports[3].extents = [w // 2 + 1, 0, w - w // 2 - 1, h // 2 - 1]
        else:
            raise ValueError(f"Invalid viewport mode: {mode}")

    def set_ortho_grid_viewports(self, invert=(False, False, False)):
        """
        Sets the viewports in a 2x2 grid with a viewport looking at the scene with an
        orthographic projection from each of the main axes.

        :param invert: a tuple of 3 booleans, for the x, y and z axis respectively.
        If False the camera for the respective axis is placed at the positive side looking
        towards the negative direction, and opposite otherwise.
        """
        self.viewport_mode = "split_vh"

        bounds = self.scene.bounds_without_floor
        center = bounds.mean(-1)
        size = bounds[:, 1] - bounds[:, 0]

        axis = [
            np.array([1, 0, 0]),
            np.array([0, 0, 1]),
            np.array([0, 1, 0]),
        ]
        for i in range(3):
            if invert[i]:
                axis[i] = -axis[i]

        up = [
            np.array([0, 1, 0]),
            np.array([0, 1, 0]),
            np.array([0, 0, 1]),
        ]

        ar = self.window.width / self.window.height

        def compute_ortho_size(w, h):
            if w / h > ar:
                # Limiting size is width, convert to limit on height.
                size = w / ar
            else:
                # Limiting size is height, return directly
                size = h
            return size * 0.55

        ortho_size = [
            compute_ortho_size(size[2], size[1]),
            compute_ortho_size(size[0], size[1]),
            compute_ortho_size(size[0], size[2]),
        ]

        for i, v in enumerate(self.viewports[1:]):
            v.camera = ViewerCamera(orthographic=ortho_size[i])
            v.camera.target = center
            v.camera.position = center + size[i] * axis[i]
            v.camera.up = up[i]

    @property
    def viewport_mode(self):
        """Getter for the current viewport mode"""
        return self._viewport_mode

    @viewport_mode.setter
    def viewport_mode(self, mode):
        """
        Setter for the current viewport mode, valid values are: "single", "split_v",  "split_h" and  "split_hv"
        which split the window in a 1x1, 1x2, 2x1 and 2x2 grid respectively.
        """
        if mode == self._viewport_mode:
            return

        self._viewport_mode = mode
        num_viewports = len(self.viewports)
        if mode == "single":
            new_num_viewports = 1
        elif mode == "split_v":
            new_num_viewports = 2
        elif mode == "split_h":
            new_num_viewports = 2
        elif mode == "split_vh":
            new_num_viewports = 4
        else:
            raise ValueError(f"Invalid viewport mode: {mode}")

        if num_viewports > new_num_viewports:
            # If the camera of one of the viewports that we are removing is selected
            # we just deselct it and remove it from the GUI, since it won't exist anymore.
            for v in self.viewports[new_num_viewports:]:
                if self.scene.selected_object == v.camera and isinstance(v.camera, ViewerCamera):
                    self.scene.select(None)
                    self.scene.gui_selected_object = None
            # Remove extra viewports.
            self.viewports = self.viewports[:new_num_viewports]
        elif num_viewports < new_num_viewports:
            for _ in range(num_viewports, new_num_viewports):
                camera = self.scene.camera
                if isinstance(self.scene.camera, ViewerCamera):
                    camera = camera.copy()
                self.viewports.append(Viewport([], camera))
        self._resize_viewports()
    def prevent_background_interactions(self):
        """Prevent background interactions when hovering over any imgui window."""
        self.imgui_user_interacting = self.imgui.io.want_capture_mouse

    def toggle_animation(self, run: bool):
        self.run_animations = run
        if self.run_animations:
            self._last_frame_rendered_at = self.timer.time

    def reset_camera(self, viewport=None):
        if viewport is None:
            viewport = self.viewports[0]
        viewport.reset_camera()
        if viewport == self.viewports[0]:
            self.scene.camera = self.viewports[0].camera

    def gui(self):

        # Add viewport separators to draw list.
        w, h = self.wnd.buffer_size
        draw = imgui.get_background_draw_list()
        c = 36 / 255
        color = imgui.get_color_u32_rgba(c, c, c, 1.0)
        if self.viewport_mode == "split_v" or self.viewport_mode == "split_vh":
            draw.add_rect_filled(w // 2 - 1, 0, w // 2 + 1, h, color)
        if self.viewport_mode == "split_h" or self.viewport_mode == "split_vh":
            draw.add_rect_filled(0, h // 2 - 1, w, h // 2 + 1, color)

        # Create a context menu when right clicking on the background.
        if (
            not any([imgui.is_window_hovered(), imgui.is_any_item_hovered()])
            and imgui.is_mouse_released(button=1)
            and not self._mouse_moved
        ):
            x, y = imgui.get_io().mouse_pos
            # Select the object under the cursor.
            if self.select_object(x, y) or not isinstance(self.scene.selected_object, Node):
                self._context_menu_position = (x, y)
                imgui.open_popup("Context Menu")

        # Draw the context menu for the selected object.
        if imgui.begin_popup("Context Menu"):
            if self.scene.selected_object is None or not isinstance(self.scene.selected_object, Node):
                imgui.close_current_popup()
            else:
                self.scene.selected_object.gui_context_menu(imgui, *self._context_menu_position)
            imgui.end_popup()

        # Reset user interacting state.
        self.imgui_user_interacting = False

        if self.render_gui:
            # Render user controls.
            for gc in self.gui_controls.values():
                gc()
        else:
            # If gui is disabled only render the go to frame window.
            self.gui_go_to_frame()

        # Contains live examples of all possible displays/controls - useful for browsing for new components
        # imgui.show_test_window()

        self.prevent_background_interactions()

    def gui_scene(self):
        # Render scene GUI
        imgui.set_next_window_position(50, 50, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size(self.window_size[0] * 0.25, self.window_size[1] * 0.7, imgui.FIRST_USE_EVER)
        expanded, _ = imgui.begin("Editor", None)
        if expanded:
            self.scene.gui_editor(imgui, self.viewports, self.viewport_mode)
        imgui.end()

    def gui_menu(self):
        clicked_export = False
        clicked_screenshot = False
        clicked_export_usd = False

        if imgui.begin_main_menu_bar():
            if imgui.begin_menu("File", True):
                clicked_quit, selected_quit = imgui.menu_item("Quit", "Cmd+Q", False, True)
                if clicked_quit:
                    exit(1)

                clicked_export, selected_export = imgui.menu_item("Save as video..", None, False, True)

                clicked_screenshot, selected_screenshot = imgui.menu_item(
                    "Screenshot",
                    self._shortcut_names[self._screenshot_key],
                    False,
                    True,
                )

                clicked_export_usd, _ = imgui.menu_item("Save as USD", None, False, True)
                imgui.end_menu()

            if imgui.begin_menu("View", True):
                if imgui.begin_menu("Light modes"):
                    _, default = imgui.menu_item("Default", None, self.scene.light_mode == "default")
                    if default:
                        self.scene.light_mode = "default"

                    _, dark = imgui.menu_item(
                        "Dark",
                        self._shortcut_names[self._dark_mode_key],
                        self.scene.light_mode == "dark",
                    )
                    if dark:
                        self.scene.light_mode = "dark"

                    _, diffuse = imgui.menu_item("Diffuse", None, self.scene.light_mode == "diffuse")
                    if diffuse:
                        self.scene.light_mode = "diffuse"
                    imgui.end_menu()

                _, self.shadows_enabled = imgui.menu_item(
                    "Render Shadows",
                    self._shortcut_names[self._shadow_key],
                    self.shadows_enabled,
                    True,
                )

                _, self.lock_selection = imgui.menu_item(
                    "Lock selection",
                    self._shortcut_names[self._lock_selection_key],
                    self.lock_selection,
                    True,
                )

                if imgui.begin_menu("Viewports"):

                    def menu_entry(text, name):
                        if imgui.menu_item(text, None, self.viewport_mode == name)[1]:
                            self.viewport_mode = name

                    menu_entry("Single", "single")
                    menu_entry("Split vertical", "split_v")
                    menu_entry("Split horizontal", "split_h")
                    menu_entry("Split both", "split_vh")
                    imgui.separator()
                    if imgui.menu_item("Ortho grid +", None)[1]:
                        self.set_ortho_grid_viewports()
                    if imgui.menu_item("Ortho grid -", None)[1]:
                        self.set_ortho_grid_viewports((True, True, True))

                    imgui.end_menu()

                _, self.render_gui = imgui.menu_item("Render GUI", None, self.render_gui, True)

                imgui.end_menu()

            if imgui.begin_menu("Camera", True):
                _, self.scene.camera_target.enabled = imgui.menu_item(
                    "Show camera target",
                    self._shortcut_names[self._show_camera_target_key],
                    self.scene.camera_target.enabled,
                    True,
                )

                _, self.scene.trackball.enabled = imgui.menu_item(
                    "Show camera trackball",
                    self._shortcut_names[self._show_camera_trackball_key],
                    self.scene.trackball.enabled,
                    True,
                )

                clicked, _ = imgui.menu_item(
                    "Center view on selection",
                    self._shortcut_names[self._center_view_on_selection_key],
                    False,
                    isinstance(self.scene.selected_object, Node),
                )
                if clicked:
                    self.center_view_on_selection()

                is_ortho = False if self.viewports[0].using_temp_camera else self.scene.camera.is_ortho
                _, is_ortho = imgui.menu_item(
                    "Orthographic Camera",
                    self._shortcut_names[self._orthographic_camera_key],
                    is_ortho,
                    True,
                )

                if is_ortho and self.viewports[0].using_temp_camera:
                    self.reset_camera()
                self.scene.camera.is_ortho = is_ortho

                if imgui.begin_menu("Control modes", enabled=not self.viewports[0].using_temp_camera):

                    def mode(name, mode):
                        selected = imgui.menu_item(name, None, self.scene.camera.control_mode == mode)[1]
                        if selected:
                            self.reset_camera()
                            self.scene.camera.control_mode = mode

                    mode("Turntable", "turntable")
                    mode("Trackball", "trackball")
                    mode("First Person", "first_person")
                    imgui.end_menu()

                clicked_save_cam, selected_save_cam = imgui.menu_item(
                    "Save Camera", self._shortcut_names[self._save_cam_key], False, True
                )
                if clicked_save_cam:
                    self.reset_camera()
                    self.scene.camera.save_cam()

                clicked_load_cam, selected_load_cam = imgui.menu_item(
                    "Load Camera", self._shortcut_names[self._load_cam_key], False, True
                )
                if clicked_load_cam:
                    self.reset_camera()
                    self.scene.camera.load_cam()

                imgui.end_menu()

            if imgui.begin_menu("Mode", True):
                for id, mode in self.modes.items():
                    mode_clicked, _ = imgui.menu_item(mode["title"], mode["shortcut"], id == self.selected_mode, True)
                    if mode_clicked:
                        self.selected_mode = id

                imgui.end_menu()

            if imgui.begin_menu("Help", True):
                clicked, self._show_shortcuts_window = imgui.menu_item(
                    "Keyboard shortcuts", None, self._show_shortcuts_window
                )
                imgui.end_menu()

            if imgui.begin_menu("Debug", True):
                _, self.visualize = imgui.menu_item(
                    "Visualize debug texture",
                    self._shortcut_names[self._visualize_key],
                    self.visualize,
                    True,
                )

                imgui.end_menu()

            if self.server is not None:
                if imgui.begin_menu("Server", True):
                    imgui.text("Connected clients:")
                    imgui.separator()
                    for c in self.server.connections.keys():
                        imgui.text(f"{c[0]}:{c[1]}")
                    imgui.end_menu()

            imgui.end_main_menu_bar()

        if clicked_export:
            imgui.open_popup("Export Video")
            self.export_fps = self.playback_fps
            self.toggle_animation(False)

        if clicked_screenshot:
            self._screenshot_popup_just_opened = True

        if clicked_export_usd:
            self._export_usd_popup_just_opened = True

        self.gui_export_video()
        self.gui_screenshot()
        self.gui_export_usd()

    def gui_export_video(self):
        imgui.set_next_window_size(570, 0)
        if imgui.begin_popup_modal(
            "Export Video", flags=imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SAVED_SETTINGS
        )[0]:
            if self.scene.n_frames == 1:
                imgui.push_style_var(imgui.STYLE_ALPHA, 0.2)
                self.export_animation = False

            if imgui.radio_button("Animation", self.export_animation):
                self.export_animation = True

            if self.scene.n_frames == 1:
                imgui.pop_style_var()
                self.export_animation = False

            imgui.same_line(spacing=15)
            if imgui.radio_button("360 shot", not self.export_animation):
                self.export_animation = False

            if self.export_animation:
                _, animation_range = imgui.drag_int2(
                    "Animation range",
                    *self.export_animation_range,
                    min_value=0,
                    max_value=self.scene.n_frames - 1,
                )
                if animation_range[0] != self.export_animation_range[0]:
                    self.export_animation_range[0] = animation_range[0]
                elif animation_range[-1] != self.export_animation_range[1]:
                    self.export_animation_range[1] = animation_range[1]

                _, self.playback_fps = imgui.drag_float(
                    "Playback fps",
                    self.playback_fps,
                    0.1,
                    min_value=1.0,
                    max_value=120.0,
                    format="%.1f",
                )
                imgui.same_line(spacing=10)
                speedup = self.playback_fps / self.scene.fps
                imgui.text(f"({speedup:.2f}x speed)")
            else:
                _, self.scene.current_frame_id = imgui.slider_int(
                    "Frame",
                    self.scene.current_frame_id,
                    min_value=0,
                    max_value=self.scene.n_frames - 1,
                )
                _, self.export_duration = imgui.drag_float(
                    "Duration (s)",
                    self.export_duration,
                    min_value=0.1,
                    max_value=10000.0,
                    change_speed=0.05,
                    format="%.1f",
                )
                duration = self.export_duration

            if self.export_animation:
                if isinstance(self.scene.camera, ViewerCamera):
                    _, self.export_rotate_camera = imgui.checkbox("Rotate camera", self.export_rotate_camera)
                else:
                    imgui.push_style_var(imgui.STYLE_ALPHA, 0.2)
                    imgui.checkbox("Rotate camera (only available for ViewerCamera)", False)
                    imgui.pop_style_var(1)

            if not self.export_animation or self.export_rotate_camera:
                _, self.export_rotation_degrees = imgui.drag_int(
                    "Rotation angle (degrees)", self.export_rotation_degrees
                )

            imgui.spacing()
            imgui.separator()
            imgui.spacing()

            # Output settings.
            imgui.text("Output")

            imgui.spacing()
            imgui.text("Format:")
            imgui.same_line()
            if imgui.radio_button("MP4", self.export_format == "mp4"):
                self.export_format = "mp4"
            imgui.same_line(spacing=15)
            if imgui.radio_button("WEBM", self.export_format == "webm"):
                self.export_format = "webm"
            imgui.same_line(spacing=15)
            if imgui.radio_button("GIF", self.export_format == "gif"):
                self.export_format = "gif"

            imgui.spacing()
            if self.export_format != "webm":
                imgui.push_style_var(imgui.STYLE_ALPHA, 0.2)
                self.export_transparent = False

            _, self.export_transparent = imgui.checkbox("Transparent background", self.export_transparent)
            if self.export_format != "webm":
                imgui.pop_style_var()
                self.export_transparent = False

            if imgui.is_item_hovered():
                imgui.begin_tooltip()
                imgui.text("Available only for WEBM format")
                imgui.end_tooltip()

            if self.export_format == "gif":
                max_output_fps = 30.0
            else:
                max_output_fps = 120.0
            self.export_fps = min(self.export_fps, max_output_fps)
            _, self.export_fps = imgui.drag_float(
                "fps",
                self.export_fps,
                0.1,
                min_value=1.0,
                max_value=max_output_fps,
                format="%.1f",
            )
            imgui.same_line(position=440)
            if imgui.button("1x##fps", width=35):
                self.export_fps = self.playback_fps
            imgui.same_line()
            if imgui.button("1/2x##fps", width=35):
                self.export_fps = self.playback_fps / 2
            imgui.same_line()
            if imgui.button("1/4x##fps", width=35):
                self.export_fps = self.playback_fps / 4

            imgui.spacing()
            imgui.spacing()
            imgui.text(
                f"Resolution: [{int(self.window_size[0] * self.export_scale_factor)}x{int(self.window_size[1] * self.export_scale_factor)}]"
            )
            _, self.export_scale_factor = imgui.drag_float(
                "Scale",
                self.export_scale_factor,
                min_value=0.01,
                max_value=1.0,
                change_speed=0.005,
                format="%.2f",
            )

            imgui.same_line(position=440)
            if imgui.button("1x##scale", width=35):
                self.export_scale_factor = 1.0
            imgui.same_line()
            if imgui.button("1/2x##scale", width=35):
                self.export_scale_factor = 0.5
            imgui.same_line()
            if imgui.button("1/4x##scale", width=35):
                self.export_scale_factor = 0.25

            imgui.spacing()
            if self.export_format == "mp4":
                imgui.text("Quality: ")
                imgui.same_line()
                if imgui.radio_button("high", self.export_quality == "high"):
                    self.export_quality = "high"
                imgui.same_line()
                if imgui.radio_button("medium", self.export_quality == "medium"):
                    self.export_quality = "medium"
                imgui.same_line()
                if imgui.radio_button("low", self.export_quality == "low"):
                    self.export_quality = "low"

            if self.export_animation:
                duration = (animation_range[1] - animation_range[0] + 1) / self.playback_fps
                # Compute exact number of frames if playback fps is an exact multiple of export fps.
                if np.fmod(self.playback_fps, self.export_fps) < 0.1:
                    playback_count = int(np.round(self.playback_fps / self.export_fps))
                    frames = (animation_range[1] - animation_range[0] + 1) // playback_count
                else:
                    frames = int(np.ceil(duration * self.export_fps))
            else:
                frames = int(np.ceil(duration * self.export_fps))

            imgui.spacing()
            if frames > 0:
                imgui.text(f"Duration: {duration:.2f}s ({frames} frames @ {self.export_fps:.2f}fps)")
            else:
                if self.export_animation:
                    imgui.text(f"Error: Animation range is empty")
                else:
                    imgui.text(f"Error: Duration is 0 seconds")
            imgui.spacing()

            # Draw a cancel and exit button on the same line using the available space
            button_width = (imgui.get_content_region_available()[0] - imgui.get_style().item_spacing[0]) * 0.5

            # Style the cancel with a grey color
            imgui.push_style_color(imgui.COLOR_BUTTON, 0.5, 0.5, 0.5, 1.0)
            imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.6, 0.6, 0.6, 1.0)
            imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.7, 0.7, 0.7, 1.0)

            if imgui.button("Cancel", width=button_width):
                imgui.close_current_popup()

            imgui.pop_style_color()
            imgui.pop_style_color()
            imgui.pop_style_color()

            imgui.same_line()

            if frames <= 0:
                imgui.push_style_var(imgui.STYLE_ALPHA, 0.2)

            if imgui.button("Export", button_width) and frames >= 0:
                imgui.close_current_popup()
                self.export_video(
                    os.path.join(
                        C.export_dir,
                        "videos",
                        f"{self.window.title}.{self.export_format}",
                    ),
                    animation=self.export_animation,
                    animation_range=self.export_animation_range,
                    duration=self.export_duration,
                    frame=self.scene.current_frame_id,
                    output_fps=self.export_fps,
                    rotate_camera=not self.export_animation or self.export_rotate_camera,
                    rotation_degrees=self.export_rotation_degrees,
                    scale_factor=self.export_scale_factor,
                    transparent=self.export_transparent,
                    quality=self.export_quality,
                )

            if frames <= 0:
                imgui.pop_style_var()

            imgui.end_popup()

    def gui_playback(self):
        """GUI to control playback settings."""
        imgui.set_next_window_position(50, 100 + self.window_size[1] * 0.7, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size(self.window_size[0] * 0.4, self.window_size[1] * 0.175, imgui.FIRST_USE_EVER)
        expanded, _ = imgui.begin("Playback", None)
        if expanded:
            u, run_animations = imgui.checkbox(
                "Run animations [{}]".format(self._shortcut_names[self._pause_key]),
                self.run_animations,
            )
            if u:
                self.toggle_animation(run_animations)

            # Plot FPS
            frametime_avg = np.mean(self._past_frametimes[self._past_frametimes > 0.0])
            fps_avg = 1 / frametime_avg
            ms_avg = frametime_avg * 1000.0
            ms_last = self._past_frametimes[-1] * 1000.0

            imgui.plot_lines(
                "Internal {:.1f} fps @ {:.2f} ms/frame [{:.2f}ms]".format(fps_avg, ms_avg, ms_last),
                array("f", (1.0 / self._past_frametimes).tolist()),
                scale_min=0,
                scale_max=100.0,
                graph_size=(100, round(20 * C.font_size / 13.0)),
            )

            _, self.playback_fps = imgui.drag_float(
                f"Playback fps",
                self.playback_fps,
                0.1,
                min_value=1.0,
                max_value=120.0,
                format="%.1f",
            )
            imgui.same_line(spacing=10)
            speedup = self.playback_fps / self.scene.fps
            imgui.text(f"({speedup:.2f}x speed)")

            # Sequence Control
            # For simplicity, we allow the global sequence slider to only go as far as the shortest known sequence.
            n_frames = self.scene.n_frames

            _, self.scene.current_frame_id = imgui.slider_int(
                "Frame##r_global_seq_control",
                self.scene.current_frame_id,
                min_value=0,
                max_value=n_frames - 1,
            )
            self.prevent_background_interactions()
        if imgui.collapsing_header("Advanced options")[0]:
            _, self.playback_without_skipping = imgui.checkbox(
                "Playback without skipping", self.playback_without_skipping
            )
        imgui.end()

    def gui_shortcuts(self):
        if self._show_shortcuts_window:
            imgui.set_next_window_position(self.window_size[0] * 0.6, 200, imgui.FIRST_USE_EVER)
            imgui.set_next_window_size(self.window_size[0] * 0.35, 350, imgui.FIRST_USE_EVER)
            expanded, self._show_shortcuts_window = imgui.begin("Keyboard shortcuts", self._show_shortcuts_window)
            if expanded:
                for k, v in SHORTCUTS.items():
                    imgui.bullet_text(f"{k:5} - {v}")
            imgui.end()

    def gui_inspect(self):
        """GUI to control playback settings."""
        if self.selected_mode == "inspect":
            imgui.set_next_window_position(self.window_size[0] * 0.6, 50, imgui.FIRST_USE_EVER)
            imgui.set_next_window_size(self.window_size[0] * 0.35, 140, imgui.FIRST_USE_EVER)
            expanded, _ = imgui.begin("Inspect", None)
            if expanded:
                if self.mmi is not None:
                    for k, v in zip(self.mmi._fields, self.mmi):
                        imgui.text("{}: {}".format(k, v))

                self.prevent_background_interactions()
            imgui.end()

    def gui_go_to_frame(self):
        if self._go_to_frame_popup_open:
            imgui.open_popup("Go to frame##go-to-frame-popup")
            self._go_to_frame_string = str(self.scene.current_frame_id)

        imgui.set_next_window_size(300, 0)
        if imgui.begin_popup_modal(
            "Go to frame##go-to-frame-popup",
            flags=imgui.WINDOW_NO_RESIZE
            | imgui.WINDOW_NO_MOVE
            | imgui.WINDOW_NO_TITLE_BAR
            | imgui.WINDOW_NO_SAVED_SETTINGS,
        )[0]:
            if self._go_to_frame_popup_open:
                imgui.set_keyboard_focus_here()
                u, self._go_to_frame_string = imgui.input_text(
                    "Go to frame",
                    self._go_to_frame_string,
                    64,
                    imgui.INPUT_TEXT_CHARS_DECIMAL
                    | imgui.INPUT_TEXT_ENTER_RETURNS_TRUE
                    | imgui.INPUT_TEXT_AUTO_SELECT_ALL,
                )
                if u:
                    try:
                        frame_id = int(self._go_to_frame_string)
                    except:
                        frame_id = -1
                        pass
                    if frame_id >= 0:
                        self.scene.current_frame_id = frame_id
                    self._go_to_frame_popup_open = False
                    imgui.close_current_popup()
            else:
                imgui.close_current_popup()
            imgui.end_popup()

    def gui_screenshot(self):
        if self._screenshot_popup_just_opened:
            self._screenshot_popup_just_opened = False
            self._screenshot_popup_open = True
            self.screenshot_name = None
            self._modal_focus_count = 2
            self.toggle_animation(False)
            imgui.open_popup("Screenshot##screenshot-popup")

        imgui.set_next_window_size(250, 0)
        if imgui.begin_popup_modal(
            "Screenshot##screenshot-popup",
            flags=imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SAVED_SETTINGS,
        )[0]:
            if self._screenshot_popup_open:
                _, self.screenshot_transparent = imgui.checkbox("Transparent background", self.screenshot_transparent)
                if self.screenshot_name is None:
                    self.screenshot_name = "frame_{:0>6}.png".format(self.scene.current_frame_id)

                # HACK: we need to set the focus twice when the modal is first opened for it to take effect
                if self._modal_focus_count > 0:
                    self._modal_focus_count -= 1
                    imgui.set_keyboard_focus_here()
                _, self.screenshot_name = imgui.input_text(
                    "File name",
                    self.screenshot_name,
                    64,
                    imgui.INPUT_TEXT_AUTO_SELECT_ALL,
                )
                imgui.spacing()

                button_width = (imgui.get_content_region_available()[0] - imgui.get_style().item_spacing[0]) * 0.5

                # Style the cancel with a grey color
                imgui.push_style_color(imgui.COLOR_BUTTON, 0.5, 0.5, 0.5, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.6, 0.6, 0.6, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.7, 0.7, 0.7, 1.0)

                if imgui.button("cancel", width=button_width):
                    imgui.close_current_popup()
                    self._screenshot_popup_open = False

                imgui.pop_style_color()
                imgui.pop_style_color()
                imgui.pop_style_color()

                imgui.same_line()
                if imgui.button("save", button_width):
                    if self.screenshot_name:
                        self.take_screenshot(self.screenshot_name, self.screenshot_transparent)
                    imgui.close_current_popup()
                    self._screenshot_popup_open = False

            else:
                imgui.close_current_popup()
            imgui.end_popup()

    def gui_export_usd(self):
        if self._export_usd_popup_just_opened:
            self._export_usd_popup_just_opened = False
            self._export_usd_popup_open = True
            self.export_usd_name = None
            self._modal_focus_count = 2
            self.toggle_animation(False)
            imgui.open_popup("Export USD##export-usd-popup")

        imgui.set_next_window_size(570, 0)
        if imgui.begin_popup_modal(
            "Export USD##export-usd-popup",
            flags=imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SAVED_SETTINGS,
        )[0]:
            if self._export_usd_popup_open:
                # Export selection tree.
                def tree(nodes):
                    # Nodes GUI
                    for r in nodes:
                        # Skip nodes that shouldn't appear in the hierarchy.
                        if not r.show_in_hierarchy:
                            continue

                        # Visibility
                        curr_enabled = r.export_usd_enabled
                        if not curr_enabled:
                            imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 1.0, 1.0, 0.4)

                        # Title
                        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 2))

                        flags = imgui.TREE_NODE_OPEN_ON_ARROW | imgui.TREE_NODE_FRAME_PADDING
                        if r.export_usd_expanded:
                            flags |= imgui.TREE_NODE_DEFAULT_OPEN
                        if not any(c.show_in_hierarchy for c in r.nodes):
                            flags |= imgui.TREE_NODE_LEAF
                        r.export_usd_expanded = imgui.tree_node(
                            "{} {}##tree_node_{}".format(r.icon, r.name, r.unique_name), flags
                        )

                        imgui.pop_style_var()

                        if r != self:
                            # Aligns checkbox to the right side of the window
                            # https://github.com/ocornut/imgui/issues/196
                            imgui.same_line(position=imgui.get_window_content_region_max().x - 25)
                            eu, enabled = imgui.checkbox("##enabled_r_{}".format(r.unique_name), r.export_usd_enabled)
                            if eu:
                                r.export_usd_enabled = enabled

                        if r.export_usd_expanded:
                            # Recursively render children nodes
                            tree(r.nodes)
                            imgui.tree_pop()

                        if not curr_enabled:
                            imgui.pop_style_color(1)

                imgui.begin_child(
                    "export_select", height=300, border=True, flags=imgui.WINDOW_ALWAYS_VERTICAL_SCROLLBAR
                )
                tree(self.scene.nodes)
                imgui.end_child()

                if self.export_usd_name is None:
                    self.export_usd_name = "scene"

                # HACK: we need to set the focus twice when the modal is first opened for it to take effect.
                if self._modal_focus_count > 0:
                    self._modal_focus_count -= 1
                    imgui.set_keyboard_focus_here()
                _, self.export_usd_name = imgui.input_text(
                    "File name",
                    self.export_usd_name,
                    64,
                    imgui.INPUT_TEXT_AUTO_SELECT_ALL,
                )

                _, self.export_usd_directory = imgui.checkbox(
                    "Export as directory with textures", self.export_usd_directory
                )

                imgui.spacing()

                button_width = (imgui.get_content_region_available()[0] - imgui.get_style().item_spacing[0]) * 0.5

                # Style the cancel with a grey color
                imgui.push_style_color(imgui.COLOR_BUTTON, 0.5, 0.5, 0.5, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.6, 0.6, 0.6, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.7, 0.7, 0.7, 1.0)

                if imgui.button("cancel", width=button_width):
                    imgui.close_current_popup()
                    self._export_usd_popup_open = False

                imgui.pop_style_color()
                imgui.pop_style_color()
                imgui.pop_style_color()

                imgui.same_line()
                if imgui.button("save", button_width):
                    if self.export_usd_name:
                        self.export_usd(
                            os.path.join(C.export_dir, "usd", f"{self.export_usd_name}"),
                            self.export_usd_directory,
                            False,
                            False,
                        )
                    imgui.close_current_popup()
                    self._export_usd_popup_open = False

            else:
                imgui.close_current_popup()
            imgui.end_popup()

    def gui_exit(self):
        if self._exit_popup_open:
            imgui.open_popup("Exit##exit-popup")

        if imgui.begin_popup_modal(
            "Exit##exit-popup", flags=imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SAVED_SETTINGS
        )[0]:
            if self._exit_popup_open:
                imgui.text("Are you sure you want to exit?")
                imgui.spacing()

                # Draw a cancel and exit button on the same line using the available space
                button_width = (imgui.get_content_region_available()[0] - imgui.get_style().item_spacing[0]) * 0.5

                # Style the cancel with a grey color
                imgui.push_style_color(imgui.COLOR_BUTTON, 0.5, 0.5, 0.5, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.6, 0.6, 0.6, 1.0)
                imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.7, 0.7, 0.7, 1.0)

                if imgui.button("cancel", width=button_width):
                    imgui.close_current_popup()
                    self._exit_popup_open = False

                imgui.pop_style_color()
                imgui.pop_style_color()
                imgui.pop_style_color()

                imgui.same_line()
                if imgui.button("exit", button_width):
                    self.window.close()
            else:
                imgui.close_current_popup()
            imgui.end_popup()

    def center_view_on_selection(self):
        self.center_view_on_node(self.scene.selected_object, with_animation=True)

    def center_view_on_node(self, node, with_animation=False):
        if isinstance(node, Node):
            self.reset_camera()
            forward = self.scene.camera.forward
            bounds = node.current_bounds
            diag = np.linalg.norm(bounds[:, 0] - bounds[:, 1])
            dist = max(0.01, diag * 1.3)

            target = bounds.mean(-1)
            position = target - forward * dist
            if with_animation:
                self.scene.camera.move_with_animation(position, target, 0.25)
            else:
                self.scene.camera.position = position
                self.scene.camera.target = target



# ---- bridge
# Builds the viewer and its scene once, then each frame copies STATE in, runs Viewer.gui and copies back.

DIALOGS = ("none", "export_video", "screenshot", "export_usd", "exit", "go_to_frame")
VIEWPORT_MODES = ("single", "split_v", "split_h", "split_vh")
LIGHT_MODES = ("default", "dark", "diffuse")
_app = {}


def _build():
    viewer = Viewer()
    n = 120
    layer = SMPLLayer(model_type="smpl", gender="neutral")
    walking = SMPLSequence(_walk_poses(n), layer, trans=_walk_trans(n), name="Walking")
    bunny_v, bunny_f = _bunny()
    bunny = Meshes(bunny_v, bunny_f, name="Stanford Bunny", color=(0.62, 0.62, 0.62, 1.0), flat_shading=True)
    lidar = PointClouds(_lidar(n), name="LiDAR Sweep", point_size=8.0, color=(0.1, 0.5, 0.9, 1.0))
    garden = GaussianSplats(*_splats(4096), name="Garden")
    base = list(viewer.scene.nodes)
    viewer.scene.add(walking, bunny, lidar, garden)
    viewer.export_animation_range[-1] = viewer.scene.n_frames - 1          # as Viewer.run does
    _app.update(viewer=viewer, base=base, catalog={o.name: o for o in (walking, bunny, lidar, garden)})
    return viewer


def _find(viewer, name):
    for v in viewer.viewports:
        if v.camera.name == name:
            return v.camera
    for node in [viewer.scene] + viewer.scene.collect_nodes(req_is_active=False):
        if node.name == name and node.show_in_hierarchy:
            return node
    return None


def _dialog(viewer):
    """Which of the viewer's dialogs is open: Export Video by ImGui's popup stack, the others by their flags."""
    if imgui.is_popup_open("Export Video"):
        return "export_video"
    for name, flag in (("screenshot", "_screenshot_popup_open"), ("export_usd", "_export_usd_popup_open"),
                       ("exit", "_exit_popup_open"), ("go_to_frame", "_go_to_frame_popup_open")):
        if getattr(viewer, flag):
            return name
    return "none"


def _settings(viewer):
    scene = viewer.scene
    selected = scene.gui_selected_object
    return {
        "selected": selected.name if selected is not None else "",
        "mode": getattr(selected, "selected_mode", None),
        "viewport_mode": viewer.viewport_mode,
        "light_mode": scene.light_mode,
        "frame": int(scene.current_frame_id),
        "playback_fps": float(viewer.playback_fps),
        "run_animations": bool(viewer.run_animations),
        "viewer_mode": viewer.selected_mode,
        "show_shortcuts": bool(viewer._show_shortcuts_window),
        "render_gui": bool(viewer.render_gui),
        "dialog": _dialog(viewer),
    }


def draw():
    imgui.get_io().config_cursor_blink = False             # a focused text field draws the same in every frame
    viewer = _app.get("viewer") or _build()
    scene = viewer.scene
    viewer.custom_font = scene.custom_font = FONT.get("custom")

    names = [o for o in dict.fromkeys(STATE["objects"]) if o in _app["catalog"]]
    scene.nodes = _app["base"] + [_app["catalog"][o] for o in names]
    mode = STATE["viewport_mode"]
    viewer.viewport_mode = mode if mode in VIEWPORT_MODES else "single"
    if STATE["light_mode"] in LIGHT_MODES and STATE["light_mode"] != scene.light_mode:
        scene.light_mode = STATE["light_mode"]
    scene.current_frame_id = max(0, int(STATE["frame"]))
    viewer.playback_fps = max(1.0, float(STATE["playback_fps"]))
    viewer.run_animations = bool(STATE["run_animations"])
    viewer.selected_mode = "inspect" if STATE["viewer_mode"] == "inspect" else "view"
    viewer._show_shortcuts_window = bool(STATE["show_shortcuts"])
    viewer.render_gui = bool(STATE["render_gui"])
    fps = max(1.0, float(STATE["fps"]))
    viewer._past_frametimes = (1.0 + 0.04 * np.sin(np.arange(60) * 0.7)) / fps

    selected = _find(viewer, STATE["selected"])
    scene.selected_object = scene.gui_selected_object = selected
    if selected is not None and hasattr(selected, "gui_modes"):
        selected.selected_mode = STATE["mode"] if STATE["mode"] in selected.gui_modes else "view"
        if isinstance(selected, SMPLSequence):
            j = int(STATE["edit_joint"])
            selected._edit_joint = j if 0 <= j < 24 else None
    viewer.mmi = None
    if viewer.selected_mode == "inspect" and "Walking" in names:
        mesh = _app["catalog"]["Walking"].mesh_seq
        viewer.mmi = MeshMouseIntersection(mesh.name, 0, 9120, 4571, np.array([0.112, 0.384, 0.536]),
                                           np.array([0.112, 0.364, 0.032]), np.array([0.21, 0.47, 0.32]))

    # A dialog opens the way its menu entry opens it. A window that appears takes the focus and closes an open
    # modal, so one that is wanted and not open is opened again.
    dialog = STATE["dialog"] if STATE["dialog"] in DIALOGS else "none"
    if dialog == "screenshot" and not imgui.is_popup_open("Screenshot##screenshot-popup"):
        viewer._screenshot_popup_just_opened = True
    viewer._screenshot_popup_open = viewer._screenshot_popup_open and dialog == "screenshot"
    if dialog == "export_usd" and not imgui.is_popup_open("Export USD##export-usd-popup"):
        viewer._export_usd_popup_just_opened = True
    viewer._export_usd_popup_open = viewer._export_usd_popup_open and dialog == "export_usd"
    viewer._exit_popup_open = dialog == "exit"
    viewer._go_to_frame_popup_open = dialog == "go_to_frame"
    video_was_open = imgui.is_popup_open("Export Video")
    if dialog != "export_video" and video_was_open:
        if imgui.begin_popup_modal("Export Video")[0]:
            imgui.close_current_popup()
            imgui.end_popup()
        video_was_open = False

    before = _settings(viewer)
    viewer.gui()                                            # the original
    after = _settings(viewer)

    if dialog == "export_video" and not video_was_open and not imgui.is_popup_open("Export Video"):
        imgui.open_popup("Export Video")                   # File > Save as video..
        after["dialog"] = before["dialog"] = "export_video"
    for key, value in after.items():
        if value != before[key]:
            STATE[key] = value
