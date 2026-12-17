"""The comparison's editable presets. Drag a field or edit it here."""
from contextlib import nullcontext

from style_controls import (
    Corners,
    Effects,
    Fill,
    Look,
    Mode,
    Overlay,
    Rules,
    Shape,
    Sides,
    Spacing,
    Text,
)
from style_studio import Scope  # noqa: F401 - saved Rules may reference Scope

from meltygui import save, style


@save(to_code=True)
class Studio(Look):
    enabled = True
    text = Text()
    fill = Fill()
    shape = Shape()
    spacing = Spacing()
    effects = Effects(gloss=0.025)
    rules = Rules()
    overlay = Overlay()


@save(to_code=True)
class Compact(Look):
    enabled = True
    text = Text(font_size=-3,
                font="JetBrains Mono")
    fill = Fill((0.04, 0.04, 0.05))
    shape = Shape(radius=1, outline=1.0,
                  mode=Mode.Flat)
    spacing = Spacing(margin=-1)
    effects = Effects()
    rules = Rules()
    overlay = Overlay()


@save(to_code=True)
class Glow(Look):
    enabled = True
    text = Text()
    fill = Fill((0.10, 0.025, 0.17))
    shape = Shape(radius=13)
    spacing = Spacing()
    effects = Effects(
        gloss=0.09, rim=0.38, width=3.0,
        tint=(0.78, 0.23, 1.22)
    )
    rules = Rules()
    overlay = Overlay()


@save(to_code=True)
class Layered(Look):
    enabled = True
    text = Text()
    fill = Fill((0.06, 0.29, 0.27),
                mode=Mode.Flat)
    shape = Shape(radius=18, outline=1.0,
                  mode=Mode.Flat)
    spacing = Spacing()
    effects = Effects(gloss=0.025)
    rules = Rules()
    overlay = Overlay(
        enabled=True,
        fill=Fill((0.045, 0.025, 0.06),
                  mode=Mode.Relative),
        shape=Shape(radius=-2,
                    mode=Mode.Relative)
    )


@save(to_code=True)
class Dusk(Look):
    enabled = True
    text = Text(weight=41)
    fill = Fill(
        (0.216, 0.208, 0.294),
        alpha=1.08, mode=Mode.Relative
    )
    shape = Shape(
        radius=5,
        corners=Corners(9, 21, 12, 13)
    )
    spacing = Spacing(
        sides=Sides(8, 0, 4, 4)
    )
    effects = Effects(
        gloss=0.005, rim=-0.1, width=2.96126,
        tint=(0.322, 0.361, 0.408),
        shadow=0.26, blur=0.3, drop=6.96
    )
    rules = Rules(
        level=0.42, inner_size=0,
        inner_color=(0.427, 0.427, 0.49)
    )
    overlay = Overlay()


styles = {
    Studio: style(Studio),
    Compact: style(Compact),
    Glow: style(Glow),
    Layered: style(Layered),
    Dusk: style(Dusk)
}


def render(view, value, preset):
    base = styles[preset]
    if not preset.enabled:
        base = nullcontext()
    with base, preset.overlay.style():
        view(value)
