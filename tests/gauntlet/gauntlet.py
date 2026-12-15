"""The ImGui layout gauntlet: independent Dear ImGui screens to try layout work against.

Each screen in screens/ was written by a separate author from a measured real layout
(its .json beside it), with no knowledge of Melty's layout analysis. A screen is a module:

    TITLE, SIZE       what it is, and the window it is designed for
    STATE             everything that changes at run time, plain values
    draw()            one frame, inside an open window that fills SIZE
    FONTS, IMAGES     optional: the typefaces and pictures it wants. A host that has them fills FONT and IMAGE

Look at them:   .venv/bin/python tests/gauntlet/gauntlet.py look [name ...]
Add one:        kit.py makes the folder an author works in (BRIEF.md, API.md, the target and its picture),
                check.py checks what they wrote, kit.py keep puts it in screens/. tests/test_gauntlet.py picks it up.
Measure:        readout.py runs the layout recorder and the seed finder over every screen.
"""
import copy
import ctypes
import importlib.util
import itertools
import json
import sys
import zlib
from pathlib import Path

import meltygui_imgui as imgui
import numpy as np

SCREENS = Path(__file__).parent / 'screens'
FLAGS = (imgui.WINDOW_NO_DECORATION | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SAVED_SETTINGS
         | imgui.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS)
SETTLE = 3      # frames until ImGui's own lag (scroll bars, table columns) has settled

# The typefaces a screen may name in FONTS = {name: (face, pixels[, script])}: the ones Melty ships, then the
# DejaVu family where the machine has it. A face that is not there is left out of FONT, and the screen draws
# that text in the default font. Lever: add a face here and to API.md.
SHIPPED = Path(__file__).parents[2] / 'meltygui' / 'resources'
DEJAVU = Path('/usr/share/fonts/truetype/dejavu')
FACES = {
    'sans': SHIPPED / 'dejavu/DejaVuSans.ttf', 'sans-bold': SHIPPED / 'dejavu/DejaVuSans-Bold.ttf',
    'sans-light': SHIPPED / 'dejavu/DejaVuSans-ExtraLight.ttf', 'sans-italic': DEJAVU / 'DejaVuSans-Oblique.ttf',
    'sans-condensed': DEJAVU / 'DejaVuSansCondensed.ttf', 'sans-condensed-bold': DEJAVU / 'DejaVuSansCondensed-Bold.ttf',
    'serif': DEJAVU / 'DejaVuSerif.ttf', 'serif-bold': DEJAVU / 'DejaVuSerif-Bold.ttf',
    'serif-italic': DEJAVU / 'DejaVuSerif-Italic.ttf', 'serif-bold-italic': DEJAVU / 'DejaVuSerif-BoldItalic.ttf',
    'mono': SHIPPED / 'JetBrainsMono-Regular.ttf', 'mono-bold': SHIPPED / 'jetbrains-weights/JetBrainsMono-Bold.ttf',
    'mono-light': SHIPPED / 'jetbrains-weights/JetBrainsMono-Light.ttf', 'mono-thin': SHIPPED / 'jetbrains-weights/JetBrainsMono-Thin.ttf',
    'mono-extrabold': SHIPPED / 'jetbrains-weights/JetBrainsMono-ExtraBold.ttf',
    'icons': SHIPPED / 'fontawesome-webfont.ttf',
}
# What a face is loaded with beyond Latin: pairs of first and last code point, ending in 0.
SCRIPTS = {'cyrillic': [0x20, 0xFF, 0x400, 0x52F, 0], 'greek': [0x20, 0xFF, 0x370, 0x3FF, 0],
           'symbols': [0x20, 0xFF, 0x2010, 0x2027, 0x2190, 0x21FF, 0x2200, 0x22FF, 0x25A0, 0x25FF, 0x2600, 0x26FF, 0],
           'icons': [0xF000, 0xF8FF, 0]}
FONT_TEXTURE, PICTURES = 1, 0x1000      # texture ids: the font atlas, and the first of a screen's IMAGES


def names():
    return sorted((p.stem for p in SCREENS.glob('[0-9]*.py')), key=lambda name: int(name.split('_')[0]))


def load(name):
    """A fresh copy of a screen's module, with its starting STATE: by its name in screens/, or by the path of its file."""
    path = Path(name) if str(name).endswith('.py') else SCREENS / f'{name}.py'
    spec = importlib.util.spec_from_file_location(f'gauntlet_{path.parent.name}_{path.stem}', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module     # dataclasses and pickling look a class's module up by its name
    spec.loader.exec_module(module)
    return module


def target(name):
    """The measured layout the screen reproduces: size, items [kind, l, t, r, b], groups, source, family, technique."""
    return json.loads((SCREENS / f'{name}.json').read_text())


class Host:
    """A headless ImGui context of its own, sized for one screen. Leaves the caller's context current."""

    def __init__(self, size, equipped=True):
        self.size = tuple(map(float, size))
        self.equipped = equipped        # False: a host with no faces and no pictures, as a screen must also survive
        self.before = imgui.get_current_context()
        self.fresh()

    def fresh(self):
        """Start over: after an exception a frame is left open."""
        self.context = imgui.create_context()
        imgui.set_current_context(self.context)
        io = imgui.get_io()
        io.ini_file_name = None
        io.display_size = self.size
        io.delta_time = 1 / 60
        io.mouse_pos = -100, -100
        self.atlas = io.fonts.get_tex_data_as_rgba32()
        io.fonts.texture_id = FONT_TEXTURE
        self.seen, self.held, self.pictures = set(), [], {}

    def equip(self, scope):
        """Give a screen what it declares, once per context: FONTS become FONT {name: font} and IMAGES
        {name: (width, height)} become IMAGE {name: texture id}. `pictures` keeps what each texture shows."""
        if not self.equipped or scope is None or id(scope) in self.seen:
            return
        self.seen.add(id(scope))
        fonts, images = scope.get('FONTS'), scope.get('IMAGES')
        if isinstance(fonts, dict):
            atlas, loaded = imgui.get_io().fonts, {}
            for name, (face, pixels, *script) in fonts.items():
                path = FACES.get(face)
                if path is None or not path.exists():
                    continue
                spans = SCRIPTS.get(script[0] if script else 'icons' if face == 'icons' else None)
                ranges = imgui.core.GlyphRanges(spans) if spans else None
                self.held.append(ranges)        # the atlas reads them when it is built
                loaded[name] = atlas.add_font_from_file_ttf(str(path), float(pixels), None, ranges)
            self.atlas = atlas.get_tex_data_as_rgba32()
            atlas.texture_id = FONT_TEXTURE
            scope.setdefault('FONT', {}).clear()
            scope['FONT'].update(loaded)
        if isinstance(images, dict):
            scope.setdefault('IMAGE', {}).clear()
            for name, (width, height) in images.items():
                scope['IMAGE'][name] = PICTURES + len(self.pictures)
                self.pictures[PICTURES + len(self.pictures)] = name, int(width), int(height)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.before is not None:
            imgui.set_current_context(self.before)

    def frame(self, draw, inside=None):
        """One frame of `draw` in a window filling the display. `inside(draw)` wraps the call, for a recorder."""
        self.equip(getattr(draw, '__globals__', None))
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(*self.size)
        imgui.begin('gauntlet', False, FLAGS)
        try:
            result = inside(draw) if inside else draw()
        except BaseException:
            self.fresh()
            raise
        imgui.end()
        imgui.render()
        return result

    def settled(self, draw):
        """Draw until ImGui's lag is through. Returns the frame's `layout()`."""
        for _ in range(SETTLE):
            self.frame(draw)
        return layout()


def layout():
    """Where every vertex of the last rendered frame is, as one array: equal arrays are the same layout."""
    lists = imgui.get_draw_data().commands_lists
    found = [np.frombuffer(ctypes.string_at(lst.vtx_buffer_data, lst.vtx_buffer_size * imgui.VERTEX_SIZE),
                           dtype=[('pos', 'f4', 2), ('uv', 'f4', 2), ('col', 'u4')])['pos'] for lst in lists]
    return np.round(np.concatenate(found), 2) if found else np.zeros((0, 2), 'f4')


def alike(a, b):
    """Whether two layouts hold the same vertices, whatever order their windows are stacked in: a window that was
    opened and closed again leaves the others stacked another way, which is no change of layout."""
    return a.shape == b.shape and np.array_equal(a[np.lexsort(a.T)], b[np.lexsort(b.T)])


def shapes():
    """The last rendered frame as ('glyph', clip, box, uv, colour), ('tri', clip, points, None, colours), and for
    what a screen's pictures cover ('image', clip, box, uv, texture) or, where not a plain box, ('patch', clip,
    points, uvs, texture)."""
    out = []
    kind = np.uint16 if imgui.INDEX_SIZE == 2 else np.uint32
    font = imgui.get_io().fonts.texture_id
    for lst in imgui.get_draw_data().commands_lists:
        v = np.frombuffer(ctypes.string_at(lst.vtx_buffer_data, lst.vtx_buffer_size * imgui.VERTEX_SIZE),
                          dtype=[('pos', 'f4', 2), ('uv', 'f4', 2), ('col', 'u4')])
        idx = np.frombuffer(ctypes.string_at(lst.idx_buffer_data, lst.idx_buffer_size * imgui.INDEX_SIZE), dtype=kind)
        at = 0
        for cmd in lst.commands:
            tris = idx[at:at + cmd.elem_count].reshape(-1, 3)
            at += cmd.elem_count
            clip, i, texture = tuple(cmd.clip_rect), 0, cmd.texture_id
            while i < len(tris):
                a = v[tris[i]]
                quad = i + 1 < len(tris) and tris[i][0] == tris[i + 1][0] and tris[i][2] == tris[i + 1][1]
                textured = not np.allclose(a['uv'][0], a['uv'][1]) or not np.allclose(a['uv'][0], a['uv'][2])
                if quad and textured:       # a textured quad is a glyph, or a picture when it is not the font's texture
                    out.append(('glyph' if texture == font else 'image', clip, (*a['pos'][0], *a['pos'][2]),
                                (*a['uv'][0], *a['uv'][2]), int(a['col'][0]) if texture == font else texture))
                    i += 2
                elif textured and texture != font:
                    out.append(('patch', clip, tuple(map(tuple, a['pos'])), tuple(map(tuple, a['uv'])), texture))
                    i += 1
                else:
                    out.append(('tri', clip, tuple(map(tuple, a['pos'])), None, [int(c) for c in a['col']]))
                    i += 1
    return out


def painted(name, width, height):
    """The picture a texture stands for: a small landscape whose colours come from its name. Needs Pillow."""
    from PIL import Image, ImageDraw
    seed = zlib.crc32(name.encode())
    sky, land, sun = ([(seed >> shift + 8 * k) % 156 + 80 for k in range(3)] for shift in (0, 3, 6))
    image = Image.new('RGB', (max(1, width), max(1, height)))
    pen = ImageDraw.Draw(image)
    for y in range(image.height):       # the sky fades towards the horizon
        fade = y / max(1, image.height - 1)
        pen.line([(0, y), (image.width, y)], fill=tuple(int(c * (1 - 0.45 * fade) + 255 * 0.45 * fade) for c in sky))
    r = min(image.size) * 0.14
    cx, cy = image.width * (0.2 + 0.6 * (seed % 97) / 97), image.height * 0.3
    pen.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(min(255, c + 60) for c in sun))
    w, h = image.size
    pen.polygon([(0, h), (0, h * 0.72), (w * 0.3, h * 0.5), (w * 0.62, h * 0.74), (w * 0.82, h * 0.58), (w, h * 0.7), (w, h)],
                fill=tuple(c // 2 + 20 for c in land))
    pen.polygon([(0, h), (0, h * 0.86), (w * 0.45, h * 0.7), (w, h * 0.9), (w, h)], fill=tuple(c // 3 for c in land))
    return image


def variants(state):
    """One changed STATE per entry: a flag flipped, a number halved and raised, a list cut to one item and
    emptied, a text made longer. Yields (key, value)."""
    for key, value in state.items():
        if isinstance(value, bool):
            yield key, not value
        elif isinstance(value, int):
            for other in sorted({max(0, value // 2), value + 2} - {value}):
                yield key, other
        elif isinstance(value, float):
            for other in (value * 0.5, value * 1.5 if value else 1.0):
                if other != value:
                    yield key, other
        elif isinstance(value, (list, tuple)) and value:
            yield key, type(value)(value[:1])
            yield key, type(value)()
        elif isinstance(value, str):
            yield key, value + ' and a longer text than before'


def moved(app, key, value):
    """STATE with one entry changed, for the duration of a with block."""
    class Changed:
        def __enter__(self):
            self.start = copy.deepcopy(app.STATE)
            app.STATE[key] = value

        def __exit__(self, *exc):
            app.STATE.clear()
            app.STATE.update(self.start)
    return Changed()


def rgba(col):
    return col & 255, col >> 8 & 255, col >> 16 & 255, col >> 24 & 255


def picture(found, size, atlas, pictures=None):
    """A software render of `shapes()`: flat triangles, the font's glyphs, and `pictures` (a Host's) for the
    textures of a screen's IMAGES. Needs Pillow."""
    from PIL import Image, ImageDraw
    width, height, pixels = atlas
    font = Image.frombytes('RGBA', (width, height), bytes(pixels))
    image = Image.new('RGB', tuple(map(int, size)), (18, 18, 22))
    shown = {}

    def source(texture):
        if texture not in shown:
            name, w, h = (pictures or {}).get(texture, (f'texture {texture}', 64, 64))
            shown[texture] = painted(name, w, h)
        return shown[texture]

    # In drawing order, a run of shapes with one clip rectangle at a time: a pop up stays above the page under it.
    for clip, group in itertools.groupby(found, key=lambda shape: shape[1]):
        box = max(0, int(clip[0])), max(0, int(clip[1])), min(image.width, int(clip[2])), min(image.height, int(clip[3]))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        part = image.crop(box)
        pen = ImageDraw.Draw(part, 'RGBA')
        for kind, _, pos, uv, col in group:
            if kind == 'tri':
                cols = [rgba(c) for c in col]
                alpha = sum(c[3] for c in cols) // 3
                if alpha >= 6:
                    pen.polygon([(x - box[0], y - box[1]) for x, y in pos],
                                fill=(*(sum(c[k] for c in cols) // 3 for k in range(3)), alpha))
                continue
            if kind == 'patch':         # part of a rounded or skewed picture: its colour at the middle of the patch
                shot = source(col)
                u, v = (sum(p[k] for p in uv) / 3 for k in (0, 1))
                at = min(shot.width - 1, max(0, int(u * shot.width))), min(shot.height - 1, max(0, int(v * shot.height)))
                pen.polygon([(x - box[0], y - box[1]) for x, y in pos], fill=shot.getpixel(at))
                continue
            x0, y0, x1, y1 = pos
            w, h = int(round(x1 - x0)), int(round(y1 - y0))
            if w <= 0 or h <= 0:
                continue
            if kind == 'image':
                shot = source(col)
                cut = [uv[0] * shot.width, uv[1] * shot.height, uv[2] * shot.width, uv[3] * shot.height]
                cut = [min(cut[0], cut[2]), min(cut[1], cut[3]), max(cut[0], cut[2]), max(cut[1], cut[3])]
                if cut[2] - cut[0] >= 1 and cut[3] - cut[1] >= 1:
                    part.paste(shot.crop(tuple(map(int, cut))).resize((w, h)), (int(round(x0)) - box[0], int(round(y0)) - box[1]))
                continue
            glyph = font.crop((int(round(uv[0] * width)), int(round(uv[1] * height)),
                               int(round(uv[2] * width)), int(round(uv[3] * height))))
            mask = glyph.resize((w, h)).getchannel('A')
            r, g, b, a = rgba(col)
            if a < 255:
                mask = mask.point(lambda p: p * a // 255)
            part.paste((r, g, b), (int(round(x0)) - box[0], int(round(y0)) - box[1]), mask)
        image.paste(part, box)
    return image


def look(picked, folder):
    """Write each screen's picture into `folder` and print the paths."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in picked or names():
        app = load(name)
        with Host(app.SIZE) as host:
            host.settled(app.draw)
            path = folder / f'{name}.png'
            picture(shapes(), host.size, host.atlas, host.pictures).save(path)
        print(path)


if __name__ == '__main__':
    import tempfile
    imgui.create_context()      # a screen may read a colour or the style while it is imported
    imgui.get_io().ini_file_name = None
    if sys.argv[1:2] != ['look']:
        sys.exit(__doc__)
    look(sys.argv[2:], Path(tempfile.gettempdir()) / 'gauntlet')
