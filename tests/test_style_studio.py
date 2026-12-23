"""Exercise the standalone studio with a private copy of its source."""
import shutil
import subprocess
import sys
from pathlib import Path


def test_studio_edits_its_own_nested_presets(tmp_path):
    path = Path(__file__).resolve().parents[1] / "examples/style_studio.py"
    shutil.copyfile(path, tmp_path / path.name)
    subprocess.run([sys.executable, "-c", """
from meltygui import effects, embedded_imports
from meltygui.model.source_file_model import flush
with embedded_imports():
    from style_studio import STYLE_SOURCE, StylePresets

original = effects.glass.values['blur']
STYLE_SOURCE['Glass']['effect']['blur'] = 21.75
STYLE_SOURCE['Ours']['margin'] = 11
assert StylePresets.Glass.effect.values['blur'] == (21.75,)
assert StylePresets.Ours.margin == 11
assert effects.glass.values['blur'] == original
flush()
"""], cwd=tmp_path, check=True)
    saved = (tmp_path / path.name).read_text()
    assert "blur=21.75" in saved
    assert "margin = 11" in saved
