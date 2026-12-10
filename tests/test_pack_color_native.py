"""hdr_color.pack_color and style_color are the binding's native packer (meltygui-imgui pack_color.h):
the bytes must be those of the Python packer it replaced, kept below as `reference` (2026-12-10).

Run: .venv/bin/python -m pytest tests/test_pack_color_native.py -q
"""
import math
import random

import pytest

import meltygui_imgui
import meltygui.hdr_color as HC
from meltygui.core.runtime.toggles import Toggles

NAN, INF = float('nan'), float('inf')


def code(v, rng, octaves):
    if v <= 0.0:
        return 0
    c = int(1.0 + 254.0 * (1.0 + math.log2(v / rng) / octaves) + 0.5)
    return 0 if c < 1 else (255 if c > 255 else c)


def reference(r, g, b, a=1.0):
    if a != a:
        a = 0.0
    alpha7 = int(a * 127.0 + 0.5)
    alpha7 = 0 if alpha7 < 0 else (127 if alpha7 > 127 else alpha7)
    if 0.0 <= r <= 1.0 and 0.0 <= g <= 1.0 and 0.0 <= b <= 1.0:
        return (HC.SDR_BIT | (alpha7 << 24) | (int(b * 255.0 + 0.5) << 16) | (int(g * 255.0 + 0.5) << 8)
                | int(r * 255.0 + 0.5))
    if r >= -0.02 and g >= -0.02 and b >= -0.02 and r <= 1.0 and g <= 1.0 and b <= 1.0:
        return reference(max(0.0, r), max(0.0, g), max(0.0, b), a)
    rng, octaves = float(Toggles.HDR.vertex_range), float(Toggles.HDR.vertex_octaves)
    lin = HC.linear_srgb_to_bt2020((HC.srgb_to_linear(r), HC.srgb_to_linear(g), HC.srgb_to_linear(b)))
    codes = [code(min(rng, max(0.0, c)), rng, octaves) for c in lin]
    return (alpha7 << 24) | (codes[2] << 16) | (codes[1] << 8) | codes[0]


def reference_style(r, g, b, a=1.0):
    packed = reference(r, g, b, a)
    return ((packed & 0xFF) / 255.0, ((packed >> 8) & 0xFF) / 255.0,
            ((packed >> 16) & 0xFF) / 255.0, ((packed >> 24) & 0xFF) / 255.0)


def colours(seed=11):
    rand = random.Random(seed)
    u = rand.uniform
    alphas = [1.0, 0.0, 0.5, NAN, -1.0, 2.0, 1e30, -1e30, -0.0, 0.5 / 127, 126.5 / 127, 0.49999 / 127, -0.003, 1.0000001]
    edges = [0.0, -0.0, 1.0, 0.5, -0.02, -0.020000001, -0.019999, 1.0000001, 0.9999999, 0.04045, 0.040451, -0.04045,
             1e-300, -1e-300, 2.0, 64.0, 1e6, -3.0, NAN, INF, -INF, 0.5 / 255, 254.5 / 255]
    out = [(r, g, b, 1.0) for r in edges for g in edges for b in edges]
    out += [(0.3, 0.6, 0.9, a) for a in alphas] + [(3.0, -0.2, 0.9, a) for a in alphas]
    out += [HC.white(4.0) + (1.0,), HC.p3(1.0, 0.0, 0.0) + (0.5,), (0.0, -0.005, -0.009, 1.0)]
    for _ in range(1500):
        out.append((u(0, 1), u(0, 1), u(0, 1), u(-0.2, 1.2)))                 # inside sRGB
        out.append((u(0, 12), u(0, 12), u(0, 12), u(0, 1)))                   # brighter than white
        out.append((u(-2, 2), u(-2, 2), u(-2, 2), u(0, 1)))                   # outside the gamut
        out.append((u(-0.03, 0.01), u(-0.03, 1.01), u(-0.03, 0.5), u(0, 1)))  # around the snap to sRGB
        out.append((2.0 ** u(-14, 7), 2.0 ** u(-14, 7), -2.0 ** u(-14, 2), 1.0))  # the whole log curve
    return out


@pytest.fixture
def toggles():
    saved = Toggles.HDR.vertex_range, Toggles.HDR.vertex_octaves
    yield Toggles.HDR
    Toggles.HDR.vertex_range, Toggles.HDR.vertex_octaves = saved
    HC._curve_params()


def test_the_packer_is_the_native_one():
    assert HC.pack_color is meltygui_imgui.pack_color and HC.style_color is meltygui_imgui.style_color
    assert not hasattr(HC, '_HDR_PACK_CACHE')


def test_every_colour_packs_to_the_bytes_of_the_python_packer(toggles):
    HC._curve_params()
    wrong = [c for c in colours() if HC.pack_color(*c) != reference(*c)]
    assert not wrong, (len(wrong), wrong[:5])
    assert HC.pack_color(0.2, 0.4, 0.6) == reference(0.2, 0.4, 0.6)             # alpha is optional


def test_every_style_colour_is_the_floats_of_the_python_packer(toggles):
    HC._curve_params()
    wrong = [c for c in colours() if HC.style_color(*c) != reference_style(*c)]
    assert not wrong, (len(wrong), wrong[:5])
    assert HC.style_color(0.2, 0.4, 0.6) == reference_style(0.2, 0.4, 0.6)


def test_an_edit_of_the_curve_toggles_reaches_the_packer(toggles):
    sample = colours(5)[-2000:]
    HC._curve_params()
    before = [HC.pack_color(*c) for c in sample]
    for rng, octaves in ((16.0, 8.0), (64.0, 16.0), (4.0, 12.0)):
        toggles.vertex_range, toggles.vertex_octaves = rng, octaves
        assert HC._curve_params() == (rng, octaves)         # what every draw calls (set_decode_uniforms)
        now = [HC.pack_color(*c) for c in sample]
        assert now == [reference(*c) for c in sample] and now != before


def test_the_native_gamut_is_the_matrix_of_this_module(toggles):
    lin = HC.linear_srgb_to_bt2020(tuple(HC.srgb_to_linear(c) for c in (3.0, 0.2, 0.1)))
    rng, octaves = HC._curve_params()
    packed = HC.pack_color(3.0, 0.2, 0.1)
    assert [packed >> shift & 0xFF for shift in (0, 8, 16)] == [code(min(rng, c), rng, octaves) for c in lin]
