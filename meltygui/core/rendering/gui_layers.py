"""Layers: what a floating window has behind it (experiment, worktree meltygui-glass-layers).

A floating window (`melty_window=True`) is a raster of its own, so an effect in it that reads
`behind` had only the window's own pixels. Here the app under the window is one more texture its
pass can read: the roots and the windows below it, painted in their order into `scene` on the GPU.
`behind` (core/styling/effect.py: GIVEN) is the window's own pass over that texture.

What is kept apart: a window's commands (its controls, text and fills) stay as they were captured,
and only its pass is replayed when what is under it changes. No view body runs for that.

    compose(owner)      # in place of graph.compose, once a frame (RetainedGui._compose)

Levers:
- `LAYERS = False` is the behaviour before this: a window's glass sees its own pixels only. So is
  `Toggles.Rust.auto_cache = False` (the comparison switch of examples/glass_windows.py).
- `SCENE`, `AT`: the texture units GIVEN reads the scene and the window's place in it from.
- What counts as under a window is `under` below: the roots, then each window lower in the stack.
  Title strips and layout marks the host paints itself (RetainedGui.present) are not in it.

Nothing is read back from the GPU: a window's place goes up as four floats when it composes.
"""
from math import floor

from OpenGL import GL as gl

LAYERS = True
SCENE, AT = 2, 3
VERTEX = '''#version 330 core
uniform vec4 quad; uniform vec2 whole; out vec2 UV;
void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 at = mix(quad.xy, quad.zw, corner);
    UV = vec2(corner.x, 1.0 - corner.y);
    gl_Position = vec4(at.x / whole.x * 2.0 - 1.0, 1.0 - at.y / whole.y * 2.0, 0.0, 1.0);
}'''
# A view's texture is straight alpha (texture.rs: `resolve`); the scene is premultiplied, as a pass is.
FRAGMENT = '''#version 330 core
uniform sampler2D image; in vec2 UV; out vec4 Out;
void main() { vec4 t = texture(image, UV); Out = vec4(t.rgb * t.a, t.a); }'''


class Layers:
    """The scene under the floating windows of one RetainedGui, and which windows read it."""

    def __init__(self):
        self.program = self.vao = self.fbo = self.scene = self.empty = self.none = self.at = 0
        self.size = (0, 0)
        self.painted = None         # the layers the scene holds now, in their order
        self.versions = {}          # view -> how often its raster was drawn again
        self.seen = {}              # window -> what was under it, and where it was, when it last composed
        self.paints = self.replays = 0

    def ready(self):
        if self.program:
            return
        def stage(kind, source):
            shader = gl.glCreateShader(kind)
            gl.glShaderSource(shader, source)
            gl.glCompileShader(shader)
            if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
                raise RuntimeError(f'layers shader: {gl.glGetShaderInfoLog(shader)}')
            return shader
        vertex, fragment = stage(gl.GL_VERTEX_SHADER, VERTEX), stage(gl.GL_FRAGMENT_SHADER, FRAGMENT)
        self.program = gl.glCreateProgram()
        for shader in (vertex, fragment):
            gl.glAttachShader(self.program, shader)
        gl.glLinkProgram(self.program)
        for shader in (vertex, fragment):
            gl.glDeleteShader(shader)
        if not gl.glGetProgramiv(self.program, gl.GL_LINK_STATUS):
            raise RuntimeError(f'layers program: {gl.glGetProgramInfoLog(self.program)}')
        self.quad = gl.glGetUniformLocation(self.program, 'quad')
        self.whole = gl.glGetUniformLocation(self.program, 'whole')
        self.vao = gl.glGenVertexArrays(1)
        self.fbo = gl.glGenFramebuffers(1)
        held = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
        # `empty`: a scene with nothing in it. `none`: no place in a scene (a pass that is no window's).
        self.empty, self.none, self.at = (self.texel(format) for format in (gl.GL_RGBA16F, gl.GL_RGBA32F, gl.GL_RGBA32F))
        gl.glBindTexture(gl.GL_TEXTURE_2D, held)

    def texel(self, format):
        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, format, 1, 1, 0, gl.GL_RGBA, gl.GL_FLOAT, (gl.GLfloat * 4)(0., 0., 0., 0.))
        for name in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, name, gl.GL_NEAREST)
        return texture

    def sized(self, width, height):
        """The scene as large as the app's surface. Its pixels are lost when it is made anew."""
        if (width, height) == self.size and self.scene:
            return
        if self.scene:
            gl.glDeleteTextures([self.scene])
        self.scene = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.scene)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA16F, width, height, 0, gl.GL_RGBA, gl.GL_FLOAT, None)
        for name in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, name, gl.GL_LINEAR)
        for name in (gl.GL_TEXTURE_WRAP_S, gl.GL_TEXTURE_WRAP_T):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, name, gl.GL_CLAMP_TO_EDGE)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.scene, 0)
        self.size, self.painted = (width, height), None

    def paint(self, gpu, wanted, surface):
        """The scene, `surface` in size, holds the layers `wanted`: (view, left, top, right, bottom,
        version) bottom first. One that is already under the others stays; anything else is painted
        from the clear."""
        held = self.painted
        if held == wanted and surface == self.size:
            return
        keep = len(held) if held is not None and surface == self.size and wanted[:len(held)] == held else 0
        width, height = surface
        state = (gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING), gl.glGetIntegerv(gl.GL_VIEWPORT), gl.glGetIntegerv(gl.GL_SCISSOR_BOX),
                 gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM), gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING),
                 gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D), gl.glIsEnabled(gl.GL_BLEND), gl.glIsEnabled(gl.GL_SCISSOR_TEST),
                 [gl.glGetIntegerv(name) for name in (gl.GL_BLEND_SRC_RGB, gl.GL_BLEND_DST_RGB, gl.GL_BLEND_SRC_ALPHA, gl.GL_BLEND_DST_ALPHA)],
                 gl.glGetFloatv(gl.GL_COLOR_CLEAR_VALUE), gl.glGetIntegerv(gl.GL_SAMPLER_BINDING))
        self.sized(width, height)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glViewport(0, 0, width, height)
        gl.glBindSampler(0, 0)
        if not keep:
            gl.glDisable(gl.GL_SCISSOR_TEST)
            gl.glClearColor(0., 0., 0., 0.)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFuncSeparate(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA, gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glUseProgram(self.program)
        gl.glUniform2f(self.whole, width, height)
        gl.glBindVertexArray(self.vao)
        for node, x, y, right, bottom, _ in wanted[keep:]:
            image = gpu.image(node)
            if image is None or right <= x or bottom <= y:
                continue
            texture, wide, tall = image
            # Cut to the view's rectangle, as the host draws it (RetainedGui._draw_image).
            gl.glScissor(int(x), int(height - bottom), int(right - x), int(bottom - y))
            gl.glUniform4f(self.quad, x, y, x + wide, y + tall)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        frame, viewport, scissor, program, vao, texture, blend, cut, blends, clear, sampler = state
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, frame)
        gl.glViewport(*viewport)
        gl.glScissor(*scissor)
        gl.glUseProgram(program)
        gl.glBindVertexArray(vao)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glBindSampler(0, sampler)
        (gl.glEnable if blend else gl.glDisable)(gl.GL_BLEND)
        (gl.glEnable if cut else gl.glDisable)(gl.GL_SCISSOR_TEST)
        gl.glBlendFuncSeparate(*blends)
        gl.glClearColor(*clear)
        self.painted = wanted
        self.paints += 1

    def bind(self, scene, at):
        """The units GIVEN reads: the scene and the place in it. The first unit is active after."""
        gl.glActiveTexture(gl.GL_TEXTURE0 + SCENE)
        gl.glBindTexture(gl.GL_TEXTURE_2D, scene)
        gl.glActiveTexture(gl.GL_TEXTURE0 + AT)
        gl.glBindTexture(gl.GL_TEXTURE_2D, at)

    def compose(self, owner):
        """`graph.compose` for a surface with a view that reads `behind`: every pass is given a
        scene (an empty one outside a floating window), and a window with glass is replayed after
        what is under it, when that or its own place changed."""
        graph, gpu, stack = owner.graph, owner.gpu, list(owner.stack)
        windows = graph.windows()
        owners = {graph.portal_owner(node) for node in owner.levels.glass}
        glassy = [node for node in windows if node in owners and node not in stack] if LAYERS and owner._auto_cache else []
        pending = set(graph.composition_order()).difference(stack)
        wanted, versions = {}, self.versions
        if glassy:
            # Each layer as the host draws it (RetainedGui.present): whole pixels, cut to its rectangle.
            below = []
            for node in sorted(owner.root_ids):
                if not graph.is_portal(node):
                    x, y, w, h = graph.rect(node)
                    below.append((node, floor(x + .5), floor(y + .5), floor(x + w + .5), floor(y + h + .5),
                                  versions.get(node, 0) + (node in pending)))
            spread = below or [(0, 0, 0, *(floor(v + .5) for v in graph.rect(glassy[0])[2:]), 0)]
            surface = (max(1, min(8192, max(layer[3] for layer in spread))), max(1, min(8192, max(layer[4] for layer in spread))))
            for node in windows:
                (x, y), (_, _, w, h) = owner._position(node), graph.rect(node)
                left, top, right, bottom = floor(x + .5), floor(y + .5), floor(x + w + .5), floor(y + h + .5)
                if node in glassy:
                    wanted[node] = tuple(below), left, top, surface
                    if self.seen.get(node) != wanted[node]:
                        graph.request_composition(node)
                        pending.add(node)
                below.append((node, left, top, right, bottom, versions.get(node, 0) + (node in pending)))
        elif self.seen:
            # No window reads the scene any more (or the layers are off): each is drawn as before, once.
            for node in self.seen:
                if node in windows:
                    graph.request_composition(node)
            self.seen.clear()
            pending = set(graph.composition_order()).difference(stack)
        if not pending:
            return []
        layered = set(owner.root_ids).union(windows)
        self.ready()
        active = gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE)
        held = []
        for unit in (SCENE, AT):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            held.append((gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D), gl.glGetIntegerv(gl.GL_SAMPLER_BINDING)))
            gl.glBindSampler(unit, 0)
        try:
            self.bind(self.empty, self.none)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            touched = graph.compose(gpu, owner.backgrounds, stack + glassy)
            for node in pending:
                if node in layered and node not in glassy:
                    versions[node] = versions.get(node, 0) + 1
            for node in glassy:
                if node not in pending:
                    continue
                below, x, y, surface = wanted[node]
                gl.glActiveTexture(gl.GL_TEXTURE0)
                self.paint(gpu, below, surface)
                gl.glActiveTexture(gl.GL_TEXTURE0 + AT)
                gl.glBindTexture(gl.GL_TEXTURE_2D, self.at)
                gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 1, 1, gl.GL_RGBA, gl.GL_FLOAT, (gl.GLfloat * 4)(x, y, 1., 0.))
                self.bind(self.scene, self.at)
                gl.glActiveTexture(gl.GL_TEXTURE0)
                touched += graph.compose(gpu, owner.backgrounds, stack + [other for other in glassy if other != node])
                versions[node] = versions.get(node, 0) + 1
                self.seen[node] = wanted[node]
                self.replays += 1
        finally:
            for unit, (texture, sampler) in zip((SCENE, AT), held):
                gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
                gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
                gl.glBindSampler(unit, sampler)
            gl.glActiveTexture(active)
        return touched

    def forget(self, node):
        self.versions.pop(node, None)
        self.seen.pop(node, None)

    def close(self):
        """With the GL context current. The textures of a lost context go with it."""
        if self.program:
            gl.glDeleteProgram(self.program)
            gl.glDeleteVertexArrays(1, [self.vao])
            gl.glDeleteFramebuffers(1, [self.fbo])
            gl.glDeleteTextures([texture for texture in (self.scene, self.empty, self.none, self.at) if texture])
            self.program = self.scene = 0
            self.painted = None
