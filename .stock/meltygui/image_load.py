"""Load an image (a file, or encoded bytes) as linear scRGB float32 (h, w, 3), 1.0 = SDR white (``sdr_white`` nits).

meltygui's copy of hdr-viewer's image_load.py (~/Desktop/hdr-viewer), the reference decoder; `load_bytes` is the
addition for the chat transcript's inline images (base64 payloads in a session).

That is meltygui's working space: sRGB primaries, linear light, no ceiling, negatives
allowed (BT.2020 colours outside sRGB come out negative and survive the fp16 path).

What a file says about its colour is honoured, whatever the format (`tagged`):
  * its primaries: a PNG's cICP chunk, an AVIF's nclx box, an ICC profile's
    cicp tag or its own primaries (Display P3, Rec. 2020, Adobe RGB, ...).
    Colours outside sRGB come out negative; nothing is clipped.
  * its transfer: PQ and HLG are HDR (PQ -> nits, divided by ``sdr_white`` —
    the reference the FILE was authored against (203 nits, BT.2408), not the
    desktop's SDR white), else the curve the file names (`CURVES`, or the
    profile's own).
  * 16-bit RGB PNGs are decoded here by hand (Pillow flattens them to 8 bits).
  * a file that says nothing, or says sRGB, is sRGB, 1.0 = SDR white: 8-bit
    opaque ones stay 8-bit for the GPU to linearise.
Levers: PRIMARIES_XY (H.273 primaries codes), CURVES (H.273 transfer codes), HLG_PEAK.
"""
import ctypes
import hashlib
import os
import pathlib
import struct
import subprocess
import sys
import zlib

import numpy as np

# chromaticities -> RGB->XYZ, and the BT.2020 -> sRGB matrix (both D65, no adaptation)
def _rgb_to_xyz(xy):
    xy = np.asarray(xy, dtype=float)
    xyz = np.stack([xy[:, 0] / xy[:, 1], np.ones(4), (1 - xy.sum(axis=1)) / xy[:, 1]], axis=0)
    m = xyz[:, :3]
    return m @ np.diag(np.linalg.solve(m, xyz[:, 3]))

BT2020_XY = [[.708, .292], [.170, .797], [.131, .046], [.3127, .3290]]
SRGB_XY = [[.64, .33], [.30, .60], [.15, .06], [.3127, .3290]]
P3_XY = [[.680, .320], [.265, .690], [.150, .060], [.3127, .3290]]
BT2020_TO_SRGB = np.linalg.solve(_rgb_to_xyz(SRGB_XY), _rgb_to_xyz(BT2020_XY))
# CICP (H.273) colour primaries code -> chromaticities, and the matrix to sRGB primaries.
# 11 (DCI white) is read as Display P3.
PRIMARIES_XY = {1: SRGB_XY, 5: [[.64, .33], [.29, .60], [.15, .06], [.3127, .3290]],
                6: [[.630, .340], [.310, .595], [.155, .070], [.3127, .3290]],
                7: [[.630, .340], [.310, .595], [.155, .070], [.3127, .3290]],
                9: BT2020_XY, 11: P3_XY, 12: P3_XY}
PRIMARIES_TO_SRGB = {code: np.eye(3) if code == 1 else np.linalg.solve(_rgb_to_xyz(SRGB_XY), _rgb_to_xyz(xy))
                     for code, xy in PRIMARIES_XY.items()}
CICP_PQ, CICP_HLG = 16, 18
HLG_PEAK = 1000.0       # nits an HLG file's brightest white is shown at (its system gamma is 1.2 there)
# The matrix from an ICC profile's D50 connection space to linear sRGB (Bradford, as profiles are made).
D50_TO_SRGB = np.linalg.inv([[.4360747, .3850649, .1430804], [.2225045, .7168786, .0606169], [.0139322, .0971045, .7141733]])


def srgb_curve(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def hlg_scene(v):
    """HLG code values in [0, 1] -> scene light in [0, 1] (the inverse OETF)."""
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    return np.where(v <= 0.5, v * v / 3.0, (np.exp((np.maximum(v, 0.5) - c) / a) + b) / 12.0)


# CICP (H.273) transfer code -> code values in [0, 1] to linear light, 1.0 = SDR white. PQ and HLG
# are not here: they are light in nits. The BT.709 family is read as sRGB, as browsers do.
CURVES = {8: lambda v: v, 4: lambda v: v ** 2.2, 5: lambda v: v ** 2.8}


def pq_decode(v):
    """PQ code values in [0, 1] -> nits."""
    p = np.maximum(v, 0) ** (1 / (2523 / 32))
    return (np.maximum(p - 3424 / 4096, 0) / (2413 / 128 - (2392 / 128) * p)) ** (1 / (2610 / 16384)) * 10000


_PQ16_LUT = None


def pq16_to_nits():
    """nits for every 16-bit PQ code, float32 (65536,). Indexing a 1080p frame
    through it is ~10 ms; evaluating pq_decode over the frame was ~100 ms."""
    global _PQ16_LUT
    if _PQ16_LUT is None:
        _PQ16_LUT = pq_decode(np.arange(65536, dtype=np.float64) / 65535.0).astype(np.float32)
    return _PQ16_LUT


def pq8_to_nits():
    return pq_decode(np.arange(256, dtype=np.float64) / 255.0).astype(np.float32)


def pq_to_linear(codes, primaries, sdr_white, alpha=None):
    """PQ code values (uint8 or uint16 (h, w, 3)) in CICP ``primaries`` ->
    linear scRGB float32, 1.0 = ``sdr_white`` nits; alpha (same dtype) composites
    over black, like the compositor would. Returns (linear, peak_nits)."""
    lut = pq16_to_nits() if codes.dtype == np.uint16 else pq8_to_nits()
    nits = lut[codes]
    if alpha is not None and alpha.min() != np.iinfo(alpha.dtype).max:
        nits *= alpha.astype(np.float32)[..., None] / np.float32(np.iinfo(alpha.dtype).max)
    m = (PRIMARIES_TO_SRGB.get(primaries, BT2020_TO_SRGB) / float(sdr_white)).astype(np.float32)
    return nits @ m.T, float(nits.max())   # fp32 throughout: ~2 ms for 1080p


def srgb_to_linear(v):
    v = np.asarray(v, dtype=np.float32)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def hlg_to_linear(codes, primaries, sdr_white, alpha=None):
    """pq_to_linear for HLG code values: shown as on a HLG_PEAK nit display (BT.2100 OOTF)."""
    top = np.float32(np.iinfo(codes.dtype).max)
    scene = hlg_scene(np.arange(int(top) + 1, dtype=np.float64) / float(top)).astype(np.float32)[codes]
    luma = _rgb_to_xyz(PRIMARIES_XY.get(primaries, BT2020_XY))[1].astype(np.float32)
    nits = np.float32(HLG_PEAK) * scene * np.maximum(scene @ luma, 1e-6)[..., None] ** np.float32(0.2)
    if alpha is not None and alpha.min() != np.iinfo(alpha.dtype).max:
        nits *= alpha.astype(np.float32)[..., None] / np.float32(np.iinfo(alpha.dtype).max)
    m = (PRIMARIES_TO_SRGB.get(primaries, BT2020_TO_SRGB) / float(sdr_white)).astype(np.float32)
    return nits @ m.T, float(nits.max())


# --- what a file says about its colour ---------------------------------------------

def _icc_tags(icc):
    count, = struct.unpack('>I', icc[128:132])
    return {icc[132 + 12 * i:136 + 12 * i]: struct.unpack('>II', icc[136 + 12 * i:144 + 12 * i]) for i in range(count)}


def _icc_curve(tag):
    """An ICC curve tag (`curv` or `para`) as code values in [0, 1] -> linear, or None."""
    fixed = lambda at: struct.unpack('>i', tag[at:at + 4])[0] / 65536.0
    if tag[:4] == b'curv':
        count, = struct.unpack('>I', tag[8:12])
        if count == 0:
            return lambda v: v
        if count == 1:
            gamma = struct.unpack('>H', tag[12:14])[0] / 256.0
            return lambda v: v ** gamma
        table = np.frombuffer(tag[12:12 + 2 * count], '>u2').astype(np.float64) / 65535.0
        return lambda v: np.interp(v, np.linspace(0.0, 1.0, count), table)
    if tag[:4] == b'para':
        kind, = struct.unpack('>H', tag[8:10])
        g, a, b, c, d, e, f = ([fixed(12 + 4 * i) for i in range((1, 3, 4, 5, 7)[kind])] + [0.0] * 7)[:7]
        if kind == 0:
            return lambda v: v ** g
        if kind in (1, 2):      # no linear part: 0 (or c) under -b/a
            d, e, f, c = -b / a, c if kind == 2 else 0.0, c if kind == 2 else 0.0, 0.0
        return lambda v: np.where(v >= d, np.maximum(a * v + b, 0.0) ** g + e, c * v + f)
    return None


def icc_colour(icc):
    """(matrix to linear sRGB, curve) of an RGB matrix profile: its own primaries and its own
    transfer (Display P3, Rec. 2020, Adobe RGB, ProPhoto). None for one that is sRGB, that is
    not such a profile (a lookup table, grey, CMYK) or that cannot be read."""
    if not icc or len(icc) < 132 or icc[16:20] != b'RGB ':
        return None
    try:
        tags = _icc_tags(icc)
        columns = [struct.unpack('>3i', icc[tags[name][0] + 8:tags[name][0] + 20]) for name in (b'rXYZ', b'gXYZ', b'bXYZ')]
        at, size = tags[b'rTRC']
        curve = _icc_curve(icc[at:at + size])
    except (KeyError, struct.error, IndexError, ValueError, ZeroDivisionError):
        return None
    if curve is None:
        return None
    matrix = D50_TO_SRGB @ (np.asarray(columns, dtype=float).T / 65536.0)
    steps = np.linspace(0.0, 1.0, 256)
    if np.abs(matrix - np.eye(3)).max() < 2e-3 and np.abs(curve(steps) - srgb_curve(steps)).max() < 5e-3:
        return None
    return matrix, curve


def _nclx(head):
    """(primaries, transfer) of an AVIF / HEIF `colr` box of type nclx in the file's first bytes, or None."""
    at = head.find(b'colrnclx')
    if at < 0 or len(head) < at + 12:
        return None
    return struct.unpack('>HH', head[at + 8:at + 12])


def tagged(head, icc):
    """What a file says its colour is: (kind, primaries code or None, matrix to linear sRGB, curve).
    `kind` is 'pq', 'hlg' or 'sdr'; the matrix and the curve are None where they are sRGB's.
    `head` is the file's first bytes (a PNG's cICP chunk and an AVIF's nclx box are there), `icc`
    its embedded profile. A cICP chunk goes before a profile, as PNG says."""
    cicp = None
    if head[:8] == b'\x89PNG\r\n\x1a\n':
        pos = 8
        while pos + 8 <= len(head):
            length, = struct.unpack('>I', head[pos:pos + 4])
            kind = head[pos + 4:pos + 8]
            if kind == b'cICP':
                cicp = head[pos + 8], head[pos + 9]
            if kind in (b'cICP', b'IDAT', b'IEND'):
                break
            pos += 12 + length
    if cicp is None and icc and len(icc) >= 132:
        try:
            at, size = _icc_tags(icc).get(b'cicp', (0, 0))
            if size >= 12:
                cicp = icc[at + 8], icc[at + 9]
        except struct.error:
            pass
    if cicp is None and icc_pq_cicp(icc) is not None:
        cicp = icc_pq_cicp(icc), CICP_PQ           # a profile that only names PQ
    if cicp is None and not icc:
        cicp = _nclx(head)
    if cicp is not None:
        primaries, transfer = cicp
        if transfer in (CICP_PQ, CICP_HLG):
            return ('pq' if transfer == CICP_PQ else 'hlg'), primaries, None, None
        matrix = PRIMARIES_TO_SRGB.get(primaries)
        if primaries == 1 or matrix is None:
            matrix = None
        return 'sdr', primaries, matrix, CURVES.get(transfer)
    found = icc_colour(icc)
    if found is not None:
        return 'sdr', None, found[0], found[1]
    return 'sdr', None, None, None


def plain(kind, primaries, matrix, curve):
    """Whether what `tagged` found is ordinary sRGB."""
    return kind == 'sdr' and matrix is None and curve is None


def to_linear(codes, kind, primaries, matrix, curve, sdr_white):
    """Code values (uint8 or uint16 (h, w, 3)) as `tagged` describes them -> (linear scRGB float32,
    peak nits). Straight: alpha is the caller's. Colours outside sRGB come out negative and stay."""
    if kind != 'sdr':
        return (pq_to_linear if kind == 'pq' else hlg_to_linear)(codes, primaries, sdr_white)
    top = np.iinfo(codes.dtype).max
    rgb = (curve or srgb_curve)(np.arange(top + 1, dtype=np.float64) / top).astype(np.float32)[codes]
    if matrix is not None:
        rgb = rgb @ np.asarray(matrix, dtype=np.float32).T
    return rgb, float(rgb.max()) * float(sdr_white)


# --- 16-bit PNG ----------------------------------------------------------------

_UNFILTER_SRC = pathlib.Path(__file__).with_name('png_unfilter.c')
_native = None  # C function, or False once we know it is unavailable


def _native_unfilter():
    """png_unfilter from png_unfilter.c, compiled once with cc into the cache dir
    (keyed by source hash). None if there is no compiler."""
    global _native
    if _native is not None:
        return _native or None
    _native = False
    if sys.platform == 'ios':
        # The embedded runtime cannot spawn a compiler. Use the portable
        # decoder rather than letting subprocess abort HDR icon loading.
        return None
    try:
        src = _UNFILTER_SRC.read_bytes()
        cache = pathlib.Path(os.environ.get('XDG_CACHE_HOME') or pathlib.Path.home() / '.cache') / 'meltygui'
        so = cache / f'png_unfilter-{hashlib.sha1(src).hexdigest()[:12]}.so'
        if not so.is_file():
            cache.mkdir(parents=True, exist_ok=True)
            tmp = so.with_suffix(f'.{os.getpid()}.tmp')
            subprocess.run(['cc', '-O2', '-shared', '-fPIC', '-o', str(tmp), str(_UNFILTER_SRC)],
                           check=True, capture_output=True)
            os.replace(tmp, so)
        fn = ctypes.CDLL(str(so)).png_unfilter
        fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        fn.restype = ctypes.c_int
        _native = fn
    except (OSError, subprocess.CalledProcessError):
        pass
    return _native or None


def _unfilter(raw, bpp):
    """raw: (h, 1 + stride) uint8 with the filter byte first -> (h, stride) unfiltered.
    Sub/Average/Paeth are serial in both axes, so this is a C loop when a compiler
    is around and a (very slow: seconds per Paeth-heavy 1080p frame) Python one
    otherwise."""
    h, stride = raw.shape[0], raw.shape[1] - 1
    fn = _native_unfilter()
    if fn is not None:
        raw = np.ascontiguousarray(raw)
        out = np.empty((h, stride), dtype=np.uint8)
        if fn(raw.ctypes.data, out.ctypes.data, h, stride, bpp) == 0:
            return out
        raise ValueError('bad PNG filter type')
    return _unfilter_py(raw[:, 1:], raw[:, 0], bpp)


def _unfilter_py(rows, filters, bpp):
    out = np.zeros_like(rows)
    prior = np.zeros(rows.shape[1], dtype=np.int32)
    for y in range(rows.shape[0]):
        kind = int(filters[y])
        cur = rows[y].astype(np.int32)
        if kind == 0:
            raw = cur
        elif kind == 2:
            raw = (cur + prior) & 255
        elif kind == 1:
            raw = (np.cumsum(cur.reshape(-1, bpp), axis=0) & 255).reshape(-1)
        else:
            raw = np.zeros_like(cur)
            for i in range(cur.shape[0]):
                a = raw[i - bpp] if i >= bpp else 0
                b = prior[i]
                if kind == 3:
                    pred = (a + b) >> 1
                else:
                    c = prior[i - bpp] if i >= bpp else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                raw[i] = (cur[i] + pred) & 255
        out[y] = raw
        prior = raw
    return out


def read_png16(path, data=None):
    """-> (rgb (h, w, 3) uint16, alpha uint16 or None, cicp bytes or None).
    Raises ValueError unless it is a 16-bit RGB/RGBA non-interlaced PNG.
    ``data``: the file's bytes when already in hand (no path needed)."""
    if data is None:
        data = pathlib.Path(path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG')
    pos, idat, cicp, header = 8, [], None, None
    while pos + 8 <= len(data):
        length, = struct.unpack('>I', data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        if kind == b'IHDR':
            header = struct.unpack('>IIBBBBB', body[:13])
        elif kind == b'cICP':
            cicp = bytes(body[:4])
        elif kind == b'IDAT':
            idat.append(body)
        elif kind == b'IEND':
            break
        pos += 12 + length
    if header is None:
        raise ValueError('PNG without IHDR')
    w, h, depth, ctype, _, _, interlace = header
    if depth != 16 or ctype not in (2, 6) or interlace:
        raise ValueError('not a 16-bit RGB/RGBA PNG')
    channels = 3 if ctype == 2 else 4
    bpp = channels * 2
    raw = np.frombuffer(zlib.decompress(b''.join(idat)), np.uint8).reshape(h, 1 + w * bpp)
    rows = _unfilter(raw, bpp) if raw[:, 0].any() else raw[:, 1:]
    samples = rows.reshape(-1).view('>u2').reshape(h, w, channels).astype(np.uint16)
    return samples[..., :3], (samples[..., 3] if channels == 4 else None), cicp


def pq_encode(nits):
    """nits -> PQ code values in [0, 1]. The inverse of pq_decode."""
    y = np.clip(np.asarray(nits, dtype=np.float64) / 10000, 0, 1) ** (2610 / 16384)
    return ((3424 / 4096 + (2413 / 128) * y) / (1 + (2392 / 128) * y)) ** (2523 / 32)


def write_png16(path, linear, sdr_white):
    """Linear scRGB (h, w, 4) float, straight alpha, 1.0 = SDR white, as a 16-bit Rec. 2020 PQ PNG
    with a cICP chunk: 1.0 is written at ``sdr_white`` nits, the reference a reader is to divide by
    (203, BT.2408). Nothing is lost but what Rec. 2020 itself cannot hold."""
    linear = np.asarray(linear, dtype=np.float32)
    nits = np.maximum(linear[..., :3] @ np.linalg.inv(BT2020_TO_SRGB).astype(np.float32).T, 0) * float(sdr_white)
    codes = np.empty(linear.shape, dtype='>u2')
    codes[..., :3] = np.rint(pq_encode(nits) * 65535)
    codes[..., 3] = np.rint(np.clip(linear[..., 3], 0, 1) * 65535)
    h, w = codes.shape[:2]
    rows = np.zeros((h, 1 + w * 8), dtype=np.uint8)     # filter 0 before every row
    rows[:, 1:] = codes.view(np.uint8).reshape(h, w * 8)
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    pathlib.Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16, 6, 0, 0, 0))
                                   + chunk(b'cICP', bytes((9, CICP_PQ, 0, 1)))
                                   + chunk(b'IDAT', zlib.compress(rows.tobytes(), 1)) + chunk(b'IEND', b''))


def png_pq_cicp(path, data=None):
    """(bit depth, primaries) if ``path`` (or ``data``, the file's bytes) is a
    PNG whose cICP chunk says PQ transfer (screenshot-hdr: 16-bit; Blender:
    8-bit), else None."""
    if data is not None:
        head = bytes(data[:4096])
    else:
        try:
            with open(path, 'rb') as f:
                head = f.read(4096)
        except OSError:
            return None
    if head[:8] != b'\x89PNG\r\n\x1a\n' or len(head) < 25:
        return None
    pos = 8
    while pos + 8 <= len(head):
        length, = struct.unpack('>I', head[pos:pos + 4])
        kind = head[pos + 4:pos + 8]
        if kind == b'cICP':
            primaries, transfer = head[pos + 8], head[pos + 9]
            return (head[24], primaries) if transfer == CICP_PQ else None
        if kind in (b'IDAT', b'IEND'):
            return None
        pos += 12 + length
    return None


def icc_pq_cicp(icc):
    """The primaries code if an ICC profile declares a PQ transfer: its ICC.2
    ``cicp`` tag (Google's "Rec2020 Gamut with PQ Transfer" profile carries
    one), or failing that a description naming PQ. None for an SDR profile."""
    if not icc or len(icc) < 132:
        return None
    try:
        count, = struct.unpack('>I', icc[128:132])
        for i in range(count):
            sig, off, ln = struct.unpack('>4sII', icc[132 + 12 * i:144 + 12 * i])
            if sig == b'cicp' and ln >= 12:
                primaries, transfer = icc[off + 8], icc[off + 9]
                return primaries if transfer == CICP_PQ else None
            if sig == b'desc':
                desc = icc[off:off + ln].replace(b'\x00', b'').lower()
                if b'pq' in desc or b'2100' in desc:
                    return 9
    except (struct.error, IndexError):
        pass
    return None


# --- public -------------------------------------------------------------------------------

class Loaded:
    """rgb: float32 (h, w, 3) linear scRGB, 1.0 = SDR white — or, for an opaque
    8-bit sRGB source, srgb8: uint8 (h, w, 3) as decoded, to be linearised by the
    GPU (rgb is then None). hdr: True for PQ and HLG sources; peak_nits: brightest
    channel in nits (for the title)."""
    def __init__(self, rgb, hdr, peak_nits, srgb8=None):
        self.rgb, self.hdr, self.peak_nits, self.srgb8 = rgb, hdr, peak_nits, srgb8

    @property
    def size(self):
        a = self.rgb if self.rgb is not None else self.srgb8
        return a.shape[1], a.shape[0]


def load(path, sdr_white, mark=lambda label: None):
    """Decode ``path`` to linear scRGB. ``mark(label)`` is called after each stage for timing."""
    return _decode(path, None, sdr_white, mark)


def load_bytes(data, sdr_white, mark=lambda label: None):
    """Decode an encoded image held in memory (a PNG / JPEG / WebP payload)
    exactly as `load` decodes a file: PQ PNGs and PQ ICC profiles come out HDR."""
    return _decode(None, bytes(data), sdr_white, mark)


def _decode(path, data, sdr_white, mark):
    if data is not None:
        head = bytes(data[:65536])
    else:
        with open(path, 'rb') as f:
            head = f.read(65536)
    from PIL import Image, ImageOps
    mark('PIL imported')
    import io
    with Image.open(path if data is None else io.BytesIO(data)) as im:
        tag = tagged(head, im.info.get('icc_profile'))
        codes = alpha = None
        if head[:8] == b'\x89PNG\r\n\x1a\n' and len(head) > 24 and head[24] == 16:
            try:    # 16 bits a channel: by hand, Pillow would keep 8 of them
                codes, alpha, _ = read_png16(path, data)
                mark('png16 decoded')
            except ValueError:
                pass    # grey, palette or interlaced: Pillow's 8 bits
        if codes is None:
            im = ImageOps.exif_transpose(im)
            if plain(*tag) and im.mode not in ('RGBA', 'LA', 'P', 'PA') and not os.environ.get('MELTY_NO_SRGB8'):
                srgb8 = np.ascontiguousarray(im.convert('RGB'))
                mark('PIL decoded (sRGB8)')
                peak = srgb_to_linear(np.float32(int(srgb8.max()) / 255.0))
                return Loaded(None, False, float(peak) * float(sdr_white), srgb8=srgb8)
            arr = np.asarray(im.convert('RGBA'))
            codes, alpha = arr[..., :3], arr[..., 3]
            mark('PIL decoded')
    rgb, peak = to_linear(codes, *tag, sdr_white)
    top = np.iinfo(codes.dtype).max
    if alpha is not None and alpha.min() != top:    # over black, like the compositor would
        rgb = rgb * (alpha.astype(np.float32)[..., None] / np.float32(top))
    mark('decoded -> linear scRGB')
    return Loaded(np.ascontiguousarray(rgb, dtype=np.float32), tag[0] != 'sdr', peak)
