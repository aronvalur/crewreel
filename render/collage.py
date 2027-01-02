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
        return _trim(a[:, :i0], 1, -1), _trim(a[:, j0:], 1, 0)
    return _trim(a[:i0], 0, -1), _trim(a[j0:], 0, 0)


def _trim(p, axis, edge, most=.04):
    """Shave what is left of a gutter on a half's inner edge (`edge` 0: first line, -1: last; axis 1: columns, 0: rows):
    lines that are one flat level. Run 67: a video's gutter, softened by scaling and chroma subsampling, was read as a
    bare seam at one side of it and the other half kept a 12 px white strip."""
    n = p.shape[axis]
    g = cv2.cvtColor(np.ascontiguousarray(p), cv2.COLOR_RGB2GRAY).astype(np.float32)
    k = 0
    while k < most * n:
        i = k if edge == 0 else n - 1 - k
        line = g[:, i] if axis == 1 else g[i]
        if np.mean(np.abs(line - np.median(line)) <= 10) < FULL:
            break
        k += 1
    if not k:
        return p
    k += 1 if k < most * n else 0                 # and the soft line the flat run fades out through
    sl = slice(k, None) if edge == 0 else slice(None, n - k)
    return p[:, sl] if axis == 1 else p[sl]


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


GRID_REL = 1.8         # a butted grid's cross seam: in BOTH halves, at the same line, this far over its neighbours
GRID_SEAM = 3.0        # ... and this far over the half's typical line (when the first cut was found)
GRID_BAND = .02        # ... within 2 % of the half's middle: a collage app's cells are equal


def _seam_rel(h, axis, pw=480):
    """Per line the `axis` way of picture h (0: columns, 1: rows), at pw px: (median step / the picture's typical
    line, the same / the 95th percentile of the lines near it)."""
    H, W = h.shape[:2]
    s = pw / max(H, W)
    sm = cv2.resize(h, (max(8, round(W * s)), max(8, round(H * s))), interpolation=cv2.INTER_AREA) if s < 1 else h
    seam, _ = _profile(cv2.cvtColor(np.ascontiguousarray(sm), cv2.COLOR_RGB2GRAY).astype(np.float32), axis)
    seam = seam / max(1.0, float(np.median(seam)))
    rel = np.array([seam[k] / max(1e-3, np.percentile(np.r_[seam[max(0, k - 40):max(0, k - 3)], seam[k + 4:k + 40]], 95))
                    for k in range(len(seam))])
    return seam, rel


def _shared_cut(halves, axis, need=GRID_SEAM):
    """(line px in the halves, its seam, its rel) of the seam both halves show at the SAME line near their middle, or
    None. Run 69: two butted cells of a grid meet on a seam too weak for divider() (5 of 11 bank jobs in the columns
    layout); one picture's halves rarely share a full-length edge at their exact middle (real 2-panel collages and
    plain photos: rel <= 1.36; the bank's butted grids 2.0 and up)."""
    ps = [_seam_rel(h, axis) for h in halves]
    n = min(len(p[0]) for p in ps)
    c = n / 2
    best = None
    for k in range(max(1, int(c - GRID_BAND * n) - 1), min(n - 1, int(c + GRID_BAND * n) + 2)):
        v, r = min(p[0][k] for p in ps), min(p[1][k] for p in ps)
        if v >= need and r >= GRID_REL and (not best or v > best[1]):
            best = (k, v, r)
    if not best:
        return None
    full = halves[0].shape[1] if axis == 0 else halves[0].shape[0]
    return round((best[0] + 1) * full / n), round(float(best[1]), 1), round(float(best[2]), 2)


def _halves_at(h, axis, at, n):
    """(first, second) of picture h cut the `axis` way at `at` px (a sliver either side shaved, as split() does)."""
    m = max(2, int(np.ceil(.006 * n)))
    i0, j0 = int(at) - m, int(at) + m
    return (h[:i0], h[j0:]) if axis == 1 else (h[:, :i0], h[:, j0:])


def _butted(a):
    """(first-cut axis, [two halves], cross line) of a 2 x 2 whose cells all butt with weak seams (no divider at all):
    both middle lines must be shared seams. Else None."""
    H, W = a.shape[:2]
    for ax in (1, 0):                                     # stacked first (the convention), then side by side
        n = H if ax == 1 else W
        halves = _halves_at(a, ax, n // 2, n)
        other = 1 - ax
        cross = _shared_cut(halves, other, need=1.5)
        back = _shared_cut(_halves_at(a, other, (W if other == 0 else H) // 2, W if other == 0 else H), ax, need=1.5)
        if cross and back and cross[1] + back[1] >= 4:
            return ax, halves, cross
    return None


def grid(a):
    """A 2 x 2 collage (two before / afters in one picture) -> dict(cells [TL, TR, BL, BR], pairs [(before, after)
    cell indices, best first], by "rows" | "cols", how "labels" | "likeness" | "one pair" | "convention"), or None.
    Run 67: a 2 x 2 went through panels() as two halves, each one two photos stacked: the reel's before was two
    pictures with a gutter between them. Which cells pair up: (1) the BEFORE / AFTER labels burned on them, when they
    say; (2) else the pairing whose cells show the same spot (likeness) by a clear margin, or failing that its single
    most alike pair; (3) else the stacked convention, top = before (6 of the bank's 9 real collages are stacked)."""
    d = divider(a)
    butted = None if d else _butted(a)
    if not d and not butted:
        return None
    if d:
        ax = 0 if d[0] == "v" else 1
        halves = split(a)
        if not halves:
            return None
    else:
        ax, halves, _ = butted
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
    if not parts:                     # run 69: the cross seam too weak for divider(), but the same line in both halves
        sc = _shared_cut(halves, other) if d else butted[2]
        if sc:
            parts = [_halves_at(h, other, sc[0], n) for h in halves]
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


SLANT_EDGE = 5.0       # a slanted gutter: one flat level along the whole line, its edges this far over the typical step
SLANT_MIN = .1         # ... at least this slanted (top and bottom ends 10 % of the width apart); straight ones are divider()'s


def slanted(a, pw=360):
    """('v' | 'h', top, bottom) in px of a DIAGONAL collage's gutter — a straight flat line (white / black / colour)
    from the top edge to the bottom edge (or left to right), both ends in the middle 60 % — or None. Run 69: collage apps'
    diagonal before / after template went through as one photo, and the job was refused for a missing after. Only a
    gutter counts: a butted diagonal seam reads 2.6-11.8 on the bank, ordinary photos up to 6.3 (no margin); the
    gutter reads 9.4-23 and no photo or straight collage over 1.2."""
    h, w = a.shape[:2]
    s = pw / max(h, w)
    sm = cv2.resize(a, (max(8, round(w * s)), max(8, round(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else a
    G = cv2.cvtColor(np.ascontiguousarray(sm), cv2.COLOR_RGB2GRAY).astype(np.float32)
    best = None
    for axis, g in ((0, G), (1, G.T)):
        H, W = g.shape
        ys = np.arange(H)
        lo, hi = int(.2 * W), int(.8 * W)
        cands, typs = [], []
        for xt in range(lo, hi):
            xb = np.arange(lo, hi)
            xb = xb[np.abs(xb - xt) >= SLANT_MIN * W]
            if not len(xb):
                continue
            X = np.round(xt + (xb[:, None] - xt) * (ys[None, :] / max(1, H - 1))).astype(int)
            at = lambda o: g[ys[None, :], np.clip(X + o, 0, W - 1)]
            l0, lm, ln = at(-1), at(0), at(1)
            typs.append(np.median(np.abs(at(2) - at(-2)), axis=1))
            o3, u3 = at(3), at(-3)
            # a thin gutter (6 px at 1600 = under 2 px here) is fully in only one of three neighbouring samples per row:
            # its brightest (white gutter) or darkest (black) of them is the line
            for line in (lm, np.maximum(np.maximum(l0, lm), ln), np.minimum(np.minimum(l0, lm), ln)):
                flat = np.mean(np.abs(line - np.median(line, axis=1, keepdims=True)) <= 10, axis=1)
                edge = np.minimum(np.median(np.abs(o3 - line), axis=1), np.median(np.abs(u3 - line), axis=1))
                for i in np.flatnonzero(flat >= FULL):
                    cands.append((float(edge[i]), xt, int(xb[i])))
        if not cands:
            continue
        typ = max(1.0, float(np.median(np.concatenate(typs))))
        e, xt, xb = max(cands)
        if e / typ >= SLANT_EDGE and (not best or e / typ > best[0]):
            best = (e / typ, axis, xt, xb)
    if not best:
        return None
    _, axis, xt, xb = best
    return ("v" if axis == 0 else "h"), int(round(xt / s)), int(round(xb / s))


def split_slant(a, sl, margin=.02):
    """(before, after) of a diagonal collage: the biggest full-height (full-width) rectangle on each side of the slanted
    gutter (left / top = before), clear of the line by `margin`; None if either is under a quarter of the side."""
    side, t, b = sl
    h, w = a.shape[:2]
    n = w if side == "v" else h
    m = int(np.ceil(margin * n))
    i0, j0 = min(t, b) - m, max(t, b) + m
    if i0 < .25 * n or n - j0 < .25 * n:
        return None
    return (a[:, :i0], a[:, j0:]) if side == "v" else (a[:i0], a[j0:])


MULTI = ((2, 3), (3, 2), (2, 4), (4, 2))   # (columns, rows) of a collage app's bigger grids: one side is a before | after


def _band_of(a, axis, x, level, most=.03):
    """(start, end) of the flat lines at the gutter's level (+-12) next to line x (a seam found at the gutter's edge:
    the picture beside it was flat too, e.g. a deck's shadow, so divider() saw one long flat run), or None."""
    n = a.shape[1] if axis == 0 else a.shape[0]
    g = cv2.cvtColor(np.ascontiguousarray(a), cv2.COLOR_RGB2GRAY).astype(np.float32)
    def gut(i):
        if not 0 <= i < n:
            return False
        line = g[:, i] if axis == 0 else g[i]
        m = float(np.median(line))
        return abs(m - level) <= 12 and np.mean(np.abs(line - m) <= 10) >= FULL
    s, e = x, x
    while x - s < most * n and gut(s - 1):
        s -= 1
    while e - x < most * n and gut(e):
        e += 1
    return (s, e) if e > s else None


def _line_at(a, axis, at, level=None):
    """(start, end) px of a gutter / seam running the whole picture the `axis` way (0: a vertical line) at about `at` px,
    or None. Looked for in a strip around `at` (divider() on the strip: flat band or strong seam); failing that a butted
    cells' seam: that line's median step over the picture's typical line and over its neighbours (as _shared_cut)."""
    H, W = a.shape[:2]
    n = W if axis == 0 else H
    reach = int(MULTI_REACH * n)
    lo, hi = max(0, int(at) - reach), min(n, int(at) + reach)
    strip = a[:, lo:hi] if axis == 0 else a[lo:hi]
    # at full size up to 1600 px: a long thin strip shrunk to divider()'s usual 480 px loses a 10 px gutter to a seam
    d = divider(strip, pw=min(1600, max(strip.shape[:2])), axes=(axis,))
    if d and abs((d[1] + d[2]) / 2 + lo - at) <= GRID_AGREE * n:
        if d[1] == d[2] and level is not None:
            return _band_of(a, axis, d[1] + lo, level) or (d[1] + lo, d[2] + lo)
        return d[1] + lo, d[2] + lo
    seam, rel = _seam_rel(a, axis)
    m = len(seam)
    c = at * m / n
    for k in range(max(1, int(c - GRID_BAND * m) - 1), min(m - 1, int(c + GRID_BAND * m) + 2)):
        if seam[k] >= MULTI_SEAM and rel[k] >= GRID_REL:
            x = round((k + 1) * n / m)
            return x, x
    return None


def _lines(a, axis, k, gutter=None, level=None):
    """[(start, end)] of the k - 1 lines that cut the picture into k equal strips the `axis` way, or None. gutter True /
    False: every line must be a flat band / a bare seam."""
    n = a.shape[1] if axis == 0 else a.shape[0]
    out = [_line_at(a, axis, j * n / k, level) for j in range(1, k)]
    if not all(out):
        return None
    if gutter is not None and any((s < e) != gutter for s, e in out):
        return None                               # a collage app puts the same gutter (or none) in every line
    return out


def _spans(lines, n, margin=.006):
    """[(from, to)] px of the strips between the lines (a sliver either side of each line shaved, as split() does)."""
    m = max(2, int(np.ceil(margin * n)))
    cuts = [0] + [v for s, e in lines for v in (s - m, e + m)] + [n]
    return [(cuts[i], cuts[i + 1]) for i in range(0, len(cuts), 2)]


def multi(a):
    """A 2 x 3 / 3 x 2 / 2 x 4 / 4 x 2 collage (three or four before / afters in one picture) -> dict(cells in reading
    order, pairs [(before, after)], best-lined-up first, by "rows" | "cols", how "labels" | "layout", shape (cols,
    rows)), or None. Run 74: grid() read a six-photo grid as a 2 x 2 (its middle lines are real gutters) and the reel's
    before was two photos stacked with the gutter between them. With two columns every row is a pair (left = before);
    with two rows every column is (top = before); burned BEFORE / AFTER labels turn a pair round when they say so."""
    H, W = a.shape[:2]
    d = divider(a)
    gutter = bool(d and d[1] < d[2])              # the picture's main line says which kind every line is
    level = None
    if gutter:
        band = a[:, d[1]:d[2]] if d[0] == "v" else a[d[1]:d[2]]
        level = float(np.median(cv2.cvtColor(np.ascontiguousarray(band), cv2.COLOR_RGB2GRAY)))
    for C, R in MULTI:
        cl = _lines(a, 0, C, gutter, level)
        if not cl:
            continue
        rl = _lines(a, 1, R, gutter, level)
        if not rl:
            continue
        if _lines(a, 0, 2 * C) or _lines(a, 1, 2 * R):      # finer still: not this grid (and not one we know)
            return None
        xs, ys = _spans(cl, W), _spans(rl, H)
        if min(t - f for f, t in xs + ys) < .6 * min(W / C, H / R):
            continue
        cells = []
        for y0, y1 in ys:
            for x0, x1 in xs:
                c = a[y0:y1, x0:x1]
                for inner, axis, edge in ((x0 > 0, 1, 0), (x1 < W, 1, -1), (y0 > 0, 0, 0), (y1 < H, 0, -1)):
                    if inner:                         # what is left of a gutter on the cell's inner edges
                        c = _trim(c, axis, edge)
                cells.append(c)
        if C == 2:
            prs, by = [(2 * r, 2 * r + 1) for r in range(R)], "rows"
        else:
            prs, by = [(c, C + c) for c in range(C)], "cols"
        r = _roles(cells)
        how = "layout"
        if all(r[i] and r[j] and r[i] != r[j] for i, j in prs):
            prs, how = [(i, j) if r[i] == "b" else (j, i) for i, j in prs], "labels"
        return dict(cells=cells, pairs=_best(cells, prs), by=by, how=how, shape=(C, R))
    return None


MULTI_REACH = .1       # a bigger grid's line: looked for within 10 % of the picture around where equal cells put it
MULTI_SEAM = 1.5       # ... a butted seam: this far over the picture's typical line (and GRID_REL over its neighbours)


def panels(a, most=4, info=None):
    """('v' | 'h', [pictures in reading order]) of a collage: two, or three / four in a row (before | during | after),
    or None. A 2 x 2 grid gives its best-lined-up pair (grid(); `info`, a dict, gets the grid's facts)."""
    d = divider(a)
    g = multi(a) or grid(a)
    if not g and (not d or d[1] == d[2]):
        # no straight line, or only a bare seam (a diagonal gutter's photos can show one: a wall's corner): a slanted
        # gutter wins (run 69; none on any bank photo or straight collage)
        sl = slanted(a)
        got = split_slant(a, sl) if sl else None
        if got:
            if info is not None:
                info.update(slant=[sl[1], sl[2]])
            return sl[0], list(got)
        if not d:
            return None
    if g:
        b, af = g["pairs"][0]
        if info is not None:
            C, R = g.get("shape", (2, 2))
            info.update(grid=g["by"], how=g["how"], cells=C * R, shape=[C, R], pick=[b, af])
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


VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")


def video_still(path, n=7, width=960):
    """The per-pixel median of n frames spread over a clip, at `width` px (display orientation): the picture that
    stays put. A side-by-side before / after video's gutter or seam stays, what moves in each half blurs out."""
    import subprocess, ingest
    info = ingest.probe(path)
    w, h = info["width"], info["height"]
    if not w or not h or info["duration"] <= 0:
        return None, info
    ow = min(width, w)
    oh = max(2, round(h * ow / w / 2) * 2)
    fps = n / max(info["duration"], .1)
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps:.4f},scale={ow}:{oh}", "-frames:v", str(n),
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    k = len(r.stdout) // (ow * oh * 3)
    if not k:
        return None, info
    fr = np.frombuffer(r.stdout[:k * ow * oh * 3], np.uint8).reshape(k, oh, ow, 3)
    return np.median(fr, axis=0).astype(np.uint8), info


def split_video(path, out_dir):
    """A side-by-side (or stacked) before / after VIDEO (a CapCut / InShot export, or a reel saved off the crew's own
    page) -> {"before": clip, "after": clip, "side", "at", "size"} or None. Run 67. Two panels only: the divider is
    read on the clip's median still, then each half is cut out of the whole clip (sound kept on both)."""
    import subprocess
    still, info = video_still(path)
    if still is None:
        return None
    d = divider(still)
    halves = split(still)
    if not d or not halves:
        return None
    k = info["width"] / still.shape[1]
    W, H = info["width"], info["height"]
    os.makedirs(out_dir, exist_ok=True)
    if d[0] == "v":
        bw, aw = halves[0].shape[1], halves[1].shape[1]
        boxes = {"before": (round(bw * k), H, 0, 0), "after": (round(aw * k), H, round((still.shape[1] - aw) * k), 0)}
    else:
        bh, ah = halves[0].shape[0], halves[1].shape[0]
        boxes = {"before": (W, round(bh * k), 0, 0), "after": (W, round(ah * k), 0, round((still.shape[0] - ah) * k))}
    tags = []
    for flag, key in (("-color_primaries", "primaries"), ("-color_trc", "trc"), ("-colorspace", "matrix")):
        if info.get(key):
            tags += [flag, info[key]]
    ten = "10" in (info.get("pix_fmt") or "")
    out = dict(side=d[0], at=round((d[1] + d[2]) / 2 * k), size=(W, H))
    for n, (cw, ch, x, y) in boxes.items():
        cw, ch = cw - cw % 2, ch - ch % 2
        out[n] = os.path.join(out_dir, n + ".mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", f"crop={cw}:{ch}:{x}:{y}", "-c:v", "libx264",
                        "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p10le" if ten else "yuv420p", *tags,
                        "-c:a", "copy", out[n]], check=True)
    return out


def split_sources(srcs, out_dir, image_ext=(".jpg", ".jpeg", ".png", ".webp", ".heic")):
    """srcs {name: path} -> (srcs, info). When the pair is ONE picture — a photo as the before with no after, or the same
    file in both slots — and it splits as a collage, its halves become before.png / after.png (lossless) in out_dir.
    Only then: an ordinary photo is never cut (a window's frame is a full-height straight edge too). info is None or
    {"side": "v" | "h", "at": px, "size": (w, h)}."""
    b, a = srcs.get("before"), srcs.get("after")
    if not b or (a and not _same(b, a)):
        return srcs, None
    if b.lower().endswith(VIDEO_EXT):
        got = split_video(b, out_dir)
        if not got:
            return srcs, None
        out = dict(srcs, before=got.pop("before"), after=got.pop("after"))
        return out, dict(got, panels=2, video=True)
    if not b.lower().endswith(image_ext):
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
    d = divider(pic)
    at = d[1] if d else sum(gi["slant"]) // 2 if "slant" in gi else (pic.shape[1] if side == "v" else pic.shape[0]) // 2
    # (a diagonal: the gutter's middle; a butted grid: the picture's)
    return out, dict(side=side, at=at, size=(pic.shape[1], pic.shape[0]), panels=gi.get("cells", len(ps)),
                     **{k: v for k, v in gi.items() if k != "cells"})
