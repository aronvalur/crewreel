"""Find the seams between deck boards, so the deck reveal wipes clean one real board at a time.

The deck template washes the deck "board by board": a band of the after frame wipes across for each board,
a beat after the one above. With fixed, evenly spaced bands the band edges ran through the middle of boards
(visible steps across the wood). Here the seams (thin dark gaps between boards) are found in the aligned
after/before frames, in render space, so each band's top and bottom sit on a gap, where an edge hides.

seams(after, before=None) -> dict(slope, cuts) or None
    slope: seams follow y = y0 + slope * (x - W/2) (px per px; decks are rarely filmed perfectly square)
    cuts:  band boundaries y0 in 0..1 at the frame's centre column, first 0 and last 1, 4..MAX_BANDS bands
None when the frame has no clear, regular set of seams (boards running top-to-bottom, a close-up of one
board, a railing in the way): the template then keeps its even bands.
"""
import cv2
import numpy as np

AW, AH = 540, 960          # analysis size (render space / 2)
SLOPES = np.linspace(-.25, .25, 21)     # about +-14 degrees
MAX_BANDS, MIN_BANDS = 12, 4


def _ridge(img):
    """Thin dark lines: how much darker a pixel is than the boards just above and below it."""
    g = cv2.cvtColor(cv2.resize(img, (AW, AH), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 1.0)
    r = np.zeros_like(g)
    for d in (5, 9, 15):                             # gaps from a hairline (far) to a finger wide (close-up)
        # dark relative to BOTH sides: a gap, not a shadow edge
        r = np.maximum(r, np.minimum(np.roll(g, d, 0), np.roll(g, -d, 0)) - g)
    r[:16], r[-16:] = 0, 0
    return np.clip(r, 0, None)


def _shear(a, s):
    """out[y, x] = a[y + s * (x - cx), x]: lines of slope s become rows."""
    M = np.float32([[1, 0, 0], [s, 1, -s * AW / 2]])
    return cv2.warpAffine(a, M, (AW, AH), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)


def _profile(r, s):
    """Per row: fraction of the central columns where a gap crosses (a seam runs across the whole deck)."""
    sh = _shear(r, s)[:, int(AW * .1):int(AW * .9)]
    thr = max(4.0, float(np.percentile(r, 90)) * .6)
    p = (sh > thr).mean(1).astype(np.float32)
    return np.convolve(p, np.ones(3, np.float32) / 3, "same")


def _peaks(p, min_gap):
    """Rows that are clear local maxima of the seam profile, strongest first, at least min_gap apart."""
    base = float(np.median(p))
    cand = [y for y in range(1, len(p) - 1) if p[y] >= p[y - 1] and p[y] >= p[y + 1] and p[y] > max(.35, base + .25)]
    cand.sort(key=lambda y: -p[y])
    out = []
    for y in cand:
        if all(abs(y - o) >= min_gap for o in out):
            out.append(y)
    return sorted(out)


def _centre(p, y):
    """Middle of the gap: a gap is several rows tall and they all score alike."""
    a = b = y
    while a > 0 and p[a - 1] >= .8 * p[y]:
        a -= 1
    while b < len(p) - 1 and p[b + 1] >= .8 * p[y]:
        b += 1
    return (a + b) / 2


def _regular(ys):
    """Boards are the same width; in perspective the spacing changes smoothly. Neighbouring gaps must agree."""
    d = np.diff(ys)
    if len(d) < 2:
        return False
    ratio = d[1:] / d[:-1]
    return float(np.mean((ratio > .6) & (ratio < 1.6))) >= .7


def seams(after, before=None, target=8):
    r = _ridge(after)
    if before is not None:
        r = np.maximum(r, _ridge(before))            # grime can fill a gap in one visit; marks don't span a row
    best = None
    for s in SLOPES:
        p = _profile(r, s)
        ys = _peaks(p, min_gap=int(AH * .035))
        sc = float(sum(p[y] for y in ys))
        if best is None or sc > best[0]:
            best = (sc, s, ys, p)
    _, slope, ys, p = best
    if len(ys) < MIN_BANDS - 1 or not _regular(ys):
        return None
    cuts = [(_centre(p, y) + .5) / AH for y in ys]   # row y covers y..y+1 -> centre of pixel
    # merge to at most MAX_BANDS bands: keep the seams nearest to an even split (narrow boards, wide frame)
    inner = cuts
    if len(inner) + 1 > MAX_BANDS:
        n = min(target, MAX_BANDS)
        inner = sorted({min(cuts, key=lambda c: abs(c - k / n)) for k in range(1, n)})
    # a sliver above the first seam / below the last one joins its neighbour
    edges = [0.0] + [c for c in inner if .03 < c < .97] + [1.0]
    if len(edges) - 1 < MIN_BANDS:
        return None
    return dict(slope=round(float(slope), 4), cuts=[round(float(c), 4) for c in edges])
