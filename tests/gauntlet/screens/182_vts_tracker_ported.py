"""Lilac's VTS Tracker: the control panel of a webcam face tracker that drives VTube Studio parameters.

Ported from https://github.com/lilac-galaxy/lilacs-vts-tracker at 8fe6453, application/application.py,
translated from imgui_bundle to pyimgui.
Copyright (c) 2025 lilacGalaxy. MIT licence: the text is in the LICENSE beside this file.
"""
import math
from enum import Enum

import meltygui_imgui as imgui

TITLE = "Lilac's VTS Tracker"
SIZE = (1280, 720)          # impl_pysdl2_init: width, height = 1280, 720
STATE = {
    "tracking": True,                               # a face is in view: the windows show results
    "parameters": 15,                               # how many parameters parameters.json defines
    "open_parameters": ["Brows Shape", "Mouth Open"],   # the parameter groups whose header is open
    "brows_scale": 1.0,                             # Brows Shape Scale
    "brows_clamp": False,                           # Brows Shape Clamp: shows its Min and Max
    "jaw_open": 0.32,                               # the jawOpen blendshape score: bars, outputs, landmarks
    "outputs": 21,                                  # how many outputs the computer sent last
}

# ---- stand-ins
# What the application gets from outside, as fixed sample data: the parameter configuration (parameters.json),
# and the results of the mediapipe face landmarker for one webcam frame.


class InputBlendshapeOption:
    def __init__(self, name, sign=1):
        self.name = name
        self.sign = sign


class LandmarkCalculateOption(Enum):
    ELLIPSE_FIT = 1
    HULL_CALCULATION = 2


class ParameterType(Enum):
    BLENDSHAPE = 1
    LANDMARK = 2


class BaseParameter:
    def __init__(self, name, output_id, scale=1.0, offset=0.0, clamp=True, min_val=0.0, max_val=1.0):
        self.name = name
        self.output_id = output_id
        self.scale = scale
        self.offset = offset
        self.clamp = clamp
        self.min_val = min_val
        self.max_val = max_val


class BlendshapeParameter(BaseParameter):
    def __init__(self, name, input_parameters, output_id, **kwargs):
        super().__init__(name, output_id, **kwargs)
        self.input_parameters = [InputBlendshapeOption(**p) for p in input_parameters]


class LandmarkParameter(BaseParameter):
    def __init__(self, name, input_landmark_set, calculate_option, output_id, **kwargs):
        super().__init__(name, output_id, **kwargs)
        self.input_landmark_set = input_landmark_set
        self.calculate_option = LandmarkCalculateOption[calculate_option]


class Parameter:
    def __init__(self, parameter_type, **kwargs):
        self.parameter_type = ParameterType[parameter_type]
        if self.parameter_type == ParameterType.BLENDSHAPE:
            self.parameter = BlendshapeParameter(**kwargs)
        else:
            self.parameter = LandmarkParameter(**kwargs)


def _b(name, output_id, inputs, scale=1.0, offset=0.0, clamp=False, min_val=0.0, max_val=1.0):
    return dict(parameter_type="BLENDSHAPE", name=name, output_id=output_id, scale=scale, offset=offset, clamp=clamp,
                min_val=min_val, max_val=max_val, input_parameters=[dict(name=n, sign=s) for n, s in inputs])


def _l(name, output_id, landmark_set, option, scale, offset, clamp):
    return dict(parameter_type="LANDMARK", name=name, output_id=output_id, scale=scale, offset=offset, clamp=clamp,
                min_val=0.0, max_val=1.0, input_landmark_set=landmark_set, calculate_option=option)


SMILE = [("mouthSmileLeft", 1), ("mouthSmileRight", 1), ("mouthPucker", -1), ("mouthShrugLower", -1)]
PARAMETERS_JSON = [         # the repository's parameters.json
    _b("Brows Shape", "Brows", [("browInnerUp", 1), ("browOuterUpLeft", 1), ("browOuterUpRight", 1),
                                ("browDownLeft", -1), ("browDownRight", -1)]),
    _b("Brow Left Y", "BrowLeftY", [("browInnerUp", 1), ("browOuterUpLeft", 1), ("browDownLeft", -1)]),
    _b("Brow Right Y", "BrowRightY", [("browInnerUp", 1), ("browOuterUpRight", 1), ("browDownRight", -1)]),
    _l("Cheek Puff", "CheekPuff", "face_oval_xy", "ELLIPSE_FIT", 30, 0.65, True),
    _l("Left Eye Open", "EyeOpenLeft", "left_eye_xy", "ELLIPSE_FIT", 10, 0.15, True),
    _l("Right Eye Open", "EyeOpenRight", "right_eye_xy", "ELLIPSE_FIT", 10, 0.15, True),
    _b("Left Eye X", "EyeLeftX", [("eyeLookOutLeft", -1), ("eyeLookInLeft", 1)]),
    _b("Right Eye X", "EyeRightX", [("eyeLookOutRight", 1), ("eyeLookInRight", -1)]),
    _b("Left Eye Y", "EyeLeftY", [("eyeLookUpLeft", 1), ("eyeLookDownLeft", -1)]),
    _b("Right Eye Y", "EyeRightY", [("eyeLookUpRight", 1), ("eyeLookDownRight", -1)]),
    _l("Mouth Open", "MouthOpen", "lips_xyz", "HULL_CALCULATION", 20, 0.035, False),
    _l("Mouth Open Plus Volume", "VoiceVolumePlusMouthOpen", "lips_xyz", "HULL_CALCULATION", 20, 0.045, False),
    _b("Mouth Smile", "MouthSmile", SMILE),
    _b("Mouth Smile Plus Frequency", "VoiceFrequencyPlusMouthSmile", SMILE, scale=0.5),
    _b("Mouth X Blendshape", "mouthX", [("mouthRight", 1), ("mouthPressRight", 1), ("mouthLeft", -1),
                                        ("mouthPressLeft", -1)], scale=3.0, clamp=True, min_val=-1),
]


class ParameterConfigs:
    def __init__(self):
        self.parameters = [Parameter(**dict(p)) for p in PARAMETERS_JSON]
        self.face_position_offset = (0.0, 0.0, 0.0)
        self.face_rotation_offset = (0.0, 0.0, 0.0)

    def config_reset(self):
        pass

    def config_defaults(self):
        pass

    def file_save(self):
        pass


BLENDSHAPE_NAMES = [
    "_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff",
    "cheekSquintLeft", "cheekSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight",
    "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight",
    "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen", "jawRight",
    "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel",
    "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker",
    "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft",
    "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight",
    "noseSneerLeft", "noseSneerRight",
]


def _score(i):
    """A fixed blendshape score in [0, 1), mostly small, like a resting face."""
    v = (math.sin(i * 12.9898) * 43758.5453) % 1.0
    return round(v ** 3 * 0.6, 4)


def blendshapes(jaw_open):
    shapes = {name: _score(i) for i, name in enumerate(BLENDSHAPE_NAMES)}
    shapes["_neutral"] = 0.0
    shapes["eyeBlinkLeft"], shapes["eyeBlinkRight"] = 0.08, 0.07
    shapes["mouthSmileLeft"], shapes["mouthSmileRight"] = 0.41, 0.37
    shapes["jawOpen"] = jaw_open
    shapes["mouthClose"] = round(max(0.0, 0.2 - jaw_open * 0.5), 4)
    return shapes


def landmarks(jaw_open):
    """Normalised image positions of the face mesh: the oval, brows, eyes, nose and lips, and points between."""
    cx, cy = 0.5, 0.48
    sets = {k: [] for k in ("all_xy", "lips_xy", "left_eye_xy", "right_eye_xy", "left_eyebrow_xy",
                            "right_eyebrow_xy", "face_oval_xy")}

    def ring(name, x0, y0, rx, ry, n, start=0.0, end=2 * math.pi):
        for k in range(n):
            a = start + (end - start) * k / (n if end - start >= 2 * math.pi else n - 1)
            p = (x0 + rx * math.cos(a), y0 + ry * math.sin(a))
            sets[name].append(p)
            sets["all_xy"].append(p)

    ring("face_oval_xy", cx, cy + 0.01, 0.105, 0.145, 36)
    ring("left_eye_xy", cx + 0.042, cy - 0.025, 0.02, 0.008, 16)
    ring("right_eye_xy", cx - 0.042, cy - 0.025, 0.02, 0.008, 16)
    ring("left_eyebrow_xy", cx + 0.044, cy - 0.036, 0.028, 0.012, 10, math.pi * 1.1, math.pi * 1.9)
    ring("right_eyebrow_xy", cx - 0.044, cy - 0.036, 0.028, 0.012, 10, math.pi * 1.1, math.pi * 1.9)
    ring("lips_xy", cx, cy + 0.068, 0.034, 0.008 + 0.03 * jaw_open, 20)
    ring("lips_xy", cx, cy + 0.068, 0.024, 0.003 + 0.022 * jaw_open, 20)
    for k in range(14):                                     # the nose bridge and tip
        p = (cx + 0.004 * math.sin(k), cy - 0.02 + k * 0.0045)
        sets["all_xy"].append(p)
    for i in range(-8, 9):                                  # the mesh between the features
        for j in range(-10, 12):
            x, y = cx + i * 0.0115, cy + j * 0.0118
            if ((x - cx) / 0.098) ** 2 + ((y - cy - 0.01) / 0.138) ** 2 < 1.0:
                sets["all_xy"].append((x + 0.002 * math.sin(j * 1.7), y + 0.002 * math.cos(i * 1.3)))
    return sets


def outputs(configs, shapes, jaw_open):
    out = []
    for parameter in configs.parameters:
        p = parameter.parameter
        if parameter.parameter_type == ParameterType.BLENDSHAPE:
            pos = max([shapes[i.name] for i in p.input_parameters if i.sign == 1] or [0.0])
            neg = max([shapes[i.name] for i in p.input_parameters if i.sign == -1] or [0.0])
            raw = pos - neg
        else:
            raw = {"face_oval_xy": 0.69, "left_eye_xy": 0.27, "right_eye_xy": 0.26}.get(p.input_landmark_set,
                                                                                     0.031 + 0.05 * jaw_open)
        value = (raw - p.offset) * p.scale
        if p.clamp:
            value = max(min(value, p.max_val), p.min_val)
        out.append({"id": p.output_id, "value": value})
    pose = [("FacePositionX", -1.284), ("FacePositionY", 0.613), ("FacePositionZ", -41.07),
            ("FaceAngleX", 4.82), ("FaceAngleY", -7.315), ("FaceAngleZ", 1.906)]
    return out + [{"id": k, "value": v} for k, v in pose]


class ParameterComputerResults:
    def __init__(self, outputs, landmarks, blendshapes, timestamp):
        self.outputs = outputs
        self.landmarks = landmarks
        self.blendshapes = blendshapes
        self.timestamp = timestamp

    @property
    def output_dict(self):
        return {output["id"]: output["value"] for output in self.outputs}


class ParameterComputer:
    """compute_parameters.ParameterComputer: the configuration and the results of the last webcam frame."""

    def __init__(self):
        self.parameter_configs = ParameterConfigs()
        self.results = None

    def get_results(self):
        return self.results


# ---- original
# The application's interface code, as published (translated from imgui_bundle).


class Application:
    def __init__(self):
        self.should_close = False

    def draw_windows(self, computer: ParameterComputer):
        self.draw_parameter_window(computer.parameter_configs, computer)
        results = computer.get_results()
        blendshapes = None
        outputs = None
        landmarks = None
        if results is not None:
            blendshapes = results.blendshapes
            outputs = results.outputs
            landmarks = results.landmarks

        self.draw_blendshapes(blendshapes)
        self.draw_outputs(outputs)
        self.draw_landmarks(landmarks)

    def draw_landmark_set(self, x, y, offsets, draw_list, landmarks, color):
        for point in landmarks:
            center = imgui.Vec2(
                x + ((offsets[0] - point[0])) * 1000,
                y + (point[1] - offsets[1]) * 1000,
            )
            draw_list.add_circle_filled(
                center.x,
                center.y,
                1,
                color,
            )

    def get_landmark_offset(self, landmarks):
        num_landmarks = len(landmarks["all_xy"])
        if num_landmarks <= 0:
            return (0.0, 0.0)
        sum_x = 0
        sum_y = 0
        for point in landmarks["all_xy"]:
            sum_x += point[0]
            sum_y += point[1]
        sum_x = sum_x / num_landmarks
        sum_y = sum_y / num_landmarks
        return (sum_x, sum_y)

    def draw_landmarks(self, landmarks):
        if imgui.begin("Landmarks Window")[0]:
            if landmarks is None:
                imgui.text("No Landmark Data Available")
            else:
                draw_list = imgui.get_window_draw_list()
                x, y = imgui.get_cursor_screen_pos()
                w_size_x, w_size_y = imgui.get_window_size()
                x += w_size_x // 2
                y += w_size_y // 2
                offsets = self.get_landmark_offset(landmarks)
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["all_xy"],
                    imgui.get_color_u32_rgba(1, 1, 0, 1),
                )
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["lips_xy"],
                    imgui.get_color_u32_rgba(1, 0, 0, 1),
                )
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["left_eye_xy"],
                    imgui.get_color_u32_rgba(1, 0, 0, 1),
                )
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["right_eye_xy"],
                    imgui.get_color_u32_rgba(1, 0, 0, 1),
                )
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["left_eyebrow_xy"],
                    imgui.get_color_u32_rgba(1, 0, 0, 1),
                )
                self.draw_landmark_set(
                    x,
                    y,
                    offsets,
                    draw_list,
                    landmarks["right_eyebrow_xy"],
                    imgui.get_color_u32_rgba(1, 0, 0, 1),
                )
        imgui.end()

    def draw_outputs(self, outputs):
        if imgui.begin("Output Window")[0]:
            if outputs is None:
                imgui.text("No Output Data Available")
            else:
                for result in outputs:
                    imgui.text(result["id"])
                    imgui.same_line()
                    imgui.text(f"{result["value"]:.3f}")
        imgui.end()

    def draw_blendshapes(self, blendshapes):
        if imgui.begin("Blendshape Window")[0]:
            style_color = imgui.Vec4(0.6, 0.0, 0.4, 1.0)
            imgui.push_style_color(imgui.COLOR_PLOT_HISTOGRAM, *style_color)
            if blendshapes is None:
                imgui.text("No Blendshape Results Available")
            else:
                for blendshape_name in blendshapes:
                    imgui.progress_bar(
                        blendshapes[blendshape_name], overlay=blendshape_name
                    )
            imgui.pop_style_color()
        imgui.end()

    def draw_base_parameter_group(self, parameter: BaseParameter):
        imgui.text(f"Output: {parameter.output_id}")
        _, parameter.scale = imgui.input_float(
            f"{parameter.name} Scale: ", parameter.scale
        )
        _, parameter.offset = imgui.input_float(
            f"{parameter.name} Offset: ", parameter.offset
        )
        _, parameter.clamp = imgui.checkbox(
            f"{parameter.name} Clamp", parameter.clamp
        )
        if parameter.clamp:
            changed_min, new_min = imgui.input_float(
                f"{parameter.name} Min: ", parameter.min_val
            )
            changed_max, new_max = imgui.input_float(
                f"{parameter.name} Max: ", parameter.max_val
            )
            # Enforce min/max
            if changed_min:
                parameter.min_val = min(new_min, parameter.max_val)
            if changed_max:
                parameter.max_val = max(new_max, parameter.min_val)

    def draw_blendshape_group(self, blendshape_param: BlendshapeParameter):
        imgui.set_next_item_open(header_open(blendshape_param.name))
        expanded, _ = imgui.collapsing_header(
            f"Blendshape Calculation: {blendshape_param.name}"
        )
        if expanded:
            imgui.begin_group()
            self.draw_base_parameter_group(blendshape_param)

            if imgui.begin_table("Input Blendshapes", 2):
                imgui.table_setup_column("Parameter")
                imgui.table_setup_column("Sign")
                imgui.table_headers_row()
                for input_param in blendshape_param.input_parameters:
                    imgui.table_next_column()
                    imgui.text(input_param.name)
                    imgui.table_next_column()
                    sign_text = ""
                    if input_param.sign > 0:
                        sign_text = "Max_Positive"
                    else:
                        sign_text = "Max Negative"
                    imgui.text(sign_text)
                imgui.end_table()
            imgui.end_group()

    def draw_landmark_group(self, landmark_param: LandmarkParameter):
        imgui.set_next_item_open(header_open(landmark_param.name))
        expanded, _ = imgui.collapsing_header(
            f"Landmark Calculation: {landmark_param.name}"
        )
        if expanded:
            imgui.begin_group()
            imgui.text(f"Landmark Calculation: {landmark_param.name}")
            self.draw_base_parameter_group(landmark_param)

            imgui.text(f"Input Set: {landmark_param.input_landmark_set}")
            option_name = LandmarkCalculateOption(
                landmark_param.calculate_option
            ).name
            imgui.text(f"Calculation: {option_name}")
            imgui.end_group()

    def draw_parameter_window(
        self, configs: ParameterConfigs, computer: ParameterComputer
    ):
        if imgui.begin("Parameter Window")[0]:
            parameter: Parameter
            for parameter in configs.parameters:
                match parameter.parameter_type:
                    case ParameterType.BLENDSHAPE:
                        self.draw_blendshape_group(parameter.parameter)
                    case ParameterType.LANDMARK:
                        self.draw_landmark_group(parameter.parameter)
                imgui.separator()

            if imgui.button("reset"):
                configs.config_reset()
            if imgui.button("set defaults"):
                configs.config_defaults()
            if imgui.button("save"):
                configs.file_save()

            if imgui.button("calibrate face position") and (
                results := computer.get_results()
            ):
                output = results.output_dict
                curr_pos_of = computer.parameter_configs.face_position_offset
                curr_rot_of = computer.parameter_configs.face_rotation_offset
                configs.face_position_offset = (
                    output.get("FacePositionX", 0) + curr_pos_of[0],
                    output.get("FacePositionY", 0) + curr_pos_of[1],
                    output.get("FacePositionZ", 0) + curr_pos_of[2],
                )
                configs.face_rotation_offset = (
                    output.get("FaceAngleX", 0) + curr_rot_of[0],
                    output.get("FaceAngleY", 0) + curr_rot_of[1],
                    output.get("FaceAngleZ", 0) + curr_rot_of[2],
                )
                configs.file_save()
        imgui.end()

    def keep_drawing(self):
        return not self.should_close

# ---- bridge
# The four windows have no place of their own (imgui.ini keeps them): side by side here.

LAYOUT = {"Parameter Window": (0, 0, 440, 720), "Blendshape Window": (440, 0, 250, 720),
          "Output Window": (690, 0, 250, 720), "Landmarks Window": (940, 0, 340, 720)}
app = None
computer = None
context = None


def header_open(name):
    """A parameter group's header is open when STATE names it."""
    return name in STATE["open_parameters"]


def draw():
    global app, computer, context
    if app is None or context is not imgui.get_current_context():     # anew with each imgui context
        context = imgui.get_current_context()
        app = Application()
        computer = ParameterComputer()
    configs = computer.parameter_configs
    configs.parameters = ParameterConfigs().parameters[:max(0, min(len(PARAMETERS_JSON), int(STATE["parameters"])))]
    if configs.parameters:
        brows = configs.parameters[0].parameter
        brows.scale = float(STATE["brows_scale"])
        brows.clamp = bool(STATE["brows_clamp"])
    jaw = min(max(float(STATE["jaw_open"]), 0.0), 1.0)
    if STATE["tracking"]:
        shapes = blendshapes(jaw)
        sent = outputs(ParameterConfigs(), shapes, jaw)[:max(0, int(STATE["outputs"]))]
        computer.results = ParameterComputerResults(sent, landmarks(jaw), shapes, 0)
    else:
        computer.results = None

    w, h = SIZE
    imgui.get_window_draw_list().add_rect_filled(0, 0, w, h, imgui.get_color_u32_rgba(0.1, 0.0, 0.2, 1))   # glClearColor
    for name, (x, y, ww, wh) in LAYOUT.items():
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
        imgui.set_window_size_named(name, ww, wh, imgui.ALWAYS)

    app.draw_windows(computer)          # the original

    if configs.parameters:
        STATE["brows_scale"] = configs.parameters[0].parameter.scale
        STATE["brows_clamp"] = configs.parameters[0].parameter.clamp
