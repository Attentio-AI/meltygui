import ctypes
import math
import os
import re
import shutil
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field, replace
from enum import Enum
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
    # (see FontManager.hint_atlas). Off for decorative sizes where hinting
    # buys nothing; sizes above HINT_MAX_SIZE px are skipped regardless.
    hint: bool = True
    # Baked at boot by prewarm(), for every app. Everything else lazy-loads:
    # the first get() queues the font and Melty.apply_ui_scale bakes it
    # between frames, and what an app's first frame drew with is baked at its
    # next boot (FontManager.asked / expect). Keep this to what imgui cannot
    # start without - every eager font is baked inside boot's critical path
    # of every app (stb rasterize + FreeType hint; the full 17-entry atlas
    # cost 230ms, the code face alone 7 ms).
    eager: bool = False
    weight: int = 400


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
    # bakes on first get(), or at boot when the app's last first frame drew
    # with it (FontManager.expect).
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
# The families a relative font keeps (`style(font=...)`): a base font and the icons merged into
# it, by a number the binding is told (FontManager.tell). A size or weight of one stays in it.
_FAMILIES = tuple(font for font in Font if not font.value.merge)
_FAMILY_OF = {font: number for number, font in enumerate(_FAMILIES)}
# The typeface of each family (meltygui-imgui: set_style_fonts): the families of one file are one.
_KIN = tuple(next(number for number, other in enumerate(_FAMILIES) if other.value.path == font.value.path)
             for font in _FAMILIES)
# The manager and the bake the binding was last told the fonts of (FontManager.tell).
_TOLD = [None, -1]

# --- Families by name (`style(face=...)`) ---------------------------------------------------------
# Lever: the names of the shipped fonts, each the family of one `Font` member (its icons and
# glyph ranges). Any other name is a file path or a font of the system (`lookup`).
_SHIPPED = {'dejavu sans': Font.DEJAVU_SANS_18, 'jetbrains mono': Font.JETBRAINS_MONO_16}
_NAME_OF = {_DEJAVU_SANS: 'DejaVu Sans', _JETBRAINS_MONO: 'JetBrains Mono'}
_NAMES = {}             # a name as written -> its family number
_NAMED = []             # the families past _FAMILIES: _NAMED[number - len(_FAMILIES)]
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

    def __init__(self, name, number):
        self.name, self.number = name, number
        self.faces = None       # {weight: path}; {} is no such font; None until the lookup or a hint answers
        self.base = None        # the FontSpec its sizes and weights are made of (`styled_font`)
        self.sought = False     # its lookup is on its way
        if _SEEKING[0]:
            self.seek()

    def seek(self):
        """Look the name up, when nothing has answered it and no lookup is on its way."""
        if self.faces is None and not self.sought:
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


def _expand_ranges(ranges: Tuple[int, ...]):
    """imgui glyph-range list (lo, hi, lo, hi, ..., 0) -> codepoints."""
    out = []
    it = iter(ranges)
    for lo in it:
        if lo == 0:
            break
        hi = next(it, 0)
        out.extend(range(lo, hi + 1))
    return out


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
    # _bake walks _FIT, (atlas width, oversample cap) with 0 = imgui's own
    # width, until the atlas height fits: reorder or add rungs here.
    max_texture = 16384
    _FIT = ((0, 3), (8192, 3), (8192, 2), (8192, 1), (16384, 1))
    _oversample_cap = 3

    def __init__(self, io, scale: float = 1.0, pixel_scale: float = 1.0):
        self.io = io
        self.scale = float(scale)
        self.pixel_scale = float(pixel_scale)
        self._handles: dict = {}
        # imgui keeps a POINTER to each font's glyph ranges until the atlas is
        # built, and a GlyphRanges frees its array when collected: the bake
        # owns them here until the next bake replaces the atlas.
        self._glyph_ranges: list = []
        # Fonts baked into the current atlas (load failures included, stamped
        # None in _handles so they never re-queue) / fonts get() queued for
        # the next between-frames bake (flush_pending).
        self._loaded: set = set()
        self._pending: set = set()
        self._variant_groups = {}
        # variant FontSpec -> the flush count it was last get()ed at, the
        # retention clock for _bake (see Toggles.Fonts.variant_idle_flushes).
        self._variant_last_used = {}
        self._flush_count = 0
        # Atlas bakes so far: retained glyphs (the @gui host's packets) are stale after one.
        self.bakes = 0
        # (base font, half-pixel size, native weight) -> variant FontSpec, so
        # the per-frame get() of a steady style allocates nothing.
        self._variant_memo = {}
        # Every font get() was asked for since boot, until the first frame is
        # on screen (`asked` ends it): what the next launch bakes at boot.
        self._used = set()
        # The sizes and weights a relative font was given since the last bake (`sized`): retained
        # views are drawn with them, so the next bake keeps them.
        self._styled = set()

    def rebuild(self, scale: float, impl=None, *, pixel_scale=None) -> bool:
        """Re-bake every LOADED font at `scale` and hand the new atlas to the
        renderer. No-op (False) when the scale is unchanged.

        MUST run between frames — outside imgui.new_frame()/render() — since
        it clears the atlas the in-flight draw data would reference. Every
        previously returned handle is dangling afterwards, so callers that
        cached one (Melty.large_font, LSDStudio.fa_font) have to re-`get` it.
        """
        scale = float(scale)
        pixel_scale = self.pixel_scale if pixel_scale is None else float(pixel_scale)
        if scale == self.scale and pixel_scale == self.pixel_scale and self._handles:
            return False
        self.scale = scale
        self.pixel_scale = pixel_scale
        self._loaded |= self._pending
        self._pending.clear()
        self._bake(self._loaded)
        if impl is not None:
            impl.refresh_font_texture()
        return True

    def flush_pending(self, impl=None) -> bool:
        """Bake every font get() queued since the last flush — one atlas
        re-bake covers everything the previous frame touched. No-op (False)
        when nothing is pending. Same between-frames contract and same
        dangling-handle consequence as rebuild; Melty.apply_ui_scale is the
        call site and does the handle re-gets + tile invalidation."""
        self._flush_count += 1
        if _ANSWERS:
            self._answered()
        if not self._pending:
            return False
        self._loaded |= self._pending
        self._pending.clear()
        self._bake(self._loaded)
        if impl is not None:
            impl.refresh_font_texture()
        return True

    def _oversample(self, spec: FontSpec) -> int:
        """Horizontal oversampling for a spec — the authored value at EVERY
        scale. It used to walk down as the UI scale grew (atlas area), but
        the LCD text shader needs exactly 3 atlas texels per screen pixel
        regardless of scale, and with oversample_v pinned to 1 the atlas
        cost is linear in it (3x, not 9x)."""
        return min(spec.oversample, self._oversample_cap)

    def expect(self, hint):
        """Before `prewarm`: bake these too. They are what this app's last
        first frame drew with (`asked`, kept by warm_start.font_hint): a
        `Font` member by name (a code editor's mono face), or a size or
        weight of one as NAME@size@weight (a style's). Each would otherwise
        cost a second bake and a repaint of everything in frame 2. One this
        version cannot read is skipped."""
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
                    self._variant_last_used[font] = self._flush_count
            self._loaded.add(font)

    def prewarm(self):
        """Bake the eager (first-frame) fonts only (and the ones `expect`
        was told). Everything else loads
        lazily: get() on an unbaked font queues its group and returns None —
        exactly what callers already handle for a failed load (render with
        the current font this frame) — and Melty.apply_ui_scale bakes the
        queue between frames. Baking all 17 enum entries up front cost
        ~230ms of boot (stb rasterize + FreeType hint of a 4096² atlas);
        the eager set is a fraction of that."""
        seek()      # beside the bake: the names the hint did not answer
        self._loaded |= {font for font in Font if font.value.eager}
        for font in list(self._loaded):
            self._loaded.update(self._variant_groups.get(font, _GROUP_OF.get(font, (font,))))
        self._bake(self._loaded)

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
            if isinstance(base, Font):
                names.add(f'{base.name}@{size:g}@{weight}')
            elif base in _FACE_OF:
                named = _NAMED[_FACE_OF[base] - len(_FAMILIES)]
                listed = ','.join(f'{native}={_pack(path)}' for native, path in sorted(named.faces.items()))
                names.add(f'face:{_pack(named.name)}@{size:g}@{weight}@{listed}')
        return sorted(names)

    def waiting(self):
        """A font was asked for that is not baked: the frame that asked drew
        without it, and the next flush_pending bakes it. A window's first
        frame is not handed over while this holds (Surface._frame)."""
        return bool(self._pending) or bool(_WANTED)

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
        """Clear the atlas and re-add every font in `include`, in enum order
        (a merge follower must directly follow its base — enum order plus the
        _GROUP_OF closure at every queue site guarantee both are present and
        adjacent). Between frames only; every previously returned handle is
        dangling afterwards."""
        self.bakes += 1
        # Variant retention. A bake is the only moment a variant can leave the
        # atlas, and it leaves only when it has not been drawn for
        # Toggles.Fonts.variant_idle_flushes surface frames, or when more
        # than Toggles.Fonts.max_font_variants are alive (least recently
        # drawn first). Evicting anything a window drew recently re-queues it
        # on that window's next frame: one bake per frame, the atlas thrash of
        # 09-13 (eight windows, ~30 variants, a 24-entry keep list).
        from meltygui.core.runtime.toggles import Toggles
        self._lost(include)
        # A retained view asks for its font when it runs, not every frame: what the views were
        # given since the last bake is in use now.
        for font in self._styled:
            if font in self._variant_last_used:
                self._variant_last_used[font] = self._flush_count
        self._styled = set()
        alive = sorted((base for base in self._variant_last_used if base in include),
                       key=self._variant_last_used.get, reverse=True)
        stale_before = self._flush_count - Toggles.Fonts.variant_idle_flushes
        keep = [base for base in alive if self._variant_last_used[base] >= stale_before]
        # A variant queued this flush carries the current stamp, so it is
        # always inside the idle window and sorts first under the cap.
        keep = keep[:max(0, int(Toggles.Fonts.max_font_variants))]
        retained = {f for f in include if not isinstance(f, FontSpec)}
        for base in keep:
            retained.update(self._variant_groups.get(base, (base,)))
        include.intersection_update(retained)
        self._variant_groups = {f: group for f, group in self._variant_groups.items() if f in include}
        self._variant_last_used = {f: t for f, t in self._variant_last_used.items() if f in include}
        atlas, texels = self.io.fonts, 0
        for width, over in self._FIT:
            # Skip rungs the first build's texel count already rules out.
            if texels * over > width * self.max_texture * 3:
                continue
            self._fill(include, width, over)
            atlas.get_tex_data_as_alpha8()  # builds; the size is unknown before
            if atlas.texture_height <= self.max_texture:
                break
            texels = texels or atlas.texture_width * atlas.texture_height
        else:
            print(f"FontManager: atlas {atlas.texture_width}x{atlas.texture_height} "
                  f"exceeds {self.max_texture}")
        if _TOLD[0] is self:
            # The binding holds the fonts of the atlas that was freed: told the new ones at once,
            # before a view that keeps the font around it by size is run (`tell`).
            self.tell(imgui)

    def _fill(self, include, width, oversample):
        """Queue every font in `include` on a cleared atlas `width` texels
        wide, horizontal oversampling capped at `oversample`."""
        self._oversample_cap = oversample
        self._handles.clear()
        self.io.fonts.clear()
        self.io.fonts.texture_desired_width = width
        # Rasterize at physical resolution, then express glyph geometry in
        # window points. This cancels the framebuffer scale, never upscales
        # a low-resolution atlas. Every Surface applies the same reciprocal.
        self.io.font_global_scale = 1.0 / self.pixel_scale
        self._glyph_ranges.clear()
        variants = sorted((f for f in include if isinstance(f, FontSpec)),
                          key=lambda f: (f.path, f.size, f.weight))
        entries = list(Font) + [f for base in variants if not base.merge
                                for f in self._variant_groups.get(base, (base,))]
        for font in entries:
            if font not in include:
                continue
            spec = font if isinstance(font, FontSpec) else font.value
            size = max(self.MIN_SIZE, spec.size * self.scale) * self.pixel_scale
            if spec.merge:
                merge_cfg = dict(
                    merge_mode=True,
                    glyph_extra_spacing_x=spec.extra_spacing * self.scale * self.pixel_scale,
                    glyph_extra_spacing_y=spec.extra_spacing * self.scale * self.pixel_scale,
                )
                # Merged icon fonts cover wide ranges, so they dominate the
                # atlas - spread them out as the scale grows. Untouched at
                # scale <= 1 because the authored atlas is unchanged: imgui's
                # own defaults are (h=3, v=1), and spelling them out is
                # what keeps v from silently becoming 3 here.
                if self.scale * self.pixel_scale > 1.0:
                    merge_cfg["oversample_h"] = self._oversample(spec)
                    merge_cfg["oversample_v"] = 1
                cfg = imgui.FontConfig(**merge_cfg)
            else:
                over = self._oversample(spec)
                # oversample_v stays 1 (imgui's own default): glyph Y is
                # never sub-pixel positioned (RenderText floors pos.y), so
                # vertical oversampling only smears the baseline, x-height and
                # crossbars by ~1/N px - the "slightly soft text" look. It
                # also keeps the atlas rows 1:1 with screen rows, which the
                # LCD shader's horizontal-only taps rely on.
                cfg = imgui.FontConfig(
                    oversample_h=over,
                    oversample_v=1,
                    pixel_snap_h=True,
                )
            try:
                # Merged (icon) fonts use their explicit range; base fonts
                # without one get _UI_RANGE instead of imgui's Latin-only
                # default (see the comment on _UI_RANGE).
                glyph_ranges = spec.glyph_ranges
                if glyph_ranges is None and not spec.merge:
                    glyph_ranges = _UI_RANGE
                if glyph_ranges is not None:
                    ranges = imgui.GlyphRanges(list(glyph_ranges))
                    self._glyph_ranges.append(ranges)
                    handle = self.io.fonts.add_font_from_file_ttf(spec.path, size, cfg, ranges)
                else:
                    handle = self.io.fonts.add_font_from_file_ttf(spec.path, size, cfg)
                self._handles[font] = handle
            except Exception as e:
                print(f"FontManager: failed to load {self._font_name(font)} from {spec.path}: {e}")
                self._handles[font] = None

    def get(self, font: Font):
        """Handle for `font`, or None — for a failed load AND for a font not
        baked yet. An unbaked font's group is queued here and baked between
        frames (flush_pending, driven by Melty.apply_ui_scale), so callers
        keep their existing None handling: skip push_font this frame, the
        real handle arrives next frame and the flush invalidates every
        cached tile. A failed font sits in _handles as None and never
        re-queues."""
        from meltygui.core.melty import Melty
        from meltygui.core.runtime.toggles import Toggles
        if (Toggles.dynamic_styles and Melty.font_style_stack
                and isinstance(font, (Font, FontSpec))):
            font = self.styled_font(font, Melty.font_style_stack[-1])
        return self._get(font)

    def _get(self, font):
        if self._used is not None:
            self._used.add(font)
        if isinstance(font, FontSpec) and not font.merge:
            self._variant_last_used[font] = self._flush_count
        if font in self._handles:
            return self._handles[font]
        group = self._variant_groups.get(font, _GROUP_OF.get(font))
        if group is not None and group[0] not in self._pending:
            self._pending.update(group)
            # The frame that bakes it: an app that goes idle would draw without the font until its next input.
            from meltygui.core.windowing import glfw_utils
            glfw_utils.request_render()
        return None

    @staticmethod
    def _font_name(font):
        return (f"{Path(font.path).stem}@{font.size:g}" if isinstance(font, FontSpec)
                else font.name)

    def styled_font(self, font, context):
        """Select native outlines at the resolved size; never scale glyph quads.

        DejaVu offers extra-light/regular/bold. Bundled JetBrains Mono offers
        weights 100 through 800. Choose the nearest available native weight.
        Half-pixel size steps bound atlas churn while preserving 3x LCD texels.
        """
        group = _GROUP_OF.get(font) or _FACE_GROUPS.get(font) or (font,)
        base = group[0]
        spec = base if isinstance(base, FontSpec) else base.value
        from meltygui.core.styling.style import evaluate_font_style
        if context[:4] == (0.0, 0.0, False, False):
            return font
        size, weight = evaluate_font_style(context, spec.size, spec.weight)
        size = round(2 * max(self.MIN_SIZE, min(96.0, size))) / 2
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
        yet: what `style(font=...)` and `style(weight=...)` find a pushed font's family, size
        and weight with (meltygui-imgui: set_style_fonts), and `sized` as where it asks for
        another. A size or weight of a font is told as the font it is one of (`styled_font`)."""
        if _TOLD[0] is self and _TOLD[1] == self.bakes:
            return
        _TOLD[:] = self, self.bakes
        origin = {variant: key[0] for key, variant in self._variant_memo.items()}
        fonts = []
        for font, handle in self._handles.items():
            spec = font if isinstance(font, FontSpec) else font.value
            base = origin.get(font, font)
            family = (_FAMILY_OF if isinstance(base, Font) else _FACE_OF).get(base)
            if handle is not None and family is not None and not spec.merge:
                fonts.append((handle, family, spec.size, spec.weight))
        binding.set_style_fonts(fonts, self.sized, _KIN)

    def sized(self, family, size, weight):
        """The font of `family` (`tell`) at `size` points and `weight`, as the binding asks for
        one a style rule answered: the nearest half point and native face (`styled_font`).
        While it is not baked it is queued like any font asked for (`_get`): baked before the
        next frame, in the first frame's hint, and what asked is drawn again. Until then the
        answer is the nearest size of that face in the atlas, or None when there is none."""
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
        font = self._grouped(self.styled_font(base, (size, weight, True, True)))
        if isinstance(font, FontSpec):
            self._styled.add(font)
        handle = self._get(font)
        if handle is None:
            # Until the bake: the nearest size of the same face that is there, so text keeps a
            # size close to its own instead of taking the font around it for a frame.
            wanted, nearest = font if isinstance(font, FontSpec) else font.value, None
            for other, baked in self._handles.items():
                spec = other if isinstance(other, FontSpec) else other.value
                if (baked is not None and spec.path == wanted.path and not spec.merge
                        and (nearest is None or abs(spec.size - wanted.size) < nearest)):
                    nearest, handle = abs(spec.size - wanted.size), baked
        return handle

    def peek(self, font: Font):
        """Handle for `font` if it is baked, else None — WITHOUT queueing a
        lazy load. For long-lived handle caches (Melty.large_font) that must
        refresh after every re-bake but should never force an unused font
        into the atlas: at boot the eager get(DEJAVU_SANS_50) queued a font
        nothing drew, costing a whole extra re-bake + tile invalidation."""
        return self._handles.get(font)

    # ------------------------------------------------------------------
    # FreeType hinting pass
    # ------------------------------------------------------------------
    # stb_truetype (imgui's rasterizer) has no hinter: a 1.3 px stem or an
    # x-height at 8.25 px lands wherever the outline puts it and smears over
    # two pixel rows. FreeType's light autohinter grid-fits the outline
    # VERTICALLY (baseline, x-height, crossbars snap to pixel rows) before
    # rasterizing, and its LCD render mode emits 3 subpixel coverages per
    # pixel - exactly the layout the LCD text shader already reads from the
    # 3x-oversampled stb atlas (split_overlay_renderer.py). So the pass
    # keeps imgui's glyph geometry (quads, advances, UVs) unchanged and just
    # swaps the TEXELS: for every glyph whose hinted bitmap fits its stb
    # rect it writes the FreeType coverage there; the few that grow a row
    # under hinting (arrows, accent marks, `i`/`j`/`t` at ~10 px em) keep
    # stb's bitmap. Harmony-mode FreeType pads each LCD bitmap by a zero
    # pixel per side; clipping that to the rect is lossless.
    #
    # Glyph rects are not exposed by pyimgui, so they are PROBED: one
    # throwaway imgui frame per font, in a context of its own on the same
    # atlas, draws every codepoint with add_text and the quad + UV come back
    # out of the draw data (4 vertices per glyph).
    # Must run between frames (renderer init, FontManager.rebuild).

    _FT_LOAD = None  # resolved lazily: freetype may be absent

    def _ft_face(self, path: str):
        import freetype
        faces = self.__dict__.setdefault("_ft_faces", {})
        face = faces.get(path)
        if face is None:
            face = freetype.Face(path)
            faces[path] = face
        return face

    def _probe_glyph_rects(self, handle, cps, tex_w: int, tex_h: int):
        """{cp: (qx0, qy0, qx1, qy1, tx0, ty0, tx1, ty1)} — quad in px
        relative to the add_text pen, texel rect in the atlas. Codepoints
        that emit no quad (spaces) are absent; imgui's fallback glyph shows
        up as repeated rects, deduped by the caller."""
        # Probed in a context of its own on the atlas of the active one (a Surface can share the
        # owner's): a frame of the app's context here would end the widget it holds, a slider
        # dragged while its value sizes text. Hinting needs physical glyph metrics even when the
        # UI uses points.
        live = imgui.get_current_context()
        scratch = imgui.create_context(imgui.get_io().fonts)
        imgui.set_current_context(scratch)
        io = imgui.get_io()
        io.ini_file_name = None
        io.display_size = (4096.0, 4096.0)
        io.delta_time = 1.0 / 60.0
        io.font_global_scale = 1.0
        out = {}
        try:
            imgui.new_frame()
            dl = imgui.get_background_draw_list()
            imgui.push_font(handle)
            order = []
            cell = 64
            for i, cp in enumerate(cps):
                x = float((i % 60) * cell)
                y = float((i // 60) * cell)
                n0 = dl.vtx_buffer_size
                dl.add_text(x, y, 0xFFFFFFFF, chr(cp))
                if dl.vtx_buffer_size == n0 + 4:
                    order.append((cp, n0, x, y))
            imgui.pop_font()
            imgui.render()
            dd = imgui.get_draw_data()
            lists = dd.commands_lists
            if not lists:
                return out
            cl = lists[0]
            buf = ctypes.string_at(cl.vtx_buffer_data, cl.vtx_buffer_size * imgui.VERTEX_SIZE)
            vs = imgui.VERTEX_SIZE
            import struct
            for cp, n0, x, y in order:
                v0 = struct.unpack_from("ffff", buf, n0 * vs)
                v2 = struct.unpack_from("ffff", buf, (n0 + 2) * vs)
                out[cp] = (v0[0] - x, v0[1] - y, v2[0] - x, v2[1] - y,
                           int(round(v0[2] * tex_w)), int(round(v0[3] * tex_h)),
                           int(round(v2[2] * tex_w)), int(round(v2[3] * tex_h)))
        finally:
            imgui.set_current_context(live)
            imgui.destroy_context(scratch)
            imgui.set_current_context(live)     # the binding's internal module is told the context again
        return out

    def hint_atlas(self, width: int, height: int, pixels: bytes):
        """Return RGBA32 atlas bytes with FreeType light-hinted LCD glyphs
        written into imgui's rects, or None when freetype is unavailable.
        Stats land on `self.hint_stats` as {font name: (hinted, fallback)}."""
        import numpy as np      # only the hinting pass needs it (warm_start caches its result)
        start_time = time.time()
        try:
            import freetype
        except ImportError:
            if not getattr(self, "_ft_warned", False):
                self._ft_warned = True
                print("FontManager: freetype-py not installed; text stays unhinted "
                      "(pip install freetype-py)")
            return None
        load_flags = (freetype.FT_LOAD_TARGET_LIGHT | freetype.FT_LOAD_FORCE_AUTOHINT
                      | freetype.FT_LOAD_NO_BITMAP)
        atlas = np.frombuffer(pixels, np.uint8).reshape(height, width, 4).copy()
        alpha = atlas[..., 3]
        stats = {}
        for font in self._handles:
            spec = font if isinstance(font, FontSpec) else font.value
            handle = self._handles.get(font)
            if spec.merge or not spec.hint or handle is None:
                continue
            size = max(self.MIN_SIZE, spec.size * self.scale) * self.pixel_scale
            if size > HINT_MAX_SIZE:
                continue
            cps = _expand_ranges(spec.glyph_ranges or _UI_RANGE)
            rects = self._probe_glyph_rects(handle, cps, width, height)
            face = self._ft_face(spec.path)
            box = face.ascender - face.descender           # hhea, font units
            scale = size / box                              # == stbtt_ScaleForPixelHeight
            baseline = math.floor(face.ascender * scale + 1)  # imgui: IM_FLOOR(ascent + 1)
            face.set_char_size(0, int(round(size * face.units_per_EM / box * 64)), 72, 72)
            seen = set()
            hinted = fallback = 0
            for cp, (qx0, qy0, qx1, qy1, tx0, ty0, tx1, ty1) in rects.items():
                if (tx0, ty0) in seen:
                    continue                                # fallback-glyph repeats
                seen.add((tx0, ty0))
                if face.get_char_index(cp) == 0:
                    continue
                face.load_char(chr(cp), load_flags)
                g = face.glyph
                g.render(freetype.FT_RENDER_MODE_LCD)
                bm = g.bitmap
                rows, bw, pitch = bm.rows, bm.width, abs(bm.pitch)
                if rows == 0 or bw == 0:
                    continue
                rect_w, rect_h = tx1 - tx0, ty1 - ty0
                r0 = baseline - g.bitmap_top - int(round(qy0))
                if r0 < 0 or r0 + rows > rect_h:
                    fallback += 1                           # hinting grew it a row
                    continue
                # Subpixel column of bitmap col #0. imgui's quad x0 is in
                # THIRDS of a pixel (stb's 3x bitmap box), so place at
                # subpixel precision - rounding c0 to a whole pixel puts
                # glyphs +-1/3 px from their neighbours (uneven spacing).
                c0 = int(round(3 * (g.bitmap_left - qx0)))
                j0, j1 = max(0, -c0), min(bw, rect_w - c0)
                if j1 <= j0:
                    fallback += 1
                    continue
                raw = ctypes.string_at(bm._FT_Bitmap.buffer, rows * pitch)
                src = np.frombuffer(raw, np.uint8).reshape(rows, pitch)[:, :bw]
                alpha[ty0:ty1, tx0:tx1] = 0
                alpha[ty0 + r0:ty0 + r0 + rows, tx0 + c0 + j0:tx0 + c0 + j1] = src[:, j0:j1]
                hinted += 1
            stats[self._font_name(font)] = (hinted, fallback)
        self.hint_stats = stats
        total_h = sum(h for h, _ in stats.values())
        total_f = sum(f for _, f in stats.values())
        print(f"FontManager: FreeType-hinted {total_h} glyphs across {len(stats)} fonts "
              f"({total_f} kept stb bitmaps)")
        end_time = time.time()
        print(f"FontManager: hinting pass took {end_time - start_time:.3f} s")
        print(f"wall time {end_time}")
        return atlas.tobytes()
