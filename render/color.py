"""What a phone's colours mean: one place that turns any upload's pixels into the reel's own sRGB / BT.709.

  * photos: every iPhone since 2016 shoots Display P3 and says so in an ICC profile (Samsung and Google can too; HEIC
    may carry the same fact as an nclx tag). Read as if they were sRGB they come out dull: a P3 red brick or a lawn
    loses about a fifth of its colour. load_photo() converts.
  * HDR video (iPhone HLG / Dolby Vision 8.4, Android PQ): the film's diffuse white is 203 nits (ITU-R BT.2408) and
    has to land near the reel's white. ffmpeg's tonemap=hable put it at 193 of 255: a washed white wall was mid grey
    in every reel filmed on an iPhone, and 4K60 took 20 s per second of clip. hdr_cube() bakes the whole conversion
    into a 3D LUT instead: everything up to KNEE is left exactly as an SDR camera would show it, highlights above
    roll off smoothly (sky, glints, wet concrete), and it costs one table lookup per pixel.
  * wide-gamut SDR video (P3 / BT.2020 primaries with an ordinary curve): the same table, gamut only.
"""
import functools, io, os, struct, tempfile
import numpy as np

try:                       # iPhone photos are HEIC by default; the upload form takes them, so the renderer must read them
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:        # pragma: no cover  (requirements.txt has it; without it a .heic upload fails with a clear error)
    pillow_heif = None

# linear RGB -> CIE XYZ (D65)
XYZ = {
    "bt709": np.array([[.4123908, .3575843, .1804808], [.2126390, .7151687, .0721923], [.0193308, .1191948, .9505322]]),
    "smpte432": np.array([[.4865709, .2656677, .1982173], [.2289746, .6917385, .0792869], [0, .0451134, 1.0439444]]),
    "bt2020": np.array([[.6369580, .1446169, .1688810], [.2627002, .6779981, .0593017], [0, .0280727, 1.0609851]]),
}
LUMA = XYZ["bt709"][1]
WHITE = 203.0              # nits of diffuse white in HLG / PQ (BT.2408)
KNEE = .6                  # linear light (code 203): below it an HDR clip looks exactly like an SDR one
HDR_TRC = {"smpte2084", "arib-std-b67"}
CUBE_N = 65


def srgb_encode(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - .055)


def shoulder(x):
    """Linear light (1 = diffuse white) -> 0..1: identity to KNEE, then a smooth roll-off (slope 1 at the knee)."""
    t = np.maximum(x - KNEE, 0) / (1 - KNEE)
    return np.where(x <= KNEE, x, KNEE + (1 - KNEE) * (1 - np.exp(-t)))


def _linear(v, trc):
    """Signal 0..1 -> linear display light, 1 = diffuse white."""
    if trc == "smpte2084":
        m1, m2, c1, c2, c3 = .1593017578125, 78.84375, .8359375, 18.8515625, 18.6875
        p = v ** (1 / m2)
        return (np.maximum(p - c1, 0) / (c2 - c3 * p)) ** (1 / m1) * 10000 / WHITE
    if trc == "arib-std-b67":
        a, b, c = .17883277, .28466892, .55991073
        s = np.where(v <= .5, v * v / 3, (np.exp((v - c) / a) + b) / 12)
        y = np.maximum(s @ XYZ["bt2020"][1], 1e-9)[..., None]
        return s * y ** .2 * 1000 / WHITE                          # the HLG system gamma of a 1000-nit display
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def to_srgb(v, trc, primaries):
    """Signal 0..1 RGB (…, 3) of a clip with this curve and these primaries -> sRGB signal 0..1."""
    hdr = trc in HDR_TRC
    x = _linear(np.asarray(v, np.float64), trc) @ (np.linalg.inv(XYZ["bt709"]) @ XYZ[primaries]).T
    # colours outside 709: pull toward their own grey just far enough, instead of clipping one channel (hue shift)
    y = np.maximum(x @ LUMA, 0)[..., None]
    lo = x.min(-1, keepdims=True)
    x = np.where(lo < 0, y + (x - y) * (y / np.maximum(y - lo, 1e-9)), x)
    if hdr:
        # rolled off half per channel (bright colours drift to white, as film and phones do), half by the brightest
        # channel (keeps the hue of a sunlit brick wall)
        m = np.maximum(x.max(-1, keepdims=True), 1e-9)
        x = .5 * shoulder(x) + .5 * x * shoulder(m) / m
    return srgb_encode(x)


def needs_cube(trc, primaries):
    return trc in HDR_TRC or primaries in ("smpte432", "bt2020")


@functools.lru_cache(None)
def cube(trc, primaries):
    """Path of the 3D LUT (.cube) for this kind of clip; written once per machine."""
    if primaries not in XYZ:
        primaries = "bt2020" if trc in HDR_TRC else "bt709"
    g = np.linspace(0, 1, CUBE_N)
    b, gr, r = np.meshgrid(g, g, g, indexing="ij")                 # .cube order: red runs fastest
    out = to_srgb(np.stack([r, gr, b], -1), trc, primaries).reshape(-1, 3)
    d = os.path.join(tempfile.gettempdir(), f"crewreel-luts-{os.getuid()}")
    os.makedirs(d, mode=0o700, exist_ok=True)
    path = os.path.join(d, f"{trc if trc in HDR_TRC else 'sdr'}-{primaries}.cube")
    fd, tmp = tempfile.mkstemp(dir=d)                              # two renders may start at once
    with os.fdopen(fd, "w") as f:
        f.write(f"LUT_3D_SIZE {CUBE_N}\n")
        np.savetxt(f, out, fmt="%.6f")
    os.replace(tmp, path)
    return path


def video_vf(trc, primaries, matrix=""):
    """ffmpeg filters: this clip's own YUV -> sRGB-coded RGB planes."""
    m = {"bt2020nc": "bt2020", "bt2020c": "bt2020", "bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "bt470bg"}.get(matrix)
    m = m or ("bt2020" if trc in HDR_TRC or primaries == "bt2020" else "bt709")
    return [f"scale=in_color_matrix={m}:flags=bicubic+accurate_rnd", "format=gbrp10le", f"lut3d=file={cube(trc, primaries)}",
            "format=gbrp"]


def last(vf):
    """The same chain with the colour table moved to the end: crop, drop to 30 fps and scale first, so a 4K60 clip looks
    up the pixels it keeps (a 360 px scan, a 1080 px frame), not half a billion a second."""
    i = next((k for k, f in enumerate(vf) if f.startswith("lut3d=")), None)
    return vf if i is None else vf[:i - 2] + vf[i + 2:] + vf[i - 2:i + 2]


# ---------------------------------------------------------------- photos

def p3_profile():
    """A Display P3 ICC profile (for HEIC photos that state P3 as an nclx tag instead of carrying a profile)."""
    s15 = lambda *v: b"".join(struct.pack(">i", int(round(x * 65536))) for x in v)
    xyz = lambda *v: b"XYZ \0\0\0\0" + s15(*v)
    text = lambda t: b"mluc\0\0\0\0" + struct.pack(">II", 1, 12) + b"enUS" + struct.pack(">II", len(t) * 2, 28) + t.encode("utf-16-be")
    curve = b"para\0\0\0\0" + struct.pack(">HH", 3, 0) + s15(2.4, 1 / 1.055, .055 / 1.055, 1 / 12.92, .04045)
    tags = [(b"desc", text("Display P3")), (b"cprt", text("CC0")), (b"wtpt", xyz(.96420, 1, .82491)),
            (b"rXYZ", xyz(.51512, .24120, -.00105)), (b"gXYZ", xyz(.29198, .69225, .04189)),
            (b"bXYZ", xyz(.15710, .06657, .78407)), (b"rTRC", curve), (b"gTRC", curve), (b"bTRC", curve)]
    table, body, at = b"", b"", 128 + 4 + 12 * len(tags)
    for k, d in tags:
        d += b"\0" * (-len(d) % 4)
        table += k + struct.pack(">II", at + len(body), len(d))
        body += d
    head = struct.pack(">I4sI4s4s4s12s4s4sIIIQI", at + len(body), b"\0\0\0\0", 0x04000000, b"mntr", b"RGB ", b"XYZ ",
                       struct.pack(">6H", 2026, 1, 1, 0, 0, 0), b"acsp", b"\0\0\0\0", 0, 0, 0, 0, 0) + s15(.96420, 1, .82491)
    return head.ljust(128, b"\0") + struct.pack(">I", len(tags)) + table + body


def load_photo(path):
    """An uploaded photo as upright sRGB pixels, (h, w, 3) uint8: EXIF rotation applied, its own colour space converted."""
    from PIL import Image, ImageCms, ImageOps
    im = Image.open(path)
    icc = im.info.get("icc_profile")
    nclx = im.info.get("nclx_profile") or {}
    im = ImageOps.exif_transpose(im)
    if not icc and nclx.get("color_primaries") == 12:
        icc = p3_profile()
    if im.mode in ("RGBA", "LA", "P", "PA"):
        im = im.convert("RGB")
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"), outputMode="RGB",
                                           renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                                           flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
        except (ImageCms.PyCMSError, OSError, ValueError):   # a broken or mismatched profile: the bare pixels are still a photo
            pass
    a = np.asarray(im.convert("RGB"))
    y0, y1, x0, x1 = screen_box(a)
    return a[y0:y1, x0:x1] if (y1 - y0, x1 - x0) != a.shape[:2] else a


def _band(g, tol=12, mark=.8, side=.04, least=.1):
    """Rows [y0, y1) of the picture in a screenshot-like stack of rows g (h, w), or None. Both outermost edges must be
    the same flat level, near-black (dark mode) or near-white (light mode); a row is UI when >= `mark` of it sits at
    that level (status-bar text and toolbar icons are thin strokes); the picture is the longest run of other rows, and
    needs a real bar on both sides (>= `side` of the height) and >= `least` of it."""
    h = len(g)
    if h < 40:
        return None
    k = max(2, h // 200)
    top, bot = np.median(g[:k]), np.median(g[-k:])
    if abs(top - bot) > 20 or not ((top < 40 and bot < 40) or (top > 215 and bot > 215)):
        return None
    for edge in (g[:k], g[-k:]):                           # the edges themselves flat, not a dark / blown photo's rim
        if np.mean(np.abs(edge - np.median(edge)) <= tol) < .97:
            return None
    lvl = (top + bot) / 2
    pic = np.mean(np.abs(g - lvl) <= tol, axis=1) < mark
    best, run0 = (0, 0), None
    for i, v in enumerate(list(pic) + [False]):
        if v and run0 is None:
            run0 = i
        elif not v and run0 is not None:
            best = max(best, (run0, i), key=lambda r: r[1] - r[0])
            run0 = None
    y0, y1 = best
    if y1 - y0 < least * h or y0 < side * h or h - y1 < side * h:
        return None
    return y0, y1


def screen_box(a, pw=360):
    """(y0, y1, x0, x1) of the photo inside a screenshot of it (the gallery on a phone: black or white bars with the
    status bar and toolbar on them), else the whole picture. Crews forward screenshots as often as photos; left in, the
    bars and the clock end up in the hook, the peek card and the end tile (run 65). Strict on purpose: both opposite
    sides need a flat bar of one level, so a blown-out sky or a dark lawn on one side is never cut."""
    h, w = a.shape[:2]
    s = pw / w
    sm = a if s >= 1 else _shrink(a, pw, max(2, round(h * s)))
    g = sm.astype(np.float32).mean(axis=2)
    sy, sx = h / g.shape[0], w / g.shape[1]
    y0, y1, x0, x1 = 0, g.shape[0], 0, g.shape[1]
    r = _band(g)
    if r:
        y0, y1 = r
        c = _band(g[y0:y1].T, side=.02)                    # a portrait photo fitted by height also has side bars
        if c:
            x0, x1 = c
    else:
        c = _band(g.T)                                     # a landscape screenshot of an upright photo
        if c:
            x0, x1 = c
    if (y0, y1, x0, x1) == (0, g.shape[0], 0, g.shape[1]):
        return 0, h, 0, w
    # the bar's soft edge (resize / JPEG) is one small-image row wide: shave it
    Y0, Y1 = (int(np.ceil((y0 + 1) * sy)) if y0 else 0), (int((y1 - 1) * sy) if y1 < g.shape[0] else h)
    X0, X1 = (int(np.ceil((x0 + 1) * sx)) if x0 else 0), (int((x1 - 1) * sx) if x1 < g.shape[1] else w)
    return Y0, Y1, X0, X1


def _shrink(a, w, h):
    import cv2
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
