"""A before / after collage -> the two photos.

A crew's past jobs mostly live in the camera roll as one picture: the before and the after side by side or stacked
(made with a collage app, or downloaded from their own Facebook page), often with BEFORE / AFTER burned in. Run 65: a
job whose only photo is such a collage is split into its before and after, so it gets the real reel (cleaned in place
when the two halves line up) instead of a reel of one picture.

The divider is a straight line across the whole picture near its middle: either a flat band (white, black or colour,
a collage app's gutter) or the seam where two photos butt. Read with a per-line MEDIAN of the gradient, which is only
high when the edge runs nearly the whole length — a door frame or a corner of a house is broken by what's in front of
it, a collage seam never is. Left / top = before: the convention every collage app and contractor uses.
"""
import hashlib, os
import cv2
import numpy as np

MIDDLE = (.3, .7)      # the divider sits in the middle band of the side it cuts
SEAM = 6.0             # a seam's median edge strength over the picture's typical line
FULL = .9              # a flat band: >= 90 % of its length at one level
HALF_MIN = .25         # each half at least a quarter of the collage


def _profile(g, axis):
    """Per line across `axis` (0: columns, 1: rows): (median |gradient| along the line, flatness of the line)."""
    if axis == 1:
        g = g.T
    d = np.abs(np.diff(g, axis=1))                           # (h, w-1): step from column x to x+1
    seam = np.median(d, axis=0)
    med = np.median(g, axis=0)
    flat = np.mean(np.abs(g - med) <= 10, axis=0)            # how much of each column sits at its own level
    return seam, flat


def divider(a, pw=480, axes=(0, 1)):
    """('v' | 'h', start, end) in px of the divider band of a collage (the columns / rows between the two photos;
    start == end for a bare seam), or None for an ordinary photo."""
    h, w = a.shape[:2]
    s = pw / max(w, h)
    sm = cv2.resize(a, (max(8, round(w * s)), max(8, round(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else a
    g = cv2.cvtColor(np.ascontiguousarray(sm), cv2.COLOR_RGB2GRAY).astype(np.float32)
    best = None
    for axis, n_full in ((0, g.shape[1]), (1, g.shape[0])):
        if axis not in axes:
            continue
        seam, flat = _profile(g, axis)
        lo, hi = int(MIDDLE[0] * n_full), int(MIDDLE[1] * n_full)
        typ = max(1.0, float(np.median(seam)))
        # 1) a flat band: a run of flat lines in the middle, a real step into the picture on both sides
        f = flat >= FULL
        i = lo
        while i < hi:
            if f[i]:
                j = i
                while j + 1 < len(f) and f[j + 1]:
                    j += 1
                band = j - i + 1
                if band <= .06 * n_full and i > 0 and j + 1 < len(f):
                    step = min(seam[i - 1], seam[j]) if j < len(seam) else seam[i - 1]
                    if step > SEAM * typ * .5:
                        sc = 1e3 + step / typ              # a gutter beats the seams at its own edges
                        if not best or sc > best[0]:
                            best = (sc, axis, i, j + 1, s)
                i = j + 1
            else:
                i += 1
        # 2) a bare seam: one line whose median step stands far above every other line's
        k = lo + int(np.argmax(seam[lo:hi]))
        if seam[k] > SEAM * typ:
            others = np.r_[seam[max(0, k - 40):max(0, k - 3)], seam[k + 4:k + 40]]
            if len(others) and seam[k] > 2.5 * np.percentile(others, 95):
                sc = seam[k] / typ
                if not best or sc > best[0]:
                    best = (sc, axis, k + 1, k + 1, s)
    if not best:
        return None
    _, axis, i, j, s = best
    return ("v" if axis == 0 else "h"), int(round(i / s)), int(round(j / s))


def split(a, margin=.006, axes=(0, 1)):
    """(before, after) pixel arrays of a collage, or None. A sliver either side of the divider is shaved too (the
    gutter's soft edge, a JPEG's ringing)."""
    d = divider(a, axes=axes)
    if not d:
        return None
    side, i, j = d
    h, w = a.shape[:2]
    n = w if side == "v" else h
    m = max(2, int(np.ceil(margin * n)))
    i0, j0 = max(0, i - m), min(n, j + m)
    if i0 < HALF_MIN * n or n - j0 < HALF_MIN * n:
        return None
    if side == "v":
        return a[:, :i0], a[:, j0:]
    return a[:i0], a[j0:]


def panels(a, most=4):
    """('v' | 'h', [pictures in reading order]) of a collage: two, or three / four in a row (before | during | after),
    or None. A grid (the halves split the other way too) is None: which panel is which isn't knowable."""
    d = divider(a)
    if not d:
        return None
    ax = 0 if d[0] == "v" else 1
    todo, out = list(split(a) or []), []
    if not todo:
        return None
    while todo:
        p = todo.pop(0)
        more = split(p, axes=(ax,)) if len(out) + len(todo) + 1 < most else None
        if more:
            todo[:0] = list(more)
        else:
            out.append(p)
    return d[0], out


def _same(p, q):
    if os.path.realpath(p) == os.path.realpath(q):
        return True
    try:
        if os.path.getsize(p) != os.path.getsize(q):
            return False
        return hashlib.sha1(open(p, "rb").read()).digest() == hashlib.sha1(open(q, "rb").read()).digest()
    except OSError:
        return False


def split_sources(srcs, out_dir, image_ext=(".jpg", ".jpeg", ".png", ".webp", ".heic")):
    """srcs {name: path} -> (srcs, info). When the pair is ONE picture — a photo as the before with no after, or the same
    file in both slots — and it splits as a collage, its halves become before.png / after.png (lossless) in out_dir.
    Only then: an ordinary photo is never cut (a window's frame is a full-height straight edge too). info is None or
    {"side": "v" | "h", "at": px, "size": (w, h)}."""
    b, a = srcs.get("before"), srcs.get("after")
    if not b or not b.lower().endswith(image_ext) or (a and not _same(b, a)):
        return srcs, None
    import color
    from PIL import Image
    pic = color.load_photo(b)
    got = panels(pic)
    if not got:
        return srcs, None
    side, ps = got
    os.makedirs(out_dir, exist_ok=True)
    out = dict(srcs)
    # first panel = before, last = after; the ones between (before | during | after) are the job's process photos when
    # the crew sent none of their own
    named = [("before", ps[0]), ("after", ps[-1])]
    if not any(k.startswith("action") for k in srcs):
        named += [(f"action{i + 1}", p) for i, p in enumerate(ps[1:-1])]
    for n, h in named:
        out[n] = os.path.join(out_dir, n + ".png")
        Image.fromarray(np.ascontiguousarray(h)).save(out[n])
    return out, dict(side=side, at=divider(pic)[1], size=(pic.shape[1], pic.shape[0]), panels=len(ps))
