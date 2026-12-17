"""Shared controls for the comparison and the original studio scenes."""
from contextlib import nullcontext
from dataclasses import dataclass, field, fields

import style_scenes as scene
from style_studio import Mode, Scope, controls


@dataclass
class Text:
    font_size: int = 0
    weight: int = 0
    font: str = "Inter"
    mode: Mode = Mode.Offset


@dataclass
class Fill:
    background: tuple = (0.035, 0.095, 0.14)
    alpha: float = 0.0
    mode: Mode = Mode.Offset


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
class Effects:
    gloss: float = 0.0
    rim: float = 0.0
    tint: tuple = (0.16, 0.82, 1.15)
    width: float = 2.0
    shadow: float = 0.0
    blur: float = 8.0
    drop: float = 4.0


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
    effects: Effects = field(default_factory=Effects)
    rules: Rules = field(default_factory=Rules)

    def style(self):
        return scene.layer(studio_values(self)) if self.enabled else nullcontext()


# Keep existing editable scenes and saved controls using the studio's original labels.
LABELS = controls(True)


def studio_values(layer, labels=LABELS):
    result = {}
    for label, group in labels.items():
        value = getattr(layer, label.lower().replace(" ", "_"))
        result[label] = studio_values(value, group) if isinstance(group, dict) else value
    return result


def migrate(layer, saved):
    for label, value in saved.items():
        key = label.lower().replace(" ", "_")
        if isinstance(value, dict):
            migrate(getattr(layer, key), value)
        else:
            setattr(layer, key, value)


class Look:
    @classmethod
    def layers(cls):
        return Overlay(*(getattr(cls, f.name) for f in fields(Overlay))), cls.overlay

    @classmethod
    def apply(cls, base, overlay):
        for key, value in vars(base).items():
            setattr(cls, key, value)
        cls.overlay = overlay
        # A scoped rule can remove previously set attributes from the whole view.
        props = scene.properties(studio_values(base))
        for key in ("font_size", "weight", "font", "background", "radius", "outline",
                    "margin", "level", "hierarchy", "effect", "inside"):
            setattr(cls, key, props.get(key))
