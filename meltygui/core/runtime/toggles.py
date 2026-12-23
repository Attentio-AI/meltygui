from dataclasses import dataclass

from meltygui.core.rendering.core_decoration import Core
from meltygui.core.styling.style_core import ImGuiStyleManager
from meltygui.hdr_color import scale_saturation


@dataclass(frozen=True)
class Snippet:
    """One code-suggestion snippet row (see Toggles.TextEditor.AC_SNIPPETS):
    `label` is the popup row text, `insert` REPLACES the typed trigger on
    accept — put `$0` where the caret should land (defaults to the end) —
    `detail` is the dim right-hand preview (falls back to `insert`), and
    `tint` optionally colors the row like a tinted symbol (rgb or rgba)."""
    label: str
    insert: str
    detail: str = ""
    tint: tuple = None


    
    
class Counters:
    # Nested window
    nested_window_count = 18

def rgb_to_hsv(r, g, b):
    maxc = max(r, g, b)
    minc = min(r, g, b)
    rangec = (maxc - minc)
    v = maxc
    if rangec == 0 or maxc <= 0:
        # Grey, and a colour with no positive channel: black. A tint mix can
        # undershoot zero by a hair (line_number_bg gave (0, -0.013, -0.019)).
        return 0.0, 0.0, max(v, 0.0)
    s = rangec / maxc
    rc = (maxc - r) / rangec
    gc = (maxc - g) / rangec
    bc = (maxc - b) / rangec
    if r == maxc:
        h = bc - gc
    elif g == maxc:
        h = 2.0 + rc - bc
    else:
        h = 4.0 + gc - rc
    h = (h / 6.0) % 1.0
    return h, s, v

def hsv_to_rgb(h, s, v):
    if s == 0.0:
        return v, v, v
    i = int(h * 6.0)  # XXX assume int() truncates!
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    i = i % 6
    if i == 0:
        return v, t, p
    if i == 1:
        return q, v, p
    if i == 2:
        return p, v, t
    if i == 3:
        return p, q, v
    if i == 4:
        return t, p, v
    if i == 5:
        return v, p, q

def mix(r1, g1, b1, r2, g2, b2, alpha):
    """Mix two colors with alpha blending"""
    return (
        r1 * (1 - alpha) + r2 * alpha,
        g1 * (1 - alpha) + g2 * alpha,
        b1 * (1 - alpha) + b2 * alpha
    )

class Tint:
    # Saturation boosts go through hdr_color.scale_saturation: never past
    # the tint's own gamut edge (the sRGB edge for an SDR tint, its own
    # extended saturation for a P3 one), so the old 3.0 cap is gone.
    max_value = 10.0


    @staticmethod
    def checkbox_outline():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 1.2
        value_factor = -0.002
        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, -1), Tint.max_value))
        return hsv_to_rgb(*active_hsv)
        
    @staticmethod
    def checkbox_bg():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 1.1
        value_factor = 0.068

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, -1), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.0, 0.0, 0)]
    def checkbox_bg_selected():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.9
        value_factor = 0.108


        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, -1), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.0, 0.0, 0)]
    def checkbox_bg_hovered():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.6
        value_factor = 0.258
        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, -1), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.127, 0.989, 0.0)]
    def checkbox_text_true():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 1.1
        value_factor = 2.125

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, 0), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.9, 0.0, 0)]
    def checkbox_text():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.8
        value_factor = 1.018

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, 0), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.478, 0.053, 0.053)]
    def dd_text(requested_tint=None):
        if requested_tint is None:
            style_manager: ImGuiStyleManager = Core.melty.style_manager
            active_hsv = style_manager.hsv
        else:
            active_hsv = rgb_to_hsv(*requested_tint)

        hue_delta = 0.00
        saturation_factor = 0.4
        value_factor = 2.161

        active_hsv = ((active_hsv[0] + hue_delta),
                      min(0.25, scale_saturation(active_hsv[1], saturation_factor)),
                      min(max(active_hsv[2] * value_factor, 0.85), Tint.max_value))
        return hsv_to_rgb(*active_hsv)


    @staticmethod
    # [tint=(0.54, 0.54, 0.54)]
    def cursor_tint():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.958
        value_factor = 2.899
        min_value = 0.85  # Keep the caret visible on black and very dark tints.

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, min_value), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.54, 0.54, 0.54)]
    def cursor_line_tint():
        # The caret ROW's wash in draw_text. Same hue as the caret, but the
        # brightness is capped at Toggles.TextEditor.cursor_line_max_brightness
        # rather than Tint.max_value: the caret may go too-bright on a bright
        # theme, and the same colour behind a whole row of text at any alpha
        # drowned the glyphs (09-13).
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.958
        value_factor = 2.899

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, 0),
                          Toggles.TextEditor.cursor_line_max_brightness))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.45, 0.45, 0.45)]
    def line_number_tint(requested_tint=None):
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = (rgb_to_hsv(*requested_tint[:3]) if requested_tint is not None
                      else style_manager.hsv)

        hue_delta = 0.00
        saturation_factor = 0.75
        value_factor = 4.10
        # Live guards - see Toggles.TextEditor.gutter_text_min/max_brightness.
        min_value = Toggles.TextEditor.gutter_text_min_brightness
        max_value = max(Toggles.TextEditor.gutter_text_max_brightness, min_value)
        


        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, min_value), max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.17, 0.2, 0.228)]
    def line_number_bg():
        # The gutter follows the editor BODY's painted background, not the main
        # theme tint: the body is a capped depth ramp, but a theme-relative gutter sat a
        # different distance under that for every file tint (a dark tint left
        # the strip near black). bg_color_stack[-1] is the fill the editor
        # painted for the view whose body is running (draw_text is show_bg).
        hue_delta = 0.00
        # Custom knobs - see Toggles.TextEditor.gutter_saturation, gutter_value.
        saturation_factor = Toggles.TextEditor.gutter_saturation
        value_factor = Toggles.TextEditor.gutter_value

        bg_color_stack = Core.melty.bg_color_stack
        body_bg = bg_color_stack[-1] if isinstance(bg_color_stack, list) and bg_color_stack else None
        if isinstance(body_bg, (tuple, list)) and len(body_bg) >= 3 and (len(body_bg) < 4 or body_bg[3] > 0):
            active_hsv = rgb_to_hsv(*body_bg[:3])
        else:
            # No painted body (a bare call outside a show_bg run): fall back
            # to the theme tint, as before.
            style_manager: ImGuiStyleManager = Core.melty.style_manager
            active_hsv = style_manager.hsv

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, 0), Tint.max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.0, 0.325, 0.972)]
    def text_selection():
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 1.313
        value_factor = 1.714
        min_value = 0.4  # The selection wash must remain visible at 40% alpha.
        max_value = 0.6

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, min_value), max_value))
        return hsv_to_rgb(*active_hsv)

    @staticmethod
    # [tint=(0.30, 0.34, 0.40)]
    def scope_guide():
        # The text editor's indent guides for the file with no tint: the
        # window background lifted a little, so the line reads as
        # "background, slightly brighter" whatever the theme (the
        # Toggles.TextEditor.scope_guide_* knobs adjust it later).
        style_manager: ImGuiStyleManager = Core.melty.style_manager
        active_hsv = style_manager.hsv

        hue_delta = 0.00
        saturation_factor = 0.85
        value_factor = 2.2
        min_value = 0.12

        active_hsv = ((active_hsv[0] + hue_delta),
                      scale_saturation(active_hsv[1], saturation_factor),
                      min(max(active_hsv[2] * value_factor, min_value), Tint.max_value))
        return hsv_to_rgb(*active_hsv)


# [tint=(0.27, 0.19, 0.14)]
class Toggles:
    class Rust:
        # Retain cheap @gui commands in a shared pass; promote reusable costly
        # views to textures. Disable for the original per-view raster baseline.
        auto_cache = True

    class Mobile:
        # Follow UIKit's top/side safe areas and draw through to the bottom edge.
        # Disable to use the manual top and bottom reserves below.
        automatic_safe_area = True
        # Manual top inset in UIKit points. Zero allows edge-to-edge content.
        Safezone = 64
        # Manual bottom reserve in UIKit points.
        bottom_safezone = 28
        # During iOS icon generation, top up the artwork's existing transparent
        # margin to 10%. Disable to retain its original fit. Applied on next Run.
        icon_auto_margin = True


    # [tint=(0.85, 0.75, 0.05)]
    class Dropdown:
        # [tint=(0.85, 0.75, 0.05)]
        row_height = 24
        # [tint=(0.85, 0.75, 0.05)]
        min_width = 300
        # [tint=(0.85, 0.75, 0.05)]
        min_height = 33
        # [tint=(0.85, 0.75, 0.05)]
        max_height = 539


    # [tint=(0.103, 0.341, 0.617)]
    class windows:
        # Native EGL/Wayland for app windows; GLFW on other display systems.
        # Chosen when an application's window share group is created.
        # [tint=(0.103, 0.341, 0.617)]
        native_os_windows = True
        # An OS window nothing asked to redraw skips its frame and its swap
        # (surface.Surface.wants_frame); the compositor keeps showing its last
        # buffer. Off: every window draws on every requested frame.
        # [tint=(0.103, 0.341, 0.617)]
        skip_clean_os_windows = True

    # [tint=(0.811, 0.59, 0.29)]
    dynamic_styles = False
    # [tint=(0.811, 0.59, 0.29)]
    dynamic_style_root = (0.12, 0.13, 0.15)
    # [tint=(0.811, 0.59, 0.29)]
    dynamic_text_contrast = 4.5

    # [tint=(0.811, 0.59, 0.29)]
    class TextEditor:


        some_list = [122,-21,311]


        enable_spell_check = False
        # Compound-statement folds (if/elif/else/for/while/try/except/
        # finally/with/match/case) alongside the def/class scopes. Read on
        # the next fold rescan (text edit), not per frame.
        block_fold_ranges = True
        # Enter inside a single-quoted string literal closes it and reopens
        # it on the next line (implicit concatenation, parenthesised when
        # not already inside parentheses) instead of leaving an unterminated
        # string. Read live.
        enter_splits_strings = True
        # Master switch for the live-view pipeline: off = the editor draws no
        # live-view/snapshot markers (and drops the gutter toggle column), and
        # opening a context menu no longer collects - the menu-open stack
        # capture skips the frame-snapshot publish and the one-shot body-locals
        # too. Captured stores persist untouched and the markers come back
        # on re-enable. Read live.
        enable_live_view = True


        # The caret row's wash (Tint.cursor_line_tint, drawn under the text
        # by draw_text): the brightest the wash colour may get (HSV value,
        # 1.0 = SDR white) and its alpha. Raise max_brightness to make the
        # row pop on dark themes; lower it if glyphs get hard to read. Read
        # live.
        # [tint=(0.277, 0.50, 0.50)]
        cursor_line_max_brightness = 0.6
        # [tint=(0.277, 0.50, 0.50)]
        cursor_line_alpha = 0.08


        # Literal-argument TYPE checks in the call lint: a LITERAL argument
        # (False, 3, "x") against a DECLARED param type (a doc C type like
        # `float position`, or a float/int/str/bool annotation) — catches
        # imgui.same_line(False). Stricter than Python's coercions on
        # purpose: numeric params reject bool literals. Expressions, names
        # and None literals are never judged.
        # [tint=(0.256, 0.189, 0.244, 1.0), show_tint=True]
        lint_literal_types = True


        # --- Code-suggestion snippets ---------------------------------
        # trigger -> snippet rows offered when the text just typed ends
        # with the trigger. The key is one trigger string or a TUPLE of
        # alias triggers; the value is a list of Snippet rows. `insert`
        # replaces the whole trigger; `$0` marks the final caret. Adding
        # a shortcut = adding one entry here (read live, hotswap-safe).
        # [expanded=False]
        AC_SNIPPETS = {
            ("#"): [
                Snippet("", "# [$0]", "# [ ... ]", tint=(0.161, 0.027, 0.047)),
            ],
            ("#[", "# ["): [
                Snippet("", "# [tint=($0), show_tint=True]", tint=(0.756, 0.283, 0.08, 1.0)),
            ],
            ("t"): [
                Snippet("black", "tint=(0.0, 0.0, 0.0, 1.0)", "", tint=(0.05, 0.05, 0.05)),
                Snippet("white", "tint=(1.0, 1.0, 1.0, 1.0)", "", tint=(1.0, 1.0, 1.0)),
                Snippet("red", "tint=(0.72, 0.11, 0.11)", "", tint=(0.72, 0.11, 0.11)),
                Snippet("green", "tint=(0.13, 0.55, 0.13)", "", tint=(0.13, 0.55, 0.13)),
                Snippet("blue", "tint=(0.071, 0.354, 0.511)", "", tint=(0.071, 0.354, 0.511)),
                Snippet("orange", "tint=(0.85, 0.45, 0.05)", "", tint=(0.85, 0.45, 0.05)),
                Snippet("yellow", "tint=(0.85, 0.75, 0.05)", "", tint=(0.85, 0.75, 0.05)),
                Snippet("purple", "tint=(0.45, 0.15, 0.60)", "", tint=(0.45, 0.15, 0.60)),
                Snippet("teal", "tint=(0.05, 0.55, 0.55)", "", tint=(0.05, 0.55, 0.55)),
                Snippet("pink", "tint=(0.90, 0.40, 0.60)", "", tint=(0.90, 0.40, 0.60)),
                Snippet("gray", "tint=(0.5, 0.5, 0.5)", "", tint=(0.5, 0.5, 0.5)),
                Snippet("cyan", "tint=(0.05, 0.70, 0.85)", "", tint=(0.05, 0.70, 0.85)),
                Snippet("magenta", "tint=(0.80, 0.10, 0.80)", "", tint=(0.80, 0.10, 0.80)),
                Snippet("brown", "tint=(0.45, 0.28, 0.12)", "", tint=(0.45, 0.28, 0.12)),
            ],

            ("white", "(1"): [
                Snippet("", "(1.0, 1.0, 1.0, 1.0)", ""),
            ],
            ("black", "(0"): [
                Snippet("", "(0.0, 0.0, 0.0, 1.0)", "", tint=(0.05, 0.05, 0.05)),
            ],
            ("blue", "(0."): [
                Snippet("", "(0.071, 0.354, 0.511)", "", tint=(0.071, 0.354, 0.511)),

            ],
            ("red", "(0."): [
                Snippet("", "(0.72, 0.11, 0.11)", "", tint=(0.72, 0.11, 0.11)),
            ],
            ("green", "(0."): [
                Snippet("", "(0.13, 0.55, 0.13)", "", tint=(0.13, 0.55, 0.13)),
            ],
            ("orange", "(0."): [
                Snippet("", "(0.85, 0.45, 0.05)", "", tint=(0.85, 0.45, 0.05)),
            ],
            ("yellow", "(0."): [
                Snippet("", "(0.85, 0.75, 0.05)", "", tint=(0.85, 0.75, 0.05)),
            ],
            ("purple", "(0."): [
                Snippet("", "(0.45, 0.15, 0.60)", "", tint=(0.45, 0.15, 0.60)),
            ],
            ("teal", "(0."): [
                Snippet("", "(0.05, 0.55, 0.55)", "", tint=(0.05, 0.55, 0.55)),
            ],
            ("pink", "(0."): [
                Snippet("", "(0.90, 0.40, 0.60)", "", tint=(0.90, 0.40, 0.60)),
            ],
            ("gray", "(0."): [
                Snippet("", "(0.5, 0.5, 0.5)", "", tint=(0.5, 0.5, 0.5)),
            ],
            ("cyan", "(0."): [
                Snippet("", "(0.05, 0.70, 0.85)", "", tint=(0.05, 0.70, 0.85)),
            ],
            ("magenta", "(0."): [
                Snippet("", "(0.80, 0.10, 0.80)", "", tint=(0.80, 0.10, 0.80)),
            ],
            ("brown", "(0."): [
                Snippet("", "(0.45, 0.28, 0.12)", "", tint=(0.45, 0.28, 0.12)),
            ],


            ("dl",): [
                Snippet("", "dl = imgui.get_window_draw_list()", ""),
            ],
            ("rect",): [
                Snippet("", "dl.add_rect_filled(x, y, x + w, y + h, ($0), "
                            "rounding=getattr(draw_state, 'corner_radius', 6))",
                        ""),
            ],
            ("pos",): [
                Snippet("", "pos = imgui.get_cursor_screen_pos()", ""),
            ],
            ("u32",): [
                Snippet("", "($0, 1.0)", ""),
            ],
            ("txc",): [
                Snippet("", "imgui.text_colored($0, 1.0, 1.0, 1.0, 1.0)", ""),
            ],
            ("ga",): [
                Snippet("", "getattr(draw_state, '$0', None)", ""),
            ],
            ("r"): [
                Snippet("", "request_render()", ""),
            ],
        }

        @staticmethod
        def usage_tint(users):
            """Background-wash color for a symbol-usage span in the editor — a
            heat ramp on `users`, the number of jump targets that occurrence
            fans out to (the rows the usage-jump dropdown would show). One
            target is a faint washed-out steel blue; it climbs to a bright deep
            orange by ~six, so a click that fans out reads hot at a glance while
            a straight jump-to-definition stays cool. The hue walks the warm
            side of the wheel (blue → violet → red → orange) rather than lerping
            straight down through green.

            Returns (r, g, b, a) floats in 0..1 (a = opacity). Edit freely to
            restyle the wash — it is read live, so changes show immediately."""
            t = min(max(users, 1) - 1, 5) / 5.2
            v = max(0.13, 0.88 * t + 0.3)           
            usage_tint = (0.204, 0.224, 0.239)
            usage_tint = (*usage_tint, v)
            return usage_tint
        # Definition tints: a class/def whose definition carries a tint
        # (@defaults(tint=...), a '# [tint=...]' override comment, or a
        # class-body tint=...) gets a full-body background wash in the editor,
        # and every occurrence of that symbol - even when its definition lives
        # in another file - gets a small wash of the same color. The washes take
        # the tint's rgb with these alphas (the tint's own alpha is a view-
        # wide opacity, not meant for text washes). All read live


        # [tint=(0.72, 0.11, 0.11), show_tint=True]
        scope_guide_alpha = 0.5
        scope_guide_thickness = 1.0

        # [tint=(0.72, 0.11, 0.11), show_tint=True]
        def_block_alpha = 1.0

        # [tint=(0.72, 0.11, 0.11), show_tint=True]
        def_symbol_alpha = 1.0


        # Gutter background saturation/value — the hsv multipliers
        # Tint.line_number_bg applies to the editor BODY's painted background
        # (the show_bg fill under the text, already capped),
        # so gutter_value is the strip's brightness as a FRACTION of the
        # body's: 1.0 = same brightness as the text background, lower =
        # darker strip. Lower saturation = greyer, calmer strip. (Before
        # 09-14 both applied to the raw theme tint, value 0.325.)
        # [tint=(0.85, 0.75, 0.05), show_tint=True]
        gutter_saturation = 1.046
        # [tint=(0.13, 0.55, 0.13), show_tint=True]
        gutter_value = 0.8
        # Gutter TEXT (line numbers) hsv-value guards, applied in
        # Tint.line_number_tint AFTER its value scale: the floor keeps the
        # numbers legible on a dark theme tint, the ceiling stops a bright
        # one from pushing them to full white over the body text. Hue and
        # saturation kept. The floor wins if they cross.
        # [tint=(0.13, 0.55, 0.13), show_tint=True]
        gutter_text_min_brightness = 0.45
        # [tint=(0.13, 0.55, 0.13), show_tint=True]
        gutter_text_max_brightness = 0.8


        # Falloff hardness for the blur's inverse-square profile - how
        # concentrated the "lightsource" is. Higher = tighter core with a
        # longer radial tail; 0 falls back to the default linear feather.
        def_line_blur_falloff = 3.044


    # [tint=(0.013, 0.583, 0.013), show_tint=True]
    class Voxels:
        # Artistic curve on the finished volume image, applied to the LINEAR
        # light the raymarch hands the fp16 scene (the presentation pass
        # does the one sRGB encode): 1.0 = untouched (colorimetrically
        # "correct"), above 1 darkens the mids against the studio's darks.
        # Read live per frame by draw_voxels.
        gamma = 1.00

        # The CUDA raymarcher's finished image reaches the display GPU's
        # texture GPU to GPU (a registered pixel buffer; from another GPU a
        # peer copy the driver stages itself). Off, or where CUDA cannot
        # reach the display GPU: a pinned host buffer and glTexSubImage2D.
        cuda_image_interop = True


        # What the volume's FLOOR shadow darkens toward (both the GL and the
        # cuda_march paths). Neutral grey-black; the UI's own window
        # shadows keep their blue-black Toggles.shadow_color. Read live
        # per render.
        floor_shadow_color = (0.03, 0.03, 0.03)

    # [tint=(0.545, 0.451, 0.248)]
    class UIScale:
        # Auto-pick the UI scale each frame from the resolution of the monitor
        # the OS window sits on: 4k-and-larger panels get 1.5, everything else
        # 1.0 (detect_auto_scale in fonts.py; rechecked every ~120 frames, so
        # dragging the window to another monitor retunes soon after). False =
        # use the manual scale below. Read live.
        auto_scale = False

        # The scaling dial, used when auto_scale is off. It reaches the screen
        # exactly two ways (Melty.apply_ui_scale / Melty.begin_frame): every
        # font is RE-BAKED at scale x its authored physical size, and imgui's
        # style metrics (padding, spacing, rounding, borders) are multiplied
        # by it. Coordinates are untouched - window sizes and hand-placed
        # pixel offsets in the code do NOT scale, so this is a text-and-chrome
        # scale, not a zoom. That's on purpose: the whole-interface zoom this
        # replaced (logical display + magnify at present time) forced every
        # offscreen tile to allocate and repaint at physical resolution and
        # put a resample between tile and screen - slow, and soft at any scale
        # but 1. Sanitized through glfw_utils.clamp_ui_scale: outside
        # 0.5..3.0 (or NaN/garbage) is read as 1.0, so a typo can't bake a
        # 20x font atlas. Changing it re-rasterizes all 18 fonts - a ~0.3s
        # operation and a ~64->128MB atlas at 1.25 - so it is a setting to
        # change deliberately, not to animate. 1.0 = the authored look.
        scale = 1.00

    # [tint=(0.545, 0.451, 0.248)]
    class Fonts:
        # Subpixel ("ClearType"-style) text anti-aliasing. The atlas is baked
        # 3x oversampled horizontally and each glyph quad covers 3 atlas texels
        # per screen pixel; the text shaders (overlay_renderer.py, the Rust
        # raster in native/gui_prototype/src/texture.rs) read them as
        # per-channel coverage. It only looks right on a panel whose pixels
        # are three vertical stripes:
        #   'auto'  the stripe order the compositor reports for the window's
        #           output (Wayland wl_output), grayscale on a rotated panel,
        #           RGB where it reports nothing usable: GLFW, macOS, Windows
        #           and Hyprland, which calls every output stripeless.
        #   'rgb'   stripes red, green, blue from the left: nearly every LCD.
        #   'bgr'   the mirrored order (orange / blue fringes on the wrong
        #           sides of every glyph under 'rgb').
        #   'off'   grayscale: OLED (PenTile, QD-OLED triangles), rotated or
        #           scaled outputs, or whenever fringes show. No platform
        #           tells an OLED from an LCD reliably, so this is the lever.
        # Resolved by window_api.text_subpixel. Read live per frame.
        subpixel = 'auto'

        # Contrast curve on glyph coverage: coverage ** (1 / text_gamma).
        # > 1 darkens the anti-aliased mid-tones so strokes read thicker
        # (Java2D's "high contrast"); 1.0 = linear coverage, the unaltered
        # rasterizer output. Applies in both LCD and grayscale modes to glyphs
        # only - never to rects / lines / images. Read live per frame.
        text_gamma = 1.0

        # Replace stb_truetype's glyph bitmaps with FreeType light-hinted
        # LCD renders at atlas bake (meltygui-imgui: FontAtlas.bake): baselines,
        # x-heights and crossbars snap to pixel rows instead of smearing
        # over two - the other half of the LCD look, grayscale being the
        # first. Needs freetype-py; glyphs the hinter grows past their
        # atlas rect keep stb's bitmap. Read at atlas bake: must under a
        # UI-scale change to apply.
        freetype_hinting = True

        # Style variants (FontManager.styled_font: a Font at another native
        # size / weight) leave the atlas at a bake when no view asked for
        # them in this many bakes before it. Every bake runs each view again,
        # so a size in use is asked for at each: raise it to keep sizes a
        # slider passed through (each one makes every later bake longer:
        # at 2 a 3 s size drag grew the atlas to 8192x16384 and its bakes to 1 s).
        variant_idle_bakes = 1
        # Hard cap on retained variants past the idle window: the least
        # recently drawn go first. Bounds the atlas after a long style drag.
        max_font_variants = 96

    # [icon=""]

    # [tint=(0.62, 0.36, 0.52)]
    class HDR:
        # HDR / wide-gamut colour (gl_gui/hdr_color.py). Colour tuples are
        # EXTENDED sRGB: 1.0 = the panel's SDR reference white, above it is
        # brighter and negatives are outside the sRGB gamut (write them with
        # white(n) / p3(r, g, b)). The GPU works in linear scRGB fp16 and
        # the presentation pass (Melty.post_frame) encodes for the output.

        # Ceiling of the HDR byte curve, in multiples of reference white on
        # P3 primaries: the brightest fully saturated colour a vertex can
        # carry (white(64) on a 250-nit desktop is 16 000 nits — headroom
        # for a dimmed desktop, not a target). Raising it spreads the same
        # 255 codes over more octaves (see vertex_octaves). Read live by the
        # packer and the shaders.
        # [tint=(0.62, 0.36, 0.52)]
        vertex_range = 64.0
        # Octaves below vertex_range the 255 codes cover: code 1 sits at
        # vertex_range / 2^vertex_octaves, code 0 is exactly zero. 12 -> ~21
        # codes per doubling (a 3.3 % step), enough for accents; long
        # smooth HDR gradients want more codes, not more octaves.
        # [tint=(0.62, 0.36, 0.52)]
        vertex_octaves = 12.0
        # Presentation encode of the linear scRGB scene into the 8-bit
        # swapchain AND the surface's colour tag (wayland_color.py):
        # "auto" — extended linear where the compositor and the driver allow
        # it, else PQ whenever the compositor offers colour management (the
        # Hyprland HDR session), sRGB otherwise (GNOME); "linear" — the
        # scene handed over as half-float buffers tagged extended linear:
        # not quantized, and no ceiling (PQ ends at 10,000 nits before the
        # desktop's brightness is applied); "pq" — BT.2020 + ST 2084 through
        # the 8 bit window, surface tagged PQ; "srgb" — SDR, untagged:
        # everything clips to the sRGB gamut and to white. Read live.
        # [tint=(0.62, 0.36, 0.52)]
        output = "auto"
        # Under the "pq" encode a colour of 1.0 is shown at the desktop's
        # SDR reference white — read from the compositor's preferred image
        # description for our surface (wayland_color.query_preferred;
        # Hyprland: the monitor's sdr_max_luminance) and re-read whenever
        # it changes, so the studio's white tracks the desktop's SDR white
        # setting like every untagged window. Off = pin pq_reference_nits.
        # [tint=(0.62, 0.36, 0.52)]
        follow_desktop_white = True
        # Nits of reference white (a colour of 1.0) under the "pq" encode
        # when the compositor doesn't say (no luminances in its preferred
        # description) or follow_desktop_white is off.
        # [tint=(0.62, 0.36, 0.52)]
        pq_reference_nits = 250.0
        # Ceiling on TEXT brightness, in stops above the desktop's white:
        # glyph pixels of the draw-list renderer and the text-texture bake
        # are scaled down (hue kept) so no channel exceeds 2^text_max_stops
        # — an HDR colour reaching a label through a style, a tint or an
        # emphasis lift read as blinding white on the PQ desktop (09-14).
        # Backgrounds, icons drawn as rects and images keep their full
        # headroom; 0 = clamp text at reference white. Read live.
        # [tint=(0.62, 0.36, 0.52)]
        text_max_stops = 1.0

    # [tint=(0.36, 0.42, 0.52)]
    class Melty:
        # Custom client-side titlebar: undecorated OS window so the UI sticks
        # to the top of the display, with min/max/close drawn to the overlay
        # drawlist top-right and drag/edge-resize handed to the WM via
        # _NET_WM_MOVERESIZE (titlebar.py). X11/XWayland only: on native
        # Wayland this is NOT consulted - with wayland_native_frame (below)
        # the min/max/close buttons always draw (GLFW's fallback frame has
        # none of its own) while the OS window KEEPS that frame (its caption
        # strip + borders are the only move/resize surface there; no GLFW
        # route to xdg_toplevel.move). Applied live per frame
        # (glfw.set_window_attrib) and read at boot for the DECORATED hint.
        enhanced_titlebar = False

        # GNOME Wayland only. GNOME offers no server-side decorations, so
        # GLFW hands its OS window to libdecor, and its GNOME plugin
        # repaints the whole title bar + frame on the fly for EVERY resize
        # configure: 38 ms a step at a 4072×2136 window, 59 ms at 7000×2000,
        # inside glfw.wait_events before render() even starts, and the
        # configures queue up while the frame runs - the 2s OS-window
        # resize. On, GLFW skips libdecor (WAYLAND_DISABLE_LIBDECOR init
        # hint) and draws its own fallback frame: a plain caption strip +
        # 4 px borders that move/resize through the compositor at <1 ms a
        # step, with no buttons - titlebar.py draws min/max/close over it. Read
        # by the FIRST glfw.init() of the day (the launcher process,
        # glfw_utils.apply_wayland_frame_hint), so a change takes effect on
        # the next model_server restart, like the cursor size.
        wayland_native_frame = True

        # With wayland_native_frame: keep GLFW's fallback frame - a 24 px
        # caption strip (drag = move) + 4 px borders (drag = resize), sizes
        # GLFW hardcodes - or drop it and run frameless: the buttons are
        # titlebar.py's, resizing is the right-drag anywhere in the window
        # (app-driven glfw.set_window_size, bottom-right corner - Wayland
        # prefers the top-left; the edge zones ask the compositor:
        # xdg_toplevel.resize) and MOVING is xdg_toplevel.move from the
        # drag strip / drag-anywhere (gl_gui/wayland_move.py - Super+drag
        # semantics, driven by the compositor). Applied live
        # (sync_decoration).
        wayland_show_frame = False

        # px height of the invisible drag strip along the top edge - a drag
        # outside inside it (a few px of travel past the press) moves the OS
        # window; a clean click there falls through to whatever view is under
        # the cursor. Double-click toggles maximize (unless
        # disable_double_click_maximize below).
        drag_strip_height = 50

        # On (default): the drag strip never subscribes to double-click, so
        # it falls through to the view under the cursor like any other
        # click. Off: a double-click on the strip toggles the OS window's
        # maximize, the WM caption rule. Applied live (each frame).
        disable_double_click_maximize = True

        # Left-drag ANYWHERE in the window moves the OS window, the meltygui
        # way — as the worst-priority drag subscriber: a view that wants the
        # drag (window headers, sliders, text selection, dnd) always wins,
        # while an unclaimed drag on bare background moves the window. Off =
        # only the strip moves. Double-click-maximize stays strip-only.
        move_drag_anywhere = True

        # Show the desktop's "move" pointer (mouse_state.MOVE) wherever a
        # left drag would move a window: a meltygui window's bare areas (its
        # resize handle) and the OS window's drag strip / drag-anywhere
        # background. Off = the normal arrow there.
        window_move_cursor = True

        # Which window controls the frameless chrome shows, and on which
        # side. "" (the default) follows the DESKTOP's own title-bar button
        # setting, what GTK / Qt header bars follow (gl_gui/titlebar_buttons
        # .py: the GNOME key `org.gnome.desktop.wm.preferences button-layout`
        # via gsettings — GNOME, Budgie, and any desktop with a dconf
        # profile, Hyprland included — Cinnamon's and MATE's keys, KDE's
        # kwinrc, xfwm4's button_layout, then the settings portal), read on
        # a background thread at boot, on focus gain and every
        # titlebar_button_refresh_s. A GNOME-syntax string pins it instead:
        # "left:right", comma-separated minimize / maximize / close —
        # "close,minimize,maximize:" puts every control on the left,
        # ":minimize,close" drops the maximize button, "" + no colon is all
        # left (mutter's rule). Applied live (each frame).
        # [tint=(0.55, 0.75, 0.35)]
        titlebar_button_layout = ""
        # Seconds between re-reads of the desktop's button setting while
        # frames render (0 = only at boot and on focus gain).
        # [tint=(0.55, 0.75, 0.35)]
        titlebar_button_refresh_s = 30
        # On Lukas's patched Hyprland (the compositor has
        # general:left_drag_move) the chrome also shows the desktop's
        # window-gesture toggle — the hyprbars `state = "left_drag_move"`
        # button: lit while the COMPOSITOR moves this app's windows on a
        # plain left drag and resizes them on a right drag, faded while the
        # app is in left_drag_move_exclude + right_drag_resize_exclude and
        # does both itself (drag-anywhere xdg move, right-drag through the
        # edge physics, nested meltygui windows' own right-drag). A click flips
        # it through desktop/left-drag-toggle --gestures (persisted by the
        # desktop's Settings). Innermost of the right group.
        # Off = never shown. (gl_gui/hypr_left_drag.py)
        # [tint=(0.55, 0.75, 0.35)]
        titlebar_move_toggle = True

        # px hit zones for edge/corner resize on the undecorated window.
        resize_border = 6
        resize_corner = 18

        # The GLFW window's four edges are collision edges in the column
        # edge system, one level above the nested meltygui windows
        # (gl_gui/os_edges.py): a meltygui window edge or a column cascade
        # pushed into the OS edge moves it (the surface grows, or the
        # window moves), the screen's work area is the wall outside it (its
        # position from the GNOME extension's feed — installation_helper
        # — glfw on X11), and an edge blocked by a wall grows its window on
        # the other side, just like a meltygui window's edge against the
        # display. Off, or with no position feed: the display edges are
        # immovable walls and the old in-display pin-and-slide remains.
        push_os_window_edges = True
        # A window MOVED by hand (left-drag) pushes the OS window's edge it
        # runs into out of its way, like any collision — but the move
        # itself is not clamped: the OS edge stops at the screen and the
        # window keeps going, so a window can be dragged partly off the
        # display on purpose (Lukas 08-27) - except above the display's
        # TOP (window_top_hard_limit).
        window_move_pushes_os_edges = True
        # A meltygui window's TOP never passes the top of the DISPLAY (the
        # work area, os_frame.display_rect): a hand move - its own or a
        # parent's it rides with - first pushes the OS edge back to the
        # screen as usual, then the remainder is clamped, so the window's
        # header always stays reachable (Lukas 08-28). The other three
        # sides stay free.
        window_top_hard_limit = True
        # Console trace of the OS edge model (foreign moves / resizes seen,
        # OS edges pushed and the surface request per frame). Off: it prints
        # per push and per frame, a real cost at 120 fps.
        push_os_window_edges_trace = False
        # Feedback-loop guard (diagnostics/edge_motion_guard): while a mouse
        # button is held, an edge moving faster or farther than the pointer
        # is logged to the resize trace with the app's geometry state and the
        # solver stacks that moved it. Cheap (one pass over the edges per
        # frame). Also enables draw-state geometry jitter candidates, sampled
        # at wrapper exit with bounded before/after frames in the resize log.
        # Off only to silence a known report while investigating.
        edge_motion_guard = True
        # Hyprland has no window-geometry event, so the position feed
        # (geometry_feed's hyprland backend) POLLS its request intervals
        # this often on its own thread - a `j/clients` round trip is
        # ~0.03 ms, so 120 Hz is reasonable; lower it temporarily to reduce
        # the OS edge physics' reaction time on purpose.
        hyprland_feed_poll_hz = 120

        # Tint of the OS-window chrome: the minimize / maximize / close
        # controls titlebar.py draws top-right. Each is painted exactly like
        # a window header's close button (draw_header_end's flat_button),
        # with this tint set in the style manager the way the header runs
        # under its window's tint — copy a window's tint here to match it.
        # [tint=(0.55, 0.75, 0.35)]
        melty_window_tint = (0.653, 0.758, 0.806)

        # Tint of a meltygui APP's root surface (surface.Surface.frame): the
        # ground every @glfw_window body draws on, painted through draw_bg
        # exactly as the studio's Main Window paints its desktop, so a
        # window filling the surface sits at bg depth 1 like a studio window
        # (at depth 0 over a black bg stack every root came out black,
        # 09-12). A `@glfw_window(tint=...)` overrides it per window. The
        # studio's default draw_state tint, so the two look alike.
        # [tint=(0.55, 0.75, 0.35)]
        app_root_tint = (0.11, 0.12, 0.14)

        # Rounded corners on the frameless OS window (px; 0 = square). The
        # window is created with a transparent framebuffer (boot-time -
        # restart to change 0 ↔ >0) and titlebar.composite_window_frame runs
        # last in Melty.post_frame: a fullscreen pass premultiplying the
        # frame by the surface's rounded-rect coverage (anti-aliased mask),
        # which also clips the alpha imgui's blending leaves below 1 -
        # without it the desktop would bleed through every translucent
        # draw. The radius itself applies live; 0 while maximized.
        window_corner_radius = 14

        # Client-side window shadow (GNOME draws none for Wayland clients):
        # px of transparent margin the OS surface keeps around the content.
        # imgui sees only the content (SplitOverlayRenderer insets the
        # viewport and offsets the pointer); the masks cover the whole
        # surface, and the shadow pass (ShadowPass, frame_* uniforms)
        # writes whatever shadow lands outside the content with premultiplied
        # alpha - the inner windows' own shadow casts, continued beyond the
        # content. This is the FLOOR: the ceiling grows to the shadow's reach on
        # the current surface (titlebar.shadow_reach, from the cast
        # shader's terms - ~80 px at 4072 wide, ~144 at 7680), since a
        # margin shorter than the shadow cuts it mid-fall as a hard band.
        # Collapses to 0 while maximized / fullscreen. 0 = no margin.
        # Applies live.
        window_shadow_margin = 40

        # add_shadow lift of the whole content rect over the transparent
        # surroundings (draw_melty_windows) - how pronounced the OS window's
        # shadow is. Depth is at paint rank 0: keep it deep below the
        # windows' ranks (they start at layer 64) or it would flatten the
        # inner windows' own shadow. 0 = only the root's own mark casts.
        window_shadow_lift = 20
        # add_shadow() rect marks stamped as ONE instanced draw per blend
        # equation (blit_offscreen._stamp_shadow_marks_batched) instead of
        # ~10 GL calls per mark: 2.5 ms → ~0.3 ms a frame with ~280 marks.
        # Off = the per-mark path (compare if a shadow looks different).
        # [tint=(0.95, 0.55, 0.15)]
        batch_shadow_stamps = True
        # finalize_captures rebuilds the tile / full depth masks and the glow
        # buffer (passes 4–6) only when their INPUTS changed — mask rects,
        # shadow marks, retained emitters, window order — and keeps last
        # frame's textures otherwise (a keystroke or selection drag changes
        # pixels, not geometry). Off = the old rebuild-every-frame path.
        # [tint=(0.95, 0.55, 0.15)]
        mask_rebuild_on_change = True

    # [tint=(0.635, 0.728, 0.725)]
    class Style:
        # Ceiling on the PERCEIVED brightness (0.299r + 0.587g + 0.114b) of
        # the imgui widget fills the style manager derives from the window
        # tint — buttons, frame backgrounds (text edits, drag/slider tracks)
        # and slider grabs — applied in ImGuiStyleManager.set_imgui_tint
        # right after the hsv transform. Those fills sit under light text,
        # so a bright background tint (v -> 1) lifted them to the text's
        # brightness and the widgets read blank; the cap SCALES the channels
        # (hue and saturation kept) instead of washing toward gray. Text,
        # check-mark and window/header colors are not capped. Read live on
        # every set_imgui_tint call. 0 disables.
        # [tint=(0.635, 0.728, 0.725, 1.0), show_tint=True]
        widget_max_brightness = 0.3


    # [tint=(0.85, 0.22, 0.25)]
    class InputRecording:
        # Record every launch to a new file in ~/.cache/meltygui/input_recordings,
        # so the session that crashed is already on disk (crash reproduction,
        # usage analytics). MELTY_RECORD_INPUT=1 does the same for one launch.
        # Applies at the next launch.
        record_on_launch = False
        # Typed characters and unmodified keys are part of a recording. Turn
        # off to keep keystrokes out of analytics recordings: shortcuts, clicks,
        # drags and scrolls are still recorded, but text fields replay empty.
        # Applies to the next recording.
        record_typed_text = True
        # Cursor moves smaller than this (px, both axes) are not recorded.
        # A replayed drag follows at most 8 waypoints, so raising it mainly
        # shrinks the file. Applies to the next recording.
        # [tint=(0.939, 0.453, 0.245)]
        move_sample_min_px = 1.0
        # Starting a recording deletes the oldest files beyond this many.
        # [tint=(0.939, 0.453, 0.245)]
        keep_recordings = 50


    # [tint=(0.478, 0.053, 0.053)]
    class CrashReports:
        # Every trace print_stack_trace prints is also written, ANSI-stripped,
        # as a text file under `directory` (glfw_utils.save_crash_report);
        # the Crash Reports window (view/playground/crash_reports.py) lists
        # them. Off = print only.
        # [tint=(0.13, 0.55, 0.13), show_tint=True]
        auto_save = True
        # Where the reports go — one file per trace, named by time + error.
        # [tint=(0.35, 0.85, 0.94), show_tint=True]
        directory = "~/.lsd/crash_reports"
        # The oldest reports are deleted once more than this many exist, so
        # a crash loop can't fill the disk. 0 = keep everything.
        # [tint=(0.994, 0.872, 0.0), show_tint=True]
        max_reports = 300




    # [tint=(0.04, 0.05, 0.07)]
    class CodeEditor:

        # ── Text undo steps (UndoManager.record, IntelliJ-style) ──
        # Typing folds into one Ctrl+Z step while it stays in one place ( one
        # editor, keystrokes landing on the selection's caret edge, same
        # insert/delete direction) and, with undo_word_steps, until a new
        # word starts with a non-space typed character after whitespace: "hello
        # world" undoes as "world" then "hello"; a Backspace run mirrors this
        # (" world" then "hello"). No pause ever commits a step, and nothing
        # folds across an undo/redo. An edit that is not keystroke-sized -
        # inserts or removes a line (Enter + auto-indent), more than
        # undo_typing_max_chars characters at once (paste, tab, a completion,
        # a comment toggle) or replaces a selection - is always its own step.
        # Raise undo_typing_max_chars if fast typing on a slow frame splits
        # words too often (a frame's keystrokes arrive as one edit).
        undo_word_steps = True
        undo_typing_max_chars = 3

        # Boundary stroke around the whole shape (wash edges + S-curves).
        ribbon_edge_alpha = 0.00
        ribbon_edge_thickness = -0.35


    # 3D mouse (3Dconnexion SpaceMouse). The device side is read by
    # events/space_mouse.py - the spacenavd socket client and the per-frame
    # pump that feeds the InputHandler a "space_mouse" axes event, each axis
    # the deflection integrated over the frame in full-deflection-seconds -
    # and the navigation knobs below are how draw_voxels turns those axes
    # into tilt / spin / roll / cam_zoom / pan (voxel_camera.apply_space_mouse),
    # so every sensitivity reads "per second at full push". All read live.
    # [tint=(0.181, 0.119, 0.294)]
    class SpaceMouse:
        # ── navigation (draw_voxels) ──

        # Rotation model, independent of the mouse's. "trackball": the puck's full
        # rotation vector rotates the view freely about the orbit center in
        # VIEW space, roll included (Blender's "Free" default) - the
        # camera's roll param carries the third degree of freedom.
        # "turntable": the puck's yaw (ry) spins about the world UP, and
        # its pitch (rx) tilts; the horizon never rolls, roll (rz) is ignored.
        navigation = "trackball"

        # What a rotation turns about. "camera": the eye stays where it is
        # and the VIEW turns - looking around, the scene sweeps across the
        # screen (the orbit center rides along the new view direction).
        # "target": the camera orbits the volume's orbit target like the
        # mouse does - the volume turns in place on screen.
        pivot = "camera"

        # Orbit sensitivity: radians per second at full deflection of a
        # rotation axis. Higher = faster orbit.
        # [tint=(0.181, 0.119, 0.294)]
        orbit_sensitivity = 1.50

        # Translation sensitivity. pivot "camera": WORLD units per second
        # at full deflection on all three axes (right / up / forward — a
        # rigid flight, the volume is ~2 units across; nothing scales with
        # the camera distance). pivot "target": camera distances (cam_zoom)
        # per second in the screen plane, the mouse pan's rule. Higher =
        # faster.
        # [tint=(0.181, 0.119, 0.294)]
        pan_sensitivity = 1.0

        # Zoom sensitivity, pivot "target" only: e-folds of cam_zoom per
        # second at full push / pull (tz). With pivot "camera" push / pull
        # is flight along the view at pan_sensitivity. Higher = faster.
        # [tint=(0.181, 0.119, 0.294)]
        zoom_sensitivity = 1.0

        # Per-axis sensitivity, one float per degree of freedom, applied to
        # the normalized reading in space_mouse.normalize (so every view
        # sees it, on top of the orbit / pan / zoom sensitivities above).
        # 1.0 = as the device reports; 0 disables that axis. Translation:
        # tx right, ty up, tz push / pull. Rotation: rx pitch, ry yaw,
        # rz roll.
        # [tint=(0.181, 0.119, 0.294)]
        tx_sensitivity = 1.0
        # [tint=(0.181, 0.119, 0.294)]
        ty_sensitivity = 1.0
        # [tint=(0.181, 0.119, 0.294)]
        tz_sensitivity = 1.0
        # [tint=(0.181, 0.119, 0.294)]
        rx_sensitivity = 1.0
        # [tint=(0.181, 0.119, 0.294)]
        ry_sensitivity = 2.239
        # [tint=(0.181, 0.119, 0.294)]
        rz_sensitivity = 0.875



        # ── device (events/space_mouse.py) ──

        # Master switch: off = the reader parks (socket closed) and no view
        # receives space_mouse events. Read live.
        enabled = True

        # spacenavd's listen socket (protocol 0 stream). Debian/Ubuntu's
        # package installs here; /var/run/spnav.sock is the same path.
        socket_path = "/run/spnav.sock"

        # The units spacenavd reports at full push / twist. 3Dconnexion
        # devices saturate at ±350 through spacenavd's default sensitivity;
        # raise your /etc/spnavrc sensitivity and this stays the ceiling
        # (readings clamp to ±1.0).
        full_deflection = 350

        # Dead zone as a percentage of full deflection: readings below it are
        # zero (a resting cap never drifts the camera), the live range is
        # re-scaled so motion starts smoothly at the edge. spacenavd has its
        # own dead zone (spnavrc), this one stacks on top.
        dead_zone = 0.03

        # Axis convention. The reader assumes spacenavd's graphics-style
        # frame: tx right, ty UP, tz toward the viewer (pull = +), rx pitch
        # about right, ry yaw about up, rz roll about the view axis. If the
        # daemon is configured for the device's original Z-up frame, flip
        # this so y / z (and ry / rz) swap into the frame above.
        swap_yz = False

        # Flip the sign of individual axes: any of "tx", "ty", "tz", "rx",
        # "ry", "rz". The defaults match Blender (space_mouse.BLENDER_SIGNS,
        # measured); this is for a view that wants it otherwise. Applied
        # after swap_yz.
        invert_axes = ()

        # A deflection older than this (no motion frame since) reads as
        # zero - spacenavd dying mid-push or a lost release frame must never
        # keep the camera moving. Devices report at 60–100 Hz while held.
        stale_s = 0.25

        # Cap on the frame interval the pump integrates over: a stalled
        # frame (a load, a hotswap) hands the view at most this much motion
        # instead of a jump.
        max_frame_dt = 0.10

        # Seconds between connection attempts while spacenavd is away.
        retry_s = 3.0


    # [tint=(0.478, 0.265, 0.265)]
    class InvalidateTracker:
        enable = False
        # [tint=(0.85, 0.45, 0.05), show_tint=True]
        invalidate_stack_trace = False
        # [tint=(0.028, 0.561, 0.115), show_tint=True]
        invalidate_request_render = False


    # [tint=(0.63, 0.44, 0.2)]
    class GC:
        # Deliberate collector scheduling (gc_manager.tick in Melty.end_frame):
        # gen2's auto-trigger is deferred and full collects run at
        # input-idle instead of landing mid-keystroke (the observed 3.3s
        # gen2 stall in the render thread). Off = stock collector.
        enable = True
        manage = True
        # Auto gen2 threshold while managed - effectively "manual threshold";
        # the idle collector below is what actually runs full passes.
        gen2_threshold = 1000000
        # Seconds of input quiet before the boot freeze / an idle collect.
        idle_seconds = 15.0
        # Minimum spacing between idle collects.
        idle_collect_s = 120.0
        # Minimum spacing for a collect that at the moment the window
        # LOSES focus (alt-tab / minimize): the one frame nobody is watching.
        # Focus-gain restarts the idle clock, so returning never collects.
        unfocus_collect_s = 200.0
        # The focus-loss collect fires only after the window has stayed
        # unfocused, with no mouse presence, this long: the polled focus
        # edge is also what the first frame BACK reads (pointer over the
        # window, focus not regained yet), and collecting there froze the
        # return. Raise it if a loss still lands in your face; it costs
        # nothing while away.
        unfocus_confirm_s = 1.0
        # The BOOT pass (full-graph walk, seconds) needs a real absence when
        # it goes by idle rather than by focus loss: this long input quiet
        # with the window focused. Ordinary auto-freeze collects use
        # idle_seconds.
        boot_idle_seconds = 120.0
        # Minimum spacing between post-run collects (collect_after_run -
        # the live lab's per-run VRAM retirement). Auto Execute runs the
        # previewed function per mouse-drag tick; collecting after every
        # one was a ~120ms stall per frame, and even every few seconds the
        # accumulating garbage made each pass a ~400ms GIL stall. Within this
        # window runs coalesce onto a trailing one-shot collect that fires
        # once the burst rests, so the LAST run's garbage (the VRAM that
        # matters) always retires - at most one full pass per window. VRAM
        # from all generations inside the window stays pinned until then;
        # lower this if iterating on models that fill the card. 0 = collect
        # after every run.
        post_run_min_s = 120.0
        # Minimum spacing between post-run torch.cuda.empty_cache() calls -
        # separate from the collect above: freeing cached blocks is cheap
        # and is what makes freed activations actually leave VRAM (nvidia-
        # smi) while a typing burst runs the lab every keystroke. 0 = every run.
        post_run_cache_release_s = 2.0
        # Never freeze/collect before the app has been up this long (caches
        # still filling - freezing mid-load would pin a half-built graph).
        boot_delay_s = 30.0
        # On a CUDA out-of-memory, print gc_manager.report_vram_holders()
        # BEFORE the responder sweeps: the largest CUDA storages and who
        # references them (store key / draw / attr / frame / module).
        # A few seconds of gc walk, OOM-time only.
        oom_holder_report = True
        # Every scheduled collect writes a report of WHAT it reclaimed
        # (class / module / dict-signature / function, with sample
        # reprs) - one file per collect under report_dir - and its "lag"
        # toast names the top types; clicking the toast opens the report in
        # the code editor. Off = bare gc.collect(), no toast.
        reports = True
        report_dir = "~/meltygui/gc_reports"
        # Oldest reports pruned past this many.
        report_keep = 50
    cam_zoom = 1.5585


    # Master switch for the always-on debug chrome painted over the app: the
    # red/white texture-init tile counter in the top-left (LSDStudio's render
    # loop) and the notification / "Live" value bands along the right edge
    # (notifications.draw_notifications, gated in Melty.draw). Off = a clean
    # screen for demos and screenshots; notify()/display() keep recording, so
    # flipping it back shows the history. The GPU readout is unaffected.
    # also live.
    developer_mode = False
    # Measured fps, potential from render time, frame time and available
    # presentation latency in the title bar of every OS window, parents and children
    # alike. Painted by the root loop (Surface.frame -> gui_titlebar.paint_fps),
    # outside every view. Read live; MELTY_SHOW_FPS=0 turns it off for one
    # app launch.
    show_fps = True

    # The notification overlay (notifications.draw_notifications, gated by
    # developer_mode above): categories stack vertically along the right
    # edge, each in its own fixed-height scrolling band. Read live.
    # [tint=(0.85, 0.64, 0.13)]
    class Notifications:
        # Vertical space one category's band gets (title included). Entries
        # beyond it scroll: wheel over the band, sticky at the newest end,
        # "N new" badge while scrolled back.
        # [tint=(0.85, 0.64, 0.13), show_tint=True]
        category_height = 300


    gl_check_error = False


    # Timeline logging of the symbol-index / code-host load path: every
    # meaningful unit of work (parse, graph compute, warmer pass, drag wait,
    # attach) writes a timestamped, thread-labeled line to
    # /tmp/lsd_symbol_perf.log (perf_trace.py). Near-zero cost when off.
    symbol_perf_log = False    # TEMP: enabled to capture the 1300ms frame shortly after boot


    # Filter Settings
    # [tint=(0.418, 0.656, 0.744)]
    brightness = 0.144
    # [tint=(0.458, 0.474, 0.5)]
    contrast = 1.213

    filters = False
    filter_brightness = False

    memory_profile = False

    # Shadow Settings - the compositor shadow pass (meltygui.py post_frame:
    # ShadowCast at reduced res over the R16 rank mask, then
    # ShadowComposite's joint bilateral upsample onto the frame). Read live
    # per frame.
    shadow_downscale = 3
    # Per-view cap for add_shadow/add_glow marks: a view (draw_state)
    # can emit at most this many marks of each kind per frame; extra
    # emissions are dropped and the budget recycles next frame. Backstop
    # against a view leaking unbounded marks into the retained stores
    # (every retained mark re-stamps every finalize).
    shadow_cap = 100
    shadow_edge_sharpness = 0.021
    # Light direction the shadows are cast AWAY from, as a screen-space
    # vector (x right, y down in UV space). Only the direction matters -
    # the shader normalizes it; travel distance comes from
    # shadow_height_scale.
    shadow_light_dir = (-0.196, 0.265)
    # How far a shadow travels per unit of caster/receiver depth gap
    # (in units): higher = deeper stacks cast longer shadows.
    shadow_height_scale = 3.716
    # Penumbra widening per unit of depth gap: bigger = softer, more
    # diffuse shadows from tall casters.
    shadow_blur_scale = 0.16
    # Contact-hardening: curve of penumbra growth along the shadow's
    # LENGTH - 0 at the caster's silhouette edge, 1 at the shadow tip
    # (the shader measures the edge distance by bisecting along
    # light_dir). shadow_blur_scale stays the blur magnitude at the far
    # end; this shapes the ramp: < 1 blooms the blur rapidly just past
    # the contact edge (long shadows that go soft fast), 1 = linear
    # growth, > 1 stays crisp for most of the run and softens only the
    # tip. 0 = legacy uniform blur along the whole shadow.
    shadow_blur_exponent = -0.312
    # Blur samples in ShadowCast's penumbra ring (x3 radii per sample).
    # More = finer/less grainy penumbra, linearly more fragment work at
    # the shadow edge.
    shadow_blur_samples = 6
    # Occlusion each caster hit contributes before the depth-gap decay -
    # the base darkness of a shadow right under its caster.
    shadow_hit_strength = 0.503
    # How fast that contribution decays per unit of caster/receiver depth
    # gap: higher = deep stacks fade their shadows out sooner (clamped at
    # 0 in-shader, never lightens).
    shadow_hit_falloff = 69.627
    # Max fraction of light a deep stack of casters can block inside
    # ShadowCast (the light-transmission model's ceiling).
    shadow_strength = 0.683
    # Composite-time darkening: how far shadowed pixels mix toward
    # shadow_color (scales the ShadowCast intensity at the final blend).
    shadow_opacity = 0.684
    # What shadows mix TOWARD - a slightly blue gray by default.
    shadow_color = (0.0, 0.02, 0.05)
    # Specular highlight on the LIT edge of raised backgrounds — the edge
    # facing the light source (top-left when the shadow falls down-right;
    # direction derives from shadow_light_dir so the two always agree).
    # Value = bevel radius in px: the width of the highlight rim and the
    # apparent roundness of the edge. 0 disables the pass.
    # [tint=(0.85, 0.75, 0.05), show_tint=True]
    specular_bevel = 1.243

    # Global surface roughness for the specular rim, (0, 1]: low = tight
    # bright crest line at the edge, high = broad dim sheen at the bevel.
    specular_roughness = 0.094
    # Peak brightness of the highlight (white light added at composite).
    specular_opacity = 0.286
    # Fade of the highlight ALONG the lit edges, in px: brightest at the
    # lit corner (top-left when the shadow falls down-right), dying out
    # over this distance scanning down the left edge / across the top
    # edge. Distances come from edge walks (smooth-min over silhouette edge
    # tests on an absolute sample grid), so the gradient is smooth - no
    # dashes or stair steps. 0 = uniform rim, no fade.
    specular_fade = 3280.821
    # Size-relative cap on the fade: per axis the fade length becomes
    # min(specular_fade, rel * edge_extent), the extent being the soft
    # forward+backward distances. Large windows keep the fixed
    # specular_fade look; small widgets fade out within their own edge
    # instead of holding a uniform bright rim. 0 = pure fixed fade.
    specular_fade_rel = 0

    # Depth falloff: specular intensity decays as exp(-depth * rate), so
    # surfaces near the floor catch the full highlight and high-stacked
    # windows progressively lose it. One layer slot is ~0.3 depth steps
    # at the 64x32 layer/depth config; 0 = depth-independent.
    specular_depth_falloff = 0.0
    # Slope tolerance for the bevel edge march, in depth units per px: a
    # sample only counts as a silhouette edge when it drops more than
    # eps + slope*distance below the start depth. Backgrounds interpolate
    # depth across their quad, so without this a tilted surface can read
    # as a phantom edge.
    specular_slope_tol = 0.003

    # Glow Settings - add_glow() marks rendered as light sources in the
    # shadow composite (blit_offscreen PASS 6 stamps the low-res light
    # buffer; ShadowComposite adds it and cuts shadow under it).
    glow = True
    # Resolution divisor for the glow light buffer. The falloff is smooth by
    # construction, so it survives aggressive downscaling; the composite's
    # bilinear fetch upsamples for free.
    glow_downscale = 1
    # Master strength of the glow light at composite time.
    glow_strength = 0.091
    # How strongly glow luminance cancels shadow beneath it (0 = shadows
    # ignore glows, >1 = a full lit glow erases the shadow under it).
    # Keep MODEST: shadows are cast relative from the casters (light_dir),
    # so a strong cut brightens a band-shaped region DISPLACED from the
    # glow - it reads as a second copy of the glow drawn over itself, and
    # it shifts between live-rendered and blit-served frames because the
    # depth detail under the band differs subtly between those paths.
    # (Confirmed by glow_debug_log: dups=0 = one stamping, one composite
    # - the "double" is this cut, not a second glow rendering.)
    glow_shadow_cut = -0.291

    # Downward AREA-LIGHT glow mode. Off = the omnidirectional
    # inverse-square skirt. On = each glow rect reads as a downward-facing
    # area l
    # ight: no light above or beside the source, a lit trapezoid below
    # it that widens by glow_area_spread px per px of drop, brightness held
    # flat for the first glow_area_hold fraction of the falloff radius and
    # then cut off with a sharp smoothstep - a much harder transition than
    # the inverse-square tail.
    glow_area_light = False
    # Fraction of the falloff radius over which the area light holds full
    # brightness before the gradient cutoff begins (0 = fade from the edge,
    # 0.9 = bright almost all the way down, then a hard stop).
    glow_area_hold = -1.119
    # Lateral widening of the lit trapezoid, in px per px of drop below
    # the rect (tan of the light cone's half-angle; 0 = straight down).
    glow_area_spread = 0.647
    # Falloff curve exponent past the hold point: brightness falls as
    # smoothstep^exponent, smooth at BOTH ends so there is no hard edge at
    # the far extent. 1 = plain smoothstep; higher = the light dies faster
    # near the source and trails out longer - a more prominent gradient.
    glow_area_falloff = 2.25
    # Fan-edge penumbra: the side edges of the light cone blur by this many
    # px per px of drop (symmetric about the trapezoid center) - razor-sharp
    # at the source and progressively softer with distance, like a real
    # area-light penumbra. 0 = hard fan edges all the way down.
    glow_area_edge_blur = 9.113
    # Tilt of the light, in degrees from straight down (clamped to +/-80).
    # Positive shears the fan toward screen-right as it drops; the whole
    # fan (center, edges, penumbra) shifts by tan(angle) px per px of drop.
    glow_area_angle = 0.00
    # Which edge of the emitting rect the light hangs from. True = the TOP
    # edge: the fan starts there and washes down THROUGH the rect and past
    # it (the rect interior gets the gradient too). False = the BOTTOM
    # edge: the rect interior stays fully lit and the fan starts under it.
    glow_area_top_edge = False
    # Emit from the token background's LEFT, RIGHT and BOTTOM edges
    # instead of a single downward fan (ignore glow_area_top_edge while
    # on). The hold/falloff profile runs on the distance from the rounded
    # rect itself, sheared sideways by glow_area_angle as it drops below
    # the top edge, and the skirt tapers to nothing approaching the top
    # rect so the top edge remains dark. glow_area_spread /
    # glow_area_edge_blur are fan-only and ignored here.
    glow_area_edges = False

    # Band offsets for the glow receiver mask, applied live in PASS 6 (no
    # re-render needed to tune). Lower bound is relative to the emitter's
    # ROOT WINDOW surface (negative reaches below the window, positive
    # trims up into it); upper bound is relative to the EMITTER's own
    # surface (how far above it a receiver may sit and still catch light).
    # Units: one shallow depth step (~one Melty.shadow_depth increment
    # near depth 0). Applied LINEARLY in rank space - shadow_depth_at's
    # depth curve is non-monotone, so offsets never go through it, which
    # makes large values (+/-1000) genuinely open the whole band, same as
    # glow_debug_no_mask.
    glow_mask_lower_offset = 0.054
    glow_mask_upper_offset = 0.151


    # --- Glow debug ---
    # Bypass the glow-mask receiver gate: light falls on EVERY pixel under
    # the quad. Glows appearing only with this on = the rank maths is broken
    # (emitter/floor vs the mask's receiver ranks), not the stamping.
    glow_debug_no_mask = False
    # Stamp hard full-intensity rects instead of the falloff: solid inside
    # the emitting quad, 30% across the skirt - shows position + radius
    # extent through the real pipeline.
    glow_debug_rects = False
    # Draw the entire low-res glow buffer over the whole frame (replaces the
    # image). Buffer has content but the normal view doesn't = composite
    # hookup broken; buffer empty = stamping broken.
    glow_debug_view = False
    # ~1/sec console print of pipeline counts (frame marks, retained
    # emitters, stamped quads, first mark's rank/floor band).
    glow_debug_log = False

    draw_legacy = False


# =========
def shadow_depth_at(depth, active_layer):
    scaling = 53.42
    cap = 5.975

    divisor = max(cap, depth - scaling)

    depth_and_layer = active_layer * Core.melty.max_depth + (depth * (scaling / (divisor)))
    depth_and_layer *= Core.melty.layer_inc
    return depth_and_layer


# The native colour packer packs on Toggles.HDR's curve from here on; a later edit reaches it with the next draw.
from meltygui.hdr_color import _curve_params
_curve_params()
