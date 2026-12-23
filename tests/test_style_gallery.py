"""Run the actual Style Studio editor against private files."""
from pathlib import Path
import shutil
import subprocess
import sys


def studio(tmp_path, code):
    examples = Path(__file__).resolve().parents[1] / "examples"
    tmp_path = tmp_path / "examples"
    tmp_path.mkdir()
    for path in examples.glob("style_*.py"):
        shutil.copyfile(path, tmp_path / path.name)
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_fill_adjustments_respect_modes_stops_and_alpha(tmp_path):
    studio(tmp_path, """
from math import isclose
from meltygui import imgui, style
from meltygui.hdr_color import srgb_to_linear
from style_controls import Fill, Mode, Overlay
from style_scenes import properties

def adjust(mode, brightness, saturation, stops=False):
    layer = Overlay(fill=Fill((0., 0., 0.), -.2, mode, brightness, saturation))
    layer.rules.use_stops = stops
    layer.rules.inner_color = (0., 0., 0.)
    layer.rules.level = .5
    return style(**properties(layer)).background

color = imgui.StyleValue((-0.2, 0.4, 1.5, 0.9))
bright = adjust(Mode.Offset, 1., 0.)(color)
assert all(isclose(srgb_to_linear(b), 2 * srgb_to_linear(c)) for b, c in zip(bright[:3], color[:3]))
assert isclose(bright[3], .7)
grey = adjust(Mode.Relative, -1., -1.)(color, imgui.StyleValue((0., 0., 0., 0.)))
assert grey[0] == grey[1] == grey[2] and isclose(grey[3], .7)
luma = sum(k * srgb_to_linear(c) for k, c in zip((.2627, .6780, .0593), color))
assert isclose(srgb_to_linear(grey[0]), .5 * luma)
flat = Fill((-.2, .4, 1.5), -.2, Mode.Flat, saturation=1.)
boost = properties(Overlay(fill=flat))["background"]()
assert boost[0] < -.2 and boost[2] > 1.5 and boost[3] == .8
assert Fill().adjust(color, 0) is color
stop = adjust(Mode.Offset, 0., -1., True)(color, color, 0, color)
assert stop[0] == stop[1] == stop[2] and isclose(stop[3], .8)
""")


def test_fill_controls_upgrade_saved_scenes_and_round_trip_both_layers(tmp_path):
    studio(tmp_path, """
from style_studio import Desk, Studio, LAB, editable, scene, PRESETS, defaults
LAB.mkdir(parents=True)
saved = editable(scene)
saved.text = saved.text.replace("background=fill.adjust(background, rules.level),",
                                "background=background,") + "\\n# local scene edit\\n"
s = Studio()
assert not s.problem, s.problem
assert saved.text.endswith("# local scene edit\\n")
assert "fill.adjust(" in saved.text
for name in PRESETS:
    Desk.preset = name
    s.select()
    base, overlay = s.controls["Base"], s.controls["Overlay"]
    original = base.fill.background
    base.fill.brightness = 1.
    overlay.fill.saturation = -.75
    s.change()
    s.apply()
    assert s.look.fill.background == original
    assert s.look.fill.brightness == 1. and s.look.overlay.fill.saturation == -.75
    s.reset()
    assert s.look.base() == getattr(defaults, name).base()
    assert s.look.overlay == getattr(defaults, name).overlay
""")


def test_font_color_upgrades_saved_layers_and_resets(tmp_path):
    studio(tmp_path, """
from style_studio import Desk, Studio, LAB, editable, scene, PRESETS, defaults
LAB.mkdir(parents=True)
saved = editable(scene)
saved.text = saved.text.replace("        font_color=text.ink(),\\n", "") + "\\n# local edit\\n"
presets = editable(defaults)
presets.text = presets.text.replace("    ColorMode,  # noqa: F401 - used by saved text colors\\n", "")
s = Studio()
from style_controls import ColorMode
from unittest.mock import patch
assert not s.problem, s.problem
assert saved.text.endswith("# local edit\\n")
# The editor can request a fresh reading before the first control edit.
s.presets.file.ask(now=True)
s.presets.file.land()
with patch("meltygui.model.source_file_model.framing", return_value=True):
    s.controls["Base"].text.color_mode = ColorMode.Flat
    s.update()
    assert not s.problem, s.problem
    assert s.look.text.color_mode is ColorMode.Flat
s.reset()
for name in PRESETS:
    Desk.preset = name
    s.select()
    base, overlay = s.controls["Base"], s.controls["Overlay"]
    assert base.text.ink() is None and overlay.text.ink() is None
    base.text.font_color = (-.2, .4, 1.25)
    overlay.text.color_mode = ColorMode.Flat
    s.update()
    assert base.text.color_mode is ColorMode.Offset
    s.apply()
    assert s.look.text.ink() == (-.2, .4, 1.25)
    assert s.look.overlay.text.ink()() == (.5, .5, .5)
    assert scene.properties(s.look)["font_color"] == (-.2, .4, 1.25)
    s.reset()
    assert s.look.text.ink() is None and s.look.overlay.text.ink() is None
""")


def test_overlay_gloss_keeps_base_glass(tmp_path):
    studio(tmp_path, """
from meltygui import imgui
imgui.create_context()
from style_studio import Desk, Studio
Desk.preset = "Glass"
s = Studio()
overlay = s.controls["Overlay"]
overlay.enabled = True
overlay.effects.gloss = .1
s.change()
from style_controls import shaders
from style_controls import Overlay
from unittest.mock import patch
styles = []
original = Overlay.style
def capture(self, *args):
    value = original(self, *args)
    styles.extend(value.effect.effects)
    return value
with patch.object(Overlay, "style", capture):
    s.module.render(lambda data: None, None, s.look)
assert shaders.glass.body in [effect.body for effect in styles]
""")


def test_all_presets_share_lens_edits_and_reset(tmp_path):
    studio(tmp_path, """
from style_studio import Desk, Studio, PRESETS, MATERIALS, defaults
from meltygui import effects
s = Studio()
assert not s.problem
assert set(MATERIALS) <= set(PRESETS)
for name in PRESETS:
    Desk.preset = name
    s.select()
    for key, zoom in (("Base", 2.5), ("Overlay", 3.5)):
        layer = s.controls[key]
        layer.enabled = layer.glass.enabled = True
        layer.glass.zoom = zoom
    s.change()
    s.apply()
    assert s.look.glass.zoom == 2.5 and s.look.overlay.glass.zoom == 3.5
    s.reset()
    assert s.look.base() == getattr(defaults, name).base()
    assert s.look.overlay == getattr(defaults, name).overlay
assert effects.glass.values["zoom"] == (1.,)
""")


def test_gallery_migrates_tuned_stack_without_replacing_edits(tmp_path):
    studio(tmp_path, """
from style_studio import Desk, Studio, LAB, editable, effects, defaults, scene, upgrade, style_controls
LAB.mkdir(parents=True)
saved = editable(defaults)
old = saved.text.split('@save(to_code=True)\\nclass Glass(')[0]
old = old.replace('    Lens,\\n', '').replace('    glass = Lens()\\n', '')
old = old.replace('font_size=-3', 'font_size=-9')
saved.text = old + 'styles = {\\n    Compact: style(Compact)\\n}\\n'
source = editable(effects)
source.tree['glass']['zoom'] = 1.25
source.tree['shadow']['strength'] = -.4
source.tree['blur']['radius'] = 19.
Desk.section, Desk.gallery_view = "Gallery", "Sample"
Desk.stack = ["shadow", "blur", "glass"]
s = Studio()
assert not s.problem, s.problem
assert Desk.preset == "Glass" and Desk.view == "Gallery"
assert s.module.Compact.text.font_size == -9
assert s.look.glass.zoom == 1.25
assert s.look.effects.shadow == -.4 and s.look.effects.backdrop_blur == 19.
assert not s.look.effects.blur_last
before = saved.text
upgrade(saved, s.scenes, style_controls.shaders)
assert saved.text == before
""")


def test_shader_edits_and_invalid_source(tmp_path):
    studio(tmp_path, """
from style_studio import Desk, Studio, style_controls
s = Studio()
Desk.section = "Shaders"
s.shaders.text = s.shaders.text.replace("return behind(p, radius);", "return color;")
s.apply()
library = style_controls.shaders
assert library.blur.body == "return color;"
s.shaders.text += "\\nblur = "
try:
    s.apply()
except SyntaxError:
    pass
else:
    raise AssertionError("Incomplete shader source was accepted")
assert style_controls.shaders is library
""")
