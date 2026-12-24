"""Effects: a fragment shader as a style. `effect('glsl body', name=value, ...)` used as
`style(effect=...)`, drawn in place of each fill under the style; one given `reach=` is drawn
under the fill that far out. The effects section of docs/GUI_STYLING.md describes the effects.
The baseline cases draw the same layouts with no effect. Run on a reserved desktop:

    .venv/bin/pytest tests/test_style_effect.py

A case paints a root view on a `stage` and reads its texture back as linear floats, top row
first: `image[y, x]`. What an effect returns is premultiplied and linear, so its numbers are
the pixel's. To add a case, write a `paint(draw_list)` and compare pixels of `stage.show(paint)`.
"""
import contextlib

import meltygui_imgui as imgui
import numpy
import pytest

from conftest import _ensure_gl_context
from test_relative_style import light, pixels, rules      # `rules`: a fixture, for every case here too
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from meltygui.core.runtime.toggles import Toggles
from meltygui import gui, style

DARK, GREY, MID, PALE, WHITE = ((grey, grey, grey, 1.0) for grey in (0.1, 0.2, 0.5, 0.8, 1.0))
RED = 'return vec4(1.0, 0.0, 0.0, 1.0);'
GREEN = 'return vec4(0.0, 1.0, 0.0, 1.0);'
TONE = 'return vec4(level, 0.0, 0.0, 1.0);'
KEEP = 'return color;'
SHADE = 'return vec4(color.rgb * 0.5, color.a);'
HALF, WARM = 'return color * 0.5;', 'return color + vec4(0.25, 0.0, 0.0, 0.0);'
BRIGHT = 'return vec4(4.0, 0.0, 0.0, 1.0);'
PLACE = 'return vec4(p / size, 0.0, 1.0);'
CELL = 'return vec4(p.x / size.x, p.y / size.y, size.x / 32.0, 1.0);'
EDGE = 'return vec4(step(shape(p), -5.0), step(shape(p), 0.0), 0.0, 1.0);'
OUTWARD = 'return vec4(normal(p) * 0.5 + 0.5, 0.0, 1.0);'
BEHIND, BLURRED = 'return behind(p);', 'return behind(p, blur);'
PAIR = 'return vec4(level, pair, 1.0);'
SUM = 'return vec4(rgb, 1.0) + vec4(rgba.rgb, 0.0) * rgba.a;'
CLOCK = 'return vec4(fract(time), 0.0, 0.0, 1.0);'
POINTER = 'return vec4(step(distance(p, mouse), 4.0), 0.0, 0.0, 1.0);'
DIM, LIFT = 'return color * level;', 'return color + vec4(level, 0.0);'         # `level`: a float in one, a vec3 in the other
RING = 'return vec4(step(p.x, 0.0), step(shape(p), 4.0), step(p.y, 0.0), 1.0);'
SPIN = 'return vec4(fract(time * 997.0), fract(time * 131.0), fract(time * 37.0), 1.0);'
BROKEN = 'return colour;'                           # no such name
# Every body above with the values it names: `compiled` checks that each is one a body can be.
CHECKED = ((RED, {}), (GREEN, {}), (TONE, {'level': 0.0}), (KEEP, {}), (SHADE, {}), (HALF, {}), (WARM, {}), (BRIGHT, {}),
           (PLACE, {}), (CELL, {}), (EDGE, {}), (OUTWARD, {}), (BEHIND, {}), (BLURRED, {'blur': 8.0}),
           (PAIR, {'level': 0.25, 'pair': (0.5, 0.75)}), (SUM, {'rgb': (0.1, 0.2, 0.3), 'rgba': (0.3, 0.2, 0.1, 1.0)}),
           (CLOCK, {}), (POINTER, {}), (DIM, {'level': 0.5}), (LIFT, {'level': (0.25, 0.0, 0.125)}), (RING, {}), (SPIN, {}))

# The effects the design is for, as an app writes them: the body, then its values. Written before
# the system that draws them (2026-12-11: "We should write the effects first"); glass is the one
# to keep in mind while it is built. To try another, add it here: it is compiled as it stands.
LOOKS = {
    'shadow': ('''
        float a = 1.0 - smoothstep(-blur, blur, shape(p - offset));
        return vec4(0.0, 0.0, 0.0, strength * a);
    ''', dict(offset=(0.0, 4.0), blur=12.0, strength=0.35, reach=24)),
    'inset': ('''
        float a = strength * smoothstep(-blur, 0.0, shape(p - offset));
        return vec4(color.rgb * (1.0 - a), color.a);
    ''', dict(offset=(0.0, 2.0), blur=6.0, strength=0.5)),
    'glow': ('return vec4(tint * exp(-max(shape(p), 0.0) / radius), 0.0);',
             dict(tint=(1.0, 0.6, 0.2), radius=8.0, reach=32)),
    'glass': ('return mix(behind(p, blur), color, frost);', dict(blur=16.0, frost=0.3)),
    'liquid': ('''
        float rim = smoothstep(-bevel, 0.0, shape(p));                  // 0 in the middle, 1 at the edge
        vec4 back = behind(p + normal(p) * rim * rim * bend, blur);     // the rim bends what is past the edge
        float shine = pow(max(dot(normal(p), vec2(-0.7, -0.7)), 0.0), 4.0) * rim;
        return back + vec4(vec3(shine), 0.0);
    ''', dict(bevel=14.0, bend=12.0, blur=2.0)),
    'lit': ('''
        float rim = smoothstep(-bevel, 0.0, shape(p));
        vec3 n = normalize(vec3(normal(p) * rim, 1.0 - rim));           // a rounded edge: the surface normal
        float shine = pow(max(dot(reflect(-normalize(light), n), vec3(0.0, 0.0, 1.0)), 0.0), gloss);
        return color + vec4(vec3(shine), 0.0);
    ''', dict(light=(-0.5, -0.7, 0.5), bevel=4.0, gloss=12.0)),
}
# What a body is given, as GLSL: stand-ins with the names and types of the design, so that a body
# can be compiled before anything draws it. The real ones are the system's to write.
GIVEN = '''
uniform vec2 size; uniform vec2 mouse; uniform float time; uniform sampler2D backdrop;
in vec2 P; in vec4 Color; out vec4 Out;
float shape(vec2 q) { vec2 d = abs(q - size * 0.5) - size * 0.5; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }
vec2 normal(vec2 q) { vec2 e = vec2(0.5, 0.0);
    return normalize(vec2(shape(q + e.xy) - shape(q - e.xy), shape(q + e.yx) - shape(q - e.yx)) + 1e-6); }
vec4 behind(vec2 q) { return texture(backdrop, q / size); }
vec4 behind(vec2 q, float blur) { return textureLod(backdrop, q / size, log2(max(blur, 1.0))); }
'''


def compiled(body, values):
    """What the driver says of `body` as the body of `vec4 (vec2 p, vec4 color)` under GIVEN and
    its values, each a uniform of its name ('' when it compiles). `reach` is no value of a body."""
    from OpenGL import GL as gl
    kinds = ('float', 'float', 'vec2', 'vec3', 'vec4')
    uniforms = ''.join(f'uniform {kinds[len(value) if isinstance(value, tuple) else 1]} {name};\n'
                       for name, value in values.items() if name != 'reach')
    source = (f'#version 330 core\n{GIVEN}{uniforms}vec4 body(vec2 p, vec4 color) {{{body}\n}}\n'
              'void main() { Out = body(P, Color); }\n')
    shader = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
    try:
        gl.glShaderSource(shader, source)
        gl.glCompileShader(shader)
        if gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
            return ''
        log = gl.glGetShaderInfoLog(shader)
        return (log.decode() if isinstance(log, bytes) else str(log)) or 'it does not compile'
    finally:
        gl.glDeleteShader(shader)


def written(name):
    """One of LOOKS as an effect."""
    body, values = LOOKS[name]
    return effect(body, **values)


def seam(draw_list):
    """A dark half and a pale half that meet at x 60: what a panel over them has behind it."""
    draw_list.add_rect_filled(0, 0, 60, 80, GREY)
    draw_list.add_rect_filled(60, 0, 120, 80, PALE)


def effect(body, **values):
    """`meltygui.effect`, looked up as a case runs: the name is not there until it is built."""
    import meltygui
    return meltygui.effect(body, **values)


def close(pixel, colour, atol=0.02):
    numpy.testing.assert_allclose(pixel[:3], colour, atol=atol)


class Stage:
    """A bare surface. `view` makes a view whose body is `paint(draw_list)`; `show` runs one as
    the root for a few frames and gives its picture; `frame` is one more, and says which bodies
    ran in it (`asked`: how often it asked for the frame after)."""

    def __init__(self, cache):
        self.cache, self.nodes, self.sizes, self.runs, self.asked, self.root = cache, {}, {}, [], 0, None
        self.bodies = {}
        cache.request_frame = self.ask

    def ask(self):
        self.asked += 1

    def view(self, name, paint, width, height, tint=None):
        def body():
            self.nodes[name] = self.cache.current
            self.runs.append(name)
            paint(imgui.get_window_draw_list())
        body.__name__ = body.__qualname__ = name            # a view is known by its name: one each
        self.sizes[name], self.bodies[name] = (width, height), body
        # `listen=()`: a view that only paints, so the pointer over it runs no body.
        return self.cache.gui(width=width, height=height, listen=(), **({} if tint is None else {'tint': tint}))(body)

    def above(self, name, **properties):
        """Decorate the same body that the surface bound in view()."""
        style(**properties)(gui(self.bodies[name]))

    def show(self, paint, width=120, height=80, tint=DARK, frames=4):
        self.root = self.view('root', paint, width, height, tint)
        for _ in range(frames):
            self.frame()
        return self.image()

    def frame(self):
        del self.runs[:]
        self.asked = 0
        self.cache._take_later()
        self.cache.flush()
        with self.cache.frame():
            self.root()
        self.cache.flush()
        return list(self.runs)

    def again(self, *views, frames=3):
        """The root's body runs anew (the case changed what it reads), with the bodies of `views`,
        then the frames after it."""
        for name in ('root', *views):
            self.cache.invalidate_id(self.nodes[name])
        for _ in range(frames):
            self.frame()
        return self.image()

    def image(self, name='root'):
        return pixels(self.cache, self.nodes[name], *self.sizes[name])


@pytest.fixture
def stage(request, monkeypatch):
    """In the shared pass, where the root's texture holds every view; a case that names `shared`
    is run without it as well (each view rastered alone: the root's holds its own fills)."""
    spec = getattr(request.node, 'callspec', None)
    _ensure_gl_context()
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', spec.params.get('shared', True) if spec else True)
    made = Stage(RetainedGui(calibration=False))
    made.cache.melty_colors()
    imgui.forget_styles()
    yield made
    imgui.get_io().mouse_pos = (-100.0, -100.0)
    made.cache.close()


def point(stage, x, y):
    """The pointer at `x`, `y` of the root view."""
    left, top = stage.cache._position(stage.nodes['root'])
    io = imgui.get_io()
    io.mouse_pos = (left + x, top + y)
    stage.cache.imgui_input.process(io)


def under(look):
    """A block under the effect `look`, or under nothing (None)."""
    return contextlib.nullcontext() if look is None else style(effect=look)


def busy(stage, **more):
    """A layout with one of everything a style tells apart: a rounded level, a level on it, its
    outline, a thin fill, a see-through fill, text, and a tinted view with a fill of its own, all
    under a colour rule and a corner rule (and `more`, as a margin). `look[0]` is the effect
    around it, or None."""
    look = [None]
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(4, 4, 26, 16, MID, 3.0), 30, 20,
                      tint=(0.3, 0.3, 0.3, 1.0))

    def paint(draw_list):
        with style(background=lambda parent, delta: parent + delta + 0.05, radius=lambda parent: parent + 2.0, **more):
            with under(look[0]):
                draw_list.add_rect_filled(8, 8, 112, 72, GREY, 6.0)
                draw_list.add_rect_filled(16, 16, 60, 64, (0.3, 0.3, 0.3, 1.0), 4.0)
                draw_list.add_rect(16, 16, 60, 64, MID, 4.0, 0, 2.0)
                draw_list.add_rect_filled(20, 20, 23, 60, WHITE)
                draw_list.add_rect_filled(28, 24, 56, 40, (0.9, 0.4, 0.1, 0.5))
                draw_list.add_text(66, 12, WHITE, 'Text')
                chip(left=70, top=40)
    return look, paint


def three(look=lambda at: None):
    """Three fills side by side for a root 260 wide, each under `look(at)`, far enough apart for a reach of 32."""
    def paint(draw_list):
        for at in range(3):
            with under(look(at)):
                draw_list.add_rect_filled(20 + 90 * at, 30, 40 + 90 * at, 50, GREY)
    return paint


def nest(stage, tint=None, above=None, around=None, table=None):
    """A root's paint: a fill of its own, and `chip`, a view of 30 by 20 at (60, 10) with a fill
    and a view of its own on it, `dot`. `tint` is the chip's; `above` an effect above it, `around`
    one around its call, `table(chip, dot)` a table around the root's fill and that call."""
    dot = stage.view('dot', lambda draw_list: draw_list.add_rect_filled(1, 1, 9, 9, GREY), 10, 10)

    def chipped(draw_list):
        draw_list.add_rect_filled(2, 2, 12, 18, GREY)
        dot(left=16, top=5)
    chip = stage.view('chip', chipped, 30, 20, tint)
    if above is not None:
        stage.above('chip', effect=above)

    def paint(draw_list):
        with contextlib.nullcontext() if table is None else style(inside=table(chip, dot)):
            draw_list.add_rect_filled(10, 40, 50, 70, GREY)
            with under(around):
                chip(left=60, top=10)
    return paint


# Where `nest` is read: the root's fill, the chip's ground, its fill, and the fill of the view on it.
OWN, GROUND, FILL, DOT = (55, 30), (12, 74), (20, 66), (20, 81)


def grounded(stage, look=None, where='around its call'):
    """A root's paint: `chip`, a view of 30 by 20 at (45, 30) that paints its own ground, a fill
    over all of it, with `look` around its call or around that fill in its body."""
    def filled(draw_list):
        with under(look if where == 'in its body' else None):
            draw_list.add_rect_filled(0, 0, 30, 20, GREY)
    chip = stage.view('chip', filled, 30, 20)

    def paint(draw_list):
        with under(look if where == 'around its call' else None):
            chip(left=45, top=30)
    return paint


# --- As written: what the design leaves alone -----------------------------------------------------

def test_the_stage_as_written_is_what_its_views_paint_and_comes_to_rest(stage):
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(4, 4, 26, 16, WHITE), 30, 20, tint=GREY)

    def paint(draw_list):
        draw_list.add_rect_filled(20, 20, 60, 60, GREY)
        chip(left=80, top=30)
    image = stage.show(paint)
    close(image[10, 10], light(0.1))                    # the root's tint
    close(image[40, 40], light(0.2))                    # its fill
    close(image[32, 82], light(0.2))                    # the view on it: its tint
    close(image[40, 95], light(1.0))                    # and that view's fill
    assert stage.frame() == [] and stage.asked == 0     # idle
    point(stage, 40.0, 40.0)
    assert stage.frame() == []                          # the pointer over a view that only paints


def test_the_busy_layout_as_written_is_the_same_picture_each_time_it_is_drawn(stage):
    look, paint = busy(stage)
    first = stage.show(paint)
    assert len(numpy.unique(first.reshape(-1, 4), axis=0)) > 8      # levels, marks, text: not one flat fill
    numpy.testing.assert_allclose(stage.again(), first, atol=0.004)


def test_the_busy_layout_under_a_margin_is_moved(stage):
    """A margin moves and sizes the fills after the body painted them: the outer one begins 3 px
    further in."""
    look, paint = busy(stage, margin=3.0)
    stage.show(paint)
    first = stage.again('chip')
    close(first[9, 60], light(0.1))                     # where the fill is painted: the root's tint
    close(first[12, 60], light(0.25))                   # the fill, styled


def test_the_busy_layout_under_a_margin_is_the_same_each_time_its_bodies_run(stage):
    """The picture to compare with is of a frame in which the view on it ran with the root: under
    a margin the fill of that view is another colour in the first frame of all, with or without
    an effect."""
    look, paint = busy(stage, margin=3.0)
    stage.show(paint)
    first = stage.again('chip')
    numpy.testing.assert_allclose(stage.again('chip'), first, atol=0.004)
    numpy.testing.assert_allclose(stage.again(), first, atol=0.004)


def test_a_root_with_no_tint_is_see_through_where_nothing_is_painted(stage):
    image = stage.show(three(), width=260, tint=None)
    numpy.testing.assert_allclose(image[40, 5], 0.0, atol=0.004)        # no colour and no alpha
    for at in range(3):
        numpy.testing.assert_allclose(image[40, 30 + 90 * at], [*light(0.2), 1.0], atol=0.02)


@pytest.mark.parametrize('tint', [None, MID])
def test_a_view_on_a_view_on_the_root_as_written(stage, tint):
    image = stage.show(nest(stage, tint))
    close(image[OWN], light(0.2))
    close(image[GROUND], light(0.1 if tint is None else 0.5))
    close(image[FILL], light(0.2))
    close(image[DOT], light(0.2))
    assert stage.frame() == [] and stage.asked == 0


def test_a_view_that_paints_its_own_ground_as_written(stage):
    image = stage.show(grounded(stage))
    close(image[40, 60], light(0.2))
    for y, x in ((40, 41), (26, 60), (40, 30)):         # around it: the root's tint
        close(image[y, x], light(0.1))


@pytest.mark.parametrize('name', sorted(LOOKS))
def test_the_effects_the_design_is_for_are_bodies_that_compile(name):
    _ensure_gl_context()
    assert compiled(*LOOKS[name]) == ''


def test_the_bodies_of_these_cases_compile_and_the_broken_one_does_not():
    _ensure_gl_context()
    for body, values in CHECKED:
        assert compiled(body, values) == '', body
    assert 'colour' in compiled(BROKEN, {})

# --- What an effect is ----------------------------------------------------------------------------

@pytest.mark.parametrize('form', ['string', 'effect', 'list', 'value never read'])
def test_an_effect_is_a_string_an_effect_or_a_list_of_them(stage, form):
    look = {'string': lambda: RED, 'effect': lambda: effect(RED), 'list': lambda: [effect(RED)],
            'value never read': lambda: effect(RED, spare=1.0)(spare=2.0)}[form]()

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    close(stage.show(paint)[40, 60], (1.0, 0.0, 0.0))


@pytest.mark.parametrize('make, named', [
    (lambda: effect(RED, blur='wide'), 'blur'),                         # no number and no tuple of 2 to 4
    (lambda: effect(RED, five=(1.0, 2.0, 3.0, 4.0, 5.0)), 'five'),
    (lambda: effect(RED, blur=lambda: 1.0), 'blur'),                    # a rule goes in the call: the value says the type
    (lambda: effect(RED, blur=1.0)(spread=2.0), 'spread'),              # a name it was not written with
    (lambda: effect(RED, blur=1.0)(blur=(1.0, 2.0)), 'blur'),           # another shape than it was written with
    (lambda: style(effect=5), '5'),
    (lambda: style(effect=lambda parent: parent), 'lambda'),            # no rule yet: an effect, a string or a list
])
def test_what_is_no_effect_or_no_value_of_one_is_refused_where_it_is_written(make, named):
    with pytest.raises(TypeError, match=named):
        make()


@pytest.mark.parametrize('shared', [True, False])
@pytest.mark.parametrize('corners', ['written', 'styled'])
def test_an_effect_is_drawn_in_place_of_the_fill_and_cut_to_its_shape(stage, shared, corners):
    """Round corners as the code wrote them, and as a corner rule made them."""
    def paint(draw_list):
        if corners == 'written':
            with style(effect=RED):
                draw_list.add_rect_filled(20, 20, 100, 60, GREY, 12.0)
        else:
            with style(effect=RED, radius=lambda: 12.0):
                draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    image = stage.show(paint)
    close(image[40, 60], (1.0, 0.0, 0.0))
    for y, x in ((10, 60), (40, 110), (21, 21), (58, 98)):      # beside it, and in two corners the radius cuts away
        close(image[y, x], light(0.1))


def test_an_effect_that_returns_the_colour_changes_no_pixel(stage):
    """The busy layout under `return color;`: the fill as styled, its edge, its corners, the
    marks on it, the text and the view on it are all where and what they were."""
    look, paint = busy(stage)
    plain = stage.show(paint)
    look[0] = KEEP
    numpy.testing.assert_allclose(stage.again(), plain, atol=0.004)
    assert stage.frame() == [] and stage.asked == 0


@pytest.mark.parametrize('margin', [None, 3.0])
def test_keeping_the_colour_before_or_after_another_body_is_that_body_alone(stage, margin):
    """The case above would pass on a body that did not compile, its fills left as written. Here
    the same body stands in a list with one that halves the colour: the picture is the one of
    that body alone, which is not the one as written. Under a margin too, which moves and sizes
    the fills after the body painted them."""
    look, paint = busy(stage, **({} if margin is None else {'margin': margin}))
    plain = stage.show(paint)
    if margin is not None:
        plain = stage.again('chip')                     # (see the margin as written, above)
    look[0] = [SHADE]
    shaded = stage.again('chip')
    assert abs(shaded - plain).max() > 0.01
    for look[0] in ([KEEP, SHADE], [SHADE, KEEP], [KEEP, KEEP, SHADE]):
        numpy.testing.assert_allclose(stage.again('chip'), shaded, atol=0.004)
    look[0] = KEEP
    numpy.testing.assert_allclose(stage.again('chip'), plain, atol=0.004)


def test_an_effect_in_an_app_that_styles_no_view_is_drawn_as_in_any_other(stage, rules):
    """No style above any view (`rules` leaves one in every other case): the first style is this block."""
    rules.clear()
    halo = effect(GREEN, reach=8)

    def paint(draw_list):
        with style(effect=[RED, halo]):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    image = stage.show(paint)
    close(image[40, 60], (1.0, 0.0, 0.0))
    close(image[40, 35], (0.0, 1.0, 0.0))
    close(image[40, 28], light(0.1))
    assert stage.frame() == [] and stage.asked == 0


def test_an_effect_in_a_block_takes_the_place_of_the_one_around_it(stage):
    """As any property written as a plain value: the fill in the inner block has that block's
    effect alone, on its own colour."""
    def paint(draw_list):
        with style(effect=RED):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            with style(effect=SHADE):
                draw_list.add_rect_filled(30, 20, 90, 60, PALE)
    image = stage.show(paint)
    close(image[15, 15], (1.0, 0.0, 0.0))
    close(image[40, 60], numpy.array(light(0.8)) * 0.5)


@pytest.mark.parametrize('given', ['above', 'around'])
def test_effect_reaches_view_tint_fill_and_child(stage, given):
    image = stage.show(nest(stage, MID, **{given: RED}))
    for at in (GROUND, FILL, DOT):
        close(image[at], (1.0, 0.0, 0.0))
    close(image[OWN], light(0.2))


@pytest.mark.parametrize('path', ['chip', 'dot in chip'])
def test_effect_selector_styles_the_matched_subtree(stage, path):
    image = stage.show(nest(stage, table=lambda chip, dot: {(chip if path == 'chip' else (chip, dot)): style(effect=RED)}))
    close(image[OWN], light(0.2))
    close(image[FILL], (1.0, 0.0, 0.0) if path == 'chip' else light(0.2))
    close(image[DOT], (1.0, 0.0, 0.0))


@pytest.mark.parametrize('shared', [True, False])
def test_effect_override_clears_and_restores_cached_descendants(stage, shared):
    override = [None]
    dot = stage.view('dot', lambda dl: dl.add_rect_filled(1, 1, 9, 9, GREY), 10, 10)
    chip = stage.view('chip', lambda dl: dot(left=0, top=0), 10, 10)

    def paint(dl):
        with style(effect=RED, inside={(chip, dot): style(radius=1)}):
            with under(override[0]):
                chip(left=10, top=10)
            dl.add_rect_filled(40, 10, 50, 20, GREY)

    image = stage.show(paint)
    close(image[15, 15], (1., 0., 0.))
    for override[0], expected in ((GREEN, (0., 1., 0.)), ([], light(0.2)), (None, (1., 0., 0.))):
        image = stage.again()
        close(image[15, 15], expected)
        close(image[15, 45], (1., 0., 0.))
    stage.cache.invalidate_id(stage.nodes['dot'])
    assert stage.frame() == ['dot']
    close(stage.image()[15, 15], (1., 0., 0.))
    assert stage.frame() == [] and stage.asked == 0


def test_inherited_effect_skips_marks_and_stops_at_an_empty_list(stage):
    dot = stage.view('dot', lambda draw_list: draw_list.add_rect_filled(1, 1, 9, 9, GREY), 10, 10)

    def chipped(draw_list):
        draw_list.add_rect_filled(2, 2, 28, 18, GREY)
        dot(left=10, top=5)
    chip = stage.view('chip', chipped, 30, 20)

    def paint(draw_list):
        with style(effect=RED):
            draw_list.add_rect_filled(10, 10, 50, 70, GREY)
            draw_list.add_rect_filled(14, 34, 17, 66, WHITE)
            draw_list.add_rect_filled(22, 14, 46, 30, (1.0, 1.0, 1.0, 0.5))
            chip(left=60, top=10)
            with style(effect=[]):
                draw_list.add_rect_filled(60, 40, 110, 70, GREY)
    image = stage.show(paint)
    close(image[50, 40], (1.0, 0.0, 0.0))               # the level
    close(image[50, 15], (1.0, 1.0, 1.0))               # the thin fill on it
    close(image[22, 34], (1.0, 0.5, 0.5), atol=0.03)    # half white over the red
    close(image[20, 64], (1.0, 0.0, 0.0))               # the fill of the view called in the block
    close(image[20, 75], (1.0, 0.0, 0.0))               # the grandchild inherits the effect
    close(image[55, 85], light(0.2))                    # under no effect


def test_object_in_a_table_gives_an_effect_to_everything_inside(stage):
    """The row for `object` selects each view, including the nested one."""
    dot = stage.view('dot', lambda draw_list: draw_list.add_rect_filled(1, 1, 9, 9, GREY), 10, 10)

    def chipped(draw_list):
        draw_list.add_rect_filled(2, 2, 28, 18, GREY)
        dot(left=10, top=5)
    chip = stage.view('chip', chipped, 30, 20)
    everything = {object: style(effect=RED)}

    def paint(draw_list):
        with style(inside=everything):
            chip(left=60, top=10)
    image = stage.show(paint)
    close(image[20, 64], (1.0, 0.0, 0.0))
    close(image[20, 75], (1.0, 0.0, 0.0))


@pytest.mark.parametrize('shared', [True, False])
def test_an_effect_with_reach_is_drawn_under_the_shape_that_far_out(stage, shared):
    halo = effect(GREEN, reach=8)

    def paint(draw_list):
        with style(effect=halo):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    image = stage.show(paint)
    close(image[40, 60], light(0.2))                    # the shape, over its effect
    close(image[40, 35], (0.0, 1.0, 0.0))               # 5 px left of it
    close(image[25, 60], (0.0, 1.0, 0.0))               # 5 px above it
    close(image[40, 28], light(0.1))                    # 12 px left: past its reach
    close(image[18, 60], light(0.1))


def test_under_the_shape_p_and_shape_go_on_past_its_edge(stage):
    """Left of the shape `p.x` is less than 0 and above it `p.y`; `shape` is how far out."""
    ring = effect(RING, reach=8)

    def paint(draw_list):
        with style(effect=ring):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    image = stage.show(paint)
    close(image[40, 37], (1.0, 1.0, 0.0))               # 2.5 px left of it
    close(image[40, 33], (1.0, 0.0, 0.0))               # 6.5 px left: more than 4 out
    close(image[27, 60], (0.0, 1.0, 1.0))               # 2.5 px above it
    close(image[40, 82], (0.0, 1.0, 0.0))               # 2.5 px right of it


def test_what_an_effect_returns_under_a_shape_is_the_pixel_on_a_root_with_no_tint(stage):
    """Nothing is behind these shapes: a colour is itself, a shadow is its alpha over nothing,
    and the light of a glow, which has no alpha, is there all the same."""
    looks = effect(GREEN, reach=8), written('glow'), written('shadow')
    image = stage.show(three(lambda at: looks[at]), width=260, tint=None)
    for at in range(3):
        numpy.testing.assert_allclose(image[40, 30 + 90 * at], [*light(0.2), 1.0], atol=0.02)      # the shape, over its effect
    numpy.testing.assert_allclose(image[40, 15], (0.0, 1.0, 0.0, 1.0), atol=0.02)                  # 5 px left of the first
    near = image[40, 106]                               # 3.5 px left of the second
    assert near[0] > 0.5 and near[0] > near[1] > near[2] and near[3] < 0.02
    below = image[53, 210]                              # 3.5 px below the third
    assert below[3] > 0.1 and below[:3].max() < 0.02
    numpy.testing.assert_allclose(image[40, 65], 0.0, atol=0.004)       # between two of them: past the reach of both


def test_a_list_puts_reach_under_the_shape_wherever_it_stands(stage):
    shade, halo = SHADE, effect(GREEN, reach=8)
    look = [[shade, halo]]

    def paint(draw_list):
        with style(effect=look[0]):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    first = stage.show(paint)
    close(first[40, 60], numpy.array(light(0.2)) * 0.5)
    close(first[40, 35], (0.0, 1.0, 0.0))
    look[0] = [halo, shade]
    numpy.testing.assert_allclose(stage.again(), first, atol=0.004)


def test_effects_inside_the_shape_run_in_their_order_each_on_what_the_last_returned(stage):
    """Premultiplied: `color * 0.5` is half see-through, and a colour with no alpha adds light.
    Halved then warmed keeps all of the red that was added, warmed then halved half of it."""
    half, warm = HALF, WARM
    look = [[half, warm]]

    def paint(draw_list):
        with style(effect=look[0]):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    fill, ground = light(0.2)[0], light(0.1)[0]
    through = 0.5 * fill + 0.5 * ground
    close(stage.show(paint)[40, 60], (through + 0.25, through, through), atol=0.01)
    look[0] = [warm, half]
    close(stage.again()[40, 60], (through + 0.125, through, through), atol=0.01)


def test_an_effect_draws_brighter_than_white(stage):
    def paint(draw_list):
        with style(effect=BRIGHT):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    numpy.testing.assert_allclose(stage.show(paint)[40, 60, 0], 4.0, rtol=0.02)


# --- The effects the design is for ----------------------------------------------------------------

def test_common_effect_blur_samples_the_backdrop_and_leaves_later_ink_sharp(stage):
    from meltygui import effects

    def paint(dl):
        seam(dl)
        with style(effect=effects.blur):
            dl.add_rect_filled(12, 10, 108, 70, WHITE)
        dl.add_rect_filled(58, 30, 62, 50, WHITE)

    image = stage.show(paint)
    dark, pale = light(0.2)[0], light(0.8)[0]
    assert dark < image[20, 59, 0] < image[20, 60, 0] < pale
    close(image[40, 59], light(1))
    assert stage.frame() == [] and not stage.asked


def test_common_effect_glass_zoom_and_zero_bevel(stage):
    from meltygui.effects import glass
    lens = glass(zoom=2., bevel=0., blur=0., frost=0.)

    def paint(dl):
        seam(dl)
        with style(effect=lens):
            dl.add_rect_filled(40, 10, 110, 70, MID)

    image = stage.show(paint)
    # Zoom about x=75 moves the dark/light seam from x=60 to x=45.
    close(image[40, 42], light(0.2))
    close(image[40, 50], light(0.8))
    assert numpy.isfinite(image).all()


def test_common_effect_shadow_tint_is_premultiplied_and_preserves_hdr(stage):
    from meltygui.effects import shadow, glass

    def paint(dl):
        hard = shadow(offset=(0., 10.), blur=0., strength=0.5, tint=(4., 0., 0.))
        with style(effect=[hard, glass(frost=1., shine=0.)]):
            dl.add_rect_filled(30, 15, 90, 55, GREY)

    image = stage.show(paint, tint=(0., 0., 0.))
    close(image[40, 60], light(0.2))
    close(image[60, 60], (2., 0., 0.))
    close(image[68, 60], (0., 0., 0.))


def test_shadow_darkens_the_ground_under_the_shape_and_more_below_it(stage):
    shadow = written('shadow')

    def paint(draw_list):
        with style(effect=shadow):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    image = stage.show(paint, tint=PALE)
    ground = light(0.8)[0]
    close(image[40, 60], light(0.2))                    # the shape, over its shadow
    below, above = image[53, 60, 0], image[26, 60, 0]   # as far below it as above: it falls downward
    assert below < above - 0.03 and above < ground - 0.005
    close(image[77, 60], light(0.8))                    # 27 px below: past its reach


def test_inset_darkens_the_fill_inside_its_top_edge(stage):
    inset = written('inset')

    def paint(draw_list):
        with style(effect=inset):
            draw_list.add_rect_filled(20, 20, 100, 60, PALE)
    image = stage.show(paint)
    fill = light(0.8)[0]
    top, centre, bottom = image[21, 60, 0], image[40, 60, 0], image[58, 60, 0]
    assert top == pytest.approx(0.5 * fill, abs=0.03) and centre == pytest.approx(fill, abs=0.02)
    assert top < bottom < centre


def test_glow_adds_its_light_around_the_shape_and_none_past_its_reach(stage):
    glow = written('glow')

    def paint(draw_list):
        with style(effect=glow):
            draw_list.add_rect_filled(50, 30, 70, 50, GREY)
    image = stage.show(paint)
    near = image[40, 46]                                # 3.5 px left of the shape
    assert near[0] > 0.5 and near[0] > near[1] > near[2]        # its tint, strongest in red
    close(image[40, 60], light(0.2))                    # the shape, over it
    close(image[40, 10], light(0.1))                    # 40 px left: past its reach


def test_glass_shows_what_is_behind_it_blurred_under_its_own_colour(stage):
    """The use to keep in mind. A panel over the seam: seven parts of what is behind it, blurred,
    to three of its own colour. (On a window or a popup of its own the first build may not show
    what is behind it: that is not this case.)"""
    glass = written('glass')

    def paint(draw_list):
        seam(draw_list)
        with style(effect=glass):
            draw_list.add_rect_filled(20, 20, 100, 60, MID)
    image = stage.show(paint)
    dark, pale, fill = light(0.2)[0], light(0.8)[0], light(0.5)[0]
    left, middle, right = image[40, 25, 0], image[40, 60, 0], image[40, 95, 0]
    assert left == pytest.approx(0.7 * dark + 0.3 * fill, abs=0.04)
    assert right == pytest.approx(0.7 * pale + 0.3 * fill, abs=0.04)
    assert left < middle < right


def test_liquid_bends_what_is_behind_its_rim_and_shines_where_it_faces_the_light(stage):
    """A panel whose left edge is 4 px right of the seam: its rim bends what is behind it by up
    to 12 px, so the left rim shows the dark half from across the seam, lit."""
    liquid = written('liquid')

    def paint(draw_list):
        seam(draw_list)
        with style(effect=liquid):
            draw_list.add_rect_filled(64, 20, 104, 60, MID)
    image = stage.show(paint)
    dark, pale = light(0.2)[0], light(0.8)[0]
    close(image[40, 84], light(0.8), atol=0.03)         # 20 px in, past the bevel: what is behind it
    assert dark + 0.1 < image[40, 64, 0] < pale - 0.1   # the left rim: the dark half, and its shine
    assert pale - 0.1 < image[40, 103, 0] < pale + 0.05         # the right rim faces away: pale, no shine


def test_lit_shines_at_the_edge_that_faces_the_light(stage):
    lit = written('lit')

    def paint(draw_list):
        with style(effect=lit):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    image = stage.show(paint)
    top, centre, bottom = image[20:24, 60, 0].max(), image[40, 60, 0], image[56:60, 60, 0].max()
    assert centre == pytest.approx(light(0.2)[0], abs=0.02)
    assert top > centre + 0.05 and bottom < top - 0.05

# --- The names a body is given --------------------------------------------------------------------

def test_p_is_pixels_from_the_top_left_of_the_shape_and_size_its_size(stage):
    def paint(draw_list):
        with style(effect=PLACE):
            draw_list.add_rect_filled(10, 10, 110, 60, GREY)
    image = stage.show(paint)
    close(image[35, 35], (0.255, 0.51, 0.0))            # 25.5 px in, of 100 by 50
    close(image[15, 100], (0.905, 0.11, 0.0))


def test_every_shape_has_its_own_place_and_size(stage):
    """72 fills in one view under one effect, each of another size: one program, a row each."""
    cells = [(4 + 20 * column, 4 + 20 * row, 6 + column, 6 + row) for row in range(6) for column in range(12)]

    def paint(draw_list):
        with style(effect=CELL):
            for x, y, wide, tall in cells:
                draw_list.add_rect_filled(x, y, x + wide, y + tall, GREY)
    image = stage.show(paint, width=248, height=128)
    for x, y, wide, tall in cells:
        close(image[y + 1, x + 1], (1.5 / wide, 1.5 / tall, wide / 32.0), atol=0.03)


def test_shape_is_the_distance_to_the_edge_in_pixels_negative_inside(stage):
    def paint(draw_list):
        with style(effect=EDGE):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    image = stage.show(paint)
    close(image[40, 23], (0.0, 1.0, 0.0))               # 3.5 px inside: inside, and not yet 5
    close(image[40, 30], (1.0, 1.0, 0.0))               # 10.5 px inside


def test_shape_follows_the_round_corners_of_the_fill(stage):
    def paint(draw_list):
        with style(effect=EDGE):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY, 12.0)
    image = stage.show(paint)
    close(image[25, 25], (0.0, 1.0, 0.0))               # 5.5 px from two edges, 2.8 px inside the corner's arc
    close(image[40, 30], (1.0, 1.0, 0.0))               # 10.5 px inside


def test_normal_is_the_direction_out_of_the_shape(stage):
    def paint(draw_list):
        with style(effect=OUTWARD):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    image = stage.show(paint)
    close(image[40, 22], (0.0, 0.5, 0.0), atol=0.1)     # at the left edge: left
    close(image[22, 60], (0.5, 0.0, 0.0), atol=0.1)     # at the top edge: up, which is less y


def test_behind_is_what_is_already_drawn_there_and_a_blur_of_it(stage):
    """A panel over a dark half and a pale half: `behind(p)` shows them as if it were not there,
    `behind(p, 8.0)` blends them at the seam and leaves them 35 px from it."""
    look = [BEHIND]

    def paint(draw_list):
        seam(draw_list)
        with style(effect=look[0]):
            draw_list.add_rect_filled(20, 20, 100, 60, MID)
    dark, pale = light(0.2)[0], light(0.8)[0]
    image = stage.show(paint)
    close(image[40, 30], light(0.2))
    close(image[40, 90], light(0.8))
    assert abs(image[40, 59, 0] - dark) < 0.02 and abs(image[40, 60, 0] - pale) < 0.02        # the seam, sharp
    look[0] = effect(BLURRED, blur=8.0)
    image = stage.again()
    for x in (59, 60):
        assert dark + 0.05 < image[40, x, 0] < pale - 0.05
    close(image[40, 25], light(0.2), atol=0.03)
    close(image[40, 95], light(0.8), atol=0.03)


@pytest.mark.parametrize('blur', [False, True])
def test_floating_stack(stage, blur, monkeypatch):
    cache = stage.cache
    level = [4.]
    lower = stage.view('lower', lambda dl: dl.add_rect_filled(0, 0, 100, 80, WHITE), 100, 80)
    stage.above('lower', effect=effect(TONE, level=1.)(level=lambda: level[0]))
    look = 'return behind(p - vec2(40., 0.), 5.);' if blur else 'return behind(p - vec2(40., 0.));'

    def lens(dl):
        with style(effect=look):
            dl.add_rect_filled(0, 0, 140, 80, WHITE)

    if blur:
        inset = stage.view('inset', lens, 140, 80)
        upper = stage.view('upper', lambda dl: inset(left=0, top=0), 120, 80)
    else:
        upper = stage.view('upper', lens, 120, 80)

    def paint(dl):
        lower(melty_window=True, content_offset=(0, 0), initial=dict(left=30, top=20))
        upper(melty_window=True, content_offset=(0, 0), initial=dict(left=90, top=30))

    def present():
        with cache.capture_frame():
            cache.present((0, 0))
        _, w, h = cache.gpu.image(0)
        return pixels(cache, 0, w, h)

    stage.show(paint, 300, 180)
    image = present()
    close(image[60, 105], (4., 0., 0.))  # the sample is outside the upper window
    close(image[60, 150], (4., 0., 0.))  # the lower window extends through the lens
    close(image[60, 195], light(.1))
    assert (.1 < image[60, 170, 0] < 3.9) == blur
    before = cache.gpu.stats()
    assert stage.frame() == [] and stage.asked == 0
    present()
    assert cache.gpu.stats() == before
    level[0] = 2.
    assert stage.frame() == []
    close(present()[60, 150], (2., 0., 0.))
    cache.graph.state(stage.nodes['lower']).left = 78
    cache.flush()
    image = present()
    close(image[60, 105], light(.1))
    close(image[60, 195], (2., 0., 0.))
    close(image[60, 211], light(.1))
    cache.graph.raise_window(stage.nodes['lower'])
    close(present()[60, 195], light(.1))
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    cache.flush()
    assert cache.gpu.image(0) is None and cache.gpu.is_raster(stage.nodes['upper'])
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', True)
    cache.flush()
    close(present()[60, 195], light(.1))


def test_popup_backdrop_releases_scene_when_effect_removed(stage):
    from meltygui.effects import blur

    cache = stage.cache
    panel = stage.view('panel', lambda dl: dl.add_rect_filled(0, 0, 80, 40, WHITE), 80, 40)
    look = [blur(radius=8.)]

    def paint(dl):
        seam(dl)
        with style(effect=look[0]):
            panel(popup=True, left=20, top=20)

    stage.show(paint)
    with cache.capture_frame():
        cache.present((0, 0))
    assert cache.gpu.image(0)
    _, w, h = cache.gpu.image(0)
    image = pixels(cache, 0, w, h)
    assert light(.2)[0] < image[40, 60, 0] < light(.8)[0]
    look[0] = []
    stage.again()
    assert cache.gpu.image(0) is None
    assert cache.gpu.is_raster(stage.nodes['panel'])
    close(stage.image('panel')[20, 40], light(1.))


def test_behind_in_a_view_is_what_the_views_around_it_drew_there(stage):
    """A view over the seam its caller painted, in the pass that holds both: glass on a panel
    that is a view of its own."""
    def glassy(draw_list):
        with style(effect=BEHIND):
            draw_list.add_rect_filled(0, 0, 80, 40, MID)
    pane = stage.view('pane', glassy, 80, 40)

    def paint(draw_list):
        seam(draw_list)
        pane(left=20, top=20)
    image = stage.show(paint)
    close(image[40, 30], light(0.2))
    close(image[40, 90], light(0.8))
    close(image[40, 59], light(0.2))                    # either side of the seam: read where the view
    close(image[40, 60], light(0.8))                    # stands in the pass, not at its own origin


# --- Values ---------------------------------------------------------------------------------------

def test_a_keyword_is_a_value_of_that_name_and_its_type_is_how_it_is_written(stage):
    """A number is a float, a tuple of two, three or four a vec2, a vec3 or a vec4. Calling the
    effect gives the same one with other values."""
    one = effect(PAIR, level=0.25, pair=(0.5, 0.75))
    two = effect(SUM, rgb=(0.1, 0.2, 0.3), rgba=(0.3, 0.2, 0.1, 1.0))
    three = one(level=0.75)

    def paint(draw_list):
        for at, look in enumerate((one, two, three)):
            with style(effect=look):
                draw_list.add_rect_filled(10 + 35 * at, 20, 40 + 35 * at, 60, GREY)
    image = stage.show(paint)
    close(image[40, 25], (0.25, 0.5, 0.75))
    close(image[40, 60], (0.4, 0.4, 0.4))
    close(image[40, 95], (0.75, 0.5, 0.75))


def test_two_effects_of_a_list_each_have_their_own_value_of_a_name_they_share(stage):
    """`level` is a float in the first, which halves the colour, and a vec3 in the second, which adds it."""
    look = [effect(DIM, level=0.5), effect(LIFT, level=(0.25, 0.0, 0.125))]

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    through = 0.5 * light(0.2)[0] + 0.5 * light(0.1)[0]
    close(stage.show(paint)[40, 60], (through + 0.25, through, through + 0.125), atol=0.01)


def test_a_rule_of_a_value_is_asked_with_that_value_on_the_level_around_it(stage):
    """Three fills, one on the other: each has half the level of the one it is on."""
    look = effect(TONE, level=0.8)(level=lambda parent: parent * 0.5)

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            draw_list.add_rect_filled(30, 20, 90, 60, GREY)
            draw_list.add_rect_filled(50, 30, 70, 50, GREY)
    image = stage.show(paint)
    outer, middle, inner = image[15, 15, 0], image[25, 35, 0], image[40, 60, 0]
    assert outer == pytest.approx(0.4, abs=0.02)        # the value as written is the one around the outermost
    assert middle == pytest.approx(outer * 0.5, abs=0.02) and inner == pytest.approx(middle * 0.5, abs=0.02)


def test_the_level_around_a_fill_is_the_one_it_lies_on_not_the_one_drawn_before_it(stage):
    """Two fills side by side on a third, and one on nothing: both of the pair have half the level
    of the fill under them, and the last the level of the first."""
    look = effect(TONE, level=0.8)(level=lambda parent: parent * 0.5)

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(5, 10, 75, 70, GREY)
            draw_list.add_rect_filled(10, 20, 35, 60, GREY)
            draw_list.add_rect_filled(45, 20, 70, 60, GREY)
            draw_list.add_rect_filled(85, 10, 115, 70, GREY)
    image = stage.show(paint)
    levels = [image[15, 40, 0], image[40, 20, 0], image[40, 60, 0], image[40, 100, 0]]
    assert levels == pytest.approx([0.4, 0.2, 0.2, 0.4], abs=0.02)


def test_the_rows_of_views_in_one_pass_are_each_their_own(stage):
    """A root and four views in it, each fill at another level, all drawn in the root's pass.
    One of the views then runs alone: its row is written again and the others keep theirs."""
    tone = effect(TONE, level=0.0)
    looks = [tone(level=(at + 1) / 5.0) for at in range(4)]
    full = tone(level=1.0)

    def painter(look):
        def paint(draw_list):
            with style(effect=look):
                draw_list.add_rect_filled(2, 2, 18, 18, GREY)
        return paint
    chips = [stage.view(f'chip{at}', painter(look), 20, 20) for at, look in enumerate(looks)]

    def paint(draw_list):
        with style(effect=full):
            draw_list.add_rect_filled(0, 0, 120, 10, GREY)
        for at, chip in enumerate(chips):
            chip(left=10 + 25 * at, top=30)

    def check(image):
        assert image[5, 60, 0] == pytest.approx(1.0, abs=0.02)
        for at in range(4):
            assert image[40, 20 + 25 * at, 0] == pytest.approx((at + 1) / 5.0, abs=0.02)
    check(stage.show(paint))
    stage.cache.invalidate_id(stage.nodes['chip2'])
    assert stage.frame() == ['chip2']
    check(stage.image())


def test_a_value_that_moves_in_one_view_leaves_the_rows_of_the_views_beside_it(stage):
    """Four views in one pass, each fill at the level of a setting of its own. One setting moves:
    that fill follows with no body run and the others are as they were. Then that view runs
    alone, with a level as written: again the others keep theirs."""
    live = [0.2, 0.4, 0.6, 0.8]
    tone = effect(TONE, level=0.0)

    def reads(at):
        return lambda: live[at]
    looks = [tone(level=reads(at)) for at in range(4)]

    def painter(at):
        def paint(draw_list):
            with style(effect=looks[at]):
                draw_list.add_rect_filled(2, 2, 18, 18, GREY)
        return paint
    chips = [stage.view(f'chip{at}', painter(at), 20, 20) for at in range(4)]

    def paint(draw_list):
        for at, chip in enumerate(chips):
            chip(left=10 + 25 * at, top=30)

    def check(image):
        assert [image[40, 20 + 25 * at, 0] for at in range(4)] == pytest.approx(live, abs=0.02)
    check(stage.show(paint))
    live[2] = 1.0
    assert stage.frame() == []
    check(stage.image())
    looks[2], live[2] = tone(level=0.1), 0.1
    stage.cache.invalidate_id(stage.nodes['chip2'])
    assert stage.frame() == ['chip2']
    check(stage.image())


def test_the_ground_of_a_view_reaches_past_the_rectangle_of_that_view(stage):
    """A tinted view called under an effect with reach: its tint is a level, and what is under
    it is drawn in the view around it, not cut at the view's own edge."""
    halo = effect(GREEN, reach=8)
    chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=GREY)

    def paint(draw_list):
        with style(effect=halo):
            chip(left=45, top=30)
    image = stage.show(paint)
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach


@pytest.mark.parametrize('where', ['around its call', 'in its body'])
def test_a_fill_that_is_the_ground_of_its_view_reaches_past_the_rectangle_of_that_view(stage, where):
    """A view that paints its own ground, a fill over all of it, in place of a tint: what is
    under that fill is drawn in the view around it too."""
    image = stage.show(grounded(stage, effect(GREEN, reach=8), where))
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach


# --- Values that move: no view body runs ----------------------------------------------------------

def test_a_rule_that_answers_anew_redraws_and_runs_no_body(stage):
    """The answer is another: the picture follows in that frame, no body ran, and the frame
    after is asked for. The same answer again: nothing is drawn and nothing is asked."""
    live = [0.25]
    look = effect(TONE, level=0.0)(level=lambda: live[0])

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    assert stage.show(paint)[40, 60, 0] == pytest.approx(0.25, abs=0.02)
    assert stage.frame() == [] and stage.asked == 0
    for live[0] in (0.75, 0.5):
        assert stage.frame() == []
        assert stage.asked > 0
        assert stage.image()[40, 60, 0] == pytest.approx(live[0], abs=0.02)
    assert stage.frame() == [] and stage.asked == 0


def test_a_rule_down_a_chain_follows_the_one_it_is_asked_with(stage):
    """The outer level reads a setting and the inner one halves what is around it: when the
    setting moves, both rows are written again, and no body runs."""
    live = [0.8]
    look = effect(TONE, level=0.0)(level=lambda parent: live[0] if parent == 0.0 else parent * 0.5)

    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            draw_list.add_rect_filled(30, 20, 90, 60, GREY)
    image = stage.show(paint)
    assert (image[15, 15, 0], image[40, 60, 0]) == pytest.approx((0.8, 0.4), abs=0.02)
    live[0] = 0.4
    assert stage.frame() == []
    image = stage.image()
    assert (image[15, 15, 0], image[40, 60, 0]) == pytest.approx((0.4, 0.2), abs=0.02)


def test_a_new_reach_runs_the_view_since_it_sizes_what_is_drawn(stage):
    """The halo expands and settles in at most one body run."""
    wide = [8.0]
    halo = effect(GREEN, reach=8)(reach=lambda: wide[0])

    def paint(draw_list):
        with style(effect=halo):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
    close(stage.show(paint)[40, 28], light(0.1))        # 12 px left: past 8
    wide[0] = 16.0
    ran = stage.frame() + stage.frame() + stage.frame()
    assert ran.count('root') <= 1
    close(stage.image()[40, 28], (0.0, 1.0, 0.0))
    assert stage.frame() == [] and stage.asked == 0


def test_a_new_reach_under_the_ground_of_a_view_is_drawn_and_no_body_runs_twice(stage):
    """The reach under a view's tint is drawn in the view around it: whichever of the two runs
    for the new size, the picture follows it."""
    wide = [8.0]
    halo = effect(GREEN, reach=8)(reach=lambda: wide[0])
    chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=GREY)

    def paint(draw_list):
        with style(effect=halo):
            chip(left=45, top=30)
    close(stage.show(paint)[40, 33], light(0.1))        # 12 px left of the view: past 8
    wide[0] = 16.0
    ran = stage.frame() + stage.frame() + stage.frame()
    assert ran.count('root') <= 1 and ran.count('chip') <= 1
    image = stage.image()
    close(image[40, 33], (0.0, 1.0, 0.0))
    close(image[40, 60], light(0.2))
    assert stage.frame() == [] and stage.asked == 0


def test_an_effect_that_names_time_keeps_the_frames_coming_and_runs_no_body(stage):
    def paint(draw_list):
        with style(effect=CLOCK):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    stage.show(paint)
    for _ in range(3):
        assert stage.frame() == [] and stage.asked > 0


def test_time_is_another_from_frame_to_frame_and_no_body_runs(stage):
    """Three rates with no common beat: of three frames, two that follow each other differ."""
    def paint(draw_list):
        with style(effect=SPIN):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    stage.show(paint)
    seen = []
    for _ in range(3):
        assert stage.frame() == []
        seen.append(stage.image()[40, 60, :3].copy())
    assert any(abs(one - other).max() > 0.02 for one, other in zip(seen, seen[1:]))


def test_mouse_is_the_pointer_in_the_pixels_of_p_and_moving_it_runs_no_body(stage):
    def paint(draw_list):
        with style(effect=POINTER):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    stage.show(paint)
    point(stage, 50.0, 40.0)                            # 30 px into the shape, 20 px down
    assert stage.frame() == []
    image = stage.image()
    assert image[40, 50, 0] == pytest.approx(1.0, abs=0.02) and image[40, 80, 0] == pytest.approx(0.0, abs=0.02)


def test_an_effect_that_names_mouse_asks_for_nothing_while_the_pointer_rests(stage):
    def paint(draw_list):
        with style(effect=POINTER):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    stage.show(paint)
    point(stage, 50.0, 40.0)
    assert stage.frame() == []                          # the frame that follows the pointer
    assert stage.frame() == [] and stage.asked == 0
    assert stage.image()[40, 50, 0] == pytest.approx(1.0, abs=0.02)


# --- A body that does not compile -----------------------------------------------------------------

def test_a_body_that_does_not_compile_draws_the_fill_as_written_and_says_so_once(stage, capsys):
    def paint(draw_list):
        with style(effect=BROKEN):
            draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    close(stage.show(paint)[40, 60], light(0.2))
    said = capsys.readouterr()
    assert 'colour' in said.out + said.err
    stage.frame(), stage.frame()
    said = capsys.readouterr()
    assert 'colour' not in said.out + said.err


def test_a_body_that_does_not_compile_says_so_once_for_all_its_fills_views_and_runs(stage, capsys):
    """The same body as a string and as an effect, on two fills and on a view called under it: it
    says so, and says nothing when the root's body runs again and they are all painted anew."""
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(2, 2, 28, 18, GREY), 30, 20)
    again = effect(BROKEN)

    def paint(draw_list):
        with style(effect=BROKEN):
            draw_list.add_rect_filled(10, 10, 50, 70, GREY)
            chip(left=60, top=10)
        with style(effect=again):
            draw_list.add_rect_filled(60, 40, 110, 70, GREY)
    image = stage.show(paint)
    for y, x in ((40, 30), (20, 75), (55, 85)):
        close(image[y, x], light(0.2))
    said = capsys.readouterr()
    assert 'colour' in said.out + said.err
    stage.again()
    said = capsys.readouterr()
    assert 'colour' not in said.out + said.err


# --- A swap ---------------------------------------------------------------------------------------

def swapping(stage, swapped):
    """A root's paint: `chip`, a view on a grey tint with a white fill on its left, called at
    (45, 30); `swapped`: under a row that swaps it for `pill`, on a mid tint, its fill on the right."""
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(2, 2, 12, 18, WHITE), 30, 20, GREY)
    pill = stage.view('pill', lambda draw_list: draw_list.add_rect_filled(18, 2, 28, 18, WHITE), 30, 20, MID)

    def paint(draw_list):
        with style(inside={chip: style(view=pill)}) if swapped else contextlib.nullcontext():
            chip(left=45, top=30)
    return paint


def test_a_view_on_its_tint_as_written(stage):
    image = stage.show(swapping(stage, False))
    close(image[40, 52], light(1.0))                    # its fill
    close(image[40, 60], light(0.2))                    # its tint
    close(image[40, 68], light(0.2))


def test_a_view_swapped_in_is_drawn_on_its_own_tint(stage):
    """A swapped thing is the view that draws it: the tint above that view is its ground."""
    image = stage.show(swapping(stage, True))
    close(image[40, 52], light(0.5))                    # where the fill of the view the code called would be
    close(image[40, 60], light(0.5))
    close(image[40, 68], light(1.0))                    # its own fill
    assert 'pill' in stage.nodes and 'chip' not in stage.nodes
    assert stage.frame() == [] and stage.asked == 0
