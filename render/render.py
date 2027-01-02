"""Crewreel render: template + job footage -> finished reel (mp4, 1080x1920, 30 fps).

  python render/render.py <template_dir> <footage_dir> <out.mp4> [--params p.json] [--seconds N]

Pipeline
  1. overlay.js   seeks the HTML template frame by frame -> transparent PNGs + plan.json
                  (plan = which footage layers go underneath each frame)
  0. ingest.py    normalises every upload (HDR tonemap, rotation, EXIF, letterbox, landscape
                  -> action-following 9:16 crop) into 1080x1920 30 fps mezzanine clips
  1b. stabilize.py locks before/after to their first frame (tripod look)
  2. align.py     lines up the after clip with the before clip (fallback: crossfade)
  3. composite    footage layers per plan + overlay -> x264
  4. audio.py     music bed, whooshes on cuts, optional ElevenLabs VO -> loudnorm -> mux
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
import align
import audio
import focus
import boards
import panes
import people   # run 47: hooks / result lines keep off the crew (busy profiles get half their weight on people)
import ingest
import labels
import collage  # run 65: a lone before / after collage is split into its two photos
import color
import match
import moment
import stabilize
import still as photo

W, H = 1080, 1920
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def probe_frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                          "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return int(out or 0)


class Clip:
    """Sequential reader with hold-last-frame. Scales to cover 1080x1920, optional warp + zoom."""

    def __init__(self, path, fps, warp=None, zoom=1.0, speed=1.0, stab=None, k=1.0, pre=None, lut=None, card=None,
                 size=None):
        self.path, self.fps, self.warp, self.zoom, self.speed = path, fps, warp, zoom, speed
        # card: a framed photo whose crop drifts inside the card over `dur` s (ingest.card_drift); the baked
        # mezzanine PNG stays the still for posters / first frames. full: the photo fills the screen instead and the
        # 9:16 window pans over it (ingest.photo_pan)
        self.card = None
        if card:
            src = cv2.cvtColor(cv2.imread(card["src"]), cv2.COLOR_BGR2RGB)
            self.card = dict(card, img=src, fr=(ingest.Window if card.get("full") else ingest.Framer)(src.shape[1], src.shape[0]))
        self.lut = lut                       # (256, 3) colour-match LUT (match.py), before/after only
        self.stab = stab or None              # per-frame lock to frame 0 (stabilize.track)
        # k > 1: a detail reader. Decodes the ORIGINAL upload (pre = ingest's tonemap/bar-crop chain) at
        # k x the canvas, with every 1080-space warp scaled to match, so close-ups keep the phone's real
        # resolution instead of upscaling the 1080 mezzanine.
        self.k, self.pre = k, pre or []
        self.w, self.h = int(round(W * k / 2)) * 2, int(round(H * k / 2)) * 2
        if size:                              # a native-aspect reader (stacked before/after cards): no 9:16 crop
            self.w, self.h = int(size[0]), int(size[1])
        self.is_image = path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        self.n = 1 if self.is_image else max(1, probe_frames(path))
        self.proc, self.idx, self.cur, self.prev, self.cache = None, -1, None, None, {}

    def _open(self):
        if self.proc:
            self.proc.kill()
        vf = ",".join(color.last(self.pre + [f"scale={self.w}:{self.h}:force_original_aspect_ratio=increase:flags=bicubic",
                                             f"crop={self.w}:{self.h}", f"fps={self.fps}"]) + ["format=rgb24"])
        self.proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", self.path, "-vf", vf,
                                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)   # we kill readers early: no 'Broken pipe' spam
        self.idx, self.cur, self.prev = -1, None, None

    def _post(self, f, i=0):
        if self.lut is not None:
            f = match.apply(f, self.lut)
        warp = self.warp
        if self.stab:
            S = self.stab[min(i, len(self.stab) - 1)]
            warp = stabilize.compose(warp, S) if warp is not None else S
        if warp is not None:
            if self.k != 1.0:                 # same motion in k x pixel space: translation scales, rotation doesn't
                warp = align.scale_px(warp, self.w / W)
            f = align.warp(f, warp, (self.w, self.h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        if self.zoom > 1.0001:
            cw, ch = int(self.w / self.zoom), int(self.h / self.zoom)
            x0, y0 = (self.w - cw) // 2, (self.h - ch) // 2
            f = cv2.resize(f[y0:y0 + ch, x0:x0 + cw], (self.w, self.h), interpolation=cv2.INTER_CUBIC)
        return f

    def _seek(self, i):
        """Advance the sequential reader to source frame i (held at the last frame)."""
        i = min(i, self.n - 1)
        if self.proc is None or i < self.idx - 1:
            self._open()
        while self.idx < i:
            b = self.proc.stdout.read(self.w * self.h * 3)
            if len(b) < self.w * self.h * 3:          # clip shorter than probed: hold last
                self.n = max(1, self.idx + 1)
                break
            self.idx += 1
            self.prev, self.cur = self.cur, np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        if i == self.idx - 1 and self.prev is not None:
            return self.prev
        return self.cur

    def frame(self, t):
        """Frame at template time t. speed < 1 = slow motion with frame blending, used when the
        crew's clip is shorter than the template slot (a slowed clip beats a frozen one)."""
        if self.card:
            key = ("card", int(round(t * self.fps)))
            if key not in self.cache:
                c = self.card
                crop = ingest.drift_at(*c["drift"], key[1] / self.fps / max(c["dur"], .5))
                self.cache = {key: self._post(c["fr"](c["img"], crop))}
            return self.cache[key]
        if self.is_image:
            i, w = 0, 0.0
        else:
            x = max(0.0, t * self.speed * self.fps)
            i, w = int(x), x - int(x)
            if self.speed > .999:
                i, w = int(round(t * self.fps)), 0.0
        key = (i, round(w, 2))
        if key in self.cache:
            return self.cache[key]
        if w > .05 and i + 1 < self.n:
            a = self._seek(i)
            a = a.astype(np.float32) if a is not None else None
            b = self._seek(i + 1).astype(np.float32)
            f = (a * (1 - w) + b * w).astype(np.uint8) if a is not None else b.astype(np.uint8)
        else:
            f = self._seek(i)
        f = self._post(f, i)
        self.cache = {key: f}               # tiny cache: same frame reused by several layers
        return f


def detail_scale(r):
    """How much sharper than the 1080 canvas a close-up can be drawn from this upload (1 = no gain).
    Portrait video (landscape clips are pan-cropped per frame) or a photo (ingest saved a k x crop);
    capped at 2x (4K) for memory."""
    if not os.environ.get("CREWREEL_NO_DETAIL") and r and r.get("kind") == "image" and r.get("detail"):
        return float(r["detail_k"])
    if os.environ.get("CREWREEL_NO_DETAIL") or not r or r.get("kind") != "video" or r.get("pan") or "vf_pre" not in r:
        return 1.0
    k = min(2.0, float(px(r)))          # run 72: a 4K clip blown up from 720p has nothing sharper to re-decode
    return k if k >= 1.25 else 1.0


def wide_first_frame(r):
    """First frame of a clip's native-aspect copy (RGB): the saved photo, or the video re-decoded uncropped."""
    if r.get("wide") and not r["wide"].endswith(".mp4"):
        return cv2.cvtColor(cv2.imread(r["wide"]), cv2.COLOR_BGR2RGB)
    c = Clip(r.get("wide") or r["src"], 30, pre=None if r.get("wide") else r.get("wide_pre"), size=r["wide_size"])
    try:
        return c.frame(0).copy()
    finally:
        if c.proc:
            c.proc.kill()


STACK_HOOK_PX = .45   # below this the hook opens on the before card as well (a 9:16 slice at > 2.2x)
STACK_PX = .8        # below this a landscape before/after is visibly upscaled at full bleed (1080p landscape: .56)


def window_tile(pf, x, shape, vw, aspect=None):
    """An end card tile framed inside a 9:16 window (pf: proofBefore / proofAfter: fx, fy, zoom of that window), as
    the same view of the wide picture (shape h, w) whose window was centred at x: (fx, {zoom, fy}) for P.endFx /
    P.endTile. The 9:16 tile showed (box h / w) * 9/16 of the window's (= the picture's) height at its zoom; a wide
    tile at zoom 1 shows the whole height. vw: the tile's width at zoom 1, as a fraction of the picture's width.
    aspect: the box's w / h (default an end card tile; the hook's peek passes PEEK_ASPECT, run 47)."""
    zw = max(1.0, pf.get("zoom", 1.12) * (aspect or END_TILE_ASPECT) / (9 / 16))
    win = 9 / 16 * shape[0] / shape[1]
    fx = float(np.clip(x + (pf["fx"] - .5) * win, vw / zw / 2, 1 - vw / zw / 2))
    return round(fx, 3), dict(zoom=round(zw, 3), fy=round(float(np.clip(pf["fy"], .5 / zw, 1 - .5 / zw)), 3))


def px(r):
    """Screen pixels of real detail per canvas pixel (run 71): src_px counts pixels, real_px only those holding detail
    (ingest.real_share: a blown-up / out-of-focus photo has many of the first and few of the second)."""
    r = r or {}
    return min(r.get("src_px", 1), r.get("real_px", r.get("src_px", 1)))   # no real_px measured: pixels are all we know


def stack_pair(report, aligned, weak=False):
    """Stacked before/after cards instead of full-bleed (templates: P.stacked): only when the visits don't line
    up (an aligned pair keeps its in-place wipe, the better reveal), both are landscape with a native-aspect copy
    (ingest wide / wide_pre), and at least one would be soft filling a 9:16 screen. On the real bank (roof 851x506,
    src_px .26) the full-bleed reveal was a 3.8x blow-up of a 9:16 slice; a 968 px card shows the whole photo at
    ~1.1x. CREWREEL_NO_STACK=1 turns it off.
    weak: the after's 9:16 slice has nothing to show (unaligned, no detail found: render's `weak`) -> stacked at any
    resolution. Full bleed then held a plain clean surface for the whole reveal (stuccohd, 12 MP: ~3 s of blank beige
    wall under the result line, the streaks it removed never on screen with it); two cards put the dirty and the clean
    wall on screen together, which is the proof."""
    if aligned or os.environ.get("CREWREEL_NO_STACK"):
        return False
    b, a = report.get("before") or {}, report.get("after") or {}
    if not all(r.get("wide_size") and (r.get("wide") or "wide_pre" in r) for r in (b, a)):
        return False
    return weak or min(px(b), px(a)) < STACK_PX


LOCK_SECONDS = 6.5     # no template reads a before / after past ~5.5 s of clip time
LOCK_ZOOM = 1.12       # locking a card's clip may crop this much; more means the crew panned on purpose


class Take:
    """One before / after upload as a whole picture at `size` px, for registration: its first frame and, for a handheld
    clip, the per-frame lock onto that frame (stabilize.track) plus the part of it that stays filled all along."""

    def __init__(self, r, size):
        self.r, self.size, self.video = r, (int(size[0]), int(size[1])), r.get("kind") == "video"
        self.S, self.mask = None, None
        if self.video:
            self.first = next(self.frames(.1)).copy()
            self.S = stabilize.track(r["src"], LOCK_SECONDS, pre=r["wide_pre"], size=self.size)
            k = 480 / self.size[0]
            sz = (480, int(round(self.size[1] * k)))
            m = np.ones(sz[::-1], np.uint8)
            self.mask = np.min([align.warp(m, align.scale_px(S, k), sz, flags=cv2.INTER_NEAREST) for S in self.S[::3] + self.S[-1:]], axis=0) > 0

    def frames(self, seconds=LOCK_SECONDS):
        return ingest.decode(self.r["src"], self.r["wide_pre"], *self.size, limit=seconds)

    def baked(self, M, size, seconds=LOCK_SECONDS, step=1):
        """The clip's frames (every `step`-th) locked and warped by M (its px -> size px)."""
        flags = dict(flags=cv2.INTER_AREA if np.sqrt(abs(np.linalg.det(M[:2, :2]))) < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        for i, f in enumerate(self.frames(seconds)):
            if i % step == 0:
                yield align.warp(f, stabilize.compose(M, self.S[min(i, len(self.S) - 1)]), size, **flags)


def holds(tb, ta, Mb, Ma, size, tiles=1.0):
    """Two handheld clips registered on their first frames: do they stay registered once each is locked to its own?
    A lock can't follow a crew member walking around the house, so check through the clip. Photos always hold. tiles = the first frames' own agreement: a plain surface starts low and only has to stay there."""
    k = 720 / size[0]
    sz = (720, int(round(size[1] * k)))
    K = np.diag([k, k, 1.0])

    def small(t, M):
        if not t.video:
            return None
        return list(t.baked(K @ M, sz, step=30))
    cb, ca = small(tb, Mb), small(ta, Ma)
    if cb is None and ca is None:
        return True
    one = lambda t, M: [align.warp(t.first, K @ M, sz, flags=cv2.INTER_AREA)]
    cb, ca = cb or one(tb, Mb), ca or one(ta, Ma)
    grey = lambda f: cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
    grid = (4, 3) if size[0] >= size[1] else (3, 5)
    # someone walking into either clip (the crew, the homeowner) would be cut in two by the wipe: align.arrived on
    # the colour frames, as for photos
    fits = []
    for i in range(max(len(cb), len(ca))):
        b, a = cb[min(i, len(cb) - 1)], ca[min(i, len(ca) - 1)]
        f, m = align.wide_fit(grey(b), grey(a), *grid)
        fits.append((f, m or align.arrived(b, a)))
    if os.environ.get("ALIGN_DEBUG"): print("holds", [(round(f, 2), m) for f, m in fits])
    return min(f for f, _ in fits) >= min(HOLD_TILES, .75 * tiles) and not any(m for _, m in fits)


HOLD_TILES = .4        # a little under align.REG_TILES: a hand's motion blur softens single frames


# The in-place card, when the footage has the pixels (1080p landscape clips; gallery photos >= ~1100 px tall): 968 x 820
# instead of 968 x 580-646, cut around the dirt. The reveal is the product and the small card left 70 % of the screen dark.
# min px: the cut's source width, so the card is never magnified past ~1.35x.
TALL_CARD = (968 / 820, 968 / 1.35)


def register_pair(report, burned):
    """Line up a soft landscape before/after (photos, clips or one of each) as whole pictures (align.register_wide). On
    success the native-aspect copies ('before@wide' / 'after@wide') become the registered, colour-matched crops, a clip
    locked to its first frame -> dict(tiles, cover, kind, size, focus, match, video); None when the two weren't taken from
    the same spot, or a clip doesn't hold still enough to stay lined up."""
    rb, ra = report["before"], report["after"]
    if os.environ.get("CREWREEL_NO_REGISTER"):
        return None
    tb, ta = (Take(r, r["wide_size"]) for r in (rb, ra))
    for t in (tb, ta):
        if not t.video:
            t.first = wide_first_frame(t.r)
    wb, wa = tb.first, ta.first

    def avoid(n, r, im):
        bl = burned.get(n) or {}
        if not bl.get("kept"):
            return []
        k, (x0, y0) = im.shape[1] / r["src_size"][0], r["crop"][:2]
        return [((x - x0) * k, (y - y0) * k, w * k, h * k) for x, y, w, h in (f["box"] for f in bl["found"])]
    reg = align.register_wide(wb, wa, avoid("before", rb, wb), avoid("after", ra, wa), mask_before=tb.mask, mask_after=ta.mask,
                              tall=TALL_CARD)
    if not reg:
        return None
    fb, fa = reg["before"], reg["after"]
    size = [fb.shape[1], fb.shape[0]]
    if not holds(tb, ta, reg["warp_before"], reg["warp_after"], size, reg["tiles"]):
        print("registered: the first frames line up, but a clip drifts off (not locked): two cards")
        return None
    cm = match.estimate(fb, fa, registered=True) if not os.environ.get("CREWREEL_NO_MATCH") else dict(before_lut=None, after_lut=None, why="off")
    if not os.environ.get("CREWREEL_NO_MATCH"):
        cm["before_lut"], cm["after_lut"] = match.lift_pair(fb, fa, cm["before_lut"], cm["after_lut"])
    for r, t, f, M, lut in ((rb, tb, fb, reg["warp_before"], cm["before_lut"]), (ra, ta, fa, reg["warp_after"], cm["after_lut"])):
        if t.video:
            r["wide"] = wide_mp4(r)
            ingest.encode((match.apply(x, lut) for x in t.baked(M, tuple(size))), r["wide"], size=size)
        else:
            Image.fromarray(np.ascontiguousarray(match.apply(f, lut))).save(r["wide"])
        r["wide_size"] = size
    for n in ("before", "after"):                     # the shared rectangle was cut around any kept label
        if (burned.get(n) or {}).get("kept"):
            burned[n]["avoided"] = True
            report[n]["warnings"] = [w for w in report[n].get("warnings", []) if w["code"] != "burned_label"]
    return dict(tiles=reg["tiles"], cover=reg["cover"], kind=reg["kind"], size=size, video=tb.video or ta.video,
                focus=[dict(fx=reg["lane"], fy=.5, score=10)], mid=reg["mid"], match=cm["why"], first=(fb, fa))


def wide_mp4(r):
    """Where a clip's baked (locked / registered) native-aspect copy goes: next to its mezzanine."""
    return os.path.splitext(r["mezz"])[0] + ".wide.mp4"


def lock_wide(r):
    """A clip shown as a stacked card, locked to its first frame like the full-bleed before / after always were: two
    cards wobbling independently is the handheld tell. -> crop zoom used, or None (a photo, or a deliberate pan)."""
    if r.get("kind") != "video" or r.get("wide"):
        return None
    t = Take(r, r["wide_size"])
    w, h = t.size
    z = max(align.crop_zoom_for(S, w, h) for S in t.S[::3] + t.S[-1:])
    if z > LOCK_ZOOM:
        return None
    M = np.array([[z, 0, (1 - z) * w / 2], [0, z, (1 - z) * h / 2], [0, 0, 1.0]])
    r["wide"] = wide_mp4(r)
    ingest.encode(t.baked(M, t.size), r["wide"], size=t.size)
    return z


FULL_MIN_PX = .55      # a registered full-screen cut needs at least this many source px per screen px (1080p landscape)


def register_full(report, mezz):
    """Photos or landscape clips whose 9:16 cuts don't line up (the crew stood a step back, aimed a little aside, or the
    cut keeps too little shared frame: plan_alignment only crops about the centre) but whose whole pictures do: cut one
    9:16 window from the registered pair, where the clean-up shows most, and write it over the mezzanines (+ the sharper
    close-up copies of photos). The pair then counts as aligned: in-place reveal, full screen. -> the registration or None."""
    rb, ra = report.get("before") or {}, report.get("after") or {}
    if os.environ.get("CREWREEL_NO_REGISTER") or not all(r.get("kind") == "image" or "wide_pre" in r for r in (rb, ra)):
        return None
    takes = []
    for r in (rb, ra):
        if r["kind"] == "video":                      # the original's own pixels (4K: a 9:16 cut of it is 1215 px wide)
            cw, ch = (r["crop"] or [0, 0, *r["src_size"]])[2:]
            if min(1, cw / W, ch / H) < FULL_MIN_PX:
                return None
            takes.append(Take(r, (cw // 2 * 2, ch // 2 * 2)))
            continue
        im = color.load_photo(r["src"])
        x0, y0, x1, y1 = r["crop"]
        t = Take(r, (x1 - x0, y1 - y0))
        t.first = im[y0:y1, x0:x1]
        takes.append(t)
    tb, ta = takes
    reg = align.register_wide(tb.first, ta.first, aspects=(W / H,), out_w=2 * W, min_out=W, mask_before=tb.mask, mask_after=ta.mask)
    if not reg or reg["px"] < FULL_MIN_PX * W:
        return None
    k = reg["before"].shape[1] / W
    D = np.diag([1 / k, H / reg["before"].shape[0], 1.0])
    if not holds(tb, ta, D @ reg["warp_before"], D @ reg["warp_after"], (W, H), reg["tiles"]):
        return None
    for n, r, t in (("before", rb, tb), ("after", ra, ta)):
        f = reg[n]
        if t.video:
            r["frames"] = ingest.encode(t.baked(D @ reg["warp_" + n], (W, H)), os.path.join(mezz, n + ".mp4"))
        else:
            Image.fromarray(np.ascontiguousarray(cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA) if f.shape[:2] != (H, W) else f)).save(
                os.path.join(mezz, n + ".png"))
            r.pop("detail", None)
            if k >= 1.25:
                r["detail"], r["detail_k"] = os.path.join(mezz, n + "_regdetail.png"), round(k, 4)
                Image.fromarray(np.ascontiguousarray(f)).save(r["detail"])
        r["src_px"] = round(reg["px"] / W, 3)
    return reg


def recentre(x):
    """Window centre of a landscape before / after that couldn't be lined up with the other: half-way back from the
    pair window (x, share of the width) to the middle. The pair window sits on what both visits share, which lines
    them up if anything can; once that failed it only means "what didn't change": at phone resolution the real roof
    reel was a brick chimney from hook to end card, the streaked shingles just outside the window. People centre the
    job; half-way keeps a subject that really is to one side (real stucco: the stain, .70 -> .60)."""
    return .5 + .5 * (x - .5)


def needed_seconds(plan, name):
    """Latest clip time a template asks of source `name` (how long the crew's clip must be)."""
    ts = [L.get("t", 0) for fp in plan["frames"] for L in fp["layers"] if L.get("src") == name]
    return max(ts) if ts else 0.0


def clip_speed(available_s, needed_s, floor=.5):
    """Playback speed so a short clip fills its slot; never slower than `floor` (0.5x still looks
    like intentional slow motion; slower turns into a slideshow - then we hold the last frame)."""
    if needed_s <= 0 or available_s >= needed_s:
        return 1.0
    return max(floor, available_s / needed_s)


def transform(img, zoom=1.0, fx=.5, fy=.5):
    """Ken Burns: zoom >= 1 towards focus point (fx, fy). img may be a k x detail frame (same framing,
    more pixels): the crop is taken in its own pixel space and resampled down to the canvas."""
    k = img.shape[1] / W
    if zoom <= 1.0001 and k == 1:
        return img
    zoom = max(zoom, 1.0)
    iw, ih = img.shape[1], img.shape[0]
    cw, ch = iw / zoom, ih / zoom
    x0 = np.clip(fx * iw - cw / 2, 0, iw - cw)
    y0 = np.clip(fy * ih - ch / 2, 0, ih - ch)
    s = zoom / k                                      # canvas px per source px
    if s >= 1:
        M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
        return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR)
    # downsampling a detail frame: sub-pixel crop first, then area-average (no aliasing on fine texture)
    sw, sh = int(round(cw)), int(round(ch))
    M = np.float32([[1, 0, -x0], [0, 1, -y0]])
    crop = cv2.warpAffine(img, M, (sw, sh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA)


def blur(img, px):
    if px <= 0:
        return img
    s = 0.25
    small = cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), px * s)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)


LUMA = np.array([.2126, .7152, .0722], np.float32)   # BT.709


def tone(img, luma=36.0, sat=1.3, fall=.35, lift=None):
    """Grade a (blurred) frame into a backdrop for text: whatever the footage, its mean luma lands on `luma`
    (0..255) so white text always has the same contrast; a flat dim of grey siding or concrete left a muddy
    mid-grey. Saturation is raised so the scene's colour survives as a tint, and the frame falls off by `fall`
    towards the bottom (depth; the UI zone). `lift` (hex) mixes a little of that colour into the shadows."""
    y = img @ LUMA
    g = float(np.clip(luma / max(float(y.mean()), 1.0), .05, 1.5))
    img = img * g
    y = (y * g)[..., None]
    img = y + (img - y) * sat
    if lift:
        img = img + hexrgb(lift) * .06 * (1 - np.clip(y / 80, 0, 1))
    v = 1 - fall * np.clip((YS - H * .35) / (H * .65), 0, 1) ** 1.5
    return np.clip(img * v[:, None, None], 0, 255)


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


XS = np.arange(W, dtype=np.float32)
YS = np.arange(H, dtype=np.float32)


def box_mag(box, zoom=1.0):
    """Canvas px per 1080-frame px when a full frame is cover-fitted into box at zoom (> 1 = magnified)."""
    return max(zoom, 1.0) / min(W / box[2], H / box[3])


def into_box(img, box, zoom=1.0, fx=.5, fy=.5):
    """Cover-crop a full frame to the box's aspect around (fx, fy), scale it into box = [x, y, w, h] px.
    img may be a k x detail frame (same framing, more pixels). The box stays sub-pixel (an end card that
    grows or shrinks moves smoothly and matches box_alpha's edge exactly)."""
    x, y, bw, bh = (float(v) for v in box)
    s = min(img.shape[1] / bw, img.shape[0] / bh) / max(zoom, 1.0)   # source px per box px (any source aspect)
    if s > 1.15:                                      # shrinking: area-average first (no aliasing on fine texture)
        nw = max(2, int(round(img.shape[1] / s)))
        f = img.shape[1] / nw
        img = cv2.resize(img, (nw, max(2, int(round(img.shape[0] / f)))), interpolation=cv2.INTER_AREA)
        s /= f
    iw, ih = img.shape[1], img.shape[0]
    cw, ch = bw * s, bh * s
    x0 = float(np.clip(fx * iw - cw / 2, 0, max(iw - cw, 0)))
    y0 = float(np.clip(fy * ih - ch / 2, 0, max(ih - ch, 0)))
    M = np.float32([[1 / s, 0, x - x0 / s], [0, 1 / s, y - y0 / s]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def box_alpha(box, radius=0.0, feather=1.5):
    """Rounded-rectangle coverage (H, W, 1): 1 inside, soft edge of `feather` px."""
    x, y, bw, bh = box
    r = min(float(radius), bw / 2, bh / 2)
    qx = (np.abs(XS + .5 - (x + bw / 2)) - (bw / 2 - r))[None, :]
    qy = (np.abs(YS + .5 - (y + bh / 2)) - (bh / 2 - r))[:, None]
    # signed distance to the rounded box (negative inside). The inside term matters once the radius is small:
    # without it a square-cornered box (the end card's first frame, radius 0) was only 50 % opaque.
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    return np.clip(.5 - d / max(feather, .5), 0, 1)[..., None].astype(np.float32)


def rescale_cut(s, extra, zoom=1.0, f=.5):
    """A screen position (0..1) the template put on a feature measured in footage space, moved to where that
    feature lands after the tripod lock crops a further `extra` x about the centre (layer zoom toward f)."""
    if s <= -.5 or s >= 1.5:                          # an open end (-1 / 2): off-screen either way
        return s
    z = max(zoom, 1.0)
    o = min(max(f - .5 / z, 0), 1 - 1 / z)
    c = o + s / z                                     # footage position
    return (.5 + (c - .5) * extra - o) * z


def clip_key(L, clips):
    """Which reader draws footage layer L: the full-resolution detail reader when the layer magnifies the
    frame enough to show it (close-ups; the end card's first frames, still the size of the close-up)."""
    mag = box_mag(L["box"], L.get("zoom", 1)) if "box" in L else L.get("zoom", 1)
    d = L["src"] + "@detail"
    return d if mag >= DETAIL_ZOOM and d in clips else L["src"]


def render_layer(L, clips, under=None):
    if "color" in L:
        img = np.broadcast_to(hexrgb(L["color"]), (H, W, 3)).astype(np.float32)
    elif "box" in L:  # footage in a rounded card (end-card proof shot); zoom/fx/fy frame it inside the box
        img = clips[clip_key(L, clips)].frame(L.get("t", 0)).astype(np.float32)
        img = into_box(img, L["box"], L.get("zoom", 1), L.get("fx", .5), L.get("fy", .5))
    else:
        img = clips[clip_key(L, clips)].frame(L.get("t", 0)).astype(np.float32)
        img = transform(img, L.get("zoom", 1), L.get("fx", .5), L.get("fy", .5))
        img = lower(img, FEED_SHIFT.get(L["src"].split("@")[0], 0))
        img = blur(img, L.get("blur", 0))
    if L.get("tone"):
        img = tone(img, **L["tone"])
    if L.get("dim"):
        img = img * (1 - L["dim"])
    a = np.full((1, W, 1), float(L.get("alpha", 1)), np.float32)
    if "box" in L:   # colour layers with a box = card shadows (large feather)
        a = a * box_alpha(L["box"], L.get("radius", 0), L.get("boxFeather", 1.5))
    if "mask" in L:  # horizontal band [x0, x1] in 0..1; feather = soft edge width in px (default 1.5)
        x0, x1 = L["mask"][0] * W, L["mask"][1] * W
        f = float(L.get("feather", 1.5))
        f0, f1 = (max(float(v), .5) for v in L.get("feathers", (f, f)))   # per edge: [left, right]
        s = float(L.get("mslope", 0))  # band edges along x = x0 + mslope * (y - H/2) (boards running away, filmed at an angle)
        if s:
            xs = XS[None, :] - s * (YS[:, None] - H / 2)
            a = a * (np.clip((xs - x0) / f0 + .5, 0, 1) * np.clip((x1 - xs) / f1 + .5, 0, 1))[..., None]
        else:
            a = a * (np.clip((XS - x0) / f0 + .5, 0, 1) * np.clip((x1 - XS) / f1 + .5, 0, 1))[None, :, None]
    if "vmask" in L:  # vertical band [y0, y1] in 0..1 (top->bottom wipes, e.g. a roof rinsed ridge to gutter)
        y0, y1 = L["vmask"][0] * H, L["vmask"][1] * H
        f = float(L.get("vfeather", L.get("feather", 1.5)))
        g0, g1 = (max(float(v), .5) for v in L.get("vfeathers", (f, f)))   # per edge: [top, bottom]
        s = float(L.get("slope", 0))   # band edges along y = y0 + slope * (x - W/2) (a deck filmed at an angle)
        rag = L.get("ragged")          # water front: the bottom edge runs ahead in uneven fingers
        if s or rag:
            ys = YS[:, None] - s * (XS[None, :] - W / 2)
            seed, amp = (int(rag.get("seed", 0)), float(rag.get("amp", 0))) if rag else (0, 0.)
            sheet = y1 + (water_sheet(seed)[None, :] * amp if rag else 0)
            y1 = y1 + (water_front(seed)[None, :] * amp if rag else 0)
            top = np.clip((ys - y0) / g0 + .5, 0, 1)
            # water only shows on the surface being cleaned: where this layer differs from what's under it. Past
            # the gutter (lawn, sky) runs and a wet film would be streaks painted on grass.
            gate = changed(img, under) if rag and under is not None else 1
            if rag:   # water cleans where the sheet has passed; a run ahead of it only wets the dirt (darker streak)
                on = np.clip((sheet - ys) / g1 + .5, 0, 1)
                soft = np.clip((y1 - sheet) / 24, 0, 1)    # a streak's sides fade (thin water at its edges)
                along = np.clip((ys - sheet) / np.maximum(y1 - sheet, 1), 0, 1)   # 0 at the sheet .. 1 at the tip
                run = np.clip(np.clip((y1 - ys) / g1 + .5, 0, 1) - on, 0, 1) * soft * run_strength(along)
                # water has no hard sides: a run's edges spread a few px into the dirt
                run = cv2.blur(run.astype(np.float32), (9, 1)) * gate
                cover = on + (1 - on) * run
                img = img * (on / np.maximum(cover, 1e-6))[..., None]
                a = a * (top * cover)[..., None]
            else:
                a = a * (top * np.clip((y1 - ys) / g1 + .5, 0, 1))[..., None]
            if L.get("wet"):           # just-rinsed surface: a wet film trailing the sheet (not the runs)
                img = wet_film(img, ys, sheet, float(L["wet"]), gate)
        else:
            a = a * (np.clip((YS - y0) / g0 + .5, 0, 1) * np.clip((y1 - YS) / g1 + .5, 0, 1))[:, None, None]
    if "passes" in L:  # surface-cleaner swaths: union of capsules (a disc of radius r dragged along each stroke)
        a = a * passes_alpha(L["passes"])
    return img, a


def changed(img, under, lo=6., hi=18.):
    """(H, W) 0..1: how much `img` differs from `under` (luma, smoothed over ~16 px so texture noise and a pixel of
    misregistration don't flicker): 0 where nothing changed (lawn, sky, a gutter), 1 on the cleaned surface."""
    s = .25
    d = np.abs(img.mean(axis=2) - under.mean(axis=2)).astype(np.float32)
    small = cv2.resize(d, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 4)
    return np.clip((cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR) - lo) / (hi - lo), 0, 1)


def wet_film(img, ys, edge, scale, gate=1):
    """A just-rinsed surface behind a water front: wet reads darker and a touch richer (water fills the texture),
    fading over `scale` px back from the sheet's edge, with a hairline of light on the edge itself (the water's
    lip). Measured from the sheet, not the runs: thin runs whitened end to end read as icicles, and on glass a
    brightened run is a white spike. ys: (H, W) row coordinate along the slope; edge: (1, W) sheet line."""
    d = np.clip(edge - ys, 0, None)
    w = (np.exp(-d / scale) * np.clip(d / 6, 0, 1) * gate)[..., None].astype(np.float32)
    lip = (np.exp(-d / 3.0) * np.clip(d / 1.5, 0, 1) * (ys <= edge) * gate)[..., None].astype(np.float32)
    m = img.mean(axis=2, keepdims=True)
    img = (m + (img - m) * (1 + .18 * w)) * (1 - .10 * w)
    return np.clip(img + (255 - img) * (.07 * lip), 0, 255)


def passes_alpha(p):
    """Alpha (H, W, 1) of the clean swaths a rotary surface cleaner leaves: each stroke [cx, y0, y1] (0..1 of the
    frame) is a straight pass from y0 to y1 by a disc of radius r px, so the swath has straight sides and a round
    front where the disc is now. Overlapping strokes merge; edges are feathered by `feather` px."""
    r, f = float(p.get("r", 180)), float(p.get("feather", 6))
    best = np.full((H, W), -1e9, np.float32)
    for cx, y0, y1 in p.get("strokes", []):
        cx, y0, y1 = cx * W, y0 * H, y1 * H
        lo, hi = min(y0, y1), max(y0, y1)
        dy = np.clip(YS, lo, hi)[:, None] - YS[:, None]           # nearest point of the segment, per row
        d = np.sqrt((XS[None, :] - cx) ** 2 + dy ** 2) - r
        best = np.maximum(best, -d)
    return np.clip(best / f + .5, 0, 1)[..., None]


_FRONTS = {}
PEEK_ASPECT = 340 / 480        # motion.js PEEK (w / h)
CARD_HEAD_SCORE = .25          # people on a stacked card's wide picture whose heads the card keeps in (run 70; bank: only the
                               # windows washer, backlit .27, and one low box on drivehd's before, too low to move a card)
PEEK_PUSH = .04                # motion.js peek: the card's zoom grows by this over the hook


def peek_wide_headroom(pw, boxes, vw):
    """The stacked hook's AFTER peek on the wide after (P.peekWide) moved up off a head (run 70, NEXT #3a): checked at
    the card's tightest zoom (+PEEK_PUSH). vw = the card's width at zoom 1 as a share of the wide picture (it shows its
    full height); boxes = people on the wide after ([x0, y0, x1, y1] fractions). Same rule as the 9:16 peek (run 64)."""
    zk = pw["zoom"] + PEEK_PUSH
    return focus.headroom(pw, boxes, vw / zk, 1 / zk)
END_TILE_ASPECT, END_TILE_ZOOM = 444 / 560, 1.12   # endcard.js: one tile of the side-by-side proof (half of BOX), its zoom
GROUND = ("driveway", "deck")   # templates whose subject is the ground: end-card framing aims at the surface
RUN_WET = .16   # how much a run of water darkens the dirty surface it runs over (it wets the grime, it doesn't clean it)


def run_strength(along):
    """How much a run darkens the dirt, from where it leaves the sheet (along=0: RUN_WET) to its tip (along=1: about
    a third of that). On the first real aligned pair (siding) runs of even strength with a round end read as grey
    icicles hanging off the front; real water thins out as it runs ahead, so the streak fades toward its end."""
    return RUN_WET * (1 - .65 * np.power(along, 1.3))


def _front(seed):
    """(full, sheet): per-column offsets (W,) of a water front; `full` = the sheet + its runs, normalised to -1..1;
    `sheet` = the sheet alone on the same scale (where the water stands as a film, behind the runs' tips)."""
    if seed not in _FRONTS:
        r = np.random.default_rng(1000 + seed)
        x = XS / W
        sheet = np.zeros(W, np.float32)
        for k, amp in ((1.5, .16), (3, .1), (7, .04)):          # the sheet: slow undulation only
            sheet += amp * np.sin(2 * np.pi * (k * x + r.random()))
        y = sheet.copy()
        for _ in range(r.integers(4, 7)):               # runs: narrow fingers with a round tip (half-ellipse)
            c, wd, h = r.random() * W, r.uniform(7, 15), r.uniform(.55, 1.0)
            u = np.clip(1 - ((XS - c) / wd) ** 2, 0, None)
            y += h * np.sqrt(u)
        m = np.median(y)
        k = np.abs(y - m).max() + 1e-6
        _FRONTS[seed] = (((y - m) / k).astype(np.float32), ((sheet - m) / k).astype(np.float32))
    return _FRONTS[seed]


def water_front(seed=0):
    """Per-column offset (W,) in -1..1 of a water front running down a surface: a smooth, gently wavy sheet with a
    few thin runs ahead of it that end in rounded drips (not a jagged skyline). Fixed per seed, so the same front
    advances frame after frame."""
    return _front(seed)[0]


def water_sheet(seed=0):
    """The sheet of `water_front` without its runs (same scale): the line the wet film trails from."""
    return _front(seed)[1]


DETAIL_ZOOM = 1.25        # close-ups at or above this zoom read from the full-resolution upload when it has more pixels
FEED_BAND = (285, 1635)   # 4:5 crop of the 9:16 canvas; templates keep text inside it (motion.js M.safe)
FEED_HEAD_PAD = 40         # px of the band kept above the highest head
FEED_SHIFT = {}            # src -> px the full-bleed picture is lowered by on the feed cut (composite sets it)


def feed_shifts(frames, same=False):
    """{name: dy px}: how far to lower each full-bleed before / after on the 4:5 feed cut so a person's head that the band
    (FEED_BAND, the middle 1350 px) would cut off stays in it. The band leaves 285 px above it, so lowering the picture by
    up to that loses nothing inside the band but its bottom (real windows feed: the washer's head was off the top of the
    hook and the reveal, which showed legs and a bucket). Only for people found at the text gate (people.standing: a tall
    weak find counts, run 59); `same`: the two visits
    are one picture (aligned / registered: one wipe across both), lowered together. A value may be a list of frames of
    one clip (first + middle: a crew that climbs into the shot later): the highest head of any of them counts."""
    out = {}
    for n, img in frames.items():
        if img is None:
            continue
        tops = [y0 * H for im in (img if isinstance(img, list) else [img]) if im is not None
                for sc, x0, y0, x1, y1 in people.standing(people.tall_look(im, min_score=people.TALL_SCORE), im.shape)
                if y0 * H < FEED_BAND[0] + FEED_HEAD_PAD]
        if tops:
            out[n] = int(round(min(FEED_BAND[0], FEED_BAND[0] + FEED_HEAD_PAD - min(tops))))
    if same and out:
        out = {n: max(out.values()) for n in frames if frames[n] is not None}
    return {n: dy for n, dy in out.items() if dy >= 24}


def shift_rows(profile, dy, norm=True):
    """A top-to-bottom row profile of a picture lowered by dy px: rows move down. norm (busy / activity, sum 1): the top is
    empty; else (light): the top repeats the first row, as lower() does."""
    p = np.asarray(profile, np.float64)
    k = dy / H * len(p)
    xs = np.arange(len(p)) - k
    out = np.interp(xs, np.arange(len(p)), p, left=0.0 if norm else float(p[0]))
    return [round(float(v), 4) for v in (out / max(out.sum(), 1e-9) if norm else out)]


def lower(img, dy):
    """The picture moved down by dy px, its top row repeated above (outside the feed band)."""
    if dy <= 0:
        return img
    return np.concatenate([np.repeat(img[:1], dy, axis=0), img[:H - dy]], axis=0)


def composite(frames_dir, plan, clips, out_path, fps, frame="reel"):
    FEED_SHIFT.clear()
    if frame == "feed":
        FEED_SHIFT.update((plan.get("feedShift") or {}))
    vf = ([f"crop={W}:{FEED_BAND[1] - FEED_BAND[0]}:0:{FEED_BAND[0]}"] if frame == "feed" else []) + [ingest.TO_709]
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-vf", ",".join(vf), "-c:v", "libx264",
                            "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", *ingest.ENC_709, out_path],
                           stdin=subprocess.PIPE)
    ov_idx, ov = None, None
    # close each reader after its last frame (4K detail decoders hold ~0.3 GB each until killed)
    last = {}
    for i, fp in enumerate(plan["frames"]):
        for L in fp["layers"]:
            if "src" in L:
                last[clip_key(L, clips)] = i
    pay = Payoff(fps, (plan.get("meta") or {}).get("end"))
    for i, fp in enumerate(plan["frames"]):
        acc = np.zeros((H, W, 3), np.float32)
        look = pay.wants(i)
        for L in fp["layers"]:
            img, a = render_layer(L, clips, acc)
            if look:
                pay.layer(L, img, a)
            if a.shape[0] == 1 and a.min() >= 1:        # covers the whole frame: nothing to blend (most frames' base)
                acc = np.array(img, np.float32) if not img.flags.writeable else img
                continue
            rows = np.flatnonzero(a.reshape(a.shape[0], -1).max(1)) if a.shape[0] == H else None
            if rows is None:
                acc = acc * (1 - a) + img * a
            elif len(rows):                               # a card, a wipe: only the rows it touches
                r = slice(rows[0], rows[-1] + 1)
                acc[r] = acc[r] * (1 - a[r]) + img[r] * a[r]
        j = fp.get("ov", i)
        if j != ov_idx:                     # overlay changed: decode once, premultiply, cache
            o = np.asarray(Image.open(f"{frames_dir}/{j:04d}.png").convert("RGBA")).astype(np.float32)
            oa = o[..., 3:] / 255.0
            ys = np.where(oa[..., 0].max(axis=1) > 0)[0]
            # only blend the rows that actually carry graphics
            ov = (ys[0], ys[-1] + 1, o[ys[0]:ys[-1] + 1, :, :3] * oa[ys[0]:ys[-1] + 1],
                  1 - oa[ys[0]:ys[-1] + 1]) if len(ys) else None
            ov_idx = j
        if ov is not None:
            y0, y1, rgb, inv = ov
            acc[y0:y1] = acc[y0:y1] * inv + rgb
        if look:
            pay.frame(i, acc)
        enc.stdin.write(np.clip(acc, 0, 255).astype(np.uint8).tobytes())
        for key, j in last.items():
            if j == i and clips[key].proc:
                clips[key].proc.kill(); clips[key].proc.wait()
                clips[key].proc, clips[key].idx, clips[key].cur, clips[key].prev, clips[key].cache = None, -1, None, None, {}
    enc.stdin.close()
    enc.wait()
    for c in clips.values():
        if c.proc:
            c.proc.kill()
    return pay.summary()


class Payoff:
    """How much of its own light each half of the pair keeps on screen, and how much of the screen it gets: the reveal is
    the product, and twice it was dimmed by accident (run 51: the driveway's after played at 61 % under a caption's scrim,
    darker than the dirty before; five runs of contact sheets missed it). Per sampled frame, over the pixels where a before /
    after layer is the top footage — full frame, or a card (stacked reveals, in-place cards; run 53) — final frame (graphics,
    plates, dim) vs that layer's own picture. The end card (from META.end) and blurred backdrops are left out.
    keep = light kept (1 = untouched); covered = share of those pixels darkened by more than 15 % (a text plate's footprint);
    luma = how bright it is on screen (0-255), so a reveal shown darker than its before stands out; share = how much of the
    screen it fills (1 = full frame; a stacked card ~.25). Summarised over each half's on-screen time; render.py prints it
    and writes it to <reel>.meta.json."""
    STEP, SUB = 3, 4                        # every 3rd frame, every 4th pixel

    def __init__(self, fps, end=None):
        self.fps, self.end, self.rows = fps, end, {"before": [], "after": []}

    def wants(self, i):
        self.cur = []
        return i % self.STEP == 0 and (self.end is None or i / self.fps < self.end - 1e-6)

    def layer(self, L, img, a):
        name = str(L.get("src", "")).split("@")[0]
        k = self.SUB
        cov = np.broadcast_to(a, (H, W, 1))[::k, ::k, 0]
        # anything on top (a card, a wipe's other half, a shadow) is not the pictures under it
        self.cur = [(n0, ref, m & (cov < .02), m0) for n0, ref, m, m0 in self.cur]
        own = cov >= .98
        if name in ("before", "after") and not L.get("blur") and float(np.mean(own)) >= (.03 if "box" in L else .5):
            ref = img[::k, ::k] / max(1e-3, 1 - float(L.get("dim", 0)))
            self.cur.append((name, ref, own, float(np.mean(own))))

    def frame(self, i, acc):
        y = lambda x: x[..., 0] * .2126 + x[..., 1] * .7152 + x[..., 2] * .0722
        best = {}
        for name, ref, m, m0 in self.cur:
            if m.mean() < .4 * m0 or (name in best and best[name][0] >= m.mean()):
                continue
            best[name] = (m.mean(), ref, m)
        for name, (share, ref, m) in best.items():
            r, f = y(ref)[m], y(acc[::self.SUB, ::self.SUB])[m]
            self.rows[name].append((i / self.fps, float(f.mean() / max(r.mean(), 1.0)), float(np.mean(f < .85 * r)),
                                    float(f.mean()), float(share)))

    def summary(self):
        out = {}
        for name, rows in self.rows.items():
            if not rows:
                continue
            keep, cov = np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
            worst = int(np.argmin(keep))
            out[name] = dict(secs=round(len(rows) * self.STEP / self.fps, 1), keep=round(float(np.median(keep)), 3),
                             low=round(float(np.percentile(keep, 10)), 3), covered=round(float(np.median(cov)), 3),
                             worst_at=round(rows[worst][0], 2), worst=round(float(keep[worst]), 3),
                             luma=round(float(np.median([r[3] for r in rows])), 1),
                             share=round(float(np.median([r[4] for r in rows])), 2))
        return out


def first_frame(path):
    c = Clip(path, 30)
    return c.frame(0)


def template_meta(html, pfile):
    """window.META of a template (with these params), without rendering any frames."""
    js = ("const { chromium } = require('playwright');(async () => {const [h, p] = process.argv.slice(-2);"
          "const b = await chromium.launch(); const pg = await b.newPage();"
          "await pg.addInitScript(x => { window.PARAMS = x; }, JSON.parse(require('fs').readFileSync(p, 'utf8')));"
          "await pg.goto('file://' + h); console.log(JSON.stringify(await pg.evaluate(() => window.META)));"
          "await b.close(); })();")
    out = subprocess.run(["node", "-e", js, os.path.abspath(html), pfile], capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(out.stdout)


def nat_segments(plan, clips, report, fps):
    """Where a process clip (action*) fills the frame at its own speed: [{at, dur, path, from}] for audio.nat_clip.
    The full-frame base layer of each frame decides; consecutive frames that walk through the clip 1:1 form one
    segment. Slowed clips get none (stretched spray sounds wrong), nor photos, nor clips without their source."""
    segs, cur = [], None
    for i, fp in enumerate(plan["frames"]):
        L = next((L for L in fp["layers"] if L.get("src") and not L.get("box")), None)
        name = (L or {}).get("src", "")
        name = name.split("@")[0]
        ok = (name.startswith("action") and name in clips and clips[name].speed > .99
              and (report.get(name) or {}).get("kind") == "video" and (report.get(name) or {}).get("src"))
        s = float(L.get("t", 0)) if ok else None
        if ok and cur and cur["name"] == name and abs(s - cur["last"] - 1 / fps) < .5 / fps:
            cur["last"], cur["n"] = s, cur["n"] + 1
            continue
        if cur and cur["n"] / fps >= .4:
            segs.append(dict(at=round(cur["i"] / fps, 3), dur=round(cur["n"] / fps, 3), path=report[cur["name"]]["src"],
                             **{"from": round(cur["s"], 3)}))
        cur = dict(name=name, i=i, s=s, last=s, n=1) if ok else None
    if cur and cur["n"] / fps >= .4:
        segs.append(dict(at=round(cur["i"] / fps, 3), dur=round(cur["n"] / fps, 3), path=report[cur["name"]]["src"],
                         **{"from": round(cur["s"], 3)}))
    return segs


def grab_frame(path, frac):
    """One 1080x1920 RGB frame at `frac` of a video's length (fast seek), or None."""
    try:
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                 capture_output=True, text=True).stdout.strip() or 0)
    except ValueError:
        return None
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{d * frac:.2f}", "-i", path, "-frames:v", "1",
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(H, W, 3) if len(b) == W * H * 3 else None


PROCESS_SLOTS = {"house-wash": 3, "roof": 2, "deck": 2, "windows": 2,     # templates whose process section is M.process
                 "driveway": 2}                                          # one slot in the form; a second moment cuts in halfway
AAC_TP = -1.5                      # delivered true peak ceiling, dBTP (DECISIONS standing: mix targets)
PHOTO_DETAIL = set(PROCESS_SLOTS)   # a lone process photo gets a closer second shot: every template held it 4-5 s (run 59)


def more_moments(srcs, orig, moment_at, slots, work):
    """Empty process slots take further moments of the nearest long process clip (the one before them, else after), so a
    job filmed as one long take still cuts between two or three moments of the work. srcs / orig gain the new slots
    (orig: the crew's own clip). The moments of one clip go in clip order. -> {slot: the slot whose clip it is}."""
    names = [f"action{i}" for i in range(1, slots + 1)]
    have = [n for n in names if n in srcs]
    empty = [n for n in names if n not in srcs]
    long_ = [n for n in have if moment_at.get(n) is not None and srcs[n] != orig[n]]   # cut by moment.pick: a long clip
    if not empty or not long_:
        return {}
    fills = {}
    for e in empty:
        i = names.index(e)
        before = [n for n in names[:i][::-1] if n in have]
        after = [n for n in names[i + 1:] if n in have]
        src = (before[:1] if before and before[0] in long_ else []) or (after[:1] if after and after[0] in long_ else [])
        if src:
            fills.setdefault(src[0], []).append(e)
    out = {}
    for o, slots_o in fills.items():
        outs = [os.path.join(work, f"{e}_moment" + os.path.splitext(srcs[o])[1]) for e in slots_o]
        got = moment.more(orig[o], [moment_at[o]], outs)
        if not got:
            print(f"moments {o}: no other moment as good, {o} stays one shot")
            continue
        group = sorted([o] + slots_o[:len(got)], key=names.index)
        clips = sorted([(srcs[o], moment_at[o])] + [(p, t) for p, t, _ in got], key=lambda c: c[1])
        for n, (p, t) in zip(group, clips):
            srcs[n], orig[n] = p, orig[o]
            if n != o:
                out[n] = o
        print(f"moments {o}: {len(clips)} cuts of one take at " + ", ".join(f"{t:.1f}" for _, t in clips) + " s -> "
              + ", ".join(group))
    return out


def find_clip(footage, name):
    for ext in (".mp4", ".mov", ".m4v", ".jpg", ".jpeg", ".png"):
        p = os.path.join(footage, name + ext)
        if os.path.exists(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("footage")
    ap.add_argument("out")
    ap.add_argument("--params", default=None)
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--frame", choices=["reel", "feed"], default="reel",
                    help="reel = 1080x1920 (Reels/TikTok/Shorts); feed = 1080x1350 (4:5 feed post, layout re-flowed, not just cropped)")
    ap.add_argument("--vo-take", default=None, help="one VO recording holding every template line, split on pauses")
    args = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    work = tempfile.mkdtemp(prefix="crewreel-")
    params = json.load(open(args.params)) if args.params else {}
    params["frame"] = args.frame

    # 0. ingest: every upload -> clean 1080x1920 SDR mezzanine
    mezz = os.path.join(work, "mezz")
    os.makedirs(mezz, exist_ok=True)
    report = {}
    srcs = {}
    for f in sorted(os.listdir(args.footage)):          # first file per name wins (as ingest always did)
        srcs.setdefault(os.path.splitext(f)[0], os.path.join(args.footage, f))
    # a past job's before / after collage uploaded as the only picture (or in both slots): its two photos (run 65)
    try:
        srcs, col = collage.split_sources(srcs, os.path.join(work, "collage"), ingest.IMAGE_EXT)
    except Exception as e:                            # never let the split sink a render: worst case, the old error
        col = None
        print("collage: skipped,", e)
    if col and col.get("grid"):
        C, R = col.get("shape", (2, 2))
        print(f"collage: {C} x {R} grid of {col['size'][0]}x{col['size'][1]}, {col['grid']} are the pairs ({col['how']}); "
              f"cells {col['pick'][0] + 1} -> {col['pick'][1] + 1} (reading order) are the before + after, the pair that "
              f"lines up best; the other {'pair is' if C * R == 4 else 'pairs are'} not used")
    elif col:
        print(f"collage: split {'side by side' if col['side'] == 'v' else 'stacked'}{' on a diagonal' if col.get('slant') else ''} at {col['at']} px of "
              f"{col['size'][0]}x{col['size'][1]}{' video' if col.get('video') else ''} -> before + after"
              + (f" + {col['panels'] - 2} process photo(s) from the middle" if col.get("panels", 2) > 2 and "action1" in srcs
                 and srcs["action1"].startswith(os.path.join(work, "collage")) else ""))
    elif "after" not in srcs and srcs.get("before", "").lower().endswith(ingest.IMAGE_EXT):
        raise SystemExit(f"missing footage: after in {args.footage} (the before is not a before / after collage)")
    orig = dict(srcs)
    # gallery photos often carry a burned-in BEFORE / AFTER label or a watermark: crop it off (render/labels.py)
    try:
        srcs, burned = labels.clean_sources(srcs, os.path.join(work, "clean"), ingest.IMAGE_EXT)
    except Exception as e:                            # never let the clean-up sink a render
        burned = {}
        print("labels: skipped,", e)
    for n, b in burned.items():
        print(f"labels {n}: " + ", ".join(x["text"] for x in b["found"])
              + (f" -> crop {b['crop']}" if b.get("crop") else " -> kept (too big to crop)"))
    # a crew's clip is 15-60 s and a template reads the first few: hand it the best ones (render/moment.py)
    moment_at, paired = {}, {}
    vid = lambda n: n in srcs and os.path.splitext(srcs[n])[1].lower() in VIDEO_EXT
    if vid("before") and vid("after") and not os.environ.get("CREWREEL_NO_MOMENT") and not os.environ.get("CREWREEL_NO_PAIR"):
        try:                                          # long clips of one wall: windows on the same spot (moment.pair_starts)
            paired = moment.pair_starts(srcs["before"], srcs["after"])
        except Exception as e:
            print("moment pair: skipped,", e)
    for n, p in list(srcs.items()):
        if os.path.splitext(p)[1].lower() in VIDEO_EXT and not os.environ.get("CREWREEL_NO_MOMENT"):
            try:
                cut = os.path.join(work, f"{n}_best" + (".mp4" if p.lower().endswith((".mp4", ".m4v")) else ".mov"))
                srcs[n], at, why = moment.pick(p, n, cut, at=paired.get(n))
                if srcs[n] != p:
                    print(f"moment {n}: {at:.1f} s in ({why})")
            except Exception as e:                    # never let it sink a render: the clip as it came still works
                print(f"moment {n}: skipped,", e)
                at = None
            moment_at[n] = at
    # one long take, empty process slots: two or three moments of it, cut like an editor would (moment.more)
    moments = {}
    if not os.environ.get("CREWREEL_NO_MOMENT"):
        try:
            moments = more_moments(srcs, orig, moment_at, PROCESS_SLOTS.get(os.path.basename(os.path.normpath(args.template)), 0), work)
        except Exception as e:                        # never let it sink a render: one shot per clip still works
            print("moments: skipped,", e)
    # one process photo and nothing else: a second, closer shot of it cuts in (ingest.photo_detail; driveway: halfway)
    tname = os.path.basename(os.path.normpath(args.template))
    if (tname in PHOTO_DETAIL and "action1" in srcs and not any(f"action{i}" in srcs for i in (2, 3)) and not moments
            and os.path.splitext(srcs["action1"])[1].lower() in ingest.IMAGE_EXT and not os.environ.get("CREWREEL_NO_DETAIL")):
        try:
            dp = os.path.join(work, "action2_detail.jpg")
            got = ingest.photo_detail(srcs["action1"], dp)
            if got:
                srcs["action2"], orig["action2"] = dp, orig["action1"]
                moments["action2"] = "action1"
                params["detail"] = "action2"          # templates keep a lone shot's length (M.process SOLO)
                print(f"detail: one process photo, a closer shot of it at x={got[0]:.2f} y={got[1]:.2f} cuts in once the method plate is read")
            else:
                print("detail: one process photo, held (too small for a closer shot, someone is in it, or no tool to go closer to)")
        except Exception as e:                        # never let it sink a render: the one shot still works
            print("detail: skipped,", e)
    if moments:
        params["moments"] = moments
    # landscape before + after: one still window on the same piece of surface in both (not two action crops)
    fixed = {}
    if "before" in srcs and "after" in srcs:
        try:
            pw = ingest.pair_window(srcs["before"], srcs["after"], max_seconds=30)
            if pw is None and not os.environ.get("CREWREEL_NO_FOOTPRINT"):   # one landscape, one portrait (a
                pw = ingest.footprint_window(srcs["before"], srcs["after"], max_seconds=30)   # camera-roll before photo + an after filmed on its ghost)
                if pw:
                    print("pair window: where the portrait one was taken")
            if pw is None:                            # can't be paired: hold each still, off whatever moves
                pw = (ingest.still_window(srcs["before"], 30), ingest.still_window(srcs["after"], 30))
        except Exception as e:                        # never let the framing helper sink a render
            pw = None
            print("pair window: skipped,", e)
        if pw:
            # kept even when the pair then won't align: the zoom-through cut still compares the same subject.
            # None = that clip is portrait (or a photo that fits): nothing to choose
            fixed = {k: x for k, x in zip(("before", "after"), pw) if x is not None}
            if fixed:
                print("pair window:", " ".join(f"{k} x={x:.2f}" for k, x in fixed.items()))
    # a kept label (too big to crop) can often still be left out of the 9:16 slice by moving the window a little
    # (real pool: the after's AFTER sat .2 of the width right of centre, and the slice showed its "A" at the edge)
    for n, bl in burned.items():
        if bl.get("kept") and n in fixed:
            try:
                ih, iw = labels._load(orig[n]).shape[:2]
                nx = labels.window_clear([x["box"] for x in bl["found"]], iw, ih, fixed[n])
            except Exception:
                nx = None
            if nx is not None:
                print(f"labels {n}: window {fixed[n]:.2f} -> {nx:.2f}, the label stays out of the reel")
                fixed[n], bl["avoided"] = nx, True
    for name, path in srcs.items():
        f = os.path.basename(orig[name])
        ext = os.path.splitext(path)[1]
        if ext.lower() not in VIDEO_EXT + ingest.IMAGE_EXT or name in report:
            continue
        out = os.path.join(mezz, name + (".png" if ext.lower() in ingest.IMAGE_EXT else ".mp4"))
        report[name] = ingest.ingest(path, out, max_seconds=30, fixed_x=fixed.get(name),
                                     fit=name.startswith("action"))
        report[name]["src"], report[name]["mezz"] = os.path.abspath(path), out
        r = report[name]
        if name in burned:
            r["labels"] = burned[name]
            if burned[name].get("kept") and not burned[name].get("avoided"):
                r["warnings"].append(dict(code="burned_label", message=(
                    "This photo has a label or watermark printed on it, too big to crop off, so the reel shows "
                    "two labels. Upload the original photo, without text on it: the reel adds its own.")))
        print(f"ingest {f}: {r['kind']} hdr={r.get('hdr', False)} crop={r['crop']} pan={'yes' if r.get('pan') else 'no'}"
              + (f" framed={r['framed']}" if r.get("framed") else ""))
        for wmsg in r["warnings"]:
            print(f"  ! {name}: {wmsg['message']}")
    footage = mezz
    # 2. alignment first: the template needs to know whether a split reveal is possible
    b, a = find_clip(footage, "before"), find_clip(footage, "after")
    al = align.plan_alignment(first_frame(b), first_frame(a)) if b and a else dict(ok=False, zoom=1, score=0)
    # a soft landscape photo pair that lines up as a whole picture is cleaned in place in its card: better than two
    # cards, and better than a 3-5x blown-up 9:16 slice even when the slices align
    reg = None
    if b and a and stack_pair(report, False):
        try:
            reg = register_pair(report, burned)
        except Exception as e:                        # never let it sink a render: stacked cards still work
            print("registered: skipped,", e)
    full = None
    # also when the 9:16 cuts do align: the pair window picks what both visits share, often the part that wasn't dirty
    # (siding at 12 MP: the cut sat on the clean left side; the mould is on the right)
    if b and a and not reg and not any((burned.get(n) or {}).get("kept") for n in ("before", "after")):
        try:
            full = register_full(report, mezz)
        except Exception as e:
            print("registered (full screen): skipped,", e)
        if full:
            al = dict(before=None, after=None, zoom=1.0, score=full["tiles"], ok=True, kind="photo")
            print(f"registered: one 9:16 window from the whole pictures (tiles {full['tiles']:.2f}, {full['kind']})")
    if b and a and fixed and not al["ok"] and not reg and not stack_pair(report, False):
        for n, x in fixed.items():
            if (burned.get(n) or {}).get("kept") or abs(recentre(x) - x) < .03:     # (a label's window was chosen)
                continue
            keep = {k: report[n][k] for k in ("src", "mezz", "labels") if k in report[n]}
            report[n] = dict(ingest.ingest(srcs[n], find_clip(footage, n), max_seconds=30, fixed_x=recentre(x)), **keep)
            print(f"window {n}: not lined up, {x:.2f} -> {recentre(x):.2f} (toward the middle)")
            fixed[n] = recentre(x)
    if reg:
        al = dict(before=None, after=None, zoom=1.0, score=reg["tiles"], ok=False, kind=None)
        params["registered"] = dict(aspect=round(reg["size"][0] / reg["size"][1], 4), mid=reg["mid"])
        rfb, rfa = reg.pop("first")
        if os.path.basename(os.path.normpath(args.template)) == "deck":
            # the card is washed board by board on the seams of the lined-up picture (motion.js boardLayers)
            bd = boards.seams(rfa, rfb)
            if bd:
                params["registered"]["boards"] = bd
                print(f"registered: {len(bd['cuts']) - 1} boards ({bd['axis']}) on seams, slope {bd['slope']:+.3f}")
        print(f"registered: the whole {'clips' if reg['video'] else 'photos'} line up (tiles {reg['tiles']:.2f}, {reg['cover']:.0%} of the width, "
              f"{reg['kind']}) -> cleaned in place; colour match: {reg['match']}")
    own = {n: True for n in ("before", "after") if (burned.get(n) or {}).get("kept") and not burned[n].get("avoided")}
    if own:
        params["ownLabel"] = own
    params["aligned"] = bool(al["ok"])
    if b and a and not al["ok"] and not reg and "after" in report:
        # the one re-shoot tip that changes the reel the most: lined-up visits get the wipe / rinse / squeegee reveal
        report["after"].setdefault("warnings", []).append(dict(code="not_lined_up", message=(
            "The after wasn't filmed from the same spot as the before, so the reel cuts from one to the other. "
            "Film the after with the Film button next time: it shows the before as a see-through guide and tells "
            "you when it's lined up, and the reel gets the split-screen reveal.")))
    # where the clean-up shows most (detail push-ins) and which bands are calm enough for text
    params["busy"] = {}
    seen = {}
    for name, path in (("before", b), ("after", a)):
        if path:
            fr = focus.to_render_space(first_frame(path), al.get(name) if al["ok"] else None,
                                       al["zoom"] if al["ok"] else 1.0)
            params["busy"][name] = people.fold(focus.busy_profile(fr), fr)
            seen[name] = fr
            if name == "before":
                # where the crew stands in the hook's picture (render space, 0..1): the AFTER peek card takes the corner
                # off them (windowshd: once the hook moved off his face, the card landed on it, run 59)
                crew = people.standing(people.tall_look(fr, min_score=people.TALL_SCORE), fr.shape)
                if crew:
                    params["crewAt"] = {"before": [list(c[1:]) for c in crew]}
            else:
                # ... and in the after's: zoomed full-bleed views of it never slice a head (M.headroom; windowshd's
                # washer has his cap at the photo's top, run 63)
                crew = people.standing(people.tall_look(fr, min_score=people.TALL_SCORE), fr.shape)
                if crew:
                    params.setdefault("crewAt", {})["after"] = [list(c[1:]) for c in crew]
                    print("crew in the after at", ", ".join(f"x {c[1]:.2f}-{c[3]:.2f} y {c[2]:.2f}-{c[4]:.2f}" for c in crew))
            if name == "before":
                fb = fr
    if args.frame == "feed":
        feed_shift = feed_shifts(seen, same=bool(al["ok"] or reg))
        if feed_shift:
            params["feedShift"] = feed_shift
            for n, dy in feed_shift.items():          # the text zones follow the picture down
                params["busy"][n] = shift_rows(params["busy"][n], dy)
            print("feed: picture lowered to keep the crew's heads in the 4:5 band:",
                  ", ".join(f"{n} {dy} px" for n, dy in feed_shift.items()))
    luts = {}
    if al["ok"]:
        # grade before/after to match on what didn't change (light, white balance), before anything reads them
        # lined up to a pixel or two: the light can be read off the cleanest things in the before (match.estimate)
        tight = align.wide_fit(*(cv2.cvtColor(cv2.resize(x, (540, 960), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
                                 for x in (fb, fr)), 3, 5)
        tight = (full is not None or tight[0] >= align.REG_TILES) and not tight[1]
        cm = match.estimate(fb, fr, registered=tight) if not os.environ.get("CREWREEL_NO_MATCH") else dict(
            gain=[1.0] * 3, before_lut=None, after_lut=None, why="off (CREWREEL_NO_MATCH)")
        if not os.environ.get("CREWREEL_NO_MATCH"):
            cm["before_lut"], cm["after_lut"] = match.lift_pair(fb, fr, cm["before_lut"], cm["after_lut"])
        luts = {"before": cm["before_lut"], "after": cm["after_lut"]}
        print(f"colour match: {cm['why']} gain={cm['gain']}")
        if cm["after_lut"] is not None:
            fb, fr = match.apply(fb, cm["before_lut"]), match.apply(fr, cm["after_lut"])
            params["busy"] = {"before": people.fold(focus.busy_profile(fb), fb), "after": people.fold(focus.busy_profile(fr), fr)}
        dirt = focus.cleaned_map(fb, fr, os.path.basename(os.path.normpath(args.template)) == "windows") if tight else None
        params["focus"] = focus.change_points(fb, fr, change=dirt)
        params["proof"] = focus.proof_point(fb, fr, change=dirt)
        params["boards"] = boards.seams(fr, fb)
        if params["boards"]:
            bd = params["boards"]
            print(f"boards: {len(bd['cuts']) - 1} {'rows' if bd['axis'] == 'h' else 'columns'} on seams, slope {bd['slope']:+.3f}")
        params["panes"] = panes.grid(fr, fb)
        if params["panes"]:
            pg = params["panes"]
            print(f"panes: {len(pg['xs']) - 1} x {len(pg['ys']) - 1} grid, slopes {pg['xslope']:+.3f}/{pg['yslope']:+.3f}")
        print("focus:", ", ".join(f"({p['fx']:.2f},{p['fy']:.2f}) {p['score']:.0f}" for p in params["focus"]) or "none")
        pp = params["proof"]
        print("proof:", f"({pp['fx']:.2f},{pp['fy']:.2f}) {pp['score']:.0f}" if pp else "none (close-up point)")
    shown = {}                                          # native-aspect frames, when the reel shows them (stacked cards)
    if not al["ok"] and not reg and not os.environ.get("CREWREEL_NO_MATCH"):
        # can't be matched to each other: each is brought up to a normal exposure on its own (match.level)
        for name, path in (("before", b), ("after", a)):
            if path:
                r = report.get(name) or {}
                if r.get("wide_size") and (r.get("wide") or "wide_pre" in r):
                    shown[name] = wide_first_frame(r)
                luts[name] = match.level(shown[name] if name in shown else first_frame(path))
        print("exposure: " + ", ".join(f"{n} {'lifted' if luts.get(n) is not None else 'as shot'}" for n in ("before", "after")))
        if b:
            fb = match.apply(fb, luts.get("before"))
        if a:
            fr = match.apply(fr, luts.get("after"))
    # judged on what the reel shows: stacked cards show the whole pictures, and the lift was measured on those (run 73:
    # since stuccohd went stacked in run 71, the lift from the whole after, applied to its 9:16 slice, hid roll_dark)
    if len(shown) == 2 and stack_pair(report, al["ok"]):
        dim = match.dim_after(match.apply(shown["before"], luts.get("before")), match.apply(shown["after"], luts.get("after")))
    else:
        dim = match.dim_after(fb, fr) if b and a and "after" in report else None
    if dim:
        # the one picture the reel sells is darker than the dirty one, past what a grade may lift (run 66, roll "dark")
        print(f"dark after: highlights {dim['after']} vs the before's {dim['before']} (after every lift) -> crew hint")
        report["after"].setdefault("warnings", []).append(dict(code="dark_after", message=(
            "The after came out darker than the before, so the clean job looks dull in the reel. Take the after "
            "again in the same light as the before (same time of day, sun at your back, surface dry), and tap the "
            "screen on the cleaned surface before you shoot so the phone exposes for it.")))
    crew_only = False                                   # the only detail in the after is the crew (no close-ups on them)
    if not al["ok"] and a:
        # side-by-side end card (two framings can't share a divider): the after lands filling the card on its own
        # framing, then slides into the right tile while the before wipes into the left (endcard.js). Both tiles
        # show their frame at the same scale (was: the after at ~2x the before's magnification — half the frame
        # in a half-card tile vs the whole before frame — so the fence after tile was a blank panel beside a
        # before with post + lattice), and at the same subject size when the visits share structure.
        z = focus.PROOF_ZOOM
        ground = os.path.basename(os.path.normpath(args.template)) in GROUND    # the job is the surface underfoot
        params["proof"] = focus.card_framing(fr, z, shade=True, ground=ground)   # after: shaded lawn isn't the job either
        if b:
            off = focus.matched(fb, fr)
            zb, za = focus.tile_zooms(off[0] if off else None)
            tile = focus.card_framing(fr, za, view_w=1, view_h=focus.TILE_H, shade=True, ground=ground)
            params["proofAfter"] = dict(tile, zoom=round(za, 3))
            near = focus.matched_y(fb, fr, tile["fy"], off=off)   # the before tile shows what the after tile shows
            pb = focus.card_framing(fb, zb, view_w=1, view_h=focus.TILE_H, ground=ground, near_fy=near)
            params["proofBefore"] = dict(pb, zoom=round(zb, 3))
            # the card lands on the after alone: on the tile's subject, so the slide into the tile keeps it in view
            # (door: the landing framed blank siding above the door, which only appeared once the tile formed)
            # (fence: the landing sat .17 of the frame right of the tile with the lattice sliced) -> it lands inside
            # the tile's view, so the slide into the tile only adds picture around what is already there
            params["proof"] = focus.card_framing(fr, z, shade=True, ground=ground,
                                                 near_fy=tile["fy"], inside=(tile["fx"], tile["fy"], 1 / za, focus.TILE_H / za))
            # nobody's head sliced by a tile's top edge (the cost map above weighs heads against everything else; a
            # cap at the photo's top still lost its top, windowsport): each view moves up off a head in its width
            cr = params.get("crewAt") or {}
            params["proofAfter"] = focus.headroom(params["proofAfter"], cr.get("after"), 1 / za, focus.TILE_H / za)
            params["proofBefore"] = focus.headroom(params["proofBefore"], cr.get("before"), 1 / zb, focus.TILE_H / zb)
            params["proof"] = focus.headroom(params["proof"], cr.get("after"), 1 / z, focus.PROOF_H / z)
            if "crew" in tile:
                # someone is in the after: the hook's peek (a narrower card than the tile, M.peek) is framed on its own
                # shape rather than reusing the tile's (windowshd: his head touched the peek's top edge). Cover-fit of the
                # 9:16 frame into the 340 x 480 peek: the whole width, 480 / 340 * 9/16 of the height, at the tile's zoom
                pk = focus.card_framing(fr, za, view_w=1, view_h=9 / 16 / PEEK_ASPECT, shade=True, ground=ground)
                params["peekFrame"] = dict(fx=pk["fx"], fy=pk["fy"], zoom=round(za, 3))
            if cr.get("after"):
                # the peek card's top never slices a head either (run 64): checked at its tightest zoom (M.peek pushes
                # +.04 over the hook); without its own framing it shows proofAfter, framed for the tile's shape
                pf = params.get("peekFrame") or params["proofAfter"]
                zk = pf["zoom"] + PEEK_PUSH
                moved = focus.headroom(pf, cr["after"], 1 / zk, 9 / 16 / PEEK_ASPECT / zk)
                if moved is not pf:
                    params["peekFrame"] = dict(fx=moved["fx"], fy=moved["fy"], zoom=pf["zoom"])
            print("card:", f"after ({tile['fx']:.2f},{tile['fy']:.2f}) x{za:.2f}", f"before ({pb['fx']:.2f},"
                  f"{pb['fy']:.2f}) x{zb:.2f}", f"matched s={off[0]:.2f}" if off else "own framing",
                  *(f"{n} crew cut {t['crew']:.2f}" for n, t in (("after", tile), ("before", pb)) if "crew" in t))
        params["focus"] = reg["focus"] if reg else focus.detail_points(fr)       # close-ups on real detail, not a fixed (maybe blown-out) spot
        if not reg and not params["focus"]:
            # nothing to punch in on but the crew (detail_points keeps off people): the after itself is not blank, so
            # it stays a full-bleed result (not the blank-after stack); only the close-ups become a calm wide hold
            detail_seen = focus.detail_points(fr, avoid_people=False)
            crew_only = max([p["score"] for p in detail_seen] or [0]) >= 3
        print("focus (after only):", ", ".join(f"({p['fx']:.2f},{p['fy']:.2f}) {p['score']:.0f}" for p in params["focus"]) or
              ("none: only the crew to show" if crew_only else "none"))
    # close-ups that would show nothing: a punch-in on blank clean surface (unaligned, no detail found) or on a
    # low-res upload (mush at 1.6x) becomes a calm result hold (templates: M.close)
    weak = not al["ok"] and not crew_only and max([p["score"] for p in params.get("focus") or []] or [0]) < 3
    ra = report.get("after") or {}
    soft = px(ra) < .55             # run 71: a blown-up / out-of-focus after (few real pixels) holds wide too
    if stack_pair(report, al["ok"], weak=weak and not reg):
        params["stacked"] = True
        sharp = not stack_pair(report, al["ok"])          # stacked only because the after's slice is blank
        for name in ("before", "after"):              # clips in cards hold still too (a registered pair already does)
            try:
                z = None if reg else lock_wide(report[name])
                if z:
                    print(f"stacked: {name} card locked to its first frame (crop {z:.3f})")
            except Exception as e:
                print(f"stacked: {name} lock skipped,", e)
        params["wideFx"] = {} if reg else {k: round(float(x), 3) for k, x in fixed.items()}   # cards centre where the 9:16 window did
        # the cards show the whole photo: a label the 9:16 window left out is back in view, so ours stays hidden
        for n, bl in burned.items():
            if bl.get("avoided") and n in ("before", "after") and not reg:   # (registered: cut around the label)
                params.setdefault("ownLabel", {})[n] = True
        # the hook's AFTER peek reads the wide after too, framed on it: the 9:16 slice is centred where both visits
        # share structure, which on a cleaning job is often what didn't get cleaned (real roof: the slice sat on
        # the chimney, so the peek promised bricks instead of clean shingles)
        try:
            wa = wide_first_frame(report["after"])
            vw = PEEK_ASPECT * wa.shape[0] / wa.shape[1]
            pf = params.get("proofAfter")
            if sharp and pf and "after" in fixed and vw < 1:
                # run 47: stacked only because the after's slice is blank: framed afresh on the wide after, the peek
                # was a plain beige card on the stucco wall (x .18), the same grey as the hook behind it. The 9:16 proof
                # tile (matched to the before's) keeps the wall's door edge, so the peek reads as the same wall, clean.
                fx_, t_ = window_tile(pf, fixed["after"], wa.shape, vw, aspect=PEEK_ASPECT)
                params["peekWide"] = dict(fx=fx_, fy=t_["fy"], zoom=t_["zoom"])
                print(f"stacked: peek keeps the 9:16 proof framing, x={fx_:.2f} y={t_['fy']:.2f} x{t_['zoom']:.2f}")
            elif vw < 1:
                gnd = os.path.basename(os.path.normpath(args.template)) in GROUND
                pk = focus.card_framing(wa, 1.0, view_w=vw, view_h=1.0, shade=True, ground=gnd)
                params["peekWide"] = dict(fx=pk["fx"], fy=pk["fy"], zoom=1.0)
                print(f"stacked: peek on the wide after at x={pk['fx']:.2f}")
            if params.get("peekWide") and vw < 1:
                # its top never slices a head either: framed on edges / the 9:16 proof, it had no head rule
                crew = [list(c[1:]) for c in people.standing(people.people(wa, min_score=people.TALL_SCORE), wa.shape)]
                moved = peek_wide_headroom(params["peekWide"], crew, vw)
                if moved is not params["peekWide"]:
                    params["peekWide"] = moved
                    print(f"stacked: peek moved up off a head, y={moved['fy']:.2f}")
        except Exception as e:                        # the peek falls back to the 9:16 after
            print("stacked: peek framing skipped,", e)
        # the end card's side-by-side tiles are slices of the wide pictures too: centred where the 9:16 window sat they
        # showed what both visits share (real roof: each tile half brick chimney, half shingles). Each tile is framed
        # on its own picture like the peek, at the tile's shape and zoom (endcard.js: half of BOX, x1.12)
        if not reg:
            try:
                gnd = os.path.basename(os.path.normpath(args.template)) in GROUND
                for n in ("before", "after"):
                    wi = wide_first_frame(report[n])
                    vw = END_TILE_ASPECT * wi.shape[0] / wi.shape[1]
                    pf = params.get("proof" + n.capitalize())
                    if sharp and pf and n in fixed and vw < 1:
                        # stacked only because the after's slice is blank: the 9:16 proof tiles were already framed
                        # (and matched between the visits) inside each 9:16 window; the end tile keeps that framing,
                        # mapped into the wide picture. Framed afresh on a plain wall the before tile missed the
                        # streaks (real stucco: x .34, blank wall | blank wall; the 9:16 tile at .65 had them)
                        fx_, params.setdefault("endTile", {})[n] = window_tile(pf, fixed[n], wi.shape, vw)
                        params.setdefault("endFx", {})[n] = fx_
                    elif vw < 1:
                        pk = focus.card_framing(wi, END_TILE_ZOOM, view_w=vw, view_h=1.0, shade=True, ground=gnd)
                        params.setdefault("endFx", {})[n] = round(float(pk["fx"]), 3)
                # NEXT run 59 #5a: an after OF someone (the washer filling the pane) -> both tiles on him / the same
                # spot dirty, at the tiles' zoom 1 width (endcard.js: a wide tile without endTile shows the full height)
                if not sharp:
                    wb, wa_ = wide_first_frame(report["before"]), wide_first_frame(report["after"])
                    sub = focus.subject_tiles(wb, wa_, END_TILE_ASPECT * wa_.shape[0] / wa_.shape[1])
                    if sub:
                        for n, x in sub.items():
                            params.setdefault("endFx", {})[n] = x
                            params.get("endTile", {}).pop(n, None)
                        print("stacked: end card tiles on the person in the after:", ", ".join(f"{k} x={v:.2f}" for k, v in sub.items()))
                if params.get("endFx"):
                    print("stacked: end card tiles at", ", ".join(f"{k} x={v:.2f}" + (f" y={params['endTile'][k]['fy']:.2f} x{params['endTile'][k]['zoom']:.2f}"
                          if k in params.get("endTile", {}) else "") for k, v in params["endFx"].items()))
            except Exception as e:                    # tiles fall back to where the 9:16 window sat
                print("stacked: end tile framing skipped,", e)
        # very low-res: the full-bleed hook would be a 4-5x blow-up too -> the hook opens on the before card
        if reg or min(px(report["before"]), px(report["after"])) < STACK_HOOK_PX:
            params["stackHook"] = True
            print("stacked: the hook opens on the before card too (full bleed would be soft)")
        if not reg:
            # the crew on each wide picture (0..1 of the photo) + its aspect: the cards keep their heads in (run 70: the
            # real windows hook's before card cut the washer at the hairline, the photo has room above him), and the
            # AFTER peek overlaps the before card and takes the side of it they aren't on (real windows, run 59)
            for n in ("before", "after"):
                try:
                    wi = wide_first_frame(report[n])
                    found = people.people(wi, min_score=CARD_HEAD_SCORE)
                    crew = people.standing([f for f in found if f[0] >= people.TALL_SCORE], wi.shape)
                    # heads: a weaker find still counts (a backlit washer on the real windows before scores .27): it
                    # can only move a card up a little, never sideways
                    heads = [list(f[1:]) for f in found]
                    if heads:
                        params.setdefault("crewAt", {})[n + "Wide"] = dict(
                            boxes=[list(c[1:]) for c in crew], heads=heads, aspect=round(wi.shape[1] / wi.shape[0], 4))
                        print(f"stacked: crew on the {n} card at", ", ".join(f"x {c[0]:.2f}-{c[2]:.2f} top {c[1]:.2f}" for c in heads))
                except Exception as e:
                    print(f"stacked: crew on the {n} card skipped,", e)
        # the crew's hint says what the reel did and how to get the full-screen reveal next time (the generic
        # "will look soft" no longer describes the result)
        for name in ("before", "after"):
            report[name]["warnings"] = [w for w in report[name].get("warnings", []) if w["code"] not in ("low_res", "soft_photo", "soft_clip", "landscape")]
        report["after"]["warnings"].append(dict(code="stacked", message=(
            "The before and after were taken from the same spot, so the reel cleans the picture in place. They were "
            "sideways and low resolution, so it plays as a card; film both upright with the Film button and it fills "
            "the screen.") if reg else (
            "The before and after were sideways and " + ("low resolution" if min(report["before"].get("src_px", 1),
            report["after"].get("src_px", 1)) < STACK_PX else "soft (out of focus, zoomed or resized)") + ", so the reel "
            "shows them as two cards, one above the other, to keep them sharp. For the full-screen reveal, film both "
            "upright with the Film button.") if not sharp else (
            "The after is mostly plain clean surface, so the reel shows the before and after as two cards, one above "
            "the other, so the change is on screen at once. For the full-screen reveal, take both from the same spot.")))
        print(("stacked: the after's 9:16 slice is plain surface (no detail) -> both whole, stacked" if sharp else
               "stacked: before/after are landscape and soft at full bleed") + " (src_px "
              f"{report['before']['src_px']:.2f} / {report['after']['src_px']:.2f}, real {px(report['before']):.2f} / "
              f"{px(report['after']):.2f}) -> stacked cards from the originals")
    stacked = params.get("stacked")                    # the stacked cards are the result shot; no punch-in after them
    if weak or soft or stacked or crew_only:
        params["closeScale"] = .35
        params.setdefault("closeLabel", "The result")      # a calm wide hold isn't "up close"
        print("close-ups: held wide (" + ("no detail to show" if weak else ("low-res after" if ra.get("src_px", 1) < .55 else "soft after: few real pixels") if soft else "stacked" if stacked
                                          else "only the crew up close") + ")")
    # before|after photos: 4:3 for the Google Business post, 4:5 for a feed photo post; same frames + framings as the card
    if b and a and args.frame == "reel":
        try:
            kw = dict(proof=params.get("proof"), proof_before=params.get("proofBefore"),
                      proof_after=params.get("proofAfter"))
            crew = {n: v for n, v in (params.get("crewAt") or {}).items() if n in ("before", "after")}   # heads stay in
            base = os.path.splitext(args.out)[0]
            if params.get("stacked"):
                # the photos from the wide originals (4:3 side by side, 4:5 stacked); see still.py
                wb, wa = (match.apply(wide_first_frame(report[n]), luts.get(n)) for n in ("before", "after"))
                wfx = params.get("wideFx") or {}
                photo.make_wide(wb, wa, base + ".still.jpg", wfx.get("before", .5), wfx.get("after", .5), one_view=bool(reg), mid=reg["mid"] if reg else (.5, .5))
                photo.make_feed_wide(wb, wa, base + ".still45.jpg", mid=reg["mid"] if reg else (.5, .5))
            else:
                photo.make(fb, fr, base + ".still.jpg", al["ok"], crew=crew, **kw)
                # and the 4:5 side-by-side version for a Facebook / Instagram photo post
                photo.make_feed(fb, fr, base + ".still45.jpg", al["ok"], crew=crew, **kw)
            made = base + ".poster.jpg"
            # a stacked reel has a frame with both visits whole (the cards + the result line): its own, like aligned
            if not al["ok"] and not params.get("stacked"):   # else no frame shows both visits: the poster is made
                photo.make_poster(fb, fr, made, proof_before=kw["proof_before"], proof_after=kw["proof_after"], crew=crew)
            elif os.path.exists(made):                    # aligned / stacked re-render: the reel's own frame again
                os.remove(made)
        except Exception as e:                        # an extra output never sinks the reel
            print("still: skipped,", e)
    params["activity"] = {k: v.get("activity") for k, v in report.items() if v.get("activity")}
    # ground brightness under text, per clip (first + middle frame, brightest per band): captions read it
    params["light"] = {}
    for name in report:
        p = find_clip(footage, name)
        if not p:
            continue
        try:
            fs = [first_frame(p)] + ([] if p.endswith((".png", ".jpg", ".jpeg")) else [grab_frame(p, .5)])
            ps = [focus.light_profile(f) for f in fs if f is not None]
            if ps:
                params["light"][name] = [max(v) for v in zip(*ps)]
        except Exception as e:                    # a measurement never sinks the reel
            print(f"light {name}: skipped,", e)
    if args.frame == "feed":
        # process shots too: first + middle frame of each clip (the crew moves; a head anywhere above the band counts)
        acts = {}
        for n in report:
            p = find_clip(footage, n) if n.startswith("action") else None
            if p:
                acts[n] = [first_frame(p)] + ([] if p.endswith((".png", ".jpg", ".jpeg")) else [grab_frame(p, .5)])
        more = feed_shifts(acts)
        if more:
            params.setdefault("feedShift", {}).update(more)
            print("feed: process shots lowered:", ", ".join(f"{n} {dy} px" for n, dy in more.items()))
        for n, dy in (params.get("feedShift") or {}).items():       # what the text reads moves with the picture
            act = params["activity"].get(n)
            if isinstance(act, dict) and act.get("profile"):
                params["activity"][n] = dict(act, profile=shift_rows(act["profile"], dy),
                                             cy=round(min(1., act.get("cy", .5) + dy / H), 3))
            if n in params["light"]:
                params["light"][n] = shift_rows(params["light"][n], dy, norm=False)
    # a past job's camera roll: a before and an after, no process shot -> templates go hook -> reveal (dropProcess)
    # some of the process shots: the section is built from those (M.process). Every slot is optional in the job form, yet
    # a house wash with one clip used to fail at the very end: "missing footage: action2"
    params["process"] = [f"action{i}" for i in range(1, 4) if find_clip(footage, f"action{i}")]
    if not params["process"]:
        params["noProcess"] = True
        print("process: none uploaded -> hook straight into the reveal")
    pfile = os.path.join(work, "params.json")
    json.dump(params, open(pfile, "w"))
    print(f"align: ok={al['ok']} score={al['score']:.2f} zoom={al['zoom']:.3f}" + (" (homography)" if al.get("kind") == "homography" else ""))
    if os.environ.get("CREWREEL_HOMOG") and not al["ok"] and b and a:   # diagnostic only (realbank): would H align it?
        Hh, ht, hc = align.estimate_homography(first_frame(b), first_frame(a))
        print(f"homography: {'would align' if Hh is not None else 'no'} tiles={ht:.2f} cover={hc:.2f}")

    # VO take: split per line and time every word BEFORE drawing, so captions can follow the voice
    vo_clips = None
    if args.vo_take:
        meta0 = template_meta(os.path.join(args.template, "index.html"), pfile)
        try:
            timing, vo_clips = audio.take_timing(args.vo_take, meta0.get("vo", []))
            params["voTiming"] = timing
            json.dump(params, open(pfile, "w"))
            print(f"vo: {len(timing)} lines timed from {os.path.basename(args.vo_take)}")
        except ValueError as e:
            print("vo: skipped,", e)

    # 1. overlay + plan
    # the params the page was drawn with, beside the reel: tests/test_text_family probes the real bank's text exits on them
    shutil.copyfile(pfile, os.path.splitext(args.out)[0] + ".page.json")
    cmd = ["node", os.path.join(ROOT, "render/overlay.js"), os.path.join(args.template, "index.html"), work, pfile]
    if args.seconds:
        cmd.append(str(args.seconds))
    subprocess.run(cmd, check=True)
    plan = json.load(open(os.path.join(work, "plan.json")))
    fps = plan["meta"]["fps"]
    print(f"overlay: {len(plan['frames'])} frames in {time.time() - t0:.0f}s")

    # 3. composite
    # tripod lock: remove each clip's handheld drift so the split stays registered on every frame.
    # before and after must share one crop zoom, or the registration breaks.
    stabs, pair_zoom = {}, al["zoom"] if al["ok"] else 1.0
    ident = np.eye(2, 3, dtype=np.float32)
    for name in ("before", "after"):
        p = find_clip(footage, name)
        if p and name in plan["meta"]["sources"] and report.get(name, {}).get("kind") == "video":
            stabs[name] = stabilize.track(p, seconds=needed_seconds(plan, name) + .5, fps=fps)
            A = al.get(name) if al["ok"] and al.get(name) is not None else ident
            pair_zoom = max([pair_zoom] + [align.crop_zoom_for(stabilize.compose(A, S), W, H) for S in stabs[name][::5]])
    if stabs:
        print(f"stabilise: {', '.join(stabs)} locked, shared zoom {pair_zoom:.3f}")
    # bands the template placed on board seams were measured at the alignment zoom; the tripod lock may
    # have cropped in a little more, which pushes every seam away from the centre by the same factor
    extra = pair_zoom / (al["zoom"] if al["ok"] else 1.0)
    for fp in plan["frames"]:
        for L in fp["layers"]:
            axis = L.pop("seams", False)              # True/"y": vmask is on seams; "x": mask is; "xy": both
            if not axis or abs(extra - 1) < 1e-4:
                continue
            for key, f in (("mask", "fx"), ("vmask", "fy")):
                if key in L and (axis == "xy" or (axis == "x") == (key == "mask")):
                    L[key] = [rescale_cut(v, extra, L.get("zoom", 1), L.get(f, .5)) for v in L[key]]
    clips = {}
    for name in plan["meta"]["sources"]:
        p = find_clip(footage, name)
        if not p:
            raise SystemExit(f"missing footage: {name} in {args.footage}")
        warp = al.get(name) if name in ("before", "after") and al["ok"] else None
        zoom = al["zoom"] if name in ("before", "after") and al["ok"] else 1.0
        stab = stabs.get(name)
        if name in stabs:
            zoom = pair_zoom
        speed = 1.0
        if name in report and report[name]["kind"] == "video":
            have = report[name]["frames"] / fps
            speed = clip_speed(have, needed_seconds(plan, name))
            if have < needed_seconds(plan, name) * .5:
                report[name]["warnings"].append(dict(code="too_short", message=(
                    f"This clip is {have:.0f} s; this reel needs about {needed_seconds(plan, name):.0f} s. "
                    "Keep filming a little longer next time.")))
            if speed < 1:
                print(f"{name}: clip is {have:.1f}s, slot needs {needed_seconds(plan, name):.1f}s -> {speed:.2f}x slow motion")
        card = None
        if report.get(name, {}).get("card_src") and not os.environ.get("CREWREEL_NO_DRIFT"):
            card = dict(src=report[name]["card_src"], drift=report[name]["card_drift"],
                        full=report[name].get("card_full"), dur=needed_seconds(plan, name))
        clips[name] = Clip(p, fps, warp, zoom, speed, stab, lut=luts.get(name), card=card)
        r = report.get(name) or {}
        if params.get("stacked") and name in ("before", "after"):
            wp = r.get("wide") or r.get("src")
            clips[name + "@wide"] = Clip(wp, fps, speed=speed, pre=None if r.get("wide") else r.get("wide_pre"),
                                         lut=luts.get(name), size=r["wide_size"])
        k = detail_scale(report.get(name))
        if k > 1:
            still = report[name]["kind"] == "image"
            clips[name + "@detail"] = Clip(report[name]["detail"] if still else report[name]["src"], fps, warp, zoom,
                                           speed, stab, k=k, pre=None if still else report[name].get("vf_pre"),
                                           lut=luts.get(name))
            print(f"{name}: close-ups from the original upload at {k:.2f}x")
    silent = os.path.join(work, "silent.mp4")
    plan["feedShift"] = params.get("feedShift") or {}       # feed cut: pictures lowered to keep heads in the band
    payoff = composite(work, plan, clips, silent, fps, args.frame)
    for name, p in payoff.items():
        print(f"payoff: {name} on screen {p['secs']} s, keeps {p['keep']:.0%} of its light (10th pct {p['low']:.0%}, "
              f"darkest {p['worst']:.0%} at {p['worst_at']} s), {p['covered']:.0%} under plates, shown at luma {p['luma']:.0f}, "
              f"{p['share']:.0%} of the screen")
    print(f"composite done at {time.time() - t0:.0f}s")

    # 4. audio
    wav = os.path.join(work, "mix.wav")
    plan["meta"]["seed"] = str(params.get("musicSeed", ""))       # per-job music variation, same for reel + feed
    plan["meta"]["nat"] = nat_segments(plan, clips, report, fps)    # the crew's own spray sound under process shots
    if plan["meta"]["nat"]:
        print("nat: " + ", ".join(f"{os.path.basename(n['path'])}@{n['from']:.1f}s -> {n['at']:.1f}+{n['dur']:.1f}s"
                                  for n in plan["meta"]["nat"]))
    audio.build_mix(plan["meta"], wav, work, vo_clips=vo_clips)
    # ffmpeg's AAC at 192k overshot a sharp transient by 2 dB past the true-peak limiter (sidingone's rinse noise: -2.6 dBTP
    # mix -> -0.6 dBTP delivered, run 63); 256k keeps it (-2.4) for ~120 KB a reel. Measured on what is delivered: if still
    # over AAC_TP, 320k, then the mix turned down by the excess (+.3 dB) as the last resort.
    for rate, gain in (("256k", 0.0), ("320k", 0.0), ("320k", None)):
        if gain is None:
            gain = AAC_TP - .3 - tp
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-c:v", "copy"]
                       + (["-af", f"volume={gain:.2f}dB"] if gain else [])
                       + ["-c:a", "aac", "-b:a", rate, "-shortest", "-movflags", "+faststart", args.out], check=True)
        tp = audio.true_peak_db(args.out)
        if tp is None or tp <= AAC_TP:
            break
        print(f"sound: the {rate} encode reached {tp:.1f} dBTP, encoding again")
    json.dump({k: {kk: vv for kk, vv in v.items() if kk not in ("activity", "src", "vf_pre", "detail", "wide", "wide_pre", "mezz")} for k, v in report.items()},
              open(os.path.splitext(args.out)[0] + ".footage.json", "w"), indent=1)
    # the template knows its own timeline: the poster frame (half clean, never mid-crossfade) goes next to the reel
    json.dump({"posterAt": plan["meta"].get("poster"), "payoff": payoff}, open(os.path.splitext(args.out)[0] + ".meta.json", "w"))
    print(f"reel -> {args.out} in {time.time() - t0:.0f}s")
    if not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print("work dir:", work)


if __name__ == "__main__":
    main()
