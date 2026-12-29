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


GRID_AGREE = .03       # a grid's cross gutter: both halves split the other way within 3 % of the same line
GRID_SURE = .25        # the pairing that lines up better must win by this much (sum of two likeness reads)
GRID_ONE = .05         # ... or, when the sums read alike, its single most alike pair by this much


def _edges(p, size=(128, 96)):
    """Blurred edge maps of a cell: |gradient|, and the signed x / y gradients (edge polarity and direction)."""
    g = cv2.cvtColor(np.ascontiguousarray(p), cv2.COLOR_RGB2GRAY)
    g = cv2.createCLAHE(2.0, (4, 4)).apply(cv2.resize(g, size, interpolation=cv2.INTER_AREA)).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    return [cv2.GaussianBlur(x, (0, 0), 2.0) for x in (np.hypot(gx, gy), gx, gy)]


def likeness(p, q, shift=.08):
    """How much two photos show the same spot: correlation of their blurred edge maps at the best small shift, the
    mean of two reads — edge strength, and signed edges. Run 67 on the bank's jobs cut into two spots each: strength
    alone took a fence's two spots for one (pickets repeat) and its signed read doesn't; signed alone loses a driveway
    whose grime-dark joints turn light. Their mean put every pairing on the right side or near zero."""
    ea, eb = _edges(p), _edges(q)
    h, w = ea[0].shape
    dx, dy = int(w * shift), int(h * shift)
    mag = sgn = -1.0
    for sy in range(-dy, dy + 1, 2):
        for sx in range(-dx, dx + 1, 2):
            r = []
            for a, b in zip(ea, eb):
                A = a[max(0, sy):h + min(0, sy), max(0, sx):w + min(0, sx)]
                B = b[max(0, -sy):h + min(0, -sy), max(0, -sx):w + min(0, -sx)]
                A, B = A - A.mean(), B - B.mean()
                r.append(float((A * B).sum() / np.sqrt((A * A).sum() * (B * B).sum() + 1e-6)))
            mag, sgn = max(mag, r[0]), max(sgn, (r[1] + r[2]) / 2)
    return (mag + sgn) / 2


def _roles(cells):
    """'b' / 'a' / None per cell from a burned-in BEFORE / AFTER label (labels.py OCR; no tesseract -> all None)."""
    try:
        import labels
        if not labels.available():
            return [None] * len(cells)
    except Exception:
        return [None] * len(cells)
    out = []
    for c in cells:
        words = {"b" if labels._similar(h["text"], "BEFORE") else "a" if labels._similar(h["text"], "AFTER") else None
                 for h in labels.find(c) if h["kind"] == "label"} - {None}
        out.append(words.pop() if len(words) == 1 else None)
    return out


def grid(a):
    """A 2 x 2 collage (two before / afters in one picture) -> dict(cells [TL, TR, BL, BR], pairs [(before, after)
    cell indices, best first], by "rows" | "cols", how "labels" | "likeness" | "one pair" | "convention"), or None.
    Run 67: a 2 x 2 went through panels() as two halves, each one two photos stacked: the reel's before was two
    pictures with a gutter between them. Which cells pair up: (1) the BEFORE / AFTER labels burned on them, when they
    say; (2) else the pairing whose cells show the same spot (likeness) by a clear margin, or failing that its single
    most alike pair; (3) else the stacked convention, top = before (6 of the bank's 9 real collages are stacked)."""
    d = divider(a)
    if not d:
        return None
    ax = 0 if d[0] == "v" else 1
    halves = split(a)
    if not halves:
        return None
    other = 1 - ax
    n = a.shape[0] if other == 1 else a.shape[1]
    # where the cross gutter runs: the whole picture's line the other way, else either half's
    cands = [c for c in [divider(a, axes=(other,))] + [divider(h, axes=(other,)) for h in halves] if c]
    parts = None
    for c in cands:
        got = [_cut_near(h, other, (c[1] + c[2]) / 2, n) for h in halves]
        if all(got) and abs(got[0][0] - got[1][0]) <= GRID_AGREE * n:
            parts = [g[1] for g in got]
            break
    if not parts:
        return None
    if ax == 0:      # first cut is vertical: halves = left / right columns, each split top / bottom
        (tl, bl), (tr, br) = parts
    else:
        (tl, tr), (bl, br) = parts
    cells = [tl, tr, bl, br]
    rows, cols = [(0, 1), (2, 3)], [(0, 2), (1, 3)]
    r = _roles(cells)
    for by, prs in (("rows", rows), ("cols", cols)):
        if all(r[i] and r[j] and r[i] != r[j] for i, j in prs):
            prs = [(i, j) if r[i] == "b" else (j, i) for i, j in prs]
            return dict(cells=cells, pairs=_best(cells, prs), by=by, how="labels")
    lr = [likeness(cells[i], cells[j]) for i, j in rows]
    lc = [likeness(cells[i], cells[j]) for i, j in cols]
    sc = (round(sum(lr), 2), round(sum(lc), 2))
    best = lambda prs, ls: [p for _, p in sorted(zip(ls, prs), key=lambda t: -t[0])]   # best-lined-up pair first
    if abs(sum(lr) - sum(lc)) >= GRID_SURE:
        by = "rows" if sum(lr) > sum(lc) else "cols"
        return dict(cells=cells, pairs=best(rows, lr) if by == "rows" else best(cols, lc), by=by, how="likeness", score=sc)
    # the two pairings read alike: the reel needs ONE pair, so the single most alike one, when it is clearly so (on
    # the bank this keeps 9 of 11 jobs right; the two it can't are a stucco wall and a picket fence, where every
    # spot looks like every other)
    if abs(max(lr) - max(lc)) >= GRID_ONE:
        by = "rows" if max(lr) > max(lc) else "cols"
        return dict(cells=cells, pairs=best(rows, lr) if by == "rows" else best(cols, lc), by=by, how="one pair", score=sc)
    return dict(cells=cells, pairs=best(cols, lc), by="cols", how="convention", score=sc)


def _cut_near(h, axis, at, n, reach=.25):
    """(line px, (first, second)) when the picture h has a divider the `axis` way near `at` px: looked for in a strip
    of +-reach * n around it only, so a window frame or a roofline elsewhere in the cell can't win (run 67: a
    windows grid's gutter lost to a window frame 17 % further down)."""
    lo, hi = max(0, int(at - reach * n)), min(n, int(at + reach * n))
    strip = h[lo:hi] if axis == 1 else h[:, lo:hi]
    d = divider(strip, axes=(axis,))
    if not d or abs((d[1] + d[2]) / 2 + lo - at) > GRID_AGREE * n:
        return None
    m = max(2, int(np.ceil(.006 * n)))
    i0, j0 = d[1] + lo - m, d[2] + lo + m
    if i0 < HALF_MIN * n or n - j0 < HALF_MIN * n:
        return None
    return (d[1] + d[2]) / 2 + lo, ((h[:i0], h[j0:]) if axis == 1 else (h[:, :i0], h[:, j0:]))


def _best(cells, prs):
    """The pair that lines up best first: it is the one that can be cleaned in place."""
    return sorted(prs, key=lambda p: -likeness(cells[p[0]], cells[p[1]]))


def panels(a, most=4, info=None):
    """('v' | 'h', [pictures in reading order]) of a collage: two, or three / four in a row (before | during | after),
    or None. A 2 x 2 grid gives its best-lined-up pair (grid(); `info`, a dict, gets the grid's facts)."""
    d = divider(a)
    if not d:
        return None
    g = grid(a)
    if g:
        b, af = g["pairs"][0]
        if info is not None:
            info.update(grid=g["by"], how=g["how"], cells=4, pick=[b, af])
        return ("v" if g["by"] == "rows" else "h"), [g["cells"][b], g["cells"][af]]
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
    gi = {}
    got = panels(pic, info=gi)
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
    return out, dict(side=side, at=divider(pic)[1], size=(pic.shape[1], pic.shape[0]), panels=gi.get("cells", len(ps)),
                     **{k: v for k, v in gi.items() if k != "cells"})
