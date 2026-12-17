"""PyPlasmaFractal: real-time fractal noise visuals with feedback warping, driven from a floating control panel.

Ported from https://github.com/zett42/PyPlasmaFractal at 5b6a18e1687622352784c4ac50ede4f4d1f6bd19,
PyPlasmaFractal/gui/plasma_fractal_gui.py, gui/tabs/*.py, gui/common/*.py and the GUI helpers in mylib/gui and mylib/color.
Copyright (c) 2024 zett42 (https://github.com/zett42). MIT licence: the text is in the LICENSE beside this file.
"""
import meltygui_imgui as imgui
import colorsys
import datetime
import math
import re
from collections import namedtuple
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum, auto
from typing import *

import numpy as np

TITLE = "PyPlasmaFractal"
SIZE = (1280, 880)          # the window size the application saved last (window_config.ini); its README screenshot is larger still
STATE = {
    "tab": "Feedback",                  # Noise, Feedback, Color, Presets, Recording
    "paused": False,
    "speed": 0.104,
    "fps": 58.0,                        # measured frame rate; 0 shows "FPS: N/A"
    "noise_algorithm": "simplex_perlin_3d",
    "octaves": 4,
    "brightness": 1.256,
    "enable_feedback": True,            # Feedback tab: all settings or a note; Color tab: feedback colour header
    "enable_blur": False,               # Feedback tab: blur sliders
    "warp_function": "swirl",           # Feedback tab: its parameter sliders
    "color_function": "gradient2",      # Color tab: its parameter controls and groups
    "user_presets": ["my flow", "night storm", "aurora 2", "test swirl"],
    "selected_preset": 28,              # index into the 26 built-ins then the user presets, -1 for none
    "preset_name": "aurora 2",
    "preset_error": "",
    "resolution": "Full HD 1080p",      # Recording tab; "Custom" shows width and height inputs
    "recording": False,
    "recording_time": 12,
    "confirm_reset": False,             # the "Confirm Reset" dialog of "Reset to Defaults"
}

FONTS = {"roboto": ("sans", 20)}        # the application replaces the default font with Roboto-Regular at 20 px
FONT = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data.

APP_DIR = "/opt/PyPlasmaFractal"                              # resource_path(''): where the bundled presets live
USER_DIR = "/home/user/.local/share/PyPlasmaFractal"          # appdirs.user_data_dir('PyPlasmaFractal', 'zett42')

BUILTIN_PRESETS = [
    "chemical reaction", "colorful flow 2", "colorful flow", "colorful mess", "complex cloud system",
    "deep patterns", "deep spirals", "flow painting", "hot planet", "hypnotic spirals",
    "kaleidoscope 11 (variance)", "kaleidoscope 1", "kaleidoscope 6", "lanes", "noisy spirals",
    "non-linear derivative flow 3", "non-linear derivative flow", "phase shift", "plasma storms", "recursion",
    "sigmoid cloud turbulence", "sigmoid streams", "slowly transforming flow", "smooth fractal stream",
    "star swirl", "strange matter",
]

PRESET_DIRS = {                                               # directory -> preset names, as the storage lists them
    APP_DIR + "/presets": list(BUILTIN_PRESETS),
    USER_DIR + "/presets": [],
}

FILES = {                                                     # what exists on disk
    USER_DIR + "/videos/Capture_241103_2147.mp4",
    USER_DIR + "/videos/Capture_241029_2310.mp4",
    USER_DIR + "/videos/flow painting take 2.mp4",
}


class Path:                                                   # POSIX paths without a disk: exists() looks in FILES
    def __init__(self, *segments):
        text = ""
        for segment in (str(s) for s in segments):
            text = segment if segment.startswith("/") or not text else text.rstrip("/") + "/" + segment
        text = re.sub("/+", "/", text)
        self._text = text.rstrip("/") or ("/" if text.startswith("/") else ".")

    def __str__(self):
        return self._text

    def __repr__(self):
        return f"Path({self._text!r})"

    def __eq__(self, other):
        return isinstance(other, Path) and other._text == self._text

    def __hash__(self):
        return hash(self._text)

    def __truediv__(self, other):
        return Path(self._text, other)

    def __rtruediv__(self, other):
        return Path(other, self._text)

    @property
    def anchor(self):
        return "/" if self._text.startswith("/") else ""

    @property
    def parts(self):
        names = [n for n in self._text.split("/") if n and n != "."]
        return tuple([self.anchor] + names) if self.anchor else tuple(names)

    @property
    def name(self):
        return "" if self._text in ("/", ".") else self._text.rsplit("/", 1)[-1]

    @property
    def stem(self):
        name = self.name
        dot = name.rfind(".")
        return name[:dot] if dot > 0 else name

    def exists(self):
        return self._text in FILES or any(f.startswith(self._text + "/") for f in FILES)


PurePath = Path


class logging:                                                # the log goes nowhere
    @staticmethod
    def debug(*args, **kwargs):
        pass

    info = warning = error = debug


class os:                                                     # the shell: opening a folder is recorded, nothing runs
    sep = "/"
    requests = []

    @staticmethod
    def startfile(path):
        os.requests.append(("startfile", str(path)))

    @staticmethod
    def system(command):
        os.requests.append(("system", command))
        return 0


class platform:
    @staticmethod
    def system():
        return "Linux"


class time:                                                   # the clock stands still, so the panel never fades out
    @staticmethod
    def time():
        return 1730670420.0


Vec2 = namedtuple('Vec2', ['x', 'y'])


class ShaderFunctionType(Enum):
    NOISE = 'noise'
    BLEND = 'blend'
    WARP  = 'warp'
    COLOR = 'color'


class ConfigPathManager:
    def __init__(self, app_name, app_author, app_specific_path=None):
        self.app_name = app_name
        self.app_author = app_author
        self.user_specific_path = Path(USER_DIR)
        self.app_specific_path = Path(app_specific_path) if app_specific_path is not None else None


class JsonFileStorage:                                        # a folder of .json presets, listed from PRESET_DIRS
    def __init__(self, directory, list_extension=True):
        self.directory = Path(directory)
        self.list_extension = list_extension

    def list(self):
        return list(PRESET_DIRS.setdefault(str(self.directory), []))

    def exists(self, filename):
        return filename in self.list()

    def load(self, filename):
        return dict(CONFIG)

    def save(self, data, filename):
        names = PRESET_DIRS.setdefault(str(self.directory), [])
        if filename not in names:
            names.append(filename)

    def delete(self, filename):
        PRESET_DIRS.setdefault(str(self.directory), []).remove(filename)

    def get_full_path(self, filename):
        return str(self.directory / (filename + '.json'))


class StorageSourceManager:
    @dataclass(frozen=True)
    class Item:
        name: str
        storage: Any

    def __init__(self, app_storage, user_storage):
        self.app_storage = app_storage
        self.user_storage = user_storage

    def list(self, storages=None):
        storages = storages or [self.app_storage, self.user_storage]
        items = []
        for storage in storages:
            items.extend(self.Item(name=name, storage=storage) for name in storage.list())
        return items


# The shader function descriptors (shaders/*/*.descr.json), the data the function combos and parameter controls show.

def P(name, display_name, param_type, default, min=None, max=None, logarithmic=False, description=""):
    return dict(name=name, display_name=display_name, param_type=param_type, default=default,
                min=min, max=max, logarithmic=logarithmic, description=description)


NOISE_DESCR = {"description": "Noise Algorithms", "functions": {
    "perlin_3d": {"display_name": "Perlin", "description": "Generates smooth, gradient noise.", "params": []},
    "simplex_perlin_3d": {"display_name": "Simplex", "description": "A variation of Perlin noise with more variety and contrast.", "params": []},
    "cellular_3d": {"display_name": "Cellular", "description": "Produces a pattern based on cell-like structures.", "params": []},
    "value_3d": {"display_name": "Value", "description": "A simple noise algorithm that produces a grid-like pattern.", "params": []},
}}

BLEND_DESCR = {"description": "Blend functions that define how colors from previous and current frame are mixed.", "functions": {
    "linear": {"display_name": "Linear", "description": "Linearly blends the current frame's color with the previous frame's color based on an alpha value.", "params": [
        P("alpha", "Feedback Decay", "float", 0.01, 0.0, 1.0, True, "Alpha value for linear blending.\nHigher values give more influence to the current frame.")]},
    "additive": {"display_name": "Additive", "description": "Adds the current frame's color to the previous frame's color, scaled by an alpha value.", "params": [
        P("alpha", "Feedback Decay", "float", 0.1, 0.0, 1.0, True, "Alpha value for additive blending.\nHigher values increase the current frame's influence.")]},
    "sigmoid": {"display_name": "Sigmoid", "description": "Blends colors from the current frame using a sigmoid function for contrast control, influenced by the previous frame's luminance.", "params": [
        P("alpha", "Feedback Decay", "float", 0.02, 0.0, 1.0, True, "Base alpha value for sigmoid blending."),
        P("steepness", "Feedback Steepness", "float", 0.1, 0.0, 1.0, False, "Steepness of the sigmoid function.\nHigher values create a steeper curve."),
        P("midpoint", "Feedback Midpoint", "float", 0.5, 0.0, 1.0, False, "Midpoint of the sigmoid function.\nAdjusts the central point of the curve.")]},
}}

NOISE_PARAMS = [
    P("noise_speed", "Speed", "float", 1.0, 0.0, 5.0, True, "Noise animation speed"),
    P("noise_scale", "Scale", "float", 1.0, 0.0, 10.0, True, "Adjust the scale of the noise"),
    P("noise_octaves", "Num. Octaves", "int", 1, 1, 10, False, "Set the number of noise octaves for fractal generation"),
    P("noise_gain", "Gain/Octave", "float", 0.5, 0.0, 1.0, False, "Adjust the gain applied to the noise value produced by each octave"),
    P("noise_position_scale_factor", "Pos. Scale/Octave", "float", 2.0, 0.0, 10.0, True, "Adjust the position scale applied to each octave"),
    P("noise_rotation_angle_increment", "Rotation/Octave", "float", 0.1, 0.0, 6.28318530718, False, "Adjust the rotation angle increment applied to each octave"),
    P("noise_time_scale_factor", "Time Scale/Octave", "float", 1.0, 0.0, 10.0, True, "Adjust the time scale factor applied to each octave"),
    P("noise_time_offset_increment", "Time Offset/Octave", "float", 0.1, 0.0, 10.0, False, "Adjust the time offset increment applied to each octave"),
]
NOISE_GROUP = [p["name"] for p in NOISE_PARAMS]

COLOR_DESCR = {"description": "Color mapping functions that convert grayscale values to colors", "functions": {
    "grayscale": {"display_name": " Grayscale", "description": "Grayscale output", "params": []},
    "gradient2": {"display_name": "Color Gradient (2 Colors)", "description": "Maps grayscale values to a gradient between two colors", "params": [
        P("start_color", "Low Color", "color", [0.0, 0.0, 0.0, 1.0], description="Color for minimum grayscale value"),
        P("end_color", "High Color", "color", [1.0, 0.8, 0.3, 1.0], description="Color for maximum grayscale value")]},
    "gradient3": {"display_name": "Color Gradient (3 Colors)", "description": "Maps grayscale values to a gradient between three colors", "params": [
        P("start_color", "Low Color", "color", [0.0, 0.0, 0.0, 1.0], description="Color for minimum grayscale value"),
        P("mid_color", "Middle Color", "color", [0.5, 0.3, 1.0, 1.0], description="Color for intermediary grayscale value"),
        P("end_color", "High Color", "color", [1.0, 0.8, 0.3, 1.0], description="Color for maximum grayscale value"),
        P("mid_position", "Position of mid color", "float", 0.5, 0.0, 1.0, description="Position of middle color in the gradient")]},
    "gradient2_noise": {"display_name": "Noisy Colors (Hue Shift)", "description": "Uses animated noise to dynamically shift the hue of the \"high\" color.",
        "param_groups": [{"display_name": "Color Settings", "params": ["start_color", "end_color", "hue_shift_factor"]},
                         {"display_name": "Noise Settings", "params": NOISE_GROUP}],
        "params": [
            P("start_color", "Low Color", "color", [0.0, 0.0, 0.0, 1.0], description="Color for minimum grayscale value"),
            P("end_color", "High Color", "color", [1.0, 0.8, 0.3, 1.0], description="Color for maximum grayscale value"),
            P("hue_shift_factor", "Hue Shift Factor", "float", 0.1, 0.0, 10.0, True, "Factor to scale the hue shift based on noise value")] + NOISE_PARAMS},
    "gradient3_noise": {"display_name": "Noisy Colors (Discrete)", "description": "Spatially distributes the three \"high\" colors using animated noise.",
        "param_groups": [{"display_name": "Color Settings", "params": ["start_color", "end_color1", "end_color2", "end_color3"]},
                         {"display_name": "Noise Settings", "params": NOISE_GROUP}],
        "params": [
            P("start_color", "Low Color", "color", [0.0, 0.0, 0.0, 1.0], description="Color for minimum grayscale value"),
            P("end_color1", "High Color 1", "color", [1.0, 0.8, 0.3, 1.0], description="First color for maximum grayscale value"),
            P("end_color2", "High Color 2", "color", [0.3, 0.8, 1.0, 1.0], description="Second color for maximum grayscale value"),
            P("end_color3", "High Color 3", "color", [0.8, 0.3, 1.0, 1.0], description="Third color for maximum grayscale value")] + NOISE_PARAMS},
}}

SWIRL = [P("radial_strength", "Radial Strength", "float", 0.02, 0.0, 1.0, True, "Controls the strength of the radial component of the swirl effect."),
         P("swirl_strength", "Swirl Strength", "float", 0.08, 0.0, 1.0, True, "Determines the intensity of the angular distortion in the swirl.")]
TRANSITION = [P("transition_sharpness", "Transition Sharpness", "float", 0.0, 0.0, 1.0, True, "Adjusts the sharpness of the transition effect."),
              P("transition_point", "Transition Point", "float", 0.5, 0.0, 1.0, False, "Sets the midpoint for the sigmoid transition, controlling where the transition occurs.")]
ISOLATION = P("isolation_factor", "Isolation Factor", "float", 0.0, 0.0, 1.0, True, "Adjusts how localized the swirl effect is within the texture.")

WARP_DESCR = {"description": "Feedback warp functions", "functions": {
    "offset_deriv": {"display_name": "Offset Derivatives", "description": "Applies a simple offset to texture coordinates based on noise derivatives.", "params": [
        P("amplitude", "Amplitude", "float", 0.02, 0.0, 1.0, True, "Controls the scale of the offset applied to texture coordinates."),
        P("isolation_factor", "Isolation Factor", "float", 1.0, 0.0, 10.0, False, "Controls the isolation of the transformations around the noise centers."),
        P("isolation_midpoint", "Isolation Midpoint", "float", 0.5, 0.0, 1.0, False, "Sets the midpoint for the sigmoid function that controls noise isolation."),
        P("angle", "Rotation Angle", "angle", 1.570796326795, 0.0, 3.141592653589, False, "Rotates the derivative vectors by this angle."),
        P("angle_modulation", "Angle Modulation", "float", 0.0, -1.0, 1.0, True, "Controls how much the noise value modulates the rotation angle.")]},
    "offset": {"display_name": "Offset", "description": "Applies an offset to texture coordinates based on noise values.", "params": [
        P("amplitude", "Amplitude", "float", 0.05, 0.0, 1.0, True, "A scalar that scales the noise values to control the extent of the offset.")]},
    "polar": {"display_name": "Polar", "description": "Applies a polar-based offset to texture coordinates, influenced by noise values. This creates a circular pattern warp.", "params": [
        P("radial_strength", "Radial Strength", "float", 0.02, 0.0, 1.0, True, "Scales the radial component of the offset, affecting how far from the original position the warp can move."),
        P("rotation_factor", "Rotation Factor", "float", 0.1, 0.0, 1.0, True, "Scales the angular component of the distortion, determining the rotational influence of the noise's angular value.")]},
    "kaleidoscope": {"display_name": "Kaleidoscope", "description": "Creates a kaleidoscope-like effect by projecting the feedback texture into repeating cellular regions", "params": [
        P("strength", "Scale", "float", 0.1, -3.0, 3.0, True, "Controls the scale of the cellular projection effect."),
        P("sharpness", "Cell Sharpness", "float", 2.0, 0.01, 10.0, True, "Controls how sharply the effect transitions between cells."),
        P("distortion", "Cell Distortion", "float", 0.2, 0.0, 10.0, True, "Adds variation to the projection effect within each cell."),
        P("rotation", "Rotation", "angle", 0.0, -3.141592654, 3.141592653, True, "Rotates the cellular projection pattern"),
        P("noise_rotation", "Noise Rotation", "angle", 0.0, -3.141592654, 3.141592653, True, "Controls how much the noise value influences the rotation"),
        P("border_size", "Border Size", "float", 0.0, 0.0, 1.0, False, "Controls the border effect strength (0.0 = no border effect, 1.0 = maximum border effect)"),
        P("border_fade", "Border Fade Width", "float", 0.1, 0.01, 0.5, False, "Width of the border fade transition")]},
    "swirl": {"display_name": "Swirl", "description": "Applies a swirling effect, useful to simulate the flow effect of liquids or gases.", "params": SWIRL + [ISOLATION]},
    "swirl_sigmoid": {"display_name": "Swirl Sigmoid", "description": "Swirling effect with sigmoid transition for smooth blending.", "params": SWIRL + TRANSITION},
    "swirl_sigmoid_distorted": {"display_name": "Swirl Sigmoid Distorted", "description": "Combines swirling with sigmoid transitions and additional noise distortions.", "params": SWIRL + TRANSITION + [
        P("error_scale", "Error Scale", "float", 0.0, 0.0, 1.0, True, "Scales the effect of noise-based error on the texture coordinates."),
        P("error_threshold", "Error Threshold", "float", 0.0, 0.0, 1.0, True, "Defines the threshold at which the error effect begins to apply."),
        P("error_midpoint", "Error Midpoint", "float", 0.5, 0.0, 1.0, False, "Sets the midpoint for the sigmoid function controlling error transitions."),
        P("error_strength", "Error Strength", "float", 0.3, 0.0, 1.0, True, "Magnifies the impact of the noise-induced error on the angular displacement."),
        P("error_speed", "Error Speed", "float", 0.3, 0.0, 1.0, True, "Modifies the speed at which the error pattern evolves over time.")]},
    "swirl_hue": {"display_name": "Swirl Hue", "description": "Swirling effect with strength dependent on the hue of the noise color.", "params": SWIRL + [ISOLATION,
        P("hue", "Hue", "color", [1.0, 0.0, 0.0, 1.0], 0.0, 1.0, False, "The target hue to influence the swirl strength."),
        P("hue_range", "Hue Range", "float", 0.2, 0.0, 1.0, False, "The range within which the hue affects the swirl strength."),
        P("hue_base_factor", "Hue Base Factor", "float", 0.1, 0.0, 1.0, False, "A base factor added to the final swirl strength factor.")]},
}}


class ParamType:
    def __init__(self, name):
        self.name = name


class FunctionParam:
    def __init__(self, attributes):
        for key, value in attributes.items():
            setattr(self, key, value)
        self.param_type = ParamType(attributes['param_type'])
        convert = {'int': int, 'float': float, 'angle': float, 'color': list}[self.param_type.name]
        self.default = convert(self.default)


class ParamGroup:
    def __init__(self, display_name=""):
        self.display_name = display_name
        self.params = []


class FunctionInfo:
    def __init__(self, attributes, category=None):
        self.display_name = attributes['display_name']
        self.description = attributes['description']
        self.category = category
        self.params = [FunctionParam(param) for param in attributes['params']]
        self.param_groups = []
        by_name = {p.name: p for p in self.params}
        grouped = set()
        for group_info in attributes.get('param_groups', []):
            group = ParamGroup(group_info['display_name'])
            group.params = [by_name[name] for name in group_info['params']]
            grouped.update(group_info['params'])
            self.param_groups.append(group)
        ungrouped = [p for p in self.params if p.name not in grouped]
        if ungrouped or not self.param_groups:
            group = ParamGroup()
            group.params = ungrouped
            self.param_groups.append(group)


class FunctionRegistry:
    def __init__(self, descriptor, category=None):
        self.description = descriptor["description"]
        self.category = category
        self.functions = {key: FunctionInfo(info, category) for key, info in descriptor["functions"].items()}

    def get_function_keys(self):
        return list(self.functions.keys())

    def has_function(self, key):
        return key in self.functions

    def get_function_info(self, key):
        return self.functions[key]

    def get_all_param_defaults(self):
        return {key: {param.name: (list(param.default) if isinstance(param.default, list) else param.default)
                      for param in info.params}
                for key, info in self.functions.items()}


class SerializableConfig:
    def to_dict(self):
        return {key: (value.to_dict() if isinstance(value, SerializableConfig) else value)
                for key, value in self.__dict__.items() if not key.startswith('_')}

    def merge_dict(self, source):
        for key, value in source.items():
            current = getattr(self, key, None)
            if isinstance(current, SerializableConfig) and isinstance(value, dict):
                current.merge_dict(value)
            elif isinstance(current, dict) and isinstance(value, dict):
                for name, inner in value.items():
                    if isinstance(current.get(name), dict) and isinstance(inner, dict):
                        current[name].update({k: v for k, v in inner.items() if k in current[name]})
            elif hasattr(self, key):
                setattr(self, key, value)


class FractalNoiseParams(SerializableConfig):
    def __init__(self):
        self.noise_algorithm = 'perlin_3d'
        self.octaves = 1
        self.gain = 0.5
        self.variance = 0.0
        self.time_scale_factor = 1.0
        self.position_scale_factor = 2.0
        self.rotation_angle_increment = 0.0
        self.time_offset_increment = 12.0
        self.scale = 2.0
        self.speed = 1.0
        self.time_offset = 0.0


class PlasmaFractalParams(SerializableConfig):
    def __init__(self, shader_function_registries):
        self._shader_function_registries = shader_function_registries
        self._noise_function_registry = shader_function_registries[ShaderFunctionType.NOISE]
        self._blend_function_registry = shader_function_registries[ShaderFunctionType.BLEND]
        self._warp_function_registry  = shader_function_registries[ShaderFunctionType.WARP]
        self._color_function_registry = shader_function_registries[ShaderFunctionType.COLOR]
        self.speed = 1.0
        self.noise = FractalNoiseParams()
        self.noise.noise_algorithm = self._noise_function_registry.get_function_keys()[0]
        self.warp_noise = FractalNoiseParams()
        self.warp_noise.noise_algorithm = self._noise_function_registry.get_function_keys()[0]
        self.warp_noise.gain = 0.3
        self.warp_noise.time_offset = 42.0
        self.brightness = 1.0
        self.contrast_steepness = 10.0
        self.contrast_midpoint = 0.5
        self.enable_feedback = False
        self.show_only_warp_noise = False
        self.feedback_function = self._blend_function_registry.get_function_keys()[0]
        self.feedback_params = self._blend_function_registry.get_all_param_defaults()
        self.enable_feedback_color_adjust = False
        self.feedback_hue_shift = 0.0
        self.feedback_saturation = 0.0
        self.enable_feedback_blur = False
        self.feedback_blur_radius = 2
        self.feedback_blur_radius_power = 1.0
        self.warp_function = self._warp_function_registry.get_function_keys()[0]
        self.warp_params = self._warp_function_registry.get_all_param_defaults()
        self.color_function = self._color_function_registry.get_function_keys()[0]
        self.color_params = self._color_function_registry.get_all_param_defaults()
        self.directional_warp = Vec2(0.0, 0.0)

    def apply_defaults(self):
        self.__init__(self._shader_function_registries)


# fractal_config.json as the last session left it: the built-in preset "hot planet", slightly edited.
CONFIG = {
    "speed": 0.104,
    "noise": {"noise_algorithm": "simplex_perlin_3d", "octaves": 4, "gain": 0.5, "time_scale_factor": 1.581,
              "position_scale_factor": 2.0, "rotation_angle_increment": 0.0, "time_offset_increment": 12.0,
              "scale": 0.951, "speed": 1.0, "time_offset": 0.0},
    "warp_noise": {"noise_algorithm": "perlin_3d", "octaves": 8, "gain": 0.366, "time_scale_factor": 1.827,
                   "position_scale_factor": 2.012, "rotation_angle_increment": 0.0, "time_offset_increment": 12.0,
                   "scale": 0.402, "speed": 0.25, "time_offset": 42.0},
    "brightness": 1.256, "contrast_steepness": 21.747, "contrast_midpoint": 0.516,
    "enable_feedback": True, "show_only_warp_noise": False,
    "feedback_function": "sigmoid",
    "feedback_params": {"sigmoid": {"alpha": 0.013, "steepness": 0.312, "midpoint": 0.5}},
    "enable_feedback_color_adjust": True, "feedback_hue_shift": -0.015, "feedback_saturation": 0.0,
    "enable_feedback_blur": False, "feedback_blur_radius": 2, "feedback_blur_radius_power": 1.0,
    "warp_function": "swirl",
    "warp_params": {"swirl": {"radial_strength": 0.219, "swirl_strength": 0.02, "isolation_factor": 0.077},
                    "swirl_hue": {"radial_strength": 0.083, "swirl_strength": 0.079, "isolation_factor": 0.117,
                                  "hue": [0.98, 1.0, 0.302, 1.0], "hue_range": 0.245, "hue_base_factor": 0.321}},
    "color_function": "gradient2",
    "color_params": {"gradient2": {"start_color": [0.075, 0.0, 0.151, 1.0], "end_color": [1.0, 0.8, 0.3, 1.0]},
                     "gradient3": {"start_color": [0.0, 0.0, 0.0, 1.0], "mid_color": [0.514, 0.012, 0.0, 1.0],
                                   "end_color": [1.0, 0.8, 0.3, 1.0], "mid_position": 0.5},
                     "gradient2_noise": {"start_color": [0.0, 0.0, 0.0, 1.0], "end_color": [0.361, 0.3, 1.0, 1.0],
                                         "hue_shift_factor": 0.182},
                     "gradient3_noise": {"start_color": [0.0, 0.0, 0.0, 1.0], "end_color1": [0.98, 1.0, 0.3, 1.0],
                                         "end_color2": [0.0, 0.271, 1.0, 1.0], "end_color3": [0.577, 0.076, 1.0, 1.0],
                                         "noise_speed": 0.279, "noise_octaves": 2}},
    "directional_warp": [0.0, 0.0],
}

# ---- original
# The application's interface code, as published.


# -- mylib/gui/ansi_style.py

class AnsiStyle:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    UNDERLINE = "\033[4m"
    REVERSED = "\033[7m"

    # Foreground colors
    FG_BLACK = "\033[30m"
    FG_RED = "\033[31m"
    FG_GREEN = "\033[32m"
    FG_YELLOW = "\033[33m"
    FG_BLUE = "\033[34m"
    FG_MAGENTA = "\033[35m"
    FG_CYAN = "\033[36m"
    FG_WHITE = "\033[37m"

    # Bright foreground colors
    FG_BRIGHT_RED = "\033[1;31m"
    FG_BRIGHT_GREEN = "\033[1;32m"
    FG_BRIGHT_YELLOW = "\033[1;33m"
    FG_BRIGHT_BLUE = "\033[1;34m"
    FG_BRIGHT_MAGENTA = "\033[1;35m"
    FG_BRIGHT_CYAN = "\033[1;36m"
    FG_BRIGHT_WHITE = "\033[1;37m"

    # Background colors
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"


# -- mylib/gui/trim_string.py

def trim_text_with_ellipsis(text: str, max_width: int, calc_text_width: Callable[[str], int], ellipsis: str = '...', trim_start: bool = False) -> str:
    """
    Trims the given text to fit within the specified maximum width, adding an ellipsis if necessary.

    Args:
        text (str): The original text to be trimmed.
        max_width (int): The maximum width allowed for the trimmed text.
        calc_text_width (Callable[[str], int]): A function that calculates the width of a given text.
        ellipsis (str, optional): The ellipsis string to be added when the text is trimmed. Defaults to '...'.
        trim_start (bool, optional): Specifies whether the trimming should start from the beginning of the text. 
            If False, the trimming will start from the end of the text. Defaults to False.

    Returns:
        str: The trimmed text with an ellipsis if necessary.
    """

    # Check if the original text is within the allowed width, if so return it directly
    if calc_text_width(text) <= max_width:
        return text

    # If the allowed width is less than the ellipsis width, simply return the ellipsis
    if max_width < calc_text_width(ellipsis):
        return ellipsis

    # Setup initial bounds for binary search
    low, high = 0, len(text)

    # Function to construct the trimmed text based on the direction of trimming
    def get_trimmed_text(mid):
        if trim_start:
            return ellipsis + text[mid:]
        else:
            return text[:mid] + ellipsis

    # Binary search to find the optimal trim point
    while low < high:
        mid = (low + high) // 2
        trimmed_text = get_trimmed_text(mid)
        measured_width = calc_text_width(trimmed_text)

        if measured_width > max_width:
            if trim_start:
                low = mid + 1
            else:
                high = mid
        else:
            if trim_start:
                high = mid
            else:
                low = mid + 1

    # Check last adjustment to confirm within width
    # Binary search might terminate with low equal to high or low just one more than high
    # so we check both conditions:
    best_fit = get_trimmed_text(low if low < len(text) else high)
    if calc_text_width(best_fit) > max_width:
        best_fit = get_trimmed_text(high if trim_start else low - 1)

    return best_fit


def trim_path_with_ellipsis(path: Union[Path, str], max_width: int, calc_text_width: Callable[[str], int], ellipsis: str = '...') -> str:
    """
    Trims a given path to fit within a maximum width, replacing parts by an ellipsis if necessary.

    Args:
        path (str): The path to be trimmed.
        max_width (int): The maximum width of the trimmed path.
        calc_text_width (Callable[[str], int]): A function that calculates the display width of a string.
        ellipsis (str, optional): The ellipsis string to be added when the path is trimmed. Defaults to '...'.

    Returns:
        str: The trimmed path.

    """
    path = str(path)
    
    # Check if the original path is within the allowed width, if so return it directly
    if calc_text_width(path) <= max_width:
        return path

    # Parse the input path into parts using PurePath
    path_obj = PurePath(path)
    parts = path_obj.parts
    if not parts:
        return ''

    # Calculate the display width of the ellipsis and the path separator
    ellipsis_width = calc_text_width(ellipsis)
    separator_width = calc_text_width(os.sep)
    
    # Calculate the display width of the path anchor (e.g., drive letter or root directory)
    anchor = path_obj.anchor
    anchor_width = calc_text_width(anchor)

    # Initialize with the last part (filename or deepest directory)
    trimmed_path_obj = PurePath(parts[-1])
    trimmed_path_width = calc_text_width(str(trimmed_path_obj))

    # Check if adding ellipsis to the last part already exceeds the width limit
    if trimmed_path_width + ellipsis_width > max_width:
        # Fall back to trimming the last part directly
        return trim_text_with_ellipsis(str(trimmed_path_obj), max_width, calc_text_width, ellipsis, trim_start=True)

    # Check if adding anchor, last part, and ellipsis exceeds the width limit
    if trimmed_path_width + anchor_width + ellipsis_width > max_width:
        # Remove all parts except the last one
        return str(PurePath(ellipsis) / trimmed_path_obj)

    # Construct the trimmed path by including as many parts as possible without exceeding max_width

    current_width = anchor_width + separator_width + trimmed_path_width

    for part in reversed(parts[:-1]):
        part_width = calc_text_width(str(part))
        if part_width + ellipsis_width + current_width > max_width:
            break

        trimmed_path_obj = PurePath(part) / trimmed_path_obj
        current_width += separator_width + part_width 

    # Return the final trimmed path
    return str(PurePath(anchor) / ellipsis / trimmed_path_obj)


# -- mylib/color/adjust_color.py

def modify_rgba_color_hsv(color_rgba: Tuple[float, float, float, float], 
                          hue_shift: float, saturation_factor: float, value_factor: float) -> Tuple[float, float, float, float]:
    """
    Modify the given RGBA color using HSV color space.

    Args:
        color_rgba (tuple): The RGBA color to modify, represented as a tuple of (r, g, b, a).
        hue_shift (float): The amount to shift the hue value by. Should be in the range [0, 1].
        saturation_factor (float): The factor to scale the saturation value by. Should be in the range [0, 1].
        value_factor (float): The factor to scale the value (brightness) value by. Should be in the range [0, 1].

    Returns:
        tuple: The modified RGBA color, represented as a tuple of (r, g, b, a).
    """
    
    # Convert RGB to HSV, assuming color_rgba is (r, g, b, a)
    r, g, b, a = color_rgba
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    
    # Modify the HSV values
    h = (h + hue_shift) % 1.0  # Hue is a circular value
    s = min(1.0, max(0.0, s * saturation_factor))  # Clamp saturation to [0, 1]
    v = min(1.0, max(0.0, v * value_factor))  # Clamp value to [0, 1]

    # Convert HSV back to RGB and return with original alpha
    r, g, b = colorsys.hsv_to_rgb(h, s, v)

    # Return the modified color with the original alpha
    return (r, g, b, a)


def sigmoid_contrast(x: float, contrast_steepness: float, contrast_midpoint: float) -> float:
    """
    Apply sigmoid-based contrast to values between 0 and 1.

    Parameters:
    x (float): The input value.
    contrast_steepness (float): The steepness of the sigmoid function.
    contrast_midpoint (float): The midpoint of the sigmoid function.

    Returns:
    float: The contrast-adjusted value.
    """
    return 1.0 / (1.0 + math.exp(-contrast_steepness * (x - contrast_midpoint)))


# -- mylib/gui/notification_manager.py

# Define a type variable for the notification key
Key = TypeVar('Key')

class NotificationManager(Generic[Key]):
    """
    A class that manages notifications, storing arbitrary data for each notification.
    Keys of the notifications are of type Key.
    
    Attributes:
        notifications (dict): A dictionary to store arbitrary data associated with notifications.
    """

    def __init__(self):
        # Initialize the dictionary to store notification data
        self.notifications: Dict[Key, Any] = {}


    def push_notification(self, notification: Key, data: Optional[Any] = None) -> None:
        """
        Add or update a notification with associated data.
        
        Args:
            notification (Key): The identifier for the notification.
            data (Any): Arbitrary data to associate with the notification.
        """
        # To ensure pull_notification returns a value, we store a boolean True if no data is provided
        self.notifications[notification] = data if data is not None else True
        

    def pull_notification(self, notification: Key) -> Optional[Any]:
        """
        Retrieve the data for a notification and remove it from active notifications.
        
        Args:
            notification (Key): The notification to retrieve data for.

        Returns:
            Optional[Any]: The data associated with the notification, or None if the notification does not exist.
        """          
        return self.notifications.pop(notification, None)


    def peek_notification(self, notification: Key) -> Optional[Any]:
        """
        Retrieve the data for a notification without removing it from active notifications.
        It can also be used to check if a notification exists, by checking for None return value.
        
        Args:
            notification (Key): The notification to retrieve data for.

        Returns:
            Optional[Any]: The data associated with the notification, or None if the notification does not exist.
        """
        return self.notifications.get(notification, None)


# -- gui/common/common_types.py

class GuiNotification(Enum):
    """Notification types for the GUI notification manager"""
    NEW_PRESET_LOADED = auto()         # Send by the GUI when a new preset is loaded
    RECORDING_STATE_CHANGED = auto()   # Send by the GUI when the recording state changes
    RECORDING_ERROR = auto()           # Received by the GUI when an error occurs during recording
    LOAD_CONFIG_ERROR = auto()         # Received by the GUI when an error occurs while loading the configuration


# -- mylib/gui/icons.py

class Icons:
    """
    A class to manage Material Design Icons unicode mappings as static attributes, and merge the font automatically.
    Static attributes represent common icons as Unicode strings, simplifying usage in GUI elements or text.
    """
    # Static attributes for icon unicode strings
    WARNING = "\U000F0026"
    ERROR = "\U000F0025"
    ALERT_REMOVE = "\U000F14BC"
    # Add more icon attributes here...


    @staticmethod
    def merge_font(fonts_dir: Union[Path, str], font_file_name: Union[Path, str] = 'MaterialDesignIconsDesktop.ttf', font_size: int = 28) -> None:
        """
        Merge the Material Design Icons font with default fonts in an imgui application using the glyph ranges
        determined from the icon code points.

        Args:
        fonts_dir (Path, str): Directory where the icon font file is stored.
        font_file_name (Path, str): Name of the Material Design Icons font file to be used.
        font_size (int): Size of the font.
        """
        fonts = imgui.get_io().fonts

        # Path to the font file
        font_path = Path(fonts_dir) / font_file_name
        glyph_ranges = Icons._determine_glyph_ranges()

        # Convert list of tuples into a flat, zero-terminated array
        flat_glyph_ranges = []
        for start, end in glyph_ranges:
            flat_glyph_ranges.extend([start, end])
        flat_glyph_ranges.append(0)  # Zero-terminate the array
        
        # Define glyph ranges for specific icons
        glyph_range_object = imgui.core.GlyphRanges(flat_glyph_ranges)
        
        # Configuration for merging fonts
        config = imgui.core.FontConfig(merge_mode=True)
        
        # Add the font to imgui
        logging.debug(f"Loading font from: {font_path}")
        fonts.add_font_from_file_ttf(str(font_path), font_size, font_config=config, glyph_ranges=glyph_range_object)


    @staticmethod
    def _determine_glyph_ranges() -> List[Tuple[int, int]]:
        """
        Determine glyph ranges from the static icon attributes using Unicode code points. This method calculates
        and compiles the glyph ranges necessary for merging the font.

        Returns:
        list of tuples: Glyph ranges for the icons managed by this class.
        """
        # Convert Unicode strings to code points
        code_points = [ord(getattr(Icons, attr)) for attr in dir(Icons) if attr.isupper()]
        if not code_points:
            return []
        
        # Sort the code points
        code_points = sorted(code_points)
        ranges = []
        start = end = code_points[0]

        # Build ranges by checking contiguous blocks of code points
        for code_point in code_points[1:]:
            if code_point == end + 1:
                end = code_point
            else:
                ranges.append((start, end))
                start = end = code_point

        ranges.append((start, end))  # Append the last range

        return ranges


# -- mylib/gui/window_fade_manager.py

class ActivityState(Enum):
    """Defines the possible states of the user interaction."""
    Active   = auto()  # User is currently active
    Inactive = auto()  # User is currently inactive
    Idle     = auto()  # User is inactive for a certain period of time

class FadeState(Enum):
    """Defines the states for window fade transitions."""
    Active    = auto()  # Window is at maximum visibility
    FadingOut = auto()  # Window is fading out
    Inactive  = auto()  # Window is at minimum visibility
    FadingIn  = auto()  # Window is fading in

class WindowFadeManager:
    """Manages the fading of a window based on mouse activity."""

    def __init__(self, 
                 fade_delay: float = 2.0, 
                 fade_out_duration: float = 1.0, fade_in_duration: float = 0.25, 
                 alpha_active: float = 1.0, alpha_inactive: float = 0.0):
        """
        Initializes a new instance of the WindowFadeManager.
        
        Parameters:
            fade_delay (float): The time in seconds the mouse must be idle before fading out starts.
            fade_out_duration (float): Duration in seconds of the fade out transition.
            fade_in_duration (float): Duration in seconds of the fade in transition.
            alpha_active (float): Alpha value when window is fully active.
            alpha_inactive (float): Alpha value when window is fully inactive.
        """
        self.last_mouse_pos = None
        self.last_time_mouse_moved = time.time()
        self.fade_delay = fade_delay
        self.fade_out_duration = fade_out_duration
        self.fade_in_duration = fade_in_duration
        self.alpha_active = alpha_active
        self.alpha_inactive = alpha_inactive
        self.start_alpha = alpha_active  # Initial alpha for any fade operation
        self._alpha = alpha_active
        self.state = FadeState.Active


    def update(self, mouse_pos: Tuple[float, float], is_focused: bool = False, 
               window_pos: Tuple[float, float] = None, window_size: Tuple[float, float] = None) -> float:
        """
        Update the fading state based on the current mouse position and time elapsed since the last update.
        
        This method manages transitions between different fading states of the window based on mouse activity:
        - Transitions to FadingOut if the mouse remains idle for the specified fade delay while the window is Active.
        - Completes the fade-in process and transitions to Active if the current state is FadingIn and the conditions are met.
        - Initiates or reverses the fading process based on mouse activity when in FadingOut or Inactive states.
        
        Parameters:
            mouse_pos (Tuple[float, float]): The current position of the mouse, used to determine activity.
            is_focused (bool): Indicates if the window is currently focused (True) or not (False). 
            window_pos (Tuple[float, float]): The position of the window (x, y).
            window_size (Tuple[float, float]): The size of the window (width, height).

        Returns:
            float: The current alpha value of the window, ranging from 0.0 to 1.0.
        """
        current_time = time.time()
        
        if is_focused or self._is_mouse_over_window(mouse_pos, window_pos, window_size):
            activity_state = ActivityState.Active
        else:
            activity_state = self._get_mouse_state(current_time, mouse_pos)

        if self.state == FadeState.Active:
            self._handle_active(activity_state, current_time)
        elif self.state == FadeState.FadingIn:
            self._handle_fading_in(current_time)
        elif self.state == FadeState.FadingOut:
            self._handle_fading_out(activity_state, current_time)
        elif self.state == FadeState.Inactive:
            self._handle_inactive(activity_state, current_time)

        return self.alpha


    def _handle_active(self, activity_state: ActivityState, current_time: float) -> None:
        """Handle the Active state of the window based on mouse activity."""
        if activity_state == ActivityState.Idle:
            self._start_fade(FadeState.FadingOut, current_time)


    def _handle_fading_in(self, current_time: float) -> None:
        """Handle the FadingIn state of the window based on time elapsed."""
        if self._process_fade(current_time, self.start_alpha, self.alpha_active, self.start_time, self.fade_in_duration):
            self.state = FadeState.Active


    def _handle_fading_out(self, activity_state: ActivityState, current_time: float) -> None:
        """Handle the FadingOut state of the window based on mouse activity."""
        if activity_state == ActivityState.Active:
            self._start_fade(FadeState.FadingIn, current_time)
        elif self._process_fade(current_time, self.start_alpha, self.alpha_inactive, self.start_time, self.fade_out_duration):
            self.state = FadeState.Inactive


    def _handle_inactive(self, activity_state: ActivityState, current_time: float) -> None:
        """Handle the Inactive state of the window based on mouse activity."""
        if activity_state == ActivityState.Active:
            self._start_fade(FadeState.FadingIn, current_time)


    def _start_fade(self, new_state: FadeState, current_time: float) -> None:
        """Set new state and start a fade transition."""
        self.state = new_state
        self.start_time = current_time
        self.start_alpha = self._alpha


    def _get_mouse_state(self, current_time: float, mouse_pos: Tuple[float, float]) -> ActivityState:
        """
        Determine the mouse state based on its position, last movement time, and window rect.

        Parameters:
        current_time (float): The current time as a float timestamp.
        mouse_pos (Tuple[float, float]): The current position of the mouse.

        Returns:
        ActivityState: The current state of the mouse (Active, Inactive, Idle).
        """       
        if mouse_pos != self.last_mouse_pos:
            self.last_mouse_pos = mouse_pos
            self.last_time_mouse_moved = current_time
            return ActivityState.Active
        elif current_time - self.last_time_mouse_moved >= self.fade_delay:
            return ActivityState.Idle
        else:
            return ActivityState.Inactive


    def _process_fade(self, current_time: float, start_alpha: float, end_alpha: float, start_time: float, duration: float) -> bool:
        """Process the fading transition over the specified duration.

        Parameters:
            current_time (float): Current timestamp.
            start_alpha (float): Starting alpha value for the fade.
            end_alpha (float): Ending alpha value for the fade.
            start_time (float): Start timestamp for the fade transition.
            duration (float): Total duration of the fade.

        Returns:
            bool: True if the fade is complete, otherwise False.
        """
        elapsed_time = current_time - start_time
        if elapsed_time >= duration:
            self._alpha = end_alpha
            return True
        else:
            # Calculate smooth transition based on time elapsed
            progress = self._ease_in_out_cubic( elapsed_time / duration )             
            self._alpha = start_alpha + (end_alpha - start_alpha) * progress
            return False

    @staticmethod    
    def _ease_in_out_cubic(t: float) -> float:
        """
        Ease in/out function using a cubic polynomial formula.
        It calculates the position at a given time `t` where `t` is normalized (0.0 to 1.0).

        Parameters:
        - t (float): Normalized time from 0.0 to 1.0.

        Returns:
        - float: Calculated position based on ease in/out cubic formula.
        """
        return 3 * t**2 - 2 * t**3      

    @property
    def alpha(self) -> float:
        """Gets the current alpha value, ensuring it remains within valid bounds."""
        return max(0.0, min(1.0, self._alpha))

    def _is_mouse_over_window(self, mouse_pos: Tuple[float, float], 
                             window_pos: Tuple[float, float], 
                             window_size: Tuple[float, float]) -> bool:
        """
        Check if the mouse cursor is over the window area.

        Parameters:
            mouse_pos (Tuple[float, float]): Current mouse position.
            window_pos (Tuple[float, float]): Window position.
            window_size (Tuple[float, float]): Window size.

        Returns:
            bool: True if mouse is over window, False otherwise.
        """
        if not all((mouse_pos, window_pos, window_size)):
            return False
            
        return (window_pos[0] <= mouse_pos[0] <= window_pos[0] + window_size[0] and
                window_pos[1] <= mouse_pos[1] <= window_pos[1] + window_size[1])


# -- mylib/gui/imgui_helper.py

"""
This module provides wrapper functions for ImGui controls to update attributes of objects or elements in lists more directly, with less code. 
"""




IndexType = Union[int, Hashable]

def collapsing_header(title: str, obj: Any, attr: str = None, index: Optional[IndexType] = None, flags: int = 0) -> bool:
    """
    Create and manage an ImGui collapsing header that manages the "collapsed" state via a boolean attribute of an object or a specific index within a collection. 
    It can use a default value if the attribute or index does not exist.

    Args:
        title (str): The title of the collapsing header in the ImGui interface.
        obj (Any): The object or collection containing the attribute to update.
        attr (str): The attribute name on the object corresponding to the boolean property.
        index (IndexType, optional): The index within the collection attribute to update.
        flags (int): Additional flags for the collapsing header.

    Returns:
        bool: The updated value of the boolean attribute.
    """
    current_state = [None]

    def interaction_func(display_value, _):
        open, _ = imgui.collapsing_header(title, flags=flags | (imgui.TREE_NODE_DEFAULT_OPEN if display_value else 0))
        current_state[0] = open
        return display_value != open, open

    _manage_attribute_interaction(
        obj=obj,
        interaction_func=interaction_func,
        attr=attr,
        index=index,
        convert_to_display=lambda x: x,
        default_value=True  # Default to open if the attribute does not exist
    )

    return current_state[0]


def slider_int(label: str, obj: object, attr: str = None, index: Optional[int] = None, min_value: int = 0, max_value: int = 1, multiple: int = 1) -> bool:
    """
    Creates and manages an ImGui integer slider for modifying a property of an object or a specific index within a collection.
    Optionally rounds the slider value to the nearest multiple of a specified number.

    Args:
        label (str): The label for the slider in the ImGui interface.
        obj (object): The object or collection containing the property to update.
        attr (str, optional): The name of the attribute within the object to modify. If None, `obj` should be a collection, and `index` must be specified.
        index (int, optional): The index within the collection attribute to modify. Relevant when `attr` points to a collection or `obj` itself is a collection.
        min_value (int): The minimum value of the slider.
        max_value (int): The maximum value of the slider.
        multiple (int): The value to which the slider's output will be rounded. Default is 1, which means no rounding.

    Returns:
        True if the value has changed, False otherwise.
    """
    return _manage_attribute_interaction(
        obj,
        attr=attr,
        index=index,
        interaction_func=lambda display_value, _: imgui.slider_int(label, display_value, min_value, max_value),
        convert_to_display=lambda x: (x // multiple) * multiple if multiple > 1 else x,
        convert_from_display=lambda x, _: (x // multiple) * multiple if multiple > 1 else x
    )


def slider_float(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None, min_value: float = 0.0, max_value: float = 1.0, flags: int = 0, format="%.3f") -> bool:
    """
    Creates and manages an ImGui float slider for modifying a property of an object or a specific index within a collection.

    Args:
        label (str): The label text to display next to the slider.
        obj (object): The object or collection containing the property to be modified.
        attr (str, optional): The name of the attribute within the object to modify. If None, `obj` should be a collection, and `index` must be specified.
        index (int, optional): The index within the collection attribute to modify. Relevant when `attr` points to a collection or `obj` itself is a collection.
        min_value (float): The minimum value of the slider.
        max_value (float): The maximum value of the slider.
        flags (int, optional): ImGui-specific flags to customize the slider behavior.

    Returns:
        True if the value has changed, False otherwise.
    """
    return _manage_attribute_interaction(
        obj, 
        attr=attr,
        index=index,
        interaction_func=lambda display_value, current_value: imgui.slider_float(label, display_value, min_value, max_value, flags=flags, format=format)
    )


def checkbox(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None) -> bool:
    """
    Creates and manages an ImGui checkbox for toggling a boolean attribute of an object directly or within a collection.

    Args:
        label (str): The label to display next to the checkbox.
        obj (object): The object or collection containing the attribute to update.
        attr (str, optional): The name of the attribute to update. If None, `obj` should be a collection, and `index` must be specified.
        index (int, optional): The index within a collection attribute to update, used when `attr` points to a collection.

    Returns:
        True if the value has changed, False otherwise.
    """
    return _manage_attribute_interaction(
        obj, 
        attr=attr, 
        index=index,
        interaction_func=lambda display_value, current_value: imgui.checkbox(label, display_value)
    )


def list_combo(label: str, obj: object, attr: str = None, index: int = None, items: list = [] ) -> bool:
    """
    Creates an ImGui combo box for selecting a value from a provided list, modifying an attribute of an object directly or at a specified index within a collection using a centralized attribute management function.

    Args:
        label (str): The label for the combo box.
        items (list): List of items to be displayed in the combo box.
        obj (object): The object containing the attribute to be updated.
        attr (str, optional): The attribute name to update. If None, `obj` should be a collection, and `index` must be specified.
        index (int, optional): The index within the collection attribute to update, applicable if `attr` points to a collection.

    Returns:
        True if the value has changed, False otherwise.
    """

    # Convert items to strings for display purposes
    display_items = [str(item) for item in items]

    def interaction(current_index, current_value):
        # Use display_items for imgui combo
        changed, new_index = imgui.combo(label, current_index, display_items)
        return changed, new_index

    def convert_to_display(current_value):
        # Use the index of the current value in items as the display value
        try:
            return items.index(current_value)
        except ValueError:
            return -1  # If current value is not in items

    def convert_from_display(index, _):
        # Convert the selected index back to the item from the original items list
        return items[index]

    return _manage_attribute_interaction(
        obj,
        interaction_func=interaction,
        attr=attr,
        index=index,
        convert_to_display=convert_to_display,
        convert_from_display=convert_from_display
    )


def enum_combo(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None) -> bool:
    """
    Creates an ImGui combo box for selecting an enum value, modifying an attribute of an object directly or at a specified index within a collection.

    Args:
        label (str): The label for the combo box.
        obj (object): The object containing the attribute to be updated.
        attr (str, optional): The attribute name to update. If None, `obj` should be a collection, and `index` must be specified.
        index (int, optional): The index within the collection attribute to update, applicable if `attr` points to a collection.

    Returns:
        True if the value has changed, False otherwise.

    Note:
        The enum type is inferred from the current value of the attribute. This function is designed to be used with enum attributes.
    """
    def interaction(current_index, current_value):
        options = [e.name for e in type(current_value)]
        return imgui.combo(label, current_index, options)  # Return both change flag and new index

    def convert_to_display(current_value):
        if not isinstance(current_value, Enum):
            raise TypeError(f"Expected an Enum type for attribute '{attr}', got {type(current_value).__name__} instead.")
        return [e.name for e in type(current_value)].index(current_value.name)

    def convert_from_display(index, current_value):
        enum_type = type(current_value)
        options = [e.name for e in enum_type]
        return enum_type[options[index]]

    return _manage_attribute_interaction( 
        obj, 
        attr=attr, 
        index=index,
        interaction_func=interaction,
        convert_to_display=convert_to_display, 
        convert_from_display=convert_from_display
    )


def input_text(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None, buffer_size: int = 256) -> bool:
    """
    Creates and manages an ImGui text input for modifying a string property of an object or a specific index within a collection.

    Args:
        label (str): The label for the text input in the ImGui interface.
        obj (object): The object or collection containing the property to update.
        attr (str, optional): The name of the attribute within the object to modify. If None, `obj` should be a collection, and `index` must be specified.
        index (IndexType, optional): The index within the collection attribute to modify. Relevant when `attr` points to a collection or `obj` itself is a collection.
        buffer_size (int): The maximum size of the input buffer, limiting the number of characters that can be entered.

    Returns:
        True if the value has changed, False otherwise.
    """
    return _manage_attribute_interaction(
        obj=obj,
        interaction_func=lambda display_value, _: imgui.input_text(label, display_value, buffer_size),
        attr=attr,
        index=index
    )


def input_int(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None, step: int = 1, step_fast: int = 100) -> bool:
    """
    Creates and manages an ImGui integer input for modifying an integer property of an object or a specific index within a collection.

    Args:
        label (str): The label for the integer input in the ImGui interface.
        obj (object): The object or collection containing the property to update.
        attr (str, optional): The name of the attribute within the object to modify. If None, `obj` should be a collection, and `index` must be specified.
        index (IndexType, optional): The index within the collection attribute to modify. Relevant when `attr` points to a collection or `obj` itself is a collection.
        step (int): The step size for each increment or decrement of the value.
        step_fast (int): A larger step size for faster adjustments.

    Returns:
        True if the value has changed, False otherwise.
    """
    return _manage_attribute_interaction(
        obj=obj,
        interaction_func=lambda display_value, _: imgui.input_int(label, display_value, step, step_fast),
        attr=attr,
        index=index
    )


def slider_vec2(label: str, obj: object, attr: str = None, index: Optional[IndexType] = None, 
                min_value: float = 0.0, max_value: float = 1.0, format: str = "%.3f") -> bool:
    """
    Creates and manages an ImGui Vec2 slider for modifying a Vec2D property.

    Args:
        label (str): The label for the slider in the ImGui interface.
        obj (object): The object containing the Vec2D property.
        attr (str, optional): The name of the attribute to modify.
        index (IndexType, optional): The index within a collection attribute.
        min_value (float): The minimum value for both x and y components.
        max_value (float): The maximum value for both x and y components.
        format (str): The format string for displaying the values.

    Returns:
        bool: True if either component changed, False otherwise.
    """
    def interaction(value, _):
        
        # Create a unique ID for each component by combining the label
        x_changed, new_x = imgui.slider_float(f"{label} X", value[0], min_value, max_value, format=format)
        y_changed, new_y = imgui.slider_float(f"{label} Y", value[1], min_value, max_value, format=format)
                    
        return x_changed or y_changed, (new_x, new_y)

    return _manage_attribute_interaction(
        obj,
        attr=attr,
        index=index,
        interaction_func=interaction
    )


def _manage_attribute_interaction(obj: Any, 
                                  interaction_func: Callable[[Any, Any], Tuple[bool, Any]], 
                                  attr: Optional[str] = None, 
                                  index: Optional[IndexType] = None,
                                  convert_to_display: Optional[Callable[[Any], Any]] = None, 
                                  convert_from_display: Optional[Callable[[int, Any], Any]] = None,
                                  default_value: Any = None
                                  ) -> None:
    """
    Manages the updating of an object's attribute or a specific element based on user interactions.

    Args:
        obj (Any): The target object or collection.
        interaction_func (Callable[[Any, Any], Tuple[bool, Any]]): Function that updates and returns change status.
        attr (Optional[str], optional): Attribute name of the object to interact with. If None, 'obj' is treated 
            directly or as a subscriptable entity if 'index' is specified.
        index (Optional[IndexType], optional): Index within 'obj' or its attribute if it's a collection, used to 
            specify which element to interact with. Defaults to None for direct interaction.
        convert_to_display (Optional[Callable[[Any], Any]], optional): Function to convert the value for display.
        convert_from_display (Optional[Callable[[int, Any], Any]], optional): Function to revert the display value 
            back to the original format.

    Raises:
        ValueError: If both 'attr' and 'index' are not provided, or 'attr' is empty.
        TypeError: If indexing is attempted on a non-subscriptable object.

    Returns:
        True if the value has changed, False otherwise.

    Details:
        This function facilitates dynamic interaction by updating an object's attribute or directly modifying an 
        indexed element within the object. It is particularly useful for interacting with attributes that are 
        collections or the object itself when it is a collection.
    """
    
    # Validate input combinations
    if not attr and index is None:
        raise ValueError("Either 'attr' or 'index' must be provided.")
    
    if attr == '':
        raise ValueError("Attribute name cannot be an empty string.")

    if attr is None:
        target = obj
    else:
        target = getattr(obj, attr, default_value)

    if index is not None:
        if hasattr(target, 'get'):
            current_value = target.get(index, default_value)
        elif hasattr(target, '__getitem__'):
            try:
                current_value = target[index]
            except (IndexError, KeyError):
                current_value = default_value
        else:
            raise TypeError("Indexing is attempted on a non-subscriptable object.")
    else:
        current_value = target

    # Use conversion function if provided to prepare the display value
    display_value = convert_to_display(current_value) if convert_to_display else current_value

    # Execute the interaction function and get both change flag and new display value
    changed, new_display_value = interaction_func(display_value, current_value)

    # If changed, convert back and update the target
    if changed:
        new_value = convert_from_display(new_display_value, current_value) if convert_from_display else new_display_value
        if new_value != current_value:
            if index is not None:
                target[index] = new_value
            else:
                assert attr, "Attribute name must be non-empty when no index is provided."
                setattr(obj, attr, new_value)

            return True  # Return True to indicate a change
    
    return False  # Return False if no change occurred


@contextmanager
def resized_items(width: float):
    """
    A context manager for temporarily resizing ImGui items.

    It pushes the specified width using `imgui.push_item_width()` when entering the context,
    and pops the width using `imgui.pop_item_width()` when exiting the context.

    Args:
        width(float): The width to set for the ImGui items.
            0.0 - default to ~2/3 of windows width
            >0.0 - width in pixels
            <0.0 - align xx pixels to the right of window (so -FLOAT_MIN always align width to the right side)  

    Usage:
    ```
    with resized_items(100):
        # Code that uses ImGui items with the specified width
        
    with resized_items(200) as width:
        # Code that uses ImGui items with the specified width
        # The width value is available here
    ```
    """

    imgui.push_item_width(width)
    try:
        yield width  # This value becomes available in the 'as' clause
    finally:
        imgui.pop_item_width()        


@contextmanager
def indented(amount: float = 20.0):
    """
    A context manager for temporarily indenting ImGui items.
    
    It indents the items by the specified amount using `imgui.indent()` when entering the context,
    and unindents the items by the same amount using `imgui.unindent()` when exiting the context.
    
    Args:
        amount (float): The amount by which to indent the ImGui items.
        
    Usage:
    ```
    with indented(20):
        # Code that uses ImGui items with the specified indentation amount
        
    with indented(30) as amount:
        # Code that uses ImGui items with the specified indentation amount
        # The amount value is available here
    ```
    """
    imgui.indent(amount)
    try:
        yield amount  # This value becomes available in the 'as' clauses
    finally:
        imgui.unindent(amount)


def display_trimmed_path_with_tooltip(path: Union[Path, str], available_width: int = 0, margin: int = 6, ellipsis: str = '...'):
    """
    Display a trimmed path with a tooltip showing the full path.

    Args:
        path (str): The path to be displayed.
        available_width (int): The available width for displaying the path.

    Returns:
        None
    """
    available_width = available_width or imgui.get_content_region_available_width()
    
    path = str(path)
    display_path = trim_path_with_ellipsis(path, available_width - margin, imgui_text_width, ellipsis)

    # Display the trimmed path and provide a tooltip with the full path
    imgui.text(display_path)      
    if imgui.is_item_hovered() and len(display_path) != len(path):
        imgui.set_tooltip(path)


def imgui_text_width(*args, **kwargs) -> int:
    """
    Calculates the width of the text rendered using the imgui library.

    Args:
        *args: Variable length argument list.
        **kwargs: Arbitrary keyword arguments.

    Returns:
        int: The width of the rendered text.

    """
    return imgui.calc_text_size(*args, **kwargs)[0]


def show_tooltip(text: str):
    """
    Helper function to show a tooltip with basic Markdown rendering if the current item is hovered.
    It tries to display the tooltip in a fixed position to the right or left of the item, 
    aligned to the parent window's frame, based on the available space.
    
    Parameters:
        text (str): The text to display in the tooltip.
    """
    if imgui.is_item_hovered():
        _, item_min_y = imgui.get_item_rect_min()
        _, item_height = imgui.get_item_rect_size()
        
        window_pos_x, _ = imgui.get_window_position()
        window_size_x, _ = imgui.get_window_size()
        
        viewport = imgui.get_main_viewport()
        viewport_x, viewport_width = viewport.pos.x, viewport.size.x
        
        padding_x = imgui.get_style().window_padding.x
        
        # Calculate the correct text width
        tooltip_text_width = calculate_markdown_max_width(text) + 2 * padding_x
        
        tooltip_x = window_pos_x + window_size_x
        tooltip_y = item_min_y
        
        if tooltip_x + tooltip_text_width > viewport_x + viewport_width:
            tooltip_x = window_pos_x - tooltip_text_width
            if tooltip_x < viewport_x:
                tooltip_x = viewport_x
                tooltip_y += item_height
        
        imgui.set_next_window_position(tooltip_x, tooltip_y)
        imgui.set_next_window_size(tooltip_text_width, 0)
        imgui.begin_tooltip()
        
        render_markdown(text)
        
        imgui.end_tooltip()
        
        
def render_glow_text(text: str, color: tuple, glow_alpha: float = 0.03, glow_strength: int = 4):
    
    original_pos = imgui.get_cursor_pos()
    
    max_offset = glow_strength * 2
    alpha_step = glow_alpha / max_offset

    # Render the glow effect
    for dx in range(-glow_strength, glow_strength + 1):
        for dy in range(-glow_strength, glow_strength + 1):
            if dx != 0 or dy != 0:
                offset = abs(dx) + abs(dy)
                alpha = max(glow_alpha - offset * alpha_step, 0.0)
                glow_color_with_alpha = (*color[:3], alpha)
                imgui.set_cursor_pos((original_pos.x + dx, original_pos.y + dy))
                imgui.text_colored(text, *glow_color_with_alpha)
                imgui.set_cursor_pos(original_pos)

    # Render the main text
    imgui.set_cursor_pos(original_pos)
    imgui.text_colored(text, *color)
    

def render_markdown(text: str):
       
    for line in text.split('\n'):
        if line.strip() == '':
            imgui.spacing()
        elif line.startswith('# '):
            render_glow_text(line[2:], color=(1.0, 1.0, 1.0, 1.0))
        elif line.startswith('## '):
            render_glow_text(line[3:], color=(0.5, 1.0, 1.0, 1.0))
        elif line.startswith('- '):
            imgui.bullet()
            imgui.text_ansi(line[2:])
        elif line.startswith('**') and line.endswith('**'):
            render_glow_text(line[2:-2], color=(1.0, 1.0, 1.0, 1.0))
        elif line.startswith('*') and line.endswith('*'):
            render_glow_text(line[1:-1], color=(0.0, 1.0, 0.0, 1.0))
        else:
            imgui.text_ansi(line)
            
            
def calculate_markdown_max_width(text: str):
    
    lines = text.split('\n')
    max_width = 0
    bullet_margin = imgui.get_style().indent_spacing
    for line in lines:
        stripped_line = strip_ansi_codes(line)
        if line.startswith('- '):
            line_width = imgui.calc_text_size(stripped_line).x + bullet_margin
        else:
            line_width = imgui.calc_text_size(stripped_line).x
        max_width = max(max_width, line_width)
    return max_width      
                    
        
ansi_escape = re.compile(r'\x1B[@-_][0-?]*[ -/]*[@-~]')

def strip_ansi_codes(text: str) -> str:
    """
    Strip ANSI escape codes from a string.
    """
    return ansi_escape.sub('', text)


def plot_callable(title: str, func: Callable[[float], float], width: Optional[float] = None, height: float = 50.0, scale_min: float = 0.0, scale_max: float = 1.0, num_points: Optional[int] = None) -> None:
    """
    Plot a curve generated by a callable function.

    Parameters:
    title (str): The title of the plot.
    func (callable): A function that maps x values to y values.
    width (float, optional): Width of the graph. Defaults to available content region width.
    height (float): Height of the graph. Defaults to 50.
    scale_min (float): Minimum y-axis scale.
    scale_max (float): Maximum y-axis scale.
    num_points (int, optional): Number of points to plot. If None, based on width.
    """
    if width is None:
        width = imgui.get_content_region_available_width()
    
    if num_points is None:
        num_points = int(width)

    x_data = np.linspace(0, 1, num_points)
    y_data = [func(x) for x in x_data]
    y_data = np.array(y_data, dtype=np.float32)
    imgui.plot_lines(title, y_data, graph_size=(width, height), scale_min=scale_min, scale_max=scale_max)


# -- gui/common/common_controls.py

def noise_controls(noise_params: Any, unique_id: str, noise_registry: FunctionRegistry):
    """
    Creates the GUI controls for noise parameters.

    Args:
        noise_params: The noise parameters object to modify
        unique_id: Used to create unique control IDs
        noise_registry: The registry containing noise functions
    """
    function_combo(f"Noise Algorithm##{unique_id}", noise_params, 'noise_algorithm', noise_registry)

    ih.slider_float("Speed##{unique_id}", noise_params, 'speed', min_value=0.01, max_value=10.0)
    ih.show_tooltip("Adjust the speed of the noise.\n"
                   "Higher values result in faster movement of the noise pattern.")
    
    ih.slider_float("Scale##{unique_id}", noise_params, 'scale', min_value=0.01, max_value=100.0, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)
    ih.show_tooltip("Adjust the scale of the noise.")

    ih.slider_float("Variance##{unique_id}", noise_params, 'variance', min_value=0.0, max_value=1.0)
    ih.show_tooltip("Adjust the variance of the noise.\n"
                   "Higher values result in more variation in the noise pattern.")
  
    ih.slider_int("Num. Octaves##{unique_id}", noise_params, 'octaves', min_value=1, max_value=12)
    ih.show_tooltip("Set the number of noise octaves for fractal generation.\n"
                     "Higher values increase detail but can be computationally intensive.")
    
    ih.slider_float("Gain/Octave##{unique_id}", noise_params, 'gain', min_value=0.1, max_value=1.0)
    ih.show_tooltip("Adjust the gain applied to the noise value produced by each octave.\n"
                     "A typical value is 0.5, which reduces the influence of higher octaves.")
    
    ih.slider_float("Pos. Scale/Octave##{unique_id}", noise_params, 'position_scale_factor', min_value=0.1, max_value=10.0)
    ih.show_tooltip("Adjust the position scale applied to each octave.\n"
                     "A typical value is 2.0, which allows each octave to contribute smaller details.")
    
    ih.slider_float("Rotation/Octave##{unique_id}", noise_params, 'rotation_angle_increment', min_value=-math.pi, max_value=math.pi, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)
    ih.show_tooltip("Adjust the rotation angle increment applied to each octave.")
    
    ih.slider_float("Time Scale/Octave##{unique_id}", noise_params, 'time_scale_factor', min_value=0.1, max_value=2.0)
    ih.show_tooltip("Adjust the time scale factor applied to each octave.\n"
                     "Higher values speed up the temporal changes of each octave.")
    
    ih.slider_float("Time Offset/Octave##{unique_id}", noise_params, 'time_offset_increment', min_value=0.0, max_value=20.0)
    ih.show_tooltip("Adjust the time offset increment applied to each octave,\n"
                     "to increase noise variation.")


def function_combo(combo_label: str, params: Any, params_attr: str, registry: FunctionRegistry):
    """
    Displays a combo box for selecting a function from the registry by display name,
    and updates the specified parameter in params with the selected function key.

    Args:
        combo_label (str): The label to display for the combo box.
        params (object): The object to update with the selected function key.
        params_attr (str): The attribute of the params object to update.
        registry (FunctionRegistry): The function registry containing the functions.
    """
    # Retrieve all function keys and their display names
    function_keys = registry.get_function_keys()
    function_display_names = [registry.get_function_info(key).display_name for key in function_keys]

    # Create a sorted list of (display_name, key) tuples
    sorted_functions = sorted(zip(function_display_names, function_keys))
    sorted_display_names, sorted_keys = zip(*sorted_functions)

    # Convert the tuples to lists
    sorted_display_names = list(sorted_display_names)
    sorted_keys = list(sorted_keys)

    # Find the current index based on the function key stored in params
    current_key = getattr(params, params_attr)
    current_index = sorted_keys.index(current_key) if current_key in sorted_keys else 0

    # Display the combo box with display names and update the selected key in params
    changed, selected_index = imgui.combo(f"{combo_label}##{params_attr}", current_index, sorted_display_names)

    if changed:
        setattr(params, params_attr, sorted_keys[selected_index])
        
    # Show a tooltip with details of all available functions in sorted order
    tooltip_text = f"# {registry.description}\n"
    for key in sorted_keys:
        color = AnsiStyle.FG_BRIGHT_YELLOW if key == current_key else AnsiStyle.FG_BRIGHT_CYAN
        func_info = registry.get_function_info(key)
        tooltip_text += f"\n- {color}{func_info.display_name}{AnsiStyle.RESET} - {func_info.description}"

    ih.show_tooltip(tooltip_text)
    

def function_settings(ui_state: object, 
                      header: str, 
                      header_attr: str, 
                      registry: FunctionRegistry,
                      function_attr: str,
                      params_attr: str,
                      params: PlasmaFractalParams):
    """
    Display the setting controls for a specific function.
    
    Args:
        ui_state: The object containing the UI state attributes.
        header: The header text to display.
        header_attr: The attribute name for the header state.
        registry: The function registry containing the function information.
        function_attr: The attribute name for the selected function key.
        params_attr: The attribute name for the function parameters dictionary.
        params: The PlasmaFractalParams object to update.    
    """
    
    if ih.collapsing_header(header, ui_state, attr=header_attr):
        
        # Dropdown for the available functions 
        function_combo(f"Function##{function_attr}", params, function_attr, registry)        
                    
        selected_function = getattr(params, function_attr)
        function_info = registry.get_function_info(selected_function)
        function_params_dict = getattr(params, params_attr)
        function_params = function_params_dict[selected_function]
        
        # Create unique attribute names for each group's header state
        group_state_prefix = f"{header_attr}_group_"
        
        # Display parameters by groups
        for i, group in enumerate(function_info.param_groups):
            
            # If group name is empty, display parameters directly under the main header
            if not group.display_name:
                for param_info in group.params:
                    param_control(param_info, function_params, header)
                continue
            
            group_state_attr = f"{group_state_prefix}{i}"
            if not hasattr(ui_state, group_state_attr):
                setattr(ui_state, group_state_attr, True)  # Initialize group state if not exists
            
            with ih.indented(20):
                if ih.collapsing_header(group.display_name, ui_state, attr=group_state_attr, flags=imgui.TREE_NODE_DEFAULT_OPEN):
                    for param_info in group.params:
                        param_control(param_info, function_params, header)


def param_control(param_info: FunctionParam, function_params: Dict, header: str):
    """Display the appropriate control for a parameter based on its type."""
    
    param_name = param_info.name
    
    match param_info.param_type.name:
        case 'int':
            changed, new_value = imgui.slider_int(
                f"{param_info.display_name}##{header}", 
                function_params[param_name], 
                param_info.min, 
                param_info.max
            )
            if changed:
                function_params[param_name] = new_value
        
        case 'float':
            changed, new_value = imgui.slider_float(
                f"{param_info.display_name}##{header}", 
                function_params[param_name], 
                param_info.min, 
                param_info.max,
                flags=imgui.SLIDER_FLAGS_LOGARITHMIC if getattr(param_info, 'logarithmic', False) else 0
            )
            if changed:
                function_params[param_name] = new_value
        
        case 'angle':
            # Convert stored radians to degrees for display
            current_degrees = math.degrees(function_params[param_name])
            min_degrees = math.degrees(getattr(param_info, 'min', 0))
            max_degrees = math.degrees(getattr(param_info, 'max', 360))
            
            changed, new_degrees = imgui.slider_float(
                f"{param_info.display_name}##{header}", 
                current_degrees,
                min_degrees,
                max_degrees
            )           
           
            if changed:
                # Store value back in radians
                function_params[param_name] = math.radians(new_degrees)
        
        case 'color':
            changed, new_value = imgui.color_edit4(
                f"{param_info.display_name}##{header}",
                *function_params[param_name],
                flags=imgui.COLOR_EDIT_FLOAT | imgui.COLOR_EDIT_ALPHA_BAR
            )
            if changed:
                function_params[param_name] = list(new_value)
        
        case _:
            raise ValueError(f"Unsupported parameter type: {param_info.param_type}")
    
    if (description := getattr(param_info, 'description', None)):
        ih.show_tooltip(description)


def confirm_dialog(message: str, title: str) -> bool:
    """
    Displays a confirmation dialog with a message and Yes/No buttons.

    Args:
        message (str): The message to display in the dialog.
        title (str): The title of the dialog window.

    Returns:
        bool: True if user clicked Yes, False otherwise.
    """
    user_confirmed = False

    if imgui.begin_popup_modal(title, flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
        imgui.spacing()
        imgui.text(f'{Icons.WARNING} {message}')
        imgui.spacing()

        if imgui.button("Yes"):
            user_confirmed = True
            imgui.close_current_popup()

        imgui.same_line()
        if imgui.button("No"):
            imgui.close_current_popup()

        imgui.end_popup()

    return user_confirmed


def open_folder_button(directory: Path):
    """
    Creates a button that opens the specified directory in the system's file explorer.

    Args:
        directory (Path): Directory to open
    """
    if imgui.button("Open Folder"):
        try:
            if platform.system() == "Windows":
                os.startfile(directory)
            elif platform.system() == "Darwin":  # macOS
                os.system(f'open "{directory}"')
            else:  # Assume Linux
                os.system(f'xdg-open "{directory}"')
        except Exception as e:
            logging.error(f"Failed to open directory: {e}")


# -- gui/tabs/noise_tab.py

class NoiseTab:
    """
    Manages the UI controls for adjusting noise-related settings in the plasma fractal visualization.
    """

    def __init__(self, noise_function_registry: FunctionRegistry):
        
        self.noise_function_registry = noise_function_registry
        self.noise_settings_open = True
        

    def update(self, params: PlasmaFractalParams):

        with ih.resized_items(-160):
            if ih.collapsing_header("Noise Settings", self, attr='noise_settings_open'):
                noise_controls(params.noise, 'NoiseTab', self.noise_function_registry)


# -- gui/tabs/feedback_tab.py

class FeedbackTab:
    """
    Manages the UI controls for the feedback settings in the plasma fractal visualization.
    """

    def __init__(self, blend_registry: FunctionRegistry, warp_registry: FunctionRegistry, noise_registry: FunctionRegistry):
        
        self.blend_function_registry = blend_registry
        self.warp_function_registry = warp_registry
        self.noise_function_registry = noise_registry
        
        self.general_settings_open = True
        self.blur_settings_open = True
        self.warp_noise_settings_open = True
        self.warp_effect_settings_open = True
        self.directional_warp_settings_open = True


    def update(self, params: PlasmaFractalParams):

        ih.checkbox("Enable Feedback", params, 'enable_feedback')

        if params.enable_feedback:
            imgui.spacing()
            ih.checkbox("Show Only Warp Noise", params, 'show_only_warp_noise')
            imgui.spacing()
            with ih.resized_items(-160):
                function_settings(self, header="Feedback Mix Settings", header_attr='general_settings_open', 
                                registry=self.blend_function_registry, function_attr='feedback_function', 
                                params_attr='feedback_params', params=params)

                if ih.collapsing_header("Feedback Blur Settings", self, attr='blur_settings_open'):
                    ih.checkbox("Enable Blur", params, 'enable_feedback_blur')
                    if params.enable_feedback_blur:
                        ih.slider_int("Blur Radius", params, 'feedback_blur_radius', min_value=1, max_value=16)
                        ih.slider_float("Blur Radius Power", params, 'feedback_blur_radius_power', 
                                      min_value=0.01, max_value=20, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)

                if ih.collapsing_header("Directional Warp", self, attr='directional_warp_settings_open'):
                    ih.slider_vec2("Offset", params, 'directional_warp', min_value=-0.01, max_value=0.01, format="%.4f")
       
                if ih.collapsing_header("Warp Noise Settings", self, attr='warp_noise_settings_open'):
                    noise_controls(params.warp_noise, 'warp_noise', self.noise_function_registry)

                function_settings(self, header="Warp Function Settings", header_attr='warp_effect_settings_open', 
                                registry=self.warp_function_registry, function_attr='warp_function', 
                                params_attr='warp_params', params=params)

            return

        # Display a note when feedback is disabled                
        imgui.spacing()
        imgui.spacing()
        imgui.text_colored("Note", 1.0, 0.9, 0.2)
        imgui.separator()
        imgui.text_wrapped("After enabling feedback, you might want to adjust the contrast on the \"Color\" tab for better results.")


# -- gui/tabs/color_tab.py

class ColorTab:
    """
    Manages the UI controls for adjusting color-related settings in the plasma fractal visualization.
    """

    def __init__(self, color_function_registry: FunctionRegistry):
        
        self.color_function_registry = color_function_registry
        
        self.basic_settings_open = True
        self.color_function_settings_open = True
        self.feedback_color_settings_open = True

    def update(self, params: PlasmaFractalParams):
        
        with ih.resized_items(-160):
            if ih.collapsing_header("Basic Settings", self, attr='basic_settings_open'):
                
                ih.slider_float("Brightness", params, 'brightness', min_value=0.0, max_value=2.0)
                ih.show_tooltip("Adjust the brightness of the grayscale noise, before any colorization is applied.\n"
                              "Higher values increase the overall intensity of the noise pattern.")
                
                ih.slider_float("Contrast", params, 'contrast_steepness', min_value=0.001, max_value=50.0)
                ih.show_tooltip("Set the contrast steepness of the grayscale noise, before any colorization is applied.\n"
                              "Higher values result in sharper contrasts between light and dark areas.")
                
                ih.slider_float("Contrast Midpoint", params, 'contrast_midpoint', min_value=0.0, max_value=1.0)
                ih.show_tooltip("Adjust the contrast midpoint of the grayscale noise, before any colorization is applied.\n"
                              "Higher values shift the midpoint towards the brighter end of the intensity range.")

                ih.plot_callable('##output_curve', 
                               lambda x: sigmoid_contrast(x, params.contrast_steepness, params.contrast_midpoint) * params.brightness, 
                               scale_max=2.0)

            function_settings(self, header="Colorization Settings", header_attr='color_function_settings_open', 
                              registry=self.color_function_registry, function_attr='color_function', 
                              params_attr='color_params', params=params)

            if params.enable_feedback:
                
                if ih.collapsing_header("Feedback Color Settings", self, attr='feedback_color_settings_open'): 
                                       
                    ih.checkbox("Enable Color Adjustment", params, 'enable_feedback_color_adjust')   
                                     
                    if params.enable_feedback_color_adjust:
                        ih.slider_float("Hue Shift", params, 'feedback_hue_shift', 
                                      min_value=-1.0, max_value=1.0, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)
                        ih.show_tooltip("Shift the hue of the feedback frame, which causes the hue to gradually change over time.")
                        
                        ih.slider_float("Saturation Adjust", params, 'feedback_saturation', 
                                      min_value=-1.0, max_value=1.0, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)
                        ih.show_tooltip("Adjust the saturation of the feedback frame, which causes the saturation to gradually change over time.")


# -- gui/tabs/presets_tab.py

class PresetTab:
    """
    Manages the UI controls for preset management in the plasma fractal visualization.
    """

    def __init__(self, path_manager: ConfigPathManager, notifications: NotificationManager[GuiNotification]):
        
        self.app_storage  = JsonFileStorage(Path(path_manager.app_specific_path)  / 'presets', list_extension=False)
        self.user_storage = JsonFileStorage(Path(path_manager.user_specific_path) / 'presets', list_extension=False)
        self.storage_manager = StorageSourceManager(self.app_storage, self.user_storage)        
        
        self.notifications = notifications
        
        self.preset_list = []
        self.selected_preset_index = -1
        self.current_preset_name = "new_file"
        self.preset_error_message = None
        self.preset_last_saved_file_path = None      


    def update(self, params: PlasmaFractalParams):
        
        # Fetch the initial list of presets if it hasn't been done yet
        if not self.preset_list:
            self.update_presets_list()

        self.preset_selection_ui(params)

        if (current_preset := self.get_current_preset()):
            # Controls that depend on a selected preset
            imgui.spacing()
            self.preset_load_ui(params)
            imgui.same_line()
            self.preset_delete_ui()
            imgui.same_line()
            open_folder_button(current_preset.storage.directory)
        
        imgui.spacing()
        self.preset_save_ui(params)

        self.handle_preset_error()


    def preset_selection_ui(self, params: PlasmaFractalParams):
        """
        Displays the available presets in a list box.
        """
        width = imgui.get_content_region_available_width()

        imgui.spacing()
        imgui.text("Available Presets (* marks built-ins):")
        imgui.spacing()

        if imgui.begin_list_box("##AvailablePresets", width, 450):
            
            for i, preset in enumerate(self.preset_list):

                display_name = f"* {preset.name}" if preset.storage == self.storage_manager.app_storage else preset.name
                opened, _ = imgui.selectable(display_name, self.selected_preset_index == i, flags=imgui.SELECTABLE_ALLOW_DOUBLE_CLICK)

                if opened:
                    self.selected_preset_index = i
                    self.current_preset_name = preset.name

                    if imgui.is_mouse_double_clicked(0):
                        self.apply_current_preset(params)

            imgui.end_list_box()


    def preset_load_ui(self, params: PlasmaFractalParams):

        if imgui.button("Load"):
            self.apply_current_preset(params)


    def preset_save_ui(self, params: PlasmaFractalParams):
        
        confirm_dlg_title = "Confirm Overwrite Preset"

        if ih.input_text("##PresetName", self, 'current_preset_name'):
            self.current_preset_name = Path(self.current_preset_name).stem  

        imgui.same_line()

        if imgui.button("Save"):
            if self.storage_manager.user_storage.exists(self.current_preset_name):
                imgui.open_popup(confirm_dlg_title)
            else:
                self.save_preset(params)

        if confirm_dialog(f'A preset with this name already exists:\n"{self.current_preset_name}"\n\nDo you want to overwrite it?',
                          confirm_dlg_title):
            self.save_preset(params)
            
        if self.preset_last_saved_file_path:
            imgui.spacing()
            imgui.text_colored(f"Preset saved to:", 0.2, 1.0, 1.0)
            ih.display_trimmed_path_with_tooltip(self.preset_last_saved_file_path)


    def preset_delete_ui(self):
        
        if self.get_current_preset().storage == self.storage_manager.user_storage:
            if imgui.button("Delete"):
                imgui.open_popup("Confirm Deletion")

            if confirm_dialog(f'Are you sure you want to delete the preset "{self.current_preset_name}" ?', "Confirm Deletion"):
                self.delete_selected_preset()


    def handle_preset_error(self):
        
        if self.preset_error_message:
            imgui.spacing()
            imgui.separator()
            imgui.push_text_wrap_pos()
            imgui.text_colored(f"ERROR: {self.preset_error_message}", 1.0, 0.2, 0.2)
            imgui.pop_text_wrap_pos()


    def get_current_preset(self) -> StorageSourceManager.Item:
        
        return self.preset_list[self.selected_preset_index] if self.selected_preset_index >= 0 else None


    def update_presets_list(self):
        
        self.preset_list = self.storage_manager.list()
        self.selected_preset_index = -1


    def apply_current_preset(self, params: PlasmaFractalParams):
        
        self.preset_error_message = None
        self.preset_last_saved_file_path = None

        try:
            preset = self.get_current_preset()
            preset_data = preset.storage.load(preset.name)
            params.apply_defaults()
            params.merge_dict(preset_data)
            
            self.notifications.push_notification(GuiNotification.NEW_PRESET_LOADED)
            
            logging.info(f'Preset "{preset.name}" applied successfully.')
            
        except Exception as e:
            self.preset_error_message = f"Failed to apply preset: {str(e)}"
            logging.error(self.preset_error_message)


    def save_preset(self, params: PlasmaFractalParams):
        
        self.preset_error_message = None
        self.preset_last_saved_file_path = None

        try:
            storage = self.user_storage
            logging.info(f'Saving preset: "{self.current_preset_name}" to "{storage.directory}"')
            
            data = params.to_dict()
            storage.save(data, self.current_preset_name)
            
            self.preset_last_saved_file_path = storage.get_full_path(self.current_preset_name)
            self.update_presets_list()
            
        except Exception as e:
            self.preset_error_message = f"Failed to save preset: {str(e)}"
            logging.error(self.preset_error_message)


    def delete_selected_preset(self):
        
        assert self.selected_preset_index != -1, "No preset is selected."

        self.preset_error_message = None
        self.preset_last_saved_file_path = None

        try:
            self.user_storage.delete(self.get_current_preset().name)
        except Exception as e:
            self.preset_error_message = f"Failed to delete preset: {str(e)}"
            logging.error(self.preset_error_message)

        self.update_presets_list()


# -- gui/tabs/recording_tab.py

class RecordingTab:
    """
    Manages the UI controls for video recording in the plasma fractal visualization.
    """

    def __init__(self, recording_directory: Union[Path, str], default_recording_fps: int, notifications: NotificationManager[GuiNotification]):
        
        self.recording_directory = Path(recording_directory)
        self.notifications = notifications

        self.recording_file_name = f"Capture_{datetime.datetime(2024, 11, 3, 21, 47).strftime('%y%m%d_%H%M')}.mp4"
        self.recording_last_saved_file_path = None
        self.recording_resolution = 'HD 720p'
        self.recording_width = None
        self.recording_height = None
        self.recording_fps = default_recording_fps
        self.recording_duration = 30
        self.recording_quality = 8
        self.recording_time = None
        self.recording_error_message = None
        self.is_recording = False
       

    def update(self):
        
        imgui.spacing()

        with ih.resized_items(-120):
            available_width = imgui.get_content_region_available_width()

            # Filename input
            if ih.input_text("Filename", self, 'recording_file_name', buffer_size=256):
                # Add .mp4 extension if not present
                if not self.recording_file_name.lower().endswith('.mp4'):
                    self.recording_file_name += '.mp4'

            # Common video resolutions
            common_resolutions = {
                'HD 720p'      : (1280,  720),
                'Full HD 1080p': (1920, 1080),
                '2K'           : (2560, 1440),
                '4K UHD'       : (3840, 2160),
                '8K UHD'       : (7680, 4320),
                'Custom'       : None  # This will trigger custom resolution input
            }
            resolution_names = list(common_resolutions.keys())

            # Resolution combo box refactored to use list_combo helper
            ih.list_combo("Resolution", self, 'recording_resolution', items=resolution_names)

            if self.recording_resolution == 'Custom':
                # Input fields for custom resolution
                ih.input_int("Width", self, 'recording_width',  step=1, step_fast=10)
                ih.input_int("Height", self, 'recording_height', step=1, step_fast=10)
                self.recording_width = max(2, self.recording_width)
                self.recording_height = max(2, self.recording_height)
            else:
                # Update resolution from predefined resolutions
                self.recording_width, self.recording_height = common_resolutions[self.recording_resolution]

            # Frame rates combo box
            common_frame_rates = [24, 30, 60, 120]
            ih.list_combo("Frame Rate", obj=self, attr='recording_fps', items=common_frame_rates)
            
            # Recording quality input
            ih.slider_int("Quality", self, 'recording_quality', min_value=1, max_value=10)

            # Recording Duration input
            imgui.spacing()
            ih.input_int("Duration (sec)", self, 'recording_duration', step=1, step_fast=10)
            if self.recording_duration < 0:
                # Value of 0 means no limit (manual stop required)
                self.recording_duration = 0

            # Start/Stop recording toggle button
            self.handle_recording_button()

            # Automatic stop check
            self.handle_automatic_stop()

            # Display recording time if recording
            if self.is_recording and self.recording_time is not None:
                imgui.spacing()
                recording_time_str = self.convert_seconds_to_hms(self.recording_time)
                imgui.text_colored(f"Recording... {recording_time_str}", 1.0, 0.2, 1.0)

            # Check for recording errors
            if (message := self.notifications.pull_notification(GuiNotification.RECORDING_ERROR)) is not None:
                self.is_recording = False
                self.recording_error_message = message

            if not self.is_recording:
                imgui.spacing()
                imgui.separator()

                if self.recording_error_message:
                    # Show error message if recording failed
                    imgui.spacing()
                    imgui.spacing()
                    imgui.push_text_wrap_pos()
                    imgui.text_colored(f"ERROR: {self.recording_error_message}", 1.0, 0.2, 0.2)
                    imgui.pop_text_wrap_pos()
                    imgui.separator()

                elif self.recording_last_saved_file_path:
                    # Show the path where the recording was saved
                    imgui.spacing()
                    imgui.text_colored(f"Recording saved to:", 0.2, 1.0, 1.0)
                    ih.display_trimmed_path_with_tooltip(self.recording_last_saved_file_path, available_width)

                # Add a button to open the video folder
                if not self.is_recording:
                    imgui.spacing()
                    open_folder_button(self.recording_directory)


    def handle_recording_button(self):
        """
        Checks if the recording file already exists and shows a confirmation dialog if it does.
        """
        dialog_title = "Confirm Overwrite Recording"

        imgui.spacing()
        if imgui.button("Start Recording" if not self.is_recording else "Stop Recording"):           
            if self.is_recording:
                self.stop_recording()
                return
            
            if (Path(self.recording_directory) / self.recording_file_name).exists():
                imgui.open_popup(dialog_title)
            else:
                self.start_recording()

        if confirm_dialog(f'A recording with this name already exists:\n"{self.recording_file_name}"\n\nDo you want to overwrite it?',
                          dialog_title):
            self.start_recording()


    def start_recording(self):
        
        self.is_recording = True
        self.recording_error_message = None
        self.recording_last_saved_file_path = None
        
        self.notifications.push_notification(GuiNotification.RECORDING_STATE_CHANGED, {'is_recording': self.is_recording})


    def stop_recording(self):
        
        self.is_recording = False
        self.recording_last_saved_file_path = self.recording_directory / self.recording_file_name
        
        self.notifications.push_notification(GuiNotification.RECORDING_STATE_CHANGED, {'is_recording': self.is_recording})
        

    def handle_automatic_stop(self):
        if self.is_recording and self.recording_time is not None and self.recording_duration > 0:
            if self.recording_time >= self.recording_duration:
                self.stop_recording()

    @staticmethod
    def convert_seconds_to_hms(seconds: Union[int, float]) -> str:
        seconds = int(seconds)  # Ensure seconds are whole numbers
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


# -- gui/plasma_fractal_gui.py

 

class PlasmaFractalGUI:
    """
    Manages the user interface for PyPlasmaFractal.
      
    Attributes:
        animation_paused (bool): Indicates whether the plasma fractal animation is paused.
        actual_fps (float): The actual frames per second achieved by the plasma fractal visualization.
        desired_fps (float): The desired frames per second for the plasma fractal visualization.
        fade_manager (WindowFadeManager): Manages the fade effect for the control panel.
        notifications (NotificationManager[GuiNotification]): Manages notifications for the control panel.
    """

    # Notification types for the notification manager

    def __init__(self, path_manager: ConfigPathManager, 
                 function_registries: Dict[ShaderFunctionType, FunctionRegistry],
                 recording_directory: Union[Path, str], 
                 default_recording_fps: int):
         
        self.animation_paused = False
        
        # FPS display
        self.actual_fps = 0.0
        self.desired_fps = 0.0

        # Initialize the fade manager for the control panel
        self.fade_manager = WindowFadeManager(alpha_active=0.85)

        # Initialize the notification manager
        self.notifications = NotificationManager[GuiNotification]()

        # Initialize tab objects
                
        noise_function_registry = function_registries[ShaderFunctionType.NOISE]
        blend_function_registry = function_registries[ShaderFunctionType.BLEND]
        warp_function_registry  = function_registries[ShaderFunctionType.WARP]
        color_function_registry = function_registries[ShaderFunctionType.COLOR]       
        
        self.noise_tab = NoiseTab(noise_function_registry)
        self.feedback_tab = FeedbackTab(blend_function_registry, warp_function_registry, noise_function_registry)
        self.color_tab = ColorTab(color_function_registry)
        self.preset_tab = PresetTab(path_manager, self.notifications)
        self.recording_tab = RecordingTab(recording_directory, default_recording_fps, self.notifications)


    def update(self, params: PlasmaFractalParams):
        """
        Updates the UI elements in the control panel for managing plasma fractal visualization settings.

        This method handles the layout and interaction logic for the control panel, organizing settings into
        tabs. It allows users to modify plasma fractal parameters directly through graphical controls like sliders and checkboxes.

        Args:
            params (PlasmaFractalParams): The current settings of the plasma fractal that can be adjusted via the UI.
        """
        style = imgui.get_style()
        new_hdr_color = modify_rgba_color_hsv(style.colors[imgui.COLOR_HEADER], -0.05, 1.0, 1.0)

        with imgui.styled(imgui.STYLE_ALPHA, self.fade_manager.alpha), imgui.colored(imgui.COLOR_HEADER, *new_hdr_color):

            imgui.set_next_window_size(400, 800, imgui.FIRST_USE_EVER)
            with imgui.begin("Control Panel"):

                # Fade the control panel in or out based on mouse activity and window state
                self.fade_manager.update(imgui.get_mouse_pos(), 
                                         imgui.is_window_focused(imgui.FOCUS_ANY_WINDOW),
                                         imgui.get_window_position(), imgui.get_window_size())

                self.update_main_controls(params)

                with imgui.begin_tab_bar("Control Tabs") as tab_bar:
                    if tab_bar.opened:
                        with imgui.begin_tab_item("Noise", flags=tab_flag("Noise")) as noise_tab:
                            if noise_tab.selected:
                                self.noise_tab.update(params)

                        with imgui.begin_tab_item("Feedback", flags=tab_flag("Feedback")) as feedback_tab:
                            if feedback_tab.selected:
                                self.feedback_tab.update(params)

                        with imgui.begin_tab_item("Color", flags=tab_flag("Color")) as color_tab:
                            if color_tab.selected:
                                self.color_tab.update(params)

                        with imgui.begin_tab_item("Presets", flags=tab_flag("Presets")) as presets_tab:
                            if presets_tab.selected:
                                self.preset_tab.update(params)

                        with imgui.begin_tab_item("Recording", flags=tab_flag("Recording")) as recording_tab:
                            if recording_tab.selected:
                                self.recording_tab.update()


    def update_main_controls(self, params: PlasmaFractalParams):
        """
        Draws the main controls that appear above the tabs.
        
        Args:
            params (PlasmaFractalParams): The current settings of the plasma fractal.
        """
        # Display the "Reset to Defaults" button and handle the confirmation dialog
        self.show_reset_button_and_confirm_dialog(params)

        # Display the current FPS in the same line as the "Reset to Defaults" button
        self.display_fps_same_line()

        width = imgui.get_content_region_available_width()

        imgui.set_next_item_width(width - 160)
        ih.slider_float("Speed", params, 'speed', min_value=0.01, max_value=10.0, flags=imgui.SLIDER_FLAGS_LOGARITHMIC)

        imgui.same_line()
        ih.checkbox("Paused", self, attr='animation_paused')
        imgui.spacing()

    
    def show_reset_button_and_confirm_dialog(self, params: PlasmaFractalParams):
        """
        Displays the "Reset to Defaults" button and handles the confirmation dialog.

        Args:
            params (PlasmaFractalParams): The parameters of the plasma fractal.
        """
        confirm_dialog_title = "Confirm Reset"
        
        if imgui.button("Reset to Defaults"):
            imgui.open_popup(confirm_dialog_title)

        if confirm_dialog("Are you sure you want to reset all settings to their defaults?", confirm_dialog_title):
            params.apply_defaults()
            self.notifications.push_notification(GuiNotification.NEW_PRESET_LOADED)
    
    
    def display_fps_same_line(self):
        """
        Displays the current FPS in the same line as the "Reset to Defaults" button, right-aligned to the content area
        and color-coded based on the difference between actual and desired FPS.
        """
        if self.actual_fps:
            tolerance = 0.05 * self.desired_fps
            color = (0.2, 1.0, 0.2) if abs(self.actual_fps - self.desired_fps) <= tolerance else (1.0, 0.9, 0.2)
            fps_text = f"FPS: {self.actual_fps:.0f}"
        else:
            color = (1.0, 0.9, 0.2)
            fps_text = "FPS: N/A"
        
        content_width = imgui.get_content_region_available_width()
        fps_text_width = imgui.calc_text_size(fps_text)[0]

        # Add spacing to align FPS text to the right
        imgui.same_line(content_width - fps_text_width)
        imgui.text_colored(fps_text, *color)
          
        imgui.spacing()


# ---- bridge
# What the main loop (main.py) did around the control panel: one FunctionRegistry per shader folder, the params loaded
# from fractal_config.json, the GUI. The fractal itself is rendered by shaders behind ImGui; paint_fractal() stands in
# for it with a coarse plasma in the current colour settings, so the panel floats over a picture as it does in the app.

TABS = ("Noise", "Feedback", "Color", "Presets", "Recording")

registries = {
    ShaderFunctionType.NOISE: FunctionRegistry(NOISE_DESCR, category='noise'),
    ShaderFunctionType.BLEND: FunctionRegistry(BLEND_DESCR, category='blend'),
    ShaderFunctionType.WARP: FunctionRegistry(WARP_DESCR, category='warp'),
    ShaderFunctionType.COLOR: FunctionRegistry(COLOR_DESCR, category='color'),
}
path_manager = ConfigPathManager('PyPlasmaFractal', 'zett42', app_specific_path=APP_DIR)
gui = PlasmaFractalGUI(path_manager, registries, path_manager.user_specific_path / 'videos', 60.0)
params = PlasmaFractalParams(registries)
params.merge_dict(CONFIG)

class ih:                                               # the module mylib/gui/imgui_helper, imported by the GUI as ih
    collapsing_header, slider_int, slider_float = map(staticmethod, (collapsing_header, slider_int, slider_float))
    checkbox, list_combo, enum_combo, input_text = map(staticmethod, (checkbox, list_combo, enum_combo, input_text))
    input_int, slider_vec2, resized_items, indented = map(staticmethod, (input_int, slider_vec2, resized_items, indented))
    display_trimmed_path_with_tooltip, show_tooltip, plot_callable = map(staticmethod, (
        display_trimmed_path_with_tooltip, show_tooltip, plot_callable))

shown = {"tab": None, "drawn": None}                    # the tab whose body was drawn, to tell a click from a request


def watch(label, update):
    def watched(*args):
        shown["drawn"] = label
        return update(*args)
    return watched


for _label, _tab in zip(TABS, (gui.noise_tab, gui.feedback_tab, gui.color_tab, gui.preset_tab, gui.recording_tab)):
    _tab.update = watch(_label, _tab.update)


def tab_flag(label):                                    # selects the tab STATE names until its body shows
    wanted = STATE["tab"] if STATE["tab"] in TABS else TABS[0]
    return imgui.TAB_ITEM_SET_SELECTED if label == wanted and shown["tab"] != wanted else 0


def pick(value, keys):
    return value if value in keys else keys[0]


def clamp(value, low, high):
    return max(low, min(high, value))


def plasma(x, y, noise):
    total, norm, amp, freq, angle = 0.0, 0.0, 1.0, clamp(noise.scale, 0.05, 20.0), 0.0
    for octave in range(clamp(int(noise.octaves), 1, 6)):
        u = (x * math.cos(angle) - y * math.sin(angle)) * freq * 2.2
        v = (x * math.sin(angle) + y * math.cos(angle)) * freq * 2.2
        t = noise.time_offset + octave * noise.time_offset_increment
        total += amp * math.sin(u * 1.7 + 1.9 * math.sin(v * 1.3 + t)) * math.cos(v * 1.1 - 1.4 * math.sin(u * 0.8 - t))
        norm += amp
        amp *= noise.gain
        freq *= noise.position_scale_factor
        angle += noise.rotation_angle_increment + 0.5
    return 0.5 + 0.5 * total / max(norm, 1e-6)


def mix(a, b, f):
    return [a[i] + (b[i] - a[i]) * f for i in range(3)]


def colorize(x, y, gray):
    name = params.color_function
    cp = params.color_params.get(name, {})
    if name == 'gradient2':
        return mix(cp['start_color'], cp['end_color'], gray)
    if name == 'gradient3':
        m = clamp(cp['mid_position'], 0.01, 0.99)
        if gray < m:
            return mix(cp['start_color'], cp['mid_color'], gray / m)
        return mix(cp['mid_color'], cp['end_color'], (gray - m) / (1 - m))
    if name == 'gradient2_noise':
        h, s, v = colorsys.rgb_to_hsv(*cp['end_color'][:3])
        shifted = colorsys.hsv_to_rgb((h + cp['hue_shift_factor'] * 4 * plasma(y, x, params.warp_noise)) % 1.0, s, v)
        return mix(cp['start_color'], shifted, gray)
    if name == 'gradient3_noise':
        pick3 = plasma(y + 3.0, x, params.warp_noise)
        end = cp['end_color1'] if pick3 < 0.4 else cp['end_color2'] if pick3 < 0.6 else cp['end_color3']
        return mix(cp['start_color'], end, gray)
    return [gray, gray, gray]


painted = {"key": None, "grid": None}


def paint_fractal():
    x0, y0 = imgui.get_window_position()
    width, height = imgui.get_window_size()
    cols, rows = 96, 66
    key = repr((width, height, params.noise.to_dict(), params.warp_noise.to_dict(), params.brightness,
                params.contrast_steepness, params.contrast_midpoint, params.color_function,
                params.color_params.get(params.color_function)))
    if key != painted["key"]:                           # the picture is computed again only when a setting changed
        painted["key"], painted["grid"] = key, fractal_grid(width, height, cols, rows)
    grid = painted["grid"]
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(x0, y0, x0 + width, y0 + height, False)
    cw, ch = width / cols, height / rows
    for j in range(rows):
        for i in range(cols):
            draw_list.add_rect_filled_multicolor(x0 + i * cw, y0 + j * ch, x0 + (i + 1) * cw + 1, y0 + (j + 1) * ch + 1,
                                                 grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
    draw_list.pop_clip_rect()


def fractal_grid(width, height, cols, rows):
    grid = []
    for j in range(rows + 1):
        row = []
        for i in range(cols + 1):
            x, y = i / cols * width / height, j / rows
            gray = sigmoid_contrast(plasma(x, y, params.noise), params.contrast_steepness, params.contrast_midpoint)
            r, g, b = colorize(x, y, clamp(gray * params.brightness, 0.0, 1.0))
            row.append(imgui.get_color_u32_rgba(clamp(r, 0, 1), clamp(g, 0, 1), clamp(b, 0, 1), 1.0))
        grid.append(row)
    return grid


popup = {"open": False}


def confirm_reset_popup(wanted):                        # the pointer's part: open or close "Confirm Reset" as STATE says
    imgui.begin("Control Panel")                        # the popup's id belongs to the window that opens it
    is_open = imgui.is_popup_open("Confirm Reset")
    if is_open != popup["open"]:                        # "Reset to Defaults", "Yes" or "No" was clicked
        wanted = is_open
    elif wanted and not is_open:
        imgui.open_popup("Confirm Reset")
    elif is_open and not wanted and imgui.begin_popup_modal("Confirm Reset")[0]:
        imgui.close_current_popup()
        imgui.end_popup()
    imgui.end()
    popup["open"] = wanted
    return wanted


def draw():
    preset_tab, recording_tab = gui.preset_tab, gui.recording_tab
    gui.animation_paused = bool(STATE["paused"])
    gui.actual_fps = max(0.0, float(STATE["fps"]))
    gui.desired_fps = 60.0
    params.speed = clamp(float(STATE["speed"]), 0.01, 10.0)
    params.noise.noise_algorithm = pick(STATE["noise_algorithm"], registries[ShaderFunctionType.NOISE].get_function_keys())
    params.noise.octaves = clamp(int(STATE["octaves"]), 1, 12)
    params.brightness = clamp(float(STATE["brightness"]), 0.0, 2.0)
    params.enable_feedback = bool(STATE["enable_feedback"])
    params.enable_feedback_blur = bool(STATE["enable_blur"])
    params.warp_function = pick(STATE["warp_function"], registries[ShaderFunctionType.WARP].get_function_keys())
    params.color_function = pick(STATE["color_function"], registries[ShaderFunctionType.COLOR].get_function_keys())

    PRESET_DIRS[USER_DIR + "/presets"] = [str(name) for name in STATE["user_presets"]]
    preset_tab.preset_list = preset_tab.storage_manager.list()
    preset_tab.selected_preset_index = clamp(int(STATE["selected_preset"]), -1, len(preset_tab.preset_list) - 1)
    preset_tab.current_preset_name = str(STATE["preset_name"])
    preset_tab.preset_error_message = STATE["preset_error"] or None

    resolutions = ['HD 720p', 'Full HD 1080p', '2K', '4K UHD', '8K UHD', 'Custom']
    recording_tab.recording_resolution = pick(STATE["resolution"], resolutions)
    if recording_tab.recording_width is None:
        recording_tab.recording_width, recording_tab.recording_height = 1280, 720
    recording_tab.is_recording = bool(STATE["recording"])
    recording_tab.recording_time = max(0, STATE["recording_time"])

    paint_fractal()
    font = FONT.get("roboto")
    if font is not None:
        imgui.push_font(font)
    gui.update(params)                                  # the original: one frame of the control panel
    STATE["confirm_reset"] = confirm_reset_popup(bool(STATE["confirm_reset"]))
    if font is not None:
        imgui.pop_font()

    wanted = STATE["tab"] if STATE["tab"] in TABS else TABS[0]
    if shown["drawn"] != shown["tab"] and shown["drawn"] != wanted and shown["tab"] == wanted:
        STATE["tab"] = shown["drawn"]                   # a click on another tab
    shown["tab"] = shown["drawn"]
    STATE["paused"] = gui.animation_paused
    STATE["speed"] = params.speed
    STATE["noise_algorithm"] = params.noise.noise_algorithm
    STATE["octaves"] = params.noise.octaves
    STATE["brightness"] = params.brightness
    STATE["enable_feedback"] = params.enable_feedback
    STATE["enable_blur"] = params.enable_feedback_blur
    STATE["warp_function"] = params.warp_function
    STATE["color_function"] = params.color_function
    STATE["user_presets"] = list(PRESET_DIRS[USER_DIR + "/presets"])
    STATE["selected_preset"] = preset_tab.selected_preset_index
    STATE["preset_name"] = preset_tab.current_preset_name
    STATE["preset_error"] = preset_tab.preset_error_message or ""
    STATE["resolution"] = recording_tab.recording_resolution
    STATE["recording"] = recording_tab.is_recording
