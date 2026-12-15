"""SPlisHSPlasH Simulator: the GUI of the SPH fluid simulator, translated line by line from C++.

Ported from https://github.com/InteractiveComputerGraphics/SPlisHSPlasH at e54ac80,
Simulator/GUI/imgui/Simulator_GUI_imgui.cpp, Simulator/GUI/imgui/LogWindow.cpp and GUI/imgui/imguiParameters.cpp.
Copyright (c) 2016 Jan Bender. MIT licence: the text is in the LICENSE beside this file.
"""
import colorsys
import enum
import math

import meltygui_imgui as imgui

TITLE = "SPlisHSPlasH"
SIZE = (1280, 960)          # MiniGL::init(1280, 960, ...)
STATE = {
    "scale_index": 0,               # GUI > Scale - 100% ... 200%: font size and item widths
    "show_log_window": True,        # GUI > Show log window
    "log_filter": 1,                # the Log window's filter: Debug, Info, Warning, Error
    "log_lines": 18,                # how many messages the log holds
    "tab": "Simulation",            # the Settings tab: Simulation, Fluid Model, Visualization, Export
    "current_fluid_model": 0,       # Fluid Model > Current fluid model
    "color_map": 0,                 # Color map of the current fluid model: None, Jet, Plasma, ...
    "pause": False,                 # General > Pause
    "time": 0.8125,                 # the simulation time, read only
    "time_step_size": 0.0025,
    "wireframe": False,
}

FONTS = {f"roboto_{i}": ("sans", s) for i, s in enumerate((15, 19, 22, 26, 30))}       # Roboto-Medium at 15 px x scale
FONTS.update({f"cousine_{i}": ("mono", s) for i, s in enumerate((15, 19, 22, 26, 30))})  # Cousine-Regular
FONT = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data: the simulation, its parameter objects
# (GenParam), the time manager, MiniGL and the logger.

USE_DOUBLE = False                  # CMake: USE_DOUBLE_PRECISION OFF, so Real is float
USE_EMBEDDED_PYTHON = False
USE_DEBUG_TOOLS = False
USE_NFD_FILE_DIALOG = False
GL_FILL, GL_LINE = 0x1B02, 0x1B01

LIMITS = {                          # std::numeric_limits<T>::min() and max()
    "Real": (1.1754943508222875e-38, 3.4028234663852886e+38),
    "unsigned int": (0, 4294967295), "unsigned short": (0, 65535), "unsigned char": (0, 255),
    "int": (-2147483648, 2147483647), "short": (-32768, 32767), "char": (-128, 127),
}

# imgui docking flags (docking branch values): the binding has no docking
ImGuiDockNodeFlags_NoDockingInCentralNode = 1 << 2
ImGuiDockNodeFlags_PassthruCentralNode = 1 << 3
ImGuiDockNodeFlags_AutoHideTabBar = 1 << 6


def dynamic_cast(cls, obj, T=None):
    """dynamic_cast<cls<T>*>(obj): obj when it is one, else None."""
    if isinstance(obj, cls) and (T is None or getattr(obj, "T", None) == T):
        return obj
    return None


def tokenize(text, tokens, delimiters):
    """Utilities::StringTools::tokenize."""
    tokens.extend(t for t in text.split(delimiters) if t != "")


class LogLevel(enum.Enum):
    DEBUG = 0
    INFO = 1
    WARN = 2
    ERR = 3


LOG = [
    (LogLevel.INFO, "SPlisHSPlasH version: 2.13.2"),
    (LogLevel.INFO, "Git refspec:          refs/heads/master"),
    (LogLevel.INFO, "Git SHA1:             e54ac80ba5784ae9821fee6e908a5b8aa574f8ad"),
    (LogLevel.INFO, "Git status:           CLEAN"),
    (LogLevel.INFO, "Host - CPU: AMD Ryzen 9 7950X 16-Core Processor"),
    (LogLevel.INFO, "Host - #threads: 32"),
    (LogLevel.INFO, "Load scene file: data/Scenes/DoubleDamBreakMultiPhase.json"),
    (LogLevel.INFO, "Neighborhood search: TreeNSearch"),
    (LogLevel.INFO, "Output directory: output/DoubleDamBreakMultiPhase"),
    (LogLevel.INFO, "Initialize static boundary simulation"),
    (LogLevel.DEBUG, "Volume map resolution: 30, 40, 30"),
    (LogLevel.INFO, "Initialize fluid particles"),
    (LogLevel.INFO, "Number of fluid particles: 26936"),
    (LogLevel.DEBUG, "Neighborhood search - point sets: 4"),
    (LogLevel.INFO, "Initialize boundary volume"),
    (LogLevel.WARN, "Only scalar and vector fields are currently supported by the partio exporter."),
    (LogLevel.INFO, "Initialization done."),
    (LogLevel.DEBUG, "Time step size: 0.0025 (CFL)"),
    (LogLevel.INFO, "---------------------------------------------------------------------------"),
    (LogLevel.INFO, "Time: 0.8125"),
    (LogLevel.DEBUG, "DFSPH - iterations: 3, iterationsV: 1"),
    (LogLevel.ERR, "Could not open file: output/DoubleDamBreakMultiPhase/state/state_1.bin"),
    (LogLevel.INFO, "Save state: output/DoubleDamBreakMultiPhase/state/state_1.bin"),
    (LogLevel.INFO, "Write scene: output/DoubleDamBreakMultiPhase/DoubleDamBreakMultiPhase.json"),
]


class BufferSink:
    def __init__(self):
        self.m_buffer = list(LOG)

    def getBuffer(self):
        return self.m_buffer

    def clearBuffer(self):
        self.m_buffer.clear()


class ConsoleSink:
    pass


class Logger:
    def __init__(self):
        self.m_sinks = [ConsoleSink(), BufferSink()]

    def getSinks(self):
        return self.m_sinks


logger = Logger()


class ParameterBase:
    """GenParam::ParameterBase: one parameter of a ParameterObject."""
    BOOL, ENUM, STRING, FUNCTION = "bool", "enum", "string", "function"
    UINT32, UINT16, UINT8, INT32, INT16, INT8 = "uint32", "uint16", "uint8", "int32", "int16", "int8"
    FLOAT, DOUBLE, VEC_FLOAT = "float", "double", "vec_float"

    def __init__(self, kind, name, label, value, group, description="", read_only=False, visible=True,
                 items=None, dim=3):
        self.kind, self.name, self.label, self.value = kind, name, label, value
        self.group, self.description, self.read_only, self.visible = group, description, read_only, visible
        self.items, self.dim = items or [], dim

    def getType(self):
        return self.kind

    def getName(self):
        return self.name

    def getLabel(self):
        return self.label

    def getDescription(self):
        return self.description

    def getGroup(self):
        return self.group

    def getReadOnly(self):
        return self.read_only

    def getVisible(self):
        return self.visible

    def getValue(self):
        return self.value

    def setValue(self, v):
        self.value = v

    def getMinValue(self):
        return LIMITS[NUMERIC_T[self.kind]][0]

    def getMaxValue(self):
        return LIMITS[NUMERIC_T[self.kind]][1]

    def getEnumValues(self):
        return [EnumValue(name) for name in self.items]

    def getDim(self):
        return self.dim

    def callFunction(self):
        pass


class EnumValue:
    def __init__(self, name):
        self.name = name


RealParameterType = ParameterBase.FLOAT
RealVectorParameterType = ParameterBase.VEC_FLOAT
NUMERIC_T = {ParameterBase.FLOAT: "Real", ParameterBase.UINT32: "unsigned int", ParameterBase.UINT16: "unsigned short",
             ParameterBase.UINT8: "unsigned char", ParameterBase.INT32: "int", ParameterBase.INT16: "short",
             ParameterBase.INT8: "char"}
NumericParameter = BoolParameter = EnumParameter = StringParameter = RealVectorParameter = FunctionParameter = \
    ParameterBase


class ParameterObject:
    def __init__(self, params):
        self.m_parameters = params

    def numParameters(self):
        return len(self.m_parameters)

    def getParameter(self, i):
        return self.m_parameters[i]


P = ParameterBase
DRAG = ["None", "Macklin et al. 2014", "Gissler et al. 2017"]
ELASTICITY = ["None", "Becker et al. 2009", "Peer et al. 2018", "Kugelstadt et al. 2021", "Kee et al. 2023"]
SURFACE_TENSION = ["None", "Becker & Teschner 2007", "Akinci et al. 2013", "He et al. 2014", "Jeske et al. 2023",
                   "Zorilla, Ritter, et al. 2020"]
VISCOSITY = ["None", "Standard viscosity", "Bender and Koschier 2017", "Peer et al. 2015", "Peer et al. 2016",
             "Takahashi et al. 2015 (improved)", "Weiler et al. 2018"]
VORTICITY = ["None", "Bender et al. 2017", "Vorticity confinement", "Liu et al. 2021"]


class FieldType(enum.Enum):
    Scalar = 0
    Vector3 = 1
    Vector6 = 2
    Matrix3 = 3
    Matrix6 = 4
    UInt = 5


class FieldDescription:
    def __init__(self, name, type, methodName=""):
        self.name, self.type, self.methodName = name, type, methodName


FIELDS = [FieldDescription("id", FieldType.UInt), FieldDescription("state", FieldType.UInt),
          FieldDescription("object_id", FieldType.UInt), FieldDescription("position", FieldType.Vector3),
          FieldDescription("position0", FieldType.Vector3), FieldDescription("velocity", FieldType.Vector3),
          FieldDescription("density", FieldType.Scalar), FieldDescription("factor", FieldType.Scalar, "DFSPH"),
          FieldDescription("advected density", FieldType.Scalar, "DFSPH"),
          FieldDescription("p / rho^2", FieldType.Scalar, "DFSPH"),
          FieldDescription("p_v / rho^2", FieldType.Scalar, "DFSPH"),
          FieldDescription("pressure acceleration", FieldType.Vector3, "DFSPH")]


class FluidModel(ParameterObject):
    """One material of the scene, with the parameters FluidModel::initParameters registers."""

    def __init__(self, id, density0, particles, reused):
        group = "Fluid Model|" + id
        super().__init__([
            P(P.FLOAT, "density0", "Rest density", density0, group, "Rest density of the fluid.", True),
            P(P.UINT32, "numParticles", "# active particles", particles, group, "Number of active fluids particles in the simulation.", True),
            P(P.UINT32, "numReusedParticles", "# reused particles", reused, group, "Number of particles the emitter system reused previously.", True),
            P(P.ENUM, "dragMethod", "Drag method", 0, "Fluid Model|Drag force", "Method to compute drag forces.", items=DRAG),
            P(P.ENUM, "elasticityMethod", "Elasticity method", 0, "Fluid Model|Elasticity", "Method to compute elastic forces.", items=ELASTICITY),
            P(P.ENUM, "surfaceTensionMethod", "Surface tension", 0, "Fluid Model|Surface tension", "Method to compute surface tension forces.", items=SURFACE_TENSION),
            P(P.ENUM, "viscosityMethod", "Viscosity", 1, "Fluid Model|Viscosity", "Method to compute viscosity forces.", items=VISCOSITY),
            P(P.ENUM, "vorticityMethod", "Vorticity", 0, "Fluid Model|Vorticity", "Method to compute vorticity forces.", items=VORTICITY),
        ])
        self.m_id = id
        self.m_xsph = ParameterObject([
            P(P.FLOAT, "xsph", "Fluid coefficient", 0.0, "Fluid Model|XSPH", "Coefficient for the XSPH velocity filter (fluid)."),
            P(P.FLOAT, "xsphBoundary", "Boundary coefficient", 0.0, "Fluid Model|XSPH", "Coefficient for the XSPH velocity filter (boundary)."),
        ])
        self.m_viscosity = ParameterObject([
            P(P.FLOAT, "viscosity", "Viscosity coefficient", 0.01, "Fluid Model|Viscosity", "Coefficient for the viscosity force computation"),
            P(P.FLOAT, "viscosityBoundary", "Viscosity coefficient (Boundary)", 0.0, "Fluid Model|Viscosity", "Coefficient for the viscosity force computation at the boundary."),
        ])

    def getId(self):
        return self.m_id

    def numberOfFields(self):
        return len(FIELDS)

    def getField(self, j):
        return FIELDS[j]

    def getXSPH(self):
        return self.m_xsph

    def getDragBase(self):
        return None

    def getSurfaceTensionBase(self):
        return None

    def getViscosityBase(self):
        return self.m_viscosity

    def getVorticityBase(self):
        return None

    def getElasticityBase(self):
        return None


class Simulation(ParameterObject):
    """Simulation::initParameters and the DFSPH time step of DoubleDamBreakMultiPhase.json."""

    def __init__(self):
        super().__init__([
            P(P.BOOL, "sim2D", "2D Simulation", False, "Simulation|Simulation", "2D/3D simulation.", True),
            P(P.BOOL, "enableZSort", "Enable z-sort", True, "Simulation|Simulation", "Enable z-sort to improve cache hits."),
            P(P.UINT32, "stepsPerZSort", "Simulation steps per z-sort", 500, "Simulation|Simulation", "Number of simulation steps which are performed before a z-sort is applied."),
            P(P.FLOAT, "particleRadius", "Particle radius", 0.025, "Simulation|Simulation", "Radius of the fluid particles.", True),
            P(P.VEC_FLOAT, "gravitation", "Gravitation", [0.0, -9.81, 0.0], "Simulation|Simulation", "Vector to define the gravitational acceleration."),
            P(P.ENUM, "cflMethod", "CFL - method", 1, "Simulation|CFL", "CFL method used for adaptive time stepping.", items=["None", "CFL", "CFL - iterations"]),
            P(P.FLOAT, "cflFactor", "CFL - factor", 1.0, "Simulation|CFL", "Factor to scale the CFL time step size."),
            P(P.FLOAT, "cflMinTimeStepSize", "CFL - min. time step size", 0.0001, "Simulation|CFL", "Min. time step size."),
            P(P.FLOAT, "cflMaxTimeStepSize", "CFL - max. time step size", 0.005, "Simulation|CFL", "Max. time step size."),
            P(P.ENUM, "kernel", "Kernel", 0, "Simulation|Kernel", "Kernel function used in the SPH model.", items=["Cubic spline", "Wendland quintic C2", "Poly6", "Spiky", "Precomputed cubic spline"]),
            P(P.ENUM, "gradKernel", "Gradient of kernel", 0, "Simulation|Kernel", "Gradient of the kernel function used in the SPH model.", items=["Cubic spline", "Wendland quintic C2", "Poly6", "Spiky", "Precomputed cubic spline"]),
            P(P.ENUM, "simulationMethod", "Simulation method", 4, "Simulation|Simulation", "Simulation method.", items=["WCSPH", "PCISPH", "PBF", "IISPH", "DFSPH", "Projective Fluids", "ICSPH"]),
            P(P.ENUM, "boundaryHandlingMethod", "Boundary handling method", 2, "Simulation|Simulation", "Boundary handling method.", True, items=["Akinci et al. 2012", "Koschier and Bender 2017", "Bender et al. 2019"]),
        ])
        self.m_timeStep = ParameterObject([
            P(P.UINT32, "iterations", "Iterations", 3, "Simulation|DFSPH", "Iterations required by the pressure solver.", True),
            P(P.UINT32, "minIterations", "Min. iterations", 2, "Simulation|DFSPH", "Minimal number of iterations of the pressure solver."),
            P(P.UINT32, "maxIterations", "Max. iterations", 100, "Simulation|DFSPH", "Maximal number of iterations of the pressure solver."),
            P(P.FLOAT, "maxError", "Max. density error(%)", 0.05, "Simulation|DFSPH", "Maximal density error (%)."),
            P(P.UINT32, "iterationsV", "Iterations (divergence)", 1, "Simulation|DFSPH", "Iterations required by the divergence solver.", True),
            P(P.UINT32, "maxIterationsV", "Max. iterations (divergence)", 100, "Simulation|DFSPH", "Maximal number of iterations of the divergence solver."),
            P(P.FLOAT, "maxErrorV", "Max. divergence error(%)", 0.1, "Simulation|DFSPH", "Maximal divergence error (%)."),
            P(P.BOOL, "enableDivergenceSolver", "Enable divergence solver", True, "Simulation|DFSPH", "Turn divergence solver on/off."),
        ])
        self.m_fluidModels = [FluidModel("first_fluid", 1000.0, 9408, 0), FluidModel("second_fluid", 500.0, 9408, 0),
                              FluidModel("third_fluid", 250.0, 8120, 0)]

    def numberOfFluidModels(self):
        return len(self.m_fluidModels)

    def getFluidModel(self, i):
        return self.m_fluidModels[i]

    def getTimeStep(self):
        return self.m_timeStep

    def is2DSimulation(self):
        return False


class SimulatorBase(ParameterObject):
    """SimulatorBase::initParameters and the per fluid render settings."""
    PAUSE = 0

    def __init__(self):
        super().__init__([
            P(P.BOOL, "pause", "Pause", False, "General|General", "Pause simulation."),
            P(P.FLOAT, "pauseAt", "Pause simulation at", -1.0, "General|General", "Pause simulation at the given time. When the value is negative, the simulation is not paused."),
            P(P.FLOAT, "stopAt", "Stop simulation at", -1.0, "General|General", "Stop simulation at the given time. When the value is negative, the simulation is not stopped."),
            P(P.UINT32, "numberOfStepsPerRenderUpdate", "# time steps / update", 2, "Visualization", "Number of simulation steps per rendered frame."),
            P(P.ENUM, "renderWalls", "Render walls", 4, "Visualization", "Make walls visible/invisible.", items=["None", "Particles (all)", "Particles (no walls)", "Geometry (all)", "Geometry (no walls)"]),
            P(P.VEC_FLOAT, "cameraPosition", "Camera position", [0.0, 3.0, 8.0], "Visualization", "Initial position of the camera.", True, False),
            P(P.VEC_FLOAT, "cameraLookat", "Camera lookat", [0.0, 0.0, 0.0], "Visualization", "Lookat point of the camera.", True, False),
            P(P.FLOAT, "dataExportFPS", "Export FPS", 25.0, "Export|General", "Frame rate of particle and rigid body export."),
            P(P.BOOL, "enableStateExport", "Simulation state export", False, "Export|General", "Enable/disable simulation state export."),
            P(P.FLOAT, "stateExportFPS", "State export FPS", 1.0, "Export|General", "Frame rate of state export."),
            P(P.STRING, "particleAttributes", "Export attributes", "velocity", "Export|General", "Attributes that are exported in the particle files (except id and position).", True),
            P(P.BOOL, "enableAsyncExport", "Asynchronous export", True, "Export|General", "Enable/disable asynchronous export of data."),
            P(P.BOOL, "enablePartioExport", "Partio Exporter", False, "Export|Particle exporters", "Enable/disable partio export."),
            P(P.BOOL, "enableVTKExport", "VTK Exporter", False, "Export|Particle exporters", "Enable/disable VTK export."),
            P(P.BOOL, "enableRigidBodyExport", "Rigid Body Exporter", False, "Export|Rigid body exporters", "Enable/disable rigid body BIN export."),
            P(P.BOOL, "enableRigidBodyOBJExport", "Rigid Body OBJ Exporter", False, "Export|Rigid body exporters", "Enable/disable rigid body OBJ export."),
            P(P.BOOL, "enableRigidBodyPLYExport", "Rigid Body PLY Exporter", False, "Export|Rigid body exporters", "Enable/disable rigid body PLY export."),
            P(P.BOOL, "enableRigidBodyVTKExport", "Rigid Body VTK Exporter", False, "Export|Rigid body exporters", "Enable/disable rigid body VTK export."),
            P(P.BOOL, "enableObjectSplitting", "Split SPH objects", False, "Export|General", "Export each SPH object in a separate file.", True),
        ])
        self.m_colorField = ["velocity"] * 3
        self.m_colorMapType = [0] * 3
        self.m_renderMin = [0.0] * 3
        self.m_renderMax = [5.0] * 3
        self.m_visible = [True] * 3

    def getValue(self, index):
        return self.m_parameters[index].value

    def setValue(self, index, value):
        self.m_parameters[index].value = value

    def getColorField(self, i):
        return self.m_colorField[i]

    def setColorField(self, i, name):
        self.m_colorField[i] = name

    def getColorMapType(self, i):
        return self.m_colorMapType[i]

    def setColorMapType(self, i, v):
        self.m_colorMapType[i] = v

    def getRenderMinValue(self, i):
        return self.m_renderMin[i]

    def setRenderMinValue(self, i, v):
        self.m_renderMin[i] = v

    def getRenderMaxValue(self, i):
        return self.m_renderMax[i]

    def setRenderMaxValue(self, i, v):
        self.m_renderMax[i] = v

    def getVisible(self, i):
        return self.m_visible[i]

    def setVisible(self, i, v):
        self.m_visible[i] = v

    def determineMinMaxOfScalarField(self):
        pass

    def updateScalarField(self):
        pass

    def writeScene(self):
        pass

    def saveState(self, name=""):
        pass

    def loadStateDialog(self):
        pass

    def reset(self):
        pass

    def singleTimeStep(self):
        pass

    def particleInfo(self, selected):
        pass


class TimeManager:
    current = None

    def __init__(self):
        self.m_time = 0.8125
        self.m_h = 0.0025

    @staticmethod
    def getCurrent():
        return TimeManager.current

    def getTime(self):
        return self.m_time

    def getTimeStepSize(self):
        return self.m_h

    def setTimeStepSize(self, v):
        self.m_h = v


TimeManager.current = TimeManager()


class MiniGL:
    m_drawMode = GL_FILL
    m_altCamera = False

    @staticmethod
    def getDrawMode():
        return MiniGL.m_drawMode

    @staticmethod
    def setDrawMode(mode):
        MiniGL.m_drawMode = mode

    @staticmethod
    def setAltCameraMode(b):
        MiniGL.m_altCamera = b


SIMULATION = Simulation()
SIMULATOR_BASE = SimulatorBase()


def tank_particles():
    """The three fluids of DoubleDamBreakMultiPhase.json a moment after release: x, y, z, speed, fluid."""
    out = []
    blocks = [(-1.0, -0.3, -1.0, -0.3, 0.75, 0), (0.3, 1.0, 0.3, 1.0, 0.75, 1), (0.3, 1.0, -1.0, -0.3, 0.6, 2)]
    step = 0.075
    for x0, x1, z0, z1, h, fluid in blocks:
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        nx = int(round((x1 - x0) / step)) + 5
        for i in range(nx):
            for k in range(nx):
                x = x0 - 2 * step + i * step
                z = z0 - 2 * step + k * step
                d = math.hypot(x - cx, z - cz)
                top = h * max(0.0, 1.0 - (d / 0.62) ** 2) + 0.05
                for j in range(int(top / step) + 1):
                    y = j * step
                    speed = 0.4 + 2.6 * d / 0.62 + 1.2 * (1 - y / (top + 1e-6))
                    out.append((x, y + 0.025, z, speed, fluid))
    return out


PARTICLES = tank_particles()


# ---- original
# The application's interface code, as published.

class imguiParameters:
    class imguiParameter:
        def __init__(self):
            self.name = ""
            self.label = ""
            self.description = ""
            self.readOnly = False

    class imguiNumericParameter(imguiParameter):
        def __init__(self, T):
            super().__init__()
            self.T = T
            self.minValue = LIMITS[T][0]
            self.maxValue = LIMITS[T][1]
            self.getFct = None
            self.setFct = None

    class imguiBoolParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.getFct = None
            self.setFct = None

    class imguiStringParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.getFct = None
            self.setFct = None

    class imguiVec3rParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.getFct = None
            self.setFct = None

    class imguiVec3fParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.getFct = None
            self.setFct = None

    class imguiEnumParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.items = []
            self.getFct = None
            self.setFct = None

    class imguiFunctionParameter(imguiParameter):
        def __init__(self):
            super().__init__()
            self.function = None

    m_format = "%.5f"
    m_step = 0.001
    m_faststep = 0.01
    m_istep = 1
    m_ifaststep = 10
    m_setFcts = []
    m_imguiParams = []

    @staticmethod
    def createNumericParameter(T, param, flags, helpText):
        rparam = dynamic_cast(imguiParameters.imguiNumericParameter, param, T)
        if (rparam is not None) and (rparam.getFct is not None):
            value = int(rparam.getFct())
            _, value = imgui.input_int(rparam.label, value, imguiParameters.m_istep, imguiParameters.m_ifaststep, flags)

            if imgui.is_item_deactivated_after_edit():
                if rparam.minValue != LIMITS[T][0]:
                    value = max(int(rparam.minValue), value)
                if rparam.maxValue != LIMITS[T][1]:
                    value = min(int(rparam.maxValue), value)
                if rparam.setFct:
                    rparam.setFct(value)
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createRealParameter(param, flags, helpText):
        # Real parameter
        rparam = dynamic_cast(imguiParameters.imguiNumericParameter, param, "Real")
        if (rparam is not None) and (rparam.getFct is not None):
            value = rparam.getFct()
            _, value = InputReal(rparam.label, value, imguiParameters.m_step, imguiParameters.m_faststep, imguiParameters.m_format, flags)

            if imgui.is_item_deactivated_after_edit():
                if rparam.minValue != LIMITS["Real"][0]:
                    value = max(rparam.minValue, value)
                if rparam.maxValue != LIMITS["Real"][1]:
                    value = min(rparam.maxValue, value)
                if rparam.setFct:
                    rparam.setFct(value)
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createBoolParameter(param, flags, helpText):
        # bool parameter
        bparam = dynamic_cast(imguiParameters.imguiBoolParameter, param)
        if (bparam is not None) and (bparam.getFct is not None):
            value = bparam.getFct()
            _, value = imgui.checkbox(bparam.label, value)

            if imgui.is_item_deactivated_after_edit():
                if not bparam.readOnly:
                    if bparam.setFct:
                        bparam.setFct(value)
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createStringParameter(param, flags, helpText):
        # string parameter
        sparam = dynamic_cast(imguiParameters.imguiStringParameter, param)
        if (sparam is not None) and (sparam.getFct is not None):
            str = sparam.getFct()
            buf_size = 1000
            value = str

            _, value = imgui.input_text(sparam.label, value, buf_size, flags)

            if imgui.is_item_deactivated_after_edit():
                if sparam.setFct:
                    sparam.setFct(value)
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createVec3rParameter(param, flags, helpText):
        # vec3 parameter
        vparam = dynamic_cast(imguiParameters.imguiVec3rParameter, param)
        if (vparam is not None) and (vparam.getFct is not None):
            value = vparam.getFct()
            _, value = imgui.input_float3(vparam.label, *value, imguiParameters.m_format, flags)

            if imgui.is_item_deactivated_after_edit():
                if vparam.setFct:
                    vparam.setFct(list(value))
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createVec3fParameter(param, flags, helpText):
        # vec3 parameter
        vparam = dynamic_cast(imguiParameters.imguiVec3fParameter, param)
        if (vparam is not None) and (vparam.getFct is not None):
            value = vparam.getFct()
            _, value = imgui.input_float3(vparam.label, *value, imguiParameters.m_format, flags)

            if imgui.is_item_deactivated_after_edit():
                if vparam.setFct:
                    vparam.setFct(list(value))
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createEnumParameter(param, flags, helpText):
        # enum parameter
        eparam = dynamic_cast(imguiParameters.imguiEnumParameter, param)
        if (eparam is not None) and (eparam.getFct is not None):
            value = eparam.getFct()
            item_current = eparam.items[value]
            if imgui.begin_combo(eparam.label, item_current).opened:
                for n in range(len(eparam.items)):
                    is_selected = (item_current == eparam.items[n])
                    if imgui.selectable(eparam.items[n], is_selected)[0]:
                        item_current = eparam.items[n]
                        if not eparam.readOnly:
                            # stop the creation of the GUI since the change of an enum value
                            # could cause a change of the GUI
                            # store the callback function and call it at the end of the GUI function
                            imguiParameters.m_setFcts.append(lambda eparam=eparam, n=n: eparam.setFct(n))
                            imgui.end_combo()
                            return True
                    if is_selected:
                        imgui.set_item_default_focus()

                imgui.end_combo()
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)
        return False

    @staticmethod
    def createFunctionParameter(param, flags, helpText):
        # bool parameter
        fparam = dynamic_cast(imguiParameters.imguiFunctionParameter, param)
        if (fparam is not None) and (fparam.function is not None):
            if imgui.button(fparam.label):
                if fparam.function:
                    fparam.function()
            if imgui.is_item_hovered():
                imgui.set_tooltip(helpText)

    @staticmethod
    def createSubgroupParameters(params):
        for subgroup_index in range(len(params)):
            subgroup = params[subgroup_index]
            imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 1.0, 0.5, 1.0)
            if (subgroup[0] == "") or (imgui.tree_node(subgroup[0], imgui.TREE_NODE_DEFAULT_OPEN)):
                imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 1.0, 1.0, 1.0)
                for i in range(len(subgroup[1])):
                    param = subgroup[1][i]
                    helpText = param.description
                    if param.readOnly:
                        helpText += " (read-only)"
                    elif (param.name != "") and (dynamic_cast(imguiParameters.imguiFunctionParameter, param) is None):		# no key help text for function parameters
                        helpText += "\n\nkey in scene file:\n" + param.name

                    flags = 0
                    if param.readOnly:
                        imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0.3, 0.3, 0.3, 1.0)
                        imgui.push_style_color(imgui.COLOR_BUTTON, 0.3, 0.3, 0.3, 1.0)
                        imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 1.0, 1.0, 1.0)
                        flags = imgui.INPUT_TEXT_READ_ONLY

                    imguiParameters.createRealParameter(param, flags, helpText)
                    imguiParameters.createNumericParameter("unsigned int", param, flags, helpText)
                    imguiParameters.createNumericParameter("unsigned short", param, flags, helpText)
                    imguiParameters.createNumericParameter("unsigned char", param, flags, helpText)
                    imguiParameters.createNumericParameter("int", param, flags, helpText)
                    imguiParameters.createNumericParameter("short", param, flags, helpText)
                    imguiParameters.createNumericParameter("char", param, flags, helpText)
                    imguiParameters.createBoolParameter(param, flags, helpText)
                    imguiParameters.createStringParameter(param, flags, helpText)
                    imguiParameters.createVec3rParameter(param, flags, helpText)
                    imguiParameters.createVec3fParameter(param, flags, helpText)
                    imguiParameters.createFunctionParameter(param, flags, helpText)
                    if imguiParameters.createEnumParameter(param, flags, helpText):
                        # stop the creation of the GUI since the change of an enum value
                        # could cause a change of the GUI
                        if param.readOnly:
                            imgui.pop_style_color(3)
                        imgui.pop_style_color(1)
                        if subgroup[0] != "":
                            imgui.tree_pop()
                        imgui.pop_style_color(1)
                        return

                    if param.readOnly:
                        imgui.pop_style_color(3)

                imgui.pop_style_color(1)
                if subgroup[0] != "":
                    imgui.tree_pop()
                imgui.separator()
            imgui.pop_style_color(1)

    @staticmethod
    def createParameterGUI():
        # always show "General"
        for group_index in range(len(imguiParameters.m_imguiParams)):
            group = imguiParameters.m_imguiParams[group_index]
            if group[0] == "General":
                imguiParameters.createSubgroupParameters(group[1])

        imgui.dummy(0, 20)

        imgui.push_style_color(imgui.COLOR_TAB, 0.3, 0.3, 0.3, 1.0)
        imgui.push_style_color(imgui.COLOR_TAB_HOVERED, 0.5, 0.5, 0.5, 1.0)
        imgui.push_style_color(imgui.COLOR_TAB_ACTIVE, 0.0, 0.3, 0.6, 1.0)
        if imgui.begin_tab_bar("TabBar", imgui.TAB_BAR_NONE).opened:
            for group_index in range(len(imguiParameters.m_imguiParams)):
                group = imguiParameters.m_imguiParams[group_index]
                if group[0] == "General":
                    continue

                if imgui.begin_tab_item(group[0], None, tab_flags(group[0])).selected:
                    imgui.dummy(0, 5)
                    imguiParameters.createSubgroupParameters(group[1])
                    imgui.end_tab_item()
            imgui.end_tab_bar()
        imgui.pop_style_color(3)

        # deferred call of callback functions
        for i in range(len(imguiParameters.m_setFcts)):
            imguiParameters.m_setFcts[i]()
        imguiParameters.m_setFcts.clear()

    @staticmethod
    def createParameterObjectGUI(paramObj):
        if paramObj is None:
            return

        numParams = paramObj.numParameters()

        for i in range(numParams):
            paramBase = paramObj.getParameter(i)

            if not paramBase.getVisible():
                continue

            group = paramBase.getGroup()
            subgroup = ""

            tokens = []
            tokenize(group, tokens, "|")
            if len(tokens) > 1:
                group = tokens[0]
                subgroup = tokens[1]

            if paramBase.getType() == RealParameterType:
                param = imguiParameters.imguiNumericParameter("Real")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.UINT32:
                param = imguiParameters.imguiNumericParameter("unsigned int")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.UINT16:
                param = imguiParameters.imguiNumericParameter("unsigned short")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.UINT8:
                param = imguiParameters.imguiNumericParameter("unsigned char")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.INT32:
                param = imguiParameters.imguiNumericParameter("int")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.INT16:
                param = imguiParameters.imguiNumericParameter("short")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.INT8:
                param = imguiParameters.imguiNumericParameter("char")
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.minValue = paramBase.getMinValue()
                param.maxValue = paramBase.getMaxValue()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.BOOL:
                param = imguiParameters.imguiBoolParameter()
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.ENUM:
                param = imguiParameters.imguiEnumParameter()
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                eparam = paramBase
                for item in eparam.getEnumValues():
                    param.items.append(item.name)
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.STRING:
                param = imguiParameters.imguiStringParameter()
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.getFct = lambda paramBase=paramBase: paramBase.getValue()
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif (paramBase.getType() == RealVectorParameterType) and (paramBase.getDim() == 3):
                param = imguiParameters.imguiVec3rParameter()
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = paramBase.getReadOnly()
                param.getFct = lambda paramBase=paramBase: list(paramBase.getValue())
                param.setFct = lambda v, paramBase=paramBase: paramBase.setValue(v)
                imguiParameters.addParam(group, subgroup, param)
            elif paramBase.getType() == ParameterBase.FUNCTION:
                param = imguiParameters.imguiFunctionParameter()
                param.name = paramBase.getName()
                param.description = paramBase.getDescription()
                param.label = paramBase.getLabel()
                param.readOnly = False
                param.function = lambda paramBase=paramBase: paramBase.callFunction()
                imguiParameters.addParam(group, subgroup, param)

    @staticmethod
    def cleanup():
        for group_index in range(len(imguiParameters.m_imguiParams)):
            group = imguiParameters.m_imguiParams[group_index]
            for subgroup_index in range(len(group[1])):
                subgroup = group[1][subgroup_index]
                subgroup[1].clear()
            group[1].clear()
        imguiParameters.m_imguiParams.clear()

    @staticmethod
    def addParam(pgroup, psubgroup, param):
        for group_index in range(len(imguiParameters.m_imguiParams)):
            group = imguiParameters.m_imguiParams[group_index]
            if group[0] == pgroup:
                for subgroup_index in range(len(group[1])):
                    subgroup = group[1][subgroup_index]
                    if subgroup[0] == psubgroup:
                        subgroup[1].append(param)
                        return
                # sub group not found
                group[1].append([psubgroup, []])
                group[1][-1][1].append(param)
                return

        # group not found
        imguiParameters.m_imguiParams.append([pgroup, []])
        imguiParameters.m_imguiParams[-1][1].append([psubgroup, []])
        imguiParameters.m_imguiParams[-1][1][-1][1].append(param)


if USE_DOUBLE:
    InputReal = imgui.input_double
else:
    InputReal = imgui.input_float


class LogWindow:
    def __init__(self):
        self.m_bufferSink = None
        self.m_lastSize = 0
        self.m_selectedFilter = 1

    def drawWindow(self, textFont):
        if self.m_bufferSink is not None:
            buffer = self.m_bufferSink.getBuffer()

            alpha = 0.8
            if False:       # ImGui::IsWindowDocked(): this binding has no docking
                alpha = 1.0
            imgui.push_style_color(imgui.COLOR_WINDOW_BACKGROUND, 0.1, 0.1, 0.1, alpha)

            imgui.begin("Log")

            if imgui.button("Clear"):
                self.m_bufferSink.clearBuffer()
            imgui.same_line()
            copy = imgui.button("Copy")
            imgui.same_line()

            items = ["Debug", "Info", "Warning", "Error"]
            currentItem = items[self.m_selectedFilter]
            imgui.push_item_width(200.0)
            if imgui.begin_combo("Filter", currentItem).opened:
                for n in range(len(items)):
                    is_selected = (self.m_selectedFilter == n)
                    if imgui.selectable(items[n], is_selected)[0]:
                        if n != self.m_selectedFilter:
                            self.m_selectedFilter = n
                    if is_selected:
                        imgui.set_item_default_focus()
                imgui.end_combo()
            imgui.pop_item_width()


            imgui.separator()
            imgui.begin_child("Scrolling")
            imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 1))
            if copy:
                pass        # ImGui::LogToClipboard(): not in this binding

            if textFont is not None:
                imgui.push_font(textFont)
            for i in range(len(buffer)):
                if (self.m_selectedFilter == 0) and (buffer[i][0] == LogLevel.DEBUG):
                    imgui.text_colored(buffer[i][1], 0.4, 1.0, 0.4, 1.0)
                elif (self.m_selectedFilter <= 1) and (buffer[i][0] == LogLevel.INFO):
                    imgui.text_colored(buffer[i][1], 1.0, 1.0, 1.0, 1.0)
                elif (self.m_selectedFilter <= 2) and (buffer[i][0] == LogLevel.WARN):
                    imgui.text_colored(buffer[i][1], 1.0, 1.0, 0.0, 1.0)
                elif (self.m_selectedFilter <= 3) and (buffer[i][0] == LogLevel.ERR):
                    imgui.text_colored(buffer[i][1], 1.0, 0.5, 0.5, 1.0)
            if textFont is not None:
                imgui.pop_font()
            # if there are new lines, scroll to bottom
            if len(buffer) > self.m_lastSize:
                self.m_lastSize = len(buffer)
                imgui.set_scroll_here_y(1.0)
            imgui.pop_style_var()
            imgui.end_child()
            imgui.pop_style_color(1)
            imgui.end()
        else:
            sinks = logger.getSinks()
            for it in sinks:
                self.m_bufferSink = dynamic_cast(BufferSink, it)
                if self.m_bufferSink is not None:
                    break

    def getSelectedFilter(self):
        return self.m_selectedFilter

    def setSelectedFilter(self, i):
        self.m_selectedFilter = i


class Simulator_GUI_imgui:
    m_baseSize = 15.0
    first = True

    def __init__(self, base):
        self.m_simulatorBase = base
        self.m_selectedParticles = []
        self.m_colorFieldNames = []
        self.m_fonts = []
        self.m_fonts2 = []
        self.m_scales = []
        self.m_currentFluidModel = 0
        self.m_currentScaleIndex = 0
        self.m_vsync = False
        self.m_alt_camera = False
        self.m_iniFound = False
        self.m_showLogWindow = True
        self.m_context = None
        self.m_dockSpaceId = 0
        self.m_logWindow = None
        self.m_showLogWindow = True

    def getSimulatorBase(self):
        return self.m_simulatorBase

    def init(self, name):
        self.m_logWindow = LogWindow()

        self.initImgui()
        self.initImguiParameters()

    def initStyle(self):
        # Setup Dear ImGui style
        imgui.style_colors_dark()

        style = imgui.get_style()
        colors = style.colors
        colors[imgui.COLOR_TEXT] = (1.00, 1.00, 1.00, 1.00)
        colors[imgui.COLOR_WINDOW_BACKGROUND] = (0.1, 0.1, 0.1, 1.0)
        style.frame_border_size = 0.5
        style.frame_rounding = 3.0
        style.tab_border_size = 1.0
        style.window_rounding = 6.0

    def initImgui(self):
        self.m_scales.append(1.0)
        self.m_scales.append(1.25)
        self.m_scales.append(1.5)
        self.m_scales.append(1.75)
        self.m_scales.append(2.0)

        for i in range(5):
            self.m_fonts.append(FONT.get(f"roboto_{i}"))
        for i in range(5):
            self.m_fonts2.append(FONT.get(f"cousine_{i}"))

        self.initStyle()

    def initImguiParameters(self):
        timeParam = imguiParameters.imguiNumericParameter("Real")
        timeParam.description = "Current simulation time"
        timeParam.label = "Time"
        timeParam.readOnly = True
        timeParam.getFct = lambda: TimeManager.getCurrent().getTime()
        imguiParameters.addParam("General", "General", timeParam)

        timeStepSizeParam = imguiParameters.imguiNumericParameter("Real")
        timeStepSizeParam.description = "Set time step size"
        timeStepSizeParam.label = "Time step size"
        timeStepSizeParam.minValue = 0.00001
        timeStepSizeParam.maxValue = 0.1
        timeStepSizeParam.getFct = lambda: TimeManager.getCurrent().getTimeStepSize()
        timeStepSizeParam.setFct = lambda v: TimeManager.getCurrent().setTimeStepSize(v)
        imguiParameters.addParam("General", "General", timeStepSizeParam)

        wireframeParam = imguiParameters.imguiBoolParameter()
        wireframeParam.description = "Switch wireframe mode"
        wireframeParam.label = "Wireframe"
        wireframeParam.readOnly = False
        wireframeParam.getFct = lambda: MiniGL.getDrawMode() == GL_LINE
        def setFct(v):
            if not v:
                MiniGL.setDrawMode(GL_FILL)
            else:
                MiniGL.setDrawMode(GL_LINE)
        wireframeParam.setFct = setFct
        imguiParameters.addParam("Visualization", "", wireframeParam)

    def alignedButton(self, label, alignment=0.5):
        style = imgui.get_style()

        size = imgui.calc_text_size(label).x + style.frame_padding.x * 2.0
        avail = imgui.get_content_region_available().x

        offset = (avail - size) * alignment
        if offset > 0.0:
            imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + offset)

        return imgui.button(label)

    def createMenuBar(self):
        openpopup = False

        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0.0, 10.0))

        if imgui.begin_main_menu_bar().opened:
            if imgui.begin_menu("File").opened:
                if imgui.menu_item("Write scene file", "Ctrl+w")[0]:
                    self.getSimulatorBase().writeScene()
                imgui.separator()
                if imgui.menu_item("Save state", "Ctrl+s")[0]:
                    self.getSimulatorBase().saveState()
                if imgui.menu_item("Load state", "Ctrl+l")[0]:
                    self.getSimulatorBase().loadStateDialog()
                imgui.end_menu()
            if imgui.begin_menu("Simulation").opened:
                if imgui.menu_item("Pause/run simulation", "Space")[0]:
                    self.switchPause()
                if imgui.menu_item("Reset simulation", "r")[0]:
                    self.getSimulatorBase().reset()
                if imgui.menu_item("Single step", "+")[0]:
                    self.getSimulatorBase().singleTimeStep()
                imgui.separator()
                if imgui.menu_item("Print particle info", "i", False, (len(self.m_selectedParticles) > 0))[0]:
                    self.particleInfo()
                if imgui.menu_item("Rescale scalar field", "m")[0]:
                    self.getSimulatorBase().determineMinMaxOfScalarField()
                imgui.end_menu()
            if imgui.begin_menu("GUI").opened:
                if imgui.menu_item("V-Sync", "", self.m_vsync)[0]:
                    self.m_vsync = not self.m_vsync
                    openpopup = True
                if imgui.menu_item("Alternative camera controls", "", self.m_alt_camera)[0]:
                    self.m_alt_camera = not self.m_alt_camera
                    MiniGL.setAltCameraMode(self.m_alt_camera)
                if imgui.menu_item("Scale - 100%", "", self.m_currentScaleIndex == 0)[0]:
                    self.m_currentScaleIndex = 0
                    self.initStyle()
                if imgui.menu_item("Scale - 125%", "", self.m_currentScaleIndex == 1)[0]:
                    self.m_currentScaleIndex = 1
                    self.initStyle()
                if imgui.menu_item("Scale - 150%", "", self.m_currentScaleIndex == 2)[0]:
                    self.m_currentScaleIndex = 2
                    self.initStyle()
                if imgui.menu_item("Scale - 175%", "", self.m_currentScaleIndex == 3)[0]:
                    self.m_currentScaleIndex = 3
                    self.initStyle()
                if imgui.menu_item("Scale - 200%", "", self.m_currentScaleIndex == 4)[0]:
                    self.m_currentScaleIndex = 4
                    self.initStyle()
                imgui.separator()
                if imgui.menu_item("Show log window", "", self.m_showLogWindow)[0]:
                    self.m_showLogWindow = not self.m_showLogWindow
                imgui.end_menu()
            imgui.end_main_menu_bar()

        imgui.pop_style_var(1)

        if openpopup:
            imgui.open_popup("Info")
            openpopup = False
        open = True
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (5.0, 5.0))
        imgui.push_style_var(imgui.STYLE_WINDOW_TITLE_ALIGN, (0.5, 0.5))
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (5.0, 15.0))
        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (10.0, 10.0))
        if imgui.begin_popup_modal("Info", open, imgui.WINDOW_ALWAYS_AUTO_RESIZE).opened:
            imgui.text("To turn on/off the vertical sync, \nyou have to restart the simulator.")
            if self.alignedButton("Close"):
                imgui.close_current_popup()
            imgui.end_popup()
        imgui.pop_style_var(4)

    def createSimulationParameterGUI(self):
        imgui.set_next_window_position(10, 10, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size(390, 900, imgui.FIRST_USE_EVER)

        alpha = 0.8
        if False:       # ImGui::IsWindowDocked(): this binding has no docking
            alpha = 1.0

        imgui.push_style_color(imgui.COLOR_WINDOW_BACKGROUND, 0.15, 0.15, 0.15, alpha)

        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (5.0, 10.0))
        imgui.begin("Settings")

        imgui.push_item_width(175 * self.m_scales[self.m_currentScaleIndex])

        imguiParameters.createParameterGUI()

        imgui.pop_item_width()
        imgui.end()
        imgui.pop_style_var(1)
        imgui.pop_style_color(1)

        if self.m_showLogWindow:
            self.m_logWindow.drawWindow(self.m_fonts2[self.m_currentScaleIndex])

    def initSimulationParameterGUI(self):
        imguiParameters.cleanup()

        sim = SIMULATION

        imguiParameters.createParameterObjectGUI(sim)
        imguiParameters.createParameterObjectGUI(sim.getTimeStep())

        # Enum for all fluid models
        if sim.numberOfFluidModels() > 0:
            model = sim.getFluidModel(self.m_currentFluidModel)

            # Select fluid model
            if True:
                param = imguiParameters.imguiEnumParameter()
                param.description = "Select a fluid model to set its parameters below."
                param.label = "Current fluid model"
                param.readOnly = False
                for j in range(sim.numberOfFluidModels()):
                    param.items.append(sim.getFluidModel(j).getId())
                param.getFct = lambda: self.m_currentFluidModel
                def setFct(v):
                    self.m_currentFluidModel = v
                    self.initSimulationParameterGUI()
                param.setFct = setFct
                imguiParameters.addParam("Fluid Model", "", param)

            # show GUI only for currently selected fluid model
            i = self.m_currentFluidModel

            self.m_colorFieldNames.clear()
            self.m_colorFieldNames.extend([""] * model.numberOfFields())

            # Select color field
            if True:
                param = imguiParameters.imguiEnumParameter()
                param.description = "Choose vector or scalar field for particle coloring."
                param.label = "Color field"
                param.readOnly = False
                idx = 0
                for j in range(model.numberOfFields()):
                    field = model.getField(j)
                    if ((field.type == FieldType.Scalar) or (field.type == FieldType.Vector3) or
                        (field.type == FieldType.UInt) or (field.type == FieldType.Matrix3) or
                        (field.type == FieldType.Vector6) or (field.type == FieldType.Matrix6)):
                        fieldName = field.name
                        self.m_colorFieldNames[idx] = fieldName
                        if field.methodName != "":
                            fieldName = fieldName + " (" + field.methodName + ")"

                        param.items.append(fieldName)
                        idx += 1
                def getFct():
                    fieldName = self.getSimulatorBase().getColorField(self.m_currentFluidModel)
                    for i in range(len(self.m_colorFieldNames)):
                        if self.m_colorFieldNames[i] == fieldName:
                            return i
                    return 0
                param.getFct = getFct
                def setFct(v):
                    self.getSimulatorBase().setColorField(self.m_currentFluidModel, self.m_colorFieldNames[v])
                    self.getSimulatorBase().determineMinMaxOfScalarField()
                    self.getSimulatorBase().updateScalarField()
                param.setFct = setFct
                imguiParameters.addParam("Fluid Model", model.getId(), param)

            # Select color map type
            if True:
                param = imguiParameters.imguiEnumParameter()
                param.description = "Choose a color map."
                param.label = "Color map"
                param.readOnly = False
                param.items.append("None")
                param.items.append("Jet")
                param.items.append("Plasma")
                param.items.append("CoolWarm")
                param.items.append("BlueWhiteRed")
                param.items.append("Seismic")
                param.getFct = lambda: self.getSimulatorBase().getColorMapType(self.m_currentFluidModel)
                param.setFct = lambda v: self.getSimulatorBase().setColorMapType(self.m_currentFluidModel, v)
                imguiParameters.addParam("Fluid Model", model.getId(), param)

            # Select color min/max value
            if True:
                param1 = imguiParameters.imguiNumericParameter("Real")
                param1.description = "Minimal value used for color-coding the color field in the rendering process."
                param1.label = "Min. value (shader)"
                param1.getFct = lambda: self.getSimulatorBase().getRenderMinValue(self.m_currentFluidModel)
                param1.setFct = lambda v: self.getSimulatorBase().setRenderMinValue(self.m_currentFluidModel, v)
                imguiParameters.addParam("Fluid Model", model.getId(), param1)

                param2 = imguiParameters.imguiNumericParameter("Real")
                param2.description = "Maximal value used for color-coding the color field in the rendering process."
                param2.label = "Max. value (shader)"
                param2.getFct = lambda: self.getSimulatorBase().getRenderMaxValue(self.m_currentFluidModel)
                param2.setFct = lambda v: self.getSimulatorBase().setRenderMaxValue(self.m_currentFluidModel, v)
                imguiParameters.addParam("Fluid Model", model.getId(), param2)

                param3 = imguiParameters.imguiFunctionParameter()
                param3.description = "Recompute min and max values for color-coding the color field in the rendering process."
                param3.label = "Rescale"
                param3.readOnly = False
                param3.function = lambda: self.getSimulatorBase().determineMinMaxOfScalarField()
                imguiParameters.addParam("Fluid Model", model.getId(), param3)

                param4 = imguiParameters.imguiBoolParameter()
                param4.description = "Define if fluid phase is rendered."
                param4.label = "Visible"
                param4.getFct = lambda: self.getSimulatorBase().getVisible(self.m_currentFluidModel)
                param4.setFct = lambda v: self.getSimulatorBase().setVisible(self.m_currentFluidModel, v)
                imguiParameters.addParam("Fluid Model", model.getId(), param4)

            imguiParameters.createParameterObjectGUI(model)
            imguiParameters.createParameterObjectGUI(model.getXSPH())
            imguiParameters.createParameterObjectGUI(model.getDragBase())
            imguiParameters.createParameterObjectGUI(model.getSurfaceTensionBase())
            imguiParameters.createParameterObjectGUI(model.getViscosityBase())
            imguiParameters.createParameterObjectGUI(model.getVorticityBase())
            imguiParameters.createParameterObjectGUI(model.getElasticityBase())

        self.initImguiParameters()

        if self.m_simulatorBase:
            imguiParameters.createParameterObjectGUI(self.m_simulatorBase)
            if USE_EMBEDDED_PYTHON:
                if self.m_simulatorBase.getScriptObject():
                    imguiParameters.createParameterObjectGUI(self.m_simulatorBase.getScriptObject())

        if USE_DEBUG_TOOLS:
            imguiParameters.createParameterObjectGUI(sim.getDebugTools())

    def update(self):
        # init dock space
        dockspaceFlags = ImGuiDockNodeFlags_PassthruCentralNode | ImGuiDockNodeFlags_NoDockingInCentralNode | ImGuiDockNodeFlags_AutoHideTabBar
        windowFlags = imgui.WINDOW_MENU_BAR
        viewport = imgui.get_main_viewport()

        # add enough space for the menubar
        pos = [viewport.pos.x, viewport.pos.y]
        size = [viewport.size.x, viewport.size.y]
        size[1] -= self.m_baseSize * self.m_scales[self.m_currentScaleIndex]
        pos[1] += self.m_baseSize * self.m_scales[self.m_currentScaleIndex]

        imgui.set_next_window_position(pos[0], pos[1])
        imgui.set_next_window_size(size[0], size[1])
        windowFlags |= imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_COLLAPSE | imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE
        windowFlags |= imgui.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS | imgui.WINDOW_NO_NAV_FOCUS
        if dockspaceFlags & ImGuiDockNodeFlags_PassthruCentralNode:
            windowFlags |= imgui.WINDOW_NO_BACKGROUND

        if self.m_fonts[self.m_currentScaleIndex] is not None:
            imgui.push_font(self.m_fonts[self.m_currentScaleIndex])
        imgui.push_style_var(imgui.STYLE_WINDOW_ROUNDING, 0.0)
        imgui.push_style_var(imgui.STYLE_WINDOW_BORDERSIZE, 0.0)
        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
        imgui.begin("DockSpace", False, windowFlags)

        if not self.m_iniFound and Simulator_GUI_imgui.first:
            Simulator_GUI_imgui.first = False
            # DockBuilderRemoveNode ... DockBuilderFinish: this binding has no docking, the bridge places
            # "Settings" left of the top 70 % and "Log" in the bottom 30 % the way this split does

        imgui.end()
        imgui.pop_style_var(3)

        self.createMenuBar()

        self.createSimulationParameterGUI()
        if self.m_fonts[self.m_currentScaleIndex] is not None:
            imgui.pop_font()

    def particleInfo(self):
        if len(self.m_selectedParticles) > 0:
            self.m_simulatorBase.particleInfo(self.m_selectedParticles)

    def switchPause(self):
        self.m_simulatorBase.setValue(SimulatorBase.PAUSE, not self.m_simulatorBase.getValue(SimulatorBase.PAUSE))

# ---- bridge
# The 3D view is OpenGL in the original (render(): MiniGL grid, coordinate system, the fluid particles):
# paint_scene stands in for it with the draw list of the window the screen is drawn in.

TABS = ["Simulation", "Fluid Model", "Visualization", "Export"]
gui = None


def tab_flags(name):
    """The Settings tab STATE names is selected."""
    return imgui.TAB_ITEM_SET_SELECTED if name == STATE["tab"] else 0


EYE, TARGET = (2.6, 3.4, 6.8), (0.1, 0.15, 0.3)        # the camera framing the tank
FOV = 40.0


def _camera():
    f = [t - e for t, e in zip(TARGET, EYE)]
    n = math.sqrt(sum(c * c for c in f))
    f = [c / n for c in f]
    r = [f[1] * 0 - f[2] * 1, f[2] * 0 - f[0] * 0, f[0] * 1 - f[1] * 0]
    n = math.sqrt(sum(c * c for c in r))
    r = [c / n for c in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    return f, r, u


def _project(p, cam):
    f, r, u = cam
    d = [a - b for a, b in zip(p, EYE)]
    z = sum(a * b for a, b in zip(d, f))
    w, h = SIZE
    focal = (h / 2) / math.tan(math.radians(FOV) / 2)
    return (w / 2 + sum(a * b for a, b in zip(d, r)) / z * focal,
            h / 2 - sum(a * b for a, b in zip(d, u)) / z * focal, z, focal)


def _jet(t):
    t = min(max(t, 0.0), 1.0)
    return (min(max(1.5 - abs(4 * t - 3), 0), 1), min(max(1.5 - abs(4 * t - 2), 0), 1),
            min(max(1.5 - abs(4 * t - 1), 0), 1))


def paint_scene(base):
    draw_list = imgui.get_window_draw_list()
    w, h = SIZE
    draw_list.add_rect_filled(0, 0, w, h, imgui.get_color_u32_rgba(0.4, 0.4, 0.4, 1.0))     # glClearColor
    cam = _camera()
    grid = imgui.get_color_u32_rgba(0.2, 0.2, 0.2, 1.0)
    for i in range(-5, 6):                                  # MiniGL::drawGrid_xz
        for a, b in (((i, 0, -5), (i, 0, 5)), ((-5, 0, i), (5, 0, i))):
            pa, pb = _project(a, cam), _project(b, cam)
            draw_list.add_line(pa[0], pa[1], pb[0], pb[1], grid, 1.0)
    origin = _project((0, 0, 0), cam)
    for axis, col in (((1, 0, 0), (1, 0, 0)), ((0, 1, 0), (0, 1, 0)), ((0, 0, 1), (0, 0, 1))):    # coordinateSystem
        p = _project(axis, cam)
        draw_list.add_line(origin[0], origin[1], p[0], p[1], imgui.get_color_u32_rgba(*col, 1.0), 2.0)

    projected = []
    for x, y, z, speed, fluid in PARTICLES:
        if not base.getVisible(fluid):
            continue
        sx, sy, depth, focal = _project((x, y, z), cam)
        projected.append((depth, sx, sy, 0.034 * focal / depth, speed, fluid))
    projected.sort(reverse=True)
    for depth, sx, sy, radius, speed, fluid in projected:
        if base.getColorMapType(fluid) == 0:
            r, g, b = colorsys.hsv_to_rgb(0.61 - 0.1 * fluid, 0.66, 0.9)        # MiniGL::hsvToRgb
        else:
            r, g, b = _jet((speed - base.getRenderMinValue(fluid)) /
                           max(1e-6, base.getRenderMaxValue(fluid) - base.getRenderMinValue(fluid)))
        shade = 0.75 + 0.25 * min(1.0, 7.5 / depth)
        draw_list.add_circle_filled(sx, sy, radius, imgui.get_color_u32_rgba(r * shade, g * shade, b * shade, 1.0), 8)


def place_docked_windows(app):
    """Where the original's first-run DockBuilder split puts Settings and Log."""
    w, h = SIZE
    top = app.m_baseSize * app.m_scales[app.m_currentScaleIndex] + 20     # the main menu bar
    body = h - top
    log_h = body * 0.3 if app.m_showLogWindow else 0.0
    imgui.set_window_position_labeled("Settings", 0, top, imgui.ALWAYS)
    imgui.set_window_size_named("Settings", w * 0.3, body - log_h, imgui.ALWAYS)
    imgui.set_window_position_labeled("Log", 0, top + body - log_h, imgui.ALWAYS)
    imgui.set_window_size_named("Log", w, log_h, imgui.ALWAYS)


gui_context = None


def draw():
    global gui, gui_context
    if gui is None or gui_context is not imgui.get_current_context():      # a new imgui context starts the GUI anew
        gui_context = imgui.get_current_context()
        Simulator_GUI_imgui.first = True
        gui = Simulator_GUI_imgui(SIMULATOR_BASE)
        gui.init("SPlisHSPlasH")
        gui.initSimulationParameterGUI()
        gui.m_logWindow.drawWindow(None)        # its first call only finds the log's buffer sink: done before frame one
    gui.m_fonts = [FONT.get(f"roboto_{i}") for i in range(5)]
    gui.m_fonts2 = [FONT.get(f"cousine_{i}") for i in range(5)]
    gui.initStyle()

    gui.m_currentScaleIndex = max(0, min(4, int(STATE["scale_index"])))
    gui.m_showLogWindow = bool(STATE["show_log_window"])
    gui.m_logWindow.setSelectedFilter(max(0, min(3, int(STATE["log_filter"]))))
    if gui.m_logWindow.m_bufferSink is not None:
        buffer = gui.m_logWindow.m_bufferSink.getBuffer()
        buffer[:] = LOG[:max(0, min(len(LOG), int(STATE["log_lines"])))]
        gui.m_logWindow.m_lastSize = len(buffer)
    fluid = max(0, min(SIMULATION.numberOfFluidModels() - 1, int(STATE["current_fluid_model"])))
    if fluid != gui.m_currentFluidModel:
        gui.m_currentFluidModel = fluid
        gui.initSimulationParameterGUI()
    SIMULATOR_BASE.setColorMapType(fluid, max(0, min(5, int(STATE["color_map"]))))
    SIMULATOR_BASE.setValue(SimulatorBase.PAUSE, bool(STATE["pause"]))
    TimeManager.getCurrent().m_time = max(0.0, float(STATE["time"]))
    TimeManager.getCurrent().setTimeStepSize(min(max(float(STATE["time_step_size"]), 0.00001), 0.1))
    MiniGL.setDrawMode(GL_LINE if STATE["wireframe"] else GL_FILL)
    if STATE["tab"] not in TABS:
        STATE["tab"] = TABS[0]

    paint_scene(SIMULATOR_BASE)
    place_docked_windows(gui)
    gui.update()                        # the original

    STATE["scale_index"] = gui.m_currentScaleIndex
    STATE["show_log_window"] = gui.m_showLogWindow
    STATE["log_filter"] = gui.m_logWindow.getSelectedFilter()
    STATE["current_fluid_model"] = gui.m_currentFluidModel
    STATE["color_map"] = SIMULATOR_BASE.getColorMapType(gui.m_currentFluidModel)
    STATE["pause"] = bool(SIMULATOR_BASE.getValue(SimulatorBase.PAUSE))
    STATE["time_step_size"] = TimeManager.getCurrent().getTimeStepSize()
    STATE["wireframe"] = MiniGL.getDrawMode() == GL_LINE
