"""Desktop launcher icon discovery and decoding without GL."""

from PIL import Image
import pytest

from meltygui.model.folder_icon_model import Probe, decode_icon, folder_icon_candidates, resolve_icon


def png(path, color='red', size=(24, 16)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGBA', size, color).save(path)
    return path


def desktop(folder, icon, name='app.desktop', extra=''):
    path = folder / name
    path.write_text(f'[Desktop Entry]\nType=Application\nName=Example\nIcon={icon}\n{extra}')
    return path


@pytest.fixture
def theme_env(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'data'))
    monkeypatch.setenv('XDG_DATA_DIRS', str(tmp_path / 'system'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    return tmp_path / 'data/icons'


def test_absolute_icon_prefers_matching_desktop_and_keeps_aspect(tmp_path):
    folder = tmp_path / 'app'
    folder.mkdir()
    desktop(folder, png(tmp_path / 'other.png', 'blue'), 'aaa.desktop')
    chosen = png(tmp_path / 'chosen.png', size=(128, 64))
    desktop(folder, chosen, 'app.desktop')
    probe = Probe()
    (entry, _value, path), *_ = folder_icon_candidates(folder, probe)
    assert entry.name == 'app.desktop' and path == chosen
    pixels = decode_icon(path)
    assert pixels.path == chosen
    assert (pixels.width, pixels.height) == (64, 32)
    assert chosen in probe.dependencies and folder in probe.dependencies


def test_relative_icon_and_desktop_escaping(tmp_path):
    image = png(tmp_path / 'art/my icon.png')
    desktop(tmp_path, r'art/my\sicon.png')
    assert [path for *_, path in folder_icon_candidates(tmp_path, Probe())] == [image]


def test_broken_hidden_and_non_application_entries_fall_through(tmp_path):
    (tmp_path / 'a.desktop').write_text('not a desktop file')
    desktop(tmp_path, '/missing/icon.png', 'b.desktop')
    broken = tmp_path / 'broken.png'
    broken.write_text('invalid image')
    desktop(tmp_path, broken, 'c.desktop')
    image = png(tmp_path / 'valid.png')
    desktop(tmp_path, image, 'd.desktop', 'Hidden=true\n')
    (tmp_path / 'e.desktop').write_text(f'[Desktop Entry]\nType=Link\nIcon={image}\n')
    found = [(entry.name, path) for entry, _value, path in folder_icon_candidates(tmp_path, Probe())]
    assert found == [('b.desktop', None), ('c.desktop', broken)]
    with pytest.raises(OSError):
        decode_icon(broken)
    desktop(tmp_path, image, 'f.desktop')
    assert [path for *_, path in folder_icon_candidates(tmp_path, Probe())][-1] == image


def test_named_icon_inherits_theme_and_falls_back_to_hicolor(tmp_path, theme_env):
    config = tmp_path / 'config/gtk-3.0'
    config.mkdir(parents=True)
    (config / 'settings.ini').write_text('[Settings]\ngtk-icon-theme-name=Example\n')
    for name, extra in [('Example', 'Inherits=Parent\n'), ('Parent', ''), ('hicolor', '')]:
        root = theme_env / name
        root.mkdir(parents=True)
        (root / 'index.theme').write_text(
            '[Icon Theme]\nDirectories=64x64/apps\n' + extra +
            '[64x64/apps]\nSize=64\nType=Fixed\n')
    inherited = png(theme_env / 'Parent/64x64/apps/sample.png')
    fallback = png(theme_env / 'hicolor/64x64/apps/fallback.png')
    assert resolve_icon('sample', tmp_path, Probe()) == inherited
    assert resolve_icon('fallback', tmp_path, Probe()) == fallback
    assert resolve_icon('missing', tmp_path, Probe()) is None


def test_svg_icon(tmp_path):
    import shutil
    if shutil.which('gdk-pixbuf-thumbnailer') is None:
        pytest.skip('System SVG decoder unavailable')
    icon = tmp_path / 'icon.svg'
    icon.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="12">'
                    '<rect width="24" height="12" fill="green"/></svg>')
    desktop(tmp_path, icon)
    (_entry, _value, path), = folder_icon_candidates(tmp_path, Probe())
    pixels = decode_icon(path)
    assert pixels is not None
    assert pixels.width == 2 * pixels.height
