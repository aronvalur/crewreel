"""Which seconds of a clip the reel uses.

A template reads 4-6 s of a clip, always from its first frame. But a crew's clip is 15-60 s: the phone comes up, they walk
over, the machine starts, and the good part is somewhere in the middle. This picks it, once, before anything else looks
at the clip:

  * process clips (action*): the seconds with the most work in them (things that move once the camera's own move is
    taken out: spray, wand, water), held steady and in focus;
  * before / after: the first calm, sharp seconds (no work wanted there: a person walking through is not the wall).

The clip is then cut without re-encoding (stream copy from a keyframe), so quality, HDR, rotation and sound are the
phone's own, and every later step decodes KEEP seconds instead of 30: that is also most of a 4K job's render time.
Clips up to MIN_SCAN s are left alone; from there to KEEP + SLACK s a clip is only cut when a later start is clearly
better (the phone still coming up in its first second or two), and never shorter than KEEP_MIN s.
"""
import os, subprocess
import cv2
import numpy as np
import ingest

KEEP = 8.0                 # s handed on; no template reads a clip past ~7 s
SLACK = 1.5                # not worth cutting less than this off a long clip's tail
KEEP_MIN = 6.5             # s a cut may leave at the least (what _cut accepts): a template reads ~4-6 s of a clip
MIN_SCAN = 7.5             # s from which a clip is scanned at all. Run 57: an 8-9.5 s clip (the form asks for ~10 s) was
                           # never looked at, so one that opened on the phone still swinging up showed the swing
SCAN_MAX = 90.0            # s of clip looked at
FPS = 10
WORK_FLOOR = 1.5           # grey levels a step's residue must clear (over twice its median) to count as work. Was 3 on
                           # vignetted frames (run 57): on true frames 3 left the Houston take's spray at ~0 (median .05)
GAIN = {"action": 1.12, "still": 1.25}     # how much better a later moment must be than the clip's start
FLAT_SD = 1.5              # grey levels: a pixel whose 5x5 neighbourhood varies less than this is flat (160 px frames)
FLAT_ALL = .45             # a graphic: this share of the frame flat or more ...
FLAT_EDGE = .5             # ... and its top AND bottom thirds too (a blown-out sky is flat on top only). Real footage and
                           # photos in the bank: .01-.21; the Houston take's logo / title / text cards .60-.88 (run 56)
FLAT_MODE = .4             # ... with this share of it within 4 grey levels of one tone (a plain card background)
LOWER_THIRD = (.6, .55, .8)  # a title on a lower-third banner (Houston 8-12 s, bottom third .19 flat, text animating):
                           # this share of the whole flat, of one tone, and two of its thirds at least this flat ...
CLIPPED = 248              # ... on a background tone below this: a blown-out sky (255) is flat and of one tone too
TAIL = 2.0                 # s past a scored window that must be card-free too: templates read a clip on to ~7 s
GRAPHIC_PAD = .6           # s each side of a graphic that also don't count (cross-fades into and out of a card)


def graphic(g):
    """True when a small grey frame is a title card / logo / text slide, not footage: big plain areas, one background
    tone. A phone's picture is never that flat at 160 px (sensor grain, texture, light falloff)."""
    m = cv2.blur(g, (5, 5))
    flat = np.sqrt(np.maximum(cv2.blur(g * g, (5, 5)) - m * m, 0)) < FLAT_SD
    whole = flat.mean()
    if whole < FLAT_ALL:
        return False
    h = len(g) // 3
    thirds = [flat[:h].mean(), flat[h:-h].mean(), flat[-h:].mean()]
    hist = np.bincount(np.clip(g, 0, 255).astype(np.int64).ravel(), minlength=256)
    mo = int(hist.argmax())
    tone = hist[max(0, mo - 4):mo + 5].sum() / g.size
    if thirds[0] >= FLAT_EDGE and thirds[2] >= FLAT_EDGE and tone >= FLAT_MODE:
        return True
    return bool(whole >= LOWER_THIRD[0] and tone >= LOWER_THIRD[1] and mo < CLIPPED
                and sum(t >= LOWER_THIRD[2] for t in thirds) >= 2)


def keyframes(path, limit=SCAN_MAX):
    """Times (s, from the start of the video) where the clip can be cut without re-encoding."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    ts, first = [], None
    for line in out.splitlines():
        t, _, fl = line.partition(",")
        try:
            t = float(t)
        except ValueError:
            continue
        first = t if first is None else min(first, t)
        if fl.startswith("K"):
            ts.append(t)
    return sorted(t - first for t in ts if t - first <= limit)


def scan(frames, fps=FPS):
    """Per step between small gray frames: camera speed (frame widths / s), work (movement left once the camera's own
    is taken out, grey levels), sharpness, brightness."""
    hann = cv2.createHanningWindow(frames[0].shape[::-1], cv2.CV_32F)
    cam, work, sharp, luma, cut = [], [], [], [], []
    flat = np.array([graphic(f) for f in frames[1:]], bool)
    pad = int(round(GRAPHIC_PAD * fps))
    card = flat.copy()
    for i in np.flatnonzero(flat):
        card[max(0, i - pad):i + pad + 1] = True
    for a, b in zip(frames, frames[1:]):
        # phaseCorrelate multiplies its inputs by the window IN PLACE (when the size needs no padding, as 160 px does):
        # until run 57 every frame was vignetted here, b once and a twice, so `work` measured the two windows' mismatch
        # as much as the spray. It gets copies.
        (dx, dy), resp = cv2.phaseCorrelate(a.copy(), b.copy(), hann)
        h, w = a.shape
        ok = resp > .08 and abs(dx) < w * .25 and abs(dy) < h * .25
        if not ok:
            dx = dy = 0
        warped = cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), borderMode=cv2.BORDER_REPLICATE)
        m = max(4, int(max(abs(dx), abs(dy))) + 2)
        d = cv2.GaussianBlur(np.abs(cv2.GaussianBlur(b, (0, 0), 1) - cv2.GaussianBlur(warped, (0, 0), 1)), (0, 0), 1.5)[m:-m, m:-m]
        # edges of a handheld shot never cancel exactly: only what is well above this frame's own residue counts
        work.append(float(np.clip(d - 2 * np.median(d) - WORK_FLOOR, 0, 40).mean()))
        cut.append(float(np.median(d)) > 22 and not ok)        # an edit, or a whip pan: another picture altogether
        cam.append(float(np.hypot(dx, dy) / w * fps))
        sharp.append(float(cv2.Laplacian(b, cv2.CV_32F).var()))
        luma.append(float(b.mean()))
    return dict(cam=np.array(cam), work=np.array(work), sharp=np.array(sharp), luma=np.array(luma), cut=np.array(cut),
                card=card)


def score(s, i0, i1, action):
    """How good steps i0..i1 are, 0..~1."""
    sl = slice(i0, i1)
    if s.get("card") is not None and s["card"][i0:i1 + int(TAIL * FPS)].any():   # the tail a template may read on
        return 0.0                                             # a logo / title card is never a moment of the job
    cam = s["cam"][sl]
    # the window's opening second is what a cut lands on: a camera still swinging there counts as much as a shaky window
    move = max(np.percentile(cam, 80), np.percentile(cam[:FPS], 80))
    steady = 1 / (1 + (move / .25) ** 2) * (1 / (1 + (np.abs(np.diff(cam)).mean() / .25) ** 2) if len(cam) > 1 else 1)
    sharp = np.clip(np.percentile(s["sharp"][sl], 20) / (np.percentile(s["sharp"], 75) + 1e-6), 0, 1) ** .5
    lu = s["luma"][sl]
    lit = float(np.clip((lu.min() - 12) / 25, .05, 1))         # a pocket, a thumb over the lens
    calm = .25 if s["cut"][sl].any() else 1.0
    if not action:
        busy = s["work"][sl].mean() / (np.percentile(s["work"], 90) + .5)
        return float(steady * sharp * lit * calm * (1 - .35 * min(1, busy)))
    # work: against the clip's own busy level; the weakest of its thirds counts as much as the mean, so a window is not
    # chosen for one splash at its end
    top = np.percentile(s["work"], 90) + .15
    w = s["work"][sl] / top
    thirds = [t.mean() for t in np.array_split(w, 3) if len(t)]
    return float((.15 + .85 * np.clip(.5 * w.mean() + .5 * min(thirds), 0, 1)) * steady * sharp * lit * calm)


def best_start(s, starts, seconds, action, fps=FPS):
    """(start s, its score, the score of starting at 0) over the possible cut points."""
    n, k = len(s["cam"]), int(round(seconds * fps))
    # what the template shows first counts: judge the first part of the window it will be cut to
    k = min(k, n)
    cand = [(t, score(s, int(round(t * fps)), int(round(t * fps)) + k, action)) for t in starts if int(round(t * fps)) + k <= n]
    if not cand:
        return 0.0, 0.0, 0.0
    base = cand[0][1]
    top = max(c[1] for c in cand)
    if top <= 0 and s.get("card") is not None and s["card"].any():
        # every window touches a card (a short clip between an intro and an outro): the one showing the least of them
        least = lambda t: int(s["card"][int(round(t * fps)):int(round(t * fps)) + k].sum())
        t = min((c[0] for c in cand), key=lambda t: (least(t), t))
        return t, 0.0, base
    if top < base * GAIN["action" if action else "still"]:
        return 0.0, base, base
    t, v = next(c for c in cand if c[1] >= .97 * top)          # the earliest of the equally good ones
    return t, v, base


_SCANS = {}


def _scanned(path):
    """(probe info, cut points, scan, small grey frames at FPS) of a clip, once per clip (pick and more share it). None: too short to cut."""
    if path in _SCANS:
        return _SCANS[path]
    info = ingest.probe(path)
    dur, res = info["duration"], None
    if info["width"] and dur > MIN_SCAN:
        last = dur - KEEP if dur > KEEP + SLACK else dur - KEEP_MIN     # a short clip: never cut below KEEP_MIN
        keys = [t for t in keyframes(path) if t <= max(0, last)] or [0.0]
        if keys[0] > .05:
            keys = [0.0] + keys
        w = 160
        h = max(16, int(round(w * info["height"] / info["width"] / 2)) * 2)
        fr = [cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY).astype(np.float32)
              for f in ingest.decode(path, ingest.input_vf(info), w, h, fps=FPS, limit=SCAN_MAX)]
        res = (info, keys, scan(fr), fr) if len(fr) >= 20 else (info, keys, None, fr)
    _SCANS[path] = res
    return res


def _cut(path, info, t, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t + .01 if t else 0:.3f}", "-i", path, "-t", f"{KEEP:g}", "-map", "0:v:0", "-map", "0:a:0?",
                    "-c", "copy", "-avoid_negative_ts", "make_zero", out], check=True)
    got = ingest.probe(out)
    return got["duration"] >= KEEP_MIN - .05 and (got["width"], got["height"], got["trc"]) == (info["width"], info["height"], info["trc"])


def pick(path, name, out, seconds=5.0, at=None):
    """Cut `path` to its best KEEP seconds (or from `at`, a start pair_starts chose). -> (path to use, start s, why) — the
    original path when nothing was cut."""
    sc = _scanned(path)
    if sc is None:
        return path, 0.0, "short"
    info, keys, s, _ = sc
    if s is None:
        return path, 0.0, "too few frames"
    action = name.startswith("action")
    if at is not None:
        t, v, v0 = at, 0.0, 0.0
        if not _cut(path, info, t, out):
            return path, 0.0, "cut failed"
        return out, t, "paired with the other visit's clip"
    t, v, v0 = best_start(s, keys, seconds, action)
    if t == 0 and info["duration"] <= KEEP + SLACK:
        return path, 0.0, f"short, its start stands ({v0:.2f})"   # nothing to drop: the crew's own clip, uncut
    if not _cut(path, info, t, out):
        return path, 0.0, "cut failed"                         # an odd container: better the whole clip than a broken one
    return out, t, f"{v:.2f} vs {v0:.2f} at the start"


APART = 8.0                # s between two moments of one clip: closer, the second cut reads as a jump cut
AS_GOOD = .55              # a further moment scores at least this share of the best one (.6 until run 57: true work is
                           # peakier, the Houston take's third framing scored .58 of its best)
ALIKE = .45                # likeness (heavily blurred frames, so spray and running water don't count) from which two
                           # moments read as the same shot. Houston take: 62 / 70 s (lift parked, same framing) .58,
                           # 70 / 80 s .87, 45 / 52 s (lift lowered) .07, different spots .0-.2. Cut back to back, two
                           # alike moments read as a jump cut, not as the next step of the job (run 55)
LOOK_BLUR = 4              # px sigma on the 160 px scan frames


def more(path, taken, outs, seconds=3.0):
    """Further moments of one long process clip, for the process slots the crew left empty (a house wash filmed as one
    60 s take showed a single 4.8 s shot: real edits cut to the work two or three times). Each starts APART s or more
    from every moment already used (taken: start times), scores AS_GOOD of the best or better, and is cut like pick's.
    -> [(path, start s, score)] in clip order, at most len(outs); [] for a clip too short or too uneven."""
    sc = _scanned(path)
    if sc is None or sc[2] is None:
        return []
    info, keys, s, _ = sc
    k = int(round(seconds * FPS))
    cand = [(t, score(s, int(round(t * FPS)), int(round(t * FPS)) + k, True)) for t in keys
            if int(round(t * FPS)) + k <= len(s["cam"])]
    if not cand:
        return []
    top = max(v for _, v in cand)
    frames = sc[3]
    look = lambda t: cv2.GaussianBlur(frames[min(len(frames) - 1, int(round((t + seconds / 2) * FPS)))], (0, 0), LOOK_BLUR)
    got, used = [], list(taken)
    good = [(t, v) for t, v in sorted(cand, key=lambda c: -c[1]) if v >= AS_GOOD * top]
    # first pass: moments that look different from every one already used (another framing of the job); second pass,
    # only if slots are left: moments that look alike (a tripod take: the same view, the work further on)
    for unlike in (True, False):
        for t, v in good:
            if len(got) == len(outs):
                break
            if any(t == g for g, _ in got) or any(abs(t - u) < APART for u in used):
                continue
            if unlike and any(_likeness(look(t), look(u)) >= ALIKE for u in used):
                continue
            used.append(t)
            got.append((t, v))
    res = []
    for (t, v), out in zip(sorted(got), outs):
        if _cut(path, info, t, out):
            res.append((out, t, v))
    return res


PAIR_GOOD = .75            # a window counts as a candidate for pairing at this share of its clip's best score or better
PAIR_GAIN = 1.25           # the matched pair must look this much more alike than the two picked alone


def _likeness(a, b):
    """How alike two small grey frames are once shifted onto each other (phase correlation peak, 0..1)."""
    if a.shape != b.shape:
        return 0.0
    hann = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    n = lambda x: (x - x.mean()) / (x.std() + 1e-6)
    return float(cv2.phaseCorrelate(n(a), n(b), hann)[1])


def pair_starts(before, after, seconds=5.0):
    """Long before + after clips of one wall: their windows are picked together, the pair that shows the same spot (a crew
    that pans along the wall in the before and films one part of it after: picked alone, the two calm windows can be two
    different parts, and then the reel can't clean it in place). Each window is still a calm, sharp one (PAIR_GOOD of its
    clip's best), and the pair is only changed when it looks clearly more alike (PAIR_GAIN). -> {name: start s} or {}."""
    sc = {n: _scanned(p) for n, p in (("before", before), ("after", after))}
    if all(v is None or v[2] is None for v in sc.values()) or any(v is not None and v[2] is None for v in sc.values()):
        return {}
    cands = {}
    for n, v in sc.items():
        if v is None:                                        # a short clip: its start is the only window
            info = ingest.probe(before if n == "before" else after)
            w = 160
            h = max(16, int(round(w * info["height"] / max(info["width"], 1) / 2)) * 2)
            fr = [cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY).astype(np.float32)
                  for f in ingest.decode(before if n == "before" else after, ingest.input_vf(info), w, h, fps=FPS, limit=2)]
            if not fr:
                return {}
            cands[n] = [(0.0, 1.0, fr[min(len(fr) - 1, FPS // 2)], True)]
            continue
        info, keys, s, fr = v
        k = min(int(round(seconds * FPS)), len(s["cam"]))
        c = [(t, score(s, int(round(t * FPS)), int(round(t * FPS)) + k, False)) for t in keys if int(round(t * FPS)) + k <= len(s["cam"])]
        if not c:
            return {}
        t0, _, _ = best_start(s, keys, seconds, False)
        top = max(x[1] for x in c)
        c = [x for x in c if x[1] >= PAIR_GOOD * top]
        c = sorted(c, key=lambda x: -x[1])[:8]
        cands[n] = [(t, v_, fr[min(len(fr) - 1, int(round((t + .5) * FPS)))], abs(t - t0) < 1e-6) for t, v_ in c]
        if not any(x[3] for x in cands[n]):                  # the clip's own pick always competes
            cands[n].append((t0, 0.0, fr[min(len(fr) - 1, int(round((t0 + .5) * FPS)))], True))
    alone = [(b, a) for b in cands["before"] for a in cands["after"] if b[3] and a[3]]
    base = _likeness(alone[0][0][2], alone[0][1][2]) if alone else 0.0
    best = max(((b, a, _likeness(b[2], a[2])) for b in cands["before"] for a in cands["after"]), key=lambda x: x[2])
    if best[2] < PAIR_GAIN * base + .02 or (best[0][3] and best[1][3]):
        return {}
    return {n: x[0] for n, x in (("before", best[0]), ("after", best[1])) if sc[n] is not None}
