"""Which seconds of a clip the reel uses.

A template reads 4-6 s of a clip, always from its first frame. But a crew's clip is 15-60 s: the phone comes up, they walk
over, the machine starts, and the good part is somewhere in the middle. This picks it, once, before anything else looks
at the clip:

  * process clips (action*): the seconds with the most work in them (things that move once the camera's own move is
    taken out: spray, wand, water), held steady and in focus;
  * before / after: the first calm, sharp seconds (no work wanted there: a person walking through is not the wall).

The clip is then cut without re-encoding (stream copy from a keyframe), so quality, HDR, rotation and sound are the
phone's own, and every later step decodes KEEP seconds instead of 30: that is also most of a 4K job's render time.
Clips up to KEEP + SLACK s are left alone.
"""
import os, subprocess
import cv2
import numpy as np
import ingest

KEEP = 8.0                 # s handed on; no template reads a clip past ~7 s
SLACK = 1.5                # not worth cutting less than this
SCAN_MAX = 90.0            # s of clip looked at
FPS = 10
GAIN = {"action": 1.12, "still": 1.25}     # how much better a later moment must be than the clip's start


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
    for a, b in zip(frames, frames[1:]):
        (dx, dy), resp = cv2.phaseCorrelate(a, b, hann)
        h, w = a.shape
        ok = resp > .08 and abs(dx) < w * .25 and abs(dy) < h * .25
        if not ok:
            dx = dy = 0
        warped = cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), borderMode=cv2.BORDER_REPLICATE)
        m = max(4, int(max(abs(dx), abs(dy))) + 2)
        d = cv2.GaussianBlur(np.abs(cv2.GaussianBlur(b, (0, 0), 1) - cv2.GaussianBlur(warped, (0, 0), 1)), (0, 0), 1.5)[m:-m, m:-m]
        # edges of a handheld shot never cancel exactly: only what is well above this frame's own residue counts
        work.append(float(np.clip(d - 2 * np.median(d) - 3, 0, 40).mean()))
        cut.append(float(np.median(d)) > 22 and not ok)        # an edit, or a whip pan: another picture altogether
        cam.append(float(np.hypot(dx, dy) / w * fps))
        sharp.append(float(cv2.Laplacian(b, cv2.CV_32F).var()))
        luma.append(float(b.mean()))
    return dict(cam=np.array(cam), work=np.array(work), sharp=np.array(sharp), luma=np.array(luma), cut=np.array(cut))


def score(s, i0, i1, action):
    """How good steps i0..i1 are, 0..~1."""
    sl = slice(i0, i1)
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
    if top < base * GAIN["action" if action else "still"]:
        return 0.0, base, base
    t, v = next(c for c in cand if c[1] >= .97 * top)          # the earliest of the equally good ones
    return t, v, base


_SCANS = {}


def _scanned(path):
    """(probe info, cut points, scan) of a clip, once per clip (pick and more share it). None: too short to cut."""
    if path in _SCANS:
        return _SCANS[path]
    info = ingest.probe(path)
    dur, res = info["duration"], None
    if info["width"] and dur > KEEP + SLACK:
        keys = [t for t in keyframes(path) if t <= max(0, dur - KEEP)] or [0.0]
        if keys[0] > .05:
            keys = [0.0] + keys
        w = 160
        h = max(16, int(round(w * info["height"] / info["width"] / 2)) * 2)
        fr = [cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY).astype(np.float32)
              for f in ingest.decode(path, ingest.input_vf(info), w, h, fps=FPS, limit=SCAN_MAX)]
        res = (info, keys, scan(fr)) if len(fr) >= 20 else (info, keys, None)
    _SCANS[path] = res
    return res


def _cut(path, info, t, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t + .01 if t else 0:.3f}", "-i", path, "-t", f"{KEEP:g}", "-map", "0:v:0", "-map", "0:a:0?",
                    "-c", "copy", "-avoid_negative_ts", "make_zero", out], check=True)
    got = ingest.probe(out)
    return got["duration"] >= KEEP - 1.5 and (got["width"], got["height"], got["trc"]) == (info["width"], info["height"], info["trc"])


def pick(path, name, out, seconds=5.0):
    """Cut `path` to its best KEEP seconds. -> (path to use, start s, why) — the original path when nothing was cut."""
    sc = _scanned(path)
    if sc is None:
        return path, 0.0, "short"
    info, keys, s = sc
    if s is None:
        return path, 0.0, "too few frames"
    action = name.startswith("action")
    t, v, v0 = best_start(s, keys, seconds, action)
    if not _cut(path, info, t, out):
        return path, 0.0, "cut failed"                         # an odd container: better the whole clip than a broken one
    return out, t, f"{v:.2f} vs {v0:.2f} at the start"


APART = 8.0                # s between two moments of one clip: closer, the second cut reads as a jump cut
AS_GOOD = .6               # a further moment scores at least this share of the best one


def more(path, taken, outs, seconds=3.0):
    """Further moments of one long process clip, for the process slots the crew left empty (a house wash filmed as one
    60 s take showed a single 4.8 s shot: real edits cut to the work two or three times). Each starts APART s or more
    from every moment already used (taken: start times), scores AS_GOOD of the best or better, and is cut like pick's.
    -> [(path, start s, score)] in clip order, at most len(outs); [] for a clip too short or too uneven."""
    sc = _scanned(path)
    if sc is None or sc[2] is None:
        return []
    info, keys, s = sc
    k = int(round(seconds * FPS))
    cand = [(t, score(s, int(round(t * FPS)), int(round(t * FPS)) + k, True)) for t in keys
            if int(round(t * FPS)) + k <= len(s["cam"])]
    if not cand:
        return []
    top = max(v for _, v in cand)
    got, used = [], list(taken)
    for t, v in sorted(cand, key=lambda c: -c[1]):
        if len(got) == len(outs) or v < AS_GOOD * top:
            break
        if all(abs(t - u) >= APART for u in used):
            used.append(t)
            got.append((t, v))
    res = []
    for (t, v), out in zip(sorted(got), outs):
        if _cut(path, info, t, out):
            res.append((out, t, v))
    return res
