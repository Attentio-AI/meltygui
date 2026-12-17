from __future__ import annotations

import ctypes
import time
from array import array
import traceback
from collections import defaultdict
from math import ceil, floor, radians, tan
from typing import Dict, List, Optional, Tuple

from meltygui.core.graphics import desktop_gl as gl
import meltygui_imgui as imgui

from meltygui.core.melty import Melty
from meltygui.core.cache.tile_marks import snap_int
from meltygui.core.diagnostics.notifications import notify
from meltygui.core.diagnostics.notifications import capture_stack
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.runtime.toggles import shadow_depth_at
from meltygui.core.windowing.glfw_utils import request_render
from meltygui.core.windowing.glfw_utils import print_stack_trace
from meltygui.core.cache.invalidation_tracker import Note

"""
Per-frame depth, shadow, window-occlusion and glow masks for the scene composite.

Each frame: mask_begin_frame sizes _full_mask_tex, views and window chrome emit
add_shadow / add_glow / mask_mark_rect marks, and finalize_captures stamps them
into _full_mask_tex, _win_mask_tex and the glow buffer that the composite reads.
"""

def _create_mask_tex(w: int, h: int, clamp_to_border=False) -> int:
    tex = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R16, w, h, 0, gl.GL_RED, gl.GL_UNSIGNED_SHORT, None)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
    if clamp_to_border:
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_BORDER)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_BORDER)
        gl.glTexParameterfv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_BORDER_COLOR, [0.0, 0.0, 0.0, 0.0])
    else:
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return tex


def _create_fbo_with_tex(tex: int, depth_stencil: bool, w, h) -> Tuple[int, Optional[int]]:
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    gl.glDrawBuffers(1, [gl.GL_COLOR_ATTACHMENT0])

    rbo = None
    if depth_stencil:
        rbo = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, rbo)
        gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH24_STENCIL8, snap_int(w), snap_int(h))
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_STENCIL_ATTACHMENT, gl.GL_RENDERBUFFER, rbo)

    status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    if status != gl.GL_FRAMEBUFFER_COMPLETE:
        print_stack_trace()
        raise RuntimeError(f"FBO incomplete: 0x{status:04X}")
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, Melty.default_framebuffer())
    return fbo, rbo


# Frames dropped from the inner side of an invalidate trace so the notified
# jump target is the CALLER of invalidate - not this file's plumbing, not the
# DrawState.invalidate* shims.
_INVALIDATE_SKIP_FILES = ("blit_offscreen.py", "draw_state.py")
_INVALIDATE_SKIP_FUNCS = ("invalidate", "invalidate_up", "invalidate_parent", "invalidate_by_obj",
                          "invalidate_up_by_obj", "invalidate_all", "invalidate_scrolled_in")


def notify_invalidate_stack(note, draw_state, kind="invalidate"):
    """Toast (tag "invalidate") carrying the caller's stack — click it to open
    the call site in the editor. notify() dedupes repeats of the same site and
    shows a count, so this is safe to call per invalidate."""
    stack = capture_stack(skip_files=_INVALIDATE_SKIP_FILES, skip_funcs=_INVALIDATE_SKIP_FUNCS)
    if not stack:
        return
    name = getattr(note, "name", None) or kind
    view = getattr(getattr(draw_state, "_view_func", None), "__name__", None)
    text = f"{kind}: {name}" + (f"  [{view}]" if view else "")
    notify(text, tint=getattr(note, "tint", (1, 0.6, 0.3))[:3] or (1, 0.6, 0.3),
           tag="invalidate", stack=stack, urgent=False)


class _GLState:
    def __init__(self):
        self.draw_fbo = gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING)
        self.read_fbo = gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING)
        self.viewport = tuple(gl.glGetIntegerv(gl.GL_VIEWPORT))
        self.scissor_enabled = bool(gl.glIsEnabled(gl.GL_SCISSOR_TEST))
        self.scissor_box = tuple(gl.glGetIntegerv(gl.GL_SCISSOR_BOX))
        self.blend_enabled = bool(gl.glIsEnabled(gl.GL_BLEND))
        self.blend_eq_rgb = gl.glGetIntegerv(gl.GL_BLEND_EQUATION_RGB)
        self.blend_eq_a = gl.glGetIntegerv(gl.GL_BLEND_EQUATION_ALPHA)
        self.blend_src_rgb = gl.glGetIntegerv(gl.GL_BLEND_SRC_RGB)
        self.blend_dst_rgb = gl.glGetIntegerv(gl.GL_BLEND_DST_RGB)
        self.blend_src_a = gl.glGetIntegerv(gl.GL_BLEND_SRC_ALPHA)
        self.blend_dst_a = gl.glGetIntegerv(gl.GL_BLEND_DST_ALPHA)
        self.color_mask = tuple(gl.glGetBooleanv(gl.GL_COLOR_WRITEMASK))

    def restore(self):
        gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.draw_fbo)
        gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.read_fbo)
        # gl.glViewport(*self.viewport)
        (gl.glEnable if self.scissor_enabled else gl.glDisable)(gl.GL_SCISSOR_TEST)
        gl.glScissor(*self.scissor_box)
        if self.blend_enabled:
            gl.glEnable(gl.GL_BLEND)
        else:
            gl.glDisable(gl.GL_BLEND)
        gl.glBlendEquationSeparate(self.blend_eq_rgb, self.blend_eq_a)
        gl.glBlendFuncSeparate(
            self.blend_src_rgb, self.blend_dst_rgb, self.blend_src_a, self.blend_dst_a
        )
        gl.glColorMask(*self.color_mask)


# ==============================
# Shader sources + programs
# ==============================
def _compile(shader_type, src: str) -> int:
    s = gl.glCreateShader(shader_type)
    gl.glShaderSource(s, src)
    gl.glCompileShader(s)
    if gl.glGetShaderiv(s, gl.GL_COMPILE_STATUS) != gl.GL_TRUE:
        raise RuntimeError(gl.glGetShaderInfoLog(s).decode("utf-8"))
    return s


def _link(vs: int, fs: int) -> int:
    p = gl.glCreateProgram()
    gl.glAttachShader(p, vs)
    gl.glAttachShader(p, fs)
    gl.glLinkProgram(p)
    if gl.glGetProgramiv(p, gl.GL_LINK_STATUS) != gl.GL_TRUE:
        raise RuntimeError(gl.glGetProgramInfoLog(p).decode("utf-8"))
    gl.glDetachShader(p, vs)
    gl.glDetachShader(p, fs)
    gl.glDeleteShader(vs)
    gl.glDeleteShader(fs)
    return p


_FULLSCREEN_VS = """
#version 330 core
const vec2 V[3] = vec2[3](vec2(-1,-1), vec2(3,-1), vec2(-1,3));
out vec2 vUV;
void main() {
  gl_Position = vec4(V[gl_VertexID], 0, 1);
  vUV = 0.5 * (gl_Position.xy + 1.0);
}
"""

_MASK_FS = """
#version 330 core
uniform float uRankNorm;
out vec4 oColor;
void main(){
  oColor = vec4(uRankNorm, 0.0, 0.0, 1.0);
}
"""

# Rounded rectangle mask shader using SDF
_MASK_ROUNDED_FS = """
#version 330 core
uniform float uRankNorm;
uniform vec2 uRectSize;      // Width and height in pixels
uniform float uCornerRadius; // Corner radius in pixels
uniform float uMargin;
in vec2 vUV;
out vec4 oColor;

float sdRoundedBox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return min(max(q.x, q.y), uMargin) + length(max(q, uMargin)) - r;
}

void main() {
    // Convert UV (0-1) to pixel coordinates centered at rect center
    vec2 pixelPos = (vUV - 0.5) * uRectSize;
    vec2 halfSize = uRectSize * 0.5;

    // Clamp corner radius to half of smallest dimension
    float r = min(uCornerRadius, min(halfSize.x, halfSize.y));

    float d = sdRoundedBox(pixelPos, halfSize, r);

    if (d > 0.0) {
        discard;
    }

    oColor = vec4(uRankNorm, 0.0, 0.0, 1.0);
}
"""

# add_shadow() marks: rank interpolated across the rect from four per-corner
# values - the peeling effect. Smoothstep-bilinear: smoothstep each UV axis,
# then bilinearly mix the corner ranks with the eased axes. That is
# C1-continuous in 2D (zero gradient at every corner, so each corner's depth
# appears as a wide flat shelf before easing toward its neighbours), monotonic
# between adjacent corners, and exactly hits the corner values. A scalar
# offset is just four equal corners, so this one program serves every case;
# uCornerRadius=0 degenerates to the sharp rect (the SDF also discards
# outside the box).
_SHADOW_GRAD_FS = """
#version 330 core
uniform vec4 uRankCorners;   // (TL, TR, BL, BR), screen orientation
uniform vec2 uRectSize;      // Width and height in pixels
uniform float uCornerRadius; // Corner radius in pixels
uniform float uMargin;
uniform sampler2D uWinMask;  // window-occlusion mask (_build_window_mask)
uniform float uWinZ;         // owner window's encoded rank; 1.0 = ungated
uniform vec2 uFBSize;        // full-mask dims, for gl_FragCoord -> mask UV
in vec2 vUV;
out vec4 oColor;

float sdRoundedBox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return min(max(q.x, q.y), uMargin) + length(max(q, uMargin)) - r;
}

void main() {
    vec2 pixelPos = (vUV - 0.5) * uRectSize;
    vec2 halfSize = uRectSize * 0.5;
    float r = min(uCornerRadius, min(halfSize.x, halfSize.y));
    if (sdRoundedBox(pixelPos, halfSize, r) > 0.0) {
        discard;
    }
    // Window occlusion: covered by a window in front of the mark's own.
    if (texture(uWinMask, gl_FragCoord.xy / uFBSize).r > uWinZ + 0.00048) {
        discard;
    }
    // Ease each axis, then bilinear — see the comment block above.
    vec2 t = vUV * vUV * (3.0 - 2.0 * vUV);
    // vUV.y runs bottom-to-top in the framebuffer, while uRankCorners is
    // authored top-first in screen orientation: t.y=1 is the screen TOP row.
    float top    = mix(uRankCorners.x, uRankCorners.y, t.x);
    float bottom = mix(uRankCorners.z, uRankCorners.w, t.x);
    oColor = vec4(mix(bottom, top, t.y), 0.0, 0.0, 1.0);
}
"""

# flush_captures logs its per-pass split for any call slower than this
# (ms) - see the _fc_marks stamps. [text_color=(0.95, 0.55, 0.15)]
_FC_TRACE_MS = 1.0

# Batched rect marks (goggles.Melty.batch_shadow_stamps): the SAME gradient
# as _SHADOW_GRAD_FS, but one instanced quad per mark with the per-mark
# uniforms riding as instance attributes - ~280 marks a frame cost 2.5 ms
# of per-mark GL state on PyOpenGL; batched they are one buffer upload
# and one draw per blend equation. The quad is the mark's rect clipped to
# its scissor (aClip) but vUV stays RECT-relative, so the gradient is
# exact for any size (the per-mark path approximates a 4096 px rect by
# re-evaluating its corners at the clamped edges).
_SHADOW_BATCH_VS = """
#version 330 core
layout(location = 0) in vec4 aRect;    // x0, y0, w, h — framebuffer px, y up
layout(location = 1) in vec4 aClip;    // x0, y0, x1, y1 — rect ∩ scissor
layout(location = 2) in vec4 aRanks;   // (TL, TR, BL, BR) / 65535.5
layout(location = 3) in vec4 aParams;  // corner radius, margin, winZ, unused
uniform vec2 uFBSize;
out vec2 vUV;
flat out vec4 vRanks;
flat out vec4 vParams;
flat out vec2 vRectSize;
void main() {
    vec2 c = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1));
    vec2 p = mix(aClip.xy, aClip.zw, c);
    vUV = (p - aRect.xy) / aRect.zw;
    vRanks = aRanks;
    vParams = aParams;
    vRectSize = aRect.zw;
    gl_Position = vec4(p / uFBSize * 2.0 - 1.0, 0.0, 1.0);
}
"""

_SHADOW_BATCH_FS = """
#version 330 core
uniform sampler2D uWinMask;  // window-occlusion mask (_build_window_mask)
uniform vec2 uFBSize;        // full-mask dims, for gl_FragCoord -> mask UV
in vec2 vUV;
flat in vec4 vRanks;
flat in vec4 vParams;
flat in vec2 vRectSize;
out vec4 oColor;

float sdRoundedBox(vec2 p, vec2 b, float r, float margin) {
    vec2 q = abs(p) - b + r;
    return min(max(q.x, q.y), margin) + length(max(q, margin)) - r;
}

void main() {
    vec2 pixelPos = (vUV - 0.5) * vRectSize;
    vec2 halfSize = vRectSize * 0.5;
    float r = min(vParams.x, min(halfSize.x, halfSize.y));
    if (sdRoundedBox(pixelPos, halfSize, r, vParams.y) > 0.0) {
        discard;
    }
    if (texture(uWinMask, gl_FragCoord.xy / uFBSize).r > vParams.z + 0.00048) {
        discard;
    }
    vec2 t = vUV * vUV * (3.0 - 2.0 * vUV);
    float top    = mix(vRanks.x, vRanks.y, t.x);
    float bottom = mix(vRanks.z, vRanks.w, t.x);
    oColor = vec4(mix(bottom, top, t.y), 0.0, 0.0, 1.0);
}
"""

# add_shadow_shape() marks: arbitrary triangle-strip geometry with a rank per
# VERTEX - the complex-shape sibling of the rect gradient above (compare
# ribbons, future non-rect chrome). Positions arrive pre-transformed to NDC
# within the mark's bbox viewport; rank interpolates linearly (barycentric)
# between vertices, so a caller wanting eased grading samples its curve
# densely (the rect's smoothstep slices already do). Same MAX/MIN rank and
# window-occlusion gate as the rect path - only the geometry source differs.
_SHADOW_SHAPE_VS = """
#version 330 core
layout(location = 0) in vec2 aPos;   // NDC within the mark's bbox viewport
layout(location = 1) in float aRank; // rank pre-normalized to [0, 1]
out float vRank;
void main() {
    vRank = aRank;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

_SHADOW_SHAPE_FS = """
#version 330 core
uniform sampler2D uWinMask;  // window-occlusion mask (_build_window_mask)
uniform float uWinZ;         // owner window's encoded rank; 1.0 = ungated
uniform vec2 uFBSize;        // full-mask dims, for gl_FragCoord -> mask UV
in float vRank;
out vec4 oColor;
void main() {
    if (texture(uWinMask, gl_FragCoord.xy / uFBSize).r > uWinZ + 0.00048) {
        discard;
    }
    oColor = vec4(vRank, 0.0, 0.0, 1.0);
}
"""

# add_glow() marks: a rounded-rect emitter with an inverse-square falloff
# skirt - the same "hot core, long faint tail" profile the old draw-list
# _blur_rect approximated with stacked rects, evaluated per-fragment from the
# SDF instead. The quad is the rect EXPANDED by uRadius on every side; inside
# the rect the profile is 1, outside it decays over uRadius pixels:
#   P(t) = ((1/(1+k*t)**2) - floor) / (1 - floor), where t = d / uRadius
# (k = uFalloff, floor = P at t=1, the tail lands exactly at 0).
#
# Depth gating happens HERE, per fragment, against the finished full depth
# mask (PASS 6 runs after PASS 5): light only lands on receivers whose rank
# sits in [uRankLo, uRankHi] - uRankLo is the emitter's ROOT-window surface
# (anything up the window chain, i.e. windows floating underneath it, gets no
# light) and uRankHi the emitter's own surface plus a hair (views floating
# above the emitter mask the glow instead of being lit through). Needing a
# depth mask per mark is why the gate lives in the stamp and not the
# composite: each mark knows its own band; a single shared glow texture
# couldn't carry per-emitter ranges through additive layers.
_GLOW_FS = """
#version 330 core
uniform vec4 uColor;         // rgb = light color, a = intensity
uniform float uRankLo;       // root-window surface rank (mask-normalized)
uniform float uRankHi;       // emitter surface rank + bias (mask-normalized)
uniform sampler2D uDepthMask;// full R16 rank mask (fb-sized)
uniform sampler2D uWinMask;  // window-occlusion mask (_build_window_mask)
uniform float uWinZ;         // emitter window's encoded rank; 1.0 = ungated
uniform vec2 uGlowSize;      // glow buffer dims, for gl_FragCoord -> mask UV
uniform vec2 uRectSize;      // EXPANDED quad size in glow-buffer pixels
uniform float uCornerRadius; // corner radius of the inner rect, glow px
uniform float uRadius;       // falloff skirt width, glow px
uniform float uFalloff;      // inverse-square hardness k (0 = linear)
uniform int uAreaLight;      // 1 = downward-facing area-light mode
uniform float uAreaHold;     // fraction of uRadius held at full brightness
uniform float uAreaSpread;   // lateral trapezoid widening, px per px of drop
uniform float uAreaFalloff;  // falloff curve exponent past the hold point
uniform float uAreaEdgeBlur; // fan-edge penumbra width, px per px of drop
uniform float uAreaTanA;     // tan(tilt angle); + shears the fan screen-right
uniform int uAreaTopEdge;    // 1 = fan hangs from the rect's TOP edge
uniform int uAreaEdges;      // 1 = emit from the rect's left/right/bottom edges
uniform float uExpand;       // quad expansion around the rect, glow px
uniform int uDebugSolid;     // 1 = hard rect + 30% skirt (positioning debug)
in vec2 vUV;
out vec4 oColor;

float sdRoundedBox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - r;
}

void main() {
    vec2 pixelPos = (vUV - 0.5) * uRectSize;
    vec2 halfSize = uRectSize * 0.5 - vec2(uExpand);
    float r = min(uCornerRadius, min(halfSize.x, halfSize.y));
    float d = sdRoundedBox(pixelPos, halfSize, r);
    // Area-light mode owns its own extent (the trapezoid), so the radial
    // SDF cut must not apply — it truncated the fan's far corners at a
    // hard Euclidean edge before the vertical falloff reached zero.
    if (d >= uRadius && uAreaLight != 1) {
        discard;
    }
    // Receiver depth at this fragment: the glow buffer and the mask cover
    // the same logical framebuffer edge-to-edge, so the fragment's own
    // position over the glow buffer IS the mask UV. (glow_debug_no_mask
    // widens the band to [0, 1] python-side rather than branching here.)
    float receiver = texture(uDepthMask, gl_FragCoord.xy / uGlowSize).r;
    if (receiver < uRankLo || receiver > uRankHi) {
        discard;
    }
    // Window occlusion: no light on (or through) windows in front of the
    // emitter's own window — same normalized UV as the depth sample.
    if (texture(uWinMask, gl_FragCoord.xy / uGlowSize).r > uWinZ + 0.00048) {
        discard;
    }
    float t = clamp(d / max(uRadius, 1.0), 0.0, 1.0);
    float p;
    if (uDebugSolid == 1) {
        p = (d <= 0.0) ? 1.0 : 0.3;
    } else if (uAreaLight == 1) {
        // Downward-facing area light: light falls in a fan BELOW the source
        // edge (vUV.y runs bottom-to-top in the framebuffer, so screen-down
        // is -y). The source edge is the rect's TOP edge when uAreaTopEdge
        // (the fan then washes down THROUGH the rect and past it) or its
        // BOTTOM edge (rect interior stays fully lit, fan starts under it).
        // Brightness holds flat for uAreaHold of the radius, then falls as
        // smoothstep^uAreaFalloff — smooth at both ends (no hard far edge).
        // uAreaTanA shears the whole fan sideways with drop (a tilted
        // light); the side edges get a PENUMBRA that widens with drop
        // (uAreaEdgeBlur px per px, symmetric about the trapezoid edge):
        // razor-sharp at the source, progressively blurrier further down.
        // uAreaEdges instead wraps the light around the rect's LEFT, RIGHT
        // and BOTTOM edges: the same hold+smoothstep^exponent profile, but
        // run on the rounded-box SDF distance (sheared by uAreaTanA as it
        // drops below the TOP edge, so the whole skirt leans with the
        // light) and killed above the top edge — the skirt tapers to
        // nothing over the token's height approaching the top corners, so
        // the top edge itself stays dark.
        if (uAreaEdges == 1) {
            float dropTop = halfSize.y - pixelPos.y;
            if (dropTop <= 0.0) {
                discard;
            }
            if (d <= 0.0) {
                p = 1.0;
            } else {
                vec2 sheared = vec2(pixelPos.x - dropTop * uAreaTanA,
                                    pixelPos.y);
                float d2 = sdRoundedBox(sheared, halfSize, r);
                float t2 = clamp(d2 / max(uRadius, 1.0), 0.0, 1.0);
                p = pow(1.0 - smoothstep(uAreaHold, 1.0, t2),
                        max(uAreaFalloff, 0.01));
                p *= smoothstep(0.0, max(1.0, 2.0 * halfSize.y), dropTop);
                if (p <= 0.0) {
                    discard;
                }
            }
            oColor = vec4(uColor.rgb * uColor.a * p, 1.0);
            return;
        }
        float edgeY = (uAreaTopEdge == 1) ? halfSize.y : -halfSize.y;
        float drop = edgeY - pixelPos.y;
        if (uAreaTopEdge != 1 && d <= 0.0) {
            p = 1.0;
        } else {
            if (drop <= 0.0) {
                discard;
            }
            float tv = clamp(drop / max(uRadius, 1.0), 0.0, 1.0);
            float vert = pow(1.0 - smoothstep(uAreaHold, 1.0, tv),
                             max(uAreaFalloff, 0.01));
            float lat = abs(pixelPos.x - drop * uAreaTanA)
                        - (halfSize.x + drop * uAreaSpread);
            float feather = max(0.5, drop * uAreaEdgeBlur);
            p = vert * (1.0 - smoothstep(-feather, feather, lat));
            if (p <= 0.0) {
                discard;
            }
        }
    } else if (uFalloff > 0.0) {
        float flr = 1.0 / ((1.0 + uFalloff) * (1.0 + uFalloff));
        float iv = 1.0 / ((1.0 + uFalloff * t) * (1.0 + uFalloff * t));
        p = (iv - flr) / (1.0 - flr);
    } else {
        p = 1.0 - t;
    }
    oColor = vec4(uColor.rgb * uColor.a * p, 1.0);
}
"""

def _clip_rect(clip):
    if clip is True:
        draw = imgui.get_window_draw_list()
        return (*draw.get_clip_rect_min(), *draw.get_clip_rect_max())
    return tuple(clip) if clip else None


class TileCacheMasked:
    # Existing desktop instances survive hotswap without an __init__ replay.
    gpu = None
    # Existing live caches acquire per-window backing scale on their next
    # frame after a hotswap; unscaled caches retain their previous behavior.
    _pixel_scale = (1.0, 1.0)
    def __init__(self, gpu=None):
        self.gpu = gpu
        self.enabled: bool = False
        self._frame_id: int = 0
        self._fb_size: Tuple[int, int] = (0, 0)
        self._pixel_scale = (1.0, 1.0)

        # Full depth mask: shadow marks and retained depth marks, read by the composite.
        self._full_mask_tex: Optional[int] = None
        self._full_mask_fbo: Optional[int] = None

        # Window-occlusion mask for shadow and glow stamps (_build_window_mask):
        # each dispatched window's live rect at its paint-order rank.
        self._win_mask_tex: Optional[int] = None
        self._win_mask_fbo: Optional[int] = None
        self._win_mask_size = (0, 0)
        self._win_z_by_ds = {}
        # 256x1 R32F table of the same windows' fb-space rects, one column per
        # mask rank: the specular fade's per-window geometry.
        self._win_rects_tex: Optional[int] = None

        # Standalone shadow marks from add_shadow(): (x, y, w, h, rank,
        # (tl, tr, bl, br), corner_radius, margin, clip_xyxy, tile_key, inset).
        self._shadow_rects: List[tuple] = []

        # Glow marks from add_glow(). They carry colour, so they persist CPU-side,
        # keyed by the emitting draw_state: an emitter's body calls clear_glows()
        # after each run, then re-emits; marks persist while the body is skipped.
        # Each entry: (mark_tuple, emitter_ds, anchor_xy).
        self._glow_rects: List[tuple] = []
        # id(ds) -> (mark, ds, anchor) from the emitter's last body run.
        self._glow_marks_by_emitter: Dict[int, tuple] = {}
        # id(ds) set: emitters whose bodies ran this frame (clear_glows).
        self._glow_cleared: set = set()
        # (id(ds), kind) -> marks emitted this frame: the Toggles.shadow_cap budget.
        self._emit_counts: Dict[tuple, int] = {}
        # Low-res additive light buffer (RGBA16F): rgb = glow light, a = MAX-blended emitter rank.
        self._glow_tex: Optional[int] = None
        self._glow_fbo: Optional[int] = None
        self._glow_size: Tuple[int, int] = (0, 0)
        self._glow_tex_empty: bool = True
        self._prog_glow: Optional[int] = None

        self._prog_mask_rounded: Optional[int] = None
        self._loc_maskr_uRankNorm = None
        self._loc_maskr_uRectSize = None
        self._loc_maskr_uCornerRadius = None
        self._loc_maskr_uMargin = None
        self._prog_shadow_grad: Optional[int] = None
        self._dummy_vao: Optional[int] = None


    @property
    def full_mask_tex(self) -> Optional[int]:
        return self._full_mask_tex

    @property
    def glow_tex(self) -> Optional[int]:
        """The low-res glow light buffer, or None before any glow stamped."""
        return getattr(self, "_glow_tex", None)

    @property
    def glow_active(self) -> bool:
        """True when the glow buffer holds any light this frame."""
        return (getattr(self, "_glow_tex", None) is not None
                and not getattr(self, "_glow_tex_empty", True))

    def set_enabled(self, on: bool) -> None:
        if on and not self.enabled:
            request_render()
        self.enabled = on

    # The caches of the app's OS windows, each with the call that asks for its
    # window's frame (surface.Surface and native_app add and remove their own).
    window_caches: dict = {}


    def invalidate(self, k: str, force=False, do_store=True, frame_delta=0, note=None,
                   stop_at_filled: bool = False) -> None:
        """No per-view tiles remain, so nothing is retired: @gui views track their own
        inputs. With Toggles.InvalidateTracker.enable or invalidate_stack_trace on, the
        caller's stack still reaches the notify column."""
        if Toggles.InvalidateTracker.enable or Toggles.InvalidateTracker.invalidate_stack_trace:
            if note is None:
                note = Note(name="invalidate", tint=(1, 0, 0, 0.1), frame=Melty.frame_count)
            notify_invalidate_stack(note, None)
            Melty.last_print_invalidate = Melty.frame_count


    def invalidate_all(self, other_windows=True) -> None:
        """Repaint this window and, unless other_windows=False, every other OS window."""
        request_render()
        if other_windows:
            for cache, request_window_frame in list(TileCacheMasked.window_caches.items()):
                if cache is not self:
                    cache.invalidate_all(other_windows=False)
                    request_window_frame()


    def cleanup(self) -> None:
        if self.gpu is not None:
            self.gpu.cleanup(self)
            return
        for name in ("_full_mask", "_win_mask", "_glow"):
            fbo, tex = getattr(self, name + "_fbo", None), getattr(self, name + "_tex", None)
            if fbo:
                gl.glDeleteFramebuffers(1, [fbo])
            if tex:
                gl.glDeleteTextures(1, [tex])
            setattr(self, name + "_fbo", None)
            setattr(self, name + "_tex", None)
        for name in ("_prog_mask_rounded", "_prog_shadow_grad", "_prog_glow"):
            if getattr(self, name, None):
                gl.glDeleteProgram(getattr(self, name))
            setattr(self, name, None)
        if getattr(self, "_glow_marks_by_emitter", None):
            self._glow_marks_by_emitter.clear()
        if getattr(self, "_glow_cleared", None):
            self._glow_cleared.clear()
        self._fb_size = (0, 0)
        self._glow_size = (0, 0)
        self._glow_tex_empty = True


    def mask_begin_frame(self, framebuffer_size: Tuple[int, int], pixel_scale=None) -> None:
        """Size _full_mask_tex to the logical framebuffer and clear this frame's marks.

        The shader_library filters in Melty.post_frame (normalize/shadowmap)
        process the mask edge-to-edge in UV space, so it is exactly the logical
        fb size, resized in place (glTexImage2D) to keep its name and FBO valid."""
        fb_w, fb_h = map(int, framebuffer_size)
        if pixel_scale is not None and tuple(pixel_scale) != self._pixel_scale:
            self._pixel_scale = tuple(pixel_scale)
            self.invalidate_all(other_windows=False)
        self._frame_id += 1
        if self.gpu is not None:
            self.gpu.begin_masks(self, fb_w, fb_h)
        elif fb_w > 0 and fb_h > 0 and ((fb_w, fb_h) != self._fb_size or self._full_mask_fbo is None):
            self._fb_size = (fb_w, fb_h)
            if self._full_mask_tex is None or self._full_mask_fbo is None:
                if self._full_mask_tex:
                    gl.glDeleteTextures(1, [self._full_mask_tex])
                if self._full_mask_fbo:
                    gl.glDeleteFramebuffers(1, [self._full_mask_fbo])
                self._full_mask_tex = _create_mask_tex(fb_w, fb_h, clamp_to_border=True)
                self._full_mask_fbo, _ = _create_fbo_with_tex(self._full_mask_tex, False, fb_w, fb_h)
            else:
                gl.glBindTexture(gl.GL_TEXTURE_2D, self._full_mask_tex)
                gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R16, fb_w, fb_h, 0,
                                gl.GL_RED, gl.GL_UNSIGNED_SHORT, None)
                gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self._clear_marks()

    def _clear_marks(self):
        for name in ("_shadow_rects", "_glow_rects", "_glow_cleared", "_depth_frame", "_depth_cleared", "_emit_counts"):
            marks = getattr(self, name, None)
            if marks is not None:
                marks.clear()


    def clear_mask_outside(self, x0: int, y0: int, x1: int, y1: int) -> bool:
        """Zero the full depth mask outside the framebuffer rect
        (x0, y0)-(x1, y1) (fb pixels, origin bottom-left) — the frameless
        window's shadow margin. Windows may overhang the content edge, and
        their marks (and their children's) overhang with them, so the
        margin's depth mask carried plateaus that cast shadows of their
        own out there: button ghosts, a window's drop shadow running on
        to the surface edge. Cleared, the margin only ever sees the
        CONTENT's silhouette — an overhanging window casts from the frame
        edge exactly like the frame does. Four scissored clears; GL state
        restored. Call after the mask is built, before the shadow pass."""
        if self._full_mask_fbo is None:
            return False
        fb_w, fb_h = self._fb_size
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(fb_w, int(x1)), min(fb_h, int(y1))
        strips = [(0, 0, fb_w, y0), (0, y1, fb_w, fb_h - y1),
                  (0, y0, x0, y1 - y0), (x1, y0, fb_w - x1, y1 - y0)]
        strips = [s for s in strips if s[2] > 0 and s[3] > 0]
        if not strips:
            return False
        if self.gpu is not None:
            for rect in strips:
                self.gpu.renderer.clear_rect(self._full_mask_tex, rect)
            self.gpu.full_mask_generation += 1
            return True
        st = _GLState()
        try:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._full_mask_fbo)
            gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
            gl.glClearColor(0.0, 0.0, 0.0, 0.0)
            gl.glEnable(gl.GL_SCISSOR_TEST)
            for sx, sy, sw, sh in strips:
                gl.glScissor(sx, sy, sw, sh)
                gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        finally:
            st.restore()
        return True

    def _emit_cap_hit(self, draw_state, kind: str) -> bool:
        """Per-view budget for shadow/glow marks (Toggles.shadow_cap): one
        draw_state may emit at most cap marks of each kind per frame; past
        it the mark is dropped. Without this, a view whose body emits per
        content item (draw_text per block/symbol) can leak unbounded marks
        into the retained stores, and every retained mark re-stamps every
        finalize. Counts reset each frame (and on clear_glows for that
        view, so a second same-frame body run gets a fresh budget) — the
        budget recycles, next frame's first cap marks win. Ownerless
        one-shot marks (no draw_state) are exempt: they die with the
        frame. Lazily creates the counter dict so a hotswap onto an
        instance whose __init__ predates it just starts empty."""
        if draw_state is None:
            return False
        counts = getattr(self, "_emit_counts", None)
        if counts is None:
            counts = self._emit_counts = {}
        key = (id(draw_state), kind)
        n = counts.get(key, 0)
        if n >= Toggles.shadow_cap:
            return True
        counts[key] = n + 1
        return False

    def add_shadow(
            self, rect: Tuple[float, float, float, float], offset: float = 2.0,
            layer: int = None, depth: int = None, corner_radius: float = 5.0,
            margin: float = 0.0, clip: bool = True, draw_state=None,
            group=None,
    ) -> None:
        """Mark a screen-space rectangle as a shadow caster.

        `offset` is the SIGNED depth delta from the surrounding surface
        (depth, default Melty.shadow_depth). Positive lifts the rect so it
        casts onto its surroundings (default +2, the legacy active-button
        z_offset). NEGATIVE carves a recess: the mark is MIN-blended (it can
        only lower depth), so the surrounding surface casts INTO the rect —
        the sunken-widget look.

        `offset` may also be a 4-tuple (top_left, top_right, bottom_left,
        bottom_right): each corner gets its own depth and the mark's depth
        eases between them across the quad (smoothstep-bilinear — C1-smooth
        in 2D, exact at the corners), so e.g. (0, 0, 0, 8) reads as the
        bottom-right corner peeling up off the surface with the shadow
        widening toward it. All corners <= 0 carves a graded recess
        (MIN-blended, owner-scoped like any inset mark). Mixed signs stamp
        MAX-blended: the raised portion casts, while regions easing below
        the surrounding surface clamp to it rather than carving — stamp a
        second all-negative mark if you want true mixed relief.

        Raised marks stamp into the full depth mask at the end of PASS 5,
        max-blended so they never lower an existing (higher) window mark.
        Neither kind touches the flat mask, so a mark cannot steal tile
        pixels or invalidate anything — safe to call every frame. To keep a
        recess carve from cutting into unrelated windows floating above, an
        owned negative mark lands only in its own tile's cached mask
        (PASS 4); the full mask picks it up through the cached-mask path.
        Ownerless negative marks (no tile recording) stamp the full mask
        directly and are the caller's responsibility to keep topmost.

        Supply draw_state to retain a mark across frames. Use group to
        clear one set of marks independently with clear_shadows.

        rect is (x, y, w, h) in screen coords. layer defaults to
        Melty.paint_rank (the paint-order rank, the same unit as
        depth_and_layer), depth to Melty.shadow_depth, both read at call
        time. clip=True snapshots the LIVE clip rect now and scissors the
        mark with it at draw time; an explicit (x0, y0, x1, y1) tuple clips
        to that rect instead (e.g. a draw-list view's abs_clip_rect);
        False/None disables clipping.
        """
        x, y, w, h = rect
        if w <= 0 or h <= 0:
            return
        if layer is None:
            layer = Melty.paint_rank
        depth_defaulted = depth is None
        if depth_defaulted:
            depth = Melty.shadow_depth
        clip_xyxy = _clip_rect(clip)
        if clip_xyxy is not None and self._fully_clipped(x, y, w, h, clip_xyxy):
            return
        if self._emit_cap_hit(draw_state, "shadow"):
            return
        owner_key = self._mark_owner(draw_state)
        if isinstance(offset, (tuple, list)):
            offs = tuple(float(o) for o in offset)
            if len(offs) != 4:
                raise ValueError(
                    "add_shadow offset must be a scalar or a 4-tuple "
                    "(top_left, top_right, bottom_left, bottom_right)")
            # MIN-blend (recess) only when the whole quad sits at-or-below
            # the surface; any raised corner stamps MAX so the mark can't
            # carve neighbours it eases across.
            inset = all(o <= 0 for o in offs) and any(o < 0 for o in offs)
            ranks = tuple(max(0.0, shadow_depth_at(depth + o, layer))
                          for o in offs)
        else:
            # Scalar offset - the common case, ~100 marks a frame: one rank,
            # four equal entries, no generator round trips.
            o = float(offset)
            inset = o < 0
            rank = max(0.0, shadow_depth_at(depth + o, layer))
            ranks = (rank, rank, rank, rank)
        mark = (x, y, w, h, ranks, corner_radius, margin, clip_xyxy,
                owner_key, inset)
        self._shadow_rects.append(mark)
        # Emitter-keyed retention, mirroring add_glow: on frames where the
        # enclosing tile rebuilds its mask WITHOUT this body running (a
        # neighbour invalidated), the baked raised detail (block peels, chip
        # lifts) drops out of the full mask - shadows and the glow gate
        # stay flat until the body finally runs. Retained raised marks
        # re-stamp into the full mask every finalize (MAX blend =
        # idempotent), keeping them complete on partial-rebuild frames.
        # Insets stay unretained: MIN carves need their owner-scoped
        # cached-mask path to avoid cutting windows floating above.
        if draw_state is not None and not inset:
            self._ensure_glow_state()
            # Anchor carries the emitter's CURRENT shadow rank alongside
            # its position: mark ranks are absolute, so a later z change
            # (another window raised above, this one lowered) re-stamps
            # them via the live-vs-recorded shadow_depth delta - without
            # it, retained marks kept casting at their old high ranks and
            # MAX-punched through windows now floating above. The emitter's
            # own ds only re-stamps depth_and_layer when its wrapper runs,
            # which never happens while an ancestor blit-serves - exactly
            # the frames a z reorder leaves everything cache-served. The
            # ROOT window's ds IS re-stamped every frame (the layer delta),
            # so the anchor also records the root's rank: when the
            # emitter's own delta reads 0 (stale stamp), the root's
            # live-vs-recorded delta supplies the shift instead.
            self._depth_frame.append(
                (mark, draw_state,
                 self._retain_anchor(draw_state, depth_defaulted), group))

    def _retain_anchor(self, draw_state, depth_defaulted):
        """(abs_left, abs_top, emitter_rank, root_rank, depth_defaulted)
        recorded at emit time for retained shadow/glow marks — the baseline
        the PASS 6 re-stamp shifts live ranks against. Rank reads are
        guarded: a transient depth_and_layer failure just disables the
        shift for that mark (None entries)."""
        try:
            _base_rank = float(draw_state.shadow_depth)
        except Exception:
            _base_rank = None
        _root_rank = None
        try:
            _root = self._glow_root_ds(draw_state)
            if _root is not None:
                _root_rank = float(_root.shadow_depth)
        except Exception:
            _root_rank = None
        return (draw_state.abs_left, draw_state.abs_top,
                _base_rank, _root_rank, bool(depth_defaulted))

    def _anchor_rank_shift(self, eds, root_ds, anchor):
        """Live-vs-recorded rank delta for a retained mark. Prefers the
        emitter's own shadow_depth delta (correct whenever its wrapper ran
        this frame — covers intra-window z_offset changes too). When that
        reads 0 the emitter's stamp may simply be stale (ancestor
        blit-served, wrapper never entered), so fall back to the ROOT
        window's delta — live every frame — but only for marks whose depth
        was DEFAULTED at emit time: an explicitly passed depth is the
        caller pinning absolute placement, keep the legacy behavior there.
        Guarded for hotswap-era short anchors (3-tuples predate root_rank)
        and transient shadow_depth failures."""
        try:
            if len(anchor) < 3 or anchor[2] is None:
                return 0.0
            _eds_delta = float(eds.shadow_depth) - anchor[2]
            if _eds_delta:
                return _eds_delta
            if (len(anchor) > 4 and anchor[4]
                    and anchor[3] is not None and root_ds is not None):
                return float(root_ds.shadow_depth) - anchor[3]
        except Exception:
            pass
        return 0.0

    def add_shadow_strip(
            self, points, offset: float = 2.0, layer: int = None,
            depth: int = None, clip: bool = True, draw_state=None,
            group=None,
    ) -> None:
        """add_shadow for a NON-RECT shape: `points` is a triangle strip of
        screen-space (x, y) vertices (len >= 3) — e.g. a band between two
        polylines interleaved top0, bot0, top1, bot1, … Same signed-offset
        semantics as add_shadow: positive lifts the shape so it casts onto
        its surroundings, all-negative carves a recess (MIN-blended,
        owner-scoped like any inset mark), mixed signs stamp MAX-blended.

        `offset` may also be a sequence with one entry PER VERTEX — each
        vertex gets its own depth and the mark interpolates linearly between
        them across every triangle (the strip analog of the rect's
        per-corner 4-tuple; sample your curve densely if you want eased
        grading). Everything else — layer/depth defaults, clip snapshotting,
        tile-bake persistence while recording, draw_state-keyed retention on
        raised marks — matches add_shadow exactly; corner_radius/margin
        don't apply (the strip's own edges are the shape)."""
        pts = [(float(px), float(py)) for (px, py) in points]
        if len(pts) < 3:
            return
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x, y = min(xs), min(ys)
        w, h = max(xs) - x, max(ys) - y
        if w <= 0 or h <= 0:
            return
        if layer is None:
            layer = Melty.paint_rank
        depth_defaulted = depth is None
        if depth_defaulted:
            depth = Melty.shadow_depth
        clip_xyxy = _clip_rect(clip)
        if clip_xyxy is not None and self._fully_clipped(x, y, w, h, clip_xyxy):
            return
        if self._emit_cap_hit(draw_state, "shadow"):
            return
        owner_key = self._mark_owner(draw_state)
        if isinstance(offset, (tuple, list)):
            offs = tuple(float(o) for o in offset)
            if len(offs) != len(pts):
                raise ValueError(
                    "add_shadow_strip offset must be a scalar or a sequence "
                    "with one entry per vertex")
        else:
            offs = (float(offset),) * len(pts)
        inset = all(o <= 0 for o in offs) and any(o < 0 for o in offs)
        ranks = tuple(max(0.0, shadow_depth_at(depth + o, layer))
                      for o in offs)
        shape = tuple((px, py, rk) for (px, py), rk in zip(pts, ranks))
        # Same 10-slot layout as rect marks (every consumer indexes those
        # positionally) + the strip payload at [10]. The rect-only rank
        # 4-tuple is filled with first/last so generic readers see something
        # sane; the stamp code reads the per-vertex ranks from the shape.
        mark = (x, y, w, h, (ranks[0], ranks[-1], ranks[0], ranks[-1]),
                0.0, 0.0, clip_xyxy, owner_key, inset, shape)
        self._shadow_rects.append(mark)
        if draw_state is not None and not inset:
            self._ensure_glow_state()
            self._depth_frame.append(
                (mark, draw_state,
                 self._retain_anchor(draw_state, depth_defaulted), group))

    @staticmethod
    def _retain_group(entry):
        """Retention group of a `_depth_frame` entry — None (the body's
        group) for pre-group entries a hotswap left in the frame list."""
        return entry[3] if len(entry) > 3 else None

    def _ensure_glow_state(self) -> None:
        """Lazily create the glow bookkeeping fields. A hotswap patches
        methods onto a live instance whose __init__ predates them — skipping
        glow silently (or crashing on a missing attr) until the next restart
        is exactly the failure mode this heals: state just starts empty."""
        if getattr(self, "_glow_rects", None) is None:
            self._glow_rects = []
        if getattr(self, "_glow_marks_by_emitter", None) is None:
            self._glow_marks_by_emitter = {}
        if getattr(self, "_glow_cleared", None) is None:
            self._glow_cleared = set()
        if getattr(self, "_glow_tex", "MISSING") == "MISSING":
            self._glow_tex = None
            self._glow_fbo = None
            self._glow_size = (0, 0)
            self._glow_tex_empty = True
        if getattr(self, "_depth_frame", None) is None:
            # Retained depth (add_shadow) marks: same lifecycle as glow -
            # frame list and per-emitter store, cleared/killed by the same
            # protocol.
            self._depth_frame = []
            self._depth_marks_by_emitter = {}
        if getattr(self, "_depth_cleared", None) is None:
            # (id(draw_state), group) pairs whose retained depth marks drop
            # at finalize unless re-emitted this frame - clear_shadows.
            self._depth_cleared = set()
        if getattr(self, "_glow_kill_pending", None) is None:
            # Territory kills observed mid-interaction (mouse down / drag)
            # are DEFERRED here instead of executing - resize drags pass
            # over live glow territory constantly and killing there lost
            # the glow for the whole drag. Flags fire on release unless
            # the emitter re-emitted meanwhile (resize release re-renders
            # the editor, clearing its flag; a quick tab-switch never
            # re-emits, so its flag kills on release).
            self._glow_kill_pending = set()
            self._depth_kill_pending = set()

    @staticmethod
    def _glow_root_ds(ds):
        """ROOT window draw_state enclosing `ds` (ds itself if un-windowed).
        Its live `shadow_depth` property is the glow's floor anchor — the
        same scalar rank its mask rect stamps, so the floor is ALWAYS in
        mask units. (Never derive layers from z_pos: that's the fine-grained
        z clamped to 2048, a different unit from active_layer — feeding it
        into shadow_depth_at put the floor near rank 1.0 and emptied the
        receiver band.)"""
        w = ds
        hops = 0
        while w is not None and hops < 64:
            pw = getattr(w, "parent_window", None)
            if pw is None or pw is w:
                break
            w = pw
            hops += 1
        return w

    @staticmethod
    def _enclosing_window_clip(ds):
        """LIVE clip of the windows enclosing `ds`: the intersection of every
        `parent_window`'s abs_clip_rect up the chain (box ∩ its captured
        clip, shifted with the window's movement). This is the rect the
        emitter's own PIXELS are scissored to, so a retained mark must never
        stamp past it either. None when `ds` sits in no window (root-level
        overlays); an EMPTY rect (x1 <= x0 or y1 <= y0) when the windows no
        longer overlap — the caller skips the mark.

        Why windows only: a non-window ancestor's box does not bound its
        children (the wrapper pushes a clip for closable views alone, and a
        pinned float legitimately overhangs the button it hangs off), while
        a window's box ∩ clip is exactly what its content is clipped to.

        Rows culled by their window's body are the case this exists for
        (global search auto-fits its height to the result count: the
        previous query's row editors below the new bottom never run again,
        nothing repaints their territory, and their chip shadows re-stamped
        under the window every frame)."""
        clip = None
        w = ds
        hops = 0
        while w is not None and hops < 64:
            pw = getattr(w, "parent_window", None)
            if pw is None or pw is w:
                break
            try:
                rect = pw.abs_clip_rect
            except Exception:
                try:
                    _l, _t = pw.abs_left, pw.abs_top
                    _w, _h = pw.width, pw.height
                    rect = ((_l, _t, _l + _w, _t + _h)
                            if _w is not None and _h is not None else None)
                except Exception:
                    rect = None
            if rect is not None:
                clip = (rect if clip is None else
                        (max(clip[0], rect[0]), max(clip[1], rect[1]),
                         min(clip[2], rect[2]), min(clip[3], rect[3])))
            w = pw
            hops += 1
        return clip

    def clear_glows(self, draw_state) -> None:
        """Start of an emitter's glow group for this body run: retained marks
        from its previous run drop at finalize unless re-emitted this frame.
        Call unconditionally at the top of any body that MAY add_glow — a run
        that then emits nothing (feature toggled off, content changed) clears
        its stale glow, while cache-skipped runs never reach this and keep
        glowing."""
        self._ensure_glow_state()
        self._glow_cleared.add(id(draw_state))
        # Also drop marks this SAME ds emitted earlier THIS frame: bodies
        # can run twice a frame (double layout/render passes), and both
        # runs' emissions would otherwise accumulate into the retained
        # buffer - the glow stamped at 2x intensity because the view
        # rendered live, then snapped back to 1x for the cached blit. The
        # last body run is authoritative.
        if self._glow_rects:
            self._glow_rects[:] = [e for e in self._glow_rects
                                   if e[1] is not draw_state]
        if self._depth_frame:
            # Depth marks: the body's group only (group None). Other groups
            # (the wrapper's scrollbar grab) have their own owner, who
            # clears them with clear_shadows - dropping them here would
            # lose a bar emitted earlier this frame, and keep it.
            self._depth_frame[:] = [
                e for e in self._depth_frame
                if not (e[1] is draw_state and self._retain_group(e) is None)]
        # The dropped emissions hand their cap budget back too - the last
        # body run gets the same Toggles.shadow_cap headroom the first had.
        counts = getattr(self, "_emit_counts", None)
        if counts is not None:
            counts.pop((id(draw_state), "shadow"), None)
            counts.pop((id(draw_state), "glow"), None)

    def clear_shadows(self, draw_state, group) -> None:
        """Start of a NON-body owner's retained-depth group for this frame
        (add_shadow's `group`): the marks it retained under `draw_state`
        drop at finalize unless re-emitted this frame, and anything the
        same group emitted earlier THIS frame is dropped too (last emission
        wins, as clear_glows does for bodies). Call it unconditionally
        wherever the group's owner decides whether to draw — the scrollbar
        paths call it before their early returns, so a bar that stops
        drawing (content now fits, scroll disabled, window closed) sheds
        its grab silhouette instead of re-stamping it under the view
        every frame."""
        self._ensure_glow_state()
        self._depth_cleared.add((id(draw_state), group))
        if self._depth_frame:
            self._depth_frame[:] = [
                e for e in self._depth_frame
                if not (e[1] is draw_state and self._retain_group(e) == group)]

    def _fold_depth_retention(self):
        """PASS 6 bookkeeping for retained depth marks, GL-free: apply this
        frame's clears to the per-emitter store, then fold the frame's
        emissions in. The store is keyed (id(draw_state), group) — a body
        run (clear_glows) touches only group None, clear_shadows only its
        own group, and an emission replaces exactly its own group's marks,
        so the scrollbar re-emitting on a served frame never discards the
        body's retained block/gutter marks (and vice versa). Returns the
        set of keys emitted this frame — the re-stamp loop skips those
        (stamped via the fresh path already).

        A store from before the group keys (hotswap: plain id keys) is
        re-keyed as group None on the way in."""
        self._ensure_glow_state()
        retained = self._depth_marks_by_emitter
        for key in list(retained):
            if not isinstance(key, tuple):
                retained[(key, None)] = retained.pop(key)
        pending = self._depth_kill_pending
        for key in list(pending):
            if not isinstance(key, tuple):
                pending.discard(key)
                pending.add((key, None))
        for eid in self._glow_cleared:
            retained.pop((eid, None), None)
        for key in self._depth_cleared:
            retained.pop(key, None)
        emitted = defaultdict(list)
        for entry in self._depth_frame:
            mark, eds, anchor = entry[0], entry[1], entry[2]
            emitted[(id(eds), self._retain_group(entry))].append(
                (mark, eds, anchor))
        for key, entries in emitted.items():
            retained[key] = ([m for m, _d, _a in entries],
                             entries[0][1], entries[0][2])
        return set(emitted)

    def add_glow(
            self, rect: Tuple[float, float, float, float],
            color: Tuple[float, float, float], intensity: float = 1.0,
            radius: float = 24.0, falloff: float = 2.0, offset: float = 2.0,
            layer: int = None, depth: int = None, corner_radius: float = 3.0,
            clip: bool = True, draw_state=None,
    ) -> None:
        """Mark a screen-space rect as a GLOWING light emitter. The rect is
        rendered into the low-res glow light buffer with an inverse-square
        falloff skirt of `radius` px, and the shadow composite adds the
        result as emitted light: it brightens what it lands on and pushes
        back shadow there — the surroundings read as lit by the rect.

        `color` is the light's rgb (0-1); `intensity` scales it. `falloff` is
        the inverse-square hardness (same knob as the old draw-list blur's
        def_line_blur_falloff; 0 = linear fade). `offset`/`layer`/`depth`
        place the EMITTING surface in the depth mask's rank space exactly like
        add_shadow. The light lands only on receivers between the emitter's
        ROOT window surface and the emitter's own surface (per-fragment gate
        against the full depth mask in the stamp shader): windows behind the
        chain get nothing, views floating above the emitter mask it out.
        clip follows add_shadow's convention (True = snapshot the live clip
        now, tuple = explicit, falsy = none).

        Persistence: pass the emitting view's `draw_state` and the mark is
        retained across cache-served frames, re-stamped at the view's live
        position; pair with clear_glows(draw_state) at the top of the body so
        a run that stops emitting drops its stale glow. Without a draw_state
        the mark lasts one frame — re-call every frame, same as add_shadow's
        drag-ghost usage."""
        self._ensure_glow_state()
        x, y, w, h = rect
        if w <= 0 or h <= 0 or intensity <= 0:
            return
        if layer is None:
            layer = Melty.paint_rank
        depth_defaulted = depth is None
        if depth_defaulted:
            depth = Melty.shadow_depth
        clip_xyxy = _clip_rect(clip)
        if clip_xyxy is not None and self._fully_clipped(
                x - radius, y - radius, w + 2 * radius, h + 2 * radius,
                clip_xyxy):
            return
        if self._emit_cap_hit(draw_state, "glow"):
            return
        # Ranks are NOT frozen here - PASS 6 anchors the glow on the LIVE
        # `shadow_depth` of the emitting view and its root window (the same
        # scalar ranks their mask rects stamp), so the band always matches
        # the mask's units and tracks z changes. The mark stores only the
        # RELATIVE offset above the emitting view's surface, plus a
        # record-time absolute rank as the fallback anchor for emitterless
        # marks (no draw_state to read live).
        anchor = (0.0, 0.0)
        if draw_state is not None:
            anchor = self._retain_anchor(draw_state, depth_defaulted)
        abs_rank = max(0.0, shadow_depth_at(depth + offset, layer))
        rgb = (float(color[0]), float(color[1]), float(color[2]))
        mark = (x, y, w, h, rgb, float(intensity),
                float(offset), abs_rank,
                float(radius), float(falloff), float(corner_radius),
                clip_xyxy)
        self._glow_rects.append((mark, draw_state, anchor))

    def _ensure_glow_target(self, fb_w: int, fb_h: int) -> None:
        """(Re)allocate the low-res RGBA16F glow light buffer at the current
        framebuffer size / Toggles.glow_downscale. 16F because alpha carries
        the emitter rank in full-mask units — 8 bits there would re-introduce
        the quantized-depth wobble the R16 mask migration removed."""
        ds_f = max(1, int(Toggles.glow_downscale))
        gw = max(1, int(fb_w) // ds_f)
        gh = max(1, int(fb_h) // ds_f)
        if self._glow_tex is not None and (gw, gh) == self._glow_size:
            return
        if self._glow_tex is None:
            self._glow_tex = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._glow_tex)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_BORDER)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_BORDER)
            gl.glTexParameterfv(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_BORDER_COLOR, [0.0, 0.0, 0.0, 0.0])
        else:
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._glow_tex)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA16F, gw, gh, 0,
                        gl.GL_RGBA, gl.GL_FLOAT, None)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        if self._glow_fbo is None:
            self._glow_fbo, _ = _create_fbo_with_tex(self._glow_tex, False, gw, gh)
        self._glow_size = (gw, gh)
        self._glow_tex_empty = True

    def _stamp_glow_marks(self, glows, dp_x, dp_y, s_x, s_y, fb_w, fb_h):
        """Clear the glow buffer and draw glow marks into it. Each entry is
        (mark, delta, rank, floor, live_clip): mark as built by add_glow
        (x/y/clip in screen coords), delta the emitter's live-position
        offset since record, rank/floor the mask-normalized receiver band
        resolved from LIVE draw_state ranks in PASS 6, live_clip the
        emitter's live rect. Clips apply to the ORIGIN rect only — the
        falloff skirt of whatever survives spills unclipped. Depth gating
        happens per fragment in the shader against the full mask (bound on
        unit 0 — PASS 5 is complete by now). RGB is plain additive; alpha
        is unused. Leaves blend/scissor disabled."""
        if self.gpu is not None:
            return self.gpu.stamp_glows(self, glows, dp_x, dp_y, s_x, s_y, fb_w, fb_h)
        self._ensure_glow_target(fb_w, fb_h)
        gw, gh = self._glow_size
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._glow_fbo)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
        gl.glViewport(0, 0, gw, gh)
        gl.glClearColor(0, 0, 0, 0.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        self._glow_tex_empty = not glows
        if not glows:
            return
        # Screen px -> glow-buffer px: the fb transform, then the downscale.
        sc_x = gw / max(1.0, float(fb_w))
        sc_y = gh / max(1.0, float(fb_h))
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        gl.glUseProgram(self._prog_glow)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D,
                         getattr(self, "_win_mask_tex", None) or 0)
        gl.glUniform1i(self._loc_gl_uWinMask, 1)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._full_mask_tex)
        gl.glUniform1i(self._loc_gl_uDepthMask, 0)
        gl.glUniform2f(self._loc_gl_uGlowSize, float(gw), float(gh))
        _dbg_no_mask = Toggles.glow_debug_no_mask
        gl.glUniform1i(self._loc_gl_uDebugSolid,
                       1 if Toggles.glow_debug_rects else 0)
        gl.glUniform1i(self._loc_gl_uAreaLight,
                       1 if Toggles.glow_area_light else 0)
        gl.glUniform1f(self._loc_gl_uAreaHold,
                       min(0.999, max(0.0, float(Toggles.glow_area_hold))))
        gl.glUniform1f(self._loc_gl_uAreaSpread,
                       max(0.0, float(Toggles.glow_area_spread)))
        gl.glUniform1f(self._loc_gl_uAreaFalloff,
                       max(0.01, float(Toggles.glow_area_falloff)))
        gl.glUniform1f(self._loc_gl_uAreaEdgeBlur,
                       max(0.0, float(Toggles.glow_area_edge_blur)))
        _tan_a = tan(radians(
            min(80.0, max(-80.0, float(Toggles.glow_area_angle)))))
        gl.glUniform1f(self._loc_gl_uAreaTanA, _tan_a)
        gl.glUniform1i(self._loc_gl_uAreaTopEdge,
                       1 if Toggles.glow_area_top_edge else 0)
        gl.glUniform1i(self._loc_gl_uAreaEdges,
                       1 if Toggles.glow_area_edges else 0)
        # Area mode: the tilt shear + spread + penumbra push the fan past
        # the usual `radius` quad expansion - widen the quad so the shear
        # never gets clipped by its own geometry. uExpand tells the shader
        # the actual expansion so it can reconstruct the inner rect.
        _area = bool(Toggles.glow_area_light)
        _ex_mult = (max(1.0, 1.0 + abs(_tan_a)
                        + float(Toggles.glow_area_spread)
                        + float(Toggles.glow_area_edge_blur))
                    if _area else 1.0)
        # Small rank slack above the emitter so coplanar pixels (the band's
        # own glow, sibling text at the same depth) stay lit through R16
        # rounding; ~2 rank units.
        _bias = 2.0 / 65535.5
        for ((sx, sy, sw, sh, rgb, inten, _d_off, _layer_rec, radius, falloff,
              cr, clip_xyxy), delta, rank, floor_rank, live_clip,
             win_z) in glows:
            sx += delta[0]
            sy += delta[1]
            # Clip the ORIGIN rect, never the rendered light: intersect the
            # original rect with the recorded clip (delta-edplied) and the
            # emitter's live rect, then let the clipped rect's skirt spill
            # through - the visible part of the band still lights past a
            # column seam, and a scrolled/clipped-out band emits nothing.
            # (The live-rect term is what makes a freeze-resize column drag
            # track: the body doesn't re-run mid-drag, but resize does.)
            ex1, ey1 = sx + sw, sy + sh
            if clip_xyxy is not None:
                sx = max(sx, clip_xyxy[0] + delta[0])
                sy = max(sy, clip_xyxy[1] + delta[1])
                ex1 = min(ex1, clip_xyxy[2] + delta[0])
                ey1 = min(ey1, clip_xyxy[3] + delta[1])
            if live_clip is not None:
                sx = max(sx, live_clip[0])
                sy = max(sy, live_clip[1])
                ex1 = min(ex1, live_clip[2])
                ey1 = min(ey1, live_clip[3])
            sw, sh = ex1 - sx, ey1 - sy
            if sw <= 0 or sh <= 0:
                continue
            expand = radius * _ex_mult
            x0, y0, x1, y1 = self._screen_rect_to_fb_xyxy(
                sx - expand, sy - expand, sw + 2 * expand, sh + 2 * expand,
                dp_x, dp_y, s_x, s_y, fb_h)
            ix0, iy0 = int(floor(x0 * sc_x)), int(floor(y0 * sc_y))
            ix1, iy1 = int(ceil(x1 * sc_x)), int(ceil(y1 * sc_y))
            iw, ih = max(0, ix1 - ix0), max(0, iy1 - iy0)
            if iw <= 0 or ih <= 0:
                continue
            gl.glViewport(ix0, iy0, iw, ih)
            gl.glUniform4f(self._loc_gl_uColor, rgb[0], rgb[1], rgb[2],
                           float(inten))
            if _dbg_no_mask:
                gl.glUniform1f(self._loc_gl_uRankLo, 0.0)
                gl.glUniform1f(self._loc_gl_uRankHi, 1.0)
                gl.glUniform1f(self._loc_gl_uWinZ, 1.0)
            else:
                gl.glUniform1f(self._loc_gl_uRankLo,
                               max(0.0, float(floor_rank) - _bias))
                gl.glUniform1f(self._loc_gl_uRankHi, float(rank) + _bias)
                gl.glUniform1f(self._loc_gl_uWinZ, float(win_z))
            gl.glUniform2f(self._loc_gl_uRectSize, float(iw), float(ih))
            gl.glUniform1f(self._loc_gl_uCornerRadius,
                           max(0.0, cr * s_x * sc_x))
            gl.glUniform1f(self._loc_gl_uRadius,
                           max(1.0, radius * s_x * sc_x))
            gl.glUniform1f(self._loc_gl_uExpand,
                           max(1.0, expand * s_x * sc_x))
            gl.glUniform1f(self._loc_gl_uFalloff, max(0.0, falloff))
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    def _ensure_batch_state(self) -> None:
        """Program + instanced VAO/VBO for the batched rect marks. Re-keyed
        on the newest uniform's location (hotswap onto a live instance)."""
        if (getattr(self, "_prog_shadow_batch", None) is None
                or getattr(self, "_loc_sb_uFBSize", None) is None):
            vs = _compile(gl.GL_VERTEX_SHADER, _SHADOW_BATCH_VS)
            fs = _compile(gl.GL_FRAGMENT_SHADER, _SHADOW_BATCH_FS)
            self._prog_shadow_batch = _link(vs, fs)
            self._loc_sb_uWinMask = gl.glGetUniformLocation(
                self._prog_shadow_batch, "uWinMask")
            self._loc_sb_uFBSize = gl.glGetUniformLocation(
                self._prog_shadow_batch, "uFBSize")
        if getattr(self, "_batch_vao", None) is None:
            vao = gl.glGenVertexArrays(1)
            vbo = gl.glGenBuffers(1)
            gl.glBindVertexArray(vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            stride = 16 * 4
            for loc in range(4):
                gl.glEnableVertexAttribArray(loc)
                gl.glVertexAttribPointer(loc, 4, gl.GL_FLOAT, gl.GL_FALSE,
                                         stride, ctypes.c_void_p(loc * 16))
                gl.glVertexAttribDivisor(loc, 1)
            gl.glBindVertexArray(self._dummy_vao)
            self._batch_vao = int(vao)
            self._batch_vbo = int(vbo)

    def _stamp_shadow_marks_batched(self, shadows, dp_x, dp_y, s_x, s_y, fb_h,
                                    scissor_fb=None, win_gate=True):
        """Batched twin of _stamp_shadow_marks (Toggles.Melty
        .batch_shadow_stamps): rect marks become instance records — 16
        floats each — drawn as ONE instanced quad strip per blend equation
        (GL_MAX for casters, GL_MIN for insets); strip marks (shape payload)
        still go through the per-mark path. Same GL state contract on exit."""
        # [tint=(0.95, 0.55, 0.15)]
        rank_scale = 1.0 / 65535.5
        _fbw, _fbh = self._fb_size
        max_recs, min_recs, strips = [], [], []
        floor_, ceil_ = floor, ceil
        win_z = {}     # owner key to encoded rank, resolved once per owner
        # Per-frame transform cache keyed on the shadow tuple's identity: the
        # same ~115 marks are stamped up to four times a frame (each
        # pending tile's shadow set, the standalone pass, the depth pass),
        # and only the per-call scissor and the window mask differ.
        _xf = getattr(self, '_stamp_xf_cache', (-1, None))
        if _xf[0] != self._frame_id:
            _xf = self._stamp_xf_cache = (self._frame_id, {})
        _xf = _xf[1]
        _sc_fb = scissor_fb
        _sc_key = None
        for s in shadows:
            if len(s) > 10 and s[10] is not None:
                strips.append(s)
                continue
            base = _xf.get(id(s))
            if base is None:
                (sx, sy, sw, sh, d_and_l, cr, margin, clip_xyxy, _owner,
                 inset) = s[:10]
                x0 = (sx - dp_x) * s_x
                x1 = (sx + sw - dp_x) * s_x
                y0 = fb_h - (sy + sh - dp_y) * s_y
                y1 = fb_h - (sy - dp_y) * s_y
                ix0, iy0 = floor_(x0), floor_(y0)
                ix1, iy1 = ceil_(x1), ceil_(y1)
                if clip_xyxy is not None:
                    cx0, cy0, cx1, cy1 = clip_xyxy
                    own_clip = ((cx0 - dp_x) * s_x, fb_h - (cy1 - dp_y) * s_y,
                                (cx1 - dp_x) * s_x, fb_h - (cy0 - dp_y) * s_y)
                else:
                    own_clip = None
                base = _xf[id(s)] = (
                    s, ix0, iy0, ix1, iy1, own_clip, _owner, inset,
                    (ix0, iy0, ix1 - ix0, iy1 - iy0),
                    (d_and_l[0] * rank_scale, d_and_l[1] * rank_scale,
                     d_and_l[2] * rank_scale, d_and_l[3] * rank_scale,
                     max(0.0, cr) * s_x, margin * s_x))
            _, ix0, iy0, ix1, iy1, own_clip, _owner, inset, rect4, tail6 = base
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            sc = _sc_fb
            if own_clip is not None:
                sc = (own_clip if sc is None else
                      (max(sc[0], own_clip[0]), max(sc[1], own_clip[1]),
                       min(sc[2], own_clip[2]), min(sc[3], own_clip[3])))
            if sc is not None:
                kx0, ky0 = max(ix0, floor_(sc[0])), max(iy0, floor_(sc[1]))
                kx1, ky1 = min(ix1, ceil_(sc[2])), min(iy1, ceil_(sc[3]))
                if kx1 <= kx0 or ky1 <= ky0:
                    continue
            else:
                kx0, ky0, kx1, ky1 = ix0, iy0, ix1, iy1
            if win_gate:
                z = win_z.get(_owner)
                if z is None:
                    z = win_z[_owner] = self._win_z_for_owner(_owner)
            else:
                z = 1.0
            recs = min_recs if inset else max_recs
            recs.extend(rect4)
            recs.append(kx0); recs.append(ky0); recs.append(kx1); recs.append(ky1)
            recs.extend(tail6)
            recs.append(z); recs.append(0.0)
        if max_recs or min_recs:
            self._ensure_batch_state()
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
            gl.glDisable(gl.GL_SCISSOR_TEST)
            gl.glViewport(0, 0, max(1, _fbw), max(1, _fbh))
            gl.glUseProgram(self._prog_shadow_batch)
            _win_tex = getattr(self, "_win_mask_tex", None)
            gl.glActiveTexture(gl.GL_TEXTURE1)
            # WinZ=1 disables occlusion for tile bakes. The sampler still
            # needs a complete texture on Apple even when that branch is off.
            gl.glBindTexture(gl.GL_TEXTURE_2D, _win_tex or 0)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glUniform1i(self._loc_sb_uWinMask, 1)
            gl.glUniform2f(self._loc_sb_uFBSize,
                           float(max(1, _fbw)), float(max(1, _fbh)))
            gl.glBindVertexArray(self._batch_vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._batch_vbo)
            for recs, equation in ((max_recs, gl.GL_MAX), (min_recs, gl.GL_MIN)):
                if not recs:
                    continue
                buf = array('f', recs).tobytes()   # C-speed pack; (c_float*n)(*recs) was 0.1 ms
                gl.glBufferData(gl.GL_ARRAY_BUFFER, len(buf), buf,
                                gl.GL_STREAM_DRAW)
                gl.glBlendEquation(equation)
                gl.glDrawArraysInstanced(gl.GL_TRIANGLE_STRIP, 0, 4,
                                         len(recs) // 16)
            gl.glBindVertexArray(self._dummy_vao)
            gl.glBlendEquation(gl.GL_FUNC_ADD)
            gl.glDisable(gl.GL_BLEND)
        if strips:
            self._stamp_shadow_marks(strips, dp_x, dp_y, s_x, s_y, fb_h,
                                     scissor_fb=scissor_fb, win_gate=win_gate,
                                     _batched=False)

    def _ensure_shape_state(self) -> None:
        """Lazily create the strip-mark program + streaming VAO/VBO (getattr
        pattern: a hotswap patches methods onto a live instance whose
        __init__ predates these fields). Called with SOME vao bound (the
        pass's dummy vao) — creation rebinds it before returning."""
        if (getattr(self, "_prog_shadow_shape", None) is None
                or getattr(self, "_loc_ss_uWinZ", None) is None):
            vs = _compile(gl.GL_VERTEX_SHADER, _SHADOW_SHAPE_VS)
            fs = _compile(gl.GL_FRAGMENT_SHADER, _SHADOW_SHAPE_FS)
            self._prog_shadow_shape = _link(vs, fs)
            self._loc_ss_uWinMask = gl.glGetUniformLocation(
                self._prog_shadow_shape, "uWinMask")
            self._loc_ss_uWinZ = gl.glGetUniformLocation(
                self._prog_shadow_shape, "uWinZ")
            self._loc_ss_uFBSize = gl.glGetUniformLocation(
                self._prog_shadow_shape, "uFBSize")
        if getattr(self, "_shape_vao", None) is None:
            vao = gl.glGenVertexArrays(1)
            if isinstance(vao, (list, tuple)):
                vao = vao[0]
            vbo = gl.glGenBuffers(1)
            if isinstance(vbo, (list, tuple)):
                vbo = vbo[0]
            gl.glBindVertexArray(vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            gl.glEnableVertexAttribArray(0)
            gl.glEnableVertexAttribArray(1)
            gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 12,
                                     ctypes.c_void_p(0))
            gl.glVertexAttribPointer(1, 1, gl.GL_FLOAT, gl.GL_FALSE, 12,
                                     ctypes.c_void_p(8))
            gl.glBindVertexArray(self._dummy_vao)
            self._shape_vao = int(vao)
            self._shape_vbo = int(vbo)

    def _stamp_shadow_marks(self, shadows, dp_x, dp_y, s_x, s_y, fb_h,
                            scissor_fb=None, win_gate=True, _batched=None):
        """Draw add_shadow() marks into the currently bound R16 mask FBO.
        Rect marks take the batched path (_stamp_shadow_marks_batched) under
        Toggles.Melty.batch_shadow_stamps; `_batched=False` is that path
        handing the strip marks back here.
        Raised marks MAX-blend (can only raise depth), inset marks MIN-blend
        (can only lower it — the recess carve); either way stamping the same
        mark into several masks (tile caches in PASS 4 + the full mask in
        PASS 5) is idempotent, and the rounded shader discards outside its
        SDF so MIN never punches the quad corners. scissor_fb optionally
        intersects every mark's own clip with an outer (x0, y0, x1, y1)
        framebuffer-space rect (PASS 4's tile rect). win_gate: fragments
        covered by a window in front of the mark's own (per the
        _build_window_mask rects) discard — full-mask stamps only; PASS 4
        tile bakes pass False (cached masks outlive today's overlaps and are
        z-composited by PASS 5). Leaves scissor disabled and blend restored
        to FUNC_ADD/off."""
        if self.gpu is not None:
            return self.gpu.stamp_shadows(self, shadows, dp_x, dp_y, s_x, s_y, fb_h,
                                          scissor_fb=scissor_fb, win_gate=win_gate)
        if _batched is None:
            from meltygui.core.runtime.toggles import Toggles
            _batched = bool(Toggles.Melty.batch_shadow_stamps)
        if _batched:
            self._stamp_shadow_marks_batched(shadows, dp_x, dp_y, s_x, s_y, fb_h,
                                             scissor_fb=scissor_fb,
                                             win_gate=win_gate)
            return
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        gl.glUseProgram(self._prog_shadow_grad)
        _win_tex = getattr(self, "_win_mask_tex", None)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, _win_tex or 0)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glUniform1i(self._loc_sg_uWinMask, 1)
        _fbw, _fbh = self._fb_size
        gl.glUniform2f(self._loc_sg_uFBSize,
                       float(max(1, _fbw)), float(max(1, _fbh)))
        for s in shadows:
            # Strip marks (add_shadow_strip) ride the same list with a
            # vertex payload at [10]; retained 10-tuples from a pre-strip
            # hotswap era slice cleanly to shape=None.
            (sx, sy, sw, sh, d_and_l, cr, margin, clip_xyxy, _owner,
             inset) = s[:10]
            shape = s[10] if len(s) > 10 else None
            gl.glBlendEquation(gl.GL_MIN if inset else gl.GL_MAX)
            x0, y0, x1, y1 = self._screen_rect_to_fb_xyxy(
                sx, sy, sw, sh, dp_x, dp_y, s_x, s_y, fb_h)
            ix0, iy0 = int(floor(x0)), int(floor(y0))
            ix1, iy1 = int(ceil(x1)), int(ceil(y1))
            iw, ih = max(0, ix1 - ix0), max(0, iy1 - iy0)
            if iw <= 0 or ih <= 0:
                continue
            sc = scissor_fb
            if clip_xyxy is not None:
                cx0, cy0, cx1, cy1 = clip_xyxy
                fx0, fy0, fx1, fy1 = self._screen_rect_to_fb_xyxy(
                    cx0, cy0, cx1 - cx0, cy1 - cy0, dp_x, dp_y, s_x, s_y, fb_h)
                sc = ((fx0, fy0, fx1, fy1) if sc is None else
                      (max(sc[0], fx0), max(sc[1], fy0),
                       min(sc[2], fx1), min(sc[3], fy1)))
            if sc is not None:
                scx0, scy0 = int(floor(sc[0])), int(floor(sc[1]))
                scw = int(ceil(sc[2])) - scx0
                sch = int(ceil(sc[3])) - scy0
                if scw <= 0 or sch <= 0:
                    continue
                gl.glEnable(gl.GL_SCISSOR_TEST)
                gl.glScissor(scx0, scy0, scw, sch)
            else:
                gl.glDisable(gl.GL_SCISSOR_TEST)
            if shape is not None:
                # Strip path: vertices go up as NDC within the mark's bbox
                # viewport with their pre-normalized rank; the shader
                # interpolates rank linearly and applies the same window
                # gate. No >4096 clamp - the scissor bounds fragment size
                # and strip callers are class-band sized, not class-block
                # sized.
                self._ensure_shape_state()
                verts = []
                for (px, py, rk) in shape:
                    fx = (px - dp_x) * s_x
                    fy = fb_h - (py - dp_y) * s_y
                    verts.append(2.0 * (fx - ix0) / iw - 1.0)
                    verts.append(2.0 * (fy - iy0) / ih - 1.0)
                    verts.append(rk / 65535.5)
                gl.glViewport(ix0, iy0, iw, ih)
                gl.glUseProgram(self._prog_shadow_shape)
                gl.glUniform1i(self._loc_ss_uWinMask, 1)
                gl.glUniform2f(self._loc_ss_uFBSize,
                               float(max(1, _fbw)), float(max(1, _fbh)))
                gl.glUniform1f(self._loc_ss_uWinZ,
                               self._win_z_for_owner(_owner)
                               if win_gate else 1.0)
                buf = (ctypes.c_float * len(verts))(*verts)
                gl.glBindVertexArray(self._shape_vao)
                gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._shape_vbo)
                gl.glBufferData(gl.GL_ARRAY_BUFFER, len(verts) * 4, buf,
                                gl.GL_STREAM_DRAW)
                gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, len(shape))
                gl.glBindVertexArray(self._dummy_vao)
                continue
            if (iw > 4096 or ih > 4096) and sc is not None:
                # A mark the size of a whole cache block can exceed GL
                # viewport limits. Clamp it to the scissor plus a margin
                # (off-screen depth still leaks into view near the edges),
                # re-evaluating the corner ranks at the clamped edges with
                # the same smoothstep-bilinear the shader applies - exact at
                # the new corners, the shader re-eases the interior, which
                # only nudges mid-span values.
                _m = 256.0
                nx0 = max(ix0, int(floor(sc[0] - _m)))
                ny0 = max(iy0, int(floor(sc[1] - _m)))
                nx1 = min(ix1, int(ceil(sc[2] + _m)))
                ny1 = min(iy1, int(ceil(sc[3] + _m)))
                if nx1 <= nx0 or ny1 <= ny0:
                    continue

                def _ss(t):
                    t = min(1.0, max(0.0, t))
                    return t * t * (3.0 - 2.0 * t)

                _tl, _tr, _bl, _br = d_and_l

                def _ev(su, sv):
                    top = _tl + (_tr - _tl) * su
                    bot = _bl + (_br - _bl) * su
                    return bot + (top - bot) * sv

                su0, su1 = _ss((nx0 - ix0) / iw), _ss((nx1 - ix0) / iw)
                sv0, sv1 = _ss((ny0 - iy0) / ih), _ss((ny1 - iy0) / ih)
                d_and_l = (_ev(su0, sv1), _ev(su1, sv1),
                           _ev(su0, sv0), _ev(su1, sv0))
                ix0, iy0, ix1, iy1 = nx0, ny0, nx1, ny1
                iw, ih = ix1 - ix0, iy1 - iy0
            gl.glViewport(ix0, iy0, iw, ih)
            # d_and_l is the per-corner rank 4-tuple (tl, tr, bl, br); the
            # gradient shader eases between them (smoothstep-bilinear), and a
            # scalar offset arrives as four equal corners - one shader for
            # every mark, cr=0 just means sharp corners.
            gl.glUseProgram(self._prog_shadow_grad)
            gl.glUniform1f(self._loc_sg_uWinZ,
                           self._win_z_for_owner(_owner) if win_gate else 1.0)
            gl.glUniform4f(self._loc_sg_uRankCorners,
                           float(d_and_l[0]) / 65535.5,
                           float(d_and_l[1]) / 65535.5,
                           float(d_and_l[2]) / 65535.5,
                           float(d_and_l[3]) / 65535.5)
            gl.glUniform2f(self._loc_sg_uRectSize, float(iw), float(ih))
            gl.glUniform1f(self._loc_sg_uCornerRadius, max(0.0, cr) * s_x)
            gl.glUniform1f(self._loc_sg_uMargin, margin * s_x)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glBlendEquation(gl.GL_FUNC_ADD)
        gl.glDisable(gl.GL_BLEND)

    def _build_window_mask(self, dp_x, dp_y, s_x, s_y, fb_w, fb_h):
        """Window-occlusion mask for shadow/glow stamps: every dispatched
        window (Melty.paint_ordered_ds — roots + nested, exact visual z
        order) draws its LIVE rounded rect back to front at rank (i+1)/1024
        into an R16 mask. A stamp fragment whose mask value exceeds its own
        window's rank is covered by a window in front and discards in the
        shader — the same occlusion the z-ordered PASS 5 overwrite gives
        regular view marks, but from live rects, so it holds mid-resize and
        for retained re-stamps whose recorded ranks predate a z reorder."""
        if (getattr(self, "_win_mask_tex", None) is None
                or getattr(self, "_win_mask_size", None) != (fb_w, fb_h)):
            if getattr(self, "_win_mask_tex", None):
                gl.glDeleteTextures(1, [self._win_mask_tex])
            if getattr(self, "_win_mask_fbo", None):
                gl.glDeleteFramebuffers(1, [self._win_mask_fbo])
            self._win_mask_tex = _create_mask_tex(fb_w, fb_h,
                                                  clamp_to_border=True)
            self._win_mask_fbo, _ = _create_fbo_with_tex(
                self._win_mask_tex, False, fb_w, fb_h)
            self._win_mask_size = (fb_w, fb_h)
        self._win_z_by_ds = {}
        # Per-window fb-space rects, indexed by the same z rank as mask
        # stamps ((i+1)/1024): the specular pass in ShadowComposite decodes
        # the mask rank at a fragment back to an index and texelFetches the
        # owning window's rect from this 256x1 RGBA32F texture to compute
        # its fade analytically from the window's lit corner - pre-supplied
        # geometry, not depth buffer walks (which either run per-pixel or
        # wobble as views move, depending on sample anchoring).
        _spec_rects = []
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._win_mask_fbo)
        gl.glViewport(0, 0, fb_w, fb_h)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glColorMask(gl.GL_TRUE, gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        gl.glUseProgram(self._prog_mask_rounded)
        gl.glUniform1f(self._loc_maskr_uMargin, 0.0)
        z = 0
        for wds in (getattr(Melty, "paint_ordered_ds", None) or ()):
            try:
                if (wds is None or wds.abs_closed or wds.closed
                        or getattr(wds, "_hidden_offscreen", False)):
                    continue
                wl, wt = wds.abs_left, wds.abs_top
                ww, wh = wds.width, wds.height
                if ww is None or wh is None or ww <= 0 or wh <= 0:
                    continue
            except Exception:
                continue
            z += 1
            zn = z / 1024.0
            self._win_z_by_ds[id(wds)] = zn
            x0, y0, x1, y1 = self._screen_rect_to_fb_xyxy(
                wl, wt, ww, wh, dp_x, dp_y, s_x, s_y, fb_h)
            if len(_spec_rects) < 256:
                _spec_rects.append((x0, y0, x1, y1))
            ix0, iy0 = int(floor(x0)), int(floor(y0))
            iw = max(0, int(ceil(x1)) - ix0)
            ih = max(0, int(ceil(y1)) - iy0)
            if iw <= 0 or ih <= 0:
                continue
            gl.glViewport(ix0, iy0, iw, ih)
            gl.glUniform1f(self._loc_maskr_uRankNorm, zn)
            gl.glUniform2f(self._loc_maskr_uRectSize, float(iw), float(ih))
            gl.glUniform1f(self._loc_maskr_uCornerRadius,
                           max(0.0, float(getattr(wds, "corner_radius", 6.0)
                                          or 0.0)) * s_x)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)

        # Upload the rect table (4KB, whole 256-slot row every frame so
        # stale slots from last frame's larger window count are zeroed).
        if getattr(self, "_win_rects_tex", None) is None:
            self._win_rects_tex = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._win_rects_tex)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER,
                               gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER,
                               gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S,
                               gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T,
                               gl.GL_CLAMP_TO_EDGE)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA32F, 256, 1, 0,
                            gl.GL_RGBA, gl.GL_FLOAT, None)
        flat = [0.0] * (256 * 4)
        for i, (rx0, ry0, rx1, ry1) in enumerate(_spec_rects):
            flat[i * 4:i * 4 + 4] = (rx0, ry0, rx1, ry1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._win_rects_tex)
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 256, 1,
                           gl.GL_RGBA, gl.GL_FLOAT,
                           (ctypes.c_float * len(flat))(*flat))

    def _pixels_preserved(self, eds):
        """True when the retained emitter `eds`'s pixels are authoritative
        this frame WITHOUT its body having run — the false-positive shield
        for the territory kill. Walk the _parent chain up to the deepest
        node reached this frame (last_seen == frame_count):

        - it IS the emitter → alive (fresh render or its own blit);
        - it was reached and SERVED ITS CACHE (_blit_served_frame == now) →
          the blit carried the whole subtree, emitter included, intact —
          the "window re-captured around a doubly-cache-served descendant"
          case that used to read as inactive and kill the glow;
        - it was reached and ran its BODY without the emitter's branch being
          reached → the body chose different children (tab switch, content
          swap, culled branch) → NOT preserved; the kill may proceed.

        Bodies never stamp _blit_served_frame, so a swap can't shadow as a
        blit. Nodes below the deepest reached one are stale by construction,
        so the first hit decides."""
        now = Melty.frame_count
        node, hops = eds, 0
        while node is not None and hops < 64:
            if getattr(node, "last_seen", None) == now:
                return (node is eds
                        or getattr(node, "_blit_served_frame", None) == now)
            parent = getattr(node, "_parent", None)
            if parent is None or parent is node:
                break
            node = parent
            hops += 1
        return False

    def _branch_dropped(self, eds):
        """True when an ANCESTOR of the retained emitter `eds` ran its body
        this frame without reaching `eds` — the emitter's branch was not
        drawn (a tab switch, a content swap, a culled child): none of its
        pixels are on screen, so its retained marks must not cast either.
        The complement of _pixels_preserved's body-run case, returned as a
        pseudo territory hit (the ancestor's rect, its draw_state) so the
        kill takes the same settle path as a capture hit.

        Why the capture-hit test alone missed it (09-12): a tab switched
        BACK to a pane seen before serves that pane's tile from the blit
        cache — nothing is captured over the hidden pane's territory, so
        its gutter / scrollbar / symbol marks stayed retained and were
        re-stamped every frame at their old rects, under the other tab
        (the meltygui code editor's compare split showed the hidden tab's
        scrollbar grab and gutter bars). Nothing reached at all (the
        window not drawn this frame) is NOT a drop: the emitter may still
        be shown by a frozen tile."""
        now = Melty.frame_count
        node, hops = eds, 0
        while node is not None and hops < 64:
            if getattr(node, "last_seen", None) == now:
                if node is eds or getattr(node, "_blit_served_frame", None) == now:
                    return None
                try:
                    return (node.abs_left, node.abs_top,
                            node.abs_left + node.width, node.abs_top + node.height,
                            self._glow_root_ds(node), frozenset(), node)
                except Exception:
                    return None
            parent = getattr(node, "_parent", None)
            if parent is None or parent is node:
                break
            node = parent
            hops += 1
        return None

    def _win_z_for_ds(self, ds):
        """Encoded window-mask rank of the nearest enclosing dispatched
        window of `ds`; 1.0 (never masked) when unresolvable."""
        zs = getattr(self, "_win_z_by_ds", None)
        if not zs or ds is None:
            return 1.0
        hops = 0
        while ds is not None and hops < 64:
            z = zs.get(id(ds))
            if z is not None:
                return z
            pw = getattr(ds, "parent_window", None)
            if pw is None or pw is ds:
                break
            ds = pw
            hops += 1
        return 1.0

    def _mark_owner(self, draw_state):
        """What a fresh add_shadow / add_shadow_strip mark records as its
        owner (slot 8): the emitter's own draw_state when one was passed, else
        the WINDOW whose body is running (Melty.melty_window_stack). An
        ownerless mark reads as TOPMOST in _win_z_for_owner, which cast the
        panes' shadows over a nested context menu (Lukas 09-12)."""
        if draw_state is not None:
            return draw_state
        stack = Melty.melty_window_stack
        return stack[-1] if stack else None

    def _win_z_for_owner(self, owner):
        if owner is None:
            return 1.0
        return self._win_z_for_ds(owner)

    @staticmethod
    def _fully_clipped(
            x: float,
            y: float,
            w: float,
            h: float,
            clip_xyxy: Tuple[float, float, float, float],
    ) -> bool:
        if clip_xyxy is None:
            return False
        cx0, cy0, cx1, cy1 = clip_xyxy
        x0 = max(x, cx0)
        y0 = max(y, cy0)
        x1 = min(x + w, cx1)
        y1 = min(y + h, cy1)
        return x1 <= x0 or y1 <= y0

    @staticmethod
    def _get_draw_xform():
        """Screen (imgui/content) → framebuffer transform. With a shadow
        margin (Melty.frame_inset) the content sits inset in a larger
        framebuffer (Melty.framebuffer_size): the inset rides as a negative
        display_pos so _screen_rect_to_fb_xyxy lands content coords on the
        right texels, and fb_h is the REAL height for the y flip."""
        dd = imgui.get_draw_data()
        dp_x, dp_y = dd.display_pos
        s_x, s_y = imgui.get_io().display_fb_scale
        ox, oy = getattr(Melty, "frame_origin", None) or (0, 0)
        dp_x -= int(ox) / s_x
        dp_y -= int(oy) / s_y
        real = getattr(Melty, "framebuffer_size", None)
        if real:
            fb_w, fb_h = snap_int(real[0]), snap_int(real[1])
        else:
            fb_w = snap_int(dd.display_size[0] * s_x)
            fb_h = snap_int(dd.display_size[1] * s_y)
        return dp_x, dp_y, s_x, s_y, fb_w, fb_h

    @staticmethod
    def _screen_rect_to_fb_xyxy(x, y, w, h, dp_x, dp_y, s_x, s_y, fb_h):
        x0 = (x - dp_x) * s_x
        x1 = (x + w - dp_x) * s_x
        y_top0 = (y - dp_y) * s_y
        y_top1 = (y + h - dp_y) * s_y
        y0 = fb_h - y_top1
        y1 = fb_h - y_top0
        return (x0, y0, x1, y1)

    def _ensure_programs(self):
        if self._dummy_vao is None:
            vao = gl.glGenVertexArrays(1)
            if isinstance(vao, (list, tuple)):
                vao = vao[0]
            self._dummy_vao = int(vao)

        gl.glBindVertexArray(self._dummy_vao)

        if self._prog_mask_rounded is None:
            vs = _compile(gl.GL_VERTEX_SHADER, _FULLSCREEN_VS)
            fs = _compile(gl.GL_FRAGMENT_SHADER, _MASK_ROUNDED_FS)
            self._prog_mask_rounded = _link(vs, fs)
            self._loc_maskr_uRankNorm = gl.glGetUniformLocation(self._prog_mask_rounded, "uRankNorm")
            self._loc_maskr_uRectSize = gl.glGetUniformLocation(self._prog_mask_rounded, "uRectSize")
            self._loc_maskr_uCornerRadius = gl.glGetUniformLocation(self._prog_mask_rounded, "uCornerRadius")
            self._loc_maskr_uMargin = gl.glGetUniformLocation(self._prog_mask_rounded, "uMargin")

        if self._prog_shadow_grad is None:
            vs = _compile(gl.GL_VERTEX_SHADER, _FULLSCREEN_VS)
            fs = _compile(gl.GL_FRAGMENT_SHADER, _SHADOW_GRAD_FS)
            self._prog_shadow_grad = _link(vs, fs)
            self._loc_sg_uRankCorners = gl.glGetUniformLocation(self._prog_shadow_grad, "uRankCorners")
            self._loc_sg_uRectSize = gl.glGetUniformLocation(self._prog_shadow_grad, "uRectSize")
            self._loc_sg_uCornerRadius = gl.glGetUniformLocation(self._prog_shadow_grad, "uCornerRadius")
            self._loc_sg_uMargin = gl.glGetUniformLocation(self._prog_shadow_grad, "uMargin")
            self._loc_sg_uWinMask = gl.glGetUniformLocation(self._prog_shadow_grad, "uWinMask")
            self._loc_sg_uWinZ = gl.glGetUniformLocation(self._prog_shadow_grad, "uWinZ")
            self._loc_sg_uFBSize = gl.glGetUniformLocation(self._prog_shadow_grad, "uFBSize")

        # Re-key based on the NEWEST uniform's location, not just program
        # presence: a hotswap onto a live instance can leave an OLD glow
        # program (compiled from a previous _GLOW_FS with different uniforms)
        # cached - the new stamp code would then set uniforms that were
        # never fetched and die. Bump the probed name as _GLOW_FS grows.
        if (getattr(self, "_prog_glow", None) is None
                or getattr(self, "_loc_gl_uAreaEdges", None) is None):
            if getattr(self, "_prog_glow", None):
                gl.glDeleteProgram(self._prog_glow)
            vs = _compile(gl.GL_VERTEX_SHADER, _FULLSCREEN_VS)
            fs = _compile(gl.GL_FRAGMENT_SHADER, _GLOW_FS)
            self._prog_glow = _link(vs, fs)
            self._loc_gl_uColor = gl.glGetUniformLocation(self._prog_glow, "uColor")
            self._loc_gl_uRankLo = gl.glGetUniformLocation(self._prog_glow, "uRankLo")
            self._loc_gl_uRankHi = gl.glGetUniformLocation(self._prog_glow, "uRankHi")
            self._loc_gl_uDepthMask = gl.glGetUniformLocation(self._prog_glow, "uDepthMask")
            self._loc_gl_uWinMask = gl.glGetUniformLocation(self._prog_glow, "uWinMask")
            self._loc_gl_uWinZ = gl.glGetUniformLocation(self._prog_glow, "uWinZ")
            self._loc_gl_uGlowSize = gl.glGetUniformLocation(self._prog_glow, "uGlowSize")
            self._loc_gl_uRectSize = gl.glGetUniformLocation(self._prog_glow, "uRectSize")
            self._loc_gl_uCornerRadius = gl.glGetUniformLocation(self._prog_glow, "uCornerRadius")
            self._loc_gl_uRadius = gl.glGetUniformLocation(self._prog_glow, "uRadius")
            self._loc_gl_uFalloff = gl.glGetUniformLocation(self._prog_glow, "uFalloff")
            self._loc_gl_uDebugSolid = gl.glGetUniformLocation(self._prog_glow, "uDebugSolid")
            self._loc_gl_uAreaLight = gl.glGetUniformLocation(self._prog_glow, "uAreaLight")
            self._loc_gl_uAreaHold = gl.glGetUniformLocation(self._prog_glow, "uAreaHold")
            self._loc_gl_uAreaSpread = gl.glGetUniformLocation(self._prog_glow, "uAreaSpread")
            self._loc_gl_uAreaFalloff = gl.glGetUniformLocation(self._prog_glow, "uAreaFalloff")
            self._loc_gl_uAreaEdgeBlur = gl.glGetUniformLocation(self._prog_glow, "uAreaEdgeBlur")
            self._loc_gl_uAreaTanA = gl.glGetUniformLocation(self._prog_glow, "uAreaTanA")
            self._loc_gl_uAreaTopEdge = gl.glGetUniformLocation(self._prog_glow, "uAreaTopEdge")
            self._loc_gl_uExpand = gl.glGetUniformLocation(self._prog_glow, "uExpand")
            self._loc_gl_uAreaEdges = gl.glGetUniformLocation(self._prog_glow, "uAreaEdges")


    def finalize_captures(self, framebuffer_size: Tuple[int, int]) -> None:
        """Stamp this frame's shadow, retained depth and glow marks into the full
        depth mask, the window-occlusion mask and the glow buffer."""
        if self.gpu is not None:
            return self.gpu.finalize(self, framebuffer_size)
        if self._full_mask_fbo is None or not (self._shadow_rects or self._glow_rects):
            return
        # Per-pass wall stamps: a call over _FC_TRACE_MS logs its split to the perf log.
        _fc_t0 = time.perf_counter()
        _fc_marks = []
        shadows = len(self._shadow_rects)
        dp_x, dp_y, s_x, s_y, dd_fb_w, dd_fb_h = self._get_draw_xform()
        if self._fb_size != (dd_fb_w, dd_fb_h):
            self.mask_begin_frame((dd_fb_w, dd_fb_h))
        fb_w, fb_h = self._fb_size
        rebuilt = False
        st = _GLState()
        try:
            self._ensure_programs()
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
            gl.glBindVertexArray(self._dummy_vao)
            _fc_marks.append(("setup", time.perf_counter()))
            # Rebuild only when the inputs changed (Toggles.Melty.mask_rebuild_on_change):
            # a pixel-only frame keeps last frame's textures.
            rebuilt, signature = self._mask_rebuild(fb_w, fb_h, dp_x, dp_y, s_x, s_y)
            if rebuilt:
                gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._full_mask_fbo)
                gl.glViewport(0, 0, fb_w, fb_h)
                gl.glDisable(gl.GL_SCISSOR_TEST)
                gl.glDisable(gl.GL_BLEND)
                gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
                gl.glClearColor(0, 0, 0, 0.0)
                gl.glClear(gl.GL_COLOR_BUFFER_BIT)
                # Window-occlusion mask for every stamp below, from the live window
                # rects in Melty.paint_ordered_ds; it leaves its own FBO bound.
                self._build_window_mask(dp_x, dp_y, s_x, s_y, fb_w, fb_h)
                gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._full_mask_fbo)
                # MAX-blended: a shadow only raises depth, leaving a caster edge for
                # the post_frame shadow_cast pass.
                if self._shadow_rects:
                    self._stamp_shadow_marks(self._shadow_rects, dp_x, dp_y, s_x, s_y, fb_h)
                _fc_marks.append(("full_mask", time.perf_counter()))
                self._finalize_retained_marks(dp_x, dp_y, s_x, s_y, fb_w, fb_h, _fc_marks)
                self._mask_sig_prev = signature
            gl.glViewport(0, 0, fb_w, fb_h)
            gl.glDisable(gl.GL_BLEND)
            gl.glDisable(gl.GL_SCISSOR_TEST)
            gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
            gl.glUseProgram(0)
            gl.glActiveTexture(gl.GL_TEXTURE0)
        finally:
            st.restore()
            self._clear_marks()
        try:
            _fc_marks.append(("glow+tail", time.perf_counter()))
            _fc_total = (_fc_marks[-1][1] - _fc_t0) * 1000.0
            if _fc_total >= _FC_TRACE_MS:
                from meltygui.core.diagnostics.perf_trace import trace as _fc_trace
                _fc_prev, _fc_parts = _fc_t0, []
                for _fc_lbl, _fc_t in _fc_marks:
                    _fc_parts.append(f"{_fc_lbl}={(_fc_t - _fc_prev) * 1000.0:.2f}")
                    _fc_prev = _fc_t
                _fc_trace("finalize perf", total_ms=round(_fc_total, 2), shadows=shadows,
                          rebuilt=int(rebuilt), breakdown=" ".join(_fc_parts))
        except Exception:
            pass


    def _finalize_retained_marks(self, dp_x, dp_y, s_x, s_y, fb_w, fb_h, _fc_marks):
        try:
            self._ensure_glow_state()
            _glow_retained = self._glow_marks_by_emitter
            _depth_retained = self._depth_marks_by_emitter
            for _eid in self._glow_cleared:
                _glow_retained.pop(_eid, None)
            # Depth retain fold per (emitter, group) - see
            # _fold_depth_retention; the glow store stays id-keyed.
            _depth_emitted = self._fold_depth_retention()

            def _live_clip_of(eds):
                # The emitter's live rect - clips mark ORIGIN rects,
                # re-stamped depth marks and kill territory alike (never
                # the rendered light): during a freeze-resize drag the
                # body didn't re-run, but width/height keep the drag
                # live. Intersected with the enclosing windows' live
                # clip (_enclosing_window_clip): an emitter its window
                # scrolled / shrank out of view keeps its own rect, but
                # no pixel of it shows, so none of its marks may cast -
                # an empty rect here makes the code skip them.
                if eds is None:
                    return None
                try:
                    l, t = eds.abs_left, eds.abs_top
                    w, h = eds.width, eds.height
                    rect = ((l, t, l + w, t + h)
                            if w is not None and h is not None else None)
                except Exception:
                    rect = None
                try:
                    win = self._enclosing_window_clip(eds)
                except Exception:
                    win = None
                if win is None:
                    return rect
                if rect is None:
                    return win
                return (max(rect[0], win[0]), max(rect[1], win[1]),
                        min(rect[2], win[2]), min(rect[3], win[3]))

            # Kills only EXECUTE when interaction has settled: mid-drag
            # repaints (column resize, window resize reflows) hit the
            # glow territory constantly and immediate kills kill the
            # glow for the whole drag. Unsettled hits flag the entry
            # (it keeps glowing); the kill executes on settle unless
            # the emitter re-emitted since (which clears it).
            _settled = not (imgui.is_mouse_down(0)
                            or imgui.is_mouse_down(1)
                            or imgui.is_mouse_down(2)
                            or Melty.on_drag)

            def _log_kill(kind, eds, hit, deferred):
                if not Toggles.glow_debug_log:
                    return
                _pds = hit[6]
                print(f"glow kill[{kind}]"
                      f"{' DEFERRED' if deferred else ''}: "
                      f"emitter={getattr(eds, 'name', None)!r} "
                      f"by={getattr(_pds, 'name', None)!r} "
                      f"cap_rect=({hit[0]:.0f},{hit[1]:.0f},"
                      f"{hit[2]:.0f},{hit[3]:.0f})")

            # Retained DEPTH marks re-stamp to the the mask FIRST -
            # before the glow band samples it - so on frames where an
            # enclosing tile rebuilt the mask without this emitter's
            # body running, the interior depth detail (block peels, chip
            # lifts) is preserved instead of flashing flat. MAX stability
            # makes re-stamping marks that were also freshly emitted
            # this frame idempotent.
            _depth_stamp = []
            # _key = (id(emitter), group); kill-pending is per key too,
            # so a killed body group never takes the scrollbar's with
            # it on a frame the bar legitimately re-emitted.
            for _key, (marks, _eds, _anchor) in list(
                    _depth_retained.items()):
                if _eds is None or getattr(_eds, "abs_closed", False):
                    _depth_retained.pop(_key, None)
                    self._depth_kill_pending.discard(_key)
                    continue
                if _key in _depth_emitted:
                    self._depth_kill_pending.discard(_key)
                    continue  # stamped via the normal emit path already
                _delta = (_eds.abs_left - _anchor[0],
                          _eds.abs_top - _anchor[1])
                _root_ds = self._glow_root_ds(_eds)
                if self._pixels_preserved(_eds):
                    # Emitter reached this frame, or an ancestor was
                    # reached and blit-served (subtree pixels intact).
                    # Tab-switched/culled emitters fail both, so real
                    # content swaps still kill.
                    self._depth_kill_pending.discard(_key)
                else:
                    # An ancestor ran its body and left this branch undrawn.
                    _hit = self._branch_dropped(_eds)
                    if _hit is not None:
                        _log_kill("depth", _eds, _hit, not _settled)
                        if _settled:
                            _depth_retained.pop(_key, None)
                            self._depth_kill_pending.discard(_key)
                            continue
                        self._depth_kill_pending.add(_key)
                    elif _settled and _key in self._depth_kill_pending:
                        _depth_retained.pop(_key, None)
                        self._depth_kill_pending.discard(_key)
                        continue
                dx, dy = _delta
                # Re-stamped marks clip to the emitter's LIVE rect -
                # same rule as glow origin rects: during a freeze-resize
                # drag the body doesn't re-run but width/height track
                # the drag, so record-time clips (or clip=False marks
                # like the gutter strip) may't stamp depth past the
                # live clip edge.
                _live = _live_clip_of(_eds)
                # Live rank shift (see the anchor comment in
                # add_shadow): re-anchor absolute mark ranks on the
                # emitter's CURRENT surface rank so z reorders that
                # record re-gate them; falls back to the ROOT window's
                # delta if the emitter's rank stamp is stale (ancestor
                # blit-served, wrapper never entered this frame).
                _shift = self._anchor_rank_shift(_eds, _root_ds, _anchor)
                for m in marks:
                    (mx, my, mw, mh, ranks, cr, margin, mclip, _own,
                     _ins) = m[:10]
                    _shape = m[10] if len(m) > 10 else None
                    if mclip is not None:
                        _c = (mclip[0] + dx, mclip[1] + dy,
                              mclip[2] + dx, mclip[3] + dy)
                        if _live is not None:
                            _c = (max(_c[0], _live[0]),
                                  max(_c[1], _live[1]),
                                  min(_c[2], _live[2]),
                                  min(_c[3], _live[3]))
                    else:
                        _c = _live
                    if _c is not None and (_c[2] <= _c[0]
                                           or _c[3] <= _c[1]):
                        continue
                    if _shift:
                        ranks = tuple(max(0.0, rk + _shift)
                                      for rk in ranks)
                    # Shape payloads carry position AND rank per vertex -
                    # translate and re-anchor them the same way.
                    if _shape is not None and (dx or dy or _shift):
                        _shape = tuple(
                            (vx + dx, vy + dy, max(0.0, vr + _shift))
                            for (vx, vy, vr) in _shape)
                    # Owner key passed along so the window-occlusion gate
                    # can resolve the emitter's own clip at stamp time.
                    _depth_stamp.append(
                        (mx + dx, my + dy, mw, mh, ranks, cr, margin,
                         _c, _own, False, _shape))
            if _depth_stamp:
                if self.gpu is None:
                    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._full_mask_fbo)
                    gl.glColorMask(gl.GL_TRUE, gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE)
                self._stamp_shadow_marks(_depth_stamp, dp_x, dp_y,
                                         s_x, s_y, fb_h)
                if self.gpu is None:
                    gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)

            # Tunable band offsets, applied LINEARLY in rank units -
            # never by shifting shadow_depth_at's depth argument (its
            # depth term is non-monotone: spikes ~530 rank units at z~59
            # then decreases, so a large depth offset can LOWER a mark
            # and collapse the band). Toggle units: one shallow depth
            # step (~layer_inc * 53.42/5.975 rank units).
            _fc_marks.append(("pass6a_depth_retained", time.perf_counter()))
            _g_step = float(Melty.layer_inc) * (53.42 / 5.975)
            _g_lo_off = float(getattr(
                Toggles, "glow_mask_lower_offset", -4.0)) * _g_step
            _g_hi_off = float(getattr(
                Toggles, "glow_mask_upper_offset", 8.0)) * _g_step

            def _resolve_glow(m, delta, eds, root_ds, anchor=None):
                # Band anchors are the LIVE shadow_depth properties -
                # the same scalar ranks those views' mask rects stamp
                # (depth_at_layer through shadow_depth_at), so the band
                # is always in the mask's own units. Emitter anchor:
                # the emitting view's surface + the mark's relative
                # offset; floor anchor: the root window's surface. The
                # emitter's "live" shadow_depth is only live if the
                # was rendered this frame - resolve it through the
                # retained mark instead (record rank + live shift), so
                # a z reorder while everything blit-serves still moves
                # the band via the root window's delta.
                _anchor_rank = None
                if eds is not None:
                    try:
                        if (anchor is not None and len(anchor) > 2
                                and anchor[2] is not None):
                            _anchor_rank = (
                                anchor[2]
                                + self._anchor_rank_shift(
                                    eds, root_ds, anchor)
                                + m[6] * _g_step)
                        else:
                            _anchor_rank = (float(eds.shadow_depth)
                                            + m[6] * _g_step)
                    except Exception:
                        _anchor_rank = None
                if _anchor_rank is None:
                    _anchor_rank = m[7]  # record-time absolute fallback
                _lo_anchor = None
                if root_ds is not None:
                    try:
                        _lo_anchor = float(root_ds.shadow_depth)
                    except Exception:
                        _lo_anchor = None
                if _lo_anchor is None:
                    _lo_anchor = _anchor_rank
                _rank = (_anchor_rank + _g_hi_off) / 65535.5
                _floor = (_lo_anchor + _g_lo_off) / 65535.5
                return (m, delta, min(1.0, _rank), max(0.0, _floor),
                        _live_clip_of(eds), self._win_z_for_ds(eds))

            _stamp_list = []
            _emitted_now = defaultdict(list)
            for mark, _eds, _anchor in self._glow_rects:
                if _eds is None:
                    _stamp_list.append(
                        _resolve_glow(mark, (0.0, 0.0), None, None))
                else:
                    _emitted_now[id(_eds)].append((mark, _eds, _anchor))
            for _eid, entries in _emitted_now.items():
                _glow_retained[_eid] = (
                    [m for m, _d, _a in entries],
                    entries[0][1], entries[0][2])

            for _eid, (marks, _eds, _anchor) in list(
                    _glow_retained.items()):
                if _eds is None or getattr(_eds, "abs_closed", False):
                    _glow_retained.pop(_eid, None)
                    self._glow_kill_pending.discard(_eid)
                    continue
                _delta = (_eds.abs_left - _anchor[0],
                          _eds.abs_top - _anchor[1])
                _root_ds = self._glow_root_ds(_eds)
                # Freshly-emitted entries skip the kill: their own
                # frame's capture legitimately overlaps their origin.
                if _eid in _emitted_now:
                    self._glow_kill_pending.discard(_eid)
                elif self._pixels_preserved(_eds):
                    # Emitter ran this frame, or an ancestor was
                    # reached and blit-served (its blit carried the
                    # emitter's pixels intact - the doubly-cache-served
                    # case that used to read as "inactive" and cull the
                    # glow). Culled cache-switched emitters fail here, so
                    # content swaps still kill.
                    self._glow_kill_pending.discard(_eid)
                else:
                    _hit = self._branch_dropped(_eds)
                    if _hit is not None:
                        _log_kill("glow", _eds, _hit, not _settled)
                        if _settled:
                            _glow_retained.pop(_eid, None)
                            self._glow_kill_pending.discard(_eid)
                            continue
                        self._glow_kill_pending.add(_eid)
                    elif (_settled
                          and _eid in self._glow_kill_pending):
                        _glow_retained.pop(_eid, None)
                        self._glow_kill_pending.discard(_eid)
                        continue
                for m in marks:
                    _stamp_list.append(
                        _resolve_glow(m, _delta, _eds, _root_ds,
                                      _anchor))
            # Same-surface dedupe: identical glow marks (same pos,
            # size, color after the live-position delta) collapse to
            # ONE emission at the strongest intensity. The old
            # draw-list blur alpha-blended duplicates into
            # near-invisibility; the light map is ADDITIVE, so any
            # doubled surface (duplicate _dt_lines entries, a window
            # drawn twice through different windows) reads as a glaring
            # 2x glow.
            _dedup = {}
            _dup_count = 0
            for _se in _stamp_list:
                _m, _d = _se[0], _se[1]
                _k = (round(_m[0] + _d[0], 1), round(_m[1] + _d[1], 1),
                      round(_m[2], 1), round(_m[3], 1), _m[4])
                _prev = _dedup.get(_k)
                if _prev is None or _se[0][5] > _prev[0][5]:
                    if _prev is not None:
                        _dup_count += 1
                    _dedup[_k] = _se
                else:
                    _dup_count += 1
            _stamp_list = list(_dedup.values())

            if Toggles.glow_debug_log and self._frame_id % 60 == 0:
                _s0 = _stamp_list[0] if _stamp_list else None
                print(
                    f"glow6 f{self._frame_id}: glow={Toggles.glow} "
                    f"frame_marks={len(self._glow_rects)} "
                    f"retained={len(_glow_retained)} "
                    f"cleared={len(self._glow_cleared)} "
                    f"stamped={len(_stamp_list)} dups={_dup_count} "
                    f"tex={getattr(self, '_glow_size', None)} "
                    f"empty={self._glow_tex_empty}"
                    + (f" first: rect={tuple(round(v, 1) for v in _s0[0][:4])}"
                       f" rank={_s0[2]:.5f} floor={_s0[3]:.5f}"
                       f" inten={_s0[0][5]:.3f}" if _s0 else ""))
            if not Toggles.glow:
                _stamp_list = []  # retained entries stay warm
            if _stamp_list or not self._glow_tex_empty:
                self._stamp_glow_marks(_stamp_list, dp_x, dp_y, s_x, s_y,
                                       fb_w, fb_h)
        except Exception:
            if self.gpu is not None:
                raise
            if not getattr(self, "_glow_error_logged", False):
                self._glow_error_logged = True
                print("glow PASS 6 failed (glow disabled this frame):")
                traceback.print_exc()

    def _mask_rebuild(self, fb_w, fb_h, dp_x, dp_y, s_x, s_y):
        """(rebuild, signature): the mask inputs compared by value with ==, never hashed
        (mark tuples carry lists)."""
        signature = None
        rebuild = True
        try:
            if Toggles.Melty.mask_rebuild_on_change:
                windows = tuple(
                    (id(w), w.abs_left, w.abs_top, w.width, w.height, bool(w.closed),
                     getattr(w, "corner_radius", None))
                    for w in (getattr(Melty, "paint_ordered_ds", None) or ()))
                retained = tuple(
                    (k, len(m), id(e), e.abs_left, e.abs_top, a)
                    for k, (m, e, a) in list(self._depth_marks_by_emitter.items())
                ) + tuple(
                    (k, len(m), id(e), e.abs_left, e.abs_top, a)
                    for k, (m, e, a) in list(self._glow_marks_by_emitter.items()))
                settled = (imgui.is_mouse_down(0), imgui.is_mouse_down(1),
                           imgui.is_mouse_down(2), bool(Melty.on_drag))
                signature = [
                    (fb_w, fb_h, dp_x, dp_y, s_x, s_y),
                    list(self._shadow_rects), windows, retained,
                    list(self._depth_frame), list(self._glow_rects),
                    set(self._glow_cleared), set(self._depth_cleared), settled,
                ]
                rebuild = (self._full_mask_tex is None
                           or getattr(self, "_mask_sig_prev", None) != signature)
        except Exception:
            signature = None
            rebuild = True
        return rebuild, signature
