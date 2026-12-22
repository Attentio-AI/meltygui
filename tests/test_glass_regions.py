"""GPU probes of the portal textures, before presentation."""
import numpy as np
from test_style_effect import stage, rules, style, effect, Toggles


def test_live_regions(stage, monkeypatch):
    red = [1.75]

    def lower(dl):
        with style(effect=effect('return vec4(0., 1.4, 0., 1.);')):
            dl.add_rect_filled(0, 0, 100, 90, (1., 1., 1.))

    def upper(dl):
        with style(effect=effect('return behind(p + vec2(-50., 0.));')):
            dl.add_rect_filled(0, 0, 160, 100, (1., 1., 1.))

    a = stage.view('lower', lower, 100, 90)
    b = stage.view('upper', upper, 160, 100)

    def paint(dl):
        with style(effect=effect('return vec4(r, 0., 0., 1.);', r=red[0])):
            dl.add_rect_filled(0, 0, 400, 300, (1., 1., 1.))
        a(melty_window=True, content_offset=(0, 0), left=40, top=50)
        b(melty_window=True, content_offset=(0, 0), left=120, top=60)

    stage.show(paint, width=400, height=300)

    def check(x, rgb):
        np.testing.assert_allclose(stage.image('upper')[45, x, :3], rgb, atol=.01)
    check(20, [0, 1.4, 0])
    check(110, [1.75, 0, 0])
    red[0] = .4
    stage.again()
    check(110, [.4, 0, 0])
    renders = stage.cache.gpu.stats()[0]
    assert stage.frame() == []
    assert stage.cache.gpu.stats()[0] == renders
    assert not stage.asked
    stage.cache.graph.raise_window(stage.nodes['lower'])
    assert stage.frame() == []
    check(20, [.4, 0, 0])
    stage.cache.graph.raise_window(stage.nodes['upper'])
    stage.frame()
    check(20, [0, 1.4, 0])
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    stage.frame()
    check(20, [0, 0, 0])
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', True)
    stage.frame()
    check(20, [0, 1.4, 0])


def test_local_over_lower_and_clipped_blur(stage):
    def lower(dl):
        with style(effect=effect('return vec4(0., .5, 0., .5);')):
            dl.add_rect_filled(0, 0, 100, 100, (1., 1., 1.))

    def upper(dl):
        with style(effect=effect('return vec4(0., 0., .25, .25);')):
            dl.add_rect_filled(0, 0, 40, 100, (1., 1., 1.))
        with style(effect=effect('return behind(p, 8.);')):
            dl.add_rect_filled(0, 0, 160, 100, (1., 1., 1.))

    a = stage.view('lower', lower, 100, 100)
    b = stage.view('upper', upper, 160, 100)

    def paint(dl):
        with style(effect=effect('return vec4(1., 0., 0., 1.);')):
            dl.add_rect_filled(0, 0, 400, 300, (1., 1., 1.))
        a(melty_window=True, content_offset=(0, 0), left=40, top=50)
        b(melty_window=True, content_offset=(0, 0), left=40, top=50)

    stage.show(paint, width=400, height=300)
    row = stage.image('upper')[50]
    np.testing.assert_allclose(row[20, :3], [.375, .375, .25], atol=.01)
    np.testing.assert_allclose(row[70, :3], [.5, .5, 0], atol=.01)
    assert .1 < row[100, 1] < .4
    np.testing.assert_allclose(row[120, :3], [1., 0, 0], atol=.01)


def test_host_texture_does_not_activate_regions(stage):
    from OpenGL import GL as gl

    def paint(dl):
        with style(effect=effect('return vec4(.5, 0., 0., 1.);')):
            dl.add_rect_filled(0, 0, 120, 80, (1., 1., 1.))
        with style(effect=effect('return vec4(2. * behind(p - vec2(100., 0.)).rgb, 1.);')):
            dl.add_rect_filled(0, 0, 120, 80, (1., 1., 1.))

    active = int(gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE))
    gl.glActiveTexture(gl.GL_TEXTURE2)
    old = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_1D))
    host = int(gl.glGenTextures(1))
    try:
        gl.glBindTexture(gl.GL_TEXTURE_1D, host)
        gl.glTexParameteri(gl.GL_TEXTURE_1D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
        gl.glTexImage1D(gl.GL_TEXTURE_1D, 0, gl.GL_RGBA32F, 13, 0, gl.GL_RGBA, gl.GL_FLOAT, bytes(13 * 16))
        image = stage.show(paint)
        np.testing.assert_allclose(image[30, 20, :3], [1., 0, 0], atol=.01)
    finally:
        gl.glActiveTexture(gl.GL_TEXTURE2)
        gl.glBindTexture(gl.GL_TEXTURE_1D, old)
        gl.glDeleteTextures([host])
        gl.glActiveTexture(active)


def test_remote_window_title(stage):
    def inspect(dl):
        with style(effect=effect('return behind(p - vec2(300., 0.));')):
            dl.add_rect_filled(0, 0, 240, 140, (1., 1., 1.))

    lower = stage.view('lower', lambda dl: None, 240, 100)
    reader = stage.view('reader', inspect, 240, 140)

    def paint(dl):
        lower(melty_window=True, left=20, top=50, content_offset=(0, 28))
        reader(melty_window=True, left=320, top=50, content_offset=(0, 0))

    stage.show(paint, width=600, height=300)
    image = stage.image('reader')
    assert image[4, 100, 2] > .09
    assert image[6:25, :210, 0].max() > .8
    assert image[60, 100, 0] < .009
    renders = stage.cache.gpu.stats()[0]
    assert stage.frame() == []
    assert stage.cache.gpu.stats()[0] == renders


def test_deep_stack(stage):
    def paint_lower(dl):
        with style(effect=effect('return vec4(.6, .2, .3, 1.);')):
            dl.add_rect_filled(0, 0, 100, 100, (1., 1., 1.))

    def inspect(dl):
        with style(effect=effect('return behind(p, 8.);')):
            dl.add_rect_filled(0, 0, 100, 100, (1., 1., 1.))

    lower = stage.view('bottom', paint_lower, 100, 100)
    layers = [stage.view(f'layer{i}', paint_lower, 100, 100) for i in range(12)]
    nested = stage.view('nested', inspect, 100, 100)
    upper = stage.view('top', lambda dl: nested(left=0, top=0), 100, 100)

    def paint(dl):
        def place(view, x):
            view(melty_window=True, left=x, top=50, content_offset=(0, 0))
        place(lower, 30)
        for i, view in enumerate(layers):
            place(view, 180 + 2 * i)
        place(upper, 30)

    stage.show(paint, width=400, height=300)
    np.testing.assert_allclose(stage.image('top')[50, 50, :3], [.6, .2, .3], atol=.01)
