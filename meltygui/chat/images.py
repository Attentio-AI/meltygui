def upload_texture(image):
    """image_load.Loaded -> GL texture id, row 0 of the array at v = 0 (draw
    with uv (0, 0) → (1, 1) for the top of the picture at the top). Linear
    float goes up as RGB16F, an opaque 8-bit sRGB source as SRGB8 (the GPU
    linearises it on sample)."""
    import numpy as np
    import OpenGL.GL as gl
    w, h = image.size
    tex = int(gl.glGenTextures(1))
    previous = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
    gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
    if image.srgb8 is not None:
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_SRGB8, w, h, 0, gl.GL_RGB, gl.GL_UNSIGNED_BYTE,
                        np.ascontiguousarray(image.srgb8))
    else:
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGB16F, w, h, 0, gl.GL_RGB, gl.GL_FLOAT,
                        np.ascontiguousarray(image.rgb, dtype=np.float32))
    for p, v in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                 (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
        gl.glTexParameteri(gl.GL_TEXTURE_2D, p, v)
    gl.glBindTexture(gl.GL_TEXTURE_2D, int(previous))
    return tex
