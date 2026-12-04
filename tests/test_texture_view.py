"""`draw_texture` (view/common/texture_view.py): what each kind bakes, what the view draws, and
that only a new kind, scale or size bakes again.

The app is one texture at (10, 10), driven through the GL test host.
"""
import numpy
import pytest

from editor_host import Host
from meltygui.core.graphics import desktop_gl as gl
from meltygui.view.common import texture_view
from meltygui.view.common.texture_view import BAKERS, KINDS, Tile, band, draw_texture, points, quads

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **arguments):
    return draw_texture(input_value, name='texture', left=LEFT, top=TOP, width=64.0, height=48.0, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(kind, **arguments):
        hosts.append(Host(app, input_value=kind, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.fixture
def bakes(monkeypatch):
    """The recipes baked while the test runs, in order."""
    seen = []
    for kind, baker in BAKERS.items():
        def counted(period, size, kind=kind, baker=baker):
            seen.append((kind, period, size))
            return baker(period, size)
        monkeypatch.setitem(BAKERS, kind, counted)
    return seen


@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('period', (1, 5, 16, 512))
def test_every_kind_bakes_a_cell_of_coverage(kind, period):
    cover = BAKERS[kind](period, 2.0)
    assert cover.ndim == 2
    assert cover.min() >= 0.0
    assert cover.max() <= 1.0 + 1e-6
    assert max(cover.shape) <= 2 * texture_view.LARGEST


def test_a_line_and_a_point_are_whole_pixels_in_the_middle_of_the_cell():
    assert band(6, 2.0).tolist() == [0.0, 0.0, 1.0, 1.0, 0.0, 0.0]
    cover = points(7, 1.0)
    assert cover.sum() == 1.0
    assert cover[3, 3] == 1.0


def test_quads_are_a_checker_of_the_period():
    cover = quads(4, 0.0)
    assert cover.shape == (8, 8)
    assert cover[0, 0] == 0.0 and cover[0, 4] == 1.0 and cover[4, 0] == 1.0 and cover[4, 4] == 0.0


def test_brick_mortar_meets_the_staggered_joints_at_course_boundaries():
    cover = BAKERS['brick'](16, 1.0)
    assert numpy.flatnonzero((cover == 1.0).all(axis=1)).tolist() == [0, 8]
    assert numpy.flatnonzero(cover[1]).tolist() == [7]
    assert numpy.flatnonzero(cover[9]).tolist() == [15]


def test_noise_tiles():
    cover = BAKERS['noise'](16, 0.0)
    step = numpy.abs(numpy.diff(cover, axis=1)).max()
    seam = numpy.abs(cover[:, 0] - cover[:, -1]).max()
    assert seam <= step * 1.5                           # the last column goes on into the first


def test_the_texture_repeats_and_is_tinted_by_the_colour(show):
    tile = Tile()
    show('quads', scale=8.0, tile=tile)
    assert tile.baked == ('quads', 8, 1.0)
    assert (tile.columns, tile.rows) == (16, 16)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tile.texture)
    assert gl.glGetTexParameteriv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S) == gl.GL_REPEAT
    assert gl.glGetTexParameteriv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T) == gl.GL_REPEAT
    assert gl.glGetTexParameteriv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_SWIZZLE_A) == gl.GL_RED
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)


def test_only_kind_scale_and_size_bake(show, bakes):
    host = show('grid')
    assert bakes == [('grid', 16, 1.0)]
    host.frame()
    host.frame(color=(1.0, 0.0, 0.0, 1.0))
    host.frame(angle=30.0)
    assert bakes == [('grid', 16, 1.0)]                 # idle, colour and angle: the same pixels
    host.frame(scale=24.0)
    host.frame(size=2.0)
    host.frame(input_value='lines')
    assert bakes[1:] == [('grid', 24, 1.0), ('grid', 24, 2.0), ('lines', 24, 2.0)]


def test_an_unknown_kind_becomes_points(show, bakes):
    host = show('')
    assert host.result == (False, 'points')             # returned as an edit in the first frame, which the host adopted
    assert host.arguments['input_value'] == 'points'
    assert bakes == [('points', 16, 1.0)]


def test_the_texture_ends_with_its_view(show):
    tile = Tile()
    host = show('noise', tile=tile)
    texture = tile.texture
    assert gl.glIsTexture(texture)
    host.close()
    assert tile.texture == 0
    assert not gl.glIsTexture(texture)
