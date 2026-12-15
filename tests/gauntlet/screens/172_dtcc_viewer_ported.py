"""DTCC Viewer: the OpenGL viewer of the Digital Twin Cities Platform, for city models, meshes, point clouds, road
networks and rasters.

Ported from https://github.com/dtcc-platform/dtcc-viewer at 234f0c6, src/dtcc_viewer/opengl/gui.py and
src/dtcc_viewer/opengl/parameters.py.
Copyright (c) 2020 by the authors as listed in README.md (Jens Olsson). MIT licence: the text is in the LICENSE
beside this file.
"""
from abc import ABC, abstractmethod
from enum import IntEnum

import numpy as np

import meltygui_imgui as imgui

TITLE = "DTCC Viewer"
SIZE = (1200, 800)          # Window(1200, 800), as the package's examples open it
STATE = {
    "objects": ["Buildings", "Point cloud", "Road network", "Orthophoto"],   # of Buildings, Terrain, Point cloud,
                                                                         # Road network, Elevation, Orthophoto
    "appearance_open": True,        # the Appearance header of the Controls window
    "model_open": True,             # the Model header
    "open_objects": ["Buildings", "Orthophoto"],    # the objects whose header is open
    "help_open": False,             # the Help header of the Properties window
    "data_open": True,              # the Data header
    "projection": "perspective",    # perspective or orthographic
    "view": "perspective",          # perspective, top, front, back, left or right
    "display_mode": "wireshaded",   # wireframe, ambient, diffuse, wireshaded, shadows_static, ...
    "clip_x": 1.0,                  # the clipping planes, -1 to 1
    "clip_y": 1.0,
    "clip_z": 0.4,
    "show_grid": True,
    "show_axes": False,
    "show_north": True,
    "picked": 1043,                 # the id of the building picked in the view, -1 for none
    "fps": 58,
}

# ---- stand-ins
# What the application gets from outside, as fixed sample data.


class Shading(IntEnum):
    WIREFRAME = 0
    AMBIENT = 1
    DIFFUSE = 2
    WIRESHADED = 3
    SHADOWS_STATIC = 4
    SHADOWS_DYNAMIC = 5
    PICKING = 6


class ColorMaps(IntEnum):
    TURBO = 0
    INFERNO = 1
    BLACKBODY = 2
    RAINBOW = 3
    VIRIDIS = 4


class RasterType(IntEnum):
    Data = 0
    RGB = 1
    RGBA = 2


class CameraProjection(IntEnum):
    PERSPECTIVE = 0
    ORTHOGRAPHIC = 1


class CameraView(IntEnum):
    PERSPECTIVE = 0
    TOP = 1
    FRONT = 2
    BACK = 3
    LEFT = 4
    RIGHT = 5


def invert_color(color):
    """Invert the color."""
    inv_color = [1 - color[0], 1 - color[1], 1 - color[2], 1]
    return inv_color


class _Vec2:
    def __init__(self, x, y):
        self.x, self.y = x, y


class _RendererIO:
    display_size = _Vec2(1200, 800)


class GlfwRenderer:
    """pyimgui's GLFW integration: it feeds the window's input to ImGui and draws its output."""

    io = _RendererIO()

    def process_inputs(self):
        pass


def _range(values):
    return {key: [float(lo), float(hi)] for key, (lo, hi) in values.items()}


class GlMesh:
    """A mesh on the GPU: its counts and the parameters its GUI edits."""

    def __init__(self, name, n_vertices, n_faces, data):
        self.name = name
        self.n_vertices = n_vertices
        self.n_faces = n_faces
        self.guip = GuiParametersMesh(name, dict.fromkeys(data), _range(data))


class GlPoints:
    def __init__(self, name, n_points, n_sides, data):
        self.name = name
        self.n_points = n_points
        self.n_sides = n_sides
        self.guip = GuiParametersPC(name, dict.fromkeys(data), _range(data))


class GlLines:
    def __init__(self, name, n_vertices, n_lines, data):
        self.name = name
        self.n_vertices = n_vertices
        self.n_lines = n_lines
        self.guip = GuiParametersLines(name, dict.fromkeys(data), _range(data))


class GlRaster:
    def __init__(self, name, data, type):
        self.name = name
        self.data = data
        self.type = type
        self.data_min = np.min(self.data)
        self.data_max = np.max(self.data)
        self.data_std = np.std(self.data)
        self.data_mean = np.mean(self.data)
        self.data_range = self.data_max - self.data_min
        self.guip = GuiParametersRaster(name, self.type)


class GlModel:
    """The model: every object of the scene, and the model's own GUI parameters."""

    def __init__(self, gl_objects):
        self.gl_objects = gl_objects
        self.guip = GuiParametersModel("Model", shading=Shading.WIRESHADED)

    def filter_gl_type(self, gl_type):
        """Filter the gl_objects list by type."""
        if gl_type == GlMesh:
            return [mesh for mesh in self.gl_objects if isinstance(mesh, GlMesh)]
        elif gl_type == GlPoints:
            return [pc for pc in self.gl_objects if isinstance(pc, GlPoints)]
        elif gl_type == GlLines:
            return [lss for lss in self.gl_objects if isinstance(lss, GlLines)]
        elif gl_type == GlRaster:
            return [rst for rst in self.gl_objects if isinstance(rst, GlRaster)]


def _elevation():
    """A 2 m digital elevation model of 256 x 256 cells, in metres above sea level."""
    y, x = np.mgrid[0:256, 0:256].astype(np.float32)
    return (12.0 + 9.0 * np.sin(x / 41.0) * np.cos(y / 57.0) + 0.04 * y).astype(np.float32)


def _orthophoto():
    y, x = np.mgrid[0:200, 0:300]
    rgb = np.stack([(x * 7 + y * 3) % 256, (x * 5 + y * 11) % 256, (x * 13 + y * 2) % 256], -1)
    return rgb.astype(np.uint8)


def _objects():
    """The Lindholmen district of Gothenburg: buildings, terrain, a LiDAR survey, roads and two rasters."""
    xyz = {"Vertex Z": (0.0, 61.8), "Vertex X": (-612.4, 598.1), "Vertex Y": (-487.9, 503.3)}
    return [
        GlMesh("Buildings", 48312, 31108,
               {"Height": (3.2, 58.7), "Ground height": (0.4, 17.9), "Footprint area": (8.1, 6213.4), **xyz}),
        GlMesh("Terrain", 82944, 165888, {"Vertex Z": (0.0, 24.6), "Vertex X": xyz["Vertex X"],
                                          "Vertex Y": xyz["Vertex Y"]}),
        GlPoints("Point cloud", 1284551, 6,
                 {"Classification": (1, 9), "Intensity": (0, 255), "Return number": (1, 4), **xyz}),
        GlLines("Road network", 9415, 8873, {"Road type": (1, 7), "Speed limit": (20, 70), **xyz}),
        GlRaster("Elevation", _elevation(), RasterType.Data),
        GlRaster("Orthophoto", _orthophoto(), RasterType.RGB),
    ]


# What picking a building reads from the city model: face and vertex count, size, and the building's attributes.
BUILDINGS = {
    1043: (14, 28, 31.64, {"uuid": "b5f2c1e0-7d4a-4c1b-9a8e-3f2d1c0b9e7a", "height": 22.4, "ground_height": 3.1,
                           "floors": 7, "use": "Residential", "year": 2012}),
    2208: (38, 76, 88.27, {"uuid": "0c9e8f7a-1b2c-4d3e-8f9a-6b5c4d3e2f1a", "height": 41.9, "ground_height": 2.6,
                           "floors": 12, "use": "Office", "year": 1998}),
    377: (10, 20, 12.05, {"uuid": "7a6b5c4d-3e2f-4a1b-9c8d-e7f6a5b4c3d2", "height": 6.3, "ground_height": 5.8,
                          "floors": 2, "use": "Industrial", "year": 1961}),
}


# ---- original
# The application's interface code, as published.

class GuiParametersGlobal:
    """Class representing global GUI parameters for the viewer.

    Attributes
    ----------
    color : list
        Background color.
    text_color : list
        Text color derived from the background color.
    gui_width : int
        Width of the GUI.
    gui_height : int
        Height of the GUI.
    single_date : bool
        Flag to indicate single date mode.
    period : bool
        Flag to indicate period mode.
    clip_bool : list
        Clipping boolean values.
    clip_dir : list
        Clipping directions.
    clip_dist : list
        Clipping distances.
    show_grid : bool
        Flag to show the grid.
    show_axes : bool
        Flag to show the axes.
    show_north : bool
        Flag to show the north arrow.
    grid_sf : float
        Grid scale factor.
    grid_adapt : bool
        Flag to adapt grid.
    axes_sf : float
        Axes scale factor.
    north_sf : float
        North arrow scale factor.
    time : float
        Current time.
    time_acum : float
        Accumulated time.
    fps_counter : int
        Frame per second counter.
    camera_projection : CameraProjection
        Camera projection type.
    camera_view : CameraView
        Camera view type.
    update_camera : bool
        Flag to update the camera.
    """

    color: list
    text_color: list
    gui_width: int
    gui_height: int
    single_date: bool
    period: bool
    clip_bool: list
    clip_dir: list
    clip_dist: list
    show_grid: bool
    show_axes: bool
    show_north: bool
    grid_sf: float
    grid_adapt: bool
    axes_sf: float
    north_sf: float
    time: float
    time_acum: float
    fps_counter: int
    camera_projection: CameraProjection
    camera_view: CameraView
    update_camera: bool

    def __init__(self):
        """Initialize the GuiParameters object."""
        self.color = [0.17, 0.25, 0.42, 1.0]  # [0.05, 0.1, 0.25, 1]
        self.text_color = invert_color(self.color)
        self.gui_width = 320
        self.gui_height = 200
        self.single_date = True
        self.period = False
        self.clip_bool = [True, True, True]
        self.clip_dir = [1, 1, 1]
        self.clip_dist = [1, 1, 1]  # x,y has range [-1, 1], z has range [0, 1]
        self.fps_counter = 0
        self.time = 0.0
        self.time_acum = 0.0
        self.fps_counter = 0
        self.fps = 0
        self.camera_projection = CameraProjection.PERSPECTIVE
        self.camera_view = CameraView.PERSPECTIVE
        self.update_camera = False
        self.show_grid = True
        self.show_axes = False
        self.show_north = False
        self.grid_sf = 1.0
        self.axes_sf = 1.0
        self.north_sf = 1.0
        self.grid_adapt = True

class GuiParametersModel:
    """Class representing GUI parameters for the model.

    Attributes
    ----------
    name : str
        Name of the model.
    show : bool
        Flag to show the model.
    shading : Shading
        Shading type for the model.
    animate_light : bool
        Flag to animate light.
    picked_id : int
        ID of the picked element.
    picked_uuid : str
        UUID of the picked element.
    picked_mesh_face_count : int
        Face count of the picked mesh.
    picked_mesh_vertex_count : int
        Vertex count of the picked mesh.
    picked_attributes : str
        Attributes of the picked element.
    picked_cp : np.ndarray
        Picked control points.
    picked_size : float
        Size of the picked element.
    """

    name: str
    show: bool
    shading: Shading
    animate_light: bool
    picked_id: int
    picked_uuid: str
    picked_mesh_face_count: int
    picked_mesh_vertex_count: int
    picked_attributes: str
    picked_cp: np.ndarray
    picked_size: float

    def __init__(self, name: str, shading: Shading) -> None:
        """Initialize the GuiParametersModel object.

        Parameters
        ----------
        name : str
            Name of the model.
        shading : Shading
            Shading type for the model.
        """
        self.name = name
        self.show = True
        self.shading = shading
        self.animate_light = False
        self.picked_id = -1
        self.picked_uuid = ""
        self.picked_metadata = ""
        self.picked_attributes = None
        self.picked_cp = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        self.picked_size = 0.0


class GuiParametersObj(ABC):
    """Common parameters for object representation in the GUI.

    Attributes
    ----------
    name : str
        Name of the object.
    show : bool
        Flag to show the object.
    color : bool
        Flag to enable color.
    invert_cmap : bool
        Flag to invert the color map.
    update_caps : bool
        Flag to update capabilities.
    update_data_tex : bool
        Flag to update data texture.
    cmap_idx : int
        Color map index.
    data_idx : int
        Data index.
    data_min : float
        Minimum data value.
    data_max : float
        Maximum data value.
    data_keys : list
        List of data keys.
    dict_slider_caps : dict
        Dictionary of slider capabilities.
    dict_min_max : dict
        Dictionary of minimum and maximum values.
    dict_sldr_val : dict
        Dictionary of slider values.
    """

    name: str
    show: bool
    color: bool
    invert_cmap: bool
    update_caps: bool
    update_data_tex: bool
    cmap_idx: int
    data_idx: int
    data_min: float
    data_max: float
    data_keys: list
    dict_slider_caps: dict
    dict_min_max: dict
    dict_sldr_val: dict

    def set_default_values(self, name: str, dict_mat_data: dict, dict_min_max: dict):
        """Set default values for the object.

        Parameters
        ----------
        name : str
            Name of the object.
        dict_mat_data : dict
            Dictionary of material data.
        dict_min_max : dict
            Dictionary of minimum and maximum values.
        """
        self.name = name
        self.show = True
        self.color = True
        self.invert_cmap = False
        self.update_caps = False
        self.update_data_tex = False
        self.cmap_idx = 0
        self.data_idx = 0
        self.data_min = 0  # Min value for color clamp
        self.data_max = 0  # Max value for color clamp
        self.data_keys = list(dict_mat_data.keys())
        self.dict_slider_caps = dict.fromkeys(self.data_keys, [0.0, 1.0])  # [0,1]
        self.dict_min_max = dict_min_max  # [min, max]

        self.dict_sldr_val = {}
        for key, min_max in dict_min_max.items():
            self.dict_sldr_val[key] = [min_max[0], min_max[1]]

    def get_current_data_name(self):
        """Get the name of the current data.

        Returns
        -------
        str
            The name of the current data.
        """
        return self.data_keys[self.data_idx]

    def calc_min_max(self):
        """Calculate minimum and maximum values for the current data."""
        key = self.get_current_data_name()
        self.data_min = self.dict_sldr_val[key][0]
        self.data_max = self.dict_sldr_val[key][1]


class GuiParametersMesh(GuiParametersObj):
    """Class representing GUI parameters for meshes.

    Attributes
    ----------
    show_fnormals : bool
        Flag to show face normals.
    show_vnormals : bool
        Flag to show vertex normals.
    """

    show_fnormals: bool
    show_vnormals: bool

    def __init__(self, name: str, dict_mat_data: dict, dict_min_max: dict) -> None:
        """Initialize the GuiParametersMesh object.

        Parameters
        ----------
        name : str
            Name of the mesh.
        dict_mat_data : dict
            Dictionary of material data.
        dict_min_max : dict
            Dictionary of minimum and maximum values.
        """
        self.set_default_values(name, dict_mat_data, dict_min_max)
        self.calc_min_max()
        self.show_fnormals = False
        self.show_vnormals = False


class GuiParametersPC(GuiParametersObj):
    """Class representing GUI parameters for point clouds.

    Attributes
    ----------
    point_scale : float
        Scale factor for points.
    """

    def __init__(self, name: str, dict_mat_data: dict, dict_min_max: dict) -> None:
        """Initialize the GuiParametersPC object.

        Parameters
        ----------
        name : str
            Name of the point cloud.
        dict_mat_data : dict
            Dictionary of material data.
        dict_min_max : dict
            Dictionary of minimum and maximum values.
        """

        self.set_default_values(name, dict_mat_data, dict_min_max)
        self.calc_min_max()
        self.point_scale = 1.0


class GuiParametersLines(GuiParametersObj):
    """Class representing GUI parameters for road networks.

    Attributes
    ----------
    line_scale : float
        Scale factor for lines.
    """

    def __init__(self, name: str, dict_mat_data: dict, dict_min_max: dict) -> None:
        """Initialize the GuiParametersLines object.

        Parameters
        ----------
        name : str
            Name of the road network.
        dict_mat_data : dict
            Dictionary of material data.
        dict_min_max : dict
            Dictionary of minimum and maximum values.
        """
        self.set_default_values(name, dict_mat_data, dict_min_max)
        self.calc_min_max()
        self.line_scale = 1.0


class GuiParametersRaster:
    """Class representing GUI parameters for raster data.

    Attributes
    ----------
    name : str
        Name of the raster.
    show : bool
        Flag to show the raster.
    color : bool
        Flag to enable color.
    invert_cmap : bool
        Flag to invert the color map.
    update_caps : bool
        Flag to update capabilities.
    type : RasterType
        Type of raster.
    update_data_tex : bool
        Flag to update data texture.
    channels : list
        List of channels to draw.
    cmap_idx : int
        Color map index.
    """

    def __init__(self, name, type: RasterType) -> None:
        """Initialize the GuiParametersRaster object.

        Parameters
        ----------
        name : str
            Name of the raster.
        type : RasterType
            Type of raster.
        """
        self.name = name
        self.show = True
        self.color = True
        self.invert_cmap = False
        self.update_caps = False
        self.type = type
        self.update_data_tex = False

        # 1 = draw, 0 = do not draw
        self.channels = [1, 1, 1, 1]
        self.cmap_idx = 0

    def calc_data_min_max(self):
        pass


class GuiParametersDates:
    """Class representing an example of GUI parameters."""

    def __init__(self) -> None:
        """Initialize the GuiParametersExample object."""
        self.year_start = 2023
        self.month_start = 3
        self.day_start = 3
        self.hour_start = 15

        self.year_end = 2023
        self.month_end = 3
        self.day_end = 4
        self.hour_end = 15

        self.color = [0.1, 0.2, 0.5, 1]
        self.text_color = invert_color(self.color)
        self.gui_width = 310
        self.gui_height = 200
        self.single_date = True
        self.period = False

        self.checkbox1 = False
        self.checkbox2 = False

        self.combo_selected_index = 2

    def match(self) -> None:
        """Set the end date to match the start date."""
        self.year_end = self.year_start
        self.month_end = self.month_start
        self.day_end = self.day_start
        self.hour_end = self.hour_start


class Gui:
    """Graphical user interface (GUI) calss built on imgui and GLFW.

    This class has settings and methods for creating a GUI window and components
    for interacting with Mesh, Lines and Points objects.

    The GUI class has a method for rendering GUI components for a the over all apperance
    of the model like backround color, camera view, clipping planes, grid and coordinate
    axis. Then there are methods for rendering GUI components for each object of type
    gl_mesh, gl_points, gl_lines and gl_raster.

    Imgui is an immediate mode GUI library which means that the GUI is rendered every
    frame and the state of the GUI is not stored. The interface is drawn directly in
    the main loop and components in the interface directly manipulate the parameters of
    the application. The benefints of this approach is that the GUI is simple to use and
    easy to implement. The downside is that the GUI becomes slow and less responsive
    if the frame rate for the application is low.

    Attributes
    ----------
    min_width : int
        Minimum width of the GUI window.
    min_height : int
        Minimum height of the GUI window.
    max_width : int
        Maximum width of the GUI window.
    max_height : int
        Maximum height of the GUI window.
    margin : int
        Margin for the GUI window.
    id : int
        Unique identifier for GUI components.
    shading_names : list[str]
        Names of shading styles.
    cmaps_names : list[str]
        Names of color maps.
    camera_view_names : list[str]
        Names of camera views.
    selected : int
        Selected item index.
    """

    min_width: int
    min_width: int
    max_width: int
    gui_height: int
    min_height: int
    max_height: int
    margin: int
    id: int

    shading_names: list[str]
    cmaps_names: list[str]
    camera_view_names: list[str]

    selected: int

    def __init__(self) -> None:
        """
        Initialize an instance of the Gui class.
        """
        np.set_printoptions(precision=1)
        self.shading_names = [style.name.lower() for style in Shading]
        self.cmaps_names = [cmap.name.lower() for cmap in ColorMaps]
        self.camera_view_names = [view.name.lower() for view in CameraView]
        self.selected = 0

    def render(self, model: GlModel, impl: GlfwRenderer, gguip: GuiParametersGlobal):
        """Render the GUI window and components for the model."""
        self._init_gui(impl)

        # Draw window with GUI controls
        self._init_win_1(impl)
        self._draw_apperance_gui(gguip)
        self._draw_model_gui(model)
        self._end_win_1(impl)

        # Draw window for data display
        self._init_win_2(impl)
        self._draw_help()
        self._draw_data(model)
        self._draw_fps(gguip)
        self._end_win_2()

        self._end_gui(impl)

    def _init_gui(self, impl: GlfwRenderer) -> None:
        """Initialize the GUI drawing environment with window size constraints."""
        self.min_width = 320
        self.max_width = 320
        self.min_height = 20
        self.max_height = 1200
        self.text_width = 40
        self.margin = 30
        impl.process_inputs()

    def _init_win_1(self, impl: GlfwRenderer) -> None:
        """Initialize the GUI drawing environment."""
        imgui.set_next_window_size_constraints(
            (self.min_width, self.min_height), (self.max_width, self.max_height)
        )
        window_with = impl.io.display_size.x
        imgui.begin(
            "Controls",
            flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE
            | imgui.WINDOW_NO_SAVED_SETTINGS
            | imgui.WINDOW_NO_MOVE,
        )
        imgui.set_window_position_labeled(
            "Controls", window_with - (self.min_width + self.margin), self.margin
        )

    def _draw_apperance_gui(self, gguip: GuiParametersGlobal) -> None:
        """Draw GUI elements for adjusting appearance settings like background color."""
        [expanded, visible] = imgui.collapsing_header("Appearance")
        if expanded:

            # Visualisation settings box
            imgui.begin_child("Box1", 0, 58, border=True)
            # Testing radio buttons
            options = ["Perspective", "Ortho projection"]
            selected_index = gguip.camera_projection.value
            self._create_radiobuttons(options, selected_index, gguip, True)

            # Display mode combo box
            imgui.push_id("ComboView")
            items = self.camera_view_names
            with imgui.begin_combo("View", items[gguip.camera_view]) as combo:
                if combo.opened:
                    for i, item in enumerate(items):
                        is_selected = gguip.camera_view
                        if imgui.selectable(item, is_selected)[0]:
                            gguip.camera_view = i
                            gguip.update_camera = True
                        # Set the initial focus when opening the combo (scrolling + keyboard navigation focus)
                        if is_selected:
                            imgui.set_item_default_focus()
            imgui.pop_id()
            imgui.end_child()

            imgui.spacing()

            imgui.begin_child("Box2", 0, 37, border=True)
            [changed, gguip.color] = imgui.color_edit4(
                "Background",
                gguip.color[0],
                gguip.color[1],
                gguip.color[2],
                gguip.color[3],
            )
            imgui.end_child()

            imgui.spacing()

            imgui.begin_child("Box3", 0, 81, border=True)

            (gguip.clip_bool[0], gguip.clip_dist[0]) = self._create_clip_slider(
                "Clip X", gguip.clip_bool[0], gguip.clip_dist[0]
            )

            (gguip.clip_bool[1], gguip.clip_dist[1]) = self._create_clip_slider(
                "Clip Y", gguip.clip_bool[1], gguip.clip_dist[1]
            )

            (gguip.clip_bool[2], gguip.clip_dist[2]) = self._create_clip_slider(
                "Clip Z", gguip.clip_bool[2], gguip.clip_dist[2]
            )

            imgui.end_child()

            # Grid settings
            imgui.begin_child("Box4", 0, 58, border=True)
            imgui.push_id("grid")
            [changed, gguip.show_grid] = imgui.checkbox("grid", gguip.show_grid)
            imgui.pop_id()
            imgui.same_line()
            imgui.push_id("adaptive")
            [changed, gguip.grid_adapt] = imgui.checkbox("adaptive", gguip.grid_adapt)
            imgui.pop_id()
            imgui.same_line()
            imgui.text(f"spacing: {gguip.grid_sf} m")
            imgui.push_id("cs")
            [changed, gguip.show_axes] = imgui.checkbox(
                "coordinate system", gguip.show_axes
            )
            imgui.pop_id()
            imgui.same_line()
            imgui.push_id("compass")
            [changed, gguip.show_north] = imgui.checkbox("compass", gguip.show_north)
            imgui.pop_id()
            imgui.end_child()

        self._draw_separator()

    def _create_clip_slider(
        self, name: str, clip_bool: bool, clip_dist: float, min=-1.0, max=1.0
    ):
        """Create a slider for adjusting clipping planes."""
        imgui.push_id(name + "1")
        [changed, clip_bool] = imgui.checkbox(name, clip_bool)
        imgui.pop_id()
        imgui.same_line()
        imgui.push_id(name + "2")
        [changed, clip_dist] = imgui.slider_float("", clip_dist, min, max)
        imgui.pop_id()

        return clip_bool, clip_dist

    def _draw_model_gui(self, model: GlModel) -> None:
        """Draw GUI for model with meshes, lines, points and rasters."""
        meshes = model.filter_gl_type(GlMesh)
        pointclouds = model.filter_gl_type(GlPoints)
        linestrings = model.filter_gl_type(GlLines)
        rasters = model.filter_gl_type(GlRaster)

        [expanded, visible] = imgui.collapsing_header(model.guip.name)
        if expanded:
            guip = model.guip

            # Display mode combo box for meshes
            if len(meshes) > 0:
                imgui.begin_child("BoxModel", 0, 35, border=True)
                self._create_combo_display(meshes, guip)
                imgui.end_child()

            # The id ensures gui component has a unique identifyer while they may have
            # the same name
            self.id = 0

            # Add individual ui for each mesh, pc, rn
            for mesh in meshes:
                self._draw_mesh_gui(mesh.guip, self._get_id())

            for pc in pointclouds:
                self._draw_pc_gui(pc.guip, self._get_id())

            for ls in linestrings:
                self._draw_ls_gui(ls.guip, self._get_id())

            for rst in rasters:
                self._draw_rst_gui(rst.guip, self._get_id())

    def _get_id(self):
        """Get a unique identifier for GUI components."""
        self.id += 1
        return self.id

    def _end_win_1(self, impl: GlfwRenderer) -> None:
        """End the first window."""
        imgui.end()

    def _end_gui(self, impl: GlfwRenderer) -> None:
        """Finalize the GUI drawing and rendering."""

    def _draw_mesh_gui(self, guip: GuiParametersMesh, index: int) -> None:
        """Draw GUI for mesh."""
        [expanded, visible] = imgui.collapsing_header(str(index) + " " + guip.name)
        if expanded:
            imgui.begin_child("BoxMesh" + str(index), 0, 150, border=True)
            self._create_cbxs(index, guip)
            self._create_normals_cbx(index, guip)
            self._create_combo_cmaps(index, guip)
            self._create_cobmo_data(index, guip)
            self._create_range_sliders(index, guip)
            imgui.end_child()

        self._draw_separator()

    def _draw_pc_gui(self, guip: GuiParametersPC, index: int) -> None:
        """Draw GUI for point clouds."""
        [expanded, visible] = imgui.collapsing_header(str(index) + " " + guip.name)
        if expanded:

            imgui.begin_child("BoxPc" + str(index), 0, 150, border=True)
            self._create_cbxs(index, guip)
            imgui.push_id("Size" + str(index))
            [changed, guip.point_scale] = imgui.slider_float(
                "Scale factor", guip.point_scale, 0, 10
            )
            imgui.pop_id()

            self._create_combo_cmaps(index, guip)
            self._create_cobmo_data(index, guip)
            self._create_range_sliders(index, guip)
            imgui.end_child()

        self._draw_separator()

    def _draw_ls_gui(self, guip: GuiParametersLines, index: int) -> None:
        """Draw GUI for lines."""
        [expanded, visible] = imgui.collapsing_header(str(index) + " " + guip.name)
        if expanded:
            imgui.begin_child("BoxLines" + str(index), 0, 130, border=True)
            self._create_cbxs(index, guip)
            self._create_combo_cmaps(index, guip)
            self._create_cobmo_data(index, guip)
            self._create_range_sliders(index, guip)
            imgui.end_child()

        self._draw_separator()

    def _draw_rst_gui(self, guip: GuiParametersRaster, index: int) -> None:
        """Draw GUI for raster"""
        [expanded, visible] = imgui.collapsing_header(str(index) + " " + guip.name)
        if expanded:
            imgui.push_id("Show raster " + str(index))
            [changed, guip.show] = imgui.checkbox("Show", guip.show)
            imgui.pop_id()
            imgui.same_line()
            imgui.push_id("Color raster " + str(index))
            [changed, guip.color] = imgui.checkbox("Color", guip.color)
            imgui.pop_id()
            imgui.push_id("InvertRasterColors " + str(index))
            imgui.same_line()
            [c, guip.invert_cmap] = imgui.checkbox("Invert cmap", guip.invert_cmap)
            imgui.pop_id()

            if guip.type == RasterType.Data:
                # Colormap selection combo box
                imgui.push_id("CmapSelectionCombo " + str(index))
                items = self.cmaps_names
                with imgui.begin_combo("Color map", items[guip.cmap_idx]) as combo:
                    if combo.opened:
                        for i, item in enumerate(items):
                            is_selected = guip.cmap_idx
                            if imgui.selectable(item, is_selected)[0]:
                                guip.cmap_idx = i

                            # Set the initial focus when opening the combo (scrolling + keyboard navigation focus)
                            if is_selected:
                                imgui.set_item_default_focus()
                imgui.pop_id()

            elif guip.type == RasterType.RGB or guip.type == RasterType.RGBA:
                imgui.text("Active channels: ")
                imgui.same_line()
                imgui.push_id("Draw r-channel " + str(index))
                [c, guip.channels[0]] = imgui.checkbox("R", guip.channels[0])
                imgui.pop_id()
                imgui.same_line()
                imgui.push_id("Draw g-channel " + str(index))
                [c, guip.channels[1]] = imgui.checkbox("G", guip.channels[1])
                imgui.pop_id()
                imgui.same_line()
                imgui.push_id("Draw b-channel " + str(index))
                [c, guip.channels[2]] = imgui.checkbox("B", guip.channels[2])
                imgui.pop_id()

            if guip.type == RasterType.RGBA:
                imgui.same_line()
                imgui.push_id("Draw a-channel " + str(index))
                [c, guip.channels[3]] = imgui.checkbox("A", guip.channels[3])
                imgui.pop_id()

    def _draw_separator(self) -> None:
        """Draw a separator between GUI elements."""
        imgui.spacing()
        imgui.separator()
        imgui.spacing()

    def _create_radiobuttons(
        self,
        options: list[str],
        selected: int,
        guip: GuiParametersGlobal,
        same_line: bool,
    ) -> int:
        """Create a set of radio buttons for selecting an option."""
        for i, option in enumerate(options):
            is_selected = selected == i
            imgui.radio_button(option, is_selected)
            if same_line and i < len(options) - 1:
                imgui.same_line()

            if imgui.is_item_clicked():
                selected = i
                guip.camera_projection = CameraProjection(i)

        return selected

    def _create_combo_display(self, meshes: list[GlMesh], guip: GuiParametersModel):
        """Create a combo box for selecting display mode."""
        if len(meshes) > 0:  # Only create combo box if there are meshes
            imgui.push_id("Combo")

            items = self.shading_names

            with imgui.begin_combo("Display mode", items[guip.shading]) as combo:
                if combo.opened:
                    for i, item in enumerate(items):
                        is_selected = guip.shading
                        if imgui.selectable(item, is_selected)[0]:
                            guip.shading = i
                        # Set the initial focus when opening the combo (scrolling + keyboard navigation focus)
                        if is_selected:
                            imgui.set_item_default_focus()
            imgui.pop_id()

    def _create_cbxs(self, index: int, guip: GuiParametersDates) -> None:
        """Create checkboxes for common visualisation options."""

        # Toggle visualisation on and off
        imgui.push_id("Show" + str(index))
        [changed, guip.show] = imgui.checkbox("show     ", guip.show)
        imgui.pop_id()

        # Toggle color on and off
        imgui.same_line()
        imgui.push_id("Color" + str(index))
        [changed, guip.color] = imgui.checkbox("color", guip.color)
        imgui.pop_id()

        # Toggle color map inversion
        imgui.same_line()
        imgui.push_id("Invert" + str(index))
        [c, guip.invert_cmap] = imgui.checkbox("invert cmap", guip.invert_cmap)
        imgui.pop_id()

    def _create_normals_cbx(self, index: int, guip: GuiParametersMesh) -> None:
        """Create a checkbox for displaying normals."""
        imgui.push_id("face normals" + str(index))
        [changed, guip.show_fnormals] = imgui.checkbox("f-normals", guip.show_fnormals)
        imgui.pop_id()
        imgui.same_line()
        imgui.push_id("vertex normals" + str(index))
        [changed, guip.show_vnormals] = imgui.checkbox("v-normals", guip.show_vnormals)
        imgui.pop_id()

    def _create_combo_cmaps(self, index: int, guip: GuiParametersObj) -> None:
        """Create a combo box for selecting color maps."""
        imgui.push_id("CmapCombo " + str(index))
        items = self.cmaps_names
        with imgui.begin_combo("cmap", items[guip.cmap_idx]) as combo:
            if combo.opened:
                for i, item in enumerate(items):
                    is_selected = guip.cmap_idx
                    if imgui.selectable(item, is_selected)[0]:
                        guip.update_caps = True
                        guip.cmap_idx = i

                    # Set the initial focus when opening the combo (scrolling + keyboard navigation focus)
                    if is_selected:
                        imgui.set_item_default_focus()
        imgui.pop_id()

    def _create_cobmo_data(self, index: int, guip: GuiParametersObj) -> None:
        """Create a combo box for data selection."""

        if len(guip.data_keys) > 0:
            key = guip.get_current_data_name()
            imgui.push_id("ColorsCombo " + str(index))
            items = guip.data_keys
            with imgui.begin_combo("Data", items[guip.data_idx]) as combo:
                if combo.opened:
                    for i, item in enumerate(items):
                        is_selected = guip.data_idx
                        if imgui.selectable(item, is_selected)[0]:
                            guip.update_caps = True
                            guip.update_data_tex = True
                            guip.data_idx = i
                            guip.dict_slider_caps[key][0] = 0.0
                            guip.dict_slider_caps[key][1] = 1.0

                        # Set the initial focus when opening the combo (scrolling + keyboard navigation focus)
                        if is_selected:
                            imgui.set_item_default_focus()
            imgui.pop_id()

    def _create_range_sliders(self, index: int, guip: GuiParametersObj) -> None:
        """Create range sliders for adjusting data range."""

        key = guip.get_current_data_name()

        imgui.push_id("lower_cap" + str(index))
        min = guip.dict_min_max[key][0]
        max = guip.dict_min_max[key][1]

        dom = max - min
        sldr_value = guip.dict_sldr_val[key][0]
        [changed, sldr_value] = imgui.slider_float("Min", sldr_value, min, max)
        if changed:
            guip.dict_sldr_val[key][0] = sldr_value
            guip.update_caps = True
            if guip.dict_sldr_val[key][0] >= guip.dict_sldr_val[key][1]:
                new_val = np.clip(guip.dict_sldr_val[key][0] + 0.001 * dom, min, max)
                guip.dict_sldr_val[key][1] = new_val

        imgui.pop_id()

        imgui.push_id("upper_cap" + str(index))
        sldr_value = guip.dict_sldr_val[key][1]
        [changed, sldr_value] = imgui.slider_float("Max", sldr_value, min, max)
        if changed:
            guip.dict_sldr_val[key][1] = sldr_value
            guip.update_caps = True
            if guip.dict_sldr_val[key][1] <= guip.dict_sldr_val[key][0]:
                new_val = np.clip(guip.dict_sldr_val[key][1] - 0.001 * dom, min, max)
                guip.dict_sldr_val[key][0] = new_val

        imgui.pop_id()

    def _styles(self, guip: GuiParametersDates) -> None:
        """Apply custom GUI styling based on provided parameters."""
        style = imgui.get_style()
        style.colors[imgui.COLOR_BORDER] = (0, 0.5, 1, 1)
        style.colors[imgui.COLOR_TITLE_BACKGROUND] = (0.5, 0.5, 0.5, 1)
        style.colors[imgui.COLOR_TITLE_BACKGROUND_ACTIVE] = (1, 0.5, 1, 0.5)
        style.colors[imgui.COLOR_BUTTON] = (0.3, 0.5, 1, 1)
        style.colors[imgui.COLOR_WINDOW_BACKGROUND] = (0.2, 0.2, 0.2, 0.3)
        style.colors[imgui.COLOR_TEXT] = (
            1 - guip.color[0],
            1 - guip.color[1],
            1 - guip.color[2],
            1,
        )

    def _init_win_2(self, impl: GlfwRenderer) -> None:
        """Initialize the second window with data display."""
        imgui.set_next_window_size_constraints(
            (self.min_width, self.min_height), (self.max_width, self.max_height)
        )

        imgui.begin(
            "Properties",
            flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE
            | imgui.WINDOW_NO_SAVED_SETTINGS
            | imgui.WINDOW_NO_MOVE,
        )

        imgui.set_window_position_labeled("Properties", self.margin, self.margin)

    def _end_win_2(self) -> None:
        """End the second window."""
        imgui.end()

    def _draw_help(self) -> None:
        """Draw box with text for instructions."""
        width = self.text_width
        [expanded, visible] = imgui.collapsing_header("Help")
        if expanded:
            imgui.begin_child(
                "Scrolling_help",
                0,
                250,
                border=True,
                flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE,
            )

            imgui.bullet_text("NAVIGATION:")
            text_0 = "- Use the mouse to navigate the scene."
            text_1 = "- Press left mouse button to rotate the view."
            text_2 = "- Press right mouse button to pan the view."
            text_3 = "- Scroll the mouse wheel to zoom in and out."
            imgui.text(self.wrap_text(text_0, width))
            imgui.text(self.wrap_text(text_1, width))
            imgui.text(self.wrap_text(text_2, width))
            imgui.text(self.wrap_text(text_3, width))

            imgui.bullet_text("OBJECT SELECTION:")
            text_0 = " - Left-click on an object to select an object."
            text_1 = " - Data attached to the selected object will be displayed under 'data'."
            imgui.text(self.wrap_text(text_0, width))
            imgui.text(self.wrap_text(text_1, width))

            imgui.bullet_text("VIEW OPTIONS:")
            text_0 = " - Use the gui under the 'Appearance' to set background color and clipping planes."
            text_1 = "- Use the checkboxes or dropdown menus for each object under 'Model' to customise the view."
            text_2 = "- Use the range sliders to set the range of data to be displayed."
            imgui.text(self.wrap_text(text_0, width))
            imgui.text(self.wrap_text(text_1, width))
            imgui.text(self.wrap_text(text_2, width))

            imgui.bullet_text("ADDITIONAL TIPS:")
            text_0 = "- If shadow display mode selected, the light source can be animated by checking the 'Animate light' checkbox."
            text_1 = "- If shadow display mode selected, the 'S-'key can be pressed to toggle display of the shadow map from the light source persepctive."
            imgui.text(self.wrap_text(text_0, width))
            imgui.text(self.wrap_text(text_1, width))

            imgui.bullet_text("HELP:")
            text_0 = "- If you need further assistance, reach out on github."
            imgui.text(self.wrap_text(text_0, width))

            imgui.end_child()

        self._draw_separator()

    def _draw_data(self, model: GlModel) -> None:
        """Draw box with data for the model stats."""
        width = self.text_width
        [expanded, visible] = imgui.collapsing_header("Data")
        mhs = model.filter_gl_type(GlMesh)
        pcs = model.filter_gl_type(GlPoints)
        lss = model.filter_gl_type(GlLines)
        rss = model.filter_gl_type(GlRaster)

        if expanded:
            self._draw_model_stats(mhs, pcs, lss, rss)
            self._draw_model_data(model)
        self._draw_separator()

    def _draw_model_stats(
        self,
        mhs: list[GlMesh],
        pcs: list[GlPoints],
        lss: list[GlLines],
        rss: list[GlRaster],
    ) -> None:
        """Draw GUI elements for displaying model statistics."""
        v_count, f_count, l_count = 0, 0, 0
        data_dict = {}

        for mesh in mhs:
            data_dict[f"'{mesh.name}' face count:"] = mesh.n_faces
            data_dict[f"'{mesh.name}' vertex count:"] = mesh.n_vertices
            v_count += mesh.n_vertices
            f_count += mesh.n_faces
        for pc in pcs:
            data_dict[f"'{pc.name}' points count:"] = pc.n_points
            n_particles = pc.n_points
            n_vertices = (pc.n_sides + 1) * n_particles
            n_faces = pc.n_sides * n_particles
            v_count += n_vertices
            f_count += n_faces
        for ls in lss:
            data_dict[f"'{ls.name}' vertex count:"] = ls.n_vertices
            data_dict[f"'{ls.name}' segment count:"] = ls.n_lines
            v_count += ls.n_vertices
            l_count += ls.n_lines
        for rst in rss:
            data_dict[f"'{rst.name}' data count:"] = len(rst.data)
            data_dict[f"'{rst.name}' data type:"] = rst.data.dtype
            data_dict[f"'{rst.name}' data shape:"] = rst.data.shape
            data_dict[f"'{rst.name}' data max:"] = rst.data_max
            data_dict[f"'{rst.name}' data min:"] = rst.data_min
            data_dict[f"'{rst.name}' data mean:"] = rst.data_mean
            data_dict[f"'{rst.name}' data std:"] = rst.data_std
            data_dict[f"'{rst.name}' data range:"] = rst.data_range

        space_model_stats = self._calc_space(data_dict, 25, 21)
        space_vis_stats = 75
        padding = 55
        space_tot = space_model_stats + space_vis_stats + padding
        imgui.begin_child("ModelStats", 0, space_tot, border=True)

        imgui.text("MODEL STATS:")
        imgui.begin_child("Table1", 0, space_model_stats, border=True)
        self._draw_data_table(data_dict)
        imgui.end_child()

        data_dict = {}
        data_dict["Total vertex count:"] = v_count
        data_dict["Total face count:"] = f_count
        data_dict["Total line count:"] = l_count

        imgui.text("VISUALISATION STATS:")
        imgui.begin_child("Table2", 0, space_vis_stats, border=True)
        self._draw_data_table(data_dict)
        imgui.end_child()

        imgui.end_child()

    def _draw_model_data(self, model: GlModel) -> None:
        """Draw GUI elements for displaying data for the selected object."""
        imgui.begin_child("ModelData", 0, 250, border=True)
        imgui.text("SELECTED OBJECT DATA:")
        if model.guip.picked_id != -1:
            data_dict = {}
            data_dict["id"] = model.guip.picked_id
            data_dict["face count"] = model.guip.picked_mesh_face_count
            data_dict["vertex count"] = model.guip.picked_mesh_vertex_count
            # data_dict["center"] = model.guip.picked_cp
            data_dict["size"] = np.round(model.guip.picked_size, 2)

            if model.guip.picked_attributes is not None:
                data_dict.update(model.guip.picked_attributes)

            space = self._calc_space(data_dict, 25, 21)
            imgui.begin_child("Table", 0, space, border=True)
            self._draw_data_table(data_dict)
            imgui.end_child()

        imgui.end_child()

    def _calc_space(self, data_dict: dict, space_first_last, space_other) -> int:
        """ "Calculate vertical space for data table rows."""
        len_data = len(data_dict)
        if len_data > 2:
            space = space_first_last * 2 + space_other * (len_data - 2)
        else:
            space = space_first_last * len_data
        return space

    def _draw_data_table(self, data_dict: dict) -> None:
        """Draw data dict as a table."""
        # Define the column headers
        if len(data_dict) == 0:
            return
        imgui.columns(2, "dict_table")
        imgui.set_column_width(0, 180)

        last_key = list(data_dict.keys())[-1]
        # Populate the table with dictionary data
        for key, value in data_dict.items():
            imgui.text(str(key))
            imgui.next_column()
            imgui.text(str(value))
            imgui.next_column()
            if key != last_key:
                imgui.separator()

        imgui.columns(1)

    def _draw_fps(self, guip: GuiParametersGlobal) -> None:
        """Draw GUI elements for adjusting appearance settings like background color."""
        imgui.text("FPS: " + str(guip.fps))

    def wrap_text(self, text, width):
        """Wrap text to fit within a given width."""
        lines = []
        current_line = ""
        words = text.split()
        for word in words:
            if len(current_line) + len(word) + 1 <= width:
                if current_line:
                    current_line += " "
                current_line += word
            else:
                lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        return "\n".join(lines)


# ---- bridge
# Builds the GUI and the model once; each frame copies STATE in, runs Gui.render and copies back what it changed.
# The collapsing headers keep their open state inside ImGui: an opener in front of each method that begins with one
# sets it from STATE, the way a click would have left it.

_app = {}


def _opener(method, is_open):
    def opened(*args):
        imgui.set_next_item_open(bool(is_open(*args)), imgui.ALWAYS)
        return method(*args)
    return opened


def _build():
    gui = Gui()
    gui._draw_apperance_gui = _opener(gui._draw_apperance_gui, lambda gguip: STATE["appearance_open"])
    gui._draw_model_gui = _opener(gui._draw_model_gui, lambda model: STATE["model_open"])
    gui._draw_help = _opener(gui._draw_help, lambda: STATE["help_open"])
    gui._draw_data = _opener(gui._draw_data, lambda model: STATE["data_open"])
    for name in ("_draw_mesh_gui", "_draw_pc_gui", "_draw_ls_gui", "_draw_rst_gui"):
        setattr(gui, name, _opener(getattr(gui, name), lambda guip, index: guip.name in STATE["open_objects"]))
    gguip = GuiParametersGlobal()
    gguip.grid_sf = 10.0                    # what the adaptive grid picks at the starting camera distance
    objects = _objects()
    _app.update(gui=gui, gguip=gguip, impl=GlfwRenderer(), model=GlModel([]),
                catalog={o.name: o for o in objects})
    return _app


def _settings(gui, gguip, model):
    return {
        "projection": "orthographic" if gguip.camera_projection == CameraProjection.ORTHOGRAPHIC else "perspective",
        "view": gui.camera_view_names[gguip.camera_view],
        "display_mode": gui.shading_names[model.guip.shading],
        "clip_x": float(gguip.clip_dist[0]),
        "clip_y": float(gguip.clip_dist[1]),
        "clip_z": float(gguip.clip_dist[2]),
        "show_grid": bool(gguip.show_grid),
        "show_axes": bool(gguip.show_axes),
        "show_north": bool(gguip.show_north),
    }


def draw():
    app = _app or _build()
    gui, gguip, model = app["gui"], app["gguip"], app["model"]

    model.gl_objects = [app["catalog"][n] for n in dict.fromkeys(STATE["objects"]) if n in app["catalog"]]
    gguip.camera_projection = CameraProjection(1 if STATE["projection"] == "orthographic" else 0)
    views = gui.camera_view_names
    gguip.camera_view = views.index(STATE["view"]) if STATE["view"] in views else 0
    shadings = gui.shading_names
    model.guip.shading = shadings.index(STATE["display_mode"]) if STATE["display_mode"] in shadings else 3
    gguip.clip_dist = [min(1.0, max(-1.0, float(STATE[k]))) for k in ("clip_x", "clip_y", "clip_z")]
    gguip.show_grid = bool(STATE["show_grid"])
    gguip.show_axes = bool(STATE["show_axes"])
    gguip.show_north = bool(STATE["show_north"])
    gguip.fps = int(STATE["fps"])

    picked = BUILDINGS.get(STATE["picked"]) if "Buildings" in STATE["objects"] else None
    model.guip.picked_id = STATE["picked"] if picked else -1
    if picked:
        faces, vertices, size, attributes = picked
        model.guip.picked_mesh_face_count = faces
        model.guip.picked_mesh_vertex_count = vertices
        model.guip.picked_size = size
        model.guip.picked_attributes = dict(attributes)

    before = _settings(gui, gguip, model)
    gui.render(model, app["impl"], gguip)                  # the original
    after = _settings(gui, gguip, model)
    for key, value in after.items():
        moved = abs(value - before[key]) > 1e-6 if isinstance(value, float) else value != before[key]
        if moved:
            STATE[key] = value
