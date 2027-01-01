"""Ingest: turn whatever the crew uploaded into a clean 1080x1920 SDR mezzanine clip.

Real phone footage breaks naive pipelines in predictable ways. This module fixes them
once, up front, so templates and the compositor only ever see well-behaved clips:

  * HDR (iPhone HLG / Dolby Vision, Android PQ)  -> tone-mapped to SDR BT.709
    (white stays white: render/color.py; ffmpeg's own tonemap turned it mid grey)
  * wide-gamut photos and clips (Display P3)     -> converted to sRGB / BT.709
  * rotation metadata                            -> applied (ffmpeg autorotate)
  * photos with EXIF orientation                 -> transposed upright
  * letterbox / pillarbox bars (screen recordings, re-exports) -> cropped off
  * landscape clips                              -> 9:16 crop that follows the action
                                                    (motion + detail saliency, smoothed
                                                    into a slow, steady virtual pan)
  * any fps / resolution                         -> 30 fps, 1080x1920, yuv420p

usage: python render/ingest.py <in> <out.mp4|out.png>   (prints the info JSON)
"""
import json, os, subprocess, sys
import numpy as np
import cv2
import color

W, H, FPS = 1080, 1920, 30
HDR_TRC = color.HDR_TRC
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_format",
                        "-of", "json", path], capture_output=True, text=True)
    info = json.loads(r.stdout or "{}")
    s = (info.get("streams") or [{}])[0]
    rot = 0
    for sd in s.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if not rot and "rotate" in (s.get("tags") or {}):
        rot = -int(s["tags"]["rotate"])
    w, h = int(s.get("width", 0)), int(s.get("height", 0))
    if abs(rot) % 180 == 90:
        w, h = h, w                                    # display size after autorotate
    dur = float(s.get("duration") or info.get("format", {}).get("duration") or 0)
    return dict(width=w, height=h, rotation=rot, duration=dur,
                trc=s.get("color_transfer", ""), hdr=s.get("color_transfer", "") in HDR_TRC,
                matrix=s.get("color_space", ""), primaries=s.get("color_primaries", ""),
                pix_fmt=s.get("pix_fmt", ""))


# Colour: every rgb->yuv step writes BT.709 with the matching tags (what phones, Instagram and TikTok
# assume for HD). ffmpeg's default matrix is BT.601: tagged 709 but encoded 601 turned greens ~12% darker
# and hue-shifted at every hop (ingest, final encode). Untagged HD uploads are read as 709 for the same reason.
ENC_709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
TO_709 = "scale=out_color_matrix=bt709:out_range=tv"


def input_vf(info):
    """Filters that make ffmpeg read this upload's colour correctly (before any scaling)."""
    if color.needs_cube(info.get("trc", ""), info.get("primaries", "")):
        return color.video_vf(info["trc"], info.get("primaries", ""), info.get("matrix", ""))
    if info.get("matrix", "") in ("", "unknown") and max(info["width"], info["height"]) >= 1280:
        return ["setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709"]
    return []


def decode(path, vf, w, h, fps=FPS, limit=None):
    """Yield RGB frames (h, w, 3) uint8 after the ffmpeg filter chain vf."""
    cmd = ["ffmpeg", "-loglevel", "error", "-i", path]
    if limit:
        cmd += ["-t", str(limit)]
    cmd += ["-vf", ",".join(color.last(vf + [f"fps={fps}", f"scale={w}:{h}:flags=bicubic"]) + ["format=rgb24"]),
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    finally:
        p.kill()
        p.wait()


def detect_bars(frames, thresh=22):
    """Find the active picture box across sample frames. Returns (x0, y0, x1, y1) in px.

    A bar is a row/column that is near-black in EVERY sample frame and has no texture.
    Deep shadows are dark too, but they carry grain/detail; real bars are flat."""
    st = np.stack([f.max(axis=2) for f in frames]).astype(np.float32)
    acc = st.max(axis=0)
    tex = np.abs(cv2.Laplacian(st.mean(axis=0), cv2.CV_32F))
    flat_rows = np.percentile(tex, 90, axis=1) < 4
    flat_cols = np.percentile(tex, 90, axis=0) < 4
    rows = np.where((np.percentile(acc, 90, axis=1) > thresh) | ~flat_rows)[0]
    cols = np.where((np.percentile(acc, 90, axis=0) > thresh) | ~flat_cols)[0]
    h, w = acc.shape
    if len(rows) < h * .3 or len(cols) < w * .3:
        return 0, 0, w, h
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    # only crop real bars (>2 % of the side); shave a further 1 % inside a detected bar
    # because bar edges are soft (scaling / compression) and leave a dark hairline
    ix, iy = int(np.ceil(w * .01)), int(np.ceil(h * .01))
    y0 = y0 + iy if y0 > h * .02 else 0
    y1 = y1 - iy if h - y1 > h * .02 else h
    x0 = x0 + ix if x0 > w * .02 else 0
    x1 = x1 - ix if w - x1 > w * .02 else w
    # a screen recording / screenshot: the status bar, the date and the scrubber on the bars are not flat, so the rows
    # above found them as picture (run 65). The UI is static and the picture moves: test the median frame as a screen
    med = frames[0] if len(frames) == 1 else np.median(np.stack(frames), axis=0).astype(np.uint8)
    sy0, sy1, sx0, sx1 = color.screen_box(med)
    if (sy0, sy1, sx0, sx1) != (0, h, 0, w):
        y0, y1, x0, x1 = max(y0, sy0), min(y1, sy1), max(x0, sx0), min(x1, sx1)
    return x0 // 2 * 2, y0 // 2 * 2, x1 // 2 * 2, y1 // 2 * 2


def saliency_track(frames, crop_w, fps=FPS, smooth_s=1.2, max_speed=.12):
    """Horizontal crop centre per frame for a crop of width crop_w.

    Saliency = motion (frame difference: the spray, the swath being cleaned) + a little
    texture (edges). Centres are smoothed hard and speed-limited so the result reads as a
    calm operator pan, never a jittery auto-reframe. max_speed is in frame widths / second.
    """
    w = frames[0].shape[1]
    small = [cv2.cvtColor(cv2.resize(f, (w // 4, f.shape[0] // 4), interpolation=cv2.INTER_AREA),
                          cv2.COLOR_RGB2GRAY).astype(np.float32) for f in frames]
    xs = np.arange(w // 4, dtype=np.float32)
    cw = crop_w / 4
    raw = []
    prev = small[0]
    for g in small:
        # take the camera's own move out first: a handheld pan makes every edge "move", and the highest-contrast
        # thing in frame (a lift's boom, a gutter) then wins over the spray actually doing the work
        (dx, dy), resp = cv2.phaseCorrelate(prev, g)
        if resp > .1 and abs(dx) < g.shape[1] * .15 and abs(dy) < g.shape[0] * .15:
            prev = cv2.warpAffine(prev, np.float32([[1, 0, dx], [0, 1, dy]]), (g.shape[1], g.shape[0]),
                                  borderMode=cv2.BORDER_REPLICATE)
        d = np.abs(g - prev)
        motion = cv2.GaussianBlur(np.clip(d - np.median(d) - 2, 0, None), (0, 0), 3)   # above the noise floor
        edges = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 3)
        prev = g
        # normalised per frame so texture only breaks ties: on real footage the raw edge sum was 3-4x the motion
        # sum and the crop parked on whatever was most detailed (a boom, a logo), not on the work
        mc, ec = motion.sum(0), edges.sum(0)
        col = mc / (mc.max() + 1e-6) + .25 * ec / (ec.max() + 1e-6)
        # best window = max of the box-filtered column energy
        k = max(1, int(cw))
        box = np.convolve(col, np.ones(k), "valid")
        raw.append(float(np.argmax(box) + k / 2) if box.max() > 0 else w / 8)
    raw = np.array(raw) * 4
    raw[0] = raw[1] if len(raw) > 1 else raw[0]      # frame 0 has no motion
    # robust smoothing: median then gaussian
    r = max(1, int(fps * .4))
    med = np.array([np.median(raw[max(0, i - r): i + r + 1]) for i in range(len(raw))])
    sig = smooth_s * fps
    k = np.exp(-.5 * (np.arange(-3 * sig, 3 * sig + 1) / sig) ** 2)
    pad = np.pad(med, len(k) // 2, mode="edge")
    sm = np.convolve(pad, k / k.sum(), "valid")[: len(med)]
    # speed limit
    vmax = max_speed * w / fps
    out = [sm[0]]
    for x in sm[1:]:
        out.append(out[-1] + np.clip(x - out[-1], -vmax, vmax))
    half = crop_w / 2
    return np.clip(np.array(out), half, w - half)


def encode(frames, out, fps=FPS, size=(W, H)):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-", "-vf", TO_709, "-c:v", "libx264", "-preset", "fast",
                          "-crf", "14", "-pix_fmt", "yuv420p", *ENC_709, out], stdin=subprocess.PIPE)
    n = 0
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
        n += 1
    p.stdin.close()
    p.wait()
    return n


# Framed process shots. A 9:16 crop of a landscape clip shows a narrow slice of it, blown up: from a 720p video or
# a web-size photo that is 2-4x upscaled mush (real bank: a 1024x435 spray photo became a 245 px wide slice at
# 4.4x) and the crop often misses the wand. Those clips are shown whole instead, as a sharp rounded card over a
# blurred, dimmed copy of themselves. Only for process shots (action*): before/after keep the shared window.
FRAME_MAX_PX = .5          # landscape source height / 1920 below this -> framed (720p, web photos); 1080p+ pans
FRAME_MIN_ASPECT = 2.0     # wider than 2:1 is framed at any resolution (the crop would show < 28% of it)
CARD_MARGIN, CARD_RADIUS, CARD_CY = 56, 28, .57   # margin: clear of the edge at the 1.06x push-in
# One card shape for every framed shot (run 34): 4:3, 3:2 and 2.35:1 photos used to give three card sizes at three
# heights, so the method section jumped at every cut. Every framed source is cover-cropped to it around its
# detail / motion instead (2.35:1 loses 47 % of its width, 16:9 30 %, 4:3 6 %).
# Run 43: 5:4 instead of 3:2 (968 x 774, was 646). The card left two thirds of the screen to its blurred fill, and nearly
# every process photo is 4:3, which 3:2 cut more than 5:4 does. The tool stays in frame on all of the bank's work photos.
CARD_ASPECT = 1.25
# A framed *photo* used to sit dead still for its whole slot (driveway: 4 s of one photo) while every video around
# it moves. Its crop now drifts inside the card: a 5 % push toward the detail plus a short pan into the slack the
# crop leaves (6-47 % of a 4:3 / 2.35:1 photo), so the card's content moves against the card itself.
CARD_PUSH, CARD_PAN = 1.05, .05


def should_frame(w, h):
    aspect = w / max(1, h)
    return aspect > W / H * 1.03 and aspect > 1.2 and (h / H < FRAME_MAX_PX or aspect > FRAME_MIN_ASPECT)


def hairline(a, frac=.04, tol=8, step=25, bars=False):
    """Shave a flat border (a re-export's white / grey frame, thinner than detect_bars' 2 % floor or not black)
    off each side of a photo: on a framed card's rounded edge it reads as a sloppy outline. A border is a run of
    flat lines from the edge that ends in a jump of > `step` levels into the picture (flat sky doesn't).
    -> (top, bottom, left, right) lines to cut."""
    h, w = a.shape[:2]
    g = a.astype(np.float32).mean(axis=2)

    def flat(line):                          # 90 % of it at one level: a border a corner of the photo pokes into
        return np.mean(np.abs(line - np.median(line)) <= 1.5 * tol) >= .9

    def run(lines, m):
        n = 0
        while n < m and flat(lines[n]):
            n += 1
        if n == 0 or n >= m or abs(lines[:n].mean() - lines[n:n + 3].mean()) <= step:
            return 0
        # + up to 2 blend lines (JPEG / resize edge) between the border's level and the picture's: left on, they
        # draw a light hairline along the card's edge (door's brick photo: 232 after a 255 border, picture ~90)
        edge = lines[:n].mean()
        for _ in range(2):
            if n + 4 > len(lines):
                break
            v, pic = lines[n].mean(), lines[n + 1:n + 4].mean()
            if abs(v - pic) > step and min(edge, pic) <= v <= max(edge, pic):
                n += 1
            else:
                break
        return n
    my, mx = max(2, int(h * frac)), max(2, int(w * frac))
    t, b = run(g, my), run(g[::-1], my)
    l, r = run(g.T, mx), run(g.T[::-1], mx)
    if bars:                                 # process photos only (run 65): see notch()
        k = a.max(axis=2)
        t, b = max(t, notch(k, h)), max(b, notch(k[::-1], h))
        l, r = max(l, notch(k.T, w)), max(r, notch(k.T[::-1], w))
    return t, b, l, r


def notch(k, n, black=26, least=.06, deepest=.03, flat=3.5):
    """Lines to shave off one edge for a partial black bar along it (a video screenshot's letterbox poking in over part
    of the edge: sidinghd's brick photo showed it as a black notch on the detail card's corner, run 65). From the edge
    inward, a line counts while it holds a flat black run (a letterbox is one level, 0-20 incl. video black 16; shade on
    scenery has grain) of >= `least` of its length that stays where the edge line's run is; the bar must be at least half a percent deep and at most
    `deepest`, plus half a percent for its soft edge. k: (lines, length) channel max."""
    most = max(2, int(n * deepest))
    m, span = 0, None
    for line in k[:most + 1]:
        blk = np.r_[False, line < black, False]
        d = np.flatnonzero(np.diff(blk.astype(np.int8)))
        if not len(d):
            break
        i = int(np.argmax(d[1::2] - d[::2]))
        a, b = d[2 * i], d[2 * i + 1]
        if b - a < least * len(line) or float(np.std(line[a:b])) > flat:
            break
        if span is None:
            span = (a, b)
        elif min(b, span[1]) - max(a, span[0]) < .8 * (span[1] - span[0]):
            break                                     # it moved: an object's edge, not a bar
        m += 1
    if m < max(2, n * .005) or m > most:
        return 0
    return m + int(np.ceil(n * .005))


def trim_hairline(a, **kw):
    t, b, l, r = hairline(a, **kw)
    return a[t:a.shape[0] - b, l:a.shape[1] - r]


def card_geometry(w=None, h=None):
    """(x, y, cw, ch) of the card on the 1080x1920 canvas — the same for every source."""
    cw = W - 2 * CARD_MARGIN
    ch = int(round(cw / CARD_ASPECT / 2)) * 2
    x = (W - cw) // 2
    y = int(np.clip(round(CARD_CY * H - ch / 2), 0, H - ch))
    return x, y, cw, ch


def card_focus(frames):
    """(cx, cy) fractions to centre the card crop on: where the detail and (for a clip) the motion are — the
    wand, the spray, the line being cleaned — pulled 30 % back toward the middle so a crop never hugs an edge."""
    g = [cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY).astype(np.float32) for f in frames]
    e = np.zeros_like(g[0])
    for f in g:
        e += np.abs(cv2.Sobel(f, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(f, cv2.CV_32F, 0, 1))
    e /= max(1e-6, e.mean())
    if len(g) > 1:
        m = sum(np.abs(b - a) for a, b in zip(g, g[1:]))
        if m.mean() > .5:                                   # real motion: it outweighs texture
            e += 3 * m / m.mean()
    e = cv2.GaussianBlur(e, (0, 0), max(2, e.shape[1] / 40))

    def best(prof, win):
        if win >= len(prof):
            return .5
        c = np.convolve(prof, np.ones(win), "valid")
        return (int(np.argmax(c)) + win / 2) / len(prof)
    h, w = e.shape
    cx = best(e.sum(0), int(round(h * CARD_ASPECT))) if w / h > CARD_ASPECT else .5
    cy = best(e.sum(1), int(round(w / CARD_ASPECT))) if w / h < CARD_ASPECT else .5
    return .5 + .7 * (cx - .5), .5 + .7 * (cy - .5)


def card_crop(w, h, cx=.5, cy=.5):
    """(x0, y0, x1, y1) fractions of a w x h source that fill the card, centred near (cx, cy)."""
    if w / h > CARD_ASPECT:
        k = h * CARD_ASPECT / w
        x0 = float(np.clip(cx - k / 2, 0, 1 - k))
        return x0, 0.0, x0 + k, 1.0
    k = w / CARD_ASPECT / h
    y0 = float(np.clip(cy - k / 2, 0, 1 - k))
    return 0.0, y0, 1.0, y0 + k


def card_drift(w, h, focus=(.5, .5), push=CARD_PUSH, pan=CARD_PAN):
    """(start, end) crops for a framed photo: start = the still card crop (what posters / first frames show), end =
    1/push of it, moved toward the detail and up to `pan` of the photo into the side with more room left."""
    c0 = card_crop(w, h, *focus)
    kx, ky = (c0[2] - c0[0]) / push, (c0[3] - c0[1]) / push
    cx, cy = (c0[0] + c0[2]) / 2, (c0[1] + c0[3]) / 2
    cx += .5 * (focus[0] - cx)
    cy += .5 * (focus[1] - cy)

    def slide(c, lo, hi):                    # pan only along an axis that has real slack
        if 1 - (hi - lo) < .02:
            return c
        return c + (pan if 1 - hi >= lo else -pan)
    cx, cy = slide(cx, c0[0], c0[2]), slide(cy, c0[1], c0[3])
    cx, cy = float(np.clip(cx, kx / 2, 1 - kx / 2)), float(np.clip(cy, ky / 2, 1 - ky / 2))
    return tuple(c0), (cx - kx / 2, cy - ky / 2, cx + kx / 2, cy + ky / 2)


def drift_at(c0, c1, u):
    """crop at slot progress u (0..1): even pace with soft ends, never past the end crop"""
    u = float(np.clip(u, 0, 1))
    e = .5 * (u + u * u * (3 - 2 * u))
    return tuple(a + (b - a) * e for a, b in zip(c0, c1))


class Framer:
    """Composes one source frame (any size, landscape) into the framed 1080x1920 card frame."""

    def __init__(self, w, h, focus=(.5, .5)):
        self.x, self.y, self.cw, self.ch = card_geometry()
        self.crop = card_crop(w, h, *focus)
        m = np.zeros((H, W), np.float32)
        cv2.rectangle(m, (self.x + CARD_RADIUS, self.y), (self.x + self.cw - CARD_RADIUS, self.y + self.ch), 1, -1)
        cv2.rectangle(m, (self.x, self.y + CARD_RADIUS), (self.x + self.cw, self.y + self.ch - CARD_RADIUS), 1, -1)
        for cx in (self.x + CARD_RADIUS, self.x + self.cw - CARD_RADIUS):
            for cy in (self.y + CARD_RADIUS, self.y + self.ch - CARD_RADIUS):
                cv2.circle(m, (cx, cy), CARD_RADIUS, 1, -1, lineType=cv2.LINE_AA)
        m = cv2.GaussianBlur(m, (3, 3), 0)                   # anti-aliased corners
        self.mask = m[..., None]
        sh = cv2.GaussianBlur(np.roll(m, 14, axis=0), (0, 0), 26)   # soft drop shadow below the card
        self.shade = (1 - .5 * sh)[..., None]

    def __call__(self, f, crop=None):
        f = np.ascontiguousarray(f)
        h, w = f.shape[:2]
        # background: cover-scaled, blurred at low res (cheap, smooth), dimmed and a little desaturated
        s = max(135 / w, 240 / h)
        sm = cv2.resize(f, (max(135, round(w * s)), max(240, round(h * s))), interpolation=cv2.INTER_AREA)
        ox, oy = (sm.shape[1] - 135) // 2, (sm.shape[0] - 240) // 2
        sm = cv2.GaussianBlur(sm[oy:oy + 240, ox:ox + 135].astype(np.float32), (0, 0), 7)
        g = sm.mean(axis=2, keepdims=True)
        # (.7 / .42 before run 43: near-black around every card); white footage is held down, or it turns a flat mid-grey
        sm = (g + .9 * (sm - g)) * min(.55, 62 / max(float(g.mean()), 1))
        bg = cv2.resize(sm, (W, H), interpolation=cv2.INTER_CUBIC) * self.shade
        card = self.card(f, crop or self.crop)
        out = bg
        reg = out[self.y:self.y + self.ch, self.x:self.x + self.cw]
        mk = self.mask[self.y:self.y + self.ch, self.x:self.x + self.cw]
        out[self.y:self.y + self.ch, self.x:self.x + self.cw] = reg * (1 - mk) + card.astype(np.float32) * mk
        return np.clip(out, 0, 255).astype(np.uint8)

    def card(self, f, crop):
        """the crop (fractions, sub-pixel) resampled onto the card — sub-pixel so a slow drift doesn't step"""
        h, w = f.shape[:2]
        x0, y0, x1, y1 = crop
        sx, sy = (x1 - x0) * w / self.cw, (y1 - y0) * h / self.ch
        if sx > 1.05:                       # downscale: area-average first, then the exact sub-pixel crop
            g = 1 / sx
            f = cv2.resize(f, (max(1, round(w * g)), max(1, round(h * g))), interpolation=cv2.INTER_AREA)
            h, w = f.shape[:2]
            sx, sy = (x1 - x0) * w / self.cw, (y1 - y0) * h / self.ch
        M = np.float32([[sx, 0, x0 * w + .5 * sx - .5], [0, sy, y0 * h + .5 * sy - .5]])
        return cv2.warpAffine(f, M, (self.cw, self.ch), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REFLECT)

    def meta(self):
        return [round(self.x / W, 4), round(self.y / H, 4), round(self.cw / W, 4), round(self.ch / H, 4)]

    def src_px(self, w):
        """source pixels per card pixel across the crop"""
        return round(min(1.0, w * (self.crop[2] - self.crop[0]) / self.cw), 3)


# Landscape before/after keep a native-aspect copy (bars trimmed): the 9:16 mezzanine throws away ~60 % of a
# landscape frame's width and blows the rest up, and a stacked before/after (render: params["stacked"]) shows the
# whole picture as a card instead. Capped so a 4K photo doesn't cost memory for a ~1000 px card.
WIDE_MIN, WIDE_CAP = 1.15, 2160


def wide_size(w, h):
    g = min(1.0, WIDE_CAP / w)
    return [int(round(w * g / 2)) * 2, int(round(h * g / 2)) * 2]


def save_wide(a, out):
    from PIL import Image
    h, w = a.shape[:2]
    ww, wh = wide_size(w, h)
    b = a if (ww, wh) == (w, h) else cv2.resize(a, (ww, wh), interpolation=cv2.INTER_AREA)
    path = os.path.splitext(out)[0] + ".wide.png"
    Image.fromarray(np.ascontiguousarray(b)).save(path)
    return path, [b.shape[1], b.shape[0]]


# A process *photo* at phone resolution fills the screen, and had two faults (run 42; the test bank is all web-size, so
# it only ever showed the card path): it stood dead still for its whole slot (driveway: 3+ s of one frozen picture), and
# the 9:16 cut sat on the most *textured* strip, as for a clip with no motion to follow: gravel, leaves, suds. On the
# seven real work photos it cut off the surface cleaner, both nozzles, the squeegee hand and the wet wall. People aim at
# what they're doing, so the subject is near the middle, and it is the thing with the rare colour (steel, a white fan of
# spray, a blue disc). The shot is now a slow camera move over the photo that lands on the subject.
PAN_X, PAN_PUSH, PAN_OFF = (.08, .04), 1.06, .07   # travel before / past the subject (share of the width), push-in, max off centre


def _rare(a):
    """Rare-colour mass of a photo on a 240-wide grid (rows a multiple of BINS): where something other than the surface is."""
    h, w = a.shape[:2]
    ww, hh = 240, max(BINS, int(round(240 * h / w / BINS)) * BINS)
    lab = cv2.cvtColor(cv2.GaussianBlur(cv2.resize(a, (ww, hh), interpolation=cv2.INTER_AREA), (0, 0), 3),
                       cv2.COLOR_RGB2LAB).astype(np.float32)
    q = (lab / np.float32([32, 12, 12])).astype(int)
    _, inv, n = np.unique(q[..., 0] * 10000 + q[..., 1] * 100 + q[..., 2], return_inverse=True, return_counts=True)
    rare = np.clip(-np.log(n[inv].reshape(hh, ww) / (hh * ww)) - 1.5, 0, 4).astype(np.float32)
    return cv2.GaussianBlur(rare, (0, 0), 6) ** 2


def photo_subject(a):
    """(cx, profile): where the work is across a still photo (0..1), and how it spreads top to bottom (BINS floats, sum
    1, like activity_profile: the text plate stays off it)."""
    rare = _rare(a)
    hh, ww = rare.shape
    xs, ys = (np.arange(ww) + .5) / ww, (np.arange(hh) + .5) / hh
    m = rare * np.exp(-.5 * ((xs - .5) / .16) ** 2)[None]
    if m.sum() < 1e-3:                                 # one flat colour: the middle
        return .5, [1 / BINS] * BINS
    rows = m.reshape(BINS, -1).sum(1)
    col = (m * np.exp(-.5 * ((ys - .5) / .25) ** 2)[:, None]).sum(0)
    cx = float((col * xs).sum() / col.sum())
    rows = rows / rows.sum()
    who = people_rows(a)
    if who is not None:                                 # the crew is never a rare colour: half the weight is theirs
        rows = (1 - PEOPLE_SHARE) * rows + PEOPLE_SHARE * who
    return float(np.clip(cx, .5 - PAN_OFF, .5 + PAN_OFF)), [round(float(v), 4) for v in rows / rows.sum()]


# Run 47: people in a process photo (render/people.py). On the real windows set the washer's head and shoulders fill the top
# of step 2's photo; the rare-colour finder saw the blue bucket below him and put the method plate on his head.
PEOPLE_SHARE = .5


def people_rows(a):
    from people import rows
    return rows(a, BINS)


# Run 59: a template whose process section is one fixed slot (driveway: 4 s) held a single process photo for all of it: a
# slow 6 % push that reads as a still on a phone (drivehd: four identical frames on the 1 fps sheet). An editor with one
# photo cuts in on it halfway: wide, then close on the tool. The second shot is a crop of the same photo around its
# subject, sharp enough to fill the screen without upscaling much; never when a person is in it (a crop halves them).
DETAIL_SHARE = .62         # the detail shot shows this share of the photo's height (1.6x closer)
DETAIL_MIN_H = 1700        # px of photo in the detail's height: below this it would be blown up past ~1.1x
# Run 63: a close is only worth cutting to when the photo's subject is IN it. A set-up photo (sidingone: a ladder against
# the wall, sky, houses; no tool at work) spreads its rare colour over the whole picture, and the close landed on plain
# siding and a window. Share of the photo's rare-colour mass inside the crop over the crop's share of the area: the bank's
# tool photos hold 1.33 (surface cleaner) to 1.93 (spray), the ladder photo .87. Below DETAIL_CONC the wide is held.
DETAIL_CONC = 1.1


def photo_conc(a, cx, cy, share=DETAIL_SHARE):
    """How concentrated the photo's subject is in the share-sized crop centred at (cx, cy): 1 = no more than anywhere."""
    m = _rare(a)
    hh, ww = m.shape
    if m.sum() < 1e-3:
        return 0.0
    x0, y0 = int(round(np.clip(cx - share / 2, 0, 1 - share) * ww)), int(round(np.clip(cy - share / 2, 0, 1 - share) * hh))
    return float(m[y0:y0 + int(share * hh), x0:x0 + int(share * ww)].sum() / m.sum() / (share * share))


# Run 71: how many of a photo's pixels carry real detail. src_px counts pixels, so a photo that was blown up (saved big
# again after a forward, digital zoom, an upscaled screenshot) or missed focus passed as sharp and got close-ups of mush:
# the bank's *hd sets are 4-8x cubic upscales of web photos and roofhd's "Up close" showed blurred shingles. Measure: shrink
# the photo to a smaller long side and blow it back up; while that loses almost nothing (< REAL_TAU of what shrinking to
# REAL_BASE px loses) the photo has no detail at that scale. Content-normalised (a plain wall and a busy hedge both
# count against their own 160 px loss), unlike the Laplacian ratio run 60 tried (it ranked an upscaled roof sharper than
# web originals). Bank: every *hd photo -> .12-.35 (its source's size); web originals and downscales stay 1.0 (the first
# step down already loses >= .10: separation 2x+ either side of REAL_TAU). JPEG blocking only adds detail = errs sharp.
REAL_TAU = .05
REAL_BASE = 160
REAL_STEPS = (.75, .56, .42, .32, .24, .18, .13)


def real_share(rgb):
    """0..1: the share of the photo's long side that holds real detail (1 = sharp to the pixel). rgb uint8 (h, w, 3)
    or grey (h, w)."""
    g = (cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) if rgb.ndim == 3 else rgb).astype(np.float32)
    h, w = g.shape
    n0 = max(h, w)
    if n0 < 3 * REAL_BASE:
        return 1.0

    def loss(n):
        k = n / n0
        d = cv2.resize(g, (max(4, round(w * k)), max(4, round(h * k))), interpolation=cv2.INTER_AREA)
        return float(np.mean((g - cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)) ** 2))

    base = loss(REAL_BASE)
    if base < 1e-3:                       # a flat picture: nothing to measure
        return 1.0
    share = 1.0
    for f in REAL_STEPS:
        if f * n0 < 2 * REAL_BASE or loss(f * n0) >= REAL_TAU * base:
            break
        share = f
    return share


def photo_detail(src, out, share=DETAIL_SHARE, min_h=DETAIL_MIN_H, real=True):
    """A tighter crop (same aspect) of a process photo around its subject, saved to out -> (cx, cy) of its centre in the
    photo, or None: too small, someone is in it, or nothing in it to go closer to (DETAIL_CONC)."""
    from PIL import Image
    a = color.load_photo(src)
    h, w = a.shape[:2]
    ch, cw = int(h * share), int(w * share)
    if ch < min_h or (real and ch * real_share(a) < min_h):   # run 71: pixels that hold detail (NEXT #4d)
        return None
    try:
        import people
        if people.standing(people.people(a, min_score=people.TALL_SCORE), a.shape):
            return None
    except Exception:
        pass
    cx, prof = photo_subject(a)
    p = np.asarray(prof, np.float64)
    cy = float(((np.arange(len(p)) + .5) / len(p) * p).sum())
    tip = photo_tip(a)
    if tip is not None:                                 # the close is the nozzle and the fan opening from it
        sw, sh = cw / w, ch / h
        d = 1 if cx >= tip[0] else -1
        cx = tip[0] + d * (.5 - TIP_IN[0]) * sw
        cy = float(np.clip(cy, tip[1] - .15 * sh, tip[1] + .15 * sh))
    elif photo_conc(a, cx, cy, share) < DETAIL_CONC:     # no tool at work in the photo: nothing to cut in to
        return None
    x0 = int(np.clip(cx * w - cw / 2, 0, w - cw))
    y0 = int(np.clip(cy * h - ch / 2, 0, h - ch))
    Image.fromarray(np.ascontiguousarray(a[y0:y0 + ch, x0:x0 + cw])).save(out, quality=95)
    return round((x0 + cw / 2) / w, 3), round((y0 + ch / 2) / h, 3)


# Run 62: the nozzle on a spray photo. The rare-colour subject of a pressure-washer photo is the white spray fan, so the
# pan showed spray and reached the nozzle only in its last frames (roofone, door / fence step 2). Quick-connect nozzle
# tips are colour-coded (red 0, yellow 15, green 25, white 40, black soap) and small: on a muted photo the one compact
# vivid blob is the tip. Leaves, grass, sky, a blue surface cleaner are either many blobs or big ones, so nothing is found.
TIP_CHROMA, TIP_MIN_CHROMA = 38, 48       # Lab chroma: a pixel counts / the blob's mean must reach
TIP_AREA = (4e-4, 6e-3)                   # share of the photo the tip may cover
TIP_SCENE = .02                           # most of the photo vivid (sky, grass): no tip
TIP_IN = (.42, .2)                        # where the tip sits across the 9:16 window at the start / end of the pan


def photo_tip(a):
    """(x, y) of a colour-coded nozzle tip in a process photo (fractions), or None."""
    h, w = a.shape[:2]
    ww = 480
    hh = max(2, round(ww * h / w))
    lab = cv2.cvtColor(cv2.resize(a, (ww, hh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2LAB).astype(np.float32)
    ch = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    m = (ch > TIP_CHROMA).astype(np.uint8)
    if m.mean() > TIP_SCENE:
        return None
    n, lbl, st, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    found = []
    for i in range(1, n):
        ar = st[i, 4] / (ww * hh)
        if ar < 2e-4:                                    # specks: noise, a far leaf
            continue
        found.append((ar, float(ch[lbl == i].mean()), cen[i][0] / ww, cen[i][1] / hh))
    if len(found) != 1:                                  # none, or several (leaves, flowers, toys): no single tip
        return None
    ar, c, x, y = found[0]
    if not (TIP_AREA[0] <= ar <= TIP_AREA[1]) or c < TIP_MIN_CHROMA:
        return None
    return round(float(x), 3), round(float(y), 3)


def photo_pan(w, h, cx, tip=None):
    """(start, end) 9:16 crops (fractions) of a full-screen process photo: the move starts PAN_X[0] of the width to one
    side of the subject and settles PAN_X[1] past it, a touch closer, so the subject stays in frame all the way. It comes
    from the side with more picture; near the middle from the right (in the bank the tool reaches in from the left). An upright photo has little or no room sideways and mostly pushes in."""
    kw, kh = min(1.0, h * W / H / w), min(1.0, w * H / W / h)
    ew, eh = kw / PAN_PUSH, kh / PAN_PUSH
    if tip is not None:                                 # along the spray: tip in frame all the way, the fan opening ahead
        tx = tip[0]
        d = 1 if cx >= tx else -1
        sx = float(np.clip(tx + d * (.5 - TIP_IN[0]) * kw, kw / 2, 1 - kw / 2))
        ex = float(np.clip(tx + d * (.5 - TIP_IN[1]) * ew, ew / 2, 1 - ew / 2))
        return (sx - kw / 2, .5 - kh / 2, sx + kw / 2, .5 + kh / 2), (ex - ew / 2, .5 - eh / 2, ex + ew / 2, .5 + eh / 2)
    d = 1 if cx <= .53 else -1
    ex = float(np.clip(cx - d * PAN_X[1], ew / 2, 1 - ew / 2))
    sx = float(np.clip(cx + d * PAN_X[0], kw / 2, 1 - kw / 2))
    return (sx - kw / 2, .5 - kh / 2, sx + kw / 2, .5 + kh / 2), (ex - ew / 2, .5 - eh / 2, ex + ew / 2, .5 + eh / 2)


class Window:
    """One crop (fractions) of a photo filling the 1080x1920 canvas; same call as Framer, sub-pixel so a pan is smooth."""

    def __init__(self, *_):
        pass

    def __call__(self, f, crop):
        h, w = f.shape[:2]
        x0, y0, x1, y1 = crop
        sx, sy = (x1 - x0) * w / W, (y1 - y0) * h / H
        M = np.float32([[sx, 0, x0 * w + .5 * sx - .5], [0, sy, y0 * h + .5 * sy - .5]])
        return cv2.warpAffine(np.ascontiguousarray(f), M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REFLECT)


def ingest_image(src, out, fixed_x=None, fit=False):
    from PIL import Image
    im = a = color.load_photo(src)
    x0, y0, x1, y1 = detect_bars([a])
    a = a[y0:y1, x0:x1]
    framed = fit and fixed_x is None and should_frame(a.shape[1], a.shape[0])
    if not framed:
        # a before / after cut out of a side-by-side collage keeps a few px of its white divider (12 of the bank's 22
        # photos): a white line down the card's edge, and in the end card's after tile
        t_, b_, l_, r_ = hairline(a, bars=fit)
        x0, y0, x1, y1 = x0 + l_, y0 + t_, x1 - r_, y1 - b_
        a = a[t_:a.shape[0] - b_, l_:a.shape[1] - r_]
    h, w = a.shape[:2]
    if framed:
        a = trim_hairline(a, bars=fit)
        h, w = a.shape[:2]
        sm = cv2.resize(a, (360, max(2, round(360 * h / w))), interpolation=cv2.INTER_AREA)
        foc = card_focus([sm])
        fr = Framer(w, h, foc)
        Image.fromarray(fr(a)).save(out)
        # the trimmed photo itself, so the renderer can drift the crop inside the card (render.Clip card=)
        g = min(1.0, 2600 / w)
        src = a if g >= 1 else cv2.resize(a, (round(w * g), round(h * g)), interpolation=cv2.INTER_AREA)
        card_src = os.path.splitext(out)[0] + "_cardsrc.png"
        Image.fromarray(np.ascontiguousarray(src)).save(card_src)
        d0, d1 = card_drift(w, h, foc)
        sp = fr.src_px(w)
        return dict(kind="image", src_size=[w, h], crop=[int(x0), int(y0), int(x1), int(y1)], pan=None,
                    framed=fr.meta(), card_crop=[round(v, 4) for v in fr.crop], src_px=sp,
                    real_px=round(sp * real_share(a), 3), card_src=card_src, card_drift=[[round(v, 5) for v in d0], [round(v, 5) for v in d1]])
    if fit and fixed_x is None:                             # a process photo filling the screen: a slow move over it
        cx, prof = photo_subject(a)
        tip = photo_tip(a)
        c0, c1 = photo_pan(w, h, cx, tip)
        g = min(1.0, H * PAN_PUSH / (h * (c0[3] - c0[1])))     # 1:1 at the closest framing; never upscaled here
        src = a if g >= 1 else cv2.resize(a, (round(w * g), round(h * g)), interpolation=cv2.INTER_AREA)
        Image.fromarray(Window()(src, c1)).save(out)          # posters / measurements read where it lands
        card_src = os.path.splitext(out)[0] + "_cardsrc.png"
        Image.fromarray(np.ascontiguousarray(src)).save(card_src)
        return dict(kind="image", src_size=[w, h], crop=[int(x0), int(y0), int(x1), int(y1)], pan=None, tip=tip,
                    src_px=round(min(w / W, h / H), 3), real_px=round(min(w / W, h / H) * real_share(a), 3),
                    card_src=card_src, card_full=True,
                    card_drift=[[round(v, 5) for v in c0], [round(v, 5) for v in c1]],
                    activity=dict(profile=prof, cx=round(cx, 3), cy=.5, strength=0.0, still=True))
    wide = save_wide(a, out) if w > h * WIDE_MIN else None
    s = max(W / w, H / h)
    a = cv2.resize(a, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    # stills: centre on detail (no motion to follow)
    if a.shape[1] <= W + 2:
        cx = a.shape[1] / 2
    elif fixed_x is not None:                                   # a before/after photo pair: shared window
        cx = float(np.clip(fixed_x * a.shape[1], W / 2, a.shape[1] - W / 2))
    else:
        cx = saliency_track([a, a], W)[0]
    ox = int(np.clip(cx - W / 2, 0, a.shape[1] - W))
    oy = (a.shape[0] - H) // 2
    Image.fromarray(np.ascontiguousarray(a[oy:oy + H, ox:ox + W])).save(out)
    rs = real_share(im[y0:y1, x0:x1])           # the bar-cropped original (a is resized by now)
    meta = dict(kind="image", src_size=[w, h], crop=[int(x0), int(y0), int(x1), int(y1)], pan=None,
                src_px=round(min(w / W, h / H), 3), real_px=round(min(w / W, h / H) * rs, 3))
    if wide:
        meta.update(wide=wide[0], wide_size=wide[1])
    # close-ups of photos: the same framing at up to 2x, from the full-resolution original; only as far as it holds
    # real detail (run 71: a blown-up photo's extra pixels are mush)
    k = min(2.0, rs / s) if s < rs else 1.0
    if k >= 1.25:
        kw, kh = int(round(W * k / 2)) * 2, int(round(H * k / 2)) * 2
        orig = im[y0:y1, x0:x1]
        big = cv2.resize(orig, (max(kw, round(w * s * k)), max(kh, round(h * s * k))), interpolation=cv2.INTER_AREA)
        bx, by = int(round(ox * kw / W)), int(round(oy * kh / H))
        bx, by = min(bx, big.shape[1] - kw), min(by, big.shape[0] - kh)
        det = os.path.splitext(out)[0] + ".detail.png"
        Image.fromarray(np.ascontiguousarray(big[by:by + kh, bx:bx + kw])).save(det)
        meta.update(detail=det, detail_k=round(kw / W, 4))
    return meta


CLIP_SHARE_AT = (.2, .5, .8)     # where in the (used part of the) clip real_share is read: the sharpest of 3 counts
# Video encoders smooth low-contrast texture (concrete, siding) at any resolution: an honest 1080p clip at crf 20 reads
# .42-.56 (the placeholder pavers), the same as a 3x upscale. Only a clear loss (<= .32: 3x+ blown up, or out of
# focus) counts; above it a clip is taken as whole. Bank: sidingvid4k .18 counts, sidingvid 720p .56 doesn't.
CLIP_SOFT = .32


def clip_share(src, pre, duration, max_seconds=None):
    """real_share of a clip (run 72, NEXT #5a): read on 3 full-size frames (after the bar crop), the sharpest wins, so
    one frame of motion blur doesn't make an honest clip soft. A 720p export re-saved at 4K, digital zoom, or a clip
    that is out of focus reads low (bank sidingvid4k: a ~700 px photo filmed at 3840 -> .18). Above CLIP_SOFT -> 1.0."""
    d = min(duration or 0, max_seconds or 1e9) or 1.0
    best = 0.0
    for f in CLIP_SHARE_AT:
        cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{d * f:.3f}", "-i", src, "-frames:v", "1"]
        if pre:
            cmd += ["-vf", ",".join(color.last(list(pre)))]
        cmd += ["-f", "image2pipe", "-vcodec", "png", "-"]
        b = subprocess.run(cmd, capture_output=True).stdout
        a = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_GRAYSCALE) if b else None
        if a is not None:
            best = max(best, real_share(a))
        if best >= 1.0:
            break
    best = best or 1.0
    return best if best <= CLIP_SOFT else 1.0


def _real(meta, share):
    meta["real_px"] = round(meta["src_px"] * share, 3)
    return meta


def ingest_video(src, out, max_seconds=None, fixed_x=None, fit=False):
    """fixed_x: for a landscape clip, hold the 9:16 window still with its centre at this fraction of the (bar-
    cropped) width instead of following the action (before/after: see `pair_window`)."""
    info = probe(src)
    vf = input_vf(info)
    # pass 1 (low res): bars + saliency
    pw = 360
    ph = max(2, int(round(pw * info["height"] / max(1, info["width"]) / 2)) * 2)
    lo = list(decode(src, vf, pw, ph, fps=10, limit=max_seconds))
    if not lo:
        raise ValueError(f"no frames decoded from {src}")
    step = max(1, len(lo) // 12)
    bx0, by0, bx1, by1 = detect_bars(lo[::step])
    sx = info["width"] / pw
    sy = info["height"] / ph
    cx0, cy0 = int(bx0 * sx) // 2 * 2, int(by0 * sy) // 2 * 2
    cw, ch = int((bx1 - bx0) * sx) // 2 * 2, int((by1 - by0) * sy) // 2 * 2
    cropped = (cx0, cy0, cw, ch) != (0, 0, info["width"] // 2 * 2, info["height"] // 2 * 2)
    pre = vf + ([f"crop={cw}:{ch}:{cx0}:{cy0}"] if cropped else [])
    aspect = cw / max(1, ch)
    # source pixels per output pixel after the crop (below ~0.55 the reel looks visibly soft)
    src_px = ch / H if aspect > W / H * 1.03 else min(cw / W, ch / H)
    meta = dict(kind="video", hdr=info["hdr"], trc=info["trc"], rotation=info["rotation"], src_px=round(src_px, 3),
                src_size=[info["width"], info["height"]], crop=[cx0, cy0, cw, ch] if cropped else None,
                duration=info["duration"])
    share = clip_share(src, pre, info["duration"], max_seconds)
    if aspect <= W / H * 1.03:
        # portrait (or close): plain cover-scale
        frames = decode(src, pre + [f"scale={W}:{H}:force_original_aspect_ratio=increase", f"crop={W}:{H}"],
                        W, H, limit=max_seconds)
        meta["pan"] = None
        meta["vf_pre"] = pre        # lets the renderer re-decode the original sharper for close-ups
        meta["frames"] = encode(frames, out)
        return _real(meta, share)
    if fit and fixed_x is None and should_frame(cw, ch):
        # low-res / very wide process shot: the whole clip as a card (see Framer)
        lo_c = [np.ascontiguousarray(f[by0:by1, bx0:bx1]) for f in lo[::max(1, len(lo) // 16)]]
        fr = Framer(cw, ch, card_focus(lo_c))
        dw = min(cw, int(fr.cw / (fr.crop[2] - fr.crop[0])) + 2) // 2 * 2   # just big enough for a sharp card
        dh = int(round(dw * ch / cw / 2)) * 2
        meta.update(pan=None, framed=fr.meta(), card_crop=[round(v, 4) for v in fr.crop], src_px=fr.src_px(cw))
        meta["frames"] = encode((fr(f) for f in decode(src, pre, dw, dh, limit=max_seconds)), out)
        return _real(meta, share)
    # landscape: scale to full height, follow the action horizontally
    if aspect > WIDE_MIN:              # the whole frame, re-decoded from the original if a stacked reveal wants it
        meta.update(wide_pre=pre, wide_size=wide_size(cw, ch))
    sw = int(round(H * aspect / 2)) * 2
    lo_c = [f[by0:by1, bx0:bx1] for f in lo]
    if fixed_x is None:
        track_lo = saliency_track(lo_c, W / sw * lo_c[0].shape[1], fps=10)
    else:
        wl, half = lo_c[0].shape[1], W / sw * lo_c[0].shape[1] / 2
        track_lo = np.full(len(lo_c), float(np.clip(fixed_x * wl, half, wl - half)))
    t_lo = np.arange(len(track_lo)) / 10
    scale = sw / lo_c[0].shape[1]

    def gen():
        for i, f in enumerate(decode(src, pre, sw, H, limit=max_seconds)):
            cx = float(np.interp(i / FPS, t_lo, track_lo)) * scale
            x = int(np.clip(round(cx - W / 2), 0, sw - W))
            yield f[:, x:x + W]

    meta["pan"] = [round(float(x * scale), 1) for x in track_lo[::5]]
    meta["held"] = fixed_x is not None
    meta["frames"] = encode(gen(), out)
    return _real(meta, share)


BINS = 24


def activity_profile(mezz, fps=10):
    """Where the action is in the finished 9:16 frame: motion energy per horizontal band.

    Returns BINS floats (top->bottom, sum 1) plus the motion centroid (x, y in 0..1).
    Templates use it to keep text off the subject (the nozzle, the spray, the swath).
    Low-motion clips fall back to a flat profile (=no preference)."""
    fr = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32) for f in decode(mezz, [], 135, 240, fps=fps)]
    if len(fr) < 3:
        return None
    e = np.zeros((240, 135), np.float32)
    for a, b in zip(fr, fr[1:]):
        e += cv2.GaussianBlur(np.abs(b - a), (0, 0), 2)
    e = np.maximum(e - np.percentile(e, 50), 0)           # ignore sensor noise / gentle handheld drift
    tot = float(e.sum())
    if tot < 1e-3:
        return dict(profile=[1 / BINS] * BINS, cx=.5, cy=.5, strength=0.0)
    rows = e.sum(1)
    prof = rows.reshape(BINS, -1).sum(1) / tot
    ys, xs = np.mgrid[0:240, 0:135]
    return dict(profile=[round(float(p), 4) for p in prof],
                cx=round(float((e * xs).sum() / tot / 135), 3), cy=round(float((e * ys).sum() / tot / 240), 3),
                strength=round(float(tot / len(fr) / (240 * 135)), 3))


def quality_warnings(meta, sample):
    """Plain-English re-shoot hints for the crew. sample: a few RGB frames of the source."""
    w = []
    if meta.get("src_px") is not None and meta["src_px"] < .55:
        w.append(dict(code="low_res", message="This clip is low resolution and will look soft. "
                      "Film in 1080p or 4K."))
    elif meta.get("real_px") is not None and meta["real_px"] < .55 and meta.get("kind") == "video":
        w.append(dict(code="soft_clip", message="This clip is soft (out of focus, zoomed in, or a lower-resolution "
                      "copy) and will look blurry on a phone. Send the original from the camera, filmed without zoom."))
    elif meta.get("real_px") is not None and meta["real_px"] < .55:
        w.append(dict(code="soft_photo", message="This photo is soft (out of focus, zoomed in, or a resized copy) "
                      "and will look blurry on a phone. Send the original from the camera: tap the surface to focus, "
                      "and don't zoom."))
    luma = float(np.mean([cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).mean() for f in sample]))
    if luma < 45:
        w.append(dict(code="too_dark", message="This clip is very dark. Film in daylight or turn on more light."))
    elif luma > 225:
        w.append(dict(code="overexposed", message="This clip is washed out. Tap the surface on screen to set exposure."))
    if meta.get("pan") is not None:
        how = "framed it on the surface" if meta.get("held") else "followed the action"
        w.append(dict(code="landscape", message=f"Filmed sideways: we cropped it to vertical and {how}. "
                      "Hold the phone upright next time to keep the whole shot."))
    elif meta.get("framed"):
        w.append(dict(code="landscape", message="Filmed sideways: the reel shows the whole shot as a card so it "
                      "stays sharp. Hold the phone upright next time to fill the screen."))
    return w


def scenery(rgb, shade=False):
    """0..1 per pixel: plants (green) or open sky (bright blue) — never what was cleaned, yet usually the most
    detailed or brightest thing in an exterior shot (real photos: windows and close-ups landed on lawn and
    shrubs). rgb uint8 (h, w, 3).
    shade=True (clean 'after' frames only) also counts dark olive as plants: lawn in shade is barely green
    (real fence pair: Lab a 122, b 143, L 55) and the after half of the end card framed it instead of the fence.
    Not for 'before' frames: moss and algae — the dirt being cleaned — are dark olive too."""
    lab = cv2.GaussianBlur(cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2LAB).astype(np.float32), (0, 0), 2)
    veg = np.clip((128 - lab[..., 1] - 6) / 10, 0, 1)
    sky = np.clip((128 - lab[..., 2] - 8) / 12, 0, 1) * np.clip((lab[..., 0] - 150) / 40, 0, 1)
    out = np.maximum(veg, sky)
    if shade:
        olive = (np.clip((128 - lab[..., 1] - 2) / 4, 0, 1) * np.clip((lab[..., 2] - 134) / 6, 0, 1)
                 * np.clip((125 - lab[..., 0]) / 25, 0, 1))
        out = np.maximum(out, olive)
    return out


def _still(src, max_seconds=None, pw=360, n=7):
    """(gray float32 (h, pw), aspect) of a landscape video's picture, bars cut off: the per-pixel median of n frames
    spread over the clip, so passing things (spray, a swinging boom, a walking crew member) mostly drop out.
    None for portrait footage."""
    if src.lower().endswith(IMAGE_EXT):                         # a photo: its own still, nothing moves
        a = color.load_photo(src)
        x0, y0, x1, y1 = detect_bars([a])
        a = a[y0:y1, x0:x1]
        if a.shape[1] / max(1, a.shape[0]) <= W / H * 1.03:
            return None
        sm = cv2.resize(a, (pw, max(2, round(pw * a.shape[0] / a.shape[1]))), interpolation=cv2.INTER_AREA)
        g = cv2.cvtColor(sm, cv2.COLOR_RGB2GRAY).astype(np.float32)
        _still.motion = np.zeros_like(g)
        _still.scenery = scenery(sm)
        return g, a.shape[1] / a.shape[0]
    info = probe(src)
    if not info["width"] or info["width"] / max(1, info["height"]) <= W / H * 1.03:
        return None
    ph = max(2, int(round(pw * info["height"] / info["width"] / 2)) * 2)
    lo = list(decode(src, input_vf(info), pw, ph, fps=4, limit=max_seconds))
    if not lo:
        return None
    x0, y0, x1, y1 = detect_bars(lo[::max(1, len(lo) // 12)])
    if (x1 - x0) / max(1, y1 - y0) <= W / H * 1.03:
        return None
    pick = lo[::max(1, len(lo) // n)][:n]
    st = np.stack([cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY) for f in pick]).astype(np.float32)
    _still.motion = np.abs(st - np.median(st, 0)).mean(0)     # how much each pixel moves over the clip
    _still.scenery = scenery(np.median(np.stack([f[y0:y1, x0:x1] for f in pick]), 0).astype(np.uint8))
    return np.median(st, 0).astype(np.float32), (x1 - x0) / (y1 - y0)


def still_window(src, max_seconds=None):
    """Window centre (fraction of the width) for a landscape before/after that couldn't be paired: hold still on
    the surface (texture in the median frame) away from what moves (the machine, the crew), slightly centred.
    None for portrait footage."""
    s = _still(src, max_seconds)
    if s is None:
        return None
    g, asp = s
    h, w = g.shape
    mot = cv2.GaussianBlur(_still.motion, (0, 0), 3)
    scen = _still.scenery
    tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 1), cv2.CV_32F)), (0, 0), 3)
    k = max(2, int(round(w * (W / H) / asp)))
    box = lambda v: np.convolve(v.sum(0), np.ones(k), "valid")
    T, Mo = box(tex * (1 - scen)), box(mot)
    xs = (np.arange(len(T)) + k / 2) / w
    score = (T / (T.max() + 1e-6)) * (1 - Mo / (Mo.max() + 1e-6)) ** 2 * (1 - .3 * np.abs(xs - .5) * 2)
    return float(xs[int(np.argmax(score))])


def _orient(g, q=1):
    """(cos 2θ, sin 2θ, weight) of the edges of g at 1/q scale: orientation only (a clean-up can flip an edge's
    contrast) and a saturating weight, so a few very strong edges (a bright boom, a black window) can't outvote
    the many ordinary ones of the wall."""
    if q > 1:
        g = cv2.resize(g, (g.shape[1] // q, g.shape[0] // q), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(g, (0, 0), 1.2)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    m = np.hypot(gx, gy)
    th = np.arctan2(gy, gx)
    w = np.clip(m / (np.percentile(m, 70) + 1e-6), 0, 1)
    return np.cos(2 * th) * w, np.sin(2 * th) * w, w


SCALES = (.86, .9, .94, 1.0, 1.06, 1.11, 1.17)   # after vs before: one or two steps closer / further back


def _offset(gb, ga, max_x=.35, max_y=.25, scales=SCALES):
    """Camera offset of the after view against the before: (s, dx, dy) with after content at pixel x (of `ga`, its own
    size) sitting at s*x - dx in before (px of gb), by brute-force orientation agreement on a quarter-size grid
    refined at full size; None when no offset makes the edges agree. Phase correlation locked onto the lift's boom
    (the strongest, most coherent edges in frame) instead of the wall.
    The scale matters: a crew back on site stands a step closer or further (the first real same-spot pair, a house
    wash from ppressurewash, is 10 % closer and 20 % to the side); translation alone put the two 9:16 windows on
    different windows of the wall and the pair then failed alignment (shift .21 > .12). Another scale has to beat
    1.0 by 6 % so that a same-distance pair never trades its exact offset for a near miss."""
    def score(B, A, dx, dy):
        hb, wb = B[0].shape
        ha, wa = A[0].shape
        x0, x1 = max(0, -dx), min(wb, wa - dx)               # overlap in before coords (A at x -> x - dx)
        y0, y1 = max(0, -dy), min(hb, ha - dy)
        if x1 - x0 < wb * .4 or y1 - y0 < hb * .5:
            return -1
        sb = lambda a: a[y0:y1, x0:x1]
        sa = lambda a: a[y0 + dy:y1 + dy, x0 + dx:x1 + dx]
        num = (sb(B[0]) * sa(A[0]) + sb(B[1]) * sa(A[1])).sum()
        return float(num / (np.sqrt((sb(B[2]) ** 2).sum() * (sa(A[2]) ** 2).sum()) + 1e-6))
    q = 4
    Bq = _orient(gb, q)
    h, w = Bq[0].shape
    found = []
    for sc in scales:
        gs = cv2.resize(ga, (max(8, round(ga.shape[1] * sc)), max(8, round(ga.shape[0] * sc))), interpolation=cv2.INTER_AREA)
        Aq = _orient(gs, q)
        cx, cy = (Aq[0].shape[1] - w) // 2, (Aq[0].shape[0] - h) // 2      # search around "centres line up"
        best = max(((score(Bq, Aq, dx, dy), dx, dy)
                    for dx in range(cx - int(w * max_x), cx + int(w * max_x) + 1)
                    for dy in range(cy - int(h * max_y), cy + int(h * max_y) + 1)), key=lambda c: c[0])
        found.append((best[0] * (1 if sc == 1.0 else 1 / 1.06), sc, gs, best))
    _, sc, gs, best = max(found, key=lambda f: f[0])
    if best[0] < .15:
        return None
    B1, A1 = _orient(gb), _orient(gs)
    _offset.score, dx, dy = max(((score(B1, A1, best[1] * q + i, best[2] * q + j), best[1] * q + i, best[2] * q + j)
                                 for i in range(-q, q + 1) for j in range(-q, q + 1)), key=lambda c: c[0])
    return float(sc), float(dx), float(dy)


def _small(still, pw=360):
    """A _still taken at a larger width, brought down to the analysis width (g, motion, scenery)."""
    g, asp = still
    m, s = _still.motion, _still.scenery
    if g.shape[1] == pw:
        return (g, asp), m, s
    size = (pw, max(2, round(pw * g.shape[0] / g.shape[1])))
    r = lambda a: cv2.resize(np.asarray(a, np.float32), size, interpolation=cv2.INTER_AREA)
    return (r(g), asp), r(m), r(s)


def _sift_homography(gb, ga, k=2.0, min_inliers=40):
    """after -> before homography between two landscape stills (SIFT + ratio test + RANSAC on the large stills),
    returned in analysis px (stills / k). None unless it is well supported and mild: a step to the side, not a
    different wall (local scale .4-2.5x everywhere; whether the split may use it is align.plan_alignment's call)."""
    u8 = lambda g: np.clip(g, 0, 255).astype(np.uint8)
    sift = cv2.SIFT_create(4000)
    kb, db = sift.detectAndCompute(u8(gb), None)
    ka, da = sift.detectAndCompute(u8(ga), None)
    if db is None or da is None or len(kb) < min_inliers or len(ka) < min_inliers:
        return None
    good = [m for m, n in (p for p in cv2.BFMatcher().knnMatch(da, db, k=2) if len(p) == 2) if m.distance < .75 * n.distance]
    if len(good) < min_inliers:
        return None
    cv2.setRNGSeed(0)
    Hb, inl = cv2.findHomography(np.float32([ka[m.queryIdx].pt for m in good]),
                                 np.float32([kb[m.trainIdx].pt for m in good]), cv2.RANSAC, 3.0 * k / 2)
    if Hb is None or inl is None or int(inl.sum()) < min_inliers or inl.mean() < .3:
        return None
    S = np.diag([1 / k, 1 / k, 1.0])
    Hs = S @ Hb @ np.linalg.inv(S)
    Hs /= Hs[2, 2]
    h, w = ga.shape[0] / k, ga.shape[1] / k
    for x in (0, w / 2, w):
        for y in (0, h / 2, h):
            d = Hs[2] @ (x, y, 1)
            if d <= 0:
                return None
            u = Hs[:2] @ (x, y, 1) / d
            J = (Hs[:2, :2] - np.outer(u, Hs[2, :2])) / d
            sv = np.linalg.svd(J, compute_uv=False)
            if sv[0] > 2.5 or sv[1] < .4:
                return None
    return Hs


def _agreement(gb, ga_w, valid):
    """Edge-direction agreement of the before and a warped after over their overlap (0..1)."""
    b1, a1 = cv2.GaussianBlur(gb, (0, 0), 1.5), cv2.GaussianBlur(ga_w, (0, 0), 1.5)
    bx, by = cv2.Sobel(b1, cv2.CV_32F, 1, 0), cv2.Sobel(b1, cv2.CV_32F, 0, 1)
    ax, ay = cv2.Sobel(a1, cv2.CV_32F, 1, 0), cv2.Sobel(a1, cv2.CV_32F, 0, 1)
    num = ((bx * ax + by * ay) * valid).sum()
    return float(num / ((np.hypot(bx, by) * np.hypot(ax, ay) * valid).sum() + 1e-6))


H_BETTER = .05     # edge agreement a homography must add over the camera offset to place the window instead


def pair_window(before_src, after_src, max_seconds=None):
    """One 9:16 window for a landscape before/after pair: (xb, xa) window centres as fractions of each clip's width (video or photo),
    or None (not both landscape video, or nothing lines up).

    Following the action is right for process clips but wrong here: the reveal needs the SAME piece of surface in
    both, and the biggest mover in a cleaning job is the machine (a lift's boom, a truck, the crew), so two
    independent action crops framed the boom twice in two places and the split sliced it. The window sits where
    the two visits show the same structure (gradient directions agree once the camera offset is taken out: a
    cleaned wall keeps its window lines, a boom that moved doesn't) and, among those, where the clean-up shows."""
    K = 2                                                        # stills at 2x the analysis width: enough SIFT
    sb = _still(before_src, max_seconds, pw=360 * K)             # matches for a perspective pair (siding: 33 -> 164)
    if sb is None:
        return None
    gbL = sb[0]
    sb, mb, scb = _small(sb)
    sa = _still(after_src, max_seconds, pw=360 * K)
    if sa is None:
        return None
    gaL = sa[0]
    sa, mo_a, _ = _small(sa)
    (gb, ab), (ga, aa) = sb, sa
    h, w = gb.shape
    blur = lambda g, k: cv2.GaussianBlur(g, (0, 0), k)
    warp = lambda img, M, **kw: (cv2.warpPerspective if np.shape(M) == (3, 3) else cv2.warpAffine)(img, M, (w, h), **kw)
    ones = np.ones_like(ga)
    off = _offset(gb, ga)                                        # ga at its own aspect (no squash to the before's)
    M = None
    if off is not None:
        sc, dx, dy = off
        M = np.float32([[sc, 0, -dx], [0, sc, -dy]])             # after content -> before coordinates
    # a step to the side is a perspective change: the offset still finds the wall but slides the window to wherever
    # its error is smallest (synthetic step aside of the real siding pair: a different stretch of wall, which then
    # failed alignment). A homography of the stills places the window on the same surface and maps it exactly.
    Hs = _sift_homography(gbL, gaL, K)
    if Hs is not None:
        ag_h = _agreement(gb, warp(ga, Hs, borderMode=cv2.BORDER_REPLICATE), warp(ones, Hs) > .5)
        ag_m = _agreement(gb, warp(ga, M, borderMode=cv2.BORDER_REPLICATE), warp(ones, M) > .5) if M is not None else 0
        if os.environ.get("ALIGN_DEBUG"):
            print("pair window H", round(ag_h, 3), "offset", round(ag_m, 3))
        if ag_h > ag_m + H_BETTER:
            M = Hs
    if M is None:
        return None
    ga_w = warp(ga, M, borderMode=cv2.BORDER_REPLICATE)
    valid = warp(ones, M) > .5
    b1, a1 = blur(gb, 1.5), blur(ga_w, 1.5)
    bx, by = cv2.Sobel(b1, cv2.CV_32F, 1, 0), cv2.Sobel(b1, cv2.CV_32F, 0, 1)
    ax, ay = cv2.Sobel(a1, cv2.CV_32F, 1, 0), cv2.Sobel(a1, cv2.CV_32F, 0, 1)
    num = (bx * ax + by * ay) * valid
    den = np.hypot(bx, by) * np.hypot(ax, ay) * valid
    chg = blur(np.abs(blur(gb, 4) - blur(ga_w, 4)), 2) * valid
    k = max(2, int(round(w * (W / H) / ab)))                    # window width in these columns
    box = lambda v: np.convolve(v.sum(0), np.ones(k), "valid")
    N, D, C = box(num), box(den), box(chg)
    agree = np.clip(N / (D + 1e-6), 0, 1)
    xs = (np.arange(len(N)) + k / 2) / w
    # what moves during either clip (the bucket, the spray, the crew) is never the before/after's subject
    ma = warp(mo_a, M)
    Mo = box(cv2.GaussianBlur(mb + ma, (0, 0), 3))
    calm = (1 - Mo / (Mo.max() + 1e-6)) ** 2 if Mo.max() > 1e-3 * h * k else 1
    # lawn and sky agree perfectly between visits and change a little with the light: not the job
    S = box(cv2.resize(scb, (w, h))) / (h * k)
    score = agree * (.5 + .5 * C / (C.max() + 1e-6)) * calm * (1 - .8 * S) * (1 - .3 * np.abs(xs - .5) * 2)
    if np.shape(M) == (3, 3):
        # perspective: one side of the after is closer than the other. The split can only line up a window where
        # the two visits are near the same scale (align caps magnification at 1.3x): real siding pair, the far left
        # window ~.93x, the big centre window ~.86x and past the cap. Relative to the best spot, so a uniform step
        # closer changes nothing.
        Mi = np.linalg.inv(M)
        def lscale(x):
            p = Mi @ (x * w, h / 2, 1)
            u = p[:2] / p[2]
            J = (M[:2, :2] - np.outer(M[:2] @ (*u, 1) / (M[2] @ (*u, 1)), M[2, :2])) / (M[2] @ (*u, 1))
            return np.log(np.sqrt(abs(np.linalg.det(J))))
        L2 = np.array([lscale(x) for x in xs]) ** 2
        score = score * np.exp(-(L2 - L2.min()) / .004)
    i = int(np.argmax(score))
    if agree[i] < .15:
        return None
    xb = float(xs[i])
    Mi = np.linalg.inv(M if np.shape(M) == (3, 3) else np.vstack([M, [0, 0, 1]]))   # before -> after
    p = Mi @ (xb * w, h / 2, 1)                                  # the window's centre, seen from the after
    return xb, float(np.clip(p[0] / p[2] / ga.shape[1], 0, 1))


FOOT_H = 480          # analysis height for footprint_window (both pictures brought to it)
FOOT_MIN = .2         # edge agreement the portrait view must reach where it is placed (another wall: ~.1)
FOOT_INSIDE = .85     # share of the portrait view that must lie inside the landscape picture


def _upright_still(src, max_seconds=None, ph=FOOT_H, n=7):
    """Grey float32 (ph, w) still of a PORTRAIT photo / clip (median of n frames for a clip); None if landscape."""
    if src.lower().endswith(IMAGE_EXT):
        a = color.load_photo(src)
        x0, y0, x1, y1 = detect_bars([a])
        a = a[y0:y1, x0:x1]
        if a.shape[1] / max(1, a.shape[0]) > W / H * 1.03:
            return None
        sm = cv2.resize(a, (max(8, round(ph * a.shape[1] / a.shape[0])), ph), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(sm, cv2.COLOR_RGB2GRAY).astype(np.float32)
    info = probe(src)
    if not info["width"] or info["width"] / max(1, info["height"]) > W / H * 1.03:
        return None
    pw = max(8, int(round(ph * info["width"] / info["height"] / 2)) * 2)
    lo = list(decode(src, input_vf(info), pw, ph, fps=4, limit=max_seconds))
    if not lo:
        return None
    pick = lo[::max(1, len(lo) // n)][:n]
    return np.median(np.stack([cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in pick]), 0).astype(np.float32)


def footprint_window(before_src, after_src, max_seconds=None):
    """A landscape picture paired with a portrait one: (xb, xa) with the landscape side's 9:16 window centre (fraction
    of its width) where the portrait view was taken, and None for the portrait side. None when both are landscape
    (pair_window's job), both portrait, or the portrait view isn't found in the other picture.

    The commonest case: the before is a photo from the camera roll (taken sideways), the after is filmed with the Film
    button lined up on the before's ghost. The ghost is the before drawn cover-fit, so the after is that picture's
    middle 9:16 give or take the crew's aim: find it (orientation agreement, a step closer or back allowed, as in
    _offset) and put the landscape window on it. Without this the window was picked off the crew (.38 on the real
    windows pair, the ghost's .50) and a lined-up pair came out "not lined up"."""
    land, port, flip = before_src, after_src, False
    s = _still(land, max_seconds, pw=360)
    if s is None:
        land, port, flip = after_src, before_src, True
        s = _still(land, max_seconds, pw=360)
        if s is None:
            return None
    gp = _upright_still(port, max_seconds)
    if gp is None:
        return None
    g = s[0]
    gl = cv2.resize(g, (max(8, round(g.shape[1] * FOOT_H / g.shape[0])), FOOT_H), interpolation=cv2.INTER_AREA)
    hb, wb = gl.shape

    def score(B, A, dx, dy):                                     # A's pixel (x, y) sits at (x + dx, y + dy) in B
        ha, wa = A[0].shape
        hq, wq = B[0].shape
        x0, x1, y0, y1 = max(0, dx), min(wq, dx + wa), max(0, dy), min(hq, dy + ha)
        if x1 <= x0 or y1 <= y0 or (x1 - x0) * (y1 - y0) < FOOT_INSIDE * wa * ha:
            return -1
        sb = lambda a: a[y0:y1, x0:x1]
        sa = lambda a: a[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
        num = (sb(B[0]) * sa(A[0]) + sb(B[1]) * sa(A[1])).sum()
        return float(num / (np.sqrt((sb(B[2]) ** 2).sum() * (sa(A[2]) ** 2).sum()) + 1e-6))

    q = 4
    Bq = _orient(gl, q)
    hq, wq = Bq[0].shape
    found = []
    for sc in SCALES:
        gs = cv2.resize(gp, (max(8, round(gp.shape[1] * hb / gp.shape[0] * sc)), max(8, round(hb * sc))),
                        interpolation=cv2.INTER_AREA)
        Aq = _orient(gs, q)
        ha, wa = Aq[0].shape
        cy = (hq - ha) // 2
        best = max(((score(Bq, Aq, dx, dy), dx, dy) for dx in range(-wa // 8, wq - wa + wa // 8 + 1)
                    for dy in range(cy - hq // 6, cy + hq // 6 + 1)), key=lambda c: c[0])
        found.append((best[0] * (1 if sc == 1.0 else 1 / 1.06), sc, gs, best))   # same bias to 1.0 as _offset
    _, sc, gs, best = max(found, key=lambda f: f[0])
    if best[0] < FOOT_MIN * .75:
        return None
    B1, A1 = _orient(gl), _orient(gs)
    got, dx, dy = max(((score(B1, A1, best[1] * q + i, best[2] * q + j), best[1] * q + i, best[2] * q + j)
                       for i in range(-q, q + 1) for j in range(-q, q + 1)), key=lambda c: c[0])
    if os.environ.get("ALIGN_DEBUG"):
        print("footprint window", round(got, 3), "scale", sc)
    if got < FOOT_MIN:
        return None
    x = float(np.clip((dx + gs.shape[1] / 2) / wb, 0, 1))
    return (None, x) if flip else (x, None)


def ingest(src, out, max_seconds=None, fixed_x=None, fit=False):
    """fit: a process shot (action*) — low-res / very wide landscape is framed whole instead of pan-cropped."""
    if src.lower().endswith(IMAGE_EXT):
        meta = ingest_image(src, out, fixed_x, fit)
        sample = [cv2.cvtColor(cv2.imread(out), cv2.COLOR_BGR2RGB)]
    else:
        meta = ingest_video(src, out, max_seconds, fixed_x, fit)
        meta["activity"] = activity_profile(out)
        if meta["activity"]:                            # run 47: someone holding still (a washer on a rope) isn't motion
            mid = list(decode(out, [], 270, 480, fps=1))
            if mid:
                from people import fold
                meta["activity"]["profile"] = fold(meta["activity"]["profile"], mid[len(mid) // 2], PEOPLE_SHARE)
        sample = list(decode(out, [], 135, 240, fps=2))[:8]
    meta["warnings"] = quality_warnings(meta, sample)
    return meta


if __name__ == "__main__":
    print(json.dumps(ingest(sys.argv[1], sys.argv[2]), indent=1))
