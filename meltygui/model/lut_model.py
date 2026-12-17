"""Editable palette dictionaries and integer-like LUT texture values."""
import bisect
import math
import weakref

from meltygui.model.texture_model import TextureId


class Lut(str):
    """A LUT NAME that is still a str everywhere it matters (dict keys,
    comparisons, GLSL host lookups) but carries its own TYPE, so meltygui routes
    it to its own renderer — a dropdown of the available LUTs rather than a
    text field. Same contract as TensorDim: the renderer must return
    Lut(...) or the first edit stores a plain str and the row falls back to
    the generic str renderer."""

    __slots__ = ()

    def __repr__(self):
        return f"Lut({str(self)!r})"


def _bake_lut(fn, n=256, clamp=True):
    """Sample fn(v ∈ [0,1]) → (r, g, b) into the flat-list LUT shape.
    Entries are EXTENDED sRGB (hdr_color.py): `clamp=False` keeps values
    past [0, 1] — above 1 is brighter than the desktop's white, negative is
    outside the sRGB gamut (P3) — for a table that is HDR on its own."""
    out = []
    for i in range(n):
        rgb = fn(i / (n - 1))
        if clamp:
            rgb = (min(1.0, max(0.0, float(c))) for c in rgb)
        out += [float(c) for c in rgb]
    return out

def hdr_ramp(hue_at, peak=16.0, chroma=1.0, white_from=0.55, n=1024):
    """Build an HDR colour scale as a flat LUT list: ``n`` entries spaced
    UNIFORMLY in Oklab lightness from black to ``peak`` × the desktop's
    white, each the most saturated colour of hue ``hue_at(u)`` (u = the
    lightness fraction, 0 → 1; radians) that fits the P3 box that tall,
    times ``chroma``. That is what "a bigger LUT" means: an SDR scale
    (``hot``: black → red → yellow → white) runs the max-chroma edges of a
    box ONE white tall; this runs the same kind of path up a box ``peak``
    whites tall, so the scale has log2(peak) extra stops of distinguishable
    levels — not a brighter table, a longer one. Entries are extended sRGB,
    unclamped (P3 reaches below 0, HDR above 1).

    Whitening is a SECOND axis of information, not a side effect: past
    ``white_from`` the chroma eases to zero at the peak (smoothstep), so
    the top of the range reads as saturated → pale → white while the
    lightness keeps climbing — the box alone would keep a P3 yellow fully
    saturated to within a few percent of the peak and then snap to white,
    since a pure yellow fits a 16× box until its two channels hit 16. The
    ease also lands the scale inside what the panel can show: a 12× white
    saturated yellow is past any panel's peak and the compositor would
    desaturate it anyway (Hyprland's luminance-preserving rule)."""
    from meltygui.hdr_color import _cbrt
    from meltygui.hdr_color import linear_to_srgb
    from meltygui.hdr_color import oklab_max_chroma
    from meltygui.hdr_color import oklab_to_linear
    from meltygui.hdr_color import SRGB_TO_P3
    peak_lightness = _cbrt(peak)
    out = []
    for i in range(n):
        u = i / (n - 1)
        lightness = u * peak_lightness
        hue = hue_at(u)
        w = min(1.0, max(0.0, (u - white_from) / (1.0 - white_from)))
        envelope = 1.0 - w * w * (3.0 - 2.0 * w)
        c = chroma * envelope * oklab_max_chroma(lightness, hue, peak, gamut=SRGB_TO_P3) if chroma else 0.0
        lin = oklab_to_linear((lightness, c * math.cos(hue), c * math.sin(hue)))
        out += [linear_to_srgb(v) for v in lin]
    return out

def _hot_hdr_hue(u):
    """`hot`'s hue path for hdr_ramp: P3 red through the lower half of the
    lightness range, turning to P3 yellow across the middle, yellow above
    (the box then whitens it toward the peak). The SDR `hot` is untouched:
    an HDR scale is its own picker entry, never a scaled SDR one, so a
    colour scale people know keeps meaning what it meant (Lukas 09-08)."""
    from meltygui.hdr_color import linear_p3_to_srgb
    from meltygui.hdr_color import oklab_hue
    # [tint=(0.95, 0.35, 0.1)]
    red_until = 0.4        # lightness fraction that stays pure red
    # [tint=(0.95, 0.75, 0.2)]
    yellow_from = 0.7      # ... and where it has fully turned yellow
    red = oklab_hue(linear_p3_to_srgb((1.0, 0.0, 0.0)))
    yellow = oklab_hue(linear_p3_to_srgb((1.0, 1.0, 0.0)))
    t = min(1.0, max(0.0, (u - red_until) / (yellow_from - red_until)))
    t = t * t * (3.0 - 2.0 * t)                      # smoothstep
    return red + (yellow - red) * t

def sdr_hue_path(fn, floor=0.03, samples=256):
    """The hue journey of an SDR scale as a ``hue_at(u)`` for hdr_ramp:
    the hue the SDR scale gives a level at lightness fraction ``u`` of ITS
    OWN Oklab lightness range, so the HDR ramp visits the same hues in the
    same order, stretched up the taller box the way `hot_hdr` stretches
    hot's red-then-yellow. That is how an SDR scale's information is kept
    and extended rather than replaced: the hue axis still says what it
    said, the lightness axis gains the HDR stops, and P3 gives each hue
    more chroma than the sRGB triangle allowed. Samples paler than
    ``floor`` chroma (black and white ends, whose hue is noise) are
    dropped and the nearest chromatic hue extends over them. Hues are
    unwrapped so a scale crossing ±180° (viridis) interpolates the short
    way round. Only lightness-ordered scales (viridis, inferno, plasma,
    magma, hot ...) belong here: a rainbow such as jet or turbo visits
    hues out of lightness order, and its HDR form would have to be a
    different design, not this one."""
    from meltygui.hdr_color import linear_to_oklab
    from meltygui.hdr_color import srgb_to_linear
    points = []
    lightness = []
    for i in range(samples):
        rgb = fn(i / (samples - 1))
        lab = linear_to_oklab(tuple(srgb_to_linear(min(1.0, max(0.0, float(c)))) for c in rgb))
        lightness.append(lab[0])
        if math.hypot(lab[1], lab[2]) >= floor:
            points.append((lab[0], math.atan2(lab[2], lab[1])))
    points.sort()
    low, high = min(lightness), max(lightness)
    fractions, hues = [], []
    for level, hue in points:
        if hues:
            hue = hues[-1] + math.remainder(hue - hues[-1], 2.0 * math.pi)
        fractions.append((level - low) / (high - low))
        hues.append(hue)

    def hue_at(u):
        if u <= fractions[0]:
            return hues[0]
        if u >= fractions[-1]:
            return hues[-1]
        j = bisect.bisect_right(fractions, u)
        f0, f1 = fractions[j - 1], fractions[j]
        t = 0.0 if f1 <= f0 else (u - f0) / (f1 - f0)
        return hues[j - 1] + (hues[j] - hues[j - 1]) * t

    return hue_at

def hdr_diverging(hue_neg, hue_pos, peak=16.0, top=0.79, chroma=1.0,
                  center=0.896, pale=0.25, n=1024):
    """A diverging HDR scale as a flat LUT list, for the `centered` param:
    the middle entry is a NEUTRAL grey of Oklab lightness ``center`` (the
    default is coolwarm's pale centre, 0.865 sRGB grey) and each arm
    climbs UNIFORMLY in lightness to ``top`` of the ``peak`` × white box,
    hue ``hue_neg`` below the centre, ``hue_pos`` above (radians). An SDR
    diverging scale spends its one white on zero and must make magnitude
    DARKER and more saturated on both sides, so the two cues fight and
    the dark ends lose sign on a dark background; here zero keeps its pale
    neutral and magnitude climbs into the HDR headroom instead — sign is
    hue, magnitude is brightness, the strongest cue the eye has, and each
    arm gets log2(peak × top³) stops rather than a fraction of one.

    Chroma is the most saturated colour of the arm's hue that fits the
    box, eased in over the first ``pale`` of each arm (smoothstep) so small
    values stay pale like coolwarm's. The arms STOP at ``top`` of the box's
    lightness rather than at its peak on purpose: the box pinches every
    hue to white at the peak, and a diverging scale whose two ends meet at
    white would lose the sign exactly where the magnitude is largest. The
    default 0.79 (8 × white) keeps both of coolwarm's hues at a third of
    their peak chroma at the ends; raise it for more stops, at the cost of
    paler ends."""
    from meltygui.hdr_color import _cbrt
    from meltygui.hdr_color import linear_to_srgb
    from meltygui.hdr_color import oklab_max_chroma
    from meltygui.hdr_color import oklab_to_linear
    from meltygui.hdr_color import SRGB_TO_P3
    end = top * _cbrt(peak)
    out = []
    for i in range(n):
        v = i / (n - 1)
        t = abs(v - 0.5) * 2.0
        hue = hue_neg if v < 0.5 else hue_pos
        lightness = center + t * (end - center)
        w = min(1.0, t / pale)
        envelope = w * w * (3.0 - 2.0 * w)
        c = chroma * envelope * oklab_max_chroma(lightness, hue, peak, gamut=SRGB_TO_P3)
        lin = oklab_to_linear((lightness, c * math.cos(hue), c * math.sin(hue)))
        out += [linear_to_srgb(x) for x in lin]
    return out

def _sdr_hue(rgb):
    """Oklab hue of an SDR colour tuple, for naming a diverging arm's hue."""
    from meltygui.hdr_color import oklab_hue
    from meltygui.hdr_color import srgb_to_linear
    return oklab_hue(tuple(srgb_to_linear(float(c)) for c in rgb))

def _poly(coeffs):
    """Per-channel polynomial in t (Horner); rows are (r, g, b) coefficients
    in ascending order — the shape of Matt Zucker's matplotlib colormap fits
    (shadertoy WlfXRN) and of Google's turbo fit."""

    def fn(t):
        r = g = b = 0.0
        for cr, cg, cb in reversed(coeffs):
            r, g, b = r * t + cr, g * t + cg, b * t + cb
        return r, g, b

    return fn

def _seismic(v):
    """Diverging blue-white-red with dark ends (matplotlib's seismic) —
    strong negative coverage: zero is white, sign maps to hue, magnitude
    to saturation/darkness. Pair with the `centered` param."""
    if v < 0.25:
        t = v / 0.25
        return (0.0, 0.0, 0.3 + 0.7 * t)
    if v < 0.5:
        t = (v - 0.25) / 0.25
        return (t, t, 1.0)
    if v < 0.75:
        t = (v - 0.5) / 0.25
        return (1.0, 1.0 - t, 1.0 - t)
    t = (v - 0.75) / 0.25
    return (1.0 - 0.5 * t, 0.0, 0.0)

def _coolwarm(v):
    """Cool-to-warm diverging ramp: blue → near-white → red."""
    if v < 0.5:
        t, a, b = v * 2.0, (0.230, 0.299, 0.754), (0.865, 0.865, 0.865)
    else:
        t, a, b = v * 2.0 - 1.0, (0.865, 0.865, 0.865), (0.706, 0.016, 0.150)
    return tuple(x + (y - x) * t for x, y in zip(a, b))

_VIRIDIS = [
    (0.2777273272234177, 0.005407344544966578, 0.3340998053353061),
    (0.1050930431085774, 1.404613529898575, 1.384590162594685),
    (-0.3308618287255563, 0.214847559468213, 0.09509516302823659),
    (-4.634230498983486, -5.799100973351585, -19.33244095627987),
    (6.228269936347081, 14.17993336680509, 56.69055260068105),
    (4.776384997670288, -13.74514537774601, -65.35303263337234),
    (-5.435455855934631, 4.645852612178535, 26.3124352495832),
]

_PLASMA = [
    (0.05873234392399702, 0.02333670892565664, 0.5433401826748754),
    (2.176514634195958, 0.2383834171260182, 0.7539604599784036),
    (-2.689460476458034, -7.455851135738909, 3.110799939717086),
    (6.130348345893603, 42.3461881477227, -28.51885465332158),
    (-11.10743619062271, -82.66631109428045, 60.13984767418263),
    (10.02306557647065, 71.41361770095349, -54.07218655560067),
    (-3.658713842777788, -22.93153465461149, 18.19190778539828),
]

_MAGMA = [
    (-0.002136485053939582, -0.000749655052795221, -0.005386127855323933),
    (0.2516605407371642, 0.6775232436837668, 2.494026599312351),
    (8.353717279216625, -3.577719514958484, 0.3144679030132573),
    (-27.66873308576866, 14.26473078096533, -13.64921318813922),
    (52.17613981234068, -27.94360607168351, 12.94416944238394),
    (-50.76852536473588, 29.04658282127291, 4.23415299384598),
    (18.65570506591883, -11.48977351997711, -5.601961508734096),
]

_INFERNO = [
    (0.0002189403691192265, 0.001651004631001012, -0.01948089843709184),
    (0.1065134194856116, 0.5639564367884091, 3.932712388889277),
    (11.60249308247187, -3.972853965665698, -15.9423941062914),
    (-41.70399613139459, 17.43639888205313, 44.35414519872813),
    (77.162935699427, -33.40235894210092, -81.80730925738993),
    (-71.31942824499214, 32.62606426397723, 73.20951985803202),
    (25.13112622477341, -12.24266895238567, -23.07032500287172),
]

_TURBO = [
    (0.13572138, 0.09140261, 0.10667330),
    (4.61539260, 2.19418839, 12.64194608),
    (-42.66032258, 4.84296658, -60.58204836),
    (132.13108234, -14.18503333, 110.36276771),
    (-152.94239396, 4.27729857, -89.90310912),
    (59.28637943, 2.82956604, 27.34824973),
]


def make_luts():
    """A fresh editable dictionary of flat RGB lists, including HDR palettes."""
    return {
        # the original custom jet, baked from the exact formula the shader uses
        "jet": _bake_lut(lambda v: (1.5 - abs(4.0 * v - 3.0),
                                    1.5 - abs(4.0 * v - 2.0),
                                    1.5 - abs(4.0 * v - 1.0))),
        "viridis": _bake_lut(_poly(_VIRIDIS)),
        "plasma": _bake_lut(_poly(_PLASMA)),
        "magma": _bake_lut(_poly(_MAGMA)),
        "inferno": _bake_lut(_poly(_INFERNO)),
        "turbo": _bake_lut(_poly(_TURBO)),
        "grey": _bake_lut(lambda v: (v, v, v)),
        "hot": _bake_lut(lambda v: (3.0 * v, 3.0 * v - 1.0, 3.0 * v - 2.0)),
        "coolwarm": _bake_lut(_coolwarm),
        "seismic": _bake_lut(_seismic),
        # ── HDR ramps get their own entries (hdr_ramp - uniform Oklab lightness
        # up a 16× box, max chroma that fits, 4 stops longer than the SDR one)
        "hot_hdr": hdr_ramp(_hot_hdr_hue, peak=16.0),
        # the same box, neutral: grey's 8 bits of tone plus four stops of
        # headroom, for radiance / counts where hue would be an invention
        "grey_hdr": hdr_ramp(lambda u: 0.0, peak=16.0, chroma=0.0),
        # the sequential scales' own hue journeys (sdr_hue_path) stretched
        # up the box: viridis' purple → blue → teal → green → yellow and
        # inferno's purple → magenta → red → orange → yellow, each at the
        # chroma P3 allows and whitening only across the top stop. (plasma
        # and magma stretch to near-duplicates of inferno: at max chroma
        # their hue paths sit within ~10° of its, so they get no entry.)
        "viridis_hdr": hdr_ramp(sdr_hue_path(_poly(_VIRIDIS)), peak=16.0),
        "inferno_hdr": hdr_ramp(sdr_hue_path(_poly(_INFERNO)), peak=16.0),
        # coolwarm's hues, with magnitude climbing into the headroom on
        # both sides of its pale centre instead of darkening (hdr_diverging)
        "coolwarm_hdr": hdr_diverging(_sdr_hue(_coolwarm(0.0)), _sdr_hue(_coolwarm(1.0))),
    }


def lut_values(luts, name):
    """Resolve a named palette from supplied data, falling back to its jet entry."""
    return luts.get(str(name), luts.get("jet", (0.0, 0.0, 0.0, 1.0, 1.0, 1.0)))


class LutTexture(TextureId):
    """A flat RGB palette that behaves as its current OpenGL texture ID.

    Assigning `colors` marks the GL texture and every CUDA copy stale; they
    re-upload on their next use. A LutPalette does that for each edit.
    """

    def __init__(self, colors):
        from OpenGL.GL import GL_TEXTURE_1D
        super().__init__(GL_TEXTURE_1D)
        self.colors = colors

    @property
    def colors(self):
        return self._colors

    @colors.setter
    def colors(self, colors):
        self._colors, self._content = colors, None

    def _rows(self):
        """(content hash, float32 (n, 3) rows), made once per edit."""
        if self._content is None:
            import numpy as np
            self._content = (hash(tuple(self._colors)),
                             np.asarray(self._colors, dtype=np.float32).reshape(-1, 3))
        return self._content

    def _upload(self, state):
        version, rows = self._rows()
        return state.texture1d('texture', rows, version=version)

    def cuda(self, device):
        """The same palette on the tensor's device, refreshed when colours change."""
        from meltygui.model.cuda_buffer_model import parameter_buffer
        version, rows = self._rows()
        return self._state().get(('cuda_lut', str(device)),
                                 lambda: parameter_buffer(rows, device), deps=version)


class _Colors(list):
    """A palette's colour list. Every edit tells the palette; copies are plain lists."""

    __slots__ = ('_palette',)

    def __setitem__(self, index, value):
        if isinstance(index, slice):
            value = list(value)
        if list.__getitem__(self, index) == value:  # views write back unchanged values every frame
            return
        list.__setitem__(self, index, value)
        self._palette._edited(self)

    def __reduce__(self):
        return list, (list(self),)


def _edit(method):
    def edit(self, *args, **kwargs):
        result = method(self, *args, **kwargs)
        self._palette._edited(self)
        return result
    edit.__name__ = method.__name__
    return edit


for _name in ('__delitem__', '__iadd__', '__imul__', 'append', 'extend', 'insert',
              'pop', 'remove', 'clear', 'sort', 'reverse'):
    setattr(_Colors, _name, _edit(getattr(list, _name)))


class LutPalette(dict):
    """An ordinary editable palette dictionary with stable texture proxies.

    An edit at any depth (`palette['jet'][0] = .5`, `palette.update(...)`)
    marks the affected proxies stale and calls the watchers. Nothing uploads
    until a proxy is used, and no host or GL work is needed to hold or edit
    the values. Lists stored in the palette are its own copies.
    """

    def __init__(self, colors=None):
        self._textures = {}
        self._callbacks = {}
        dict.__init__(self)
        for name, values in (make_luts() if colors is None else colors).items():
            dict.__setitem__(self, name, self._own(values))

    def _own(self, colors):
        if not isinstance(colors, list) or getattr(colors, '_palette', None) is self:
            return colors
        owned = _Colors(colors)
        owned._palette = self
        return owned

    def texture(self, name):
        name = str(name)
        texture = self._textures.get(name)
        if texture is None:
            texture = self._textures[name] = LutTexture(lut_values(self, name))
        return texture

    def watch(self, callback, **kwargs):
        """Call the bound method `callback(**kwargs)` after each edit, while its object lives."""
        key = (id(callback.__self__), callback.__func__)
        self._callbacks[key] = (weakref.WeakMethod(callback), kwargs)

    def _edited(self, colors=None):
        for name, texture in self._textures.items():
            current = lut_values(self, name)
            if current is colors or current is not texture.colors:
                texture.colors = current
        for key, (reference, kwargs) in list(self._callbacks.items()):
            callback = reference()
            if callback is None:
                del self._callbacks[key]
            else:
                callback(**kwargs)

    def __setitem__(self, name, colors):
        if name not in self or dict.__getitem__(self, name) is not colors:
            dict.__setitem__(self, name, self._own(colors))
            self._edited()

    def __delitem__(self, name):
        dict.__delitem__(self, name)
        self._edited()

    def update(self, *args, **kwargs):
        for name, colors in dict(*args, **kwargs).items():
            dict.__setitem__(self, name, self._own(colors))
        self._edited()

    def __ior__(self, other):
        self.update(other)
        return self

    def setdefault(self, name, default=None):
        if name not in self:
            self[name] = default
        return self[name]

    def pop(self, name, *default):
        had = name in self
        result = dict.pop(self, name, *default)
        if had:
            self._edited()
        return result

    def popitem(self):
        result = dict.popitem(self)
        self._edited()
        return result

    def clear(self):
        if self:
            dict.clear(self)
            self._edited()

    def __reduce__(self):
        return type(self), (dict(self),)
