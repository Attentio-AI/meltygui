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
