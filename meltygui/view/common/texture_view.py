"""A procedural texture: a pattern tiled over the view, for a background.

    draw_texture('points', name='back')                           # fills its parent
    draw_texture('grid', name='back', scale=24.0, size=1.0, color=(1.0, 1.0, 1.0, 0.1))
    draw_texture('lines', name='hatch', angle=45.0, size=2.0, tint=(0.1, 0.1, 0.12, 1.0))

The value is the kind, one of `KINDS`, named like the primitives of OpenGL: 'points', 'lines',
'grid', 'triangles', 'quads', 'noise', 'rings', 'diamonds' and 'brick'. Every kind takes the
same four parameters:

- `color`: what the pattern is drawn in, over whatever is under the view (`tint=` gives it a fill).
- `scale`: the distance from one mark to the next, in logical pixels. For noise, the size of a grain.
- `size`: point diameter or stroke width, in logical pixels. Diamonds, triangles, quads and noise
  ignore it. For brick, `scale` is the brick width and `size` is the mortar width.
- `angle`: degrees the whole pattern is turned by, clockwise.

Call it first in a body: what is drawn after it is on top. It takes no input.

How it is drawn: one cell of the pattern is baked into a small one channel texture that repeats
(`Tile`), in the display's own pixels so that a 1 px line is one pixel, and the view is one quad of
it. A frame costs that quad; a bake (under 1 ms) happens only when the kind, `scale` or `size`
changes, never for `color` or `angle`.

To add a kind: write a function `(period, size) -> coverage` (a float array, rows by columns, 0.0
to 1.0, of one cell that tiles) and give it a row in `BAKERS`.
Try it: ~/Desktop/procedural-textures/main.py.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui

COLOR = (0.5, 0.5, 0.5, 0.25)   # a grey that shows on a dark and on a light fill
SCALE = 16.0                    # logical pixels from one mark to the next
SIZE = 1.0                      # logical pixels across a point or a line
LARGEST = 512                   # the longest period a cell is baked at, in display pixels
GRAINS = 256                    # side of the noise tile in display pixels, about: it repeats past that
OCTAVES = 4                     # layers of noise, each half the size and half the strength of the last
SEED = 7                        # the noise's random numbers


def band(period, size):
    """How much of each of `period` pixels a line `size` wide covers, the line in the middle."""
    from numpy import arange, clip, roll
    start = arange(period, dtype='float32')
    cover = clip(size - start, 0.0, 1.0)
    return roll(cover, (period - int(round(size))) // 2)


def points(period, size):
    from numpy import arange, clip, hypot, roll
    radius = size * 0.5
    at = arange(period, dtype='float32') + 0.5 - radius
    cover = clip(radius + 0.5 - hypot(at[:, None], at[None, :]), 0.0, 1.0)
    middle = (period - int(round(size))) // 2
    return roll(cover, (middle, middle), (0, 1))


def lines(period, size):
    return band(period, size)[:, None]


def grid(period, size):
    from numpy import maximum
    cover = band(period, size)
    return maximum(cover[:, None], cover[None, :])


def triangles(period, size):
    """Rows of triangles that point up, each row half a triangle along from the one above."""
    from numpy import arange, clip, concatenate
    rise = max(int(round(period * math.sqrt(0.75))), 1)
    across = arange(period, dtype='float32') + 0.5
    down = (arange(rise, dtype='float32') + 0.5) / rise
    half = period * 0.5
    slope = rise / math.hypot(rise, half)           # from pixels along a row to pixels off the edge
    rows = []
    for shift in (0.0, half):
        off = abs((across + shift) % period - half)
        rows.append(clip((down[:, None] * half - off[None, :]) * slope + 0.5, 0.0, 1.0))
    return concatenate(rows)


def quads(period, size):
    from numpy import arange
    cell = arange(period * 2) // period
    return ((cell[:, None] + cell[None, :]) % 2).astype('float32')


def rings(period, size):
    from numpy import arange, clip, hypot
    offset = arange(period, dtype='float32') + 0.5 - period * 0.5
    distance = hypot(offset[:, None], offset[None, :])
    radius = period / 3.0
    return clip(size * 0.5 + 0.5 - abs(distance - radius), 0.0, min(size, 1.0))


def diamonds(period, size):
    from numpy import arange, clip
    offset = abs(arange(period, dtype='float32') + 0.5 - period * 0.5)
    distance = offset[:, None] + offset[None, :]
    return clip((period * 0.375 - distance) * math.sqrt(0.5) + 0.5, 0.0, 1.0)


def brick(period, size):
    from numpy import concatenate, maximum, roll
    rise = max(period // 2, 1)
    joint = band(period, size)
    width = min(size, rise)
    pixels = int(round(width))
    # Place the mortar where the vertical joints switch sides.
    shift = (rise - pixels) // 2 + pixels // 2
    mortar = roll(band(rise, width), -shift)[:, None]
    return concatenate((maximum(mortar, joint), maximum(mortar, roll(joint, period // 2))))


def noise(period, size):
    """Smooth random grains `period` pixels across, with `OCTAVES` finer layers on them."""
    from numpy import arange, floor
    from numpy.random import default_rng
    random = default_rng(SEED)
    period = min(period, GRAINS // 2)               # larger grains would need a larger tile
    cells = GRAINS // period
    side = cells * period
    cover = 0.0
    strength = 1.0
    total = 0.0
    for octave in range(OCTAVES):
        if cells > side:
            break
        values = random.random((cells, cells), dtype='float32')
        at = (arange(side, dtype='float32') + 0.5) * cells / side - 0.5
        low = floor(at).astype('int32')
        mix = at - low
        mix = mix * mix * (3.0 - 2.0 * mix)
        low %= cells
        high = (low + 1) % cells
        down = values[low] * (1.0 - mix[:, None]) + values[high] * mix[:, None]
        cover = cover + (down[:, low] * (1.0 - mix) + down[:, high] * mix) * strength
        total += strength
        strength *= 0.5
        cells *= 2
    return cover / total


# kind -> the function that bakes one cell of it
BAKERS = {
    'points': points, 'lines': lines, 'grid': grid, 'triangles': triangles, 'quads': quads, 'noise': noise,
    'rings': rings, 'diamonds': diamonds, 'brick': brick,
}
KINDS = tuple(BAKERS)


class Tile:
    """One cell of a pattern as a one channel texture that repeats. Its view owns it: `show` makes
    and bakes it, `close` deletes it (`cache.on_retire`). Both run on the render thread."""
    texture = 0
    baked = None                # (kind, period, size) of the pixels the texture holds
    columns = 1
    rows = 1

    def show(self, kind, period, size):
        """The texture id, holding `kind` baked at `period` and `size` display pixels."""
        recipe = (kind, period, size)
        if self.baked == recipe:
            return self.texture
        from meltygui.core.graphics import desktop_gl as gl
        cover = BAKERS[kind](period, size)
        pixels = (cover * 255.0 + 0.5).astype('uint8')
        self.rows, self.columns = pixels.shape
        fresh = self.texture == 0
        if fresh:
            self.texture = int(gl.glGenTextures(1))
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        if fresh:
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_REPEAT)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_REPEAT)
            # The one channel is read as white with that much alpha, so the vertex colour tints it.
            gl.glTexParameteriv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_SWIZZLE_RGBA, (gl.GL_ONE, gl.GL_ONE, gl.GL_ONE, gl.GL_RED))
        packing = gl.glGetIntegerv(gl.GL_UNPACK_ALIGNMENT)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R8, self.columns, self.rows, 0, gl.GL_RED, gl.GL_UNSIGNED_BYTE,
                        pixels.tobytes())
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, packing)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self.baked = recipe
        return self.texture

    def close(self):
        if self.texture:
            from meltygui.core.graphics import desktop_gl as gl
            gl.glDeleteTextures([self.texture])
        self.texture = 0
        self.baked = None


@gui(listen=(), no_save=('tile', 'owned'))
def draw_texture(input_value: str, tile: Tile, color=COLOR, scale=SCALE, size=SIZE, angle=0.0, owned=False,
                 width=0.0, height=0.0, draw_state=None, cache=None):
    """The pattern `input_value` (one of `KINDS`) over the whole view, in `color`: marks `scale`
    apart and `size` across, in logical pixels, turned by `angle` degrees. A kind that is not
    known, such as the '' a view that is passed nothing starts from, becomes 'points'."""
    kind = input_value
    if kind not in BAKERS:
        kind = KINDS[0]
    if not owned:
        # `Tile()` was built for this view: it ends with it.
        cache.on_retire(cache.current, tile.close)
        draw_state.owned = True
    if width < 1.0 or height < 1.0:
        return kind != input_value, kind
    dense = imgui.get_io().display_fb_scale[0]
    period = min(max(int(round(scale * dense)), 1), LARGEST)
    mark = min(max(size * dense, 0.0), float(period))
    texture = tile.show(kind, period, mark)
    # The quad is the view; its corners are turned about the middle to find where they are in the tile.
    turn = math.radians(angle)
    along = math.cos(turn)
    aside = math.sin(turn)
    middle_x = width * 0.5
    middle_y = height * 0.5
    places = []
    for x, y in ((0.0, 0.0), (width, 0.0), (width, height), (0.0, height)):
        off_x = x - middle_x
        off_y = y - middle_y
        places.append(x)
        places.append(y)
        places.append((off_x * along + off_y * aside + middle_x) * dense / tile.columns)
        places.append((off_y * along - off_x * aside + middle_y) * dense / tile.rows)
    (ax, ay, au, av, bx, by, bu, bv, cx, cy, cu, cv, dx, dy, du, dv) = places
    draw_list = imgui.get_window_draw_list()
    draw_list.push_texture_id(texture)
    draw_list.prim_reserve(6, 4)
    draw_list.prim_quad_UV(ax, ay, bx, by, cx, cy, dx, dy, au, av, bu, bv, cu, cv, du, dv, color)
    draw_list.pop_texture_id()
    return kind != input_value, kind
