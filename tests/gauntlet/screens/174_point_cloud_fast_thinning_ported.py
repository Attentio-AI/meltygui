"""Point Cloud Fast Thinning: loads, shows and thins PLY point clouds by sample point spatial neighbourhood, with
level of detail export.

Ported from https://github.com/Henrik-JIA/PointCloudsFastTinning at 53dcb3f, interface/imgui_main_interface.py,
interface/point_clouds_tinning_control_interface.py, interface/camera_control_interface.py,
interface/point_clouds_control_interface.py, interface/wave_control_interface.py, interface/lod_control_interface.py
and interface/scene_environment_control_interface.py.
Copyright (c) 2024 Henrik-Jia. MIT licence: the text is in the LICENSE beside this file.
"""
import meltygui_imgui as imgui

TITLE = "Point Cloud Fast Thinning (Based on Sample Point Spatial Neighborhood)"
SIZE = (900, 600)           # glfw.create_window(900, 600, ...)
STATE = {
    # Window menu: which control windows are shown
    "show_tinning": True,
    "show_camera": True,
    "show_point_clouds": True,
    "show_wave": True,
    "show_lod": True,
    "show_environment": True,
    # Point Cloud Tinning Controls
    "thinning": True,
    "ds": 10.0,
    "dh": 10.0,
    "tinning_level": 0.35,
    "fps": 59.6,
    # Camera Control
    "zoom": 1.25,
    "rotation_sensitivity": 0.5,
    "translation_sensitivity": 0.01,
    # Point Clouds Control
    "point_size": 2.0,
    "depth_scene": False,
    "depth_range": 10.0,
    "depth_axis": 2,                # 0 X, 1 Y, 2 Z
    # Wave Controls
    "wave": False,
    "wave_amplitude": 0.6,
    "wave_frequency": 0.6,
    "wave_speed": 0.1,
    "wave_axis": 0,
    # Point Cloud LOD Control
    "lod": True,
    "lod_level": 4,
    "export_lod": True,             # shows the export format, directory and Export button
    "export_directory": "D:/data/lidar/campus_lod",
    "export_format": 1,             # 0 Current LOD, 1 3D Tiles
    # Scene Environment Control
    "background": [0.05, 0.07, 0.12],
}

# ---- stand-ins
# What the application gets from outside: the mouse controller of util/mouse_controller.py, the callbacks main.py
# passes in (they load, thin and export point clouds) and tkinter's directory dialog.


class MouseController:
    def __init__(self):
        self.initial_rotation = [0, 0]
        self.initial_zoom = 1.0
        self.initial_translation = [0, 0]
        self.rotation = [0, 0]
        self.zoom = 1.0
        self.translation = [0, 0]
        self.rotation_sensitivity = 0.5
        self.translation_sensitivity = 0.01

    def reset_position(self):
        self.rotation = self.initial_rotation.copy()
        self.zoom = self.initial_zoom
        self.translation = self.initial_translation.copy()
        self.update_zoom()

    def update_zoom(self):
        self.zoom = max(0.1, min(self.zoom, 10.0))


class _Requests:
    """main.py's callbacks; here they note what was asked."""

    def __init__(self):
        self.log = []

    def simplify(self, tinning_level):
        self.log.append(("simplify", tinning_level))

    def load_ply(self):
        self.log.append(("load_ply",))

    def update_lod(self, lod_level, lod_enabled):
        self.log.append(("update_lod", lod_level, lod_enabled))

    def export_lod(self, directory, lod_level, export_format):
        self.log.append(("export_lod", directory, lod_level, export_format))


class _Tk:
    def withdraw(self):
        pass

    def destroy(self):
        pass


class tk:
    Tk = _Tk


class filedialog:
    @staticmethod
    def askdirectory(title=""):
        return ""                   # the dialog was cancelled


MAX_LOD_LEVEL = 10                  # main.py: max_lod_level

# ---- original
# The application's interface code, as published.

def point_clouds_tinning_control_interface(is_thinning_enabled, ds, dh, tinning_level, simplify_callback, load_ply_callback, fps):
    is_hovered = False
    if imgui.begin("Point Cloud Tinning Controls", True):
        # 显示FPS
        imgui.text(f"FPS: {fps:.1f}")

        imgui.text("Adjust point cloud settings:")

        _, is_thinning_enabled = imgui.checkbox("Enable Thinning", is_thinning_enabled)
        
        imgui.push_item_width(150)
        
        changed_ds, ds = imgui.slider_float("Distance Threshold (ds)", ds, 0.1, 100.0)
        changed_dh, dh = imgui.slider_float("Height Threshold (dh)", dh, 0.1, 100.0)
        changed_lod, tinning_level = imgui.slider_float("Tinning Level", tinning_level, 0.001, 1.0)
        
        imgui.pop_item_width()

        if imgui.button("Load PLY File"):
            load_ply_callback()
        
        if imgui.button("Save Simplified Point Cloud"):
            if is_thinning_enabled:
                simplify_callback(tinning_level)

        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return is_thinning_enabled, ds, dh, tinning_level, is_hovered

def camera_control_interface(mouse_controller):
    is_hovered = False
    if imgui.begin("Camera Control", True):
        if imgui.button(label='rot 180'):
            mouse_controller.rotation[0] += 180
        
        imgui.same_line()
        if imgui.button(label="Reset Position"):
            mouse_controller.reset_position()

        imgui.push_item_width(150)

        changed, mouse_controller.zoom = imgui.slider_float(
                "Zoom", mouse_controller.zoom, 0.1, 5.0, "zoom = %.3f"
            )
        if changed:
            mouse_controller.update_zoom()

        changed, mouse_controller.rotation_sensitivity = imgui.slider_float(
                "Rotate Sensitivity", mouse_controller.rotation_sensitivity, 0.1, 5.0, "rotate speed = %.3f"
            )
        imgui.same_line()
        if imgui.button(label="Reset Rotate Sensitivity"):
            mouse_controller.rotation_sensitivity = 0.5

        changed, mouse_controller.translation_sensitivity = imgui.slider_float(
                "Move Sensitivity", mouse_controller.translation_sensitivity, 0.001, 1.0, "move speed = %.3f"
            )
        imgui.same_line()
        if imgui.button(label="Reset Move Sensitivity"):
            mouse_controller.translation_sensitivity = 0.01

        imgui.pop_item_width()

        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return is_hovered

def point_clouds_control_interface(point_size, show_depth_scene, depth_range, depth_axis):
    is_hovered = False
    if imgui.begin("Point Clouds Control", True):
        imgui.push_item_width(150)
        changed_point_size, point_size = imgui.slider_float("Point Size", point_size, 1.0, 10.0, "size = %.1f")
        imgui.pop_item_width()

        _, show_depth_scene = imgui.checkbox("Show Depth Scene", show_depth_scene)
        
        depth_axis_labels = ["X-Axis", "Y-Axis", "Z-Axis"]
        changed_depth_axis, depth_axis = imgui.combo("Depth Axis", depth_axis, depth_axis_labels)
        
        changed_depth_range, depth_range = imgui.slider_float("Depth Range", depth_range, 0.1, 100.0, "range = %.1f")

        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return point_size, show_depth_scene, depth_range, depth_axis, is_hovered

def wave_control_interface(is_wave_enabled, wave_amplitude, wave_frequency, wave_speed, wave_axis):
    is_hovered = False
    if imgui.begin("Wave Controls", True):
        imgui.text("Adjust wave effect settings:")

        _, is_wave_enabled = imgui.checkbox("Enable Wave Effect", is_wave_enabled)
        
        imgui.push_item_width(150)
        
        changed_wave_amplitude, wave_amplitude = imgui.slider_float("Wave Amplitude", wave_amplitude, 0.0, 10.0, "amplitude = %.1f")
        changed_wave_frequency, wave_frequency = imgui.slider_float("Wave Frequency", wave_frequency, 0.0, 10.0, "frequency = %.1f")
        changed_wave_speed, wave_speed = imgui.slider_float("Wave Speed", wave_speed, 0.0, 1.0, "speed = %.2f")
        wave_axis_labels = ["X-Axis", "Y-Axis", "Z-Axis"]
        changed_wave_axis, wave_axis = imgui.combo("Wave Axis", wave_axis, wave_axis_labels)
        imgui.pop_item_width()

        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return is_wave_enabled, wave_amplitude, wave_frequency, wave_speed, wave_axis, is_hovered

def point_cloud_lod_control_interface(lod_level, max_lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, update_lod_callback, export_lod_callback):
    is_hovered = False

    if imgui.begin("Point Cloud LOD Control", True):
        imgui.text("Adjust the Level of Detail (LOD) for the point cloud rendering.")

        # LOD Enable Checkbox
        changed, is_lod_enabled = imgui.checkbox("Enable LOD", is_lod_enabled)
        if changed:
            update_lod_callback(lod_level, is_lod_enabled)

        # LOD Level Slider (only enabled if LOD is enabled)
        if is_lod_enabled:
            changed, lod_level = imgui.slider_int(
                "LOD Level", lod_level, 0, max_lod_level, "LOD = %d"
            )
            if changed:
                update_lod_callback(lod_level, is_lod_enabled)

        # Export LOD Structure Checkbox
        changed, is_export_lod_structure = imgui.checkbox("Export LOD Structure", is_export_lod_structure)
        if not is_export_lod_structure:
            export_lod_directory = ""  # 清空文本框内容
        else:
            # Export format selection
            changed, export_format = imgui.combo("Export Format", export_format, ["Current LOD", "3D Tiles"])

            # Directory selection
            if imgui.button("Browse"):
                root = tk.Tk()
                root.withdraw()
                selected_directory = filedialog.askdirectory(title="Select Export Directory")
                if selected_directory:
                    export_lod_directory = selected_directory
                root.destroy()

            imgui.same_line()
            # 使用输入框显示和编辑导出目录
            buffer_size = 256
            export_lod_directory = imgui.input_text("##export_directory", export_lod_directory, buffer_size)[1]

            # Export button
            if imgui.button("Export"):
                if export_lod_directory:
                    export_lod_callback(export_lod_directory, lod_level, export_format)
                else:
                    imgui.text("Please select a directory first.")

        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, is_hovered

def scene_environment_control_interface(background_color):
    is_hovered = False
    if imgui.begin("Scene Environment Control", True):
        imgui.text("Adjust the scene environment settings:")
        
        # 使用颜色编辑器来调整背景颜色
        changed, background_color = imgui.color_edit3("Background Color", *background_color)
        
        is_hovered = imgui.is_window_hovered()
        imgui.end()
    return background_color, is_hovered

# ImGui 界面
def imgui_interface(mouse_controller, show_point_clouds_tinning_control, show_camera_control, show_point_size_control, \
                    show_wave_control, show_lod_control, show_scene_environment_control, is_thinning_enabled, ds, dh, tinning_level, point_size, simplify_callback, \
                    load_ply_callback, show_depth_scene, depth_range, depth_axis, wave_amplitude, wave_frequency, wave_axis, is_wave_enabled, wave_speed, \
                    lod_level, max_lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, update_lod_callback, fps, export_lod_callback, background_color):


    is_hovered = False

    if imgui.begin_main_menu_bar():
        if imgui.begin_menu("Window", True):
            clicked, show_point_clouds_tinning_control = imgui.menu_item("Show Point Cloud Tinning Controls", None, show_point_clouds_tinning_control, True)
            clicked, show_camera_control = imgui.menu_item("Show Camera Controls", None, show_camera_control, True)
            clicked, show_point_size_control = imgui.menu_item("Show Point Clouds Control", None, show_point_size_control, True)
            clicked, show_wave_control = imgui.menu_item("Show Wave Controls", None, show_wave_control, True)
            clicked, show_lod_control = imgui.menu_item("Show LOD Controls", None, show_lod_control, True)
            clicked, show_scene_environment_control = imgui.menu_item("Show Background Control", None, show_scene_environment_control, True)  
            imgui.end_menu()
        imgui.end_main_menu_bar()

    if show_point_clouds_tinning_control:
        is_thinning_enabled, ds, dh, tinning_level, hovered = point_clouds_tinning_control_interface(is_thinning_enabled, ds, dh, tinning_level, simplify_callback, load_ply_callback, fps)
        is_hovered = is_hovered or hovered

    if show_camera_control:
        hovered = camera_control_interface(mouse_controller)
        is_hovered = is_hovered or hovered

    if show_point_size_control:
        point_size, show_depth_scene, depth_range, depth_axis, hovered = point_clouds_control_interface(point_size, show_depth_scene, depth_range, depth_axis)
        is_hovered = is_hovered or hovered

    if show_wave_control:
        is_wave_enabled, wave_amplitude, wave_frequency, wave_speed, wave_axis, hovered = wave_control_interface(is_wave_enabled, wave_amplitude, wave_frequency, wave_speed, wave_axis)
        is_hovered = is_hovered or hovered

    if show_lod_control:
        lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, hovered = point_cloud_lod_control_interface(
            lod_level, max_lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, update_lod_callback, export_lod_callback
        )
        is_hovered = is_hovered or hovered

    if show_scene_environment_control:  # 新增条件
        background_color, hovered = scene_environment_control_interface(background_color)
        is_hovered = is_hovered or hovered



    return is_thinning_enabled, show_point_clouds_tinning_control, show_camera_control, show_point_size_control, show_wave_control, show_lod_control, show_scene_environment_control, ds, dh, tinning_level, point_size, is_hovered, show_depth_scene, depth_range, depth_axis, wave_amplitude, wave_frequency, wave_axis, is_wave_enabled, wave_speed, lod_level, is_lod_enabled, is_export_lod_structure, export_lod_directory, export_format, background_color


# ---- bridge
# main.py keeps every setting in local variables and passes them through imgui_interface each frame; the bridge
# does the same with STATE. The windows are placed where the repository's imgui.ini keeps them, moved apart.

LAYOUT = {
    "Point Cloud Tinning Controls": (10, 30, 332, 206),
    "Camera Control": (350, 30, 540, 123),
    "Point Cloud LOD Control": (350, 161, 540, 199),
    "Point Clouds Control": (10, 244, 332, 123),
    "Wave Controls": (10, 375, 332, 163),
    "Scene Environment Control": (350, 368, 540, 71),
}
_app = {}


def _number(key, lo, hi):
    return min(hi, max(lo, float(STATE[key])))


def _moved(a, b):
    if isinstance(a, (list, tuple)):
        return len(a) != len(b) or any(_moved(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) > 1e-6
    return a != b


def draw():
    if not _app:
        _app.update(mouse=MouseController(), requests=_Requests())
    mouse, requests = _app["mouse"], _app["requests"]
    for name, (x, y, w, h) in LAYOUT.items():
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
        imgui.set_window_size_named(name, w, h, imgui.ALWAYS)

    given = {
        "show_tinning": bool(STATE["show_tinning"]), "show_camera": bool(STATE["show_camera"]),
        "show_point_clouds": bool(STATE["show_point_clouds"]), "show_wave": bool(STATE["show_wave"]),
        "show_lod": bool(STATE["show_lod"]), "show_environment": bool(STATE["show_environment"]),
        "thinning": bool(STATE["thinning"]), "ds": _number("ds", 0.1, 100.0), "dh": _number("dh", 0.1, 100.0),
        "tinning_level": _number("tinning_level", 0.001, 1.0), "point_size": _number("point_size", 1.0, 10.0),
        "depth_scene": bool(STATE["depth_scene"]), "depth_range": _number("depth_range", 0.1, 100.0),
        "depth_axis": int(_number("depth_axis", 0, 2)), "wave_amplitude": _number("wave_amplitude", 0.0, 10.0),
        "wave_frequency": _number("wave_frequency", 0.0, 10.0), "wave_axis": int(_number("wave_axis", 0, 2)),
        "wave": bool(STATE["wave"]), "wave_speed": _number("wave_speed", 0.0, 1.0),
        "lod_level": int(_number("lod_level", 0, MAX_LOD_LEVEL)), "lod": bool(STATE["lod"]),
        "export_lod": bool(STATE["export_lod"]), "export_directory": str(STATE["export_directory"]),
        "export_format": int(_number("export_format", 0, 1)),
        "background": [float(c) for c in (list(STATE["background"]) + [0.0, 0.0, 0.0])[:3]],
        "zoom": _number("zoom", 0.1, 10.0), "rotation_sensitivity": _number("rotation_sensitivity", 0.1, 5.0),
        "translation_sensitivity": _number("translation_sensitivity", 0.001, 1.0),
    }
    g = given
    mouse.zoom, mouse.rotation_sensitivity = g["zoom"], g["rotation_sensitivity"]
    mouse.translation_sensitivity = g["translation_sensitivity"]

    out = dict(zip(
        ("thinning", "show_tinning", "show_camera", "show_point_clouds", "show_wave", "show_lod", "show_environment",
         "ds", "dh", "tinning_level", "point_size", "is_hovered", "depth_scene", "depth_range", "depth_axis",
         "wave_amplitude", "wave_frequency", "wave_axis", "wave", "wave_speed", "lod_level", "lod", "export_lod",
         "export_directory", "export_format", "background"),
        imgui_interface(                                    # the original
            mouse, g["show_tinning"], g["show_camera"], g["show_point_clouds"], g["show_wave"], g["show_lod"],
            g["show_environment"], g["thinning"], g["ds"], g["dh"], g["tinning_level"], g["point_size"],
            requests.simplify, requests.load_ply, g["depth_scene"], g["depth_range"], g["depth_axis"],
            g["wave_amplitude"], g["wave_frequency"], g["wave_axis"], g["wave"], g["wave_speed"], g["lod_level"],
            MAX_LOD_LEVEL, g["lod"], g["export_lod"], g["export_directory"], g["export_format"], requests.update_lod,
            float(STATE["fps"]), requests.export_lod, g["background"])))
    out.update(zoom=mouse.zoom, rotation_sensitivity=mouse.rotation_sensitivity,
               translation_sensitivity=mouse.translation_sensitivity)
    for key, value in out.items():
        if key in given and _moved(value, given[key]):
            STATE[key] = list(value) if key == "background" else value
