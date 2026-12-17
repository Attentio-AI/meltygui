"""Tracy Profiler: its Messages window, the log of a captured trace with source, severity, text and thread filters.

Ported from https://github.com/wolfpld/tracy at 2388205, profiler/src/profiler/TracyView_Messages.cpp with the helpers
it calls from TracyImGui.hpp, TracyView.hpp, TracyView_Callstack.cpp and TracyWindowConstraints.cpp,
translated line by line from C++.
Copyright (c) 2017-2026, Bartosz Taudul. BSD-3-Clause licence: the text is in the LICENSE beside this file.
"""
import colorsys

import meltygui_imgui as imgui      # the original reaches it as ImGui::

TITLE = "Tracy Profiler"
SIZE = (1200, 600)
STATE = {
    "messages": 40,             # how many messages the trace holds: 0 shows "No messages were collected"
    "filter": "",               # the text filter
    "severities": ["Trace", "Debug", "Info", "Warning", "Error", "Fatal"],     # severity buttons switched on
    "show_tracy_source": True,  # the Tracy source button (messages the profiler itself logged)
    "threads_open": True,       # the Visible threads list
    "hidden_threads": ["Job worker 1"],     # threads unticked in that list
    "selected": 18,             # the selected message, by its place in the trace (-1 for none)
    "show_images": False,       # Show frame images
}

FONTS = {"normal": ("sans", 15, "symbols"), "big": ("sans", 22, "symbols")}    # g_fonts.normal, at FontBig too
FONT = {}

# ---- stand-ins
# What the window gets from the rest of the profiler: the Worker holding a captured trace (a game engine's
# start up, about forty messages on nine threads), the icon font's glyphs, number and time printing, thread colours.

FLT_MAX = 3.402823466e+38
FontBig = 22.0
DisabledAlpha = 0.60            # ImGuiStyle::DisabledAlpha (Dear ImGui 1.88+), at its default

# FontAwesome glyphs Tracy merges into its font; here the nearest symbols a plain font holds
ICON_FA_FISH_FINS = "◇"
ICON_FA_FILTER = "▼"
ICON_FA_USER = "●"
ICON_FA_MICROSCOPE = "◎"
ICON_FA_SHOE_PRINTS = "⋯"
ICON_FA_BUG = "◆"
ICON_FA_INFO = "\u25cb"
ICON_FA_TRIANGLE_EXCLAMATION = "▲"
ICON_FA_CIRCLE_XMARK = "⊗"
ICON_FA_SKULL_CROSSBONES = "⊠"
ICON_FA_DELETE_LEFT = "←"
ICON_FA_IMAGE = "▣"
ICON_FA_SHUFFLE = "⇄"
ICON_FA_SKULL = "⊠"
ICON_FA_ARROWS_SPIN = "↻"
ICON_FA_CLIPBOARD = "▤"
ICON_FA_ALIGN_JUSTIFY = "≡"
ICON_FA_LEFT_LONG = "←"
ICON_FA_ELLIPSIS = "…"


class Ref:                      # a C++ reference (bool&, int&) to a value the callee changes
    def __init__(self, value):
        self.value = value


class ImVec2:
    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y


class ImColor:
    @staticmethod
    def U32(col):               # ImGui::ColorConvertU32ToFloat4
        return ((col & 0xFF) / 255.0, ((col >> 8) & 0xFF) / 255.0, ((col >> 16) & 0xFF) / 255.0, ((col >> 24) & 0xFF) / 255.0)

    @staticmethod
    def HSV(h, s, v, a=1.0):
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return (r, g, b, a)


class ImGuiListClipper:         # submits every row: the trace holds a few dozen messages
    def Begin(self, items_count, items_height=-1.0):
        self.ItemsCount = items_count
        self.DisplayStart = 0
        self.DisplayEnd = 0
        self.StepNo = 0

    def Step(self):
        if self.StepNo == 0:
            self.StepNo = 1
            self.DisplayEnd = self.ItemsCount
            return True
        return False


class DecayValue:
    def __init__(self, value):
        self.value = value

    def Get(self):
        return self.value

    def Set(self, value):
        self.value = value

    def Decay(self, value):
        self.value = value


class MessageSourceType:
    User = 0
    Tracy = 1
    COUNT = 2


class MessageSeverity:
    Trace = 0
    Debug = 1
    Info = 2
    Warning = 3
    Error = 4
    Fatal = 5
    COUNT = 6


class ShortenName:
    Never = 0
    Always = 1
    OnlyNormalize = 2
    NoSpace = 3
    NoSpaceAndNormalize = 4


def ShortenZoneName(mode, name):            # drops the argument list and template arguments
    name = name.split("(")[0]
    out, depth = "", 0
    for ch in name:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        elif depth == 0:
            out += ch
    return out


def RealToString(val):          # 1234567 -> 1,234,567
    return "{:,}".format(int(val))


def TimeToStringExact(_ns):     # tracy::TimeToStringExact: 72.004 s -> 1:12 004,000,000ns
    ns = abs(_ns)
    out = "-" if _ns < 0 else ""
    num = ""
    if ns >= 1000 * 1000 * 1000 * 60:
        m = ns // (1000 * 1000 * 1000 * 60)
        s = ns // (1000 * 1000 * 1000) - m * 60
        num = "%d:%02d" % (m, s)
        ns %= 1000 * 1000 * 1000
    elif ns >= 1000 * 1000 * 1000:
        num = "%ds" % (ns // (1000 * 1000 * 1000))
        ns %= 1000 * 1000 * 1000
    if ns > 0:
        num += (" " if num else "") + "%03d,%03d,%03dns" % (ns // 1000000, ns // 1000 % 1000, ns % 1000)
    else:
        num += "000,000,000ns"
    return out + num


def GetHsvColor(hue, value):    # tracy::GetHsvColor
    h = (hue * 11400714819323198485) & 0xFF
    s = 108
    v = max(96, 170 - value * 8)
    reg = h // 43
    rem = (h - (reg * 43)) * 6
    p = (v * (255 - s)) >> 8
    q = (v * (255 - ((s * rem) >> 8))) >> 8
    t = (v * (255 - ((s * (255 - rem)) >> 8))) >> 8
    r, g, b = ((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v))[reg] if reg < 5 else (v, p, q)
    return 0xFF000000 | (r << 16) | (g << 8) | b


class s_config:
    achievements = False


def Achieve(name):
    pass


class ThreadData:
    def __init__(self, tid, name, isFiber=False):
        self.id = tid
        self.name = name
        self.isFiber = isFiber
        self.messages = []


class Int24:
    def __init__(self, v):
        self.v = v

    def Val(self):
        return self.v


class MessageData:
    def __init__(self, time, ref, thread, color, callstack, source, severity):
        self.time = time
        self.ref = ref
        self.thread = thread
        self.color = color
        self.callstack = Int24(callstack)
        self.source = source
        self.severity = severity


class CallstackFrame:
    def __init__(self, name, file):
        self.name = name
        self.file = file


class CallstackFrameData:
    def __init__(self, name, file, image):
        self.data = [CallstackFrame(name, file)]
        self.size = 1
        self.imageName = image


class CrashEvent:
    def __init__(self, thread):
        self.thread = thread


THREADS = [
    ThreadData(31204, "Main thread"), ThreadData(31211, "Render thread"), ThreadData(31215, "Audio mixer"),
    ThreadData(31220, "Asset loader 0"), ThreadData(31221, "Asset loader 1"), ThreadData(31230, "Job worker 0"),
    ThreadData(31231, "Job worker 1"), ThreadData(31240, "Network"), ThreadData(0x80000001, "AI behaviour", True),
]

FRAMES = {                      # frame id -> (function, file, image): which image is external decides what shows
    1: ("TextureLoader::Decode(Texture&, Span<unsigned char const>)", "src/assets/TextureLoader.cpp", "harbor.exe"),
    2: ("png_read_info", "pngread.c", "libpng16.so.16"),
    3: ("AssetManager::LoadTexture(StringView, LoadFlags)", "src/assets/AssetManager.cpp", "harbor.exe"),
    4: ("AssetStreamer::ProcessQueue()", "src/assets/AssetStreamer.cpp", "harbor.exe"),
    5: ("WorkerThread::Run()", "src/core/WorkerThread.cpp", "harbor.exe"),
    6: ("start_thread", "pthread_create.c", "libc.so.6"),
    7: ("ShaderCache::Compile(ShaderKey const&)", "src/render/ShaderCache.cpp", "harbor.exe"),
    8: ("Material::Bind(CommandList&)", "src/render/Material.cpp", "harbor.exe"),
    9: ("Renderer::DrawWater(View const&)", "src/render/Water.cpp", "harbor.exe"),
    10: ("Renderer::RenderFrame()", "src/render/Renderer.cpp", "harbor.exe"),
    11: ("[unresolved 0x7f3a1c2e]", "", "harbor.exe"),
    12: ("Matchmaker::Handshake(Socket&)", "src/net/Matchmaker.cpp", "harbor.exe"),
    13: ("Matchmaker::Update(float)", "src/net/Matchmaker.cpp", "harbor.exe"),
    14: ("NetworkThread::Run()", "src/net/NetworkThread.cpp", "harbor.exe"),
    15: ("TextureLoader::Validate(Texture const&)", "src/assets/TextureLoader.cpp", "harbor.exe"),
    16: ("AudioMixer::AllocateVoice(SoundHandle)", "src/audio/Mixer.cpp", "harbor.exe"),
    17: ("AudioMixer::Mix(float*, unsigned int)", "src/audio/Mixer.cpp", "harbor.exe"),
}
CALLSTACKS = {1: [1, 2, 3, 4, 5, 6], 2: [7, 8, 9, 10, 11], 3: [12, 13, 14, 6], 4: [15, 1, 3, 4, 5, 6],
              5: [16, 17, 6], 6: [3, 4, 5, 6]}

WHITE, GREY, BLUE, YELLOW, RED, MAGENTA = 0xFFFFFFFF, 0xFFA0A0A0, 0xFFFFD08C, 0xFF40D8FF, 0xFF5050FF, 0xFFFF60FF
T, D, I, W, E, F = range(6)
TRACE = [   # seconds, thread index, severity, text, colour, callstack, source
    (0.000012, 0, I, "Tracy Profiler initialized, timer resolution 9 ns", WHITE, 0, 1),
    (0.004310, 0, I, "Engine 2.4.1 (build 8812) starting, renderer Vulkan 1.3", WHITE, 0, 0),
    (0.004402, 0, D, "Command line: --level=harbor --windowed --vsync=off", BLUE, 0, 0),
    (0.118250, 1, I, "GPU: GeForce RTX 4070 (driver 552.44), 12282 MB VRAM", WHITE, 0, 0),
    (0.121904, 1, D, "Swapchain created 1920x1080, 3 images, FIFO_RELAXED", BLUE, 0, 0),
    (0.163377, 2, I, "Audio device opened: Speakers, 48000 Hz, 2 channels, 512 frame buffer", WHITE, 0, 0),
    (0.201518, 3, T, "Mounting package core.pak (412 entries)", GREY, 0, 0),
    (0.201690, 4, T, "Mounting package harbor.pak (3817 entries)", GREY, 0, 0),
    (0.245006, 0, I, "Level 'harbor' streaming started", WHITE, 0, 0),
    (0.388412, 3, W, "Texture 'props/crate_d.dds' has no mip chain, generating 11 levels", YELLOW, 6, 0),
    (0.402277, 5, D, "Navmesh tile 14,9 built in 3.2 ms", BLUE, 0, 0),
    (0.405931, 6, D, "Navmesh tile 15,9 built in 2.9 ms", BLUE, 0, 0),
    (0.412050, 7, I, "Connecting to matchmaking server mm-eu-2:7777", WHITE, 0, 0),
    (0.530740, 1, W, "Shader cache miss: water_surface.ps (variant 0x3a7f), compiling", YELLOW, 2, 0),
    (0.611003, 8, T, "BT harbor_guard: Patrol -> Investigate (noise at 31.0, 2.1, -12.4)", GREY, 0, 0),
    (0.702416, 0, I, "Player spawned at (128.0, 4.5, -36.2)", WHITE, 0, 0),
    (0.840192, 2, W, "Voice limit reached (64), stealing amb_gulls_03", YELLOW, 5, 0),
    (1.003377, 0, I, "Frame statistics:\n  draw calls 1204\n  triangles 3.1 M\n  GPU 11.8 ms", WHITE, 0, 0),
    (1.244018, 7, E, "Matchmaking handshake timed out after 5000 ms, retrying (1/3)", RED, 3, 0),
    (1.306512, 4, E, "Failed to decode 'textures/harbor/water_n.png': CRC mismatch in IDAT chunk", RED, 1, 0),
    (1.306590, 4, F, "Assertion failed: texture.width > 0 (TextureLoader.cpp:211)", MAGENTA, 4, 0),
    (1.310004, 0, W, "Frame time budget exceeded: 41.7 ms (target 16.6 ms)", YELLOW, 0, 0),
    (1.326801, 5, T, "Physics broadphase: 2418 pairs, 37 islands", GREY, 0, 0),
    (1.402118, 6, T, "Job graph: 312 jobs, critical path 6.4 ms", GREY, 0, 0),
    (1.511734, 8, T, "BT harbor_guard: Investigate -> Alert", GREY, 0, 0),
    (1.604255, 1, D, "Pipeline cache: 214 hits, 3 misses", BLUE, 0, 0),
    (1.712990, 7, W, "Packet loss 4.2% over the last 5 s", YELLOW, 0, 0),
    (1.832004, 3, I, "Streaming sector (3,7) resident, 48.2 MB", WHITE, 0, 0),
    (2.001562, 0, I, "Checkpoint 'pier_gate' reached", WHITE, 0, 0),
    (2.118030, 2, D, "Reverb zone 'warehouse' active, decay 2.8 s", BLUE, 0, 0),
    (2.405621, 7, E, "Matchmaking handshake timed out after 5000 ms, retrying (2/3)", RED, 3, 0),
    (2.610457, 5, D, "Navmesh tile 16,9 built in 3.0 ms", BLUE, 0, 0),
    (2.882311, 1, I, "Resolution scale lowered to 85% (dynamic resolution)", WHITE, 0, 0),
    (3.004880, 0, T, "Autosave queued, slot 2", GREY, 0, 0),
    (3.116402, 3, T, "Evicting 37 textures, 112.6 MB freed", GREY, 0, 0),
    (3.250911, 8, T, "BT harbor_guard: Alert -> Combat", GREY, 0, 0),
    (3.512007, 0, I, "Autosave written in 84 ms", WHITE, 0, 0),
    (3.677345, 7, I, "Matchmaking connected after 3 attempts, region eu-west, ping 38 ms", WHITE, 0, 0),
    (3.901126, 1, D, "GPU memory: 6.8 GB of 12 GB in use", BLUE, 0, 0),
    (4.210034, 0, I, "Profiler capture stopped by user", WHITE, 0, 1),
]
STRINGS = [line[3] for line in TRACE]
MESSAGES = [MessageData(int(sec * 1e9), n, thread, color, cs, source, sev)
            for n, (sec, thread, sev, _, color, cs, source) in enumerate(TRACE)]


class Worker:
    def __init__(self):
        self.messages = MESSAGES

    def GetMessages(self):
        return self.messages

    def GetFrameImageCount(self):
        return 240

    def GetCrashEvent(self):
        return CrashEvent(31221)

    def IsDeadlockedThread(self, tid):
        return False

    def GetThreadName(self, tid):
        return next((t.name for t in THREADS if t.id == tid), "???")

    def IsThreadFiber(self, tid):
        return next((t.isFiber for t in THREADS if t.id == tid), False)

    def DecompressThread(self, thread):
        return THREADS[thread].id

    def GetString(self, ref):   # a message's text by its index; a frame's name is held as it is
        return STRINGS[ref] if isinstance(ref, int) else ref

    def IsConnected(self):
        return False            # a saved trace, opened from disk

    def GetCallstack(self, callstack):
        return CALLSTACKS[callstack]

    def GetCallstackFrame(self, v):
        name, file, image = FRAMES[v]
        return CallstackFrameData(name, file, image)

    def IsFrameExternal(self, file, imageName):
        return not imageName.startswith("harbor")


class ViewData:
    shortenName = ShortenName.NoSpaceAndNormalize
    dynamicColors = 1


class ViewBase:                 # the parts of tracy::View that are not this window
    def UpdateThreadOrder(self):
        pass

    def GetThreadColor(self, thread, depth):
        return GetHsvColor(thread, depth)

    def CenterAtTime(self, t):
        pass

    def CallstackTooltip(self, callstack):
        pass

    def DrawFrameImage(self, cache, fi):
        pass

# ---- original

# --- profiler/src/profiler/TracyImGui.hpp

def GetScale():
    return imgui.get_text_line_height() / 15.


def TextCentered(text):
    tw = imgui.calc_text_size(text).x
    imgui.set_cursor_pos_x((imgui.get_window_width() - tw) * 0.5)
    imgui.text_unformatted(text)


def TextColoredUnformatted(col, text, end=None):
    if isinstance(col, int):    # the uint32_t overload; the ImVec4 one passes a tuple
        col = ImColor.U32(col)
    imgui.push_style_color(imgui.COLOR_TEXT, *col)
    imgui.text_unformatted(text[:end])
    imgui.pop_style_color()


def TextDisabledUnformatted(begin, end=None):
    imgui.push_style_color(imgui.COLOR_TEXT, *imgui.get_style().colors[imgui.COLOR_TEXT_DISABLED])
    imgui.text_unformatted(begin[:end])
    imgui.pop_style_color()


def TextFocused(label, value):
    TextDisabledUnformatted(label)
    imgui.same_line()
    imgui.text_unformatted(value)


def SmallCheckbox(label, var):
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 0))
    ret, var.value = imgui.checkbox(label, var.value)
    imgui.pop_style_var()
    return ret


def SmallColorBox(color):
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 0))
    imgui.color_button("c1", (color & 0xFF) / 255., ((color >> 8) & 0xFF) / 255., ((color >> 16) & 0xFF) / 255., 1., imgui.COLOR_EDIT_NO_TOOLTIP | imgui.COLOR_EDIT_NO_DRAG_DROP)
    imgui.pop_style_var()


def SetButtonHighlightColor():
    imgui.push_style_color(imgui.COLOR_BUTTON, *ImColor.HSV(0.35, 0.6, 0.6))
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *ImColor.HSV(0.35, 0.8, 0.8))
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *ImColor.HSV(0.35, 0.7, 0.7))


def TooltipIfHovered(text):
    if not imgui.is_item_hovered(imgui.HOVERED_ALLOW_WHEN_DISABLED): return
    imgui.begin_tooltip()
    imgui.text_unformatted(text)
    imgui.end_tooltip()


class View(ViewBase):
    def __init__(self, worker):
        self.m_worker = worker
        self.m_vd = ViewData()
        self.m_threadOrder = []
        self.m_visibleMsgThread = {}
        self.m_msgHighlight = DecayValue(None)
        self.m_msgToFocus = DecayValue(None)
        self.m_msgSelected = None
        self.m_callstackView = {"id": 0, "thread": 0}
        self.m_messagesScrollBottom = False
        self.m_messageFilter = View.MessageFilter()
        self.m_showMessageImages = False
        self.m_visibleMessages = 0
        self.m_messagesPerSeverity = [0] * MessageSeverity.COUNT
        self.m_visibleMessagesPerSeverity = [0] * MessageSeverity.COUNT
        self.m_prevMessages = 0
        self.m_messagesShowCallstack = False
        self.m_msgList = []
        self.m_showMessages = False
        self.m_frames = None
        self.m_FrameTextureCache = None
        self.m_messagesConstraint = WindowConstraints()

    # --- profiler/src/profiler/TracyView.hpp

    def VisibleMsgThread(self, thread):
        it = self.m_visibleMsgThread.get(thread)
        if it is None:
            it = self.m_visibleMsgThread[thread] = Ref(True)
        return it

    class MessageFilter:
        def __init__(self):
            self.m_text = ImGuiTextFilter()
            self.m_showMessageSourceFilter = [Ref(True) for _ in range(MessageSourceType.COUNT)]
            self.m_showMessageSeverityFilter = [Ref(True) for _ in range(MessageSeverity.COUNT)]
            self.Clear()

        def Clear(self):
            self.m_text.Clear()
            for show in self.m_showMessageSourceFilter: show.value = True
            for show in self.m_showMessageSeverityFilter: show.value = True

        def PassFilter(self, msg, worker):
            return self.m_showMessageSourceFilter[msg.source].value \
                and self.m_showMessageSeverityFilter[msg.severity].value \
                and self.m_text.PassFilter(worker.GetString(msg.ref))

    # --- profiler/src/profiler/TracyView_Callstack.cpp

    def SmallCallstackButton(self, name, callstack, idx, tid, tooltip=True):
        hilite = self.m_callstackView["id"] == callstack
        if hilite:
            SetButtonHighlightColor()
        imgui.push_id(str(idx.value))
        idx.value += 1
        if imgui.small_button(name):
            self.m_callstackView = {
                "id": callstack,
                "thread": tid
            }
        imgui.pop_id()
        if hilite:
            imgui.pop_style_color(3)
        if tooltip and imgui.is_item_hovered():
            self.CallstackTooltip(callstack)

    def DrawCallstackCalls(self, *args):
        if len(args) == 2:      # ( uint32_t callstack, uint16_t limit )
            callstack, limit = args
            csdata = self.m_worker.GetCallstack(callstack)
            self.DrawCallstackCalls(csdata, len(csdata), limit)
            return
        data, size, limit = args    # ( const CallstackFrameId* data, size_t size, uint16_t limit )
        first = True
        i = 0
        while i < size:
            v = data[i]
            frameData = self.m_worker.GetCallstackFrame(v)
            if not frameData: break
            frame = frameData.data[frameData.size - 1]
            if self.m_worker.IsFrameExternal(frame.file, frameData.imageName):
                i += 1
                continue
            if first:
                first = False
            else:
                imgui.same_line()
                TextDisabledUnformatted(ICON_FA_LEFT_LONG)
                imgui.same_line()
            txt = self.m_worker.GetString(frame.name)
            if txt[0] == '[':
                TextDisabledUnformatted(txt)
            elif self.m_vd.shortenName == ShortenName.Never:
                imgui.text_unformatted(txt)
            else:
                imgui.text_unformatted(ShortenZoneName(ShortenName.Always, txt))
            limit -= 1
            if limit == 0: break
            i += 1
        if limit == 0:
            framesLeft = False
            i += 1
            while i < size:
                v = data[i]
                frameData = self.m_worker.GetCallstackFrame(v)
                if not frameData: break
                frame = frameData.data[frameData.size - 1]
                if self.m_worker.IsFrameExternal(frame.file, frameData.imageName):
                    i += 1
                    continue
                framesLeft = True
                break
            if framesLeft:
                imgui.same_line()
                TextDisabledUnformatted(ICON_FA_LEFT_LONG)
                imgui.same_line()
                TextDisabledUnformatted(ICON_FA_ELLIPSIS)

    # --- profiler/src/profiler/TracyView_Messages.cpp

    def DrawMessages(self):
        msgs = self.m_worker.GetMessages()

        scale = GetScale()
        imgui.set_next_window_size(1200 * scale, 600 * scale, imgui.FIRST_USE_EVER)
        self.m_messagesConstraint.Constrain()
        expanded, self.m_showMessages = imgui.begin("Messages", self.m_showMessages)
        if not expanded: imgui.end(); return

        if not msgs:
            ty = imgui.get_text_line_height()
            if FONT.get("big"): imgui.push_font(FONT.get("big"))
            imgui.dummy(0, (imgui.get_content_region_available().y - imgui.get_text_line_height() * 2) * 0.5)
            TextCentered(ICON_FA_FISH_FINS)
            TextCentered("No messages were collected")
            if FONT.get("big"): imgui.pop_font()
            imgui.end()
            return

        if s_config.achievements: Achieve("logMessages")

        imgui.align_text_to_frame_padding()
        imgui.text(ICON_FA_FILTER)
        imgui.same_line()
        imgui.set_next_item_width(200)
        filterChanged = self.m_messageFilter.m_text.Draw("##Filter messages")

        imgui.same_line()
        imgui.spacing()
        imgui.same_line()
        SeparatorEx(SeparatorFlags_Vertical)

        style = imgui.get_style()
        frameheight = imgui.get_frame_height()
        filterButtonColor = style.colors[imgui.COLOR_BUTTON]
        filterButtonColorDisabled = (filterButtonColor[0], filterButtonColor[1], filterButtonColor[2], DisabledAlpha)
        buttonSpacing = 2 * style.item_spacing.x

        def FilterButton(label, size, value, sideText=None):
            nonlocal filterChanged
            disabled = not value.value
            if disabled:
                imgui.push_style_var(imgui.STYLE_ALPHA, style.alpha * DisabledAlpha)
                imgui.push_style_color(imgui.COLOR_BUTTON, *filterButtonColorDisabled)

            # Make sure button is at least as wide as it is tall.
            if size.x >= 0: size.x = max(imgui.calc_text_size(label, True).x + 2.0 * style.frame_padding.x, frameheight)

            # Toggle when button is pressed
            if ButtonEx(label, size, ButtonFlags_AlignTextBaseLine):
                value.value = not value.value
                filterChanged = True

            if sideText:
                imgui.same_line()
                imgui.text_unformatted(sideText)
                if imgui.is_item_clicked():
                    value.value = not value.value
                    filterChanged = True

            if disabled:
                imgui.pop_style_color()
                imgui.pop_style_var()

        imgui.same_line(0.0, buttonSpacing)
        TextDisabledUnformatted("Source")

        sourceNames = ("User", "Tracy")
        sourceIcons = (ICON_FA_USER, ICON_FA_MICROSCOPE)
        for i in range(MessageSourceType.COUNT):
            imgui.same_line()
            FilterButton(sourceIcons[i], ImVec2(frameheight, frameheight), self.m_messageFilter.m_showMessageSourceFilter[i])
            TooltipIfHovered(sourceNames[i])

        imgui.same_line(0.0, buttonSpacing)
        TextDisabledUnformatted("Severity")

        severityNames = ("Trace", "Debug", "Info", "Warning", "Error", "Fatal")
        severityIcons = (ICON_FA_SHOE_PRINTS, ICON_FA_BUG, ICON_FA_INFO, ICON_FA_TRIANGLE_EXCLAMATION, ICON_FA_CIRCLE_XMARK, ICON_FA_SKULL_CROSSBONES)

        for i in range(MessageSeverity.COUNT):
            imgui.same_line()

            if self.m_visibleMessagesPerSeverity[i] == self.m_messagesPerSeverity[i]:
                buffer = "%s  %s###%s" % (severityIcons[i], RealToString(self.m_messagesPerSeverity[i]), severityIcons[i])
            else:
                buffer = "%s  %s / %s###%s" % (severityIcons[i], RealToString(self.m_visibleMessagesPerSeverity[i]), RealToString(self.m_messagesPerSeverity[i]), severityIcons[i])
            FilterButton(buffer, ImVec2(0, 0), self.m_messageFilter.m_showMessageSeverityFilter[i])
            TooltipIfHovered(severityNames[i])
        imgui.same_line(0.0, buttonSpacing)
        if imgui.button(ICON_FA_DELETE_LEFT + " Reset"):
            self.m_messageFilter.Clear()
            filterChanged = True

        if self.m_worker.GetFrameImageCount() != 0:
            imgui.same_line()
            imgui.spacing()
            imgui.same_line()
            SeparatorEx(SeparatorFlags_Vertical)
            imgui.same_line()
            imgui.spacing()
            imgui.same_line()
            _, self.m_showMessageImages = imgui.checkbox(ICON_FA_IMAGE + " Show frame images", self.m_showMessageImages)

        self.m_messagesConstraint.MarkMinWidth()
        self.UpdateThreadOrder()

        threadsChanged = False
        imgui.align_text_to_frame_padding()
        expand = imgui.tree_node(ICON_FA_SHUFFLE + " Visible threads:", TreeNodeFlags_SpanLabelWidth)
        imgui.same_line()
        visibleThreads = 0
        tsz = 0
        for t in self.m_threadOrder:
            if not t.messages: continue
            if self.VisibleMsgThread(t.id).value: visibleThreads += 1
            tsz += 1
        if visibleThreads == tsz:
            imgui.align_text_to_frame_padding()
            imgui.text_disabled("(%d)" % tsz)
        else:
            imgui.align_text_to_frame_padding()
            imgui.text_disabled("(%d/%d)" % (visibleThreads, tsz))

        if expand:
            imgui.same_line()
            if imgui.small_button("Select all"):
                for t in self.m_threadOrder:
                    self.VisibleMsgThread(t.id).value = True
                threadsChanged = True
            imgui.same_line()
            if imgui.small_button("Unselect all"):
                for t in self.m_threadOrder:
                    self.VisibleMsgThread(t.id).value = False
                threadsChanged = True

        imgui.same_line()
        imgui.spacing()
        imgui.same_line()
        imgui.align_text_to_frame_padding()
        TextFocused("Total message count:", RealToString(len(msgs)))
        imgui.same_line()
        imgui.spacing()
        imgui.same_line()
        imgui.align_text_to_frame_padding()
        TextFocused("Visible messages:", RealToString(self.m_visibleMessages))

        if expand:
            crash = self.m_worker.GetCrashEvent()

            style = imgui.get_style()
            cntWidth = imgui.calc_text_size("(1234)").x
            probe = 0
            for t in self.m_threadOrder:
                if not t.messages: continue
                w = imgui.get_frame_height() * 2 + imgui.calc_text_size(self.m_worker.GetThreadName(t.id)).x + cntWidth + style.item_spacing.x * 3
                if crash.thread == t.id: w += style.item_spacing.x + imgui.calc_text_size(ICON_FA_SKULL + " Crashed").x
                if self.m_worker.IsDeadlockedThread(t.id): w += style.item_spacing.x + imgui.calc_text_size(ICON_FA_ARROWS_SPIN + " Deadlock").x
                if t.isFiber: w += style.item_spacing.x + imgui.calc_text_size("Fiber").x
                probe = max(probe, w)
            MinWidth = max(150 * GetScale(), probe)
            cols = max(1, int(imgui.get_content_region_available().x / MinWidth))

            rows = (tsz + cols - 1) // cols
            rowsVisible = min(float(rows), 7.5)
            rowsHeight = imgui.get_text_line_height_with_spacing() * rowsVisible
            imgui.begin_child("###msgthreadrows", -1, rowsHeight)

            idx = 0
            imgui.begin_table("##msgthreadcols", cols, imgui.TABLE_NO_SAVED_SETTINGS)
            for t in self.m_threadOrder:
                if not t.messages: continue
                imgui.table_next_column()
                imgui.push_id(str(idx))
                idx += 1
                threadColor = self.GetThreadColor(t.id, 0)
                SmallColorBox(threadColor)
                imgui.same_line()
                if SmallCheckbox(self.m_worker.GetThreadName(t.id), self.VisibleMsgThread(t.id)):
                    threadsChanged = True
                imgui.pop_id()
                imgui.same_line()
                imgui.text_disabled("(%s)" % RealToString(len(t.messages)))
                if crash.thread == t.id:
                    imgui.same_line()
                    TextColoredUnformatted((1., 0.2, 0.2, 1.), ICON_FA_SKULL + " Crashed")
                if self.m_worker.IsDeadlockedThread(t.id):
                    imgui.same_line()
                    TextColoredUnformatted((1., 0.2, 0.2, 1.), ICON_FA_ARROWS_SPIN + " Deadlock")
                if t.isFiber:
                    imgui.same_line()
                    TextColoredUnformatted((0.2, 0.6, 0.2, 1.), "Fiber")
            imgui.end_table()
            imgui.end_child()
            imgui.tree_pop()

        if filterChanged or threadsChanged:
            self.m_prevMessages = 0
            self.m_messagesShowCallstack = False
            self.m_msgList.clear()
            for i in range(MessageSeverity.COUNT): self.m_messagesPerSeverity[i] = 0
            for i in range(MessageSeverity.COUNT): self.m_visibleMessagesPerSeverity[i] = 0

        if self.m_prevMessages < len(msgs):
            showCallstack = self.m_messagesShowCallstack

            isThreadVisible = True
            previousThread = msgs[self.m_prevMessages].thread + 1  # Value different from first entry since + 1

            for i in range(self.m_prevMessages, len(msgs)):
                v = msgs[i]
                if previousThread != v.thread:
                    previousThread = v.thread
                    tid = self.m_worker.DecompressThread(v.thread)
                    isThreadVisible = self.VisibleMsgThread(tid).value
                if isThreadVisible:
                    if self.m_messageFilter.PassFilter(v, self.m_worker):
                        if not showCallstack and v.callstack.Val() != 0: showCallstack = True
                        self.m_msgList.append(i)
                        self.m_visibleMessagesPerSeverity[v.severity] += 1
                self.m_messagesPerSeverity[v.severity] += 1
            self.m_messagesShowCallstack = showCallstack
            self.m_visibleMessages = len(self.m_msgList)
            self.m_prevMessages = len(msgs)

        hasCallstack = self.m_messagesShowCallstack
        imgui.separator()
        imgui.begin_child("##messages")
        colNum = 4 if hasCallstack else 3
        if imgui.begin_table("##messages", colNum, imgui.TABLE_RESIZABLE | imgui.TABLE_REORDERABLE | imgui.TABLE_SCROLL_Y | imgui.TABLE_HIDEABLE):
            imgui.table_setup_scroll_freeze(0, 1)
            imgui.table_setup_column("Time", imgui.TABLE_COLUMN_WIDTH_FIXED | imgui.TABLE_COLUMN_NO_RESIZE)
            imgui.table_setup_column("Thread")
            imgui.table_setup_column("Message")
            if hasCallstack: imgui.table_setup_column("Call stack")
            imgui.table_headers_row()

            idx = Ref(0)
            focusing = self.m_msgToFocus.Get() is not None
            if focusing:
                for msgIdx in self.m_msgList:
                    self.DrawMessageLine(msgs[msgIdx], hasCallstack, idx)
                self.m_msgToFocus.Decay(None)
            else:
                clipper = ImGuiListClipper()
                clipper.Begin(len(self.m_msgList))
                while clipper.Step():
                    for i in range(clipper.DisplayStart, clipper.DisplayEnd):
                        self.DrawMessageLine(msgs[self.m_msgList[i]], hasCallstack, idx)

            if not focusing and self.m_worker.IsConnected() and imgui.get_scroll_y() >= imgui.get_scroll_max_y():
                imgui.set_scroll_here_y(1.)
            imgui.end_table()
        imgui.end_child()
        imgui.end()

    def DrawMessageLine(self, msg, hasCallstack, idx):
        imgui.table_next_row()
        imgui.table_next_column()
        text = self.m_worker.GetString(msg.ref)
        tid = self.m_worker.DecompressThread(msg.thread)
        imgui.push_id(str(id(msg)))
        highlight = self.m_msgHighlight.Get() is msg
        selected = highlight or self.m_msgSelected is msg
        imgui.push_style_color(imgui.COLOR_HEADER, *ImColor.U32(0x664444FF if highlight else 0x6644DDFF))
        imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, *ImColor.U32(0x664444FF))
        imgui.push_style_color(imgui.COLOR_HEADER_ACTIVE, *ImColor.U32(0x664444FF))
        if imgui.selectable(TimeToStringExact(msg.time), selected, imgui.SELECTABLE_SPAN_ALL_COLUMNS | imgui.SELECTABLE_ALLOW_ITEM_OVERLAP)[0]:
            self.m_msgSelected = msg
            self.CenterAtTime(msg.time)
        imgui.pop_style_color(3)
        if imgui.is_item_hovered():
            self.m_msgHighlight.Set(msg)

            if self.m_showMessageImages:
                frameIdx = self.m_worker.GetFrameRange(self.m_frames, msg.time, msg.time)[0]
                fi = self.m_worker.GetFrameImage(self.m_frames, frameIdx)
                if fi:
                    imgui.begin_tooltip()
                    self.DrawFrameImage(self.m_FrameTextureCache, fi)
                    imgui.end_tooltip()
        if self.m_msgToFocus.Get() is msg:
            imgui.set_scroll_here_y()
            self.m_messagesScrollBottom = False
        imgui.table_next_column()
        SmallColorBox(self.GetThreadColor(tid, 0))
        imgui.same_line()
        if self.m_worker.IsThreadFiber(tid):
            TextColoredUnformatted(0xFF88FF88, self.m_worker.GetThreadName(tid))
        else:
            imgui.text_unformatted(self.m_worker.GetThreadName(tid))
        imgui.same_line()
        imgui.text_disabled("(%s)" % RealToString(tid))
        imgui.table_next_column()
        tend = 0
        while tend < len(text) and text[tend] != '\n': tend += 1
        imgui.push_style_color(imgui.COLOR_TEXT, *ImColor.U32(msg.color))
        cw = imgui.get_content_region_available().x
        tw = imgui.calc_text_size(text[:tend]).x
        imgui.text_unformatted(text[:tend])
        if (tw > cw or tend < len(text)) and imgui.is_item_hovered():
            imgui.set_next_window_size(1000 * GetScale(), 0)
            imgui.begin_tooltip()
            imgui.text_wrapped("%s" % text)
            imgui.end_tooltip()
        imgui.pop_style_color()
        if imgui.is_item_clicked(1): imgui.open_popup("MessageContext")
        if imgui.begin_popup("MessageContext"):
            if imgui.selectable(ICON_FA_CLIPBOARD + " Copy message")[0]:
                imgui.set_clipboard_text(text)
                imgui.close_current_popup()
            imgui.end_popup()
        if hasCallstack:
            imgui.table_next_column()
            cs = msg.callstack.Val()
            if cs != 0:
                self.SmallCallstackButton(ICON_FA_ALIGN_JUSTIFY, cs, idx, tid)
                imgui.same_line()
                self.DrawCallstackCalls(cs, 6)
        imgui.pop_id()

# --- profiler/src/profiler/TracyWindowConstraints.cpp

def GetChildDepth():
    depth = 0
    window = GetCurrentWindow()
    while window.Flags & WindowFlags_ChildWindow:
        window = window.ParentWindow
        depth += 1
    return depth


class WindowConstraints:
    def __init__(self):
        self.m_minWidth = 0

    def Reset(self):
        self.m_minWidth = 0

    def Constrain(self):
        imgui.set_next_window_size_constraints((self.m_minWidth, 0), (FLT_MAX, FLT_MAX))

    def MarkMinWidth(self):
        imgui.same_line()
        style = imgui.get_style()
        depth = GetChildDepth()
        pos = imgui.get_cursor_pos_x() + depth * (style.window_padding.x + style.scrollbar_size)
        self.m_minWidth = max(self.m_minWidth, pos)
        imgui.new_line()

# ---- bridge

# Dear ImGui calls Tracy uses that this binding (1.82) lacks, built from the calls it has.
SeparatorFlags_Vertical = 1
ButtonFlags_AlignTextBaseLine = 0
TreeNodeFlags_SpanLabelWidth = 0    # 1.90+: the node's hit box spans its label only
WindowFlags_ChildWindow = 1 << 24   # imgui_internal.h's ImGuiWindowFlags_ChildWindow


def SeparatorEx(flags):         # ImGui::SeparatorEx(ImGuiSeparatorFlags_Vertical): a line the height of the row
    x, y = imgui.get_cursor_screen_pos()
    h = imgui.get_frame_height()
    imgui.get_window_draw_list().add_line(x, y, x, y + h, imgui.get_color_u32_idx(imgui.COLOR_SEPARATOR))
    imgui.dummy(1, h)


def ButtonEx(label, size, flags):
    return imgui.button(label, size.x, size.y)


class _Window:
    Flags = 0
    ParentWindow = None


def GetCurrentWindow():         # Tracy measures from the Messages window itself, a top level one
    return _Window()


class ImGuiTextFilter:          # imgui.cpp's text filter: "inc,-exc", case insensitive
    def __init__(self):
        self.InputBuf = ""
        self.Filters = []

    def Draw(self, label="Filter (inc,-exc)", width=0.0):
        if width != 0.0:
            imgui.set_next_item_width(width)
        value_changed, self.InputBuf = imgui.input_text(label, self.InputBuf, 256)
        if value_changed:
            self.Build()
        return value_changed

    def Build(self):
        self.Filters = [f.strip() for f in self.InputBuf.split(",") if f.strip()]

    def Clear(self):
        self.InputBuf = ""
        self.Build()

    def PassFilter(self, text):
        if not self.Filters:
            return True
        low = text.lower()
        inc = [f for f in self.Filters if not f.startswith("-")]
        for f in self.Filters:
            if f.startswith("-") and len(f) > 1 and f[1:].lower() in low:
                return False
        return not inc or any(f.lower() in low for f in inc)


view = View(Worker())
view.m_threadOrder = THREADS
applied = {}


def draw():
    n = STATE["messages"]
    n = max(0, min(len(MESSAGES), int(n))) if isinstance(n, (int, float)) else len(MESSAGES)
    msgs = MESSAGES[:n]
    severities = STATE["severities"] if isinstance(STATE["severities"], (list, tuple)) else []
    hidden = STATE["hidden_threads"] if isinstance(STATE["hidden_threads"], (list, tuple)) else []
    key = (n, str(STATE["filter"]), tuple(severities), bool(STATE["show_tracy_source"]), tuple(hidden))
    if applied.get("key") != key:       # as the filter controls do: rebuild the visible list
        applied["key"] = key
        view.m_worker.messages = msgs
        for t in THREADS:
            t.messages = [m for m in msgs if THREADS[m.thread] is t]
        view.m_messageFilter.m_text.InputBuf = str(STATE["filter"])[:255]
        view.m_messageFilter.m_text.Build()
        for i, name in enumerate(("Trace", "Debug", "Info", "Warning", "Error", "Fatal")):
            view.m_messageFilter.m_showMessageSeverityFilter[i].value = name in severities
        view.m_messageFilter.m_showMessageSourceFilter[MessageSourceType.Tracy].value = bool(STATE["show_tracy_source"])
        for t in THREADS:
            view.VisibleMsgThread(t.id).value = t.name not in hidden
        view.m_prevMessages = 0
        view.m_messagesShowCallstack = False
        view.m_msgList.clear()
        view.m_messagesPerSeverity = [0] * MessageSeverity.COUNT
        view.m_visibleMessagesPerSeverity = [0] * MessageSeverity.COUNT
    sel = STATE["selected"]
    view.m_msgSelected = msgs[sel] if isinstance(sel, int) and 0 <= sel < len(msgs) else None
    chosen = view.m_msgSelected
    view.m_showMessageImages = bool(STATE["show_images"])
    view.m_showMessages = True

    font = FONT.get("normal")
    if font:
        imgui.push_font(font)
    imgui.set_next_window_position(0, 0, imgui.ALWAYS)
    imgui.set_next_window_size(SIZE[0], SIZE[1], imgui.ALWAYS)
    with imgui.begin("Messages", True):     # the Visible threads node's open state, set where the node keeps it
        start = imgui.get_cursor_pos()
        imgui.push_clip_rect(0, 0, 0, 0)
        imgui.set_next_item_open(bool(STATE["threads_open"]))
        if imgui.tree_node(ICON_FA_SHUFFLE + " Visible threads:", TreeNodeFlags_SpanLabelWidth):
            imgui.tree_pop()
        imgui.pop_clip_rect()
        imgui.set_cursor_pos(start)
    view.DrawMessages()
    if font:
        imgui.pop_font()

    if view.m_messageFilter.m_text.InputBuf != str(STATE["filter"])[:255]:
        STATE["filter"] = view.m_messageFilter.m_text.InputBuf
    STATE["show_images"] = view.m_showMessageImages
    if view.m_msgSelected is not chosen:
        STATE["selected"] = msgs.index(view.m_msgSelected)
