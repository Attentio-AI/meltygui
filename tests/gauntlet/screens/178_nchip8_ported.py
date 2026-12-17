"""nCHIP-8: a CHIP-8/SCHIP interpreter with a debugger (registers, stack, disassembler, breakpoints, keypad).

Translated from https://github.com/inunix3/nchip8 at 82a36bb334ec0bc5d5051a99d7e4f4ad388f5872,
src/ui/*.cpp and include/nchip8/ui/*.hpp, include/nchip8/imgui.hpp (C++17, Dear ImGui with SDL2).
Copyright (c) 2024 inunix3. MIT licence: the text is in the LICENSE beside this file.
"""
import enum
from dataclasses import dataclass, field

import meltygui_imgui as imgui

TITLE = "nCHIP-8"
SIZE = (1280, 640)          # the "1280x640" window size of the Graphics settings
STATE = {
    "rom_loaded": True,             # a ROM is loaded; without one the main menu shows
    "debug_mode": True,             # Settings > CPU > Debug mode: the debugger windows
    "windows": ["Registers", "Stack", "Breakpoints", "Keypad", "Instruction Executor", "Disassembler"],
    "pause_screen": False,          # the "Game has been stopped" bar (Ctrl-P): behind the host window here
    "menu_open": False,             # the right-click menu
    "show_settings": False,         # the Settings window
    "show_about": False,            # the About window
    "pc": 0x20E,                    # the program counter: the yellow row in the Disassembler
    "stack": [0x226],               # return addresses on the stack
    "breakpoints": [["start", 0x200], ["row done", 0x216], ["My Breakpoint", 0x22A]],     # [name, offset]
    "opcode": 0xDA4F,               # the Instruction Executor's opcode
    "keys_held": [5],               # keypad keys held down (0x0 to 0xF)
    "layout": "Modern",             # the keypad layout: Modern or Original
    "error": "",                    # an error in the Error modal, "" none
}

# ---- stand-ins
# What the UI gets from SDL, the VM, the config file and the build, as fixed sample data.

VERSION = "1.0"
BUILD_DATE, BUILD_TIME = "Jun 16 2024", "21:47:09"     # __DATE__ and __TIME__
CLOCK = 1718567229


def time(_):            # std::time(nullptr): the clock stands still
    return CLOCK


KEY_COUNT = 16
PROG_OFFSET = 0x0200

# SDL scancodes: with the SDL backend of ImGui 1.82, io.KeysDown is indexed by them (ImGuiKey_P came in 1.87)
SDL_SCANCODE_A, SDL_SCANCODE_B, SDL_SCANCODE_C, SDL_SCANCODE_D, SDL_SCANCODE_E, SDL_SCANCODE_F = 4, 5, 6, 7, 8, 9
SDL_SCANCODE_P, SDL_SCANCODE_Q, SDL_SCANCODE_R, SDL_SCANCODE_S, SDL_SCANCODE_V, SDL_SCANCODE_W = 19, 20, 21, 22, 25, 26
SDL_SCANCODE_X, SDL_SCANCODE_Z, SDL_SCANCODE_ESCAPE = 27, 29, 41
SDL_SCANCODE_1, SDL_SCANCODE_2, SDL_SCANCODE_3, SDL_SCANCODE_4, SDL_SCANCODE_5 = 30, 31, 32, 33, 34
SDL_SCANCODE_6, SDL_SCANCODE_7, SDL_SCANCODE_8, SDL_SCANCODE_9, SDL_SCANCODE_0 = 35, 36, 37, 38, 39
ImGuiKey_P, ImGuiKey_R, ImGuiKey_Q, ImGuiKey_S = SDL_SCANCODE_P, SDL_SCANCODE_R, SDL_SCANCODE_Q, SDL_SCANCODE_S
ImGuiKey_C, ImGuiKey_Escape = SDL_SCANCODE_C, SDL_SCANCODE_ESCAPE
SCANCODE_NAMES = {4: "A", 5: "B", 6: "C", 7: "D", 8: "E", 9: "F", 19: "P", 20: "Q", 21: "R", 22: "S", 25: "V",
                  26: "W", 27: "X", 29: "Z", 30: "1", 31: "2", 32: "3", 33: "4", 34: "5", 35: "6", 36: "7",
                  37: "8", 38: "9", 39: "0", 41: "Escape"}


def SDL_GetScancodeName(scancode):
    return SCANCODE_NAMES.get(scancode, "")


ORIGINAL_LAYOUT = [
    (SDL_SCANCODE_1, 0x1), (SDL_SCANCODE_2, 0x2), (SDL_SCANCODE_3, 0x3), (SDL_SCANCODE_C, 0xC),
    (SDL_SCANCODE_4, 0x4), (SDL_SCANCODE_5, 0x5), (SDL_SCANCODE_6, 0x6), (SDL_SCANCODE_D, 0xD),
    (SDL_SCANCODE_7, 0x7), (SDL_SCANCODE_8, 0x8), (SDL_SCANCODE_9, 0x9), (SDL_SCANCODE_E, 0xE),
    (SDL_SCANCODE_A, 0xA), (SDL_SCANCODE_0, 0x0), (SDL_SCANCODE_B, 0xB), (SDL_SCANCODE_F, 0xF),
]
MODERN_LAYOUT = [
    (SDL_SCANCODE_1, 0x1), (SDL_SCANCODE_2, 0x2), (SDL_SCANCODE_3, 0x3), (SDL_SCANCODE_4, 0xC),
    (SDL_SCANCODE_Q, 0x4), (SDL_SCANCODE_W, 0x5), (SDL_SCANCODE_E, 0x6), (SDL_SCANCODE_R, 0xD),
    (SDL_SCANCODE_A, 0x7), (SDL_SCANCODE_S, 0x8), (SDL_SCANCODE_D, 0x9), (SDL_SCANCODE_F, 0xE),
    (SDL_SCANCODE_Z, 0xA), (SDL_SCANCODE_X, 0x0), (SDL_SCANCODE_C, 0xB), (SDL_SCANCODE_V, 0xF),
]


class UIStyle(enum.IntEnum):
    DARK = 0
    LIGHT = 1
    PURPLISH = 2


class VMMode(enum.Enum):
    EMPTY = 0
    RUN = 1
    STEP = 2
    PAUSED = 3


class Extension(enum.IntEnum):
    NONE = 0
    SCHIP = 1


class Waveform(enum.IntEnum):
    SINE = 0
    SQUARE = 1
    SAW = 2


@dataclass
class CPUConfig:
    cyclesPerSec: int = 250
    uncapCyclesPerSec: bool = False
    rngSeed: int = 1718551043
    rplFlags: int = 0
    debugMode: bool = False


@dataclass
class GraphicsConfig:
    offColor: tuple = (0x11, 0x13, 0x15, 0xff)
    onColor: tuple = (0x4b, 0x66, 0x78, 0xff)
    windowSize: tuple = (1280, 640)
    scaleFactor: int = 2
    enableFade: bool = True


@dataclass
class InputConfig:
    layoutIdx: int = 1      # Modern layout
    layout: list = field(default_factory=lambda: list(MODERN_LAYOUT))


@dataclass
class SoundConfig:
    enable: bool = True
    level: float = 3.00     # dB
    frequency: int = 440
    waveform: Waveform = Waveform.SQUARE


@dataclass
class UIConfig:
    style: UIStyle = UIStyle.DARK


@dataclass
class Config:           # nchip8/config.hpp, kept in nchip8.toml
    cpu: CPUConfig = field(default_factory=CPUConfig)
    graphics: GraphicsConfig = field(default_factory=GraphicsConfig)
    input: InputConfig = field(default_factory=InputConfig)
    sound: SoundConfig = field(default_factory=SoundConfig)
    ui: UIConfig = field(default_factory=UIConfig)

    def copy(self):
        return Config(CPUConfig(**vars(self.cpu)), GraphicsConfig(**vars(self.graphics)),
                      InputConfig(self.input.layoutIdx, list(self.input.layout)), SoundConfig(**vars(self.sound)),
                      UIConfig(self.ui.style))

    def writeFile(self):
        pass


@dataclass
class Quirks:
    jumpOffsetUseV0: bool = False
    wrapPixelsX: bool = False
    wrapPixelsY: bool = False
    shiftSetVxToVy: bool = False
    bitwiseResetVF: bool = True
    loadSaveIncrementI: bool = True
    draw8x16SpriteInLores: bool = False

    def copy(self):
        return Quirks(**vars(self))


@dataclass
class Breakpoint:
    name: str
    offset: int


class BreakpointMap:    # nchip8/breakpoint.hpp: breakpoints by offset and by name
    def __init__(self):
        self.m_map = {}

    def add(self, breakpoint):
        self.m_map[breakpoint.offset] = breakpoint

    def remove(self, offset):
        self.m_map.pop(offset, None)

    def clear(self):
        self.m_map.clear()

    def has(self, key):
        if isinstance(key, str):
            return any(bp.name == key for bp in self.m_map.values())
        return key in self.m_map

    def empty(self):
        return not self.m_map

    def __iter__(self):
        return iter(list(self.m_map.items()))


class _Stack:
    def __init__(self):
        self.c = []

    def size(self):
        return len(self.c)


class VMState:
    def __init__(self):
        self.pc = PROG_OFFSET
        self.i = 0
        self.dt = 0
        self.st = 0
        self.regs = [0] * 16
        self.stack = _Stack()
        self.memory = bytearray(4096)
        self.romSize = 0
        self.inputTable = [False] * KEY_COUNT


class VMError(Exception):
    pass


class InvalidOpcode(VMError):
    pass


class OperandMap:
    def __init__(self, opcode):
        self.x = (opcode >> 8) & 0xF
        self.y = (opcode >> 4) & 0xF
        self.addr = opcode & 0xFFF
        self.imm1 = opcode & 0xF
        self.imm2 = opcode & 0xFF
        self.imm3 = opcode & 0xFFF


class utils:            # nchip8/utils.hpp
    @staticmethod
    def divisibleBy(a, b):
        return not (a % b)

    @staticmethod
    def swapEndianess(value):
        return ((value & 0x00ff) << 8) | ((value & 0xff00) >> 8)

    @staticmethod
    def toHex(number, places):
        return format(number, "0%dx" % places)

    @staticmethod
    def toHexUpper(number, places):
        return utils.toHex(number, places).upper()

    @staticmethod
    def toHexPrefixed(number, places):
        return "0x" + utils.toHex(number, places)


def decodeOpcode(opcode):       # VM::decodeOpcode
    top = opcode & 0xf000
    if opcode == 0x00e0:
        return "CLEAR_SCREEN"
    if opcode == 0x00ee:
        return "RET"
    if (opcode & 0xfff0) == 0x00c0:
        return "SCROLL_DOWN"
    if opcode in (0x00fb, 0x00fc, 0x00fd, 0x00fe, 0x00ff):
        return {0x00fb: "SCROLL_RIGHT", 0x00fc: "SCROLL_LEFT", 0x00fd: "EXIT", 0x00fe: "LORES", 0x00ff: "HIRES"}[opcode]
    simple = {0x1000: "JUMP", 0x2000: "CALL", 0x3000: "SKIP_EQUAL", 0x4000: "SKIP_NOT_EQUAL", 0x6000: "LOAD_BYTE",
              0x7000: "ADD", 0xa000: "LOAD_I", 0xb000: "JUMP_OFFSET", 0xc000: "RANDOM", 0xd000: "DRAW_SPRITE"}
    if top in simple:
        return simple[top]
    if (opcode & 0xf00f) == 0x5000:
        return "SKIP_REGS_EQUAL"
    if (opcode & 0xf00f) == 0x9000:
        return "SKIP_REGS_NOT_EQUAL"
    regs = {0x8000: "LOAD_REG", 0x8001: "OR", 0x8002: "AND", 0x8003: "XOR", 0x8004: "ADD_REG", 0x8005: "SUB_REG",
            0x8006: "RSHIFT", 0x8007: "LOAD_AND_SUB_REG", 0x800e: "LSHIFT"}
    if (opcode & 0xf00f) in regs:
        return regs[opcode & 0xf00f]
    misc = {0xe09e: "SKIP_PRESSED", 0xe0a1: "SKIP_NOT_PRESSED", 0xf007: "LOAD_DT", 0xf00a: "READ_KEY",
            0xf015: "SET_DT", 0xf018: "SET_ST", 0xf01e: "ADD_I", 0xf029: "FONT_CHAR", 0xf033: "BCD",
            0xf055: "REG_DUMP", 0xf065: "REG_LOAD", 0xf030: "BIG_FONT_CHAR", 0xf075: "SAVE_FLAGS",
            0xf085: "LOAD_FLAGS"}
    if (opcode & 0xf0ff) in misc:
        return misc[opcode & 0xf0ff]
    raise InvalidOpcode("invalid opcode 0x%04x" % opcode)


def instrKindToString(kind):
    return kind


class VM:               # nchip8/vm.hpp: the interpreter, paused on a loaded ROM
    def __init__(self, rom):
        self.cfg = Config()
        self.quirks = Quirks()
        self.state = VMState()
        self.breakpoints = BreakpointMap()
        self.display = _Display()
        self.beeper = _Beeper()
        self.m_mode = VMMode.EMPTY
        self.m_prevMode = VMMode.EMPTY
        self.m_ext = Extension.NONE
        self.rom = rom

    def mode(self):
        return self.m_mode

    def prevMode(self):
        return self.m_prevMode

    def setMode(self, mode):
        self.m_prevMode, self.m_mode = self.m_mode, mode

    def ext(self):
        return self.m_ext

    def setExtension(self, ext):
        self.m_ext = ext

    def load(self):
        self.state.memory[PROG_OFFSET:PROG_OFFSET + len(self.rom)] = self.rom
        self.state.romSize = len(self.rom)

    def loadFile(self, path):
        self.load()

    def unload(self):
        self.state = VMState()
        self.m_mode = VMMode.EMPTY

    def reset(self):
        self.state.pc = PROG_OFFSET

    def step(self):
        self.state.pc = (self.state.pc + 2) & 0xfff

    def execInstr(self, opcode):
        pass

    def tryDecodeOpcode(self, opcode):
        try:
            return decodeOpcode(opcode)
        except InvalidOpcode:
            return None

    def disassemble(self, opcode):  # VM::disassemble
        kind = decodeOpcode(opcode)
        ops = OperandMap(opcode)
        xReg = "V" + utils.toHexUpper(ops.x, 1)
        yReg = "V" + utils.toHexUpper(ops.y, 1)
        addr, imm1, imm2, imm3 = (utils.toHexPrefixed(ops.addr, 4), utils.toHexPrefixed(ops.imm1, 2),
                                  utils.toHexPrefixed(ops.imm2, 2), utils.toHexPrefixed(ops.imm3, 4))
        return {
            "CLEAR_SCREEN": "clear_screen", "RET": "ret", "JUMP": "jump " + addr, "CALL": "call " + addr,
            "SKIP_EQUAL": "skip_equal %s, %s" % (xReg, imm2), "SKIP_NOT_EQUAL": "skip_not_equal %s, %s" % (xReg, imm2),
            "SKIP_REGS_EQUAL": "skip_equal %s, %s" % (xReg, yReg), "LOAD_BYTE": "load %s, %s" % (xReg, imm2),
            "ADD": "add %s, %s" % (xReg, imm2), "LOAD_REG": "load %s, %s" % (xReg, yReg),
            "OR": "or %s, %s" % (xReg, yReg), "AND": "and %s, %s" % (xReg, yReg), "XOR": "xor %s, %s" % (xReg, yReg),
            "ADD_REG": "add %s, %s" % (xReg, yReg), "SUB_REG": "sub %s, %s" % (xReg, yReg),
            "RSHIFT": "rshift " + xReg, "LOAD_AND_SUB_REG": "ldsub %s, %s" % (xReg, yReg), "LSHIFT": "lshift " + xReg,
            "SKIP_REGS_NOT_EQUAL": "skip_not_equal %s, %s" % (xReg, yReg), "LOAD_I": "load I, " + imm3,
            "JUMP_OFFSET": "jump %s + V0" % addr, "RANDOM": "random " + imm2,
            "DRAW_SPRITE": "draw_sprite %s, %s, %s" % (xReg, yReg, imm1), "SKIP_PRESSED": "skip_pressed " + xReg,
            "SKIP_NOT_PRESSED": "skip_not_pressed " + xReg, "LOAD_DT": "load_dt " + xReg,
            "READ_KEY": "wait_keypress " + xReg, "SET_DT": "load DT, " + xReg, "SET_ST": "load ST, " + xReg,
            "ADD_I": "add I, " + xReg, "FONT_CHAR": "load I, font[%s]" % xReg, "BCD": "bcd " + xReg,
            "REG_DUMP": "reg_dump " + xReg, "REG_LOAD": "reg_load " + xReg, "HIRES": "hires", "LORES": "lores ",
            "SCROLL_DOWN": "scroll_down " + imm1, "SCROLL_RIGHT": "scroll_right" + xReg,
            "SCROLL_LEFT": "scroll_left" + xReg, "BIG_FONT_CHAR": "load I, bigfont[%s]" % xReg,
            "SAVE_FLAGS": "save_flags V0-" + xReg, "LOAD_FLAGS": "load_flags V0-" + xReg, "EXIT": "exit",
        }[kind]


class _Display:
    def gridEnabled(self):
        return False

    def setOffColor(self, color):
        pass

    setOnColor = enableGrid = setScaleFactor = enableFade = setFadeSpeed = setOffColor


class _Beeper:
    frequency = 440
    level = 3.0

    def changeWaveform(self, waveform):
        pass


class _SdlWindow:
    def SetSize(self, size):
        pass


class _FileDialog:      # ImGuiFileDialog (aiekick): a file browser window, never open here
    def OpenDialog(self, key, title, filters, path, count, user_data, flags):
        pass

    def Display(self, key, flags, min_size):
        return False

    def IsOk(self):
        return False

    def GetFilePathName(self):
        return ""

    def Close(self):
        pass


class ImGuiFileDialog:
    _instance = _FileDialog()

    @staticmethod
    def Instance():
        return ImGuiFileDialog._instance


ImGuiFileDialogFlags_Modal = 1 << 1

# maze.ch8: draws a maze of diagonal strokes, then waits for a key and starts again
ROM = bytes([
    0x00, 0xE0, 0x60, 0x00, 0x61, 0x00, 0x6E, 0x01, 0xA2, 0x40, 0xC2, 0x01, 0x32, 0x00, 0xA2, 0x44,
    0xD0, 0x14, 0x70, 0x04, 0x30, 0x40, 0x12, 0x08, 0x60, 0x00, 0x71, 0x04, 0x31, 0x20, 0x12, 0x08,
    0x22, 0x2E, 0xF0, 0x0A, 0x7D, 0x01, 0x12, 0x00, 0x00, 0xEE, 0x12, 0x2A, 0x00, 0x00, 0xA2, 0x48,
    0xFD, 0x33, 0xF2, 0x65, 0x63, 0x38, 0x64, 0x00, 0xF0, 0x29, 0xD3, 0x45, 0x00, 0xEE, 0x12, 0x3E,
    0x80, 0x40, 0x20, 0x10, 0x10, 0x20, 0x40, 0x80, 0x00, 0x00, 0x00,
])


def _maze():            # what the maze ROM leaves on the 64 x 32 display: strokes of 4 x 4 pixels
    pixels = set()
    for by in range(0, 32, 4):
        for bx in range(0, 64, 4):
            h = ((bx // 4) * 73856093 ^ (by // 4) * 19349663 ^ 0x5bd1e995) & 0xffffffff
            slash = ((h ^ (h >> 13)) * 0x5bd1e995 & 0xffffffff) >> 15 & 1      # what RANDOM 0x01 drew
            for k in range(4):
                pixels.add((bx + (3 - k if slash else k), by + k))
    return pixels


FRAMEBUFFER = _maze()
REGS = [0x00, 0x14, 0x01, 0x00, 0x1e, 0x30, 0x00, 0x00, 0x10, 0x14, 0x00, 0x00, 0x06, 0x03, 0x01, 0x01]
WINDOW_NAMES = ["Registers", "Stack", "Breakpoints", "Keypad", "Instruction Executor", "Disassembler"]

# ---- original
# Translated line by line from C++: one ImGui call for each of the original's, in its order, with its names.
# ImGui 1.82 here: BeginDisabled/EndDisabled are pushed and popped style alpha (0.6, the DisabledAlpha of the
# original), SeparatorText is a text and a separator, BeginItemTooltip is IsItemHovered and BeginTooltip, and
# without ImGuiListClipper every disassembled row is drawn.


# -- include/nchip8/imgui.hpp
def imVec4ToRGBA(color):
    # ImGui for some reason uses BGR for colors, so to convert our RGBA colors, we must reverse their byte order
    # (the same applies to rgbaToImVec4()).
    abgr = imgui.color_convert_float4_to_u32(*color)

    r = abgr & 0x000000ff
    g = (abgr & 0x0000ff00) >> 8
    b = (abgr & 0x00ff0000) >> 16
    a = (abgr & 0xff000000) >> 24

    return (r, g, b, a)


def rgbaToImVec4(color):
    abgr = 0

    abgr |= color[0]
    abgr |= color[1] << 8
    abgr |= color[2] << 16
    abgr |= color[3] << 24

    return tuple(imgui.color_convert_u32_to_float4(abgr))


# -- src/ui/window.cpp
class Window:
    def __init__(self, title, flags):
        self.m_title = title
        self.m_flags = flags
        self.show = False

    def render(self):
        if not self.show:
            return

        expanded, self.show = imgui.begin(self.m_title, True, self.m_flags)
        if not expanded:
            imgui.end()

            return

        self.body()

        imgui.end()


# -- src/ui/breakpoints.cpp
class Breakpoints(Window):
    addName = ""            # static std::string name; static uint16_t offset; of popupAddBreakpoint()
    addOffset = 0
    editName = ""           # the same of popupEditBreakpoint()
    editOffset = 0

    def __init__(self, bps):
        super().__init__("Breakpoints", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_bps = bps
        self.m_editableBp = Breakpoint("", 0)

        # See https://github.com/ocornut/imgui/issues/331
        self.m_openEditBPPopup = False

    def body(self):
        if imgui.button("Add..."):
            imgui.open_popup("Add breakpoint")

        if self.m_openEditBPPopup:
            imgui.open_popup("Edit breakpoint")

            self.m_openEditBPPopup = False

        self.popupAddBreakpoint()
        self.popupEditBreakpoint()

        imgui.same_line()
        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.m_bps.has(PROG_OFFSET) else 1.0)     # BeginDisabled

        if imgui.button("Break on start (" + utils.toHexPrefixed(PROG_OFFSET, 4) + ")"):
            self.m_bps.add(Breakpoint("start", PROG_OFFSET))

        imgui.pop_style_var()                                                                   # EndDisabled

        imgui.same_line()
        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.m_bps.empty() else 1.0)

        if imgui.button("Remove all"):
            self.m_bps.clear()

        imgui.pop_style_var()

        if not imgui.begin_table("Breakpoints", 3, imgui.TABLE_BORDERS):
            imgui.end_table()
            imgui.end()

            return

        imgui.table_setup_column("Name")
        imgui.table_setup_column("Action")
        imgui.table_setup_column("Position")
        imgui.table_headers_row()

        nameCellWidth = imgui.calc_text_size("A LONG BREAKPOINT NAME").x
        posCellWidth = imgui.calc_text_size("0x0000").x

        # We can remove m_bps.directly in the loop, but it makes the code a bit messy...
        bpsPendingDelete = []

        # This counter is needed for generating unique IDs for buttons.
        # See: https://github.com/ocornut/imgui/issues/74
        #  or: https://github.com/ocornut/imgui/blob/master/docs/FAQ.md#q-about-the-id-stack-system
        actionBtnsID = 0

        for it in self.m_bps:
            bp = it[1]

            imgui.table_next_row()

            if imgui.table_set_column_index(0):
                imgui.push_item_width(nameCellWidth)
                imgui.text_unformatted(bp.name)
                imgui.pop_item_width()

            if imgui.table_set_column_index(1):
                imgui.push_id(str(actionBtnsID))

                if imgui.small_button("Remove"): bpsPendingDelete.append(bp.offset)

                imgui.same_line()

                if imgui.small_button("Edit"):
                    self.m_openEditBPPopup = True

                    self.m_editableBp = Breakpoint(bp.name, bp.offset)

                imgui.pop_id()

                actionBtnsID += 1

            if imgui.table_set_column_index(2):
                imgui.push_item_width(posCellWidth)
                imgui.text("0x%04x" % bp.offset)
                imgui.pop_item_width()

        while bpsPendingDelete:
            self.m_bps.remove(bpsPendingDelete.pop())

        imgui.end_table()

    def popupAddBreakpoint(self):
        if not imgui.begin_popup_modal("Add breakpoint", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
            return

        _, Breakpoints.addName = imgui.input_text("Name", Breakpoints.addName, 256)
        _, offset = imgui.input_scalar("Position", imgui.DATA_TYPE_U16, Breakpoints.addOffset.to_bytes(2, "little"),
                                       None, None, "%04x")
        Breakpoints.addOffset = int.from_bytes(offset, "little")
        name, offset = Breakpoints.addName, Breakpoints.addOffset

        imgui.dummy(0, 10)

        if self.m_bps.has(name):
            imgui.text_unformatted("A breakpoint with that name already exists!")
        elif self.m_bps.has(offset):
            imgui.text_unformatted("A breakpoint already exists on this offset!")

        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.containsOnlyWhitespaces(name) else 1.0)

        if imgui.button("Add", 60, 0) and not self.containsOnlyWhitespaces(name):
            self.m_bps.add(Breakpoint(name, offset))

            Breakpoints.addName = ""
            Breakpoints.addOffset = 0

            imgui.close_current_popup()

        imgui.pop_style_var()
        imgui.same_line()

        if imgui.button("Cancel", 60, 0):
            Breakpoints.addName = ""
            Breakpoints.addOffset = 0

            imgui.close_current_popup()

        imgui.end_popup()

    def popupEditBreakpoint(self):
        if not imgui.begin_popup_modal("Edit breakpoint", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
            return

        if not Breakpoints.editName:
            Breakpoints.editName = self.m_editableBp.name

        if Breakpoints.editOffset == 0:
            Breakpoints.editOffset = self.m_editableBp.offset

        _, Breakpoints.editName = imgui.input_text("Name", Breakpoints.editName, 256)
        _, offset = imgui.input_scalar("Position", imgui.DATA_TYPE_U16,
                                       Breakpoints.editOffset.to_bytes(2, "little"), None, None, "%04x")
        Breakpoints.editOffset = int.from_bytes(offset, "little")
        name, offset = Breakpoints.editName, Breakpoints.editOffset

        imgui.dummy(0, 10)

        if name != self.m_editableBp.name and self.m_bps.has(name):
            imgui.text_unformatted("A breakpoint with that name already exists!")
        elif offset != self.m_editableBp.offset and self.m_bps.has(offset):
            imgui.text_unformatted("A breakpoint already exists on this offset!")

        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.containsOnlyWhitespaces(name) else 1.0)

        if imgui.button("Save", 60, 0):
            self.m_bps.remove(self.m_editableBp.offset)
            self.m_bps.add(Breakpoint(name, offset))

            Breakpoints.editName = ""
            Breakpoints.editOffset = 0

            imgui.close_current_popup()

        imgui.pop_style_var()
        imgui.same_line()

        if imgui.button("Cancel", 60, 0):
            Breakpoints.editName = ""
            Breakpoints.editOffset = 0

            imgui.close_current_popup()

        imgui.end_popup()

    def containsOnlyWhitespaces(self, str_):
        return all(c.isspace() for c in str_)


# -- src/ui/disassembler.cpp
class Disassembler(Window):
    def __init__(self, vm):
        super().__init__("Disassembler", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_vm = vm

    def body(self):
        vmState = self.m_vm.state

        imgui.text_unformatted("* The yellow row means that the PC counter is pointing to the same address.")
        imgui.text("PC: 0x%04x" % vmState.pc)
        imgui.text("ROM size: %d bytes" % self.m_vm.state.romSize)

        if self.m_vm.state.romSize > 0:
            imgui.text("   lowest address: 0x%04x" % PROG_OFFSET)
            imgui.text("   highest: 0x%04x" % ((PROG_OFFSET + self.m_vm.state.romSize - 2) & 0xffff))

        if not imgui.begin_table("Memory Content", 3, imgui.TABLE_BORDERS_OUTER):
            imgui.end_table()
            imgui.end()

            return

        imgui.table_setup_column("Offset")
        imgui.table_setup_column("Data")
        imgui.table_setup_column("Disassembled")
        imgui.table_headers_row()

        # ImGuiListClipper is useful for improving performance: if we drew the table without it, even the rows that are
        # not visible (i.e. outside the window viewport or screen) would still be drawn. And since in our case we can
        # draw a table of several thousand rows, this may not be a good thing for us.
        for rowN in range(0, vmState.romSize // 2):
            memIdx = PROG_OFFSET + 2 * rowN

            imgui.table_next_row()

            imgui.table_set_column_index(0)
            imgui.text("0x%.4x" % memIdx)

            imgui.table_set_column_index(1)

            opcode = vmState.memory[memIdx] | (vmState.memory[memIdx + 1] << 8)   # a uint16_t read, little endian
            opcode = utils.swapEndianess(opcode)

            imgui.text("0x%.4x" % opcode)

            if memIdx == vmState.pc:
                color = imgui.get_color_u32_rgba(1.0, 1.0, 0.0, 0.4)
                imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0, color)

            imgui.table_set_column_index(2)

            try:
                imgui.text_unformatted(self.m_vm.disassemble(opcode))
            except InvalidOpcode:
                imgui.text_unformatted("<unknown>")

        imgui.end_table()


# -- src/ui/instr_executor.cpp
class InstrExecutor(Window):
    opcode = 0              # static std::uint16_t opcode

    def __init__(self, vm):
        super().__init__("Instruction Executor", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_vm = vm

    def body(self):
        _, opcode = imgui.input_scalar("Opcode", imgui.DATA_TYPE_U16, InstrExecutor.opcode.to_bytes(2, "little"),
                                       None, None, "%04x")
        InstrExecutor.opcode = int.from_bytes(opcode, "little")

        instrKind = self.m_vm.tryDecodeOpcode(InstrExecutor.opcode)
        imgui.text("Instruction: %s" % (instrKindToString(instrKind) if instrKind is not None else "UNKNOWN"))

        ops = OperandMap(InstrExecutor.opcode)
        imgui.text("Operands")                                                  # SeparatorText("Operands")
        imgui.separator()

        if imgui.begin_table("Operands", 2):
            imgui.table_setup_column("First")
            imgui.table_setup_column("Second")

            imgui.table_next_row()

            if imgui.table_set_column_index(0): imgui.text("X:       0x%02x" % ops.x)
            if imgui.table_set_column_index(0): imgui.text("Y:       0x%02x" % ops.y)
            if imgui.table_set_column_index(0): imgui.text("Address: 0x%03x" % ops.addr)
            if imgui.table_set_column_index(1): imgui.text("4-bit:   0x%01x" % ops.imm1)
            if imgui.table_set_column_index(1): imgui.text("8-bit:   0x%02x" % ops.imm2)
            if imgui.table_set_column_index(1): imgui.text("12-bit:  0x%03x" % ops.imm3)

        imgui.end_table()

        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if instrKind is None else 1.0)

        if imgui.button("Execute"):
            self.m_vm.execInstr(InstrExecutor.opcode)

        imgui.pop_style_var()
        imgui.same_line()

        if imgui.button("Close"):
            self.show = False

            InstrExecutor.opcode = 0
            instrKind = None


# -- src/ui/keypad.cpp
class Keypad(Window):
    states = [False] * KEY_COUNT    # static std::bitset<KEY_COUNT> states

    def __init__(self, vm):
        super().__init__("Keypad", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_vm = vm

    def body(self):
        layout = self.m_vm.cfg.input.layout

        for i in range(KEY_COUNT):
            key = layout[i]
            keyIdx = key[1]
            pressed = Keypad.states[keyIdx]

            if pressed:
                imgui.push_style_color(imgui.COLOR_BUTTON, 0, 0, 0, 0)

            if imgui.button(SDL_GetScancodeName(key[0])):
                Keypad.states[keyIdx] = not Keypad.states[keyIdx]
                self.m_vm.state.inputTable[keyIdx] = Keypad.states[keyIdx]

            if pressed:
                imgui.pop_style_color()

            # Until it's the fourth button, align the buttons on the same line
            if not utils.divisibleBy(i + 1, 4):
                imgui.same_line()


# -- src/ui/registers.cpp
class Registers(Window):
    def __init__(self, vm):
        super().__init__("Registers", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_vm = vm

    def body(self):
        state = self.m_vm.state
        pc = self.m_vm.state.pc
        regI = self.m_vm.state.i
        dt = self.m_vm.state.dt
        st = self.m_vm.state.st
        regs = list(self.m_vm.state.regs)

        imgui.push_item_width(imgui.get_font_size() * 5)

        flags = imgui.INPUT_TEXT_ENTER_RETURNS_TRUE

        changed, pc = imgui.input_scalar("PC", imgui.DATA_TYPE_U16, pc.to_bytes(2, "little"), None, None, "%04x", flags)
        if changed:
            state.pc = int.from_bytes(pc, "little")

        changed, regI = imgui.input_scalar("I", imgui.DATA_TYPE_U16, regI.to_bytes(2, "little"), None, None, "%04x",
                                           flags)
        if changed:
            state.i = int.from_bytes(regI, "little")

        changed, dt = imgui.input_scalar("DT", imgui.DATA_TYPE_U8, dt.to_bytes(1, "little"), None, None, "%02x", flags)
        if changed:
            state.dt = int.from_bytes(dt, "little")

        changed, st = imgui.input_scalar("ST", imgui.DATA_TYPE_U8, st.to_bytes(1, "little"), None, None, "%02x", flags)
        if changed:
            state.st = int.from_bytes(st, "little")

        for i in range(len(state.regs)):
            changed, reg = imgui.input_scalar("V" + utils.toHexUpper(i, 1), imgui.DATA_TYPE_U8,
                                              regs[i].to_bytes(1, "little"), None, None, "%02x", flags)
            if changed:
                state.regs[i] = int.from_bytes(reg, "little")

        imgui.pop_item_width()


# -- src/ui/settings.cpp
class Settings(Window):
    windowSizeIdx = None    # static int windowSizeIdx = m_newCfg.graphics.scaleFactor - 1

    def __init__(self, window, vm, ui):
        super().__init__("Settings", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_window = window
        self.m_vm = vm
        self.m_ui = ui
        self.m_newCfg = vm.cfg.copy()
        self.m_quirks = vm.quirks.copy()
        self.m_offColor = rgbaToImVec4(vm.cfg.graphics.offColor)
        self.m_onColor = rgbaToImVec4(vm.cfg.graphics.onColor)
        self.m_enableGrid = vm.display.gridEnabled()

    def body(self):
        cfg = self.m_vm.cfg
        display = self.m_vm.display
        beeper = self.m_vm.beeper

        # synchronize if flags were changed by executing the FX75 opcode
        if self.m_newCfg.cpu.rplFlags != cfg.cpu.rplFlags:
            self.m_newCfg.cpu.rplFlags = cfg.cpu.rplFlags

        if imgui.begin_tab_bar("Settings Tab bar"):
            if imgui.begin_tab_item("CPU")[0]:      self.sectionCPU();      imgui.end_tab_item()
            if imgui.begin_tab_item("Quirks")[0]:   self.sectionQuirks();   imgui.end_tab_item()
            if imgui.begin_tab_item("Graphics")[0]: self.sectionGraphics(); imgui.end_tab_item()
            if imgui.begin_tab_item("Sound")[0]:    self.sectionSound();    imgui.end_tab_item()
            if imgui.begin_tab_item("Input")[0]:    self.sectionInput();    imgui.end_tab_item()
            if imgui.begin_tab_item("UI")[0]:       self.sectionUI();       imgui.end_tab_item()

        imgui.end_tab_bar()

        def updateSettings():
            nonlocal cfg
            self.m_newCfg.graphics.offColor = imVec4ToRGBA(self.m_offColor)
            self.m_newCfg.graphics.onColor = imVec4ToRGBA(self.m_onColor)

            if cfg.graphics.windowSize != self.m_newCfg.graphics.windowSize:
                self.m_window.SetSize(self.m_newCfg.graphics.windowSize)

            if cfg.sound.waveform != self.m_newCfg.sound.waveform:
                beeper.changeWaveform(self.m_newCfg.sound.waveform)

            if cfg.ui.style != self.m_newCfg.ui.style:
                self.m_ui.setStyle(self.m_newCfg.ui.style)

            cfg = self.m_vm.cfg = self.m_newCfg.copy()
            cfg.writeFile()

            self.m_vm.quirks = self.m_quirks.copy()

            display.setOffColor(cfg.graphics.offColor)
            display.setOnColor(cfg.graphics.onColor)
            display.enableGrid(self.m_enableGrid)
            display.setScaleFactor(cfg.graphics.scaleFactor)
            display.wrapPixelsX = self.m_quirks.wrapPixelsX
            display.wrapPixelsY = self.m_quirks.wrapPixelsY
            display.enableFade(cfg.graphics.enableFade)
            display.setFadeSpeed(cfg.cpu.cyclesPerSec)

            beeper.frequency = int(cfg.sound.frequency)
            beeper.level = cfg.sound.level

        imgui.dummy(0, 5)

        if imgui.button("OK"):
            updateSettings()

            self.show = False

        imgui.same_line()

        if imgui.button("Cancel"):
            self.show = False

        imgui.same_line()

        if imgui.button("Apply"):
            updateSettings()

    def sectionCPU(self):
        imgui.push_item_width(imgui.get_font_size() * 7)
        _, value = imgui.input_scalar("Cycles/sec", imgui.DATA_TYPE_U32,
                                      self.m_newCfg.cpu.cyclesPerSec.to_bytes(4, "little"), None, None, "%d")
        self.m_newCfg.cpu.cyclesPerSec = int.from_bytes(value, "little")

        self.m_newCfg.cpu.cyclesPerSec = min(max(self.m_newCfg.cpu.cyclesPerSec, 50), 1000)

        _, self.m_newCfg.cpu.uncapCyclesPerSec = imgui.checkbox("Uncap cycles/sec", self.m_newCfg.cpu.uncapCyclesPerSec)
        _, value = imgui.input_scalar("PRNG seed", imgui.DATA_TYPE_U32, self.m_newCfg.cpu.rngSeed.to_bytes(4, "little"),
                                      None, None, "%d")
        self.m_newCfg.cpu.rngSeed = int.from_bytes(value, "little")
        imgui.pop_item_width()

        imgui.same_line()

        if imgui.small_button("Auto seed"):
            self.m_newCfg.cpu.rngSeed = time(None)

        self.markerNotSaved()

        changed, value = imgui.input_scalar("RPL flags", imgui.DATA_TYPE_U64,
                                            self.m_newCfg.cpu.rplFlags.to_bytes(8, "little"), None, None, "%lx",
                                            imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
        self.m_newCfg.cpu.rplFlags = int.from_bytes(value, "little")
        if changed:
            self.m_vm.cfg.cpu.rplFlags = self.m_newCfg.cpu.rplFlags

        self.marker("SCHIP/XO-CHIP only")

        _, self.m_newCfg.cpu.debugMode = imgui.checkbox("Debug mode", self.m_newCfg.cpu.debugMode)
        self.markerNotSaved()

    def sectionQuirks(self):
        q = self.m_quirks
        _, q.jumpOffsetUseV0 = imgui.checkbox("Bnnn: use only V0 as the offset", q.jumpOffsetUseV0)
        self.markerNotSaved()
        _, q.wrapPixelsX = imgui.checkbox("Dxyn: horizontal wrapping", q.wrapPixelsX)
        self.markerNotSaved()
        _, q.wrapPixelsY = imgui.checkbox("Dxyn: vertical wrapping", q.wrapPixelsY)
        self.markerNotSaved()
        _, q.shiftSetVxToVy = imgui.checkbox("8xy6 and 8xyE: set VX to VY", q.shiftSetVxToVy)
        self.markerNotSaved()
        _, q.bitwiseResetVF = imgui.checkbox("8xy1, 8xy2 and 8xy3: reset VF", q.bitwiseResetVF)
        self.markerNotSaved()
        _, q.loadSaveIncrementI = imgui.checkbox("Fx55 and Fx65: increment I", q.loadSaveIncrementI)
        self.markerNotSaved()

        imgui.text("SCHIP")                                                     # SeparatorText("SCHIP")
        imgui.separator()
        _, q.draw8x16SpriteInLores = imgui.checkbox("Dxy0: draw 8x16 sprite in lo-res mode", q.draw8x16SpriteInLores)
        self.markerNotSaved()

    def sectionGraphics(self):
        windowSizes = [
            (640, 320), (1280, 640), (1920, 960)
        ]

        windowSizeTitles = [
            "640x320", "1280x640", "1920x960"
        ]

        if Settings.windowSizeIdx is None:
            Settings.windowSizeIdx = self.m_newCfg.graphics.scaleFactor - 1

        changed, Settings.windowSizeIdx = imgui.combo("Window size", Settings.windowSizeIdx, windowSizeTitles)
        if changed:
            self.m_newCfg.graphics.scaleFactor = Settings.windowSizeIdx + 1
            self.m_newCfg.graphics.windowSize = windowSizes[Settings.windowSizeIdx]

        imgui.push_item_width(imgui.get_font_size() * 10)

        _, rgb = imgui.color_edit3("OFF pixel color", *self.m_offColor[:3])
        self.m_offColor = (*rgb, self.m_offColor[3])
        _, rgb = imgui.color_edit3("ON pixel color", *self.m_onColor[:3])
        self.m_onColor = (*rgb, self.m_onColor[3])

        imgui.pop_item_width()

        _, self.m_enableGrid = imgui.checkbox("Draw grid", self.m_enableGrid)
        self.markerNotSaved()

        _, self.m_newCfg.graphics.enableFade = imgui.checkbox("LCD effect (pixels fade away)",
                                                              self.m_newCfg.graphics.enableFade)

    def sectionInput(self):
        def drawKeypad(layout):
            for i in range(KEY_COUNT):
                key = layout[i]

                imgui.push_style_color(imgui.COLOR_BUTTON, 0, 0, 0, 0)
                imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0, 0, 0, 0)
                imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0, 0, 0, 0)

                imgui.button(SDL_GetScancodeName(key[0]))

                imgui.pop_style_color(3)

                if not utils.divisibleBy(i + 1, 4):
                    imgui.same_line()

        layouts = [
            "Original",
            "Modern"
        ]

        imgui.push_item_width(imgui.get_font_size() * 8)

        changed, self.m_newCfg.input.layoutIdx = imgui.combo("Layout", self.m_newCfg.input.layoutIdx, layouts)
        if changed:
            self.m_newCfg.input.layout = ORIGINAL_LAYOUT if self.m_newCfg.input.layoutIdx == 0 else MODERN_LAYOUT

        imgui.pop_item_width()

        drawKeypad(self.m_newCfg.input.layout)

    def sectionSound(self):
        imgui.push_item_width(imgui.get_font_size() * 8)
        _, value = imgui.input_scalar("Sound frequency (Hz)", imgui.DATA_TYPE_U32,
                                      self.m_newCfg.sound.frequency.to_bytes(4, "little"))
        self.m_newCfg.sound.frequency = int.from_bytes(value, "little")
        _, self.m_newCfg.sound.level = imgui.input_double("Volume (dB)", self.m_newCfg.sound.level, 0.5, 1.0, "%.2f")
        imgui.pop_item_width()

        waveformTitles = [
            "Sine",
            "Square",
            "Saw"
        ]

        _, waveform = imgui.combo("Waveform", int(self.m_newCfg.sound.waveform), waveformTitles)
        self.m_newCfg.sound.waveform = Waveform(waveform)
        _, self.m_newCfg.sound.enable = imgui.checkbox("Enable sound", self.m_newCfg.sound.enable)

    def sectionUI(self):
        imgui.push_item_width(imgui.get_font_size() * 7)
        _, style = imgui.combo("Color Scheme##Style Selector", int(self.m_newCfg.ui.style), ["Dark", "Light", "Purplish"])
        self.m_newCfg.ui.style = UIStyle(style)
        imgui.pop_item_width()

    def markerNotSaved(self):
        self.marker("This setting is not saved to the config file")

    def marker(self, text):
        imgui.same_line()
        imgui.text_disabled("(*)")

        if imgui.is_item_hovered():                                             # BeginItemTooltip()
            imgui.begin_tooltip()
            imgui.push_text_wrap_pos(imgui.get_font_size() * 35.0)
            imgui.text_unformatted(text)
            imgui.pop_text_wrap_pos()
            imgui.end_tooltip()


# -- src/ui/stack.cpp
class Stack(Window):
    def __init__(self, vm):
        super().__init__("Stack", imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        self.m_vm = vm

    def body(self):
        stack = self.m_vm.state.stack

        if imgui.begin_table("Stack", 2, imgui.TABLE_BORDERS):
            imgui.table_setup_column("No.")
            imgui.table_setup_column("Data")
            imgui.table_headers_row()

            for i in range(stack.size()):
                imgui.table_next_row()

                imgui.table_set_column_index(0)
                imgui.text("%d" % (i + 1))

                imgui.table_set_column_index(1)
                imgui.text("0x%.4x" % stack.c[i])

            imgui.end_table()


# -- src/ui/ui.cpp
class UI:
    extension = Extension.NONE      # static Extension ext of mainMenu()

    def __init__(self, window, renderer, vm):
        self.m_vm = vm
        self.m_currentError = ""
        self.m_quitRequested = False

        # Windows
        self.m_showMainMenu = False
        self.m_showAbout = False

        # Popups
        self.m_openErrorPopup = False
        self.m_showPauseScreen = False

        self.m_breakpoints = Breakpoints(vm.breakpoints)
        self.m_disassembler = Disassembler(vm)
        self.m_instrExecutor = InstrExecutor(vm)
        self.m_keypad = Keypad(vm)
        self.m_registers = Registers(vm)
        self.m_settings = Settings(window, vm, self)
        self.m_stack = Stack(vm)

        self.m_io = imgui.get_io()
        # m_io->ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard: needs the SDL backend's key map, not here

        # Don't save positions and sizes of windows in INI file
        self.m_io.ini_file_name = None

        self.setStyle(vm.cfg.ui.style)
        style = imgui.get_style()

        # Give an old-fashioned feel to the UI
        style.window_border_size = 1
        style.popup_border_size = 1
        style.frame_border_size = 1

    def update(self):
        self.input()
        self.menu()
        self.windows()

        if self.m_showPauseScreen:
            self.pauseScreen()

        self.popups()

    def showError(self, err):
        self.m_currentError = err
        self.m_openErrorPopup = True

    def setStyle(self, style):
        if style == UIStyle.DARK:       imgui.style_colors_dark()
        elif style == UIStyle.LIGHT:    imgui.style_colors_light()
        elif style == UIStyle.PURPLISH: imgui.style_colors_classic()

    def wantCaptureKeyboard(self):
        return self.m_io.want_capture_keyboard

    def quitRequested(self):
        return self.m_quitRequested

    def input(self):
        if imgui.is_popup_open("Error"):
            return

        if self.m_vm.mode() == VMMode.RUN and self.m_io.key_ctrl and imgui.is_key_pressed(ImGuiKey_P):
            self.m_vm.setMode(VMMode.PAUSED)

            self.m_showPauseScreen = True

        if not self.m_showMainMenu:
            if self.m_io.key_ctrl and imgui.is_key_pressed(ImGuiKey_R):
                self.m_vm.reset()

            if self.m_io.key_ctrl and imgui.is_key_pressed(ImGuiKey_Q):
                self.m_quitRequested = True

            if self.m_io.key_ctrl and imgui.is_key_pressed(ImGuiKey_S):
                try:
                    self.m_vm.step()
                except VMError as err:
                    self.showError(str(err))

            if self.m_io.key_ctrl and self.m_io.key_shift and imgui.is_key_pressed(ImGuiKey_C):
                self.m_vm.setMode(VMMode.RUN)

        if self.m_showPauseScreen and imgui.is_key_pressed(ImGuiKey_Escape):
            self.m_vm.setMode(self.m_vm.prevMode())

            self.m_showPauseScreen = False

        if imgui.is_mouse_clicked(1) and not imgui.is_window_hovered(imgui.HOVERED_ANY_WINDOW) and \
                not imgui.is_popup_open("Error"):
            imgui.open_popup("Menu")

    def pauseScreen(self):
        PADDING = 10.0

        viewport = imgui.get_main_viewport()
        workPos = viewport.work_pos
        workSize = viewport.work_size
        pos = (workPos.x + PADDING, workPos.y + workSize.y - PADDING)
        pivot = (0.0, 1.0)

        imgui.set_next_window_position(pos[0], pos[1], imgui.ALWAYS, pivot[0], pivot[1])
        imgui.set_next_window_bg_alpha(0.9)

        flags = imgui.WINDOW_NO_DECORATION | imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_NAV | \
            imgui.WINDOW_NO_FOCUS_ON_APPEARING | imgui.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS | imgui.WINDOW_NO_MOVE

        if not imgui.begin("Pause screen", False, flags)[0]:
            imgui.end()

            return

        imgui.text_disabled("Game has been stopped. Press ESC to resume.")

        imgui.end()

    def popups(self):
        if self.m_openErrorPopup:
            imgui.open_popup("Error")

            self.m_openErrorPopup = False

        if not imgui.begin_popup_modal("Error", None, imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
            return

        imgui.text_unformatted(self.m_currentError)
        imgui.dummy(0, 10)

        if not self.m_vm.cfg.cpu.debugMode:
            if imgui.button("Exit", 60, 0):
                imgui.close_current_popup()

                self.m_quitRequested = True

            imgui.same_line()

            if imgui.button("Enter debug mode", 140, 0):
                imgui.close_current_popup()

                self.m_vm.setMode(VMMode.STEP)
                self.m_vm.cfg.cpu.debugMode = True
        else:
            if imgui.button("Continue", 70, 0):
                self.m_vm.setMode(VMMode.RUN)

                imgui.close_current_popup()

            imgui.same_line()

            if imgui.button("Break", 70, 0):
                self.m_vm.setMode(VMMode.STEP)

                imgui.close_current_popup()

        imgui.end_popup()

    def menu(self):
        def menuLabel(text):
            imgui.set_cursor_pos_x((imgui.get_window_size().x - imgui.calc_text_size(text).x) * 0.5)

            imgui.menu_item(text, None, False, False)

        imgui.set_next_window_size(235, 0)
        if not imgui.begin_popup_context_window("Menu"):
            return

        # See https://github.com/ocornut/imgui/issues/331
        openPauseScreen = False

        menuLabel("CONTROL")

        imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.m_vm.mode() == VMMode.EMPTY else 1.0)

        if imgui.menu_item("Pause", "Ctrl-P")[0]: openPauseScreen = True
        if imgui.menu_item("Restart", "Ctrl-R")[0]: self.m_vm.reset()

        if imgui.menu_item("Unload ROM")[0]:
            self.m_vm.unload()
            self.m_showPauseScreen = False

        imgui.pop_style_var()

        if imgui.menu_item("Settings")[0]:       self.m_settings.show = True
        if imgui.menu_item("About nCHIP-8")[0]:  self.m_showAbout = True
        if imgui.menu_item("Quit", "Ctrl-Q")[0]: self.m_quitRequested = True

        if self.m_vm.cfg.cpu.debugMode:
            imgui.separator()

            menuLabel("DEBUG")

            imgui.push_style_var(imgui.STYLE_ALPHA, 0.6 if self.m_vm.mode() != VMMode.STEP else 1.0)

            if imgui.menu_item("Step", "Ctrl-S")[0]:           self.m_vm.step()
            if imgui.menu_item("Continue", "Ctrl-Shift-C")[0]: self.m_vm.setMode(VMMode.RUN)

            imgui.pop_style_var()

            if imgui.menu_item("Keypad")[0]:          self.m_keypad.show = True
            if imgui.menu_item("Disassembler")[0]:    self.m_disassembler.show = True
            if imgui.menu_item("Stack")[0]:           self.m_stack.show = True
            if imgui.menu_item("Registers")[0]:       self.m_registers.show = True
            if imgui.menu_item("Breakpoints")[0]:     self.m_breakpoints.show = True
            if imgui.menu_item("Execute Instr.")[0]:  self.m_instrExecutor.show = True

        imgui.end_popup()

        if openPauseScreen:
            self.m_vm.setMode(VMMode.PAUSED)

            imgui.open_popup("Pause screen")

    def windows(self):
        if self.m_vm.mode() == VMMode.EMPTY and not self.m_showMainMenu:
            self.m_showMainMenu = True

        if self.m_showMainMenu: self.mainMenu()
        if self.m_showAbout:    self.about()

        self.m_settings.render()

        if self.m_vm.cfg.cpu.debugMode:
            self.m_breakpoints.render()
            self.m_disassembler.render()

            try:
                self.m_instrExecutor.render()
            except VMError as err:
                self.showError(str(err))

            self.m_keypad.render()
            self.m_registers.render()
            self.m_stack.render()

    def mainMenu(self):
        imgui.set_next_window_position(self.m_io.display_size.x * 0.5, self.m_io.display_size.y * 0.5, imgui.ALWAYS,
                                       0.5, 0.5)

        flags = imgui.WINDOW_ALWAYS_AUTO_RESIZE | imgui.WINDOW_NO_DECORATION
        if not imgui.begin("Main menu", False, flags)[0]:
            imgui.end()

            return

        btnSize = (120, 0)
        spacing = (0, 10)

        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, spacing)

        if imgui.button("Load ROM", *btnSize):
            ImGuiFileDialog.Instance().OpenDialog("ChooseFileDlgKey", "Choose ROM", ".ch8", ".", 1, None,
                                                  ImGuiFileDialogFlags_Modal)

        imgui.push_item_width(btnSize[0])
        _, ext = imgui.combo("##Extension", int(UI.extension), ["CHIP-8", "SCHIP 1.1"])
        UI.extension = Extension(ext)
        imgui.pop_item_width()

        if imgui.button("Settings", *btnSize):      self.m_settings.show = True
        if imgui.button("About nCHIP-8", *btnSize): self.m_showAbout = True
        if imgui.button("Quit", *btnSize):          self.m_quitRequested = True

        imgui.pop_style_var()

        fileDialog = ImGuiFileDialog.Instance()

        try:
            if fileDialog.Display("ChooseFileDlgKey", imgui.WINDOW_NO_COLLAPSE, (600, 300)):
                if fileDialog.IsOk():
                    rom = fileDialog.GetFilePathName()

                    if self.m_vm.ext() != UI.extension:
                        self.m_vm.setExtension(UI.extension)

                    self.m_vm.loadFile(rom)
                    self.m_vm.setMode(VMMode.RUN)

                    self.m_showMainMenu = False

                fileDialog.Close()
        except RuntimeError as err:
            # This exception can most likely occur due to an I/O error while reading
            # the file (does not exist, bad permissions or something else)

            fileDialog.Close()

            self.showError(str(err))

        imgui.end()

    def about(self):
        expanded, self.m_showAbout = imgui.begin("About nCHIP-8", True,
                                                 imgui.WINDOW_NO_COLLAPSE | imgui.WINDOW_ALWAYS_AUTO_RESIZE)
        if not expanded:
            imgui.end()

            return

        imgui.text_unformatted("nCHIP-8 is a customizable CHIP-8/SUPER-CHIP interpreter with debug capabilities.")

        imgui.dummy(0, 1)

        imgui.text_unformatted("Written in C++17 with the use of these libraries:")
        imgui.bullet_text("toml11")
        imgui.bullet_text("SDL2")
        imgui.bullet_text("SDL2pp (C++ wrapper over SDL2)")
        imgui.bullet_text("Dear ImGui")
        imgui.bullet_text("ImGuiFileDialog")

        imgui.dummy(0, 1)

        imgui.text("Version: v%s" % VERSION)
        imgui.text("Build date: %s %s" % (BUILD_DATE, BUILD_TIME))

        imgui.end()


# ---- bridge
vm = VM(ROM)
vm.cfg.cpu.debugMode = True
ui = None
_menu = False       # the right-click menu the bridge opened
_error = ""         # the error the bridge showed

PLACES = {          # where the user left the windows: the UI keeps no layout (no INI file)
    "Registers": (13, 12), "Stack": (13, 517), "Breakpoints": (131, 12), "Keypad": (131, 277),
    "Instruction Executor": (131, 415), "Disassembler": (703, 15), "Settings": (404, 150), "About nCHIP-8": (380, 380),
}
MENU_AT = (520, 180)


def _int(value, fallback, lo, hi):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = fallback
    return min(max(value, lo), hi)


def _list(value):
    return list(value) if isinstance(value, (list, tuple)) else []


def _display():         # what SDL draws under the UI: the 64 x 32 display, scaled to the window
    draw_list = imgui.get_window_draw_list()
    off = vm.cfg.graphics.offColor
    on = vm.cfg.graphics.onColor
    scale = min(SIZE[0] / 64, SIZE[1] / 32)
    draw_list.add_rect_filled(0, 0, 64 * scale, 32 * scale, imgui.get_color_u32_rgba(*(c / 255 for c in off)))
    if vm.state.romSize:
        col = imgui.get_color_u32_rgba(*(c / 255 for c in on))
        for x, y in FRAMEBUFFER:
            draw_list.add_rect_filled(x * scale, y * scale, (x + 1) * scale, (y + 1) * scale, col)


def draw():
    global ui, _menu, _error
    if ui is None:
        ui = UI(_SdlWindow(), None, vm)
        vm.load()
        vm.setMode(VMMode.STEP)
    if STATE["rom_loaded"] and not vm.state.romSize:
        vm.load()
        vm.setMode(VMMode.STEP)
        ui.m_showMainMenu = False
    elif not STATE["rom_loaded"] and vm.state.romSize:
        vm.unload()
    vm.cfg.cpu.debugMode = bool(STATE["debug_mode"])
    opened = [str(name) for name in _list(STATE["windows"])]
    for name, window in zip(WINDOW_NAMES, (ui.m_registers, ui.m_stack, ui.m_breakpoints, ui.m_keypad,
                                           ui.m_instrExecutor, ui.m_disassembler)):
        window.show = name in opened
    ui.m_showPauseScreen = bool(STATE["pause_screen"]) and vm.state.romSize > 0
    if vm.state.romSize:
        vm.m_mode = VMMode.PAUSED if ui.m_showPauseScreen else VMMode.STEP
    ui.m_settings.show = bool(STATE["show_settings"])
    ui.m_showAbout = bool(STATE["show_about"])
    if vm.state.romSize:
        vm.state.pc = _int(STATE["pc"], PROG_OFFSET, 0, 0xfff) & ~1
        vm.state.i, vm.state.dt, vm.state.st = 0x240, 0x00, 0x00
        vm.state.regs[:] = REGS
        vm.state.stack.c = [_int(a, 0, 0, 0xfff) for a in _list(STATE["stack"])][:16]
    vm.breakpoints.clear()
    for bp in _list(STATE["breakpoints"]):
        if isinstance(bp, (list, tuple)) and len(bp) == 2:
            vm.breakpoints.add(Breakpoint(str(bp[0]), _int(bp[1], 0, 0, 0xffff)))
    InstrExecutor.opcode = _int(STATE["opcode"], 0, 0, 0xffff)
    held = {_int(k, -1, -1, 15) for k in _list(STATE["keys_held"])}
    Keypad.states[:] = [k in held for k in range(KEY_COUNT)]
    vm.state.inputTable[:] = Keypad.states
    layout = 0 if STATE["layout"] == "Original" else 1
    vm.cfg.input.layoutIdx, vm.cfg.input.layout = layout, ORIGINAL_LAYOUT if layout == 0 else MODERN_LAYOUT

    _display()
    for name, (x, y) in PLACES.items():
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
    error = str(STATE["error"])
    if error != _error:
        if _error and imgui.begin_popup_modal("Error")[0]:
            imgui.close_current_popup()
            imgui.end_popup()
        if error:
            ui.showError(error)
        _error = error
    shown = _menu and imgui.is_popup_open("Menu")       # open for a whole frame already
    _menu = bool(STATE["menu_open"])
    if _menu:
        if not shown:
            imgui.open_popup("Menu")    # (again: in the first frame the new windows take the focus and close it)
        imgui.set_next_window_position(*MENU_AT)        # it opens at the pointer

    ui.update()                                         # the original

    if shown and not imgui.is_popup_open("Menu"):
        _menu = False                                   # a menu item was clicked
    if _error and not ui.m_openErrorPopup and not imgui.is_popup_open("Error"):
        _error = ""
    STATE["rom_loaded"] = vm.state.romSize > 0
    STATE["debug_mode"] = vm.cfg.cpu.debugMode
    STATE["windows"] = [name for name, window in zip(WINDOW_NAMES, (
        ui.m_registers, ui.m_stack, ui.m_breakpoints, ui.m_keypad, ui.m_instrExecutor, ui.m_disassembler))
        if window.show]
    STATE["pause_screen"] = ui.m_showPauseScreen
    STATE["menu_open"] = _menu
    STATE["show_settings"] = ui.m_settings.show
    STATE["show_about"] = ui.m_showAbout
    if vm.state.romSize:
        STATE["pc"] = vm.state.pc
        STATE["stack"] = list(vm.state.stack.c)
    STATE["breakpoints"] = [[bp.name, bp.offset] for _, bp in vm.breakpoints]
    STATE["opcode"] = InstrExecutor.opcode
    STATE["keys_held"] = [k for k in range(KEY_COUNT) if Keypad.states[k]]
    STATE["layout"] = "Original" if vm.cfg.input.layoutIdx == 0 else "Modern"
    STATE["error"] = _error
