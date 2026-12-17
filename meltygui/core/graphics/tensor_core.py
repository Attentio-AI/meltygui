"""Render a tensor's image: both raymarchers, axis labels and line graphs.

No view lives here; a view uploads its volume and calls these on the render thread.

- `voxel_pass`: the OpenGL raymarcher over a 3-D texture (`GLState.texture3d`,
  `cuda_texture_model.tensor_to_texture`) into the bound FBO.
- `_cuda_render`: the CUDA raymarcher (`cuda_march_core`) in place on the tensor's GPU;
  only the image crosses (`texture_model._upload_cuda_image`). `image_blit_pass` copies it
  into the bound FBO.
- `_axis_edges`, `_billboard_specs`, `_render_label_billboards`, `_draw_axis_lines`: the
  volume's axis names and tick numbers, in the volume's camera.
- `line_pass`: line graphs from `graph_model.pack_series`; `cuda_line_core` draws CUDA lines.
Volume shading lives in `VOXEL_FRAG`; label sizes in `_billboard_specs`.
"""
import ctypes
import math
import traceback

import meltygui_imgui as imgui
import numpy as np

from meltygui.core.graphics import desktop_gl as gl
from meltygui.core.graphics.gl_state import GLState
from meltygui.core.graphics.shader_func import shader_func
from meltygui.core.graphics.text_texture import bake_texts
from meltygui.model.camera_model import basis as _cam_basis
from meltygui.model.texture_model import _upload_cuda_image


def _tick_values(lo, hi, px_per_idx, num_px, spacing=1.6):
    """Integer tick positions for the VISIBLE [lo, hi] index span of one
    edge: EVERY integer when the labels fit, else the smallest 1-2-5·10ᵏ
    step whose rotated labels keep clear of each other (footprint ≈ the
    widest label's text width along the edge, in projected PIXELS — so
    zooming in fits more ticks). `spacing` is the minimum gap between tick
    centers in widest-label widths. The span's end values always show —
    0/max on an unclipped edge, the boundary indices (a scrollbar-like
    readout of where you are along the axis) on a clipped one; interior
    step multiples stay GLOBAL multiples (they don't jitter as the clip
    end moves) and yield when they would crowd an end."""
    e0, e1 = int(math.ceil(lo - 1e-9)), int(math.floor(hi + 1e-9))
    if e1 < e0:
        return []
    if e1 == e0:
        return [e0]
    widest = max(1, len(str(e1))) * 0.62 * num_px  # ~max glyph aspect
    min_px = widest * spacing
    step, k = None, 1
    while step is None and k <= 10 ** 9:
        for s in (1, 2, 5):
            if s * k * px_per_idx >= min_px:
                step = s * k
                break
        else:
            k *= 10
    if step is None or step > e1 - e0:
        return [e0, e1]
    ticks = [e0]
    m = int(math.ceil((e0 + 0.6 * step) / step)) * step
    while m <= e1 - 0.6 * step:
        ticks.append(m)
        m += step
    ticks.append(e1)
    return ticks


LABEL_VERT = """
#version 330 core
uniform float tilt, spin, roll, zoom, aspect;
uniform bool ortho;
uniform vec3 pan;
layout(location = 0) in vec3 a_anchor;   // world point ON the edge
layout(location = 1) in vec3 a_u;        // baseline dir (flipped for reading)
layout(location = 2) in vec3 a_v;        // text-up dir
layout(location = 3) in vec3 a_out;      // unflipped outward dir (placement)
layout(location = 4) in vec4 a_metrics;  // half_w, half_h, offs (NDC), alpha
layout(location = 5) in vec4 a_uvrect;   // u0, v0(bottom), u1, v1(top)
out vec2 uv;
out float v_alpha;
void main() {
    // two-triangle quad from gl_VertexID: corners in {-1,+1}²
    int id = gl_VertexID;
    vec2 q = vec2((id == 1 || id == 2 || id == 4) ? 1.0 : -1.0,
                  (id == 2 || id == 4 || id == 5) ? 1.0 : -1.0);
    uv = vec2(mix(a_uvrect.x, a_uvrect.z, q.x * 0.5 + 0.5),
              mix(a_uvrect.y, a_uvrect.w, q.y * 0.5 + 0.5));
    v_alpha = a_metrics.w;
    float ct = cos(tilt);
    vec3 fwd = -vec3(cos(spin) * ct, sin(spin) * ct, sin(tilt));
    vec3 right0 = vec3(-sin(spin), cos(spin), 0.0);
    // roll turns right toward up about the view axis (0 = level horizon,
    // the turntable); the 3D mouse's trackball mode is what writes it.
    vec3 right = right0 * cos(roll) + cross(right0, fwd) * sin(roll);
    vec3 up = cross(right, fwd);
    vec3 eye = pan - fwd * zoom;
    // Screen-constant sizing: metrics arrive in NDC units. The world length
    // that projects to one NDC unit at the ANCHOR's depth is depth/1.7
    // (zoom/1.7 in ortho), so the label keeps its pixel size at any zoom
    // while still anchoring to and foreshortening with the scene.
    float ws = (ortho ? zoom : max(0.05, dot(a_anchor - eye, fwd))) / 1.7;
    vec3 world = a_anchor + (a_out * a_metrics.z
               + a_u * (a_metrics.x * q.x) + a_v * (a_metrics.y * q.y)) * ws;
    vec3 d = world - eye;
    // The voxel ray gen, inverted (same math as _axis_edges): perspective
    // keeps the depth in w for the divide, ortho is a plain scale.
    if (ortho) {
        float s = zoom / 1.7;
        gl_Position = vec4(dot(d, right) / (s * aspect), dot(d, up) / s, 0.0, 1.0);
    } else {
        gl_Position = vec4(1.7 * dot(d, right) / aspect, 1.7 * dot(d, up),
                           0.0, dot(d, fwd));
    }
}
"""


LABEL_FRAG = """
#version 330 core
uniform sampler2D label;
in vec2 uv;
in float v_alpha;
out vec4 FragColor;
void main() {
    vec4 t = texture(label, uv);
    FragColor = vec4(t.rgb, t.a * v_alpha);
}
"""


_LABEL_UNIFORMS = ("tilt", "spin", "roll", "zoom", "aspect", "ortho", "pan", "label")


_LABEL_FLOATS = 20  # 4×vec3 + 2×vec4 per instance


_AXIS_NEAR = 0.05


_EDGE_SHORTEN_PX = 14.0


def _label_program(gl_state):
    """The instanced label program + its uniform-location map, compiled once
    per GLState (re-created when the GLSL source changes, e.g. on hotswap)."""

    def create():
        def compile_one(kind, source):
            s = gl.glCreateShader(kind)
            gl.glShaderSource(s, source)
            gl.glCompileShader(s)
            if gl.glGetShaderiv(s, gl.GL_COMPILE_STATUS) != gl.GL_TRUE:
                raise RuntimeError(gl.glGetShaderInfoLog(s).decode(errors="replace"))
            return s

        vs = compile_one(gl.GL_VERTEX_SHADER, LABEL_VERT)
        fs = compile_one(gl.GL_FRAGMENT_SHADER, LABEL_FRAG)
        prog = gl.glCreateProgram()
        gl.glAttachShader(prog, vs)
        gl.glAttachShader(prog, fs)
        gl.glLinkProgram(prog)
        gl.glDeleteShader(vs)
        gl.glDeleteShader(fs)
        if gl.glGetProgramiv(prog, gl.GL_LINK_STATUS) != gl.GL_TRUE:
            raise RuntimeError(gl.glGetProgramInfoLog(prog).decode(errors="replace"))
        loc = {n: gl.glGetUniformLocation(prog, n) for n in _LABEL_UNIFORMS}
        return prog, loc

    def delete(value):
        gl.glDeleteProgram(value[0])

    return gl_state.get("label_prog", create, delete,
                        deps=(hash(LABEL_VERT), hash(LABEL_FRAG)))


def _label_vao(gl_state):
    """(vao, vbo): one interleaved per-instance buffer (divisor 1 on every
    attribute — the quad corners come from gl_VertexID, no vertex attribs)."""

    def create():
        vao = gl.glGenVertexArrays(1)
        vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        stride = _LABEL_FLOATS * 4
        offset = 0
        for slot, n in ((0, 3), (1, 3), (2, 3), (3, 3), (4, 4), (5, 4)):
            gl.glEnableVertexAttribArray(slot)
            gl.glVertexAttribPointer(slot, n, gl.GL_FLOAT, gl.GL_FALSE, stride,
                                     ctypes.c_void_p(offset))
            gl.glVertexAttribDivisor(slot, 1)
            offset += n * 4
        gl.glBindVertexArray(0)
        return vao, vbo

    def delete(value):
        vao, vbo = value
        gl.glDeleteBuffers(1, [vbo])
        gl.glDeleteVertexArrays(1, [vao])

    return gl_state.get("label_vao", create, delete)


def _label_atlas(gl_state, texts, font=None):
    """The strip atlas for this view's label strings, cached until the
    string SET changes (tick sets only change at zoom thresholds, so
    re-bakes are rare). `texts` must be a sorted tuple."""

    def create():
        return bake_texts(texts, gl_state=gl_state, font=font)

    def delete(value):
        gl.glDeleteTextures([value[0].texture_id])

    return gl_state.get("label_atlas", create, delete, deps=(texts, id(font)))


def _axis_edges(tilt, spin, zoom, aspect, width, height,
                scale=(1.0, 1.0, 1.0), pan=(0.0, 0.0, 0.0), ortho=False, roll=0.0):
    """The volume box's silhouette edges, each clipped to its VISIBLE span —
    the Python mirror of the shader's orbit camera (extents = `scale`, the
    voxel-count-proportional volume_scale), so lines and labels land exactly
    on the rendered edges.

    Face visibility is decided in WORLD space: front-facing iff the eye is
    outside the face's plane (ortho: iff the view direction looks against
    its normal) — never from projected corner geometry. The old test used
    the projected quad's shoelace area against an absolute px² threshold and
    needed all four corners in front of the near plane; on a wide-skinny
    volume (a (1, 96, 4096) slab is a 1.0 × 0.023 × 0.0002 box) any zoom that
    makes the data readable puts the camera INSIDE the box's long span, the
    near corners fell to the behind-camera cutoff, and every face and edge
    touching them vanished — the axis hid exactly when you zoomed in to
    read it, and orbiting changed which corners died.

    An edge is on the silhouette iff exactly one adjacent face is front-
    facing (edge-on faces count as back-facing, so the camera-facing square
    contributes all four sides in an exact top view); eye inside the box —
    no face front-facing — keeps all 12, so the box stays outlined and
    labeled from the inside. Each edge then clips against the near plane in
    camera space and the image rect in screen space (screen params map back
    through the perspective-correct 1/z interpolation), so a partially-
    behind or partially-offscreen axis keeps its on-screen portion.

    Returns [(a, b, pa, pb, t0, t1, z0, z1)]: the ±1 corner sign tuples, the
    screen endpoints of the visible span, its world-param range over a→b
    (exactly 0.0 / 1.0 when that end is the true corner), and the camera
    depths at the visible ends (equal under ortho) for perspective-correct
    tick placement downstream."""
    # The shader camera's basis (voxel_camera.basis), in numpy.
    fwd, right, up = (np.array(v, np.float64) for v in _cam_basis(tilt, spin, roll))
    eye = np.asarray(pan, np.float64) - fwd * zoom
    sc = np.asarray(scale, np.float64)
    # Inverse of the shader's ray gen (rd ∝ fwd*1.7 + right*ndc.x + up*ndc.y,
    # ndc.x pre-scaled by aspect): ndc = 1.7 * cam_xy / cam_z, x /= aspect.
    # Ortho divides by the fixed frame half-size (zoom/1.7) instead of the
    # point's own depth.
    ortho_denom = max(zoom, 1e-6) / 1.7

    def to_screen(cx, cy, cz):
        denom = ortho_denom if ortho else cz / 1.7
        ndx = (cx / denom) / aspect
        ndy = cy / denom
        return ((ndx * 0.5 + 0.5) * width, (1.0 - (ndy * 0.5 + 0.5)) * height)

    def face_visible(k, s):
        # The box is centered on the ORIGIN (pan is the camera target).
        return (-s * fwd[k] > 1e-12) if ortho else (s * eye[k] > sc[k])

    vis = {(k, s): face_visible(k, s) for k in range(3) for s in (-1, 1)}
    any_vis = any(vis.values())

    def clip(a, b):
        # World → camera space (right/up/depth) at both corners.
        da = np.asarray(a, np.float64) * sc - eye
        db = np.asarray(b, np.float64) * sc - eye
        az, bz = float(da @ fwd), float(db @ fwd)
        if az < _AXIS_NEAR and bz < _AXIS_NEAR:
            return None
        t0, t1 = 0.0, 1.0
        if az < _AXIS_NEAR:
            t0 = (_AXIS_NEAR - az) / (bz - az)
        elif bz < _AXIS_NEAR:
            t1 = (_AXIS_NEAR - az) / (bz - az)
        ax, ay = float(da @ right), float(da @ up)
        bx, by = float(db @ right), float(db @ up)
        cx0, cy0, cz0 = ax + (bx - ax) * t0, ay + (by - ay) * t0, az + (bz - az) * t0
        cx1, cy1, cz1 = ax + (bx - ax) * t1, ay + (by - ay) * t1, az + (bz - az) * t1
        pa, pb = to_screen(cx0, cy0, cz0), to_screen(cx1, cy1, cz1)
        # Liang-Barsky against the image rect.
        s0, s1 = 0.0, 1.0
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]
        for p, q in ((-dx, pa[0]), (dx, width - pa[0]),
                     (-dy, pa[1]), (dy, height - pa[1])):
            if abs(p) < 1e-9:
                if q < 0.0:
                    return None
                continue
            r = q / p
            if p < 0.0:
                if r > s1:
                    return None
                if r > s0:
                    s0 = r
            else:
                if r < s0:
                    return None
                if r < s1:
                    s1 = r

        def world_u(s):
            # Screen param → world param over the near-clipped span: 1/z
            # interpolates linearly in screen space, so u = s-z0/(z1+s-(z0-z1));
            # ortho z is affine (u = s).
            return s if ortho else s * cz0 / (cz1 + s * (cz0 - cz1))

        u0, u1 = world_u(s0), world_u(s1)
        return (a, b,
                (pa[0] + dx * s0, pa[1] + dy * s0),
                (pa[0] + dx * s1, pa[1] + dy * s1),
                t0 + (t1 - t0) * u0, t0 + (t1 - t0) * u1,
                cz0 + (cz1 - cz0) * u0, cz0 + (cz1 - cz0) * u1)

    edges = []
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        for si in (-1, 1):
            for sj in (-1, 1):
                if any_vis and vis[(i, si)] == vis[(j, sj)]:
                    continue  # the edge's two faces agree → not visible
                a, b = [0, 0, 0], [0, 0, 0]
                a[k], b[k] = -1, 1
                a[i] = b[i] = si
                a[j] = b[j] = sj
                rec = clip(tuple(a), tuple(b))
                if rec is not None:
                    edges.append(rec)
    return edges


def _draw_axis_lines(draw_list, img_pos, edges):
    """The visible silhouette spans as thin imgui lines, shortened near true
    CORNERS (the original fixed_shorten look); a clipped end (near plane /
    screen border) runs to its cut, since the edge continues past it. Labels
    are NOT drawn here any more — they're textured billboards in the voxel
    FBO (_billboard_specs + _render_label_billboards), so they live in the
    3-D scene."""
    line_col = (0.9, 0.9, 1.0, 0.5)
    for a, b, pa, pb, t0, t1, z0, z1 in edges:
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]
        length = math.hypot(dx, dy)
        if length < 0.5:
            continue   # zero-area edge: nothing to draw, skip the div
        # Short edges shorten proportionally instead of vanishing - the
        # outline only ever skips sub-2px degenerates.
        shorten = min(_EDGE_SHORTEN_PX, length * 0.25)
        sh_a = shorten if t0 == 0.0 else 0.0
        sh_b = shorten if t1 == 1.0 else 0.0
        ux, uy = dx / length, dy / length
        draw_list.add_line(img_pos[0] + pa[0] + ux * sh_a, img_pos[1] + pa[1] + uy * sh_a,
                           img_pos[0] + pb[0] - ux * sh_b, img_pos[1] + pb[1] - uy * sh_b,
                           line_col, 1.0)


def _billboard_specs(edges, axis_display, volume_scale,
                     name_size=24.0, name_padding=34.0, name_opacity=1.0,
                     num_size=16.0, num_padding=11.0, num_opacity=1.0,
                     num_spacing=1.6, num_angle=0.0):
    """[(text, anchor3, u_dir3, v_dir3, out_dir3, px_h, off_px, alpha)] for
    every visible silhouette span — the dim name beside the SPAN's midpoint
    (always on screen, unlike a clipped edge's full midpoint, which can sit
    behind the camera) plus integer ticks (_tick_values) at their TRUE
    positions along the edge; a clipped edge labels only its on-screen index
    range, so a zoomed-in wide volume reads like a scrolled ruler. Anchors
    are volume-box WORLD points ON the edge. All metrics are screen PIXELS,
    held at any zoom (the shader depth-converts at each anchor): `*_size` is
    the label height (0 hides that label type), `*_padding` the GAP between
    the line and the label's near edge (independent of size), `*_opacity`
    the tint alpha. u runs along the edge and v outward from the box
    ("angled perpendicular to the line"); both are flipped for readability —
    the up-axis flips when the quad shows its back (un-mirrors without
    reversing the reading direction), then a 180° spin makes text read
    left-to-right, or bottom-to-top on near-vertical edges. The offset
    always rides the UNFLIPPED outward direction, so labels never land
    inside the box. Nothing hides by projected size any more — the
    face-visibility silhouette already culls truly invisible edges, and
    _tick_values degrades to just the end values on short edges."""
    name_off = name_padding + name_size * 0.5  # anchor -> label CENTER
    num_off = num_padding + num_size * 0.5
    # tick label slant (optional, not the label plane - matplotlib-style)
    ca, sa = math.cos(math.radians(num_angle)), math.sin(math.radians(num_angle))
    pts = [p for e in edges for p in (e[2], e[3])]
    if not pts:
        return []
    scx = sum(p[0] for p in pts) / len(pts)  # silhouette's screen centroid
    scy = sum(p[1] for p in pts) / len(pts)

    specs = []
    for a, b, pa, pb, t0, t1, z0, z1 in edges:
        k = next(i for i in range(3) if a[i] != b[i])  # the axis it runs along
        if a[k] > b[k]:  # a = the texcoord-0 end (visible span flips with it)
            a, b = b, a
            pa, pb = pb, pa
            t0, t1 = 1.0 - t1, 1.0 - t0
            z0, z1 = z1, z0
        px_len = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        if px_len < 0.5:
            continue   # zero-area edge: direction math requires a length
        name, size = axis_display[k]
        a3 = tuple(a[i] * volume_scale[i] for i in range(3))
        b3 = tuple(b[i] * volume_scale[i] for i in range(3))
        length = math.sqrt(sum((b3[i] - a3[i]) ** 2 for i in range(3))) or 1.0
        w = tuple((b3[i] - a3[i]) / length for i in range(3))  # a → b, for placement
        mid_full = tuple((a3[i] + b3[i]) * 0.5 for i in range(3))
        m_len = math.sqrt(sum(c * c for c in mid_full)) or 1.0
        out = tuple(c / m_len for c in mid_full)  # outward, ⊥ the edge (mid-w = 0)
        # World endpoints + midpoint of the VISIBLE span (the label anchors).
        va = tuple(a3[i] + (b3[i] - a3[i]) * t0 for i in range(3))
        vb = tuple(a3[i] + (b3[i] - a3[i]) * t1 for i in range(3))
        mid = tuple((va[i] + vb[i]) * 0.5 for i in range(3))

        # TRUE screen directions, not the camera-basis approximation (which
        # skews under perspective for off-center edges and mirrors oblique
        # labels): the baseline from the edge's mean projected points, the
        # outward axis as its perpendicular pointing away from the
        # silhouette's screen centroid (the world `out` projects into that
        # half-space for any silhouette edge, so the signs match).
        u_s = ((pb[0] - pa[0]) / px_len, (pb[1] - pa[1]) / px_len)
        mxs, mys = (pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5
        ox, oy = mxs - scx, mys - scy
        along = ox * u_s[0] + oy * u_s[1]
        nx, ny = ox - along * u_s[0], oy - along * u_s[1]
        nl = math.hypot(nx, ny) or 1.0
        v_s = (nx / nl, ny / nl)

        u, v = w, out
        # Chirality - readable text needs cross(u_s, v_s) < 0 on a y-down
        # screen. When the quad shows its back, flip the UP axis - that
        # un-mirrors top/bottom without reversing the reading direction.
        if u_s[0] * v_s[1] - u_s[1] * v_s[0] > 0:
            v = tuple(-c for c in v)
        # 180° flipping (chirality-preserving): read left-to-right, or
        # bottom-to-top when the baseline is near-vertical on screen.
        if u_s[0] < -0.2 * abs(u_s[1]) or (
                abs(u_s[0]) <= 0.2 * abs(u_s[1]) and u_s[1] > 0):
            u = tuple(-c for c in u)
            v = tuple(-c for c in v)

        if name_size > 0:
            specs.append((name, mid, u, v, out, name_size, name_off, name_opacity))
        i0, i1 = t0 * size, t1 * size  # the visible index range
        if num_size > 0 and size > 0 and i1 - i0 > 1e-9:
            # Ticks compress into the DRAWN line span (true-corner ends draw
            # shortened; clipped ends need to be cut), and the end labels
            # sit at the visible line ends. Screen px and world params go
            # through the perspective-correct 1/z map (affine when z0 == z1,
            # i.e. ortho or an edge parallel to the screen).
            def u_of(s):
                return s if z0 == z1 else s * z0 / (z1 + s * (z0 - z1))

            def s_of(up):
                return up if z0 == z1 else up * z1 / (z0 + up * (z1 - z0))

            inset_px = min(_EDGE_SHORTEN_PX, px_len * 0.25)
            u_lo = u_of(inset_px / px_len if t0 == 0.0 else 0.0)
            u_hi = u_of(1.0 - (inset_px / px_len if t1 == 1.0 else 0.0))
            if num_angle:
                ut = tuple(ca * u[i] + sa * v[i] for i in range(3))
                vt = tuple(ca * v[i] - sa * u[i] for i in range(3))
            else:
                ut, vt = u, v
            # Step from the span's AVERAGE screen density; perspective
            # compresses the far end, so greedily skip interior ticks whose
            # SCREEN positions crowd the previous one or the end label.
            ticks = _tick_values(i0, i1, px_len / (i1 - i0), num_size,
                                 num_spacing)  # [] on an integer-free sliver
            min_gap = max(1, len(str(ticks[-1] if ticks else 0))) \
                      * 0.62 * num_size * num_spacing
            placed = []
            for n, idx in enumerate(ticks):
                up = u_lo + (u_hi - u_lo) * ((idx - i0) / (i1 - i0))
                s_px = s_of(up) * px_len
                if 0 < n < len(ticks) - 1 and placed and (
                        s_px - placed[-1] < min_gap
                        or s_of(u_hi) * px_len - s_px < min_gap):
                    continue
                placed.append(s_px)
                p = tuple(va[i] + (vb[i] - va[i]) * up for i in range(3))
                specs.append((str(idx), p, ut, vt, out, num_size, num_off, num_opacity))
    return specs


def _render_label_billboards(gl_state, specs, cam, height, font=None):
    """Draw every label spec into the CURRENT FBO with the volume's camera
    (`cam` = the camera uniform kwargs) in ONE instanced draw: assemble the
    per-instance buffer (anchor/axes/metrics/uv-rect per label), upload,
    glDrawArraysInstanced. Pixel sizes/offsets convert to NDC units against
    the viewport height (`height`); the shader depth-scales them at each
    anchor for screen-constant labels."""
    if not specs:
        return
    texts = tuple(sorted({s[0] for s in specs}))
    atlas, rects = _label_atlas(gl_state, texts, font=font)
    prog, loc = _label_program(gl_state)
    vao, vbo = _label_vao(gl_state)

    ndc_per_px = 2.0 / max(1.0, float(height))
    data = np.empty((len(specs), _LABEL_FLOATS), np.float32)
    for i, (text, anchor, u, v, out, px_h, off_px, alpha) in enumerate(specs):
        u0, v0, u1, v1, tw, th = rects[text]
        half_h = (px_h * 0.5) * ndc_per_px
        row = data[i]
        row[0:3] = anchor
        row[3:6] = u
        row[6:9] = v
        row[9:12] = out
        row[12] = half_h * (tw / max(1, th))
        row[13] = half_h
        row[14] = off_px * ndc_per_px
        row[15] = alpha
        row[16:20] = (u0, v0, u1, v1)

    blend_was = bool(gl.glIsEnabled(gl.GL_BLEND))
    prev_prog = gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM)
    gl.glEnable(gl.GL_BLEND)
    gl.glBlendEquation(gl.GL_FUNC_ADD)
    gl.glBlendFuncSeparate(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA,
                           gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
    gl.glUseProgram(prog)
    gl.glUniform1f(loc["tilt"], cam["tilt"])
    gl.glUniform1f(loc["spin"], cam["spin"])
    gl.glUniform1f(loc["roll"], cam["roll"])
    gl.glUniform1f(loc["zoom"], cam["zoom"])
    gl.glUniform1f(loc["aspect"], cam["aspect"])
    gl.glUniform1i(loc["ortho"], 1 if cam["ortho"] else 0)
    gl.glUniform3f(loc["pan"], cam["pan_x"], cam["pan_y"], cam["pan_z"])
    gl.glUniform1i(loc["label"], 0)
    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, atlas.texture_id)
    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STREAM_DRAW)
    gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, len(specs))
    gl.glBindVertexArray(0)
    gl.glUseProgram(prev_prog)
    if not blend_was:
        gl.glDisable(gl.GL_BLEND)


VOXEL_FRAG = """
#version 330 core
in vec2 uv;
out vec4 FragColor;

// Slab intersection with the box [-bounds, +bounds]: (t_enter, t_exit).
vec2 rayBox(vec3 ro, vec3 rd, vec3 bounds) {
    vec3 inv = 1.0 / rd;
    vec3 t0 = (-bounds - ro) * inv;
    vec3 t1 = ( bounds - ro) * inv;
    vec3 lo = min(t0, t1);
    vec3 hi = max(t0, t1);
    return vec2(max(max(lo.x, lo.y), lo.z), min(min(hi.x, hi.y), hi.z));
}

// ── shared transfer function: raw volume sample at texcoord p →
// (v: remapped LUT coordinate, m: opacity drive). The old viewer's value
// pipeline verbatim — contrast about mid-grey, then brightness, on the
// GREYSCALE value; `centered` maps signed data so raw 0 sits at the LUT
// middle (pair with a diverging LUT) and opacity keys on MAGNITUDE, so
// negatives render as strongly as positives. Takes the sampler to read
// through: `volume` (the user's nearest/linear toggle) for the color march,
// `volume_lin` (always linear — same texture, its own sampler object) for
// every shading read, where smooth beats blocky regardless of the toggle.
vec2 remapValue(sampler3D vol, vec3 p) {
    float v = texture(vol, p).r;
    if (centered) { v = v * 0.5 + 0.5; }   // signed [-1,1] -> [0,1]
    v = (v - 0.5) * contrast + 0.5;
    float m;
    if (centered) {
        v = 0.5 + (v - 0.5) * brightness;
        v = clamp(v, 0.0, 1.0);
        m = abs(v - 0.5) * 2.0;
    } else {
        v *= brightness;
        v = clamp(v, 0.0, 1.0);
        m = v;
    }
    return vec2(v, m);
}

// Extended-sRGB decode (hdr_color.py's convention): the sRGB curve
// mirrored for negatives, no ceiling — a LUT entry above 1 is brighter than
// the desktop's white, a negative one is outside the sRGB gamut (P3). A
// plain pow() turned negatives into NaN.
vec3 decodeSrgb(vec3 c) { return sign(c) * pow(abs(c), vec3(2.2)); }

// The old viewer's opacity ramp: values at/above the gate (1 - threshold)
// are FULLY opaque — a hard isosurface — and below it opacity falls off as
// (m/gate)^4, scaled by density and the volume_scale-NORMALIZED segment
// length, so optical depth is a function of the FRACTION of the volume
// traversed, not the world path length — a 4096-voxel axis viewed end-on
// accumulates the same opacity as an 8-voxel one.
float alphaFor(float m, float seg_n) {
    float gate = 1.0 - clamp(threshold, 0.0, 0.999);
    if (m >= gate) return 1.0;
    return clamp(pow(m / gate, 4.0) * density * seg_n * 50.0, 0.0, 1.0);
}

// Transmittance from a world point toward the light: a COARSE fixed-count
// march of the SAME transfer function (shadows are low-frequency — fat
// steps read clean where the primary ray needs thousands), multiplying out
// per-step opacity. The result is graded the way the render is: haze dims
// the light, the opaque core blocks it. `steps` sets the quality tier
// (the plane's cast shadow affords more than per-sample self-shading) and
// `max_dist` optionally caps the march to NEAR-FIELD occluders — for
// self-shading, what's right next to a sample is most of its shadow.
// Always reads through volume_lin: shading wants smooth fields.
// The Info variant also reports WHERE occlusion happened: (T, t_occ) with
// t_occ the distance along the light ray at which transmittance first
// dropped below 0.5 — the occluder height that drives the ground-space
// penumbra radius. Rays that never occlude report the mid-chord of their
// box span instead, so pixels just OUTSIDE the umbra blur with the same
// radius as their shadowed neighbors (the penumbra widens on BOTH sides
// of the hard edge); rays that miss the box entirely report 0.
vec2 lightVisibilityInfo(vec3 p, vec3 lp, int steps, float max_dist) {
    vec3 ld = normalize(lp - p);
    vec2 span = rayBox(p, ld, volume_scale);
    float t0 = max(span.x, 0.0);
    float t1 = min(min(span.y, length(lp - p)), max_dist);
    if (t0 >= t1) return vec2(1.0, 0.0);
    float ss = (t1 - t0) / float(steps);
    float seg_n = ss * length(ld / volume_scale);
    float T = 1.0;
    float t_occ = 0.0;
    float t = t0 + ss * 0.5;
    for (int i = 0; i < steps; i++) {
        vec3 q = (p + ld * t) / volume_scale * 0.5 + 0.5;
        T *= 1.0 - alphaFor(remapValue(volume_lin, q).y, seg_n);
        if (t_occ == 0.0 && T < 0.5) { t_occ = t; }
        if (T < 0.02) break;   // fully shadowed — stop early
        t += ss;
    }
    if (t_occ == 0.0) { t_occ = 0.5 * (t0 + t1); }
    return vec2(T, t_occ);
}

float lightVisibility(vec3 p, vec3 lp, int steps, float max_dist) {
    return lightVisibilityInfo(p, lp, steps, max_dist).x;
}

// Gradient normal at texcoord p (central differences, one voxel apart),
// mapped to WORLD space (anisotropic boxes bend gradients), plus a shading
// weight (w) that fades to 0 where the gradient is too weak to trust —
// uniform haze keeps its flat unshaded look instead of picking up noise.
vec4 volumeNormal(vec3 p) {
    // 1.75-voxel stencil: with the linear sampler this is a genuine lowpass
    // on the normal field, so hard binary edges (a 0/1 mask's staircase)
    // shade as smooth ramps instead of per-voxel facets.
    vec3 e = 1.75 / vec3(textureSize(volume_lin, 0));
    vec3 g = vec3(
        texture(volume_lin, p + vec3(e.x, 0, 0)).r - texture(volume_lin, p - vec3(e.x, 0, 0)).r,
        texture(volume_lin, p + vec3(0, e.y, 0)).r - texture(volume_lin, p - vec3(0, e.y, 0)).r,
        texture(volume_lin, p + vec3(0, 0, e.z)).r - texture(volume_lin, p - vec3(0, 0, e.z)).r);
    if (centered) { g *= sign(texture(volume_lin, p).r); }   // shade |v|'s surface
    vec3 gw = g / volume_scale;              // texcoord gradient → world
    float len = length(gw);
    // The normal points from dense toward empty — that's MINUS the gradient.
    return vec4(len > 1e-6 ? -gw / len : vec3(0.0, 0.0, 1.0),
                clamp(length(g) * 6.0, 0.0, 1.0));
}

void main() {
    // Z-up orbit camera built straight from injected uniforms — tilt, spin, roll,
    // zoom, pan and ortho arrive as plain Python kwargs, no matrices anywhere.
    // The basis is analytic in spin/tilt (not cross(fwd, world-up)) so the
    // numpad top/bottom presets (tilt = ±π/2) stay well-defined; it matches
    // the old construction everywhere else.
    float ct = cos(tilt);
    vec3 fwd = -vec3(cos(spin) * ct, sin(spin) * ct, sin(tilt));
    vec3 right0 = vec3(-sin(spin), cos(spin), 0.0);
    // roll turns right toward up about the view axis (0 = level horizon,
    // the turntable); the 3D mouse's trackball mode is what writes it.
    vec3 right = right0 * cos(roll) + cross(right0, fwd) * sin(roll);
    vec3 up = cross(right, fwd);
    vec3 eye = vec3(pan_x, pan_y, pan_z) - fwd * zoom;
    vec2 ndc = (uv * 2.0 - 1.0) * vec2(aspect, 1.0);
    // Perspective rays fan out from the eye; ortho rays march parallel from
    // a plane through it, sized to match the perspective frame at the target.
    vec3 ro = ortho ? eye + (right * ndc.x + up * ndc.y) * (zoom / 1.7) : eye;
    vec3 rd = ortho ? fwd : normalize(fwd * 1.7 + right * ndc.x + up * ndc.y);
    // Accumulate optical depth per unit of VIEW DEPTH, not per unit of ray
    // arc length. In perspective, edge rays cross the volume at a steeper
    // angle and a step's world length (seg) is ~1/cos(theta) longer than a
    // center ray's, so a thin slab reads denser toward the screen edges (a
    // screenspace radial artifact — hidden on cubes only because they saturate
    // the alpha break). cos(angle to fwd) cancels the extra path. Ortho rays
    // have rd == fwd, so view_cos == 1 and this is a no-op there.
    float view_cos = dot(rd, fwd);

    // ── shadow catcher: the plane the box rests on (z = -volume_scale.z)
    // is itself INVISIBLE — its only contribution is the shadow the volume
    // casts onto it, composited as a darkening with alpha = blocked light.
    // One-sided (backface-culled analytically): a hit only counts for rays
    // striking the TOP face — from underneath there's no shadow at all.
    float plane_t = -1.0;
    float plane_a = 0.0;
    // The caught shadow darkens toward shadow_tint — a neutral grey-black
    // (Toggles.Voxels.floor_shadow_color), decoupled from the blue-black
    // the rest of the studio's compositor shadows carry.
    vec3 plane_c = shadow_tint;
    // plane_side mirrors the catcher to the box's OTHER face when the view
    // is upside-down (+1 = floor at -z, -1 = at +z; latched between drags
    // on the Python side). The conditions are the normal ones written in
    // z' = z * plane_side; the catcher's light is mirrored to match below.
    if (draw_plane && draw_shading && rd.z * plane_side < -1e-6
            && ro.z * plane_side > -volume_scale.z) {
        plane_t = (-volume_scale.z * plane_side - ro.z) / rd.z;
        vec3 pw = ro + rd * plane_t;
        // Blocked light via the same transmittance march as the rest of the
        // shading, lifted by the ambient floor (ambient_light raises this
        // shadow like every other). The exponential radial fade bounds the
        // catcher so the darkening dies off instead of cutting.
        float ext = max(volume_scale.x, volume_scale.y);
        float r = max(length(pw.xy) - ext * 1.1, 0.0);
        // Center march gathers (visibility, occluder distance); the blur
        // then happens in FLOOR coordinates — 4 extra visibility taps on a
        // ring around the hit point, radius = shadow_softness × occluder
        // distance (higher occluders throw softer shadows), averaged with
        // the center. Skipped when the center ray misses the box (t_occ 0
        // — open floor, nothing to soften).
        // The catcher's marches use a PLANE-LOCAL light: light_pos with its
        // z mirrored to the plane's side. The real light stays fixed in
        // world space (the volume's shading uses it untouched) — this
        // mirror only makes the flipped floor catch the same silhouette
        // the bottom floor would, instead of a ceiling catching nothing.
        vec3 pl_light = vec3(light_pos.xy, light_pos.z * plane_side);
        vec2 vi = lightVisibilityInfo(pw, pl_light, 24, 1e8);
        float vis = vi.x;
        float blur_r = shadow_softness * vi.y;
        if (blur_r > 1e-4) {
            float acc_v = vis;
            for (int k = 0; k < 4; k++) {
                float ang = float(k) * 1.5707963 + 0.7853982;
                vec3 op = pw + vec3(cos(ang), sin(ang), 0.0) * blur_r;
                acc_v += lightVisibility(op, pl_light, 10, 1e8);
            }
            vis = acc_v / 5.0;
        }
        float shadow = (1.0 - ambient_light) * (1.0 - vis);
        plane_a = clamp(shadow * shadow_opacity, 0.0, 1.0) * exp(-1.5 * r / ext);
    }

    // volume_scale: box extents per axis, voxel-count-proportional — so each
    // VOXEL is a cube and the tensor keeps its true shape.
    vec2 hit = rayBox(ro, rd, volume_scale);
    bool box_hit = !(hit.x > hit.y || hit.y < 0.0);
    if (!box_hit && plane_t <= 0.0) { FragColor = vec4(0.0); return; }

    vec4 acc = vec4(0.0);
    // Plane in FRONT of the volume (looking down at foreground floor past
    // the box — possible since the fade extends beyond it): composite it
    // first. The box's bottom face lies IN the plane, so a ray never
    // crosses the plane mid-march — it's strictly before or after the box.
    if (plane_t > 0.0 && box_hit && plane_t <= max(hit.x, 0.0)) {
        acc = vec4(plane_c * plane_a, plane_a);
        plane_t = -1.0;
    }

    float t = max(hit.x, 0.0);
    // max_steps is a watchdog: the break on hit.y is what normally ends the
    // march. The whole box is covered only while max_steps * step_size
    // exceeds the worst-case chord (2*sqrt(3) ≈ 3.46 units) — a granular
    // step_size needs a higher cap or the far side of the volume clips away.
    for (int i = 0; i < max_steps; i++) {
        if (t >= hit.y || acc.a > 0.98) break;
        // Weight each sample by the segment it actually covers (the tail is
        // partial) and sample at the segment MIDPOINT: a slab thinner than
        // one step then accumulates opacity proportional to its true path
        // length instead of jumping by whole steps as the sample count
        // changes with view angle — the concentric-ring artifact on thin
        // tensors.
        float seg = min(step_size, hit.y - t);
        vec3 p = (ro + rd * (t + seg * 0.5)) / volume_scale * 0.5 + 0.5;
        // Value pipeline + opacity ramp live in remapValue/alphaFor (shared
        // with the shadow march). `lut` is a 1-D texture the LUT host baked
        // from a flat [r,g,b,...] float list.
        vec2 vm = remapValue(volume, p);
        float seg_n = seg * length(rd / volume_scale);
        float a = alphaFor(vm.y, seg_n * view_cos);
        if (a > 0.0) {
            // Composite in LINEAR light: the LUT tables are display-referred
            // sRGB, so decode each sample before accumulating (encode once at
            // the end). Blending in sRGB space skews mixes toward the more
            // saturated component — the old harsh/garish translucency.
            vec3 c = decodeSrgb(texture(lut, vm.x).rgb);
            if (draw_shading) {
                // Gradient-normal Lambert, weighted by gradient strength so
                // flat haze keeps its unshaded look; self_shading adds a
                // FAST near-field transmittance march toward the light —
                // 6 fat linear-filtered steps capped close to the sample,
                // since nearby occluders are most of a sample's shadow.
                // Both the normal taps and the march are skipped where they
                // can't show: sub-1% alpha samples, and (for the march)
                // gradient weight ≈ 0 — the mix would erase it anyway.
                float shade = 1.0;
                if (a > 0.01) {
                    vec4 nw = volumeNormal(p);
                    if (nw.w > 0.01) {
                        vec3 wp = ro + rd * (t + seg * 0.5);
                        // Half-Lambert wrap: (n·l/2 + 1/2)² instead of the
                        // hard max(n·l, 0). Faces pointing away from the
                        // light dim gently rather than clamping to the
                        // ambient floor — on binary data the hard clamp
                        // turned every off-facing step facet into the same
                        // flat dark block.
                        float ndl = dot(nw.xyz, normalize(light_pos - wp)) * 0.5 + 0.5;
                        float vis = self_shading
                                  ? lightVisibility(wp, light_pos, 6, 0.7) : 1.0;
                        shade = mix(1.0, ambient_light
                                    + (1.0 - ambient_light) * ndl * ndl * vis,
                                    nw.w * shading_strength);
                    }
                }
                c *= decodeSrgb(light_tint) * light_brightness * shade;
            }
            acc.rgb += (1.0 - acc.a) * a * c;
            acc.a   += (1.0 - acc.a) * a;
        }
        t += step_size;
    }
    // Plane BEHIND the volume (the usual case): composite it under
    // whatever the march accumulated.
    if (plane_t > 0.0) {
        acc.rgb += (1.0 - acc.a) * plane_c * plane_a;
        acc.a   += (1.0 - acc.a) * plane_a;
    }
    // The target is the linear fp16 scene (hdr_color.py): no sRGB encode
    // here, the presentation pass does that once. `gamma` is an artistic
    // curve on the linear image, 1.0 = untouched (the colorimetric result),
    // above 1 darkens the mids against the studio's dark UI. Mirrored for
    // negatives (P3 rides as negative scRGB). No dither: the fp16 target
    // doesn't band.
    FragColor = vec4(sign(acc.rgb) * pow(abs(acc.rgb), vec3(gamma)), acc.a);
}
"""


@shader_func(fragment=VOXEL_FRAG)
def voxel_pass(gl_state: GLState = None, tilt=0.5, spin=0.8, roll=0.0, zoom=3.4,
               pan_x=0.0, pan_y=0.0, pan_z=0.0, ortho=False,
               aspect=1.0, brightness=1.0, contrast=1.0, density=1.0, gamma=1.6,
               threshold=0.1, step_size=0.0015, max_steps=4096, centered=False,
               volume=None, volume_lin=None, lut=None,
               draw_plane=True, shadow_opacity=1.0, shadow_softness=0.15,
               shadow_tint=(0.0, 0.02, 0.05), plane_side=1.0,
               draw_shading=True, self_shading=True,
               light_pos=(90.0, -90.0, 200.0), light_tint=(1.0, 1.0, 1.0),
               light_brightness=1.622, ambient_light=0.3, shading_strength=0.7,
               volume_scale=(1.0, 1.0, 1.0), program=None, **kwargs):
    # Program bound, uniforms set. volume_lin is the SAME texture as volume
    # on its own unit; a GL sampler object forces LINEAR filtering on that
    # unit so the shading reads a smooth field, while the core march keeps
    # the user's nearest/linear choice (filtering is texture-object state -
    # a bound sampler object is the rare GL mechanism that overrides it
    # per unit).
    def create():
        s = int(gl.glGenSamplers(1))
        gl.glSamplerParameteri(s, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glSamplerParameteri(s, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        for w in (gl.GL_TEXTURE_WRAP_S, gl.GL_TEXTURE_WRAP_T,
                  gl.GL_TEXTURE_WRAP_R):
            gl.glSamplerParameteri(s, w, gl.GL_CLAMP_TO_EDGE)  # = texture3d's
        return s
    sampler = gl_state.get("volume_lin_sampler", create,
                           lambda v: gl.glDeleteSamplers(1, [int(v)]))
    unit = -1
    loc = gl.glGetUniformLocation(program, "volume_lin")
    if loc >= 0:
        buf = np.zeros(1, np.int32)
        gl.glGetUniformiv(program, loc, buf)
        unit = int(buf[0])
        gl.glBindSampler(unit, sampler)
    gl.glBindVertexArray(gl_state.vao("fs_triangle"))
    gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
    if unit >= 0:
        gl.glBindSampler(unit, 0)   # sampler bindings outlive the draw call


def _cuda_march_ready():
    try:
        from meltygui.core.graphics.cuda_kernel_core import available
        return available()
    except Exception:
        return False


def _cuda_render(gl_state, cv, width, height, voxel_state, lut="jet", shade=None,
                 lut_texture=None, **cam):
    """Run the CUDA raymarcher over `cv` (CudaVolumeView) at width×height
    and return a display-GPU RGBA16F GLTexture holding the premultiplied
    LINEAR image (HDR headroom and P3 negatives intact, hdr_color.py) — or
    None (error recorded in voxel_state.cuda_error, any object with that
    attribute, for the caller to show).
    The shared LUT and per-view output image live on the TENSOR's device;
    a pinned host buffer carries the image over, and `cuda_image`
    is the GL texture it lands in (all re-made only when size/device/LUT
    change)."""
    from meltygui.model.cuda_buffer_model import empty_image_buffer, parameter_buffer
    from meltygui.core.graphics import cuda_march_core
    dev = cv.view.device
    W, H = int(width), int(height)
    try:
        out = gl_state.get("cuda_out",
                           lambda: empty_image_buffer((H, W, 4), 'float16', dev),
                           deps=(W, H, str(dev)))
        if lut_texture is None:
            from meltygui.model.lut_model import LutTexture, make_luts, lut_values
            lut_texture = gl_state.get(('cuda_lut_proxy', str(lut)),
                lambda: LutTexture(lut_values(make_luts(), lut)))
        lut_t = lut_texture.cuda(dev)
        # shading params ride one small device array, re-uploaded only when
        # a value changes (deps = the values themselves)
        shade_list = list(shade) if shade is not None else cuda_march_core.shade_params()
        shade_t = gl_state.get("cuda_shade",
                               lambda: parameter_buffer(shade_list, dev),
                               deps=(tuple(shade_list), str(dev)))
        # Shading mip: baked once per volume version (one full volume read),
        # then every shading tap reads the few-MB dense copy instead of the
        # strided source - keeping shading cost independent of tensor size.
        _transfer = (float(cam["threshold"]), float(cam["density"]),
                     float(cam["brightness"]), float(cam["contrast"]),
                     bool(cam["centered"]))
        # The (j, k) mip is the colour march's TRAVERSAL grid now (two-level
        # DDA skips empty cells through it) as well as self-shading's light
        # field; it bakes OPACITY under the current transfer, so the key
        # includes it. Always baked on the cuda path.
        mip = gl_state.get(
            "cuda_mip",
            lambda: cuda_march_core.build_mip(
                cv.view, display_shape=cv.shape, nf=cv.nf, norm=cv.norm,
                threshold=_transfer[0], density=_transfer[1],
                brightness=_transfer[2], contrast=_transfer[3],
                centered=_transfer[4]),
            deps=(cv._vol_key, cv.shape, str(dev), _transfer))
        # Floor map is a BAKED full-res map - the plane's shadow depends on
        # the volume/light/transfer, never the camera, so it re-bakes only
        # when those change (slice slider, tensor version, light or
        # brightness edit), and orbiting reads it for free. Softness happens
        # live (the blur is map taps at render time).
        floor_map, floor_R = None, (0.0, 0.0)
        if shade_list[0] > 0.5 and shade_list[7] > 0.5:    # draw_floor
            _light = (tuple(shade_list[9:12]), float(shade_list[6]))  # pos, side
            vsc = cam["volume_scale"]
            floor_R = cuda_march_core.floor_map_extent(vsc)
            floor_map = gl_state.get(
                "cuda_floor",
                lambda: cuda_march_core.build_floor_map(
                    cv.view, display_shape=cv.shape, volume_scale=vsc,
                    nf=cv.nf, norm=cv.norm,
                    threshold=_transfer[0], density=_transfer[1],
                    brightness=_transfer[2], contrast=_transfer[3],
                    centered=_transfer[4],
                    light_pos=_light[0], plane_side=_light[1]),
                deps=(cv._vol_key, cv.shape, str(dev), _transfer, _light,
                      tuple(round(float(v), 5) for v in vsc)))
        cuda_march_core.march(cv.view, out, lut_t, display_shape=cv.shape, nf=cv.nf,
                         norm=cv.norm, aspect=W / H, shade=shade_t, mip=mip,
                         floor_map=floor_map, floor_extent=floor_R, **cam)
        img = _upload_cuda_image(gl_state, out)
        voxel_state.cuda_error = None
        return img
    except Exception as e:
        msg = f"cuda_march failed: {e}"
        if msg != voxel_state.cuda_error:
            print(f"[voxels] {msg}")
            traceback.print_exc()
        voxel_state.cuda_error = msg
        return None


IMAGE_BLIT_FRAG = """
#version 330 core
out vec4 FragColor;
uniform sampler2D image;
void main() { FragColor = texelFetch(image, ivec2(gl_FragCoord.xy), 0); }
"""


@shader_func(fragment=IMAGE_BLIT_FRAG)
def image_blit_pass(gl_state: GLState = None, image=None, program=None, **kwargs):
    """Fullscreen copy of `image` (a 2-D GLTexture the size of the target)
    into the bound FBO — the voxel_pass stand-in for cuda_march frames."""
    gl.glBindVertexArray(gl_state.vao("fs_triangle"))
    gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)


def _unit_px(width, height, auto_scale):
    """Pixels per graph unit per axis — the one place the scaling policy
    lives (the shader's unit_px). auto_scale stretches the fitted graph to
    the image; otherwise both axes share min(w, h)/2 so the plot keeps its
    aspect whatever the window's shape (the voxel box never distorts
    either)."""
    if auto_scale:
        return width * 0.5, height * 0.5
    u = min(width, height) * 0.5
    return u, u


def _graph_to_norm(g, zoom, pan, margin):
    """graph units (the shader's g) → normalized data coordinate [0, 1]."""
    return ((g / zoom + pan) / margin + 1.0) * 0.5


def _norm_to_px(v, zoom, pan, margin, px, unit, flip=False):
    """normalized data coordinate → pixel offset inside the image (one axis)."""
    g = ((v * 2.0 - 1.0) * margin - pan) * zoom
    return px * 0.5 - g * unit if flip else px * 0.5 + g * unit


def _nice_step(span, target_ticks):
    """1-2-5·10ᵏ step giving about `target_ticks` over `span`."""
    if span <= 0 or target_ticks <= 0:
        return 1.0
    raw = span / target_ticks
    k = 10.0 ** math.floor(math.log10(raw))
    for s in (1.0, 2.0, 5.0, 10.0):
        if s * k >= raw:
            return s * k
    return 10.0 * k


def _fmt_value(v, step):
    if step >= 1.0:
        return f"{v:.0f}"
    decimals = min(9, max(0, int(math.ceil(-math.log10(step)))))
    return f"{v:.{decimals}f}"


def _draw_axes_overlay(draw_list, img_pos, width, height, n_samples, y_range,
                       zoom_x, zoom_y, pan_x, pan_y, margin, unit, x_label,
                       caption, font_px):
    """2-D axis furniture over the image: faint grid, sample-index ticks
    along the bottom, value ticks along the left, the x dim's name, and a
    caption (series dim × line count) top-right. Pure imgui draw-list
    text, recomputed per frame from the camera params."""
    x0, y0 = img_pos
    grid_col = (1.0, 1.0, 1.0, 0.07)
    tick_col = (0.85, 0.85, 0.85, 0.8)
    dim_col = (0.85, 0.85, 0.85, 0.55)
    # x: visible index span from the inverse camera at the image edges.
    ux, uy = unit
    if n_samples > 1:
        # visible index span: the image edges are g = ±(half-extent / unit)
        gx = width * 0.5 / ux
        lo = _graph_to_norm(-gx, zoom_x, pan_x, margin) * (n_samples - 1)
        hi = _graph_to_norm(gx, zoom_x, pan_x, margin) * (n_samples - 1)
        lo, hi = max(0.0, lo), min(float(n_samples - 1), hi)
        px_per_idx = 2.0 * ux * zoom_x * margin / (n_samples - 1)
        for i in _tick_values(lo, hi, px_per_idx, font_px):
            px = x0 + _norm_to_px(i / (n_samples - 1), zoom_x, pan_x, margin, width, ux)
            draw_list.add_line(px, y0, px, y0 + height, grid_col)
            label = str(i)
            tw, th = imgui.calc_text_size(label)
            draw_list.add_text(px - tw * 0.5, y0 + height - th - 2, tick_col, label)
    # y: value ticks at a nice step over the visible value span.
    ymin, ymax = y_range
    gy = height * 0.5 / uy
    v_lo = ymin + _graph_to_norm(-gy, zoom_y, pan_y, margin) * (ymax - ymin)
    v_hi = ymin + _graph_to_norm(gy, zoom_y, pan_y, margin) * (ymax - ymin)
    step = _nice_step(v_hi - v_lo, max(2, height / 70.0))
    v = math.ceil(v_lo / step) * step
    guard = 0
    while v <= v_hi and guard < 200:
        guard += 1
        vn = (v - ymin) / (ymax - ymin)
        py = y0 + _norm_to_px(vn, zoom_y, pan_y, margin, height, uy, flip=True)
        draw_list.add_line(x0, py, x0 + width, py, grid_col)
        label = _fmt_value(v, step)
        tw, th = imgui.calc_text_size(label)
        draw_list.add_text(x0 + 4, py - th * 0.5, tick_col, label)
        v += step
    if x_label:
        tw, th = imgui.calc_text_size(x_label)
        draw_list.add_text(x0 + width - tw - 6, y0 + height - th - 2, dim_col, x_label)
    if caption:
        tw, th = imgui.calc_text_size(caption)
        draw_list.add_text(x0 + width - tw - 6, y0 + 4, dim_col, caption)


LINE_VERT = """
#version 330 core
uniform sampler3D series;   // texel (i % tex_w, i / tex_w, line) = sample i of line
out float v_edge;            // signed pixel distance from the line's centerline
flat out int v_line;

// data (sample index, value) → pixel. Zoom/pan ARE the camera: a fitted
// graph spans [-margin, margin] graph units at zoom 1, pan shifts in that
// space, and unit_px (pixels per graph unit, per axis) places it in the
// image — equal components keep the plot's aspect (the default), the
// image's half-extents stretch it to fill (auto_scale).
vec2 toPix(int i, float y) {
    float xn = n_samples > 1 ? float(i) / float(n_samples - 1) : 0.5;
    float yn = (y - y_min) / max(y_max - y_min, 1e-30);
    vec2 g = vec2(((xn * 2.0 - 1.0) * margin - pan_x) * zoom_x,
                  ((yn * 2.0 - 1.0) * margin - pan_y) * zoom_y);
    return viewport * 0.5 + g * unit_px;
}

float sampleAt(int i, int line) {
    return texelFetch(series, ivec3(i % tex_w, i / tex_w, line), 0).r;
}

void main() {
    int seg = gl_VertexID / 6;
    int corner = gl_VertexID % 6;
    int line = gl_InstanceID;
    v_line = line;
    float y0 = sampleAt(seg, line);
    float y1 = sampleAt(seg + 1, line);
    if (isnan(y0) || isnan(y1) || isinf(y0) || isinf(y1)) {
        // A gap in the data: park the vertex outside the clip volume.
        v_edge = 0.0;
        gl_Position = vec4(0.0, 0.0, 2.0, 1.0);
        return;
    }
    vec2 s0 = toPix(seg, y0);
    vec2 s1 = toPix(seg + 1, y1);
    vec2 dir = s1 - s0;
    float len = length(dir);
    vec2 ext = len > 1e-6 ? dir / len : vec2(1.0, 0.0);
    vec2 nrm = vec2(-ext.y, ext.x);
    float hw = line_width * 0.5 + 1.0;       // +1px skirt for the AA ramp
    // two triangles: (s0,-)(s1,-)(s1,+) and (s0,-)(s1,+)(s0,+); the ends
    // extend by hw along the segment so consecutive segments overlap at
    // joins instead of leaving wedge gaps on sharp turns.
    bool at1 = (corner == 1 || corner == 2 || corner == 4);
    float side = (corner == 2 || corner == 4 || corner == 5) ? 1.0 : -1.0;
    vec2 p = (at1 ? s1 + ext * hw : s0 - ext * hw) + nrm * side * hw;
    v_edge = side * hw;
    gl_Position = vec4(p / viewport * 2.0 - 1.0, 0.0, 1.0);
}
"""


LINE_FRAG = """
#version 330 core
in float v_edge;
flat in int v_line;
out vec4 FragColor;
uniform sampler1D lut;

void main() {
    float d = abs(v_edge);
    float a = 1.0 - smoothstep(line_width * 0.5 - 0.5, line_width * 0.5 + 0.5, d);
    a *= line_opacity;
    vec3 c = n_lines > 1
        ? texture(lut, (float(v_line) + 0.5) / float(n_lines)).rgb
        : single_color;
    c = pow(max(c, 0.0), vec3(2.2));   // LUT / tint are display-referred sRGB; the FBO is linear (hdr_color.py)
    FragColor = vec4(c * a, a);     // premultiplied — the FBO composites ONE / 1-a
}
"""


@shader_func(fragment=LINE_FRAG, vertex=LINE_VERT)
def line_pass(gl_state: GLState = None, series=None, lut=None, n_samples=2,
              tex_w=1, n_lines=1, zoom_x=1.0, zoom_y=1.0, pan_x=0.0, pan_y=0.0,
              y_min=0.0, y_max=1.0, margin=0.92, viewport=(1.0, 1.0),
              unit_px=(0.5, 0.5), line_width=1.5, line_opacity=1.0, single_color=(0.35, 0.75, 1.0),
              **kwargs):
    # Program bound, uniforms set. Attribute-less instanced draw: the vertex
    # shader computes every segment quad from gl_VertexID / gl_InstanceID and
    # the series texture - 6 vertices per segment, one instance per line.
    if n_samples < 2 or n_lines < 1:
        return
    gl.glBindVertexArray(gl_state.vao("fs_triangle"))
    gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6 * (int(n_samples) - 1), int(n_lines))
