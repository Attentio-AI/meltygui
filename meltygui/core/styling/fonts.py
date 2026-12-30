import os
import re
import shutil
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional, Tuple

import meltygui_imgui as imgui

from meltygui.state.model_enums import RelaxedEnum

_RESOURCES = Path(__file__).parent.parent.parent / "resources"
_DEJAVU_SANS = str(_RESOURCES / "dejavu" / "DejaVuSans.ttf")

# Font Awesome 5+ private use range; trailing 0 terminates the imgui's list.
_FA_ICON_RANGE: Tuple[int, ...] = (0xF000, 0xFFFF, 0)

# Glyph ranges for a monospace terminal font: Latin plus the box-drawing, block,
# shape, arrow, and dingbat ranges that TUIs (Crude Code, vim, ...) draw their
# borders/spinners with. Specifying ranges replaces imgui's ASCII-only default, so
# Latin (0x0020-0x00FF) is listed first. JetBrains Mono covers all of these. Trailing
# 0 terminates the list.
_MONO_TUI_RANGE: Tuple[int, ...] = (
    0x0020, 0x00FF,  # ASCII Latin + Latin-1 Supplement
    0x2010, 0x2027,  # general punctuation (dashes, smart quotes, ellipsis)
    0x2190, 0x21FF,  # arrows
    0x2500, 0x257F,  # box drawing
    0x2580, 0x259F,  # block elements
    0x25A0, 0x25FF,  # geometric shapes (○ ◯ □ ▪)
    0x2600, 0x27BF,  # misc symbols + dingbats (  )
    0x2B00, 0x2BFF,  # misc symbols and arrows
    0,
)


# Default glyph ranges for every non-merged font. imgui's own default is
# Latin-only (0x0020-0x00FF), which leaves U+2026 "..." (elisions, "dot..."),
# en/em dashes, smart quotes, arrows and the geometric bullets rendering
# as "?" all over the app. DejaVu Sans and JetBrains Mono cover all of
# these; the atlas grows by a few hundred glyphs per font. Trailing 0
# terminates the list.
_UI_RANGE: Tuple[int, ...] = (
    0x0020, 0x00FF,  # Basic Latin + Latin-1 Supplement
    0x2010, 0x2027,  # general punctuation (dashes, smart quotes, ellipsis)
    0x2190, 0x21FF,  # arrows
    0x25A0, 0x25FF,  # geometric shapes (● ◯ ▶ ▪)
    0x2600, 0x27BF,  # misc symbols + dingbats (  )
    0,
)


@dataclass(frozen=True)
class FontSpec:
    path: str
    size: float
    merge: bool = False
    glyph_ranges: Optional[Tuple[int, ...]] = None
    extra_spacing: float = 0.0
    # HORIZONTAL oversampling (vertical is always 1, see prewarm). MUST stay
    # 3: the renderer's LCD text shader (split_overlay_renderer.py) reads
    # the atlas as a subpixel bitmap - every glyph quad spans exactly
    # `oversample` atlas texels per sub width, and the shader samples at
    # -1/0/+1 texels for the R/G/B subpixel coverages. stb's box prefilter
    # over those 3 texels is FreeType's 'light' LCD filter. Any other value
    # puts the R/B samples off the subpixel centres.
    oversample: int = 3
    # Replace stb's raw bitmaps with FreeType auto-hinted LCD renders
    # (meltygui-imgui: FontAtlas.bake). Off for decorative sizes where hinting
    # buys nothing; sizes above HINT_MAX_SIZE px are skipped regardless.
    hint: bool = True
    # Baked at boot by prewarm(), for every app. Everything else lazy-loads:
    # the first get() queues the font, which bakes beside the frames, and one
    # size of each face an app's first frame drew with is baked at its next
    # boot (FontManager.asked / expect / _seed). Keep this to what imgui cannot
    # start without - every eager font is baked inside boot's critical path
    # of every app (stb rasterize + FreeType hint; the full 17-entry atlas
    # cost 230ms, the code face alone 7 ms).
    eager: bool = False
    weight: int = 400


@dataclass(frozen=True)
class _HostedFont(FontSpec):
    # Keep a module's glyphs and merged icons distinct from other uses of the same file.
    family: int = -1


_JETBRAINS_MONO = str(_RESOURCES / "JetBrainsMono-Regular.ttf")


def _fa_merge(size: float, eager: bool = False) -> FontSpec:
    """FontAwesome icon spec to fold into the preceding base font.

    Sized at ~0.78x the host glyph size (matching the 14/18 ratio of the
    DejaVu UI font) so merged icons sit at a comparable cap height.
    """
    return FontSpec(
        str(_RESOURCES / "fontawesome-webfont.ttf"),
        size,
        merge=True,
        glyph_ranges=_FA_ICON_RANGE,
        extra_spacing=2.0,
        eager=eager,
    )


class Font(RelaxedEnum):
    # Order matters: a `merge=True` font is folded into the most recently
    # added non-merged font, so primary fonts must come before their merges.
    # eager=True marks imgui's main font, the first entry; everything else
    # bakes on first get(), or at boot as the one size of a face the app's
    # last first frame drew with (FontManager.expect).
    DEJAVU_SANS_18 = FontSpec(_DEJAVU_SANS, 18.0, eager=True)
    FONTAWESOME_14 = _fa_merge(14.0, eager=True)
    DEJAVU_SANS_50 = FontSpec(_DEJAVU_SANS, 50.0)
    # The Fast Dock's Important tab: a step up from the default UI group for
    # larger icon tiles (icons render at the merged FA size, ~0.78x the host).
    DEJAVU_SANS_24 = FontSpec(_DEJAVU_SANS, 24.0)
    FONTAWESOME_18 = _fa_merge(18.5)
    # DEJAVU_SANS_22 = FontSpec(_DEJAVU_SANS, 22.0)

    JETBRAINS_MONO_30 = FontSpec(_JETBRAINS_MONO, 30.0)
    JETBRAINS_MONO_13 = FontSpec(_JETBRAINS_MONO, 13.0)
    JETBRAINS_MONO_14 = FontSpec(_JETBRAINS_MONO, 14.0)
    JETBRAINS_MONO_15 = FontSpec(_JETBRAINS_MONO, 15.0)
    FONTAWESOME_MONO_15 = _fa_merge(12.0)
    JETBRAINS_MONO_16 = FontSpec(_JETBRAINS_MONO, 16.0, glyph_ranges=_MONO_TUI_RANGE)
    FONTAWESOME_MONO_16 = _fa_merge(12.5)
    JETBRAINS_MONO_18 = FontSpec(_JETBRAINS_MONO, 18.0)
    # The editor face.
    JETBRAINS_MONO_19 = FontSpec(_JETBRAINS_MONO, 18.5, glyph_ranges=_MONO_TUI_RANGE)
    FONTAWESOME_MONO_19 = _fa_merge(16.0)

    JETBRAINS_MONO_20 = FontSpec(_JETBRAINS_MONO, 20.0)
    JETBRAINS_MONO_22 = FontSpec(_JETBRAINS_MONO, 22.0)
    # The chat transcript's user prose: the editor face one step up.
    FONTAWESOME_MONO_22 = _fa_merge(19.0)
    JETBRAINS_MONO_40 = FontSpec(_JETBRAINS_MONO, 40.0)
    FONTAWESOME_MONO_40 = _fa_merge(31.0)
    JETBRAINS_MONO_50 = FontSpec(_JETBRAINS_MONO, 50.0)
    FONTAWESOME_MONO_50 = _fa_merge(39.0)


# imgui folds a merge=True spec into the most recently added non-merged font,
# so a base font and its contiguous merge entries must always bake TOGETHER
# and in enum order. The lazy-load unit is therefore a GROUP - get() on any
# member queues the whole group.
def _build_groups():
    groups = []
    for font in Font:
        if font.value.merge and groups:
            groups[-1].append(font)
        else:
            groups.append([font])
    return {font: tuple(group) for group in groups for font in group}


_GROUP_OF = _build_groups()
# The families a relative font keeps (`style(font_size=...)`): a base font and the icons merged into
# it, by a number the binding is told (FontManager.tell). A size or weight of one stays in it.
_FAMILIES = tuple(font for font in Font if not font.value.merge)
_FAMILY_OF = {font: number for number, font in enumerate(_FAMILIES)}
# The typeface of each family (meltygui-imgui: set_style_fonts): the families of one file are one.
_KIN = tuple(next(number for number, other in enumerate(_FAMILIES) if other.value.path == font.value.path)
             for font in _FAMILIES)
# The manager and the bake the binding was last told the fonts of (FontManager.tell).
_TOLD = [None, -1]

# --- Families by name (`style(font=...)`) ---------------------------------------------------------
# Lever: the names of the shipped fonts, each the family of one `Font` member (its icons and
# glyph ranges). Any other name is a file path or a font of the system (`lookup`).
_SHIPPED = {'dejavu sans': Font.DEJAVU_SANS_18, 'jetbrains mono': Font.JETBRAINS_MONO_16}
_NAME_OF = {_DEJAVU_SANS: 'DejaVu Sans', _JETBRAINS_MONO: 'JetBrains Mono'}
_NAMES = {}             # a name as written -> its family number
_NAMED = []             # the families past _FAMILIES: _NAMED[number - len(_FAMILIES)]
_HOSTED = {}            # (file, ranges, merges relative to size) -> family number
_FACE_GROUPS = {}       # the base FontSpec of a found name -> (it, its icons): what _GROUP_OF is for a member
_FACE_OF = {}           # that base -> its family number
_ANSWERS = deque()      # (Named, faces) of the lookups that ended, until a manager takes them (`_answered`)
_WANTED = set()         # the names a frame drew with before their lookup ended: that frame is not shown
_SEEKING = [False]      # lookups are let go: from the boot bake on, once the hint had its say (`seek`)


class Named:
    """A family that is no shipped font. Its faces are the ones the first frame's hint names
    while those files are fonts (FontManager.expect: a warm launch looks nothing up), else
    looked up on a thread of its own (`seek`). The answer is kept here for the process and in
    the hint for the next launch (FontManager.asked); it is looked up again when one of its
    files is gone or no font any more (FontManager._lost)."""
    __slots__ = ('name', 'number', 'faces', 'base', 'sought')

    def __init__(self, name, number, base=None):
        self.name, self.number = name, number
        self.faces = None       # {weight: path}; {} is no such font; None until the lookup or a hint answers
        self.base = base        # the FontSpec its sizes and weights are made of (`styled_font`)
        self.sought = False     # its lookup is on its way
        if _SEEKING[0]:
            self.seek()

    def seek(self):
        """Look the name up, when nothing has answered it and no lookup is on its way."""
        if self.base is None and self.faces is None and not self.sought:
            self.sought = True
            threading.Thread(target=self.find, name='melty-font-lookup', daemon=True).start()

    def find(self):
        # A spawn and the reads of a few files, none of it on a frame.
        try:
            found = lookup(self.name)
        except Exception:
            found = {}
        _ANSWERS.append((self, found))
        # Wake an app that is idle. (No import on this thread: the app may be importing.)
        windows = sys.modules.get('meltygui.core.windowing.glfw_utils')
        if windows is not None:
            windows.request_render()

    def take(self, faces):
        """An answer: True when it is another one than it had."""
        self.sought = False
        if faces == self.faces:
            return False
        self.faces, self.base = faces, None
        if faces:
            regular = min(faces, key=lambda weight: abs(weight - 400))
            self.base = base = FontSpec(faces[regular], 18.0, weight=regular)
            _FACES_BY_PATH[base.path] = dict(faces)
            _FACE_GROUPS[base] = (base, _fa_merge(14.0))
            _FACE_OF.setdefault(base, self.number)
        else:
            print(f'FontManager: no font named {self.name!r}: its text keeps the family around it')
        return True


def seek():
    """Let the lookups go: every name nothing has answered, and each name a style brings from
    now on. Called with the boot bake (FontManager.prewarm, after the hint was read) and by the
    first frame that asks for a name, where a host bakes without it."""
    _SEEKING[0] = True
    for named in _NAMED:
        named.seek()


def family(name):
    """The number of the family `name` (what the binding is told as a face): a shipped font by
    its name, else a file path, else a font of the system. Nothing is read here: a name that is
    not shipped draws from the hint or once its lookup has answered (`Named`)."""
    number = _NAMES.get(name)
    if number is None:
        shipped = _SHIPPED.get(' '.join(name.lower().split()))
        if shipped is None:
            number = len(_FAMILIES) + len(_NAMED)
            _NAMED.append(Named(name, number))
        else:
            number = _FAMILY_OF[shipped]
        _NAMES[name] = number
    return number


def missing(number):
    """The family `number` is a name that no font was found for."""
    return number >= len(_FAMILIES) and _NAMED[number - len(_FAMILIES)].faces == {}


def family_name(number):
    """The name of a family, as a face rule is given it."""
    if number >= len(_FAMILIES):
        return _NAMED[number - len(_FAMILIES)].name
    path = _FAMILIES[number].value.path
    return _NAME_OF.get(path) or Path(path).stem


# fontconfig's weights beside the 100 to 900 of a style.
_FC_WEIGHTS = ((0, 100), (40, 200), (50, 300), (55, 350), (75, 380), (80, 400), (100, 500), (180, 600),
               (200, 700), (205, 800), (210, 900), (215, 1000))
# Lever: what the atlas can rasterize (stb_truetype). A collection is read for its first font.
_FONT_FILES = ('.ttf', '.otf', '.ttc')
# What stb_truetype takes for a font (stbtt_GetFontOffsetForIndex, stbtt_InitFont): one of these
# beginnings, these tables, and outlines as glyf with loca or as CFF.
_SFNT = (b'\x00\x01\x00\x00', b'OTTO', b'true', b'typ1', b'1\x00\x00\x00')
_TABLES = {b'cmap', b'head', b'hhea', b'hmtx'}
_READABLE = {}          # path -> ((mtime, size), whether it is a font): read again when the file changes


def readable(path):
    """Whether the file at `path` is a font the atlas can bake. The atlas build ends the app on
    one that is not, so a face by name is asked this before it is baked: where it is found
    (`lookup`), read from the hint (FontManager.expect) and before each bake (FontManager._lost).
    Reads the table directory and checks each table lies inside the file, once per change of the file."""
    try:
        stat = os.stat(path)
        stamp = stat.st_mtime_ns, stat.st_size
        known = _READABLE.get(path)
        if known is None or known[0] != stamp:
            with open(path, 'rb') as file:
                start = file.read(12)
                if start[:4] == b'ttcf':
                    file.seek(int.from_bytes(file.read(4), 'big'))
                    start = file.read(12)
                tables = file.read(16 * int.from_bytes(start[4:6], 'big'))
            tags = {tables[at:at + 4] for at in range(0, len(tables), 16)}
            # A table that ends past the file is a file cut short: offset and length are its last 8 bytes.
            whole = all(int.from_bytes(tables[at + 8:at + 12], 'big') + int.from_bytes(tables[at + 12:at + 16], 'big')
                        <= stat.st_size for at in range(0, len(tables), 16))
            known = _READABLE[path] = stamp, (start[:4] in _SFNT and whole and _TABLES <= tags
                                             and (b'CFF ' in tags or {b'glyf', b'loca'} <= tags))
        return known[1]
    except OSError:
        return False


def _weight(fc):
    for (low, light), (high, heavy) in zip(_FC_WEIGHTS, _FC_WEIGHTS[1:]):
        if fc <= high:
            return round(light + (heavy - light) * max(0.0, fc - low) / (high - low))
    return 1000


def listed(name):
    """What is found for the family `name`, on the lookup thread and never on a frame: the path
    of the file it names, else what fontconfig lists for it (`fc-list`, a full path started by
    posix_spawn). No fontconfig, as on macOS and iOS, is no font."""
    path = os.path.expanduser(name)
    if os.path.isfile(path):
        return os.path.abspath(path)
    program = shutil.which('fc-list')
    if program is None or not hasattr(os, 'posix_spawn'):
        return b''
    pattern = ':family=' + re.sub(r'([\\:,-])', r'\\\1', name)
    argv = [program, '-f', '%{file}\t%{weight}\t%{slant}\t%{width}\t%{index}\n', pattern]
    read, write = os.pipe()
    try:
        pid = os.posix_spawn(program, argv, os.environ, file_actions=[
            (os.POSIX_SPAWN_DUP2, write, 1), (os.POSIX_SPAWN_OPEN, 2, os.devnull, os.O_WRONLY, 0)])
    finally:
        os.close(write)
    with open(read, 'rb') as out:
        found = out.read()
    os.waitpid(pid, 0)
    return found


def lookup(name):
    """The faces of the family `name` that the atlas can bake, {weight: path}, or {} for none:
    a file that is no font is no face. On the lookup thread, since it spawns and reads."""
    return {weight: path for weight, path in faces_of(listed(name)).items() if readable(path)}


def faces_of(found):
    """The faces in what `listed` found, {weight: path}: a file is one face, taken for regular;
    of a family the system lists, the upright faces of normal width, one per weight."""
    if isinstance(found, str):
        return {400: found}
    faces = {}
    for line in found.decode(errors='replace').splitlines():
        try:
            path, weight, slant, width, index = line.split('\t')
            # A variable font lists a range: it is drawn at its default, taken for regular within it.
            low, high = (float(part) for part in (weight.strip('[]').split() * 2)[:2])
            slant, width, index = float(slant.strip('[]').split()[0]), float(width.strip('[]').split()[0]), int(index)
        except (ValueError, IndexError):
            continue
        if index or not path.lower().endswith(_FONT_FILES):
            continue
        weight = _weight(min(max(80.0, low), high))
        # Per weight the upright face of normal width, else the nearest to it.
        rank = (slant != 0.0, abs(width - 100.0), path)
        if weight not in faces or rank < faces[weight][0]:
            faces[weight] = (rank, path)
    upright = {weight: path for weight, (rank, path) in faces.items() if not rank[0]}
    return upright or {weight: path for weight, (rank, path) in faces.items()}


def _pack(text):
    """A name or a path as one word of the hint file."""
    return re.sub(r'[%@,=\s]', lambda found: f'%{ord(found.group()):02X}', text)


def _unpack(word):
    return re.sub(r'%([0-9A-F]{2})', lambda found: chr(int(found.group(1), 16)), word)


def detect_auto_scale(window=None) -> float:
    """dp scale for the monitor the OS window currently sits on. On Windows
    the monitor's display scaling (content scale); elsewhere 1.5 on
    4k-and-larger panels (video mode at/above 3840 wide or 2160 tall, so a
    portrait 4k still counts), 1.0 otherwise. The window's monitor is found
    by which video mode contains the window's center; falls back to the
    primary monitor when the window is None or sits off every monitor
    (mid-drag between screens). 1.0 on any glfw failure."""
    # Cocoa window geometry is already in the user's chosen logical points.
    # Retina backing resolution controls raster quality, not layout size.
    if sys.platform in ('darwin', 'ios'):
        return 1.0
    try:
        import meltygui.core.windowing.window_api as glfw
        target = None
        if window is not None:
            wx, wy = glfw.get_window_pos(window)
            ww, wh = glfw.get_window_size(window)
            cx, cy = wx + ww / 2, wy + wh / 2
            for m in glfw.get_monitors():
                mx, my = glfw.get_monitor_pos(m)
                mode = glfw.get_video_mode(m)
                if (mx <= cx < mx + mode.size.width
                        and my <= cy < my + mode.size.height):
                    target = m
                    break
        if target is None:
            target = glfw.get_primary_monitor()
        if not target:
            return 1.0                   # headless session: no monitor to ask
        if sys.platform == 'win32':
            # Windows reports the display scaling the user chose (100 / 125 / 150 %...)
            # per monitor, and a GLFW window there is sized in physical pixels, so that
            # factor IS the dp scale. Elsewhere the compositor scales or the figure is
            # a session-wide DPI guess, so the panel resolution stays the signal.
            return float(max(glfw.get_monitor_content_scale(target)))
        mode = glfw.get_video_mode(target)
        return 1.5 if (mode.size.width >= 3840 or mode.size.height >= 2160) else 1.0
    except Exception:
        return 1.0


# The native weight faces of a base font file: {weight: path}, only those
# that exist. Probed ONCE per path - styled_font() per view per frame and
# a stat per face there was 150k stats a second in the 09-13 playground.
_FACES_BY_PATH: dict = {}


def _native_faces(path: str, weight: int) -> dict:
    available = _FACES_BY_PATH.get(path)
    if available is None:
        faces = {weight: path}
        if path == _DEJAVU_SANS:
            faces = {200: str(_RESOURCES / 'dejavu' / 'DejaVuSans-ExtraLight.ttf'),
                     400: _DEJAVU_SANS, 700: str(_RESOURCES / 'dejavu' / 'DejaVuSans-Bold.ttf')}
        elif path == _JETBRAINS_MONO:
            faces = {400: _JETBRAINS_MONO}
            for w, label in ((100, 'Thin'), (200, 'ExtraLight'), (300, 'Light'),
                             (500, 'Medium'), (600, 'SemiBold'), (700, 'Bold'), (800, 'ExtraBold')):
                faces[w] = str(_RESOURCES / 'jetbrains-weights' / f'JetBrainsMono-{label}.ttf')
        available = {w: p for w, p in faces.items() if Path(p).is_file()}
        _FACES_BY_PATH[path] = available
    return available


# Fonts baked larger than this (px, after UI scale) keep stb's bitmaps:
# hinting is a small-size legibility aid and the FreeType hint costs ~1 ms
# per glyph row-set, so the 40/50 px display faces are not worth it.
HINT_MAX_SIZE = 32.0
_now = time.monotonic      # the clock of a bake's pause (FontManager.dispatch)
# path -> ((mtime, size), the file's bytes) every bake and stand-in hands over (`FontManager._entry`),
# read again when the file changes, as `readable` checks it.
_FONT_BYTES = {}
_FREETYPE_TOLD = [False]


def _spec(font):
    return font if isinstance(font, FontSpec) else font.value


def _font_bytes(path):
    stat = os.stat(path)
    stamp = stat.st_mtime_ns, stat.st_size
    known = _FONT_BYTES.get(path)
    if known is None or known[0] != stamp:
        known = _FONT_BYTES[path] = stamp, Path(path).read_bytes()
    return known[1]


def _freetype():
    """The binding hints a bake with FreeType (meltygui-imgui: set_freetype): the library
    freetype-py ships, found without importing freetype-py (0.4 ms, the import is 7), else the
    system's. Told once, at the first bake. Without either, text keeps stb's bitmaps."""
    if _FREETYPE_TOLD[0]:
        return
    _FREETYPE_TOLD[0] = True
    import importlib.util
    spec = importlib.util.find_spec('freetype')
    folders = spec.submodule_search_locations if spec is not None else None
    found = next(Path(next(iter(folders))).glob('libfreetype*'), None) if folders else None
    if found is None:
        from ctypes import util
        found = util.find_library('freetype')
    if found is None:
        print("FontManager: no FreeType library; text stays unhinted (pip install freetype-py)")
        return
    try:
        imgui.set_freetype(str(found))
    except OSError as error:            # the loader's reason
        print(f"FontManager: FreeType did not load; text stays unhinted: {error}")


class Bake:
    """An atlas of `include` baked into a FontAtlas of its own, hinted, on a thread (`inline`:
    here). The frames go on meanwhile; the first after it ends takes it (`FontManager._adopt`).
    `upload` is the renderer's while it uploads the atlas over frames (`stage_font_texture`),
    freed by it (`take_font_texture`, `drop_font_texture`)."""

    def __init__(self, manager, include, inline=False):
        self.include = include
        self.fonts, self.entries = manager._entries(include)
        self.rungs, self.max_texture = manager._FIT, manager.max_texture
        self.atlas = imgui.FontAtlas()
        self.done = threading.Event()
        self.result = self.error = self.upload = None
        _freetype()
        if inline:
            self._run()
        else:
            threading.Thread(target=self._thread, name='font bake', daemon=True).start()

    def _run(self):
        try:
            self.result = self.atlas.bake(self.entries, self.rungs, self.max_texture)
        except BaseException as error:
            self.error = error
        finally:
            self.done.set()

    def _thread(self):
        self._run()
        from meltygui.core.windowing import glfw_utils
        glfw_utils.request_render()             # the frame that takes it, in an app gone idle

    def drop(self):
        """Not taken (the scale changed under it): its atlas is freed when it ends."""
        threading.Thread(target=lambda: (self.done.wait(), self.atlas.release()), daemon=True).start()


class FontManager:
    # no external change
    """Owns the imgui font atlas: one handle per Font enum entry, all baked
    at `scale` x their authored point size and `pixel_scale` texels per point.

    The scale is baked into the RASTERIZED size rather than applied as a
    draw-time UI zoom so glyphs stay sharp — a
    scaled atlas is resampled text, which is exactly the soft/aliased look
    the whole-interface zoom had. The cost is that changing the scale means
    re-rasterizing every font (see `rebuild`), so it happens only when the
    UIScale value actually moves.
    """

    # Floor on a baked glyph size: sub-pixel-ish sizes rasterize to mush and
    # can make imgui's atlas build fail outright.
    MIN_SIZE = 4.0

    # Existing managers pick up the backing density between frames on hotswap.
    pixel_scale = 1.0
    # And keep no record of a first frame that is long over (`asked`).
    _used = None

    # Largest texture side every backend accepts (Metal and desktop GL).
    # FontAtlas.bake walks _FIT, (atlas width, oversample cap) with 0 = imgui's own
    # width, until the atlas height fits: reorder or add rungs here.
    max_texture = 16384
    _FIT = ((0, 3), (8192, 3), (8192, 2), (8192, 1), (16384, 1))
    # Lever: seconds that make a pause in new sizes (`dispatch`). A size asked for after one bakes at
    # once; sizes that follow it within this (a slider scrubbing a font) stand in until none was new
    # for this long. Every bake then takes what is on screen (`_census`) instead of every size passed
    # through, which filled the atlas past its 3x rungs. 0: a bake when the frame that asked ends,
    # keeping what Toggles.Fonts.variant_idle_bakes keeps.
    BAKE_AFTER = 0.3
    # Each temporary font carries its own glyph lookup tables. Retire old sizes in batches
    # between frames even when a continuous drag keeps deferring the bake.
    PREVIEWS = 24
    # Frames so far (`dispatch`), the frame each size was last asked for in, the frame of the newest
    # size, when it was asked for and when its pause ends; the frame every view runs in before a
    # bake (`_census`, -1: none asked for) and the timer that brings a frame when the pause ends.
    _frame = 0
    _new_frame = _census = -1
    _quiet_at = 0.0
    _last_new = float('-inf')
    _asked = None
    _wake = None
    # Until the app's first frame is on screen (True from __init__) a face (`_face`) the atlas has
    # no size of holds the frame (Surface.held) for a bake of one size of it between frames
    # (`_seed`), so that frame changes no style; every other size bakes beside the frames, with
    # stand-ins (`dispatch`). These class values are what a manager made before them takes on hotswap.
    booting = False
    _baking = None
    # A font not baked yet -> the font drawing it until its bake (`_stand_in`), made at the first.
    _stand_ins = None
    # Fonts whose bake raised: never asked for again (`_adopt`).
    _broken = frozenset()

    def __init__(self, io, scale: float = 1.0, pixel_scale: float = 1.0):
        self.io = io
        self.scale = float(scale)
        self.pixel_scale = float(pixel_scale)
        self.booting = True
        self._handles: dict = {}
        # Fonts baked into the current atlas (load failures included, stamped
        # None in _handles so they never re-queue) / fonts get() queued for
        # the next between-frames bake (flush_pending).
        self._loaded: set = set()
        self._pending: set = set()
        self._variant_groups = {}
        # variant FontSpec -> the bake it was last asked for in, the retention
        # clock of `_retain` (see Toggles.Fonts.variant_idle_bakes).
        self._variant_last_used = {}
        # Atlas bakes so far: retained glyphs (the @gui host's packets) are stale after one.
        self.bakes = 0
        # (base font, authored size, native weight) -> variant FontSpec, so
        # the per-frame get() of a steady style allocates nothing.
        self._variant_memo = {}
        # Every font get() was asked for since boot, until the first frame is
        # on screen (`asked` ends it): what the next launch bakes at boot.
        self._used = set()

    def rebuild(self, scale: float, impl=None, *, pixel_scale=None) -> bool:
        """Re-bake every LOADED font at `scale` and hand the new atlas to the
        renderer. No-op (False) when the scale is unchanged.

        MUST run between frames — outside imgui.new_frame()/render() — since
        it replaces the atlas the in-flight draw data would reference. Every
        previously returned handle is dangling afterwards, so callers that
        cached one (Melty.large_font) have to re-`get` it.
        """
        scale = float(scale)
        pixel_scale = self.pixel_scale if pixel_scale is None else float(pixel_scale)
        if scale == self.scale and pixel_scale == self.pixel_scale and self._handles:
            return False
        self.scale = scale
        self.pixel_scale = pixel_scale
        job = self._baking
        if job is not None:
            self._loaded |= job.include
            if impl is not None:
                impl.drop_font_texture(job)         # what it uploaded of it
            job.drop()
            self._baking = None
        self._loaded |= self._pending
        self._pending.clear()
        self._bake(self._loaded)
        if impl is not None:
            impl.refresh_font_texture()
        return True

    def flush_pending(self, impl=None) -> bool:
        """Before a frame: take the bake that ended (`dispatch`), and True when the atlas is new.
        While booting, a face asked for that the atlas has no size of (`_face`) is baked here, one
        size of it (`_seed`), and a bake beside it waits for after. Same between-frames contract and
        same dangling-handle consequence as rebuild; Melty.apply_ui_scale is the call site and
        does the handle re-gets + tile invalidation."""
        if _ANSWERS:
            self._answered()
        job = self._baking
        if self.booting and self._unseen():
            if job is not None:                 # its atlas has not the new face: it bakes again after
                self._pending |= job.include - self._loaded
                if impl is not None:
                    impl.drop_font_texture(job)
                job.drop()
                self._baking = None
            self._seed()
            self._bake(self._loaded)
            if impl is not None:
                impl.refresh_font_texture()
            return True
        return job is not None and job.done.is_set() and self._adopt(job, impl)

    def dispatch(self):
        """After a frame: bake what it asked for beside the frames that follow (`Bake`), which
        draw it with stand-ins meanwhile (`_stand_in`). One bake at a time: what is asked for
        while it runs bakes after it. A first frame held for a face waits for its bake (`_seed`).
        After boot a new size in a frame after another within BAKE_AFTER (a scrub) waits until
        none was new for BAKE_AFTER. Then every view runs once and asks for its fonts anew
        (relative_style.EDITS, `tell`), and the bake takes what that frame asked for: what is on
        screen, not every size a scrub passed."""
        if self._stand_ins and len(self._stand_ins) > self.PREVIEWS and self._new_frame == self._frame:
            self._trim_previews()
        self._frame += 1
        if self._baking is None and self._pending and not (self.booting and self._unseen()):
            include = self._loaded | self._pending
            if not self.booting and self.BAKE_AFTER > 0:
                wait = self._quiet_at - _now()
                if wait > 0:
                    self._census = -1
                    self._wake_in(wait)
                    return
                if self._census < 0:
                    self._census = self._frame      # the next frame's asks are stamped with it
                    _TOLD[1] = -1                   # the binding forgets its answers (`tell`)
                    from meltygui.core.styling import relative_style
                    from meltygui.core.windowing import glfw_utils
                    relative_style.EDITS[0] += 1    # and every view runs once more
                    glfw_utils.request_render()
                    return
                include = self._shown(include)
                self._pending &= include
                if not self._pending:               # what was asked for is not on screen any more
                    return
            self._pending = set()
            self._retain(include)
            self._baking = Bake(self, include)

    def _trim_previews(self):
        """Only the resolver's private style handles can go. A retained draw has UVs and a
        font token. The binding forgets the corresponding pointers before freeing the fonts."""
        previews = self._stand_ins
        asked = self._asked or {}
        stale = [f for f in previews if isinstance(f, FontSpec) and f not in _FACE_GROUPS
                 and asked.get(f, -1) < self._frame
                 and sys.getrefcount(previews[f]) == 2]  # the dictionary and getrefcount itself
        if not stale:
            return
        imgui.core._discard_stand_ins(self.io.fonts, [previews.pop(f) for f in stale])
        if not self.booting and self.BAKE_AFTER > 0 and self._quiet_at > _now():
            # The census will ask again for any of these still visible in cached views.
            self._pending = self._visible(self._pending, self._frame)
            for font in stale:
                self._asked.pop(font, None)
            self._trim_variants()

    def _trim_variants(self):
        """Keep the origins and icon groups of live fonts, including jobs and the boot hint."""
        keep = self._loaded.union(self._pending, self._stand_ins or (), self._used or ())
        if self._baking is not None:
            keep.update(self._baking.include)
        self._variant_memo = {k: f for k, f in self._variant_memo.items() if f in keep}
        self._variant_groups = {f: group for f, group in self._variant_groups.items()
                                if f in keep or f in _FACE_GROUPS}
        self._variant_last_used = {f: t for f, t in self._variant_last_used.items() if f in keep}

    def _shown(self, include):
        """What of `include` a bake keeps: what is not a size, and the sizes the frame every view
        ran in asked for (`_census`). A size a scrub passed leaves, with the icons merged into it
        that no size shown has; asked for again, it stands in and queues again."""
        include = self._visible(include, self._census)
        self._census, self._asked = -1, {}
        return include

    def _visible(self, include, census):
        asked = self._asked or {}
        group = lambda head: self._variant_groups.get(head, _GROUP_OF.get(head, (head,)))
        shown = {member for head, frame in asked.items() if frame >= census for member in group(head)}
        sizes = {font for font in include if isinstance(font, FontSpec) and not font.merge}
        return include - ({member for head in sizes - shown for member in group(head)} - shown)

    def _wake_in(self, seconds):
        """A frame in `seconds`, when the pause ends, for an app gone idle: one timer at a time. A
        new size meanwhile moves the end, and the frame the timer brings waits for the rest."""
        if self._wake is not None and self._wake.is_alive():
            return
        from meltygui.core.windowing import glfw_utils
        self._wake = threading.Timer(seconds, glfw_utils.request_render)
        self._wake.daemon = True
        self._wake.start()

    def _adopt(self, job, impl):
        """The atlas of `job` is the app's from this frame on. The renderer (`impl`; None for a
        bake between frames) uploads it over frames first (`stage_font_texture`): until then the
        frames keep the atlas and stand-ins they have, and this is False."""
        if job.error is not None:
            self._baking = None if self._baking is job else self._baking
            self._broken |= job.include - self._loaded
            print(f"FontManager: a bake failed, its new fonts are left out: {job.error!r}")
            job.atlas.release()
            return False
        if impl is not None and not impl.stage_font_texture(job):
            from meltygui.core.windowing import glfw_utils
            glfw_utils.request_render()         # the next part, in an app gone idle
            return False
        self._baking = None if self._baking is job else self._baking
        rung, handles, stats, _ = job.result
        self.io.fonts.adopt(job.atlas)      # frees the stand-ins
        self._stand_ins = None
        self._handles = dict(zip(job.fonts, handles))
        self._handles.update((font, None) for font in job.include if font not in self._handles)
        self._loaded = job.include
        self._trim_variants()
        self.io.font_global_scale = 1.0 / self.pixel_scale
        self.hint_stats = {self._font_name(font): counts for font, counts in zip(job.fonts, stats) if any(counts)}
        self.bakes += 1
        if rung < 0:
            print(f"FontManager: atlas {self.io.fonts.texture_width}x{self.io.fonts.texture_height} "
                  f"exceeds {self.max_texture}")
        if _TOLD[0] is self:
            # The binding holds the fonts of the atlas that was freed: told the new ones at once,
            # before a view that keeps the font around it by size is run (`tell`).
            self.tell(imgui)
        if impl is not None:
            impl.take_font_texture(job)
        threading.Thread(target=job.atlas.release, daemon=True).start()     # the atlas it replaced
        return True

    def expect(self, hint):
        """Before `prewarm`: these are what this app's last first frame drew
        with (`asked`, kept by warm_start.font_hint): a `Font` member by name
        (a code editor's mono face), or a size or weight of one as
        NAME@size@weight (a style's). `prewarm` bakes one size of each face
        and weight of them before the first frame, the rest beside it. One
        this version cannot read is skipped."""
        self._answered()
        for token in hint:
            name, _, sized = token.partition('@')
            font = Font.__members__.get(name)
            if font is None and name.startswith('face:'):
                # A family by name, with its faces: face:NAME@size@weight@weight=path,...
                # Baked from the hint with no lookup, while each of its files is a font; a
                # file that is gone or something else leaves the name to its lookup (`seek`).
                sized, _, listed = sized.rpartition('@')
                try:
                    number = family(_unpack(name[5:])) - len(_FAMILIES)
                    faces = {int(weight): _unpack(path) for weight, path in
                             (face.split('=') for face in listed.split(','))}
                except ValueError:
                    continue
                if number < 0 or not all(readable(path) for path in faces.values()):
                    continue
                named = _NAMED[number]
                if named.faces is None:
                    named.take(faces)
                font = named.base
            if font is None:
                continue
            if sized:
                try:
                    size, weight = map(float, sized.split('@'))
                except ValueError:
                    continue
                font = self._grouped(self.styled_font(font, (size, weight, True, True)))
                if isinstance(font, FontSpec):
                    self._variant_last_used[font] = self.bakes
            self._pending.update(self._variant_groups.get(font, _GROUP_OF.get(font, (font,))))

    def prewarm(self):
        """Bake the eager (first-frame) fonts and one size of each face and
        weight `expect` was told (`_seed`); their other sizes bake beside
        the launch at once (`dispatch`) and stand in until they arrive.
        Everything else loads lazily: get() on an unbaked font queues its
        group. Baking all 17 enum entries up front cost ~230ms of boot."""
        seek()      # beside the bake: the names the hint did not answer
        self._loaded |= {member for font in Font if font.value.eager for member in _GROUP_OF[font]}
        self._seed()
        self._bake(self._loaded)
        self.dispatch()

    def asked(self):
        """What the first frame drew with, as `expect` reads it at the next
        boot: every font get() was asked for since this boot, a size or weight
        of one as NAME@size@weight. A font that was baked for the last hint
        and not asked for is not in it, so the hint follows the app. Ends the
        record: called once, when the first frame is on screen."""
        used, self._used = self._used or (), None
        sized = {variant: key for key, variant in self._variant_memo.items()}
        names = set()
        for font in used:
            if isinstance(font, Font):
                names.add(font.name)
                continue
            base, size, weight = sized.get(font) or (font, font.size, font.weight)
            points = str(int(size)) if size == int(size) else repr(size)
            if isinstance(base, Font):
                names.add(f'{base.name}@{points}@{weight}')
            elif base in _FACE_OF:
                named = _NAMED[_FACE_OF[base] - len(_FAMILIES)]
                listed = ','.join(f'{native}={_pack(path)}' for native, path in sorted(named.faces.items()))
                names.add(f'face:{_pack(named.name)}@{points}@{weight}@{listed}')
        return sorted(names)

    def waiting(self):
        """A font was asked for that the frame drew without: while booting, one of a face the
        atlas has no size of (`_unseen`), or a family by name not looked up yet. A window's
        first frame is not handed over while this holds (Surface._frame)."""
        return (self.booting and self._unseen()) or bool(_WANTED)

    def _face(self, font):
        """What a stand-in from `font` can draw: the file (a weight is a file of its own) and glyph
        ranges of it and its icons. Sizes of one file can differ: the editor's mono has box drawing
        and icons, mono 14 has neither."""
        return tuple((_spec(member).path, _spec(member).glyph_ranges)
                     for member in self._variant_groups.get(font, _GROUP_OF.get(font, (font,))))

    def _faces(self):
        """The faces the atlas has a size of (`_face`)."""
        return {self._face(font) for font in self._loaded if not _spec(font).merge}

    def _unseen(self):
        """Whether a font asked for is of a face the atlas has no size of."""
        faces = self._faces()
        return any(not _spec(font).merge and self._face(font) not in faces for font in self._pending)

    def _seed(self):
        """One size of each face asked for that the atlas has none of joins it, with its icons,
        so its other sizes stand in with its own letters (`_stand_in`). The smallest asked is
        taken, the cheapest to bake before a first frame; the largest would stand in smoother."""
        faces = self._faces()
        for font in sorted(self._pending, key=lambda font: _spec(font).size):
            face = self._face(font)
            if not _spec(font).merge and face not in faces:
                faces.add(face)
                self._loaded.update(self._variant_groups.get(font, _GROUP_OF.get(font, (font,))))
        self._pending -= self._loaded

    def _answered(self):
        """Take the lookups that ended since the last frame (`Named.find`). Where a name has
        another answer than before (its first, or other files than the hint named), every view
        finds its rules anew and asks for its fonts again: a name with no font is the family
        around it from then on (relative_style: `faced`)."""
        changed = False
        while _ANSWERS:
            named, found = _ANSWERS.popleft()
            _WANTED.discard(named)
            changed = named.take(found) or changed
        if changed:
            _TOLD[1] = -1
            styles = sys.modules.get('meltygui.core.styling.relative_style')
            if styles is not None:
                styles.EDITS[0] += 1

    def _lost(self, include):
        """Before a bake: a family by name with a file that is gone or no font any more leaves
        `include` (the atlas build would end the app on it) and is looked up again. Its text
        keeps the family around it until that answers, and from then on if no font is found."""
        for named in _NAMED:
            if named.faces and not all(readable(path) for path in named.faces.values()):
                paths = set(named.faces.values())
                include.difference_update([font for font in include
                                           if isinstance(font, FontSpec) and font.path in paths])
                named.faces = named.base = None
                named.seek()

    def _grouped(self, font):
        """`font` as `styled_font` answered it, with the icons of a family by name beside it
        when it is that family's base as found: what `_get` bakes with it."""
        group = _FACE_GROUPS.get(font)
        if group is not None:
            self._variant_groups.setdefault(font, group)
        return font

    def _bake(self, include):
        """Bake `include` here and make it the atlas: between frames only; every previously
        returned handle is dangling afterwards."""
        self._retain(include)
        self._adopt(Bake(self, include, inline=True), None)

    def _retain(self, include):
        """Before a bake: what of `include` it keeps. A variant leaves when no view asked for it
        in the last Toggles.Fonts.variant_idle_bakes bakes (each runs every view again), or past
        the Toggles.Fonts.max_font_variants most recent. A family by name with a file that is gone
        leaves too (`_lost`)."""
        from meltygui.core.runtime.toggles import Toggles
        self._lost(include)
        stale_before = self.bakes - Toggles.Fonts.variant_idle_bakes
        alive = sorted((base for base in self._variant_last_used if base in include),
                       key=self._variant_last_used.get, reverse=True)
        keep = [base for base in alive if self._variant_last_used[base] >= stale_before]
        keep = keep[:max(0, int(Toggles.Fonts.max_font_variants))]
        retained = {f for f in include if not isinstance(f, FontSpec)}
        for base in keep:
            retained.update(self._variant_groups.get(base, (base,)))
        include.intersection_update(retained)

    def _entries(self, include):
        """The fonts of `include` in the order an atlas adds them (a merge right after its base:
        enum order, then the variants with their icons), and each as FontAtlas.bake takes it. A
        base whose file cannot be read is left out with its icons (`_adopt` stamps them None)."""
        variants = sorted((f for f in include if isinstance(f, FontSpec)),
                          key=lambda f: (f.path, f.size, f.weight))
        order = list(Font) + [f for base in variants if not base.merge
                              for f in self._variant_groups.get(base, (base,))]
        fonts, entries, skip = [], [], False
        for font in order:
            if font not in include:
                continue
            spec = _spec(font)
            if spec.merge and skip:
                continue
            try:
                entry = self._entry(spec)
            except OSError as error:
                print(f"FontManager: failed to load {self._font_name(font)} from {spec.path}: {error}")
                skip = not spec.merge
                continue
            skip = False
            fonts.append(font)
            entries.append(entry)
        return fonts, entries

    def _entry(self, spec):
        """A font as FontAtlas.bake takes it: (data, size in texels, glyph ranges, merge,
        oversample_h, pixel_snap_h, spacing_x, spacing_y, hint). The atlas is rasterized at
        physical resolution and drawn in window points (io.font_global_scale)."""
        from meltygui.core.runtime.toggles import Toggles
        size = max(self.MIN_SIZE, spec.size * self.scale) * self.pixel_scale
        if spec.merge:
            # Merged icon fonts cover wide ranges, so they dominate the atlas. imgui's own
            # oversampling (h=3, v=1) at scale <= 1, the authored one above.
            spacing = spec.extra_spacing * self.scale * self.pixel_scale
            over = spec.oversample if self.scale * self.pixel_scale > 1.0 else 3
            return (_font_bytes(spec.path), size, spec.glyph_ranges, True, over, False, spacing, spacing, False)
        # oversample_v is 1 (glyph Y is never sub-pixel positioned, and the LCD shader's taps are
        # horizontal); base fonts without ranges get _UI_RANGE, not imgui's Latin-only default.
        hint = Toggles.Fonts.freetype_hinting and spec.hint and size <= HINT_MAX_SIZE
        return (_font_bytes(spec.path), size, spec.glyph_ranges or _UI_RANGE, False, spec.oversample, False,
                0.0, 0.0, hint)

    def get(self, font: Font):
        """Handle for `font`, or None for a failed load: skip push_font this
        frame. A font not baked yet has its group queued here, baked beside
        the frames (`dispatch`), and is drawn until then by a stand-in
        (`_stand_in`); while booting, None for a face the atlas has no size
        of, whose bake holds the frame (`_seed`). A failed font sits in
        _handles as None and never re-queues."""
        return self._get(font)

    def _get(self, font):
        if self._used is not None:
            self._used.add(font)
        if isinstance(font, FontSpec) and not font.merge:
            self._variant_last_used[font] = self.bakes
            if self._asked is None:
                self._asked = {}
            self._asked[font] = self._frame             # what a bake after a scrub keeps (`_shown`)
        if font in self._handles:
            return self._handles[font]
        group = self._variant_groups.get(font, _GROUP_OF.get(font))
        if group is None or group[0] in self._broken:
            return None
        job = self._baking
        if group[0] not in self._pending and (job is None or group[0] not in job.include):
            self._pending.update(group)
            # A new size: after a pause it bakes at once, in a run of them it waits for the next
            # pause. The first of a frame decides for the frame: one edit can ask for several.
            if self._new_frame != self._frame:
                now = _now()
                scrub = now - self._last_new < self.BAKE_AFTER
                self._quiet_at, self._last_new, self._new_frame = now + self.BAKE_AFTER * scrub, now, self._frame
            # A frame after this one, whose dispatch starts the bake or its wait: an app that goes
            # idle would draw without the font until its next input.
            from meltygui.core.windowing import glfw_utils
            glfw_utils.request_render()
        return self._stand_in(group[0])

    def _stand_in(self, font):
        """The font that draws `font` until its bake: the letters of the nearest baked size of
        its face with the requested advances and line height. The binding keeps nearby glyphs
        at native resolution for LCD text. Larger jumps scale in grayscale until the bake arrives."""
        if self._stand_ins is None:
            self._stand_ins = {}
        elif font in self._stand_ins:
            return self._stand_ins[font]
        spec, face = _spec(font), self._face(font)
        family = self._family(font, {variant: key[0] for key, variant in self._variant_memo.items()})
        sources = [(other, baked) for other, baked in self._handles.items()
                   if baked is not None and not _spec(other).merge
                   and not (self.booting and self._face(other) != face)]    # no other style in a first frame
        if family is None or not sources:
            return None
        source = min(sources, key=lambda item: (self._face(item[0]) != face, _spec(item[0]).path != spec.path,
                                                abs(_spec(item[0]).size - spec.size)))[1]
        try:
            targets = [self._entry(_spec(member))
                       for member in self._variant_groups.get(font, _GROUP_OF.get(font, (font,)))]
            handle = imgui.font_stand_in(source, targets, family, spec.size, spec.weight)
        except Exception as error:
            print(f"FontManager: no stand-in for {self._font_name(font)}: {error!r}")
            handle = None                   # until the bake: drawn with the font around it
        self._stand_ins[font] = handle
        return handle

    @staticmethod
    def _family(font, origin):
        """The family number `font` is told as (`tell`), or None: a variant is its base's."""
        base = origin.get(font, font)
        if isinstance(base, _HostedFont):
            return base.family
        return (_FAMILY_OF if isinstance(base, Font) else _FACE_OF).get(base)

    @staticmethod
    def _font_name(font):
        return (f"{Path(font.path).stem}@{font.size:g}" if isinstance(font, FontSpec)
                else font.name)

    def styled_font(self, font, context):
        """Select native outlines at the resolved size; never scale glyph quads.

        DejaVu offers extra-light/regular/bold. Bundled JetBrains Mono offers
        weights 100 through 800. Choose the nearest available native weight.
        Keep fractional advances for the base face and every size of it.
        """
        group = _GROUP_OF.get(font) or _FACE_GROUPS.get(font) or (font,)
        base = group[0]
        spec = base if isinstance(base, FontSpec) else base.value
        # context: (size, weight, size_absolute, weight_absolute); a size or weight that is not absolute adds to the font's own.
        if context[:4] == (0.0, 0.0, False, False):
            return font
        size = context[0] if context[2] else spec.size + context[0]
        weight = context[1] if context[3] else spec.weight + context[1]
        size = max(self.MIN_SIZE, min(96.0, size))
        weight = max(100, min(900, weight))
        available = _native_faces(spec.path, spec.weight)
        chosen = min(available, key=lambda w: abs(w - weight)) if available else spec.weight
        path = available.get(chosen, spec.path)
        if size == spec.size and path == spec.path:
            return font
        memo_key = (base, size, chosen)
        variant = self._variant_memo.get(memo_key)
        if variant is not None:
            return variant
        variant = replace(spec, path=path, size=float(size), weight=chosen, eager=False)
        self._variant_memo[memo_key] = variant
        if variant not in self._variant_groups:
            # Scale merged icons at their authored ratio and in the same group.
            merges = tuple(replace(icons, size=icons.size * size / spec.size, eager=False)
                           for icons in (member if isinstance(member, FontSpec) else member.value for member in group[1:]))
            self._variant_groups[variant] = (variant,) + merges
        return variant

    def tell(self, binding):
        """Tell the binding the fonts of the atlas as it is baked now, when it was not told them
        yet: what `style(font_size=...)` and `style(weight=...)` find a pushed font's family, size
        and weight with (meltygui-imgui: set_style_fonts), and `sized` as where it asks for
        another. A size or weight of a font is told as the font it is one of (`styled_font`)."""
        if _TOLD[0] is self and _TOLD[1] == self.bakes:
            return
        _TOLD[:] = self, self.bakes
        origin = {variant: key[0] for key, variant in self._variant_memo.items()}
        fonts = []
        for font, handle in (*self._handles.items(), *(self._stand_ins or {}).items()):
            spec = _spec(font)
            family = self._family(font, origin)
            if handle is not None and family is not None and not spec.merge:
                fonts.append((handle, family, spec.size, spec.weight))
        binding.set_style_fonts(fonts, self.sized, _KIN)

    def file(self, path, size, ranges=None, merges=()):
        """A font file at `size` pixels of the window, whatever the UI scale, with its glyph `ranges`
        (pairs then 0; None: the UI's own) and `merges` ((path, size, ranges) each, folded into it):
        a font an app brings itself (gui_module.Fonts). Returns what `handle` takes for it."""
        scale = self.scale or 1.0
        key = (str(path), ranges, tuple((str(other), tall / size, codes) for other, tall, codes in merges))
        next_number = len(_FAMILIES) + len(_NAMED)
        number = _HOSTED.setdefault(key, next_number)
        base = _HostedFont(str(path), size / scale, glyph_ranges=ranges, family=number)
        if number == next_number:
            _NAMED.append(Named(str(path), number, base))
        if base not in _FACE_GROUPS:
            _FACE_GROUPS[base] = (base,) + tuple(
                FontSpec(str(other), tall / scale, merge=True, glyph_ranges=codes) for other, tall, codes in merges)
        return self._grouped(base)

    def handle(self, font):
        """The handle to push for a font of `file`, or None while it is not baked: asked for here, it
        bakes beside the frames like any size (`_get`), and the text is the font's around it until then."""
        return self._get(font)

    def sized(self, family, size, weight):
        """The font of `family` (`tell`) at `size` points and `weight`, as the binding asks for
        one a style rule answered: the requested size and nearest native face (`styled_font`).
        While it is not baked it is queued like any font asked for (`_get`), and a stand-in at
        its size draws it until the bake; while booting, None for a face the atlas has no size
        of (the frame is held for it, `_seed`)."""
        if family < len(_FAMILIES):
            base = _FAMILIES[family]
        else:
            # A family by name: nothing to draw with until its lookup has answered, or ever.
            named = _NAMED[family - len(_FAMILIES)]
            base = named.base
            if base is None:
                if named.faces is None and named not in _WANTED:
                    _WANTED.add(named)
                    seek()
                    from meltygui.core.windowing import glfw_utils
                    glfw_utils.request_render()
                return None
        return self._get(self._grouped(self.styled_font(base, (size, weight, True, True))))

    def peek(self, font: Font):
        """Handle for `font` if it is baked, else None — WITHOUT queueing a
        lazy load. For long-lived handle caches (Melty.large_font) that must
        refresh after every re-bake but should never force an unused font
        into the atlas: at boot the eager get(DEJAVU_SANS_50) queued a font
        nothing drew, costing a whole extra re-bake + tile invalidation."""
        return self._handles.get(font)
