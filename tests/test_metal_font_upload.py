"""MetalRenderer takes a baked atlas the way GL does: in bands across frames, into a one byte
coverage texture of its own, swapped in whole. The native module is a fake that keeps texels."""
from types import SimpleNamespace

import meltygui_imgui as imgui
import pytest

from meltygui.core.graphics.metal_renderer import MetalRenderer


class Native:
    """The native Metal texture calls, each texture kept as (format, width, texels)."""

    def __init__(self):
        self.textures, self.uploads, self.next = {}, [], 0

    def program_manifest(self):
        return '{}'

    def create_texture(self, width, height, format, pixels=None, existing=0):
        self.next += 1
        stride = 1 if format == 'alpha8' else 4
        self.textures[self.next] = (format, width, bytearray(pixels or width * height * stride))
        return self.next

    def clear_texture(self, handle, color):
        pass

    def delete_texture(self, handle):
        del self.textures[handle]

    def upload_texture(self, handle, width, height, pixels, y=0):
        format, texture_width, texels = self.textures[handle]
        assert isinstance(pixels, memoryview) and format == 'alpha8' and width == texture_width
        texels[y * width:(y + height) * width] = pixels
        self.uploads.append((handle, y, height))


def atlas(width, height, seed):
    pixels = bytes((seed + n) % 256 for n in range(width * height))
    return SimpleNamespace(texture_width=width, texture_height=height, alpha=lambda: memoryview(pixels))


@pytest.fixture
def metal():
    context = imgui.create_context()
    native = Native()
    renderer = MetalRenderer(native)
    renderer.FONT_UPLOAD_BYTES = 12           # 3 rows of a 4 wide atlas a frame
    yield renderer, native, imgui.get_io().fonts
    renderer.shutdown()
    imgui.destroy_context(context)


def staged(renderer, job):
    """Stage `job` a frame at a time until it is all up: what each frame returned."""
    frames = [renderer.stage_font_texture(job)]
    while not frames[-1]:
        frames.append(renderer.stage_font_texture(job))
    return frames


def test_refresh_uploads_the_atlas_whole_in_the_staged_format(metal):
    renderer, native, fonts = metal
    fonts.add_font_default()
    width, height, pixels = fonts.get_tex_data_as_alpha8()
    pixels = bytes(pixels)
    renderer.refresh_font_texture()
    texture = renderer._font_texture
    assert native.textures[texture] == ('alpha8', width, bytearray(pixels))
    assert native.uploads == [(texture, 0, height)]
    assert fonts.texture_id == texture and not len(fonts.alpha())


def test_rows_go_up_in_bands_and_take_swaps_the_texture_in(metal):
    renderer, native, fonts = metal
    fonts.add_font_default()
    renderer.refresh_font_texture()
    booted = renderer._font_texture
    job = SimpleNamespace(atlas=atlas(4, 10, 7), upload=None)
    assert staged(renderer, job) == [False, False, False, True]
    texture = job.upload[0]
    assert [upload[1:] for upload in native.uploads[1:]] == [(0, 3), (3, 3), (6, 3), (9, 1)]
    assert native.textures[texture] == ('alpha8', 4, bytearray(job.atlas.alpha()))
    assert fonts.texture_id == renderer._font_texture == booted        # drawn from until taken
    renderer.take_font_texture(job)
    assert fonts.texture_id == renderer._font_texture == texture


def test_the_previous_atlas_is_freed_when_the_next_one_is_taken(metal):
    """Retained views composed once more after a take still name the old id: it stays one take."""
    renderer, native, fonts = metal
    fonts.add_font_default()
    renderer.refresh_font_texture()
    booted = renderer._font_texture
    first, second = (SimpleNamespace(atlas=atlas(4, 4, seed), upload=None) for seed in (1, 2))
    staged(renderer, first)
    renderer.take_font_texture(first)
    assert booted in native.textures and booted in renderer._textures
    staged(renderer, second)
    renderer.take_font_texture(second)
    assert booted not in native.textures and booted not in renderer._textures
    assert first.upload[0] in native.textures and second.upload[0] in native.textures


def test_a_dropped_upload_frees_its_texture(metal):
    renderer, native, fonts = metal
    fonts.add_font_default()
    renderer.refresh_font_texture()
    textures = set(native.textures)
    renderer.drop_font_texture(SimpleNamespace(atlas=atlas(4, 10, 3), upload=None))
    job = SimpleNamespace(atlas=atlas(4, 10, 3), upload=None)
    assert not renderer.stage_font_texture(job)
    renderer.drop_font_texture(job)
    assert set(native.textures) == textures and job.upload[0] not in renderer._textures
    assert fonts.texture_id == renderer._font_texture
