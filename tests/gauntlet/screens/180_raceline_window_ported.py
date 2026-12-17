"""Raceline Window: the comparison viewer of vehicle_3d, for racelines solved on nonplanar road surfaces.

Ported from https://github.com/thomasfork/Nonplanar-Vehicle-Control at 8cb0ee5,
src/vehicle_3d/visualization/raceline_window.py, window.py and utils.py.
Copyright (c) 2023 Thomas Fork. MIT licence: the text is in the LICENSE beside this file.
"""
from typing import Dict, Tuple, List, Callable, Optional, Union
from enum import Enum
from dataclasses import asdict, dataclass, field
import math

import numpy as np

import meltygui_imgui as imgui

TITLE = "Raceline Window"
SIZE = (1920, 1080)         # Window.window_width, Window.window_height
STATE = {
    "racelines": 4,                     # how many solved racelines are compared
    "running": True,                    # Play
    "reverse": False,                   # Reverse
    "animation_t": 4.2,                 # the Time slider, in seconds
    "animation_t_scale": 1.0,           # the Speed slider
    "camera_follow": True,              # Camera Follow: shows the raceline and follow mode pickers
    "selected_raceline_index": 0,
    "camera_follow_mode": 0,            # Vehicle, Velocity, Surface or Global View
    "plot_vars": [1, 2, 3, 4],          # what each of the four traces plots, an index into the variables
    "hidden_racelines": ["Planar Kin. Bicycle"],
    "ground_plane_height": 0.0,
    "show_surface": True,
}

FONTS = {"body": ("sans", 18), "big": ("sans", 32)}     # DejaVuSans at 18 and 32 px in the original
FONT = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data.


class Renderable:
    """An OpenGL object of the scene: the bridge paints the ones that are shown."""

    def __init__(self, kind='', label=None):
        self.kind = kind
        self.label = label

    def draw(self):
        pass

    def update_pose(self, mat=None):
        self.mat = mat


class UBOObject:
    pass


class Skybox(Renderable):
    def __init__(self):
        super().__init__('skybox')


class GroundPlane(Renderable):
    def __init__(self, ubo):
        super().__init__('ground')


class VertexObject(Renderable):
    pass


@dataclass
class Position:
    xi: float = 0.
    xj: float = 0.
    xk: float = 0.

    def to_vec(self):
        return np.array([self.xi, self.xj, self.xk])

    def from_vec(self, vec):
        self.xi, self.xj, self.xk = vec


@dataclass
class OrientationQuaternion:
    qi: float = 0.
    qj: float = 0.
    qk: float = 0.
    qr: float = 1.

    def from_vec(self, vec):
        self.qi, self.qj, self.qk, self.qr = vec

    def normalize(self):
        n = math.sqrt(self.qi**2 + self.qj**2 + self.qk**2 + self.qr**2)
        self.qi, self.qj, self.qk, self.qr = self.qi / n, self.qj / n, self.qk / n, self.qr / n

    def e3(self):
        return np.array([2*(self.qi*self.qk + self.qj*self.qr), 2*(self.qj*self.qk - self.qi*self.qr),
                         1 - 2*self.qi**2 - 2*self.qj**2])


@dataclass
class ParametricPosition:
    s: float = 0.
    y: float = 0.
    n: float = 0.


@dataclass
class BodyLinearVelocity:
    v1: float = 0.
    v2: float = 0.
    v3: float = 0.

    def mag(self):
        return np.sqrt(self.v1**2 + self.v2**2 + self.v3**2)

    def signed_mag(self):
        return self.mag() * np.sign(self.v1)


@dataclass
class BodyAngularVelocity:
    w1: float = 0.
    w2: float = 0.
    w3: float = 0.


@dataclass
class BodyLinearAcceleration:
    a1: float = 0.
    a2: float = 0.
    a3: float = 0.


@dataclass
class BodyForce:
    f1: float = 0.
    f2: float = 0.
    f3: float = 0.


@dataclass
class BodyMoment:
    k1: float = 0.
    k2: float = 0.
    k3: float = 0.


@dataclass
class BaseVehicleActuation:
    a: float = 0.
    b: float = 0.
    y: float = 0.


@dataclass
class TireState:
    N: float = 0.
    T: float = 0.
    Fx: float = 0.
    y: float = 0.
    s: float = 0.
    a: float = 0.
    c: float = 0.
    w: float = 0.
    th: float = 0.


@dataclass
class BaseBodyState:
    t: float = 0.
    p: ParametricPosition = None
    vb: BodyLinearVelocity = None
    wb: BodyAngularVelocity = None
    ab: BodyLinearAcceleration = None
    x: Position = None
    q: OrientationQuaternion = None


@dataclass
class BaseTangentBodyState(BaseBodyState):
    ths: float = 0.


@dataclass
class PointState(BaseBodyState):
    u: BodyLinearAcceleration = None


@dataclass
class BaseVehicleState(BaseBodyState):
    u: BaseVehicleActuation = None
    Fg: BodyForce = None
    Fd: BodyForce = None
    Kd: BodyMoment = None
    tfr: TireState = None
    tfl: TireState = None
    trr: TireState = None
    trl: TireState = None


@dataclass
class TangentVehicleState(BaseVehicleState, BaseTangentBodyState):
    pass


# The tube_turn surface, seen from above: a centreline that bends through a hairpin, 10 m wide (y from -10 to 0)
S_KNOTS = [0, 45, 90, 150, 195, 240]
K_KNOTS = [0.0, 0.0, 1 / 30, 1 / 30, 0.0, 0.0]
S = np.arange(0.0, 241.0, 1.0)
HEADING = np.concatenate([[0.0], np.cumsum(np.interp(S[1:] - 0.5, S_KNOTS, K_KNOTS))])
CENTER_X = np.concatenate([[0.0], np.cumsum(np.cos(HEADING[1:] - 0.5 * np.diff(HEADING)))])
CENTER_Y = np.concatenate([[0.0], np.cumsum(np.sin(HEADING[1:] - 0.5 * np.diff(HEADING)))])


def surface_point(s, y):
    """Global x, y of the surface point at path length s and lateral offset y."""
    h = np.interp(s, S, HEADING)
    return np.interp(s, S, CENTER_X) - y * np.sin(h), np.interp(s, S, CENTER_Y) + y * np.cos(h)


class Surface:
    """The tube_turn surface (built_in_surfaces.py): open, so the animation does not loop."""
    periodic = False
    view_center = np.array([60.0, 40.0, 0.0])
    view_scale = 120.0

    def triangulate(self, ubo):
        return VertexObject('surface')

    def triangulate_num_s(self):
        return 240


# label, colour, apex speed (m/s), apex offset (m), point mass or vehicle: the four models of raceline_comparison.py
RESULTS = [
    ('Point Mass', [0.6, 0.6, 0.6, 1.0], 23.4, -9.2, 'point'),
    ('Planar Kin. Bicycle', [0.5, 0.7, 0.8, 1.0], 17.9, -8.1, 'vehicle'),
    ('Kinematic Bicycle', [0.2, 0.2, 1.0, 1.0], 20.6, -8.6, 'vehicle'),
    ('Two Track Slip Input', [1.0, 0.2, 0.2, 1.0], 19.8, -8.4, 'vehicle'),
]


def _tire(normal, torque, fx, steer, slip, alpha):
    return TireState(N=normal, T=torque, Fx=fx, y=steer, s=slip, a=alpha, c=0.0, w=0.0, th=0.0)


def _states(v_apex, y_apex, kind):
    s = S
    v = v_apex + (40.0 - v_apex) * np.clip(np.abs(s - 122.0) / 75.0, 0.0, 1.0) ** 1.6
    y = -5.0 + (y_apex + 5.0) * np.exp(-((s - 122.0) / 38.0) ** 2) + 3.4 * np.exp(-((s - 62.0) / 18.0) ** 2) \
        + 3.0 * np.exp(-((s - 186.0) / 20.0) ** 2)
    t = np.concatenate([[0.0], np.cumsum(2.0 / (v[1:] + v[:-1]))])
    k = np.interp(s, S_KNOTS, K_KNOTS)
    a_long = np.gradient(v, t)
    xs, ys = surface_point(s, y)
    ths = np.gradient(y, s) * 0.9
    states = []
    for i in range(len(s)):
        h = HEADING[i] + ths[i]
        common = dict(
            t=float(t[i]),
            p=ParametricPosition(float(s[i]), float(y[i]), 0.0),
            vb=BodyLinearVelocity(float(v[i]), float(0.4 * v[i] * ths[i]), 0.0),
            wb=BodyAngularVelocity(0.0, 0.0, float(v[i] * k[i])),
            ab=BodyLinearAcceleration(float(a_long[i]), float(v[i] ** 2 * k[i]), 0.0),
            x=Position(float(xs[i]), float(ys[i]), float(-0.35 * y[i])),
            q=OrientationQuaternion(0.0, 0.0, math.sin(h / 2), math.cos(h / 2)),
        )
        if kind == 'point':
            state = PointState(**common)
            state.u = state.ab
        else:
            lat = 1303 * v[i] ** 2 * k[i]
            steer = 3.02 * k[i] + 0.02 * ths[i]
            throttle = max(0.0, a_long[i] / 9.0)
            brake = max(0.0, -a_long[i] / 12.0)
            state = TangentVehicleState(
                ths=float(ths[i]),
                u=BaseVehicleActuation(float(throttle), float(brake), float(steer)),
                Fg=BodyForce(0.0, 0.0, -12782.4),
                Fd=BodyForce(float(-0.42 * v[i] ** 2), 0.0, float(-0.9 * v[i] ** 2)),
                Kd=BodyMoment(0.0, 0.0, 0.0),
                tfr=_tire(3195 - lat * 0.06, 0.0, float(-brake * 2400), float(steer), -0.01, -0.03),
                tfl=_tire(3195 + lat * 0.06, 0.0, float(-brake * 2400), float(steer), -0.01, -0.03),
                trr=_tire(3195 - lat * 0.05, float(throttle * 900), float(throttle * 2800), 0.0, 0.02, -0.02),
                trl=_tire(3195 + lat * 0.05, float(throttle * 900), float(throttle * 2800), 0.0, 0.02, -0.02),
                **common)
        states.append(state)
    return states


class OCPResults:
    """ocp_util.OCPResults: one solved raceline."""

    def __init__(self, label, color, states):
        self.label = label
        self.color = np.array(color)
        self.states = states
        self.time = states[-1].t

    def triangulate_instanced_trajectory(self, ubo, times, model, surf):
        return VertexObject('racers', self.label)

    def triangulate_trajectory(self, ubo, model, surf, v_max=None, v_min=None, n=1000):
        return VertexObject('raceline', self.label)


class Model:
    """A dynamics model: the visual assets it draws for its raceline."""

    def __init__(self, kind, label):
        self.kind = kind
        self.label = label

    def get_empty_state(self):
        return PointState() if self.kind == 'point' else TangentVehicleState()

    def generate_visual_assets(self, ubo):
        if self.kind == 'point':
            return {'Point': VertexObject('car', self.label), 'Accelerations': VertexObject('arrows', self.label)}
        return {
            'Car': VertexObject('car', self.label),
            'Collision Boundaries': VertexObject('outline', self.label),
            'Normal Forces': VertexObject('arrows', self.label),
            'Tire Forces': VertexObject('arrows', self.label),
        }


SOLVED = [OCPResults(label, color, _states(v, y, kind)) for label, color, v, y, kind in RESULTS]


# ---- original
# The application's interface code, as published.

def _get_u32_rgba(r:float, g:float, b:float, a:float) -> int:
    '''
    version of imgui.get_color_u32_rgba that does not cause
    program errors when called before a context is ready
    runs slower, so not useful otherwise.
    '''
    r = np.clip(r, 0., 1.)
    g = np.clip(g, 0., 1.)
    b = np.clip(b, 0., 1.)
    a = np.clip(a, 0., 1.)
    return int.from_bytes(
        int(a*255).to_bytes(1, 'big') + \
        int(b*255).to_bytes(1, 'big') + \
        int(g*255).to_bytes(1, 'big') + \
        int(r*255).to_bytes(1, 'big')
        ,
        'big'
    )

IMGUI_WHITE = _get_u32_rgba(1,1,1,1)
IMGUI_BLACK = _get_u32_rgba(0,0,0,1)
IMGUI_RED   = _get_u32_rgba(1,0,0,1)
IMGUI_GREEN = _get_u32_rgba(0,1,0,1)
IMGUI_BLUE  = _get_u32_rgba(0,0,1,1)
IMGUI_YELLOW= _get_u32_rgba(1,1,0,1)
IMGUI_PURPLE= _get_u32_rgba(1,0,1,1)
IMGUI_TEAL  = _get_u32_rgba(0,1,1,1)
IMGUI_DARK  = _get_u32_rgba(0.13725491, 0.20784314, 0.30980393, 0.7254902)

def get_cmap_rgba(v, v_min, v_max):
    ''' get RGBA color for the colormap to be used for vehicle speed on plots'''
    v_rel = (v - v_min) / (v_max - v_min)
    rgba = np.array([
        np.interp(v_rel, [0,0.5,1.0], [0,.8, 1]),
        np.interp(v_rel, [0,0.5,1.0], [0,.3, 1]),
        np.interp(v_rel, [0,0.5,1.0], [.5,.5,0]),
        np.ones(v_rel.shape)
    ]).T
    return rgba

def plot_multiline(
        time: List[np.ndarray],
        data: List[np.ndarray],
        current_time: List[float],
        current_data: List[float],
        colors: List[bytes],
        labels: List[str],
        title: str,
        t_min: float = None,
        t_max: float = None,
        y_min: float = None,
        y_max: float = None,
        size: Tuple[int, int] = (0,150),
        show_title: bool = True,
        show_tooltip: bool = True,
        tooltip_label: str = 't'):
    '''
    helper function to make multi-line plots in imgui
    '''

    if size[0] <= 0:
        size = (imgui.core.get_window_content_region_width(), size[1])
    draw_list = imgui.get_window_draw_list()

    org = imgui.core.get_window_position()
    off = imgui.core.get_cursor_pos()

    x0 = org.x + off.x - imgui.core.get_scroll_x()
    y0 = org.y + off.y - imgui.core.get_scroll_y()

    draw_list.add_rect_filled(
        x0,
        y0,
        x0+size[0],
        y0+size[1],
        IMGUI_DARK,
        5)

    if all(t is None for t in time) or all(y is None for y in data):
        return

    if t_min is None:
        t_min = min(tk.min() for tk in time if tk is not None)
    if t_max is None:
        t_max = max(tk.max() for tk in time if tk is not None)
    if y_min is None:
        y_min = min(yk.min() for yk in data if yk is not None)
    if y_max is None:
        y_max = max(yk.max() for yk in data if yk is not None)
    if t_max == t_min:
        t_max += 1e-6
        t_min -= 1e-6
    if y_max == y_min:
        y_max += 1e-6
        y_min -= 1e-6

    for t, line, color in zip(time, data, colors):
        if line is None or t is None:
            continue

        px = (t - t_min) / (t_max - t_min) * size[0] + x0
        py = (line - y_min) / (y_max - y_min)
        py = y0 + 1 + (size[1]-2) * (1 - py)

        draw_list.add_polyline(np.array([px,py]).T.tolist(), color)

    for t, line, color in zip(current_time, current_data, colors):
        if line is None:
            continue

        px = (t - t_min) / (t_max - t_min) * size[0] + x0
        py = (line - y_min) / (y_max - y_min)
        py = y0 + 1 + (size[1]-2) * (1 - py)

        draw_list.add_circle_filled(px, py, 5, color)


    imgui.begin_child(title, size[0], size[1]+18, border=True)
    imgui.end_child()

    if show_tooltip:
        if imgui.is_item_hovered():
            imgui.begin_tooltip()

            org = imgui.core.get_window_position()
            off = imgui.core.get_cursor_pos()
            tooltip_draw_list = imgui.get_window_draw_list()
            px = org.x + off.x+5
            py = org.y + off.y+2
            dy = 20

            mouse_pos = imgui.core.get_mouse_pos()
            t_tooltip = t_min + (t_max - t_min) * (mouse_pos.x - x0) / size[0]

            tooltip_draw_list.add_text(px + 5, py, IMGUI_WHITE,
                                       f'{tooltip_label} = {t_tooltip:0.2f}')
            py += dy

            no_tooltip_lines = 0
            for t, line, color, label in zip(time, data, colors, labels):
                if t_tooltip < t[0]:
                    continue
                if line is None or t is None:
                    continue
                if label is None:
                    continue

                idx = np.searchsorted(t, t_tooltip)

                if idx < len(line):
                    tooltip_draw_list.add_rect_filled(px, py+3 , px+30, py+15, color)
                    tooltip_draw_list.add_text(px+35, py, IMGUI_WHITE,
                                               f'({line[idx]:9.3f}) {label}')
                    py += dy

                    no_tooltip_lines += 1

            imgui.begin_child("region", 300, dy*(no_tooltip_lines+1), border=False)
            imgui.end_child()
            imgui.end_tooltip()

    draw_list.add_text(x0, y0, IMGUI_WHITE, f'{y_max:0.2f}')
    draw_list.add_text(x0, y0+size[1]-18, IMGUI_WHITE, f'{y_min:0.2f}')
    draw_list.add_line(x0, y0,x0+60, y0, IMGUI_WHITE)
    draw_list.add_line(x0, y0+size[1],x0+60, y0+size[1], IMGUI_WHITE)

    draw_list.add_text(x0, y0+size[1], IMGUI_WHITE, f'{t_min:0.2f}')
    draw_list.add_text(x0+size[0]-imgui.calc_text_size(f'{t_max:0.2f}')[0],
        y0+size[1], IMGUI_WHITE, f'{t_max:0.2f}')

    if show_title:
        draw_list.add_text(x0+102, y0+2, IMGUI_WHITE, str(title))


TRACE_LEN = 200
NUMBER_OF_TRACES = 6

class CameraFollowMode(Enum):
    ''' modes for camera follow '''
    VEHICLE = 'Vehicle View'
    VELOCITY = 'Velocity View'
    SURFACE = 'Surface View'
    GLOBAL = 'Global View'


class Window():
    '''
    class for creating a window using GLFW,
    adding objects to it to draw with OpenGL,
    and drawing a GUI using imgui

    Keyboard shortcuts:
      ESC: request a window close (Window.draw() returns false)
      SPACE: toggle showing the GUI
      R: toggle screen recording
    '''
    window = None
    window_open:bool = True
    window_height:int = 1080
    window_width:int = 1920
    show_imgui:bool = True
    _last_show_imgui_change: float = None # debounce toggling show via keyboard (space)
    imgui_width:int = 300
    impl = None
    should_close:bool = False

    ubo: UBOObject
    skybox: Skybox
    _window_read_pbo: int = None
    _recording_window: bool = False
    _last_record_window_change: float = None

    # camera follow variables
    camera_follow:bool = False
    _camera_follow_mode: int
    _camera_follow_modes: List[CameraFollowMode]
    _camera_follow_mode_labels: List[str]

    # mouse drag variables
    _mouse_drag_prev_delta: Tuple[int, int] = (0,0)
    _drag_mice:List[float] = [0,1,2]
    _drag_mouse:int = -1
    _drag_mouse_callbacks: List[Callable] = None

    window_objects: Dict[str, Tuple[bool, Renderable]]
    translucent_window_objects: Dict[str, Tuple[bool, Renderable]]

    # misc interal states
    ground_plane_height: float = 0

    # state history trace entries
    available_plot_getters: Optional[Dict[str, Callable[[BaseBodyState], float]]] = None
    available_plot_vars: Optional[Dict[str, np.ndarray]] = None
    available_abscissa_labels: List[str]
    selected_abscissa_vars: List[int]
    available_plot_labels: List[str]
    selected_plot_vars: List[int]

    def __init__(self,
            dom = None,
            obstacles = None,
            fullscreen = False,
            skybox = True,
            ground_plane=False):
        self.dom = dom
        self._fullscreen = fullscreen
        self.obstacles = obstacles

        self._camera_follow_modes = [e for e in CameraFollowMode]
        self._camera_follow_mode_labels = [e.value for e in CameraFollowMode]
        self._camera_follow_mode  = 0

        self.window_objects = {}
        self.translucent_window_objects = {}

        self._create_imgui_renderer()
        self.ubo = UBOObject()
        self._generate_default_objects(skybox, ground_plane)
        self._reset_camera()

    def add_object(self, name:str, obj: Renderable,
            show:bool = True,
            translucent: bool = False):
        ''' add an opengl style object to the window for drawing '''
        if translucent:
            assert name not in self.translucent_window_objects
            self.translucent_window_objects[name] = [show, obj]
        else:
            assert name not in self.window_objects
            self.window_objects[name] = [show, obj]

    def _create_imgui_renderer(self):
        self.imgui_font = FONT.get('body')
        self.big_imgui_font = FONT.get('big')

    def _generate_default_objects(self, skybox = True, ground_plane = True):
        if self.dom is not None:
            surf = self.dom.triangulate(self.ubo)
            self.add_object('Surface', surf)

        if self.obstacles is not None:
            V, I = join_vis([
                obs.triangulate_obstacle() for obs in self.obstacles
            ])
            obstacles = VertexObject(self.ubo, V, I)
            self.add_object('Obstacles', obstacles)
            V, I = join_vis([
                obs.triangulate_obstacle(lines=True) for obs in self.obstacles
            ])
            obstacle_outlines = VertexObject(self.ubo, V, I, lines=True)
            self.add_object('Obstacle Outlines', obstacle_outlines)

        self._add_skybox(show = skybox)
        self._add_ground_plane(show=ground_plane)

    def _add_skybox(self, show = True):
        ''' add a skybox to the window '''
        skybox = Skybox()

        self.add_object('Skybox', skybox, show=show)
        self.skybox = skybox

    def _add_ground_plane(self, show=True):
        ''' add a ground plane to the window '''
        ground_plane = GroundPlane(self.ubo)
        self.add_object('Ground Plane', ground_plane, show)

    def _draw_imgui(self):
        if self.imgui_font is not None:
            imgui.push_font(self.imgui_font)

        imgui.set_next_window_position(self.window_width - self.imgui_width, 0)
        imgui.set_next_window_size(self.imgui_width, self.window_height)

        expanded = imgui.begin("Vehicle Info", closable = False,
            flags = imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_SCROLLBAR)
        if expanded:
            self.draw_vehicle_info()

        imgui.end()
        self._draw_camera_menu()
        self.draw_extras()

        if self.imgui_font is not None:
            imgui.pop_font()

    def _reset_camera(self):
        self.free_camera_x = Position()
        self.free_camera_q = OrientationQuaternion()
        if self.dom is not None:
            self.free_camera_q.from_vec([0.5,0.3,0.3,0.7])
            self.free_camera_q.normalize()
            self.free_camera_x.from_vec(
                (self.dom.view_center + self.dom.view_scale * self.free_camera_q.e3())
            )
        self.camera_follow_x = Position(xk = 12)
        if self.dom is not None:
            self.camera_follow_x.xk = self.dom.view_scale / 10
        self.camera_follow_q = OrientationQuaternion()
        self.camera_follow_q.from_vec([-0.3,0.3,0.6,-0.6])
        self.camera_follow_q.normalize()


NUMBER_OF_TRACES = 4

class RacelineWindow(Window):
    '''
    the raceline window class
    '''
    dom: Surface

    selected_results_index: int = 0
    running: bool = True
    reverse: bool = False
    animation_t:float = 0
    animation_dt: float = 0
    animation_t0:float = -1
    animation_t_scale:float = 1

    camera_follow: bool = True

    t: np.ndarray
    available_plot_vars: Dict[str, List[np.ndarray]]
    available_abscissa_labels: List[str]
    selected_abscissa_vars: List[int]
    available_plot_labels: List[str]
    selected_plot_vars: List[int]

    raceline_objects: Dict[str, Tuple[bool, Dict[str, Tuple[bool, VertexObject]]]]
    selected_raceline_index: int = 0

    def __init__(self,
            surf: Surface,
            models: List[Model],
            results: List[OCPResults],
            obstacles = None,
            fullscreen:bool = False,
            skybox:bool = True,
            run:bool = True,
            instance_interval: float = 0.33):
        if not isinstance(models, list):
            models = [models]
        if not isinstance(results, list):
            results = [results]

        self.models = models
        self.model_states = [model.get_empty_state() for model in models]
        self.results = results

        self.raceline_objects = {}
        self._ensure_unique_result_labels()

        super().__init__(surf, obstacles, fullscreen, skybox)
        self._precompute_parameters()
        self._generate_raceline_objects(instance_interval)

        if run:
            self.run()

    def add_raceline_object(self, result_label: str, name, obj, show = True):
        ''' similar to add_object but creates a reference in self.raceline_objects '''
        if result_label not in self.raceline_objects:
            self.raceline_objects[result_label] = [True, {}]
        self.raceline_objects[result_label][1][name] = [show, obj]

    def _ensure_unique_result_labels(self):
        ''' make sure all results have unique labels'''
        used_labels = []
        for result in self.results:
            original_label = result.label
            k = 1
            while result.label in used_labels:
                result.label = original_label + f' ({k})'
                k += 1
            used_labels.append(result.label)

    def _precompute_parameters(self):

        self.available_plot_vars = {}
        # default fields to show first
        self.available_plot_vars['t'] = []
        self.available_plot_vars['v'] = []
        self.available_plot_vars['p.s'] = []
        self.available_plot_vars['p.y'] = []
        self.available_plot_vars['ths'] = []

        self.available_plot_vars['v'] = [np.array([state.vb.signed_mag()
            for state in result.states]) for result in self.results]

        def _add_plot_entries(state_dict: Dict[str, Union[dict, float]], label_prefix = ''):
            for label, item in state_dict.items():
                if isinstance(item, dict):
                    _add_plot_entries(
                        state_dict[label],
                        label_prefix = label_prefix + label + '.')
                else:
                    full_label = label_prefix + label
                    if full_label not in self.available_plot_vars:
                        self.available_plot_vars[full_label] = []

        for result in self.results:
            _add_plot_entries(asdict(result.states[0]))

        def _entry_data_getter(label:str):
            attrs = label.split('.')
            def getter(item):
                for attr in attrs:
                    item = getattr(item, attr)
                return item
            return getter

        def _populate_plot_entries(items: List[BaseBodyState]):
            for label, plot_items in self.available_plot_vars.items():
                if label == 'v':
                    continue
                getter = _entry_data_getter(label)
                try:
                    entry = np.array([getter(state) for state in items])

                    plot_items.append(entry)
                except AttributeError:
                    plot_items.append(None)

        for result in self.results:
            _populate_plot_entries(result.states)
        self.t = self.available_plot_vars['t']

        self.available_plot_labels = list(self.available_plot_vars.keys())
        self.selected_plot_vars = list(range(1, 1+NUMBER_OF_TRACES))

        self.available_abscissa_labels = list(self.available_plot_vars.keys())
        self.selected_abscissa_vars = [0] * NUMBER_OF_TRACES

        self.colors = [imgui.get_color_u32_rgba(*result.color) for result in self.results]
        self.labels = [result.label for result in self.results]
        self.show_raceline = [True] * len(self.labels)
        self.times  = [result.time for result in self.results]

        self.t_min = min(tk.min() for tk in self.t)
        self.t_max = max(tk.max() for tk in self.t)
        self.v_min = min(vk.min() for vk in self.available_plot_vars['v'])
        self.v_max = max(vk.max() for vk in self.available_plot_vars['v'])

    def _generate_raceline_objects(self, instance_interval:float = 1.0):
        for result, model in zip(self.results, self.models):

            racers = result.triangulate_instanced_trajectory(
                self.ubo,
                np.linspace(0, result.time, int(result.time/instance_interval)),
                model,
                self.dom
            )
            self.add_raceline_object(result.label, 'Racers', racers, show=False)

            raceline = result.triangulate_trajectory(
                self.ubo,
                model,
                self.dom,
                v_max = self.v_max,
                v_min = self.v_min,
                n = min(1000, self.dom.triangulate_num_s())
            )
            self.add_raceline_object(result.label, 'Raceline', raceline)

            for asset_label, asset in model.generate_visual_assets(self.ubo).items():
                self.add_raceline_object(result.label, asset_label, asset)

    def draw_vehicle_info(self):
        self._draw_comparison()

    def draw_extras(self):
        self._draw_colorbar()

    def _draw_colorbar(self):
        w = 50
        w_tot = w + 55
        top_pad = 50
        left_pad = 30
        h = self.window_height - top_pad*2

        draw_list = imgui.get_overlay_draw_list()
        C_array = get_cmap_rgba(np.flip(np.arange(h)), 0, h)

        for (C,py) in zip(C_array, range(top_pad, top_pad+h)):
            color = imgui.get_color_u32_rgba(*C)
            draw_list.add_line(left_pad, py, left_pad + w, py, color, thickness=1)

        n = 8

        draw_list.add_rect_filled(left_pad, top_pad-16, left_pad + 160, top_pad, IMGUI_WHITE)
        draw_list.add_text(left_pad +3, top_pad-16, IMGUI_BLACK, 'Vehicle Speed (m/s)')
        for v, py in zip(np.linspace(self.v_max, self.v_min, n), np.linspace(top_pad, top_pad+h, n)):
            draw_list.add_line(left_pad, py, left_pad + w_tot, py, IMGUI_BLACK, thickness=1)
            y_offset = -16 if v == self.v_min else 3
            draw_list.add_rect_filled(left_pad + w +3, py + y_offset, left_pad + w_tot, py + y_offset + 16, IMGUI_WHITE)
            draw_list.add_text(left_pad + w +3, py + y_offset, IMGUI_BLACK, f'{v:6.2f}')

    def _draw_comparison(self):
        imgui.columns(2)
        if imgui.radio_button("Play", self.running):
            self.running = not self.running
        imgui.next_column()
        if imgui.radio_button("Reverse", self.reverse):
            self.reverse = not self.reverse

        imgui.columns(1)

        _, self.animation_t  = imgui.slider_float('Time',self.animation_t, min_value = self.t_min, max_value = self.t_max)
        _, self.animation_t_scale = imgui.slider_float('Speed',self.animation_t_scale, min_value = 0.1, max_value = 10,flags=imgui.SLIDER_FLAGS_LOGARITHMIC)

        # draw legend
        dy = 20
        draw_list = imgui.get_window_draw_list()

        org = imgui.core.get_window_position()
        off = imgui.core.get_cursor_pos()

        px = org.x + off.x
        py = org.y + off.y

        for color, label, t in zip(self.colors, self.labels, self.times):
            draw_list.add_rect_filled(px, py+3 , px+30, py+15, color)
            if t is not None and label is not None:
                draw_list.add_text(px+35, py, IMGUI_WHITE, f'{label} ({t:0.2f}s)')
            else:
                draw_list.add_text(px+35, py, IMGUI_WHITE, f'{label}')
            py += dy

        imgui.set_cursor_screen_pos((px, py + dy))

        # draw time series info on raceline(s)
        org = imgui.core.get_window_position()
        off = imgui.core.get_cursor_pos()
        y0 = org.y + off.y
        plot_size = (0, int((self.window_height - y0)/NUMBER_OF_TRACES) - 52)

        generic_args = {
                'colors': self.colors,
                'labels': self.labels,
                'size': plot_size,
                'show_title': False
            }

        for k in range(NUMBER_OF_TRACES):
            imgui.columns(2)

            _, self.selected_abscissa_vars[k] = \
                imgui.combo(f'##trace_x {k+1}', self.selected_abscissa_vars[k], self.available_abscissa_labels)
            imgui.next_column()
            _, self.selected_plot_vars[k] = \
                imgui.combo(f'##trace {k+1}', self.selected_plot_vars[k], self.available_plot_labels)
            imgui.columns(1)

            abs_label = self.available_abscissa_labels[self.selected_abscissa_vars[k]]
            var_label = self.available_plot_labels[self.selected_plot_vars[k]]
            show_tooltip = abs_label in ['t', 'p.s']
            tooltip_label = 's' if abs_label == 'p.s' else 't'

            x = self.available_plot_vars[abs_label]
            y = self.available_plot_vars[var_label]

            current_x = [np.interp(self.animation_t, t, data) if data is not None else None for t, data in zip(self.t, x)]
            current_y = [np.interp(self.animation_t, t, data) if data is not None else None for t, data in zip(self.t, y)]

            plot_multiline(
                time = x,
                data = y,
                current_time=current_x,
                current_data=current_y,
                title = f'##trace plot {k}',
                show_tooltip = show_tooltip,
                tooltip_label = tooltip_label,
                **generic_args)

    def _draw_camera_menu(self):
        imgui.set_next_window_position(self.window_width - self.imgui_width - 200, 0)
        imgui.set_next_window_size(200, 0) # autosize y
        expanded, _ = imgui.begin("Camera Settings",
            closable = False)
        if expanded:
            if imgui.button("Reset Camera"):
                self._reset_camera()
            if imgui.radio_button('Camera Follow', self.camera_follow):
                self.camera_follow = not self.camera_follow
            if self.camera_follow:
                imgui.push_item_width(-1)
                if len(self.results) > 1:
                    _, self.selected_raceline_index = imgui.combo(
                        "##Selected Raceline", self.selected_raceline_index, self.labels)

                _, self._camera_follow_mode = imgui.combo(
                    "##Selected Follow Mode",
                    self._camera_follow_mode,
                    self._camera_follow_mode_labels)
                imgui.pop_item_width()

            imgui.separator()
            imgui.text('Hide / Show:')

            for label, (show, objects) in self.raceline_objects.items():
                if not show:
                    if imgui.radio_button('     ' + label, show):
                        show = not show
                        self.raceline_objects[label][0] = show

                else:
                    imgui.columns(2)
                    imgui.set_column_width(-1, 30)
                    if imgui.radio_button('##' + label, show):
                        show = not show
                        self.raceline_objects[label][0] = show

                    imgui.next_column()
                    expanded, _ = imgui.collapsing_header(label + '##header')
                    if expanded:
                        for name, (draw_obj, _) in objects.items():
                            if imgui.radio_button(name + '##' + label, draw_obj):
                                self.raceline_objects[label][1][name][0] = not draw_obj

                    imgui.columns(1)

            for label, (draw_obj, _) in self.window_objects.items():
                if imgui.radio_button(label, draw_obj):
                    self.window_objects[label][0] = not draw_obj
            for obj_name, (draw_obj, _) in self.translucent_window_objects.items():
                if imgui.radio_button(obj_name, draw_obj):
                    self.translucent_window_objects[obj_name][0] = not draw_obj

            imgui.separator()
            imgui.text('Ground Plane Offset:')
            changed, self.ground_plane_height  = imgui.input_float(
                '##Ground Plane Height',
                self.ground_plane_height)
            if changed:
                mat = np.eye(4,dtype=np.float32)
                mat[2,3] = self.ground_plane_height
                self.window_objects['Ground Plane'][1].update_pose(mat = mat)

        imgui.end()

# ---- bridge
# The 3D scene is OpenGL in the original (_draw_opengl): paint_scene stands in for it with a view from above,
# drawn with the draw list of the window the screen is drawn in.

windows = {}
windows_context = [None]


def _window(count):
    if windows_context[0] is not imgui.get_current_context():      # anew with each imgui context
        windows_context[0] = imgui.get_current_context()
        windows.clear()
    if count not in windows:
        results = SOLVED[:count]
        models = [Model(kind, label) for label, _, _, _, kind in RESULTS[:count]]
        windows[count] = RacelineWindow(Surface(), models, results, run=False)
    return windows[count]


def _rgba(r, g, b, a=1.0):
    return imgui.get_color_u32_rgba(r, g, b, a)


def paint_scene(win):
    draw_list = imgui.get_window_draw_list()
    w, h = SIZE
    if win.window_objects['Skybox'][0]:
        bands = 24
        for i in range(bands):
            f = i / (bands - 1)
            draw_list.add_rect_filled(0, h * i / bands, w, h * (i + 1) / bands,
                                      _rgba(0.45 + 0.37 * f, 0.66 + 0.22 * f, 0.9 + 0.04 * f))
    else:
        draw_list.add_rect_filled(0, 0, w, h, _rgba(0.0, 0.0, 0.0))
    if win.window_objects['Ground Plane'][0]:
        horizon = h * 0.42 - win.ground_plane_height * 4.0
        draw_list.add_rect_filled(0, horizon, w, h, _rgba(0.36, 0.42, 0.33))

    # fit the surface between the colour bar and the camera menu
    x0, x1, y0, y1 = 180.0, win.window_width - win.imgui_width - 240.0, 60.0, h - 60.0
    ex, ey = surface_point(np.concatenate([S, S]), np.concatenate([np.zeros_like(S), np.full_like(S, -10.0)]))
    scale = min((x1 - x0) / (ex.max() - ex.min()), (y1 - y0) / (ey.max() - ey.min()))
    cx, cy = (ex.max() + ex.min()) / 2, (ey.max() + ey.min()) / 2

    def to_screen(gx, gy):
        return (x0 + x1) / 2 + (gx - cx) * scale, (y0 + y1) / 2 - (gy - cy) * scale

    if win.window_objects['Surface'][0]:
        for i in range(0, len(S) - 2, 2):
            ax, ay = surface_point(S[i:i + 3:2], np.array([0.0, 0.0]))
            bx, by = surface_point(S[i:i + 3:2], np.array([-10.0, -10.0]))
            p = [to_screen(ax[0], ay[0]), to_screen(ax[1], ay[1]), to_screen(bx[1], by[1]), to_screen(bx[0], by[0])]
            shade = 0.55 + 0.08 * math.sin(i * 0.3)
            draw_list.add_quad_filled(*p[0], *p[1], *p[2], *p[3], _rgba(shade, shade, shade + 0.03))
        for edge in (0.0, -10.0):
            ex, ey = surface_point(S, np.full_like(S, edge))
            draw_list.add_polyline([to_screen(a, b) for a, b in zip(ex.tolist(), ey.tolist())], _rgba(0.25, 0.25, 0.25),
                                   0, 2.0)

    for result, color in zip(win.results, win.colors):
        show, objects = win.raceline_objects[result.label]
        if not show:
            continue
        xs = [state.x.xi for state in result.states]
        ys = [state.x.xj for state in result.states]
        v = np.array([state.vb.signed_mag() for state in result.states])
        speed = get_cmap_rgba(v, win.v_min, win.v_max)
        if objects['Raceline'][0]:
            for i in range(len(xs) - 1):
                draw_list.add_line(*to_screen(xs[i], ys[i]), *to_screen(xs[i + 1], ys[i + 1]),
                                   _rgba(*speed[i]), 3.0)
        t = np.clip(win.animation_t, 0, result.time)
        times = [state.t for state in result.states]
        cxs, cys = np.interp(t, times, xs), np.interp(t, times, ys)
        body = objects.get('Car', objects.get('Point'))
        if body is not None and body[0]:
            sx, sy = to_screen(cxs, cys)
            draw_list.add_circle_filled(sx, sy, 9, color)
            draw_list.add_circle(sx, sy, 9, _rgba(0, 0, 0), 16, 1.5)


def draw():
    count = max(1, min(len(SOLVED), int(STATE["racelines"])))
    win = _window(count)
    win.imgui_font = FONT.get('body')
    win.big_imgui_font = FONT.get('big')
    win.running = bool(STATE["running"])
    win.reverse = bool(STATE["reverse"])
    win.animation_t = min(max(float(STATE["animation_t"]), win.t_min), win.t_max)
    win.animation_t_scale = min(max(float(STATE["animation_t_scale"]), 0.1), 10.0)
    win.camera_follow = bool(STATE["camera_follow"])
    win.selected_raceline_index = max(0, min(count - 1, int(STATE["selected_raceline_index"])))
    win._camera_follow_mode = max(0, min(len(win._camera_follow_modes) - 1, int(STATE["camera_follow_mode"])))
    picks = list(STATE["plot_vars"])[:NUMBER_OF_TRACES]
    picks += list(range(1 + len(picks), 1 + NUMBER_OF_TRACES))
    win.selected_plot_vars = [max(0, min(len(win.available_plot_labels) - 1, int(i))) for i in picks]
    hidden = set(STATE["hidden_racelines"])
    for label in win.raceline_objects:
        win.raceline_objects[label][0] = label not in hidden
    win.ground_plane_height = float(STATE["ground_plane_height"])
    win.window_objects['Surface'][0] = bool(STATE["show_surface"])

    paint_scene(win)
    win._draw_imgui()                   # the original

    STATE["running"] = win.running
    STATE["reverse"] = win.reverse
    STATE["animation_t"] = win.animation_t
    STATE["animation_t_scale"] = win.animation_t_scale
    STATE["camera_follow"] = win.camera_follow
    STATE["selected_raceline_index"] = win.selected_raceline_index
    STATE["camera_follow_mode"] = win._camera_follow_mode
    STATE["plot_vars"] = list(win.selected_plot_vars)
    STATE["hidden_racelines"] = [label for label, (show, _) in win.raceline_objects.items() if not show]
    STATE["ground_plane_height"] = win.ground_plane_height
    STATE["show_surface"] = win.window_objects['Surface'][0]
