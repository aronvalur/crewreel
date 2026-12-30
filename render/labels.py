"""Burned-in text on a contractor's gallery photos: a "BEFORE" / "AFTER" label (or a web address watermark) that
an app or a previous post stamped onto the picture. Left on, the reel shows two labels on one picture — ours
(the chip) over or beside theirs — which reads as amateur. Most real before/after photos online carry one (the
real bank: roof, stucco, siding, door, pool, deck2, fence).

find(): OCR (tesseract, optional: no binary -> no labels found, nothing changes) on two binarised copies (near-white
text, near-black text) so the photo's texture doesn't drown the letters. Only confident hits count: a word that
reads as BEFORE / AFTER, or a long confident word (a watermark URL), in the outer band of the picture.
plan(): the smallest crop off one side per label that clears it, within a budget; a before/after photo pair of
the same shape shares one crop so the two cards still match and an aligned pair stays aligned.
"""
import csv
import io
import re
import os
import shutil
import subprocess
import tempfile

import cv2
import numpy as np

import color

LABEL_WORDS = ("BEFORE", "AFTER")
MIN_CONF_LABEL = 80        # real labels read at 92-96, noise at <= 75 (bank)
MIN_CONF_MARK = 85         # a watermark: long word, very confident (SupremeCrete.com 88)
EDGE = .3                  # a label sits in the outer 30 % of the picture (text in the middle is the subject's own)
MAX_LOSS = .22             # crop at most this much of the width or of the height
BANNER_LOSS = .26          # ... or this much to take the bold shape a label is printed on with it (run 65)
PAD = .015                 # clear the letters by this much of the side
COUNTER = re.compile(r"^(\d{1,2})/(\d{1,2})\.?$")   # Instagram's carousel counter "1/2" (run 69)
MIN_CONF_COUNTER = 40      # small white digits on a grey pill read at 45 (roll_igpost); only in the top-right corner
WHITE_STRICT = 240         # third OCR copy: only paper-white letters (run 69, white labels on light surfaces)


def available():
    return shutil.which("tesseract") is not None


def _similar(word, target):
    w = "".join(c for c in word.upper() if c.isalpha())
    if len(w) < 4:
        return False
    if w in target or target.startswith(w):          # "BEFO", "EFORE" (first letter clipped) count
        return True
    if target[1:].startswith(w):
        return True
    # one wrong letter (OCR on a busy background)
    return len(w) == len(target) and sum(a != b for a, b in zip(w, target)) <= 1


def _ocr(bw):
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    try:
        cv2.imwrite(path, bw)
        out = subprocess.run(["tesseract", path, "-", "--psm", "11", "tsv"], capture_output=True, text=True,
                             timeout=60).stdout
    finally:
        os.unlink(path)
    rows = csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE)
    return [(r["text"].strip(), int(r["left"]), int(r["top"]), int(r["width"]), int(r["height"]), float(r["conf"]))
            for r in rows if r.get("text") and r["text"].strip() and float(r.get("conf") or -1) >= 0]


def find(rgb):
    """[{text, kind: label|mark, box: [x, y, w, h] in source px}] for burned-in text at the picture's edges."""
    if not available():
        return []
    h, w = rgb.shape[:2]
    s = max(1.0, 1400 / max(h, w))
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hits = []
    masks = [lambda: (hsv[..., 2] > 205) & (hsv[..., 1] < 50), lambda: hsv[..., 2] < 40,
             # run 69: white letters on a light surface (clean concrete, pale siding): at > 205 the surface's own bright
             # grain joins the letters and nothing reads; only the label's paper white is > 240. Read only when the two
             # usual copies found no label (one more OCR pass, ~1 s)
             lambda: None if any(x["kind"] == "label" for x in hits) else (hsv[..., 2] > WHITE_STRICT) & (hsv[..., 1] < 35)]
    for mk in masks:
        m = mk()
        if m is None:
            continue
        bw = np.where(m, 0, 255).astype(np.uint8)
        bw = cv2.resize(bw, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
        bw = cv2.copyMakeBorder(bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        for t, x, y, ww, hh, c in _ocr(bw):
            box = [round((x - 20) / s), round((y - 20) / s), round(ww / s), round(hh / s)]
            label = c >= MIN_CONF_LABEL and any(_similar(t, L) for L in LABEL_WORDS)
            mark = not label and c >= MIN_CONF_MARK and sum(ch.isalnum() for ch in t) >= 6
            # an Instagram post screenshot keeps the carousel's "1/2" pill on the photo's top right corner
            k = COUNTER.match(t)
            if not (label or mark) and k and c >= MIN_CONF_COUNTER and 1 <= int(k[1]) <= int(k[2]) <= 20 \
                    and box[0] >= .75 * w and box[1] + box[3] <= .15 * h:
                mark = True
                box = _pill(rgb, box)
            if not (label or mark):
                continue
            x0, y0, x1, y1 = box[0], box[1], box[0] + box[2], box[1] + box[3]
            if not (y1 <= h * EDGE or y0 >= h * (1 - EDGE) or x1 <= w * EDGE or x0 >= w * (1 - EDGE)):
                continue
            hits.append(dict(text=t, kind="label" if label else "mark", box=banner(rgb, box), text_box=box))
    return hits


def _pill(rgb, box):
    """A carousel counter's box grown over its pill: the dark rounded rectangle around the digits, about a digit
    height either side (measured: the darker-than-the-photo run around the text, capped at 3x the text height)."""
    x, y, bw, bh = box
    g = rgb.astype(np.float32).mean(axis=2)
    h, w = g.shape
    ref = np.median(g[max(0, y - 3 * bh):y + bh * 4, max(0, x - 3 * bh):w])
    pad = bh
    for p in range(bh // 2, 3 * bh):                        # walk out while the ring is still pill-dark
        ring = np.r_[g[max(0, y - p), max(0, x - p):min(w, x + bw + p)], g[min(h - 1, y + bh + p), max(0, x - p):min(w, x + bw + p)]]
        if np.median(ring) > .85 * ref and np.median(ring) > 60:
            pad = p
            break
    else:
        pad = 3 * bh
    return [max(0, x - 2 * pad), max(0, y - pad), bw + 4 * pad, bh + 2 * pad]


def banner(rgb, box, pw=800):
    """The label's box grown over the bold flat shape it is printed on (a red / green corner triangle, a black bar):
    cropping only the letters left the shape in the reel's corner (run 65, a contractor's door collage). The shape =
    the text box's own background colour, saturated or near-black, connected to the box; ignored when it isn't flat
    (the photo itself behind white letters) or when it would reach past 40 % of a side."""
    h, w = rgb.shape[:2]
    s = min(1.0, pw / max(h, w))
    sm = cv2.resize(rgb, (max(2, round(w * s)), max(2, round(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else rgb
    x, y, bw, bh = [round(v * s) for v in box]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(sm.shape[1], x + max(1, bw)), min(sm.shape[0], y + max(1, bh))
    if x1 <= x0 or y1 <= y0:
        return box
    patch = sm[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
    hsv = cv2.cvtColor(sm, cv2.COLOR_RGB2HSV)
    hp = hsv[y0:y1, x0:x1].reshape(-1, 3)
    # the letters are white or black; what's left in their box is the banner: a bold colour, or black behind white text
    vivid = (hp[:, 1] > 120) & (hp[:, 2] >= 40)
    dark = (hp[:, 2] < 35) & ~((hp[:, 2] > 205) & (hp[:, 1] < 50))
    bg = vivid if vivid.mean() >= .3 else dark if dark.mean() >= .3 and ((hp[:, 2] > 205) & (hp[:, 1] < 50)).mean() > .1 \
        else None
    if bg is None or bg.sum() < 20:
        return box
    col = np.median(patch[bg], axis=0)
    spread = np.median(np.abs(patch[bg] - col).max(axis=1))
    if spread > 18:                                          # not one flat colour: the photo is behind the text
        return box
    near = (np.abs(sm.astype(np.float32) - col).max(axis=2) < 40).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(near, connectivity=4)
    hit = np.unique(lab[y0:y1, x0:x1])
    hit = [i for i in hit if i and st[i, cv2.CC_STAT_AREA] > 20]
    if not hit:
        return box
    gx0 = min(min(st[i, 0] for i in hit), x0)
    gy0 = min(min(st[i, 1] for i in hit), y0)
    gx1 = max(max(st[i, 0] + st[i, 2] for i in hit), x1)
    gy1 = max(max(st[i, 1] + st[i, 3] for i in hit), y1)
    if gx1 - gx0 > .4 * sm.shape[1] and gy1 - gy0 > .4 * sm.shape[0]:    # a crop clears one side: it needs one short side
        return box
    return [round(gx0 / s), round(gy0 / s), round((gx1 - gx0) / s), round((gy1 - gy0) / s)]


def _crop_for(box, w, h):
    """The cheapest single-side crop (fractions l, t, r, b) that clears one box."""
    x, y, bw, bh = box
    opts = [((y + bh) / h + PAD, "t"), (1 - y / h + PAD, "b"), ((x + bw) / w + PAD, "l"), (1 - x / w + PAD, "r")]
    loss, side = min(opts)
    return side, loss


def plan(hits, w, h):
    """{l, t, r, b} fractions to cut, or None if no hit or if clearing them costs more than MAX_LOSS per axis."""
    if not hits:
        return None
    for key, most in (("box", BANNER_LOSS), ("text_box", MAX_LOSS)):   # with its banner; if that costs too much, the letters
        if key == "box" and all(hit["box"] == hit.get("text_box", hit["box"]) for hit in hits):
            most = MAX_LOSS                          # no banner found: the old budget
        c = dict(l=0.0, t=0.0, r=0.0, b=0.0)
        for hit in hits:
            side, loss = _crop_for(hit.get(key) or hit["box"], w, h)
            c[side] = max(c[side], loss)
        if c["l"] + c["r"] <= most and c["t"] + c["b"] <= most:
            return {k: round(v, 4) for k, v in c.items()}
    return None


def union(a, b):
    if a is None or b is None:
        return a or b
    u = {k: max(a[k], b[k]) for k in a}
    return None if u["l"] + u["r"] > MAX_LOSS or u["t"] + u["b"] > MAX_LOSS else u


def apply(rgb, c):
    h, w = rgb.shape[:2]
    x0, x1 = int(round(c["l"] * w)), w - int(round(c["r"] * w))
    y0, y1 = int(round(c["t"] * h)), h - int(round(c["b"] * h))
    return rgb[y0:y1, x0:x1]


def _load(path):
    return color.load_photo(path)


VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")


def _still(path):
    """A clip's picture that stays put (collage.video_still: the median of 7 frames) and the scale to source px. A
    label an app burned on a clip sits still on every frame, so it survives the median; the scene behind it moves."""
    import collage
    st, info = collage.video_still(path, width=1280)
    return st, (info["width"] / st.shape[1] if st is not None else 1.0), info


def crop_clip(path, out, c, info):
    """The clip cut by crop fractions c {l, t, r, b} (even sizes), sound, 10-bit and colour tags kept."""
    W, H = info["width"], info["height"]
    x0, y0 = int(round(c["l"] * W)) // 2 * 2, int(round(c["t"] * H)) // 2 * 2
    w = (W - x0 - int(round(c["r"] * W))) // 2 * 2
    h = (H - y0 - int(round(c["b"] * H))) // 2 * 2
    tags = []
    for flag, key in (("-color_primaries", "primaries"), ("-color_trc", "trc"), ("-colorspace", "matrix")):
        if info.get(key):
            tags += [flag, info[key]]
    ten = "10" in (info.get("pix_fmt") or "")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", f"crop={w}:{h}:{x0}:{y0}", "-c:v", "libx264",
                    "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p10le" if ten else "yuv420p", *tags,
                    "-c:a", "copy", out], check=True)
    return out


def clean_sources(srcs, out_dir, image_ext):
    """Crop burned-in labels off the photo uploads, and off a before / after CLIP (run 69: a CapCut before / after
    video, split by collage.split_video, carries BEFORE / AFTER on each half). srcs: {name: path}. Returns (new srcs,
    report {name: info}): a cleaned copy (PNG, lossless; a clip at crf 14) replaces each source that had a clearable
    label; one whose label can't be cleared within budget keeps it and gets info["kept"] (the crew hint says to upload
    the original). Boxes in the report are in the source's own px."""
    if not available():
        return srcs, {}
    found, imgs, clip = {}, {}, {}
    for name, p in srcs.items():
        is_clip = name in ("before", "after") and p.lower().endswith(VIDEO_EXT)
        if not p.lower().endswith(image_ext) and not is_clip:
            continue
        try:
            if is_clip:
                a, k, info = _still(p)
                if a is None:
                    continue
                clip[name] = (k, info)
            else:
                a = _load(p)
        except Exception:
            continue
        hits = find(a)
        if hits:
            imgs[name], found[name] = a, hits
    if not found:
        return srcs, {}
    crops = {n: plan(found[n], imgs[n].shape[1], imgs[n].shape[0]) for n in found}
    # a photo pair of one shape (within 3 % aspect) shares the crop: the stacked cards stay the same size and an
    # aligned pair keeps its registration
    pair = [n for n in ("before", "after") if n in srcs and (srcs[n].lower().endswith(image_ext) or n in clip)]
    if len(pair) == 2 and any(n in found for n in pair):
        dims = {}
        for n in pair:
            if n in imgs:
                dims[n] = imgs[n].shape[:2]
            elif srcs[n].lower().endswith(VIDEO_EXT):
                st = _still(srcs[n])[0]
                if st is None:
                    break
                imgs[n], dims[n] = st, st.shape[:2]
            else:
                dims[n] = _load(srcs[n]).shape[:2]
        if len(dims) < 2:
            dims = None
    else:
        dims = None
    if dims:
        ar = [dims[n][1] / dims[n][0] for n in pair]
        if abs(ar[0] / ar[1] - 1) < .03:
            u = union(crops.get("before"), crops.get("after")) if all(crops.get(n) or n not in found for n in pair) \
                else None
            if u is not None:
                for n in pair:
                    if n not in imgs:
                        imgs[n] = _load(srcs[n])
                    crops[n] = u
    os.makedirs(out_dir, exist_ok=True)
    from PIL import Image
    new, info = dict(srcs), {}
    for n, c in crops.items():
        k = clip[n][0] if n in clip else 1.0
        entry = dict(found=[dict(text=x["text"], kind=x["kind"], box=[round(v * k) for v in x["box"]])
                            for x in found.get(n, [])])
        if c is None:
            if n in found:
                entry["kept"] = True
                info[n] = entry
            continue
        if n in clip:
            out = crop_clip(srcs[n], os.path.join(out_dir, n + ".mp4"), c, clip[n][1])
        else:
            out = os.path.join(out_dir, n + ".png")
            Image.fromarray(np.ascontiguousarray(apply(imgs[n], c))).save(out)
        new[n] = out
        entry["crop"] = c
        info[n] = entry
    return new, info


def window_clear(boxes, w, h, fx, aspect=9 / 16, max_shift=.2):
    """A label kept on a landscape-ish photo (too big to crop) may still fall outside the 9:16 slice the reel
    shows: the slice is full height and only (h * aspect) / w of the width. Returns a window centre (fraction of
    the width) within max_shift of fx whose slice clears every box, fx itself if it already does, or None (the
    label can't be left out: portrait photo, label in the middle, or too far a move from the chosen subject)."""
    ww = h * aspect / w
    if ww >= 1:
        return None
    lo, hi = ww / 2, 1 - ww / 2
    spans = [(b[0] / w, (b[0] + b[2]) / w) for b in boxes]
    clear = lambda c: all(c + ww / 2 <= x0 or c - ww / 2 >= x1 for x0, x1 in spans)
    if clear(fx):
        return fx
    cands = [x0 - ww / 2 - .005 for x0, _ in spans] + [x1 + ww / 2 + .005 for _, x1 in spans]
    ok = [c for c in cands if lo <= c <= hi and abs(c - fx) <= max_shift and clear(c)]
    return round(min(ok, key=lambda c: abs(c - fx)), 4) if ok else None
