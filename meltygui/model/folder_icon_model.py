"""Desktop-entry artwork for a folder (the iOS app icon) and icon decoding into owned textures (titlebar buttons)."""
import configparser
import io
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

from PIL import Image
from meltygui.core.graphics import desktop_gl as GL
from meltygui.model.texture_model import TextureId, upload_native_rgba
from meltygui.core.graphics.gl_state import GLTexture, tight_unpack


ICON_SIZE = 64  # Decode small previews; never upload full application artwork for an 18px row.


def stamp(path):
    try:
        value = path.stat()
        return value.st_mtime_ns, value.st_size, value.st_mode
    except OSError:
        return None


class Probe:
    def __init__(self):
        self.dependencies = {}

    def exists(self, path):
        value = stamp(path)
        if value is not None:
            self.dependencies[path] = value
            return True
        # Missing candidates share their nearest existing ancestor's generation.
        # This also notices newly created icon/theme subdirectories without
        # retaining thousands of negative filename probes in each row's cache.
        parent = path.parent
        while parent != parent.parent:
            value = stamp(parent)
            if value is not None:
                self.dependencies[parent] = value
                break
            parent = parent.parent
        return False

    def config(self, path):
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.optionxform = str
        if self.exists(path):
            try:
                with path.open(encoding='utf-8-sig') as source:
                    parser.read_string(source.read(262144))
            except (OSError, UnicodeError, configparser.Error):
                return configparser.ConfigParser(interpolation=None)
        return parser


def icon_roots():
    data_home = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    data_dirs = [Path(p) for p in os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':') if p]
    return [Path.home() / '.icons', data_home / 'icons', *(p / 'icons' for p in data_dirs)], data_dirs


def resolve_icon(value, folder, probe, size=ICON_SIZE):
    """Absolute/project-relative artwork, then the desktop's theme and fallbacks."""
    value = re.sub(r'\\([sntr\\])', lambda m: {'s': ' ', 'n': '\n', 't': '\t', 'r': '\r', '\\': '\\'}[m[1]], value)
    path = Path(value)
    if path.is_absolute() or '/' in value:
        path = path if path.is_absolute() else folder / path
        if probe.exists(path):
            return path
        # Launchers commonly contain absolute paths from the original checkout.
        # Keep in-project artwork portable when that checkout moves to a Mac.
        if path.is_absolute() and folder.name in path.parts[:-1]:
            index = max(i for i, part in enumerate(path.parts[:-1]) if part == folder.name)
            local = folder.joinpath(*path.parts[index + 1:])
            if probe.exists(local):
                return local
        return None
    if path.suffix and probe.exists(folder / path):
        return folder / path
    roots, data_dirs = icon_roots()
    config_home = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config'))
    settings = probe.config(config_home / 'gtk-3.0/settings.ini')
    theme = settings.get('Settings', 'gtk-icon-theme-name', fallback='Adwaita')
    names = [value] if path.suffix.lower() in ('.png', '.svg', '.xpm') else [value + ext for ext in ('.png', '.svg', '.xpm')]
    visited = set()

    def in_theme(name):
        if not name or name in visited or '/' in name or name in ('.', '..'):
            return None
        visited.add(name)
        index = None
        for root in roots:
            candidate = probe.config(root / name / 'index.theme')
            if candidate.has_section('Icon Theme'):
                index = candidate
                break
        if index is None:
            return None
        directories = index.get('Icon Theme', 'Directories', fallback='').split(',')
        directories += index.get('Icon Theme', 'ScaledDirectories', fallback='').split(',')

        def distance(directory):
            try:
                nominal = index.getint(directory, 'Size', fallback=size)
                scale = index.getint(directory, 'Scale', fallback=1)
                kind = index.get(directory, 'Type', fallback='Threshold')
                low = index.getint(directory, 'MinSize', fallback=nominal) if kind == 'Scalable' else nominal
                high = index.getint(directory, 'MaxSize', fallback=nominal) if kind == 'Scalable' else nominal
                if kind == 'Threshold':
                    threshold = index.getint(directory, 'Threshold', fallback=2)
                    low, high = nominal - threshold, nominal + threshold
                return max(low * scale - size, size - high * scale, 0)
            except ValueError:
                return 100000

        directories = dict.fromkeys(d.strip() for d in directories if d.strip())
        for directory in sorted(directories, key=distance):
            if Path(directory).is_absolute() or '..' in Path(directory).parts:
                continue
            for root in roots:
                for filename in names:
                    candidate = root / name / directory / filename
                    if probe.exists(candidate):
                        return candidate
        for parent in index.get('Icon Theme', 'Inherits', fallback='').split(','):
            result = in_theme(parent.strip())
            if result is not None:
                return result
        return None

    for name in (theme, 'hicolor'):
        result = in_theme(name)
        if result is not None:
            return result
    for root in [*roots, *(p / 'pixmaps' for p in data_dirs)]:
        for filename in names:
            candidate = root / filename
            if probe.exists(candidate):
                return candidate
    return None


@dataclass
class IconPixels:
    path: Path
    width: int
    height: int
    data: bytes
    format: str = 'rgba8srgb'


def hdr_icon_pixels(path, size, rgb, alpha, tag):
    """Resize HDR or wide-gamut artwork in premultiplied linear light, retaining HDR and gamut.
    `tag` is what the file says its colour is (image_load.tagged)."""
    import numpy as np
    from meltygui.image_load import to_linear

    # PQ artwork uses the BT.2408 203-nit reference, like our image viewer.
    linear, _ = to_linear(rgb, *tag, 203)
    opacity = (np.ones(rgb.shape[:2], dtype=np.float32) if alpha is None else
               alpha.astype(np.float32) / np.iinfo(alpha.dtype).max)
    rgba = np.concatenate((linear * opacity[..., None], opacity[..., None]), axis=-1)
    height, width = opacity.shape
    scale = min(1, size / max(width, height))
    target = max(1, round(width * scale)), max(1, round(height * scale))
    if target != (width, height):
        # Positive area weights preserve radiance and avoid Lanczos ringing
        # exploding when unpremultiplying a nearly transparent HDR edge.
        rgba = np.stack([np.asarray(Image.fromarray(rgba[..., channel]).resize(
            target, Image.Resampling.BOX)) for channel in range(4)], axis=-1)
    opacity = np.clip(rgba[..., 3:4], 0, 1)
    # Mesh blending consumes straight alpha. Do not clamp signed scRGB or HDR.
    rgba[..., :3] = np.divide(rgba[..., :3], opacity, out=np.zeros_like(rgba[..., :3]),
                              where=opacity > 1e-6)
    rgba[..., 3:4] = opacity
    return IconPixels(path, *target, rgba.astype(np.float16).tobytes(), 'rgba16f')


def decode_icon(path, size=ICON_SIZE):
    """CPU only. GdkPixbuf supplies SVG support without starting a GUI or shell."""
    def pixels(source):
        from meltygui.image_load import plain, read_png16, tagged
        data = source.read_bytes()
        with Image.open(io.BytesIO(data)) as image:
            # Anything but ordinary sRGB (PQ, HLG, Display P3, Rec. 2020) is kept as float light.
            tag = tagged(data[:65536], image.info.get('icc_profile'))
            if not plain(*tag):
                import numpy as np
                if data[:8] == b'\x89PNG\r\n\x1a\n' and data[24] == 16:
                    try:
                        rgb, alpha, _ = read_png16(None, data)
                        return hdr_icon_pixels(path, size, rgb, alpha, tag)
                    except ValueError:
                        pass    # grey or interlaced: Pillow's 8 bits
                rgba = np.asarray(image.convert('RGBA'))
                return hdr_icon_pixels(path, size, rgba[..., :3], rgba[..., 3], tag)
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            image = image.convert('RGBA')
            return IconPixels(path, image.width, image.height, image.tobytes())
    if path.suffix.lower() != '.svg':
        return pixels(path)
    executable = shutil.which('gdk-pixbuf-thumbnailer')
    if executable is None:
        raise ValueError('SVG icon decoder is unavailable')
    with tempfile.TemporaryDirectory(prefix='melty-folder-icon-') as directory:
        output = Path(directory) / 'icon.png'
        subprocess.run([str(Path(executable).resolve()), '-s', str(size), str(path), str(output)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       close_fds=False, timeout=5)
        return pixels(output)


def folder_icon_candidates(folder, probe, size=ICON_SIZE):
    """Share launcher selection with packaging without decoding through an 8-bit preview."""
    probe.exists(folder)
    try:
        entries = sorted(folder.glob('*.desktop'), key=lambda p: (p.stem != folder.name, p.name))
    except OSError:
        entries = []
    for desktop in entries:
        config = probe.config(desktop)
        if config.get('Desktop Entry', 'Type', fallback='') != 'Application':
            continue
        if config.get('Desktop Entry', 'Hidden', fallback='false').lower() == 'true':
            continue
        value = config.get('Desktop Entry', 'Icon', fallback='').strip()
        if not value:
            continue
        path = resolve_icon(value, folder, probe, size)
        if path is None and Path(value).is_absolute():
            # The project can also be renamed when copied to the build Mac.
            # Rebase only against an explicit launcher path whose executable
            # exists in this project, never an arbitrary matching suffix.
            try:
                command = shlex.split(config.get('Desktop Entry', 'Exec', fallback=''))
                executable = Path(command[0]) if command else None
                if executable is not None and executable.is_absolute() and probe.exists(folder / executable.name):
                    relative = Path(value).relative_to(executable.parent)
                    path = resolve_icon('./' + str(relative), folder, probe, size)
            except ValueError:
                pass
        yield desktop, value, path


class FolderIconTexture(TextureId):
    def __init__(self, pixels):
        super().__init__(0x0DE1)  # GL_TEXTURE_2D metadata; allocation waits for the active renderer
        self.pixels = pixels

    def _upload(self, state):
        def create():
            hdr = self.pixels.format == 'rgba16f'
            internal = GL.GL_RGBA16F if hdr else GL.GL_SRGB8_ALPHA8
            pixel_type = GL.GL_HALF_FLOAT if hdr else GL.GL_UNSIGNED_BYTE
            previous = int(GL.glGetIntegerv(GL.GL_TEXTURE_BINDING_2D))
            texture = int(GL.glGenTextures(1))
            try:
                GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
                with tight_unpack():
                    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, internal,
                                    self.pixels.width, self.pixels.height, 0,
                                    GL.GL_RGBA, pixel_type, self.pixels.data)
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
                return GLTexture(texture, GL.GL_TEXTURE_2D,
                                 (self.pixels.height, self.pixels.width), internal)
            except Exception:
                GL.glDeleteTextures([texture])
                raise
            finally:
                GL.glBindTexture(GL.GL_TEXTURE_2D, previous)
        return state.get('icon', create, lambda texture: GL.glDeleteTextures([texture.texture_id]))

    def _upload_native(self, state, renderer):
        from types import SimpleNamespace

        def create():
            return SimpleNamespace(texture_id=upload_native_rgba(
                renderer, self.pixels.width, self.pixels.height, self.pixels.data, self.pixels.format))

        return state.get('icon', create, lambda texture: renderer.delete_texture(texture.texture_id))
