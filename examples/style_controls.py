"""Shared controls for the two layers of a preset."""
from contextlib import nullcontext
from dataclasses import dataclass, field, fields, replace
from enum import Enum

import style_scenes as scene

from meltygui import effects as shaders, style
from meltygui.core.styling.relative_style import colours
from meltygui.hdr_color import linear_to_srgb, srgb_to_linear

Mode = Enum("Mode", "Offset Relative Flat")
ColorMode = Enum("ColorMode", "Inherit Offset Flat")
Scope = Enum("Scope", "All Fields Numbers Collections Buttons")


@dataclass
class Text:
    font_size: int = 0
    weight: int = 0
    font: str = "Inter"
    mode: Mode = Mode.Offset
    color_mode: ColorMode = ColorMode.Inherit
    font_color: tuple = (.5, .5, .5)

    def ink(self):
        if self.color_mode is ColorMode.Inherit:
            return None
        if self.color_mode is ColorMode.Flat:
            color = self.font_color
            return lambda: color
        return self.font_color


@dataclass
class Fill:
    background: tuple = (0.035, 0.095, 0.14)
    alpha: float = 0.0
    mode: Mode = Mode.Offset
    brightness: float = 0.0
    saturation: float = 0.0

    def adjust(self, background, level):
        if not self.brightness and not self.saturation:
            return background
        # Keep the gain within the exponent range of a float channel.
        gain = 2.0 ** min(self.brightness, 128.0)
        chroma = 1.0 + self.saturation

        def tone(rgba):
            # Background rules use Rec. 2020 primaries with the extended sRGB curve.
            r, g, b = map(srgb_to_linear, rgba[:3])
            y = .2627 * r + .6780 * g + .0593 * b
            rgb = (linear_to_srgb(gain * (y + chroma * (c - y))) for c in (r, g, b))
            return (*rgb, rgba[3])

        # Resolve stops before adjusting. Offset uses the incoming fill once,
        # whereas Relative follows the already adjusted parent.
        if isinstance(background, list):
            palette = colours(background, level)
            return lambda parent, delta, depth, _written: tone(palette(parent, delta, depth, _written))
        if self.mode is Mode.Flat:
            fixed = tone(background())
            return lambda: fixed
        if self.mode is Mode.Relative:
            return lambda parent, delta: tone(background(parent, delta))
        return lambda _written: tone(_written + background)


@dataclass
class Corners:
    top_left: int = 0
    top_right: int = 0
    bottom_right: int = 0
    bottom_left: int = 0


@dataclass
class Shape:
    radius: int = 5
    outline: float = 0.0
    mode: Mode = Mode.Offset
    corners: Corners = field(default_factory=Corners)


@dataclass
class Sides:
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0


@dataclass
class Spacing:
    margin: int = 0
    mode: Mode = Mode.Offset
    sides: Sides = field(default_factory=Sides)


@dataclass
class Lens:
    enabled: bool = False
    blur: float = 8.0
    frost: float = 0.1
    bend: float = 16.0
    bevel: float = 24.0
    zoom: float = 1.0
    shine: float = 0.3

    def effect(self):
        return shaders.glass(blur=self.blur, frost=self.frost, bend=self.bend,
                             bevel=self.bevel, zoom=self.zoom, shine=self.shine)


@dataclass
class Effects:
    gloss: float = 0.0
    rim: float = 0.0
    tint: tuple = (0.16, 0.82, 1.15)
    width: float = 2.0
    shadow: float = 0.0
    blur: float = 8.0
    drop: float = 4.0
    shift: float = 0.0
    shadow_tint: tuple = (0., 0., 0.)
    reach: float = 0.0
    backdrop_blur: float = 0.0
    blur_last: bool = False

    def shade(self, strength):
        reach = self.reach or (max(abs(self.shift), abs(self.drop)) + abs(self.blur))
        return shaders.shadow(offset=(self.shift, self.drop), tint=self.shadow_tint,
                              strength=strength, blur=self.blur, reach=max(0., reach))

    def stack(self, glass):
        stages = [glass.effect()] if glass.enabled else []
        if self.backdrop_blur:
            stages.insert(len(stages) if self.blur_last else 0, shaders.blur(radius=self.backdrop_blur))
        if self.shadow:
            stages.insert(0, self.shade(self.shadow))
        return stages


@dataclass
class Rules:
    inside: Scope = Scope.All
    checkboxes: bool = False
    hierarchy: bool = False
    use_stops: bool = False
    level: float = 0.0
    inner_size: int = -1
    inner_color: tuple = (0.04, 0.03, 0.08)


@dataclass
class Overlay:
    enabled: bool = False
    text: Text = field(default_factory=lambda: Text(font=""))
    fill: Fill = field(default_factory=lambda: Fill((0.0, 0.0, 0.0)))
    shape: Shape = field(default_factory=lambda: Shape(radius=0))
    spacing: Spacing = field(default_factory=Spacing)
    glass: Lens = field(default_factory=Lens)
    effects: Effects = field(default_factory=Effects)
    rules: Rules = field(default_factory=Rules)

    def style(self, base=None):
        if not self.enabled:
            return nullcontext()
        # A finishing effect such as gloss replaces the effect list. Carry the
        # underlying lens into that list unless this layer supplies its own.
        layer = self
        if (base and base.enabled and base.glass.enabled and not self.glass.enabled
                and not self.effects.backdrop_blur and self.rules.inside == base.rules.inside
                and (self.effects.gloss or self.effects.rim or self.effects.shadow)):
            layer = replace(self, glass=base.glass)
        return style(**scene.properties(layer))


class Look:
    @classmethod
    def base(cls):
        return Overlay(**{f.name: getattr(cls, f.name) for f in fields(Overlay)})

    @classmethod
    def prepare(cls):
        # A scoped rule can remove a property from the whole view.
        props = scene.properties(cls)
        for key in ("font_size", "weight", "font", "font_color", "background", "radius", "outline",
                    "margin", "level", "hierarchy", "effect", "inside"):
            setattr(cls, key, props.get(key))
