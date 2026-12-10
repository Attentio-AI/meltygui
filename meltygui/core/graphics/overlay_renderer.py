"""GlfwRenderer variant that lets the foreground/overlay draw list be deferred.

Frame lifecycle:

    imgui.new_frame()
    # ... build UI; emit overlay primitives via get_foreground_draw_list() ...
    end_frame()
    renderer.begin_frame_split()
    imgui.render()
    draw_data = imgui.get_draw_data()
    renderer.render_except_overlay(draw_data)
    # ... custom GL work happens here, on top of windows but below overlay ...
    renderer.render_overlay_only(draw_data)
"""
from __future__ import absolute_import

import ctypes

from meltygui.core.styling.style import adjust_text_color

import OpenGL.GL as gl
import meltygui_imgui as imgui
import meltygui.core.windowing.window_api as glfw
from meltygui.core.windowing.backends.imgui_renderer import WindowRenderer
from meltygui_imgui.integrations.opengl import get_common_gl_state, restore_common_gl_state
from meltygui.hdr_color import GLSL_DECODE as _GLSL_DECODE
from meltygui.hdr_color import GLSL_UNPREMULTIPLY as _GLSL_UNPREMULTIPLY
from meltygui.hdr_color import GLSL_TEXT_CLAMP as _GLSL_TEXT_CLAMP
from meltygui.hdr_color import set_decode_uniforms


class _FakeWindowRect:
    """Synthetic stand-in for a window draw_state, used to feed a fixed test
    rect through the real masking path (_setup_channel_stencil)."""
    closed = False
    def __init__(self, layer, x, y, w, h):
        self.layer = layer
        self.abs_left = x
        self.abs_top = y
        self.width = w
        self.height = h


class SplitOverlayRenderer(WindowRenderer):
    debug_overlay_mask = False  # one-shot diagnostics of window-mask overlay
    # ISOLATION TEST: when set, inject a synthetic high-layer "window" with this
    # fixed-screen rect into window_channels, so it flows through the SAME
    # _setup_channel_stencil path as real windows. If sub-top overlays get cut
    # inside this rect, the per-window masking path itself is correct and the
    # bug is in the real windows' channel/coord data.
    debug_static_mask = False
    debug_static_rect = (400, 400, 400, 400)  # screen-space (x, y, w, h)

    # LCD subpixel text. The font atlas is 3x oversampled horizontally
    # (fonts.py, FontSpec.oversample), so a glyph edge covers exactly three
    # atlas texels per screen pixel and the texel at -1/0/+1 IS the coverage
    # of the R/G/B sub's centre (stb's 3-wide box prefilter = FreeType's
    # 'light' LCD filter). Dual-source blending applies that per channel:
    #   dst = src.rgb * cov.rgb + dst * (1 - cov.rgb)
    # Everything else imgui draws keeps exact stock behaviour: solid
    # geometry (rects, fills, AA fringes) uses the atlas white pixel with a
    # CONSTANT uv -> fwidth(uv) == 0 exactly; thin AA lines sample the
    # TexUvLines strip, which only varies in u -> the two-axis test keeps
    # them grayscale; images/tiles are actual textures (Atlas == 0) and get
    # uniform coverage == alpha, which with the same blend func is plain
    # alpha blending. Proven byte-identical for non-glyph UI lists.
    # Vertex colours are Melty's HDR/P3 packing (gl_gui/hdr_color.py): the
    # vertex stage decodes the u32 into LINEAR scRGB and alpha, so the
    # blend func happens in linear light on the fp16 scene target and a
    # colour above 1.0 (white(4)) or outside sRGB (p3(1, 0, 0)) arrives
    # intact. The two curve uniforms are set per draw (_bind_text_mode).
    # The result is PREMULTIPLIED (melty_decode_premultiplied): imgui's AA
    # feather vertices carry a zero alpha byte, which is not an SDR colour,
    # and should not bleed their rgb to the edge.
    VERTEX_SHADER_SRC = """
    #version 330

    uniform mat4 ProjMtx;
    in vec2 Position;
    in vec2 UV;
    in vec4 Color;
    out vec2 Frag_UV;
    out vec4 Frag_Color;
    """ + _GLSL_DECODE + """
    void main() {
        Frag_UV = UV;
        Frag_Color = melty_decode_premultiplied(Color);
        gl_Position = ProjMtx * vec4(Position.xy, 0, 1);
    }
    """

    FRAGMENT_SHADER_SRC = """
    #version 330

    uniform sampler2D Texture;
    uniform vec2 TexelSize;   // 1 / font atlas size
    uniform int Atlas;        // 1: this command samples the font atlas
    uniform int Lcd;          // window_api.text_subpixel: stripes or grayscale
    uniform int Bgr;          // window_api.text_subpixel: mirrored stripes
    uniform float Gamma;      // Toggles.Fonts.text_gamma
    // How far from one atlas row (and three texels across) a pixel a glyph counts as scaled, and is
    // drawn grey: 0.01 is a half point at 50 px. The same in native/gui_prototype/src/texture.rs (FRAGMENT).
    const float SCALED = 0.01;
    in vec2 Frag_UV;
    in vec4 Frag_Color;   // premultiplied (see VERTEX_SHADER_SRC)
    layout(location = 0, index = 0) out vec4 Out_Color;
    layout(location = 0, index = 1) out vec4 Out_Cov;
    """ + _GLSL_UNPREMULTIPLY + _GLSL_TEXT_CLAMP + """
    /* dynamic text policy */
    void main() {
        vec4 color = melty_unpremultiply(Frag_Color);
        vec4 t = texture(Texture, Frag_UV.st);
        vec3 cov = vec3(t.a);
        if (Atlas == 1) {
            vec2 fw = fwidth(Frag_UV);
            if (fw.x > 0.0 && fw.y > 0.0) {
                // Glyph pixels only (solid geometry samples the atlas's white
                // texel with a flat UV): cap HDR text at Toggles.HDR.text_max_stops.
                color.rgb = melty_clamp_text(color.rgb);
                if (DynamicStyles == 1) color.rgb = adjust_text_color(color.rgb);
                // Scaled letters (a stand-in's, FontManager._stand_in, or under
                // set_window_font_scale), or an atlas not three texels a pixel across (a bake that
                // fell to a lower oversampling, FontManager._FIT): the stripes would miss their
                // subpixels. Grey: the mean of the three.
                bool scaled = abs(fw.y / TexelSize.y - 1.0) > SCALED || abs(fw.x / TexelSize.x - 3.0) > 3.0 * SCALED;
                if (Lcd == 1 || scaled) {
                    float l = texture(Texture, Frag_UV.st - vec2(TexelSize.x, 0.0)).a;
                    float r = texture(Texture, Frag_UV.st + vec2(TexelSize.x, 0.0)).a;
                    cov = scaled ? vec3((l + t.a + r) / 3.0)
                                 : (Bgr == 1) ? vec3(r, t.a, l) : vec3(l, t.a, r);
                }
                cov = pow(cov, vec3(1.0 / Gamma));
            }
        }
        float a = color.a;
        Out_Color = vec4(color.rgb * t.rgb, a * t.a);
        Out_Cov   = vec4(cov * a, a * t.a);
    }
    """

    _STOCK_FRAGMENT_SHADER_SRC = WindowRenderer.FRAGMENT_SHADER_SRC

    def __init__(self, window, attach_callbacks: bool = True):
        # Set before super().__init__: it builds the device objects (shader)
        # and the font texture, both of which the overrides below stamp onto
        # these slots.
        self._lcd_ok = False
        self._loc_texel = self._loc_atlas = self._loc_lcd = self._loc_bgr = self._loc_gamma = -1
        self._atlas_texel = (0.0, 0.0)
        super().__init__(window, attach_callbacks=attach_callbacks)
        self._has_overlay = False
        self._scaled_this_frame = False
        self._mask_debug_logged = False

    def process_inputs(self):
        super().process_inputs()
        io = imgui.get_io()
        # The stock backend reports the pointer as (-1, -1) whenever the OS
        # window is not FOCUSED - but mouse hovers an unfocused window just
        # fine, and a pointer at (-1, -1) reads as the top-left corner to
        # titlebar._edge_at (the ↘ resize shape over the whole unfocused
        # studio). While the pointer is over the window (GLFW's HOVERED
        # flag) report its real position, so hover cursors and highlights
        # resolve exactly as they do focused; off the window it stays the
        # stock off-window sentinel.
        if not glfw.get_window_attrib(self.window, glfw.FOCUSED) and \
                glfw.get_window_attrib(self.window, glfw.HOVERED):
            io.mouse_pos = glfw.get_cursor_pos(self.window)
        # Shadow margin (titlebar.window_inset): imgui's display is the
        # CONTENT and the real framebuffer is wider by the inset on every
        # side; the render methods paint into that inset viewport and the
        # pointer shifts back by it. Melty.frame_inset / framebuffer_size
        # carry the two numbers to the masks, tiles, etc.
        from meltygui.core.windowing.titlebar import window_inset
        from meltygui.core.windowing.titlebar import content_origin
        from meltygui.core.melty import Melty
        inset = int(window_inset())
        ox, oy = (int(v) for v in content_origin())
        w, h = io.display_size
        Melty.framebuffer_size = (int(w * io.display_fb_scale[0]), int(h * io.display_fb_scale[1]))
        Melty.frame_inset = inset
        Melty.frame_origin = (ox, oy)
        if inset or ox or oy:
            io.display_size = (max(1.0, w - ox - inset), max(1.0, h - oy - inset))
            mx, my = io.mouse_pos
            if mx > -1e6 and my > -1e6:      # -FLT_MAX / (-1, -1) = off-window stays as is
                io.mouse_pos = (mx - ox, my - oy)
        self._cancel_surface_slide(io)
        # A compositor move/resize grab (gl_gui/wayland_move.py) swallowed a
        # button release, so GLFW's level state - what the stock poll above
        # copies into io.mouse_down - stays PRESS until its next real event.
        import meltygui.core.windowing.wayland_move as wayland_move
        masked = wayland_move.masked_buttons()
        if masked:
            io = imgui.get_io()
            for button in masked:
                if 0 <= button < 3:
                    io.mouse_down[button] = False
        # Orchestrator record/replay: inject the next slice of a replaying
        # orchestration into the SAME handler the stock backend feeds - HERE,
        # before imgui.new_frame, where stock input enters too (GLFW
        # callbacks → handler, this poll → io). An injected event therefore
        # lands in the handler and, through stamp_io right below, in imgui's
        # io in the same frame, and process_frame dispatches it this frame at
        # exactly a real press's moment. (It used to pump from
        # Melty.begin_frame, inside the imgui frame: the handler saw a whole
        # empty frame before imgui did, and on a behind press that
        # handler-only frame raised the window and started the drag on a
        # move handle before the widget under the press was active - the
        # window dragged instead of the value, 09-01.) Then, while a replay
        # or directed task drives, the VIRTUAL cursor / buttons / buttons /
        # chars override the real ones for imgui (the handler side is handled
        # through the input_tap funnel). No-ops otherwise.
        from meltygui.core.automation.orchestration_core import Orchestrator
        Orchestrator.pump()          # engine errors surface if never swallowed here
        try:
            Orchestrator.stamp_io(imgui.get_io())
            if Orchestrator.replaying is not None or Orchestrator._task is not None:
                self.drag_mouse_pos = tuple(imgui.get_io().mouse_pos)
        except Exception:
            pass

    def _create_device_objects(self):
        """Build the LCD program; if the driver can't link it (no dual-source
        blending), fall back to the stock shader + stock blending so text
        still renders, just grayscale."""
        if not glfw.supports_dual_source_blending():
            self._lcd_ok = False
            self.FRAGMENT_SHADER_SRC = self._STOCK_FRAGMENT_SHADER_SRC
            super()._create_device_objects()
            return
        self._text_style_source = adjust_text_color()
        self.FRAGMENT_SHADER_SRC = type(self).FRAGMENT_SHADER_SRC.replace(
            "/* dynamic text policy */", self._text_style_source)
        try:
            super()._create_device_objects()
            if not gl.glGetProgramiv(self._shader_handle, gl.GL_LINK_STATUS):
                raise RuntimeError(gl.glGetProgramInfoLog(self._shader_handle))
            self._loc_texel = gl.glGetUniformLocation(self._shader_handle, "TexelSize")
            self._loc_atlas = gl.glGetUniformLocation(self._shader_handle, "Atlas")
            self._loc_lcd = gl.glGetUniformLocation(self._shader_handle, "Lcd")
            self._loc_bgr = gl.glGetUniformLocation(self._shader_handle, "Bgr")
            self._loc_gamma = gl.glGetUniformLocation(self._shader_handle, "Gamma")
            self._loc_dynamic_styles = gl.glGetUniformLocation(self._shader_handle, "DynamicStyles")
            self._loc_style_context = gl.glGetUniformLocation(self._shader_handle, "StyleContext")
            self._loc_text_contrast = gl.glGetUniformLocation(self._shader_handle, "TextContrast")
            self._lcd_ok = min(self._loc_texel, self._loc_atlas, self._loc_lcd,
                               self._loc_bgr, self._loc_gamma) >= 0
        except Exception as e:
            print(f"SplitOverlayRenderer: LCD text shader unavailable ({e}); "
                  f"falling back to grayscale text")
            self._lcd_ok = False
        if not self._lcd_ok:
            gl.glDeleteProgram(self._shader_handle)
            if self._vao_handle:
                gl.glDeleteVertexArrays(1, [self._vao_handle])
            buffers = [handle for handle in (self._vbo_handle, self._elements_handle) if handle]
            if buffers:
                gl.glDeleteBuffers(len(buffers), buffers)
            self.FRAGMENT_SHADER_SRC = self._STOCK_FRAGMENT_SHADER_SRC
            super()._create_device_objects()

    # Most atlas bytes a frame uploads of a bake that ended beside the frames (stage_font_texture):
    # a large atlas goes up over a few frames instead of stalling one.
    FONT_UPLOAD_BYTES = 8 << 20
    # The atlas texture before the current one (io.fonts.texture_id), deleted when the next
    # arrives: retained views recorded with it are
    # composed once more before they run again (RetainedGui), and bind it.
    _retired_texture = 0

    def refresh_font_texture(self):
        """Upload the atlas as it is now, whole, and free its CPU copy. An atlas already up (a
        surface's renderer after the owner's) is taken as it is."""
        fonts = self.io.fonts
        pixels = fonts.alpha()
        if not len(pixels) and fonts.texture_id:
            self._font_texture = fonts.texture_id
            self._atlas_texel = (1.0 / max(1, fonts.texture_width), 1.0 / max(1, fonts.texture_height))
            return
        width, height = fonts.texture_width, fonts.texture_height
        if not len(pixels):
            width, height, pixels = fonts.get_tex_data_as_alpha8()
        texture = self._coverage_texture(width, height)
        self._upload_rows(texture, pixels, width, 0, height)
        self._take(texture)

    def stage_font_texture(self, job):
        """Upload up to FONT_UPLOAD_BYTES more of the atlas `job` baked (FontManager.dispatch)
        into a texture of its own, kept with the rows up so far in `job.upload`. True when all of
        it is up: FontManager._adopt then takes it."""
        atlas = job.atlas
        width, height = atlas.texture_width, atlas.texture_height
        if job.upload is None:
            job.upload = [self._coverage_texture(width, height), 0]
        texture, row = job.upload
        rows = min(height - row, max(1, self.FONT_UPLOAD_BYTES // max(1, width)))
        self._upload_rows(texture, atlas.alpha(), width, row, rows)
        job.upload[1] = row + rows
        return row + rows >= height

    def take_font_texture(self, job):
        self._take(job.upload[0])
        job.upload = None

    @staticmethod
    def drop_font_texture(job):
        """A bake that is not taken (a scale rebuild under it): what was uploaded of it goes."""
        if job.upload is not None:
            gl.glDeleteTextures([job.upload[0]])
            job.upload = None

    @staticmethod
    def _coverage_texture(width, height):
        """An empty atlas texture: one byte of coverage a texel, read as white with that alpha."""
        last = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteriv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_SWIZZLE_RGBA,
                            [gl.GL_ONE, gl.GL_ONE, gl.GL_ONE, gl.GL_RED])
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R8, width, height, 0, gl.GL_RED, gl.GL_UNSIGNED_BYTE, None)
        gl.glBindTexture(gl.GL_TEXTURE_2D, last)
        return int(texture)

    @staticmethod
    def _upload_rows(texture, pixels, width, row, rows):
        import numpy as np
        last = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
        alignment = gl.glGetIntegerv(gl.GL_UNPACK_ALIGNMENT)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        texels = np.frombuffer(pixels, np.uint8)[row * width:(row + rows) * width]
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, row, width, rows, gl.GL_RED, gl.GL_UNSIGNED_BYTE, texels)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, alignment)
        gl.glBindTexture(gl.GL_TEXTURE_2D, last)

    def _take(self, texture):
        """`texture` is the atlas's from now on, whichever surface's renderer uploaded the one
        before it, which is retired; the atlas's CPU copy goes."""
        cls, fonts = SplitOverlayRenderer, self.io.fonts
        if cls._retired_texture:
            gl.glDeleteTextures([cls._retired_texture])
        cls._retired_texture = fonts.texture_id or 0
        fonts.texture_id = texture
        self._font_texture = texture
        fonts.clear_tex_data()
        self._atlas_texel = (1.0 / max(1, fonts.texture_width), 1.0 / max(1, fonts.texture_height))

    def _bind_text_mode(self) -> int:
        """Blend func + per-frame LCD uniforms for the bound program. Returns
        the font texture id the per-command Atlas uniform compares against,
        or -1 when running the stock shader."""
        # Alpha channel: ONE / ONE_MINUS_SRC_ALPHA (coverage union), never
        # SRC_ALPHA / ONE_MINUS_SRC_ALPHA - that gave dst_a = a² + dst_a-(1-a),
        # so every translucent draw (a texture with alpha, an AA edge, glyph
        # coverage) punched alpha OUT of an opaque framebuffer and, on an
        # ARGB buffer (the frame's Wayland surface, an X11 compositor
        # handing out an ARGB buffer), the desktop showed through. Tiles
        # rendered offscreen start from alpha 0, but with the union rule
        # their alpha is the true coverage, so a blitted alpha lands solid.
        set_decode_uniforms(self._shader_handle)   # Toggles.HLS curve, live
        if not self._lcd_ok:
            gl.glBlendFuncSeparate(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA,
                                   gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            return -1
        from meltygui.core.runtime.toggles import Toggles
        gl.glBlendFuncSeparate(gl.GL_SRC1_COLOR, gl.GL_ONE_MINUS_SRC1_COLOR,
                               gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
        # The shared atlas can be resized by another surface's lazy font load.
        # Its live dimensions, just like its live texture ID, are authoritative:
        # stale texel widths move the LCD taps off their subpixel centres.
        self._atlas_texel = (1.0 / max(1, self.io.fonts.texture_width),
                             1.0 / max(1, self.io.fonts.texture_height))
        gl.glUniform2f(self._loc_texel, *self._atlas_texel)
        gl.glUniform1i(self._loc_dynamic_styles, int(Toggles.dynamic_styles))
        gl.glUniform1i(self._loc_style_context, 1)
        gl.glUniform1f(self._loc_text_contrast, Toggles.dynamic_text_contrast)
        stripes = glfw.text_subpixel(self.window)
        gl.glUniform1i(self._loc_lcd, 1 if stripes else 0)
        gl.glUniform1i(self._loc_bgr, 1 if stripes < 0 else 0)
        gamma = float(Toggles.Fonts.text_gamma)
        gl.glUniform1f(self._loc_gamma, gamma if gamma > 0.0 else 1.0)
        # Surfaces share an atlas: any renderer can replace its texture.
        # Commands use the atlas's live ID, not this renderer's last upload.
        texture = self.io.fonts.texture_id
        return int(texture) if texture is not None else -1

    def begin_frame_split(self) -> None:
        """Snapshot whether the foreground list has content. Call after the UI
        is fully built and before ``imgui.render()``."""
        self._has_overlay = imgui.get_foreground_draw_list().vtx_buffer_size > 0
        self._scaled_this_frame = False

    def render_except_overlay(self, draw_data) -> None:
        self._scale_clip_rects_once(draw_data)
        lists = draw_data.commands_lists
        if self._has_overlay and lists:
            lists = lists[:-1]
        self._render_command_lists(draw_data, lists)

    def render_overlay_only(self, draw_data) -> None:
        if not self._has_overlay:
            return
        self._scale_clip_rects_once(draw_data)
        lists = draw_data.commands_lists
        if not lists:
            self._has_overlay = False
            return

        # If Melty channel-split the foreground list, render each channel
        # with a per-layer stencil mask. Otherwise fall back to a regular draw.
        from meltygui.core.melty import Melty
        ranges = getattr(Melty, "_overlay_channel_ranges", None)
        if ranges:
            self._render_overlay_channels(draw_data, lists[-1], ranges, Melty)
        else:
            self._render_command_lists(draw_data, lists[-1:])
        self._has_overlay = False

    # Pointer slide correction: (surface pointer, relative-motion total) at
    # mouse press, None if held.
    _slide_base = None
    # Last frame's (surface pointer, relative-motion total), and the per-axis
    # relative motion the cursor did NOT follow (clamped at the screen
    # edge) since the press - excluded from the slide.
    _slide_last = None
    _slide_clamped = (0.0, 0.0)
    _slide_screen_origin = None
    _slide_native_sample = None
    SLIDE_DEADBAND = 1.5
    drag_mouse_pos = None

    def _cancel_surface_slide(self, io):
        """Publish drag coordinates through release, while restoring hover IO."""
        down = any(io.mouse_down[i] for i in range(3))
        released = not down and (getattr(self, '_slide_base', None) is not None
                                or self._slide_screen_origin is not None)
        local = tuple(io.mouse_pos)
        SplitOverlayRenderer._update_surface_slide(self, io, down=down or released)
        self.drag_mouse_pos = tuple(io.mouse_pos)
        if released:
            # A release can carry the final movement. Keep it in the gesture's
            # coordinate system even though hover returns to surface coordinates.
            io.mouse_pos = local
            SplitOverlayRenderer._update_surface_slide(self, io, down=False)

    def _update_surface_slide(self, io, *, down):
        """While a mouse button is held, subtract the SURFACE's own motion
        from the pointer. The compositor slides the studio to keep it on
        screen when its surface grows past the workarea (the OS-edge push,
        os_frame); the surface-relative pointer then jumps by the slide
        while the hand did not move — a drag reading that as motion grows
        the window more and is slid again, a feedback snap. The slide is
        the difference between the surface-relative pointer's travel and
        the relative-pointer (screen-space) travel since the press; below
        SLIDE_DEADBAND it is rounding, not a slide. Resets on release, so
        hover after a gesture reads the true pointer again."""
        import meltygui.core.windowing.wayland_move as wayland_move
        from meltygui.core.input.input_handler import pointer_press_token
        press = pointer_press_token()
        if press is not None and getattr(self, '_slide_press', press) != press:
            self._slide_base = self._slide_last = None
            self._slide_clamped = (0.0, 0.0)
            self._slide_screen_origin = self._slide_native_sample = None
        self._slide_press = press
        if not down or not wayland_move.relative_motion_available():
            self._slide_base = None
            self._slide_last = None
            self._slide_clamped = (0.0, 0.0)
            if not down:
                self._slide_screen_origin = None
                self._slide_native_sample = None
                return
            # Native seats deliver only surface-local motion. The geometry feed
            # still tells us how far the surface moved: subtract that change
            # from the drag, without treating a stationary relative pointer as a
            # stationary hand. Keep this baseline local to the window/gesture.
            window = getattr(self, 'window', None)
            generation = (window.cursor_motion_generation
                          if glfw.is_native_window(window) else None)
            sample = self._slide_native_sample
            if generation is not None and sample is not None and sample[0] == generation:
                # Native Wayland retains the last surface-local sample until
                # wl_pointer.motion. A configure/feed update alone must not
                # combine that OLD sample with a NEW surface origin: doing so
                # turns the window's own translation into another phantom slide.
                io.mouse_pos = sample[1]
                return
            import meltygui.core.windowing.geometry_feed as geometry_feed
            from meltygui.core.windowing import melty_windows
            origin = melty_windows.drag_origin(window)
            if origin is None:
                rect = geometry_feed.frame_rect()
                origin = rect[:2] if rect is not None else None
            if origin is None:
                self._slide_screen_origin = None
                return
            if self._slide_screen_origin is None:
                self._slide_screen_origin = origin
            mx, my = io.mouse_pos
            if mx > -1e6 and my > -1e6:
                ox, oy = self._slide_screen_origin
                io.mouse_pos = (mx + origin[0] - ox, my + origin[1] - oy)
                if generation is not None:
                    self._slide_native_sample = (generation, tuple(io.mouse_pos))
            return
        self._slide_screen_origin = None
        self._slide_native_sample = None
        mx, my = io.mouse_pos
        if mx < -1e6 or my < -1e6:
            return
        rel = wayland_move.relative_motion_total()
        if self._slide_base is None:
            self._slide_base = ((mx, my), rel)
            self._slide_last = ((mx, my), rel)
            self._slide_clamped = (0.0, 0.0)
            return
        # The cursor CLAMPED at the screen edge: the hand (relative pointer)
        # keeps moving on an axis while the surface pointer does not move
        # at all on it. That is not the surface sliding — read as one it
        # re-based every root window by the phantom slide each frame (the
        # meltygui windows "slided closed" once the studio filled the
        # display) and pushed the pointer past the edge, so the drag kept
        # going. Excluded from the slide, permanently: the cursor does
        # not owe that motion back.
        if self._slide_last is None:          # hotswapped mid-gesture: start the frame diff here
            self._slide_last = ((mx, my), rel)
        (lx, ly), (lrx, lry) = self._slide_last
        d_rel = (rel[0] - lrx, rel[1] - lry)
        cx, cy = self._slide_clamped
        if d_rel[0] and mx == lx:
            cx += d_rel[0]
        if d_rel[1] and my == ly:
            cy += d_rel[1]
        self._slide_clamped = (cx, cy)
        self._slide_last = ((mx, my), rel)
        (bx, by), (rx0, ry0) = self._slide_base
        slide_x = (mx - bx) - (rel[0] - rx0 - cx)
        slide_y = (my - by) - (rel[1] - ry0 - cy)
        if abs(slide_x) < self.SLIDE_DEADBAND:
            slide_x = 0.0
        if abs(slide_y) < self.SLIDE_DEADBAND:
            slide_y = 0.0
        if slide_x or slide_y:
            io.mouse_pos = (mx - slide_x, my - slide_y)

    @staticmethod
    def _frame_origin():
        """Framebuffer origin of imgui's display: (inset, inset) while the
        frameless window carries its shadow margin, else (0, 0). Viewports
        move by it, scissors add it."""
        from meltygui.core.melty import Melty
        ox, oy = getattr(Melty, "frame_origin", None) or (0, 0)
        return int(ox), int(oy)

    def _render_overlay_channels(self, draw_data, overlay_list, ranges, Melty) -> None:
        """Render the foreground draw list one channel at a time. Channel index
        equals layer_channel(draw_state.layer); the top channel is the unmasked
        global overlay. Each channel renders with stencil set to exclude any
        window whose layer_channel is greater than this channel — so the overlay
        appears 'underneath' higher windows."""
        io = self.io
        display_width, display_height = io.display_size
        fb_scale_x, fb_scale_y = io.display_fb_scale
        fb_width = int(display_width * fb_scale_x)
        fb_height = int(display_height * fb_scale_y)

        if fb_width == 0 or fb_height == 0:
            return

        self._refresh_style_shader()
        common_gl_state_tuple = get_common_gl_state()
        last_program = gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM)
        last_active_texture = gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE)
        last_array_buffer = gl.glGetIntegerv(gl.GL_ARRAY_BUFFER_BINDING)
        last_element_array_buffer = gl.glGetIntegerv(gl.GL_ELEMENT_ARRAY_BUFFER_BINDING)
        last_vertex_array = gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING)
        last_stencil_test = gl.glIsEnabled(gl.GL_STENCIL_TEST)

        gl.glEnable(gl.GL_BLEND)
        gl.glBlendEquation(gl.GL_FUNC_ADD)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_FILL)
        ox, oy = self._frame_origin()
        gl.glViewport(ox, oy, fb_width, fb_height)

        ortho_projection = (ctypes.c_float * 16)(
             2.0 / display_width, 0.0,                   0.0, 0.0,
             0.0,                 2.0 / -display_height, 0.0, 0.0,
             0.0,                 0.0,                  -1.0, 0.0,
            -1.0,                 1.0,                   0.0, 1.0,
        )

        from meltygui.core.runtime.toggles import Toggles
        style_context = 0
        if self._lcd_ok and Toggles.dynamic_styles:
            style_context = self._ensure_style_context(fb_width, fb_height, fb_scale_x, fb_scale_y, ox, oy)
        previous_context = self._bind_style_context(style_context)
        gl.glUseProgram(self._shader_handle)
        gl.glUniform1i(self._attrib_location_tex, 0)
        gl.glUniformMatrix4fv(self._attrib_proj_mtx, 1, gl.GL_FALSE, ortho_projection)
        font_tex = self._bind_text_mode()
        gl.glBindVertexArray(self._vao_handle)

        # Upload the merged foreground vtx/idx buffers once for all channels.
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._vbo_handle)
        gl.glBufferData(
            gl.GL_ARRAY_BUFFER,
            overlay_list.vtx_buffer_size * imgui.VERTEX_SIZE,
            ctypes.c_void_p(overlay_list.vtx_buffer_data),
            gl.GL_STREAM_DRAW,
        )
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, self._elements_handle)
        gl.glBufferData(
            gl.GL_ELEMENT_ARRAY_BUFFER,
            overlay_list.idx_buffer_size * imgui.INDEX_SIZE,
            ctypes.c_void_p(overlay_list.idx_buffer_data),
            gl.GL_STREAM_DRAW,
        )

        gltype = gl.GL_UNSIGNED_SHORT if imgui.INDEX_SIZE == 2 else gl.GL_UNSIGNED_INT

        # Each command's (idx_lo, idx_hi) span in the merged index buffer. The
        # channel ranges are also in index space, so we render the intersection
        # of each command with each channel - splitting fused commands at
        # channel boundaries (a command's texture/clip are uniform over its span,
        # so any sub-range is valid to draw).
        commands = list(overlay_list.commands)
        cmd_spans = []
        running = 0
        for cmd in commands:
            cmd_spans.append((running, running + cmd.elem_count, cmd))
            running += cmd.elem_count

        # (channel, draw_state) for every registered window with a laid-out
        # rect - used to punch holes for windows below each channel. Channels
        # go through Melty.overlay_window_channel - the SAME dense rank map the
        # views routed their overlays with - so the "higher than" comparison
        # below stays exact instead of collapsing at the max_layer clamp.
        top_channel = Melty.max_layer - 1  # global overlay is above all windows
        window_channels = []
        for w in Melty.registered_windows.values():
            ds = getattr(w, "draw_state", None)
            if ds is None or ds.closed:
                continue
            if ds.abs_left is None or ds.abs_top is None or ds.width is None or ds.height is None:
                continue
            window_channels.append((Melty.overlay_channel_for(ds), ds))

        for r in Melty.root_draw_states.values():
            for ds in r:
                if ds is None or ds.closed:
                    continue
                # A window hidden because its spawner scrolled out of view
                # isn't dispatched (no pixels this frame), so its stale rect
                # does not punch stencil holes in lower channels.
                if getattr(ds, "_hidden_offscreen", False):
                    continue
                if ds.abs_left is None or ds.abs_top is None or ds.width is None or ds.height is None:
                    continue
                window_channels.append((Melty.overlay_channel_for(ds), ds))

        if self.debug_static_mask:
            sx, sy, sw, sh = self.debug_static_rect
            # Inject at a non-TOP channel so it can mask the controlled debug
            # content drawn on channel 10 (see Melty.end_frame() rect).
            fake_channel = 20
            fake = _FakeWindowRect(fake_channel, sx, sy, sw, sh)
            window_channels.append((fake_channel, fake))

        if self.debug_overlay_mask and not self._mask_debug_logged:
            self._mask_debug_logged = False
            fbo = gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING)
            # GL_STENCIL_BITS is removed in coreGL; query the bound
            # framebuffer's stencil attachment size instead.
            attachment = gl.GL_STENCIL if fbo == 0 else gl.GL_STENCIL_ATTACHMENT
            try:
                stencil_bits = gl.glGetFramebufferAttachmentParameteriv(
                    gl.GL_DRAW_FRAMEBUFFER, attachment,
                    gl.GL_FRAMEBUFFER_ATTACHMENT_STENCIL_SIZE)
            except Exception as e:
                stencil_bits = f"query-failed({e})"
            non_empty = [(c, s, e) for (c, s, e) in ranges if e > s]

        # Only remember state within this pass: filters/other renderers own it
        # between passes. Stencil setup below can change the scissor box.
        bound_texture = atlas_mode = None
        for channel_idx, idx_lo, idx_hi in ranges:
            if idx_hi <= idx_lo:
                continue
            self._setup_channel_stencil(channel_idx, top_channel, window_channels,
                                        fb_height, fb_scale_x, fb_scale_y, ox, oy)
            scissor_box = None

            for c_lo, c_hi, cmd in cmd_spans:
                seg_lo = max(idx_lo, c_lo)
                seg_hi = min(idx_hi, c_hi)
                if seg_hi <= seg_lo:
                    continue
                texture = cmd.texture_id
                if texture != bound_texture:
                    gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
                    bound_texture = texture
                if font_tex >= 0:
                    mode = int(texture == font_tex)
                    if mode != atlas_mode:
                        gl.glUniform1i(self._loc_atlas, mode)
                        atlas_mode = mode
                x, y, z, w = cmd.clip_rect
                box = (int(x) + ox, int(fb_height - w) + oy, int(z - x), int(w - y))
                if box != scissor_box:
                    gl.glScissor(*box)
                    scissor_box = box
                self._draw_style_elements(overlay_list, cmd.texture_id, seg_lo, seg_hi, gltype)

        if self.debug_overlay_mask:
            self._debug_draw_window_rects(window_channels, fb_height,
                                          fb_scale_x, fb_scale_y)

        if last_stencil_test:
            gl.glEnable(gl.GL_STENCIL_TEST)
        else:
            gl.glDisable(gl.GL_STENCIL_TEST)

        self._unbind_style_context(previous_context)
        restore_common_gl_state(common_gl_state_tuple)
        gl.glUseProgram(last_program)
        gl.glActiveTexture(last_active_texture)
        gl.glBindVertexArray(last_vertex_array)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, last_array_buffer)
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, last_element_array_buffer)

    def _debug_draw_window_rects(self, window_channels, fb_height,
                                 fb_scale_x, fb_scale_y) -> None:
        """Visual debug: draw a bright border around each window rect using the
        EXACT transform _setup_channel_stencil uses to punch stencil holes. If
        these borders line up with the on-screen windows, the stencil holes are
        positioned correctly. Magenta border; thickness scales with channel."""
        gl.glDisable(gl.GL_STENCIL_TEST)
        gl.glEnable(gl.GL_SCISSOR_TEST)
        t = 2
        for win_channel, ds in window_channels:
            x = int(ds.abs_left * fb_scale_x)
            y = int(fb_height - (ds.abs_top + ds.height) * fb_scale_y)
            sw = int(ds.width * fb_scale_x)
            sh = int(ds.height * fb_scale_y)
            if sw <= 0 or sh <= 0:
                continue
            # Color-code by channel so overlapping windows are distinguishable.
            r = 0.2 + 0.8 * ((win_channel * 37) % 100) / 100.0
            g = 0.2 + 0.8 * ((win_channel * 71) % 100) / 100.0
            b = 0.2 + 0.8 * ((win_channel * 13) % 100) / 100.0
            gl.glClearColor(r, g, b, 1.0)
            for bx, by, bw, bh in (
                (x, y + sh - t, sw, t),  # top
                (x, y, sw, t),           # bottom
                (x, y, t, sh),           # left
                (x + sw - t, y, t, sh),  # right
            ):
                gl.glScissor(bx, by, bw, bh)
                gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def _setup_channel_stencil(self, channel_idx, top_channel, window_channels,
                               fb_height, fb_scale_x, fb_scale_y, ox=0, oy=0) -> None:
        """Top channel: no stencil (global overlay, never masked). Otherwise
        stencil=1 everywhere, then punched to 0 inside the rect of every window
        whose layer_channel is greater than this channel. The stencil test then
        accepts only non-zero pixels, hiding the overlay where a higher window
        covers it."""
        higher = [(c, ds) for (c, ds) in window_channels if c > channel_idx]
        if channel_idx >= top_channel or not higher:
            gl.glDisable(gl.GL_STENCIL_TEST)
            return

        gl.glEnable(gl.GL_STENCIL_TEST)
        gl.glStencilMask(0xFF)

        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glClearStencil(1)
        gl.glClear(gl.GL_STENCIL_BUFFER_BIT)

        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glClearStencil(0)
        for win_channel, ds in higher:
            x = int(ds.abs_left * fb_scale_x) + ox
            y = int(fb_height - (ds.abs_top + ds.height) * fb_scale_y) + oy
            sw = int(ds.width * fb_scale_x)
            sh = int(ds.height * fb_scale_y)
            if sw <= 0 or sh <= 0:
                continue
            gl.glScissor(x, y, sw, sh)
            gl.glClear(gl.GL_STENCIL_BUFFER_BIT)

        gl.glStencilFunc(gl.GL_NOTEQUAL, 0, 0xFF)
        gl.glStencilOp(gl.GL_KEEP, gl.GL_KEEP, gl.GL_KEEP)

    def render(self, draw_data) -> None:
        """Drop-in replacement matching the upstream signature; renders all
        lists in a single pass (no split)."""
        self._scale_clip_rects_once(draw_data)
        self._render_command_lists(draw_data, draw_data.commands_lists)
        self._has_overlay = False

    def _scale_clip_rects_once(self, draw_data) -> None:
        if self._scaled_this_frame:
            return
        io = self.io
        draw_data.scale_clip_rects(*io.display_fb_scale)
        self._scaled_this_frame = True

    def _refresh_style_shader(self):
        """A hotswapped text policy replaces the program, retaining the atlas."""
        from meltygui.core.runtime.toggles import Toggles
        initialized = hasattr(self, '_text_style_source')
        if not self._lcd_ok or (initialized and not Toggles.dynamic_styles):
            return
        source = adjust_text_color()
        if (initialized and source == self._text_style_source
                or source == getattr(self, "_failed_text_style_source", None)):
            return
        previous = self.__dict__.copy()
        self._create_device_objects()
        if self._lcd_ok:
            retired = previous
            self._failed_text_style_source = None
        else:
            retired = self.__dict__.copy()
            self.__dict__.update(previous)
            # Keep the last good program, retry only after another source edit.
            self._failed_text_style_source = source
        gl.glDeleteProgram(retired['_shader_handle'])
        gl.glDeleteVertexArrays(1, [retired['_vao_handle']])
        gl.glDeleteBuffers(2, [retired['_vbo_handle'], retired['_elements_handle']])

    def shutdown(self):
        if hasattr(self, '_style_gl'):
            self._style_gl.release()
        super().shutdown()

    _STYLE_CONTEXT_VERT = """
    #version 330 core
    layout(location = 0) in vec4 rect;   // framebuffer px: x0, y0, x1, y1
    layout(location = 1) in vec4 clip;   // framebuffer px: x0, y0, x1, y1
    layout(location = 2) in vec2 extra;  // corner radius px, palette index
    uniform vec2 size;
    out vec4 v_rect; out vec4 v_clip; out vec2 v_extra;
    const vec2 corners[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(0, 1),
                                    vec2(1, 0), vec2(1, 1), vec2(0, 1));
    void main() {
        vec2 p = mix(rect.xy, rect.zw, corners[gl_VertexID]);
        gl_Position = vec4(p / size * 2.0 - 1.0, 0.0, 1.0);
        v_rect = rect; v_clip = clip; v_extra = extra;
    }
    """

    _STYLE_CONTEXT_FRAG = """
    #version 330 core
    in vec4 v_rect; in vec4 v_clip; in vec2 v_extra;
    uniform sampler2D palette;
    out vec4 frag;
    void main() {
        vec2 p = gl_FragCoord.xy;
        if (p.x < v_clip.x || p.y < v_clip.y || p.x > v_clip.z || p.y > v_clip.w) discard;
        vec2 half_size = (v_rect.zw - v_rect.xy) * 0.5;
        float r = min(v_extra.x, min(half_size.x, half_size.y));
        vec2 q = abs(p - (v_rect.xy + v_rect.zw) * 0.5) - (half_size - vec2(r));
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
        float coverage = clamp(0.5 - d, 0.0, 1.0);
        if (coverage <= 0.0) discard;
        frag = vec4(texelFetch(palette, ivec2(int(v_extra.y + 0.5), 0), 0).rgb, coverage);
    }
    """

    def _ensure_style_context(self, fb_width, fb_height, fb_scale_x, fb_scale_y, ox, oy):
        """The text-context layer: every dynamic background this frame,
        painted from the resolved palette (Melty.draw_backgrounds) in
        submission order over the root colour, rounded and clipped as it
        was submitted. Built ONCE per frame (Melty.background_gen); the
        text shader reads it at gl_FragCoord, so it is sized like the
        framebuffer including the viewport origin. Replaces the per-glyph-run
        framebuffer copy (5 GL queries + glCopyTexSubImage2D per line of
        text: 20 ms on a LoRA tree, 09-13). Returns the texture id, 0 when
        there is nothing to read."""
        import numpy as np
        from meltygui.core.graphics.gl_state import GLState
        from meltygui.core.graphics.gl_state import gl_limits
        from meltygui.core.melty import Melty
        gen = Melty.background_gen
        if Melty.dynamic_style_gl is None or not Melty.backgrounds:
            self._style_context_gen = gen
            return 0
        if not hasattr(self, '_style_gl'):
            self._style_gl = GLState()
        width, height = int(ox + fb_width), int(oy + fb_height)
        context = self._style_gl.fbo('text_context', width, height)
        if getattr(self, '_style_context_gen', None) == gen and \
                getattr(self, '_style_context_size', None) == (width, height):
            return context.texture_id
        self._style_context_gen, self._style_context_size = gen, (width, height)

        # Instance rows, framebuffer coordinates (y up, viewport origin in).
        rows = []
        for index, entry in enumerate(Melty.background_rects):
            if entry is None:
                continue
            left, top, w, h, (cl, ct, cr, cb), radius = entry
            rows.append((left * fb_scale_x + ox, fb_height - (top + h) * fb_scale_y + oy,
                         (left + w) * fb_scale_x + ox, fb_height - top * fb_scale_y + oy,
                         cl * fb_scale_x + ox, fb_height - cb * fb_scale_y + oy,
                         cr * fb_scale_x + ox, fb_height - ct * fb_scale_y + oy,
                         radius * fb_scale_x, float(index)))
        instances = np.asarray(rows, dtype=np.float32).reshape(-1, 10)

        def build_program():
            from OpenGL.GL import shaders
            return shaders.compileProgram(
                shaders.compileShader(self._STYLE_CONTEXT_VERT, gl.GL_VERTEX_SHADER),
                shaders.compileShader(self._STYLE_CONTEXT_FRAG, gl.GL_FRAGMENT_SHADER),
                validate=False)  # The VAO is constructed below, after linking.
        program = self._style_gl.get('style_context_program', build_program, gl.glDeleteProgram)

        def build_vao():
            vbo = int(gl.glGenBuffers(1))
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            stride = 10 * 4
            for location, count, offset in ((0, 4, 0), (1, 4, 16), (2, 2, 32)):
                gl.glEnableVertexAttribArray(location)
                gl.glVertexAttribPointer(location, count, gl.GL_FLOAT, gl.GL_FALSE, stride,
                                         ctypes.c_void_p(offset))
                gl.glVertexAttribDivisor(location, 1)
            self._style_context_vbo = vbo
            return (vbo,)
        vao = self._style_gl.vao('style_context_vao', build_vao)
        palette = Melty.dynamic_style_gl.fbo('background_palette', gl_limits()['max_2d'], 1)

        last_program = gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM)
        last_vao = gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING)
        last_array_buffer = gl.glGetIntegerv(gl.GL_ARRAY_BUFFER_BINDING)
        last_texture = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
        last_scissor = gl.glIsEnabled(gl.GL_SCISSOR_TEST)
        last_blend = gl.glIsEnabled(gl.GL_BLEND)
        with context:   # binds the FBO + viewport, restores both on exit
            gl.glDisable(gl.GL_SCISSOR_TEST)
            gl.glClearColor(*Melty.style_context_root)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            if len(instances):
                gl.glEnable(gl.GL_BLEND)
                gl.glBlendFuncSeparate(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA,
                                       gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
                gl.glUseProgram(program)
                gl.glUniform2f(gl.glGetUniformLocation(program, 'size'), float(width), float(height))
                gl.glUniform1i(gl.glGetUniformLocation(program, 'palette'), 0)
                gl.glBindTexture(gl.GL_TEXTURE_2D, palette.texture_id)
                gl.glBindVertexArray(vao)
                gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._style_context_vbo)
                gl.glBufferData(gl.GL_ARRAY_BUFFER, instances.nbytes, instances, gl.GL_STREAM_DRAW)
                gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, len(instances))
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, last_array_buffer)
        gl.glBindVertexArray(last_vao)
        gl.glUseProgram(last_program)
        gl.glBindTexture(gl.GL_TEXTURE_2D, last_texture)
        (gl.glEnable if last_scissor else gl.glDisable)(gl.GL_SCISSOR_TEST)
        (gl.glEnable if last_blend else gl.glDisable)(gl.GL_BLEND)
        return context.texture_id

    def _bind_style_context(self, texture_id):
        """Texture unit 1 = StyleContext for the whole command render."""
        gl.glActiveTexture(gl.GL_TEXTURE1)
        previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        # Even an unused sampler must name a complete texture on Apple's
        # driver. The atlas is already resident; DynamicStyles=0 prevents
        # sampling it as a background when no context texture is needed.
        gl.glBindTexture(gl.GL_TEXTURE_2D, int(texture_id or self.io.fonts.texture_id))
        gl.glActiveTexture(gl.GL_TEXTURE0)
        return previous

    @staticmethod
    def _unbind_style_context(previous):
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)
        gl.glActiveTexture(gl.GL_TEXTURE0)

    def _draw_style_elements(self, draw_list, texture_id, start, end, index_type):
        """One command, one draw. The text shader samples the context layer
        (_ensure_style_context) at gl_FragCoord for what is behind a glyph."""
        gl.glDrawElements(gl.GL_TRIANGLES, end - start, index_type,
                          ctypes.c_void_p(start * imgui.INDEX_SIZE))

    def _render_command_lists(self, draw_data, command_lists) -> None:
        """Body of ProgrammablePipelineRenderer.render, parameterized over
        which command lists to iterate. GL state save/restore is self-contained
        so this is safe to call multiple times per frame."""
        io = self.io

        display_width, display_height = io.display_size
        fb_scale_x, fb_scale_y = io.display_fb_scale
        fb_width = int(display_width * fb_scale_x)
        fb_height = int(display_height * fb_scale_y)

        if fb_width == 0 or fb_height == 0:
            return
        if not command_lists:
            return

        self._refresh_style_shader()
        common_gl_state_tuple = get_common_gl_state()
        last_program = gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM)
        last_active_texture = gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE)
        last_array_buffer = gl.glGetIntegerv(gl.GL_ARRAY_BUFFER_BINDING)
        last_element_array_buffer = gl.glGetIntegerv(gl.GL_ELEMENT_ARRAY_BUFFER_BINDING)
        last_vertex_array = gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING)

        gl.glEnable(gl.GL_BLEND)
        gl.glBlendEquation(gl.GL_FUNC_ADD)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_FILL)

        ox, oy = self._frame_origin()
        gl.glViewport(ox, oy, fb_width, fb_height)

        ortho_projection = (ctypes.c_float * 16)(
             2.0 / display_width, 0.0,                   0.0, 0.0,
             0.0,                 2.0 / -display_height, 0.0, 0.0,
             0.0,                 0.0,                  -1.0, 0.0,
            -1.0,                 1.0,                   0.0, 1.0,
        )

        from meltygui.core.runtime.toggles import Toggles
        style_context = 0
        if self._lcd_ok and Toggles.dynamic_styles:
            style_context = self._ensure_style_context(fb_width, fb_height, fb_scale_x, fb_scale_y, ox, oy)
        previous_context = self._bind_style_context(style_context)
        gl.glUseProgram(self._shader_handle)
        gl.glUniform1i(self._attrib_location_tex, 0)
        gl.glUniformMatrix4fv(self._attrib_proj_mtx, 1, gl.GL_FALSE, ortho_projection)
        font_tex = self._bind_text_mode()
        gl.glBindVertexArray(self._vao_handle)

        # Uploading the next list preserves texture, atlas mode and scissor.
        # Start unknown on every invocation so external GL users stay isolated.
        bound_texture = atlas_mode = scissor_box = None
        for commands in command_lists:
            idx_buffer_offset = 0

            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._vbo_handle)
            gl.glBufferData(
                gl.GL_ARRAY_BUFFER,
                commands.vtx_buffer_size * imgui.VERTEX_SIZE,
                ctypes.c_void_p(commands.vtx_buffer_data),
                gl.GL_STREAM_DRAW,
            )

            gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, self._elements_handle)
            gl.glBufferData(
                gl.GL_ELEMENT_ARRAY_BUFFER,
                commands.idx_buffer_size * imgui.INDEX_SIZE,
                ctypes.c_void_p(commands.idx_buffer_data),
                gl.GL_STREAM_DRAW,
            )

            for command in commands.commands:
                texture = command.texture_id
                if texture != bound_texture:
                    gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
                    bound_texture = texture
                if font_tex >= 0:
                    mode = int(texture == font_tex)
                    if mode != atlas_mode:
                        gl.glUniform1i(self._loc_atlas, mode)
                        atlas_mode = mode
                x, y, z, w = command.clip_rect
                box = (int(x) + ox, int(fb_height - w) + oy, int(z - x), int(w - y))
                if box != scissor_box:
                    gl.glScissor(*box)
                    scissor_box = box

                if imgui.INDEX_SIZE == 2:
                    gltype = gl.GL_UNSIGNED_SHORT
                else:
                    gltype = gl.GL_UNSIGNED_INT

                self._draw_style_elements(commands, command.texture_id,
                                          idx_buffer_offset // imgui.INDEX_SIZE,
                                          idx_buffer_offset // imgui.INDEX_SIZE + command.elem_count, gltype)

                idx_buffer_offset += command.elem_count * imgui.INDEX_SIZE

        self._unbind_style_context(previous_context)
        restore_common_gl_state(common_gl_state_tuple)

        gl.glUseProgram(last_program)
        gl.glActiveTexture(last_active_texture)
        gl.glBindVertexArray(last_vertex_array)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, last_array_buffer)
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, last_element_array_buffer)
