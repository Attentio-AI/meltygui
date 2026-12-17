"""Decoded image values render without a pending view or shared path cache."""
import io
import pickle
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import OpenGL.GL as gl
from PIL import Image

from meltygui.core.graphics.gl_state import GLState
from meltygui.model.texture_model import ImageTexture


def decoded(color=(255, 0, 0), key='image'):
    stream = io.BytesIO()
    Image.new('RGB', (3, 2), color).save(stream, format='PNG')
    image = Image.open(io.BytesIO(stream.getvalue())).transpose(Image.FLIP_TOP_BOTTOM)
    return ImageTexture(name=key, tex_width=image.width, tex_height=image.height,
                        gl_format=gl.GL_RGB, data=image.tobytes())


def test_decode_worker_does_not_upload_and_same_path_can_reload():
    with ThreadPoolExecutor(max_workers=1) as worker:
        first = worker.submit(decoded).result()
        second = worker.submit(decoded, (0, 255, 0)).result()
    assert isinstance(first, ImageTexture)
    assert first._states == second._states == {}
    assert first is not second and first.data != second.data


def test_upload_is_lazy_tightly_packed_and_owned(gl_context):
    first, second = decoded(), decoded((0, 255, 0))
    previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
    unpack = int(gl.glGetIntegerv(gl.GL_UNPACK_ALIGNMENT))
    row_length = int(gl.glGetIntegerv(gl.GL_UNPACK_ROW_LENGTH))
    pack = int(gl.glGetIntegerv(gl.GL_PACK_ALIGNMENT))
    try:
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 8)
        gl.glPixelStorei(gl.GL_UNPACK_ROW_LENGTH, 7)
        first_id = int(first)
        assert first_id == int(first)
        assert int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)) == previous
        assert int(gl.glGetIntegerv(gl.GL_UNPACK_ALIGNMENT)) == 8
        assert int(gl.glGetIntegerv(gl.GL_UNPACK_ROW_LENGTH)) == 7
        second_id = int(second)
        assert second_id != first_id
        gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
        for texture, color in ((first, (255, 0, 0)), (second, (0, 255, 0))):
            gl.glBindTexture(gl.GL_TEXTURE_2D, int(texture))
            assert gl.glGetTexLevelParameteriv(gl.GL_TEXTURE_2D, 0, gl.GL_TEXTURE_INTERNAL_FORMAT) == gl.GL_SRGB8
            pixels = gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
            assert np.frombuffer(pixels, dtype=np.uint8).reshape(2, 3, 3).tolist() == [[list(color)] * 3] * 2
        restored = pickle.loads(pickle.dumps(first))
        assert restored._states == {} and restored.data == first.data
        first.release()
        GLState.flush_deletes()
        assert not gl.glIsTexture(first_id)
        assert gl.glIsTexture(second_id)
    finally:
        first.release()
        second.release()
        GLState.flush_deletes()
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, unpack)
        gl.glPixelStorei(gl.GL_UNPACK_ROW_LENGTH, row_length)
        gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, pack)
