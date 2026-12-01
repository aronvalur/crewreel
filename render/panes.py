"""Find a window's pane grid (mullions and transoms), so the squeegee reveal cleans one real pane at a time.

The windows template pulls a squeegee across the glass. A single blade across the whole frame rode straight over
the mullions, which no squeegee can do: anyone who cleans windows sees it at once. Here the bars between panes are
found in the aligned before/after frames (render space), so the template can give each pane its own blade, sized
to the pane, with the pane's edges hidden in the middle of the bar (the bar looks the same before and after).

grid(after, before=None) -> dict(xs, ys, xw, yw, xslope, yslope) or None
    xs: vertical bar centres as cuts in 0..1 at the frame's centre row, first 0 and last 1
    ys: horizontal bar centres as cuts in 0..1 at the frame's centre column, first 0 and last 1
    xw, yw: bar widths (fractions of the same side) for the inner cuts, so a blade can stop at the bar's edge
    xslope: vertical bars follow x = x0 + xslope * (y - H/2); yslope: horizontal ones y = y0 + yslope * (x - W/2)
None when there is no clear grid of 2..MAX_PANES panes (one big pane, siding or brick lines, a façade from afar):
the template then keeps its single full-frame squeegee.
"""
import cv2
import numpy as np

SCALE = .5                                   # analysis at half render size
SLOPES = np.linspace(-.08, .08, 17)          # about +-4.5 degrees: a window is filmed roughly square-on
BAR_MIN, BAR_MAX = .008, .09                 # bar width as a fraction of the frame side it crosses
MAX_BARS, MAX_PANES = 3, 12
MIN_PANE = .12                               # a pane narrower than this is a frame detail, not a pane
COVER = .45                                  # a bar edge runs along at least this much of the frame
CONTRAST = 14.0                              # a bar differs from the glass on both sides by this many levels


def _gray(img):
    h, w = img.shape[:2]
    g = cv2.resize(img, (int(w * SCALE), int(h * SCALE)), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(cv2.cvtColor(np.ascontiguousarray(g), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.2)


def _shear(a, s):
    """out[y, x] = a[y, x + s * (y - cy)]: lines x = x0 + s * (y - cy) become columns."""
    ah, aw = a.shape
    M = np.float32([[1, s, -s * ah / 2], [0, 1, 0]])
    return cv2.warpAffine(a, M, (aw, ah), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def _edge_profile(gs):
    """Per column: fraction of the central rows where a strong left/right edge runs (a bar side is a long line)."""
    gx = np.abs(cv2.Sobel(gs, cv2.CV_32F, 1, 0, ksize=3))
    ah = gs.shape[0]
    band = gx[int(ah * .08):int(ah * .92)]
    thr = max(20.0, float(np.percentile(gx, 92)))
    p = (band > thr).mean(0).astype(np.float32)
    return np.maximum(p, np.maximum(np.roll(p, 1), np.roll(p, -1)))     # an edge may straddle two columns


def _bars(gs):
    """Vertical bars in an (already sheared) gray frame -> list of (centre_px, score, width_px)."""
    ah, aw = gs.shape
    p = _edge_profile(gs)
    peaks = [x for x in range(2, aw - 2) if p[x] >= COVER and p[x] >= p[x - 1] and p[x] >= p[x + 1]]
    col = gs[int(ah * .08):int(ah * .92)]
    lo, hi = max(3, int(BAR_MIN * aw)), int(BAR_MAX * aw)
    out, end = [], -1
    for i, a in enumerate(peaks):
        if a <= end:                                  # a peak inside a bar already found (wide, flat edge)
            continue
        for b in peaks[i + 1:]:
            if b - a < lo:
                continue
            if b - a > hi:
                break
            m = max(2, (b - a) // 4)
            inside = col[:, a + m:b - m + 1]
            left, right = col[:, max(0, a - 3 * m):a - 1], col[:, b + 2:b + 3 * m]
            if inside.size == 0 or left.size == 0 or right.size == 0:
                continue
            # per row: bar vs both sides, same sign; the bar has to hold that along most of its length
            d1 = np.median(inside, 1) - np.median(left, 1)
            d2 = np.median(inside, 1) - np.median(right, 1)
            same = ((d1 > CONTRAST) & (d2 > CONTRAST)) | ((d1 < -CONTRAST) & (d2 < -CONTRAST))
            if same.mean() >= COVER:
                out.append(((a + b) / 2, float(same.mean() * min(p[a], p[b])), float(b - a)))
                end = b + 2
                break
    return out


def _axis(g):
    """Best slope and bar centres (fractions of the width) for vertical bars of gray frame g."""
    aw = g.shape[1]
    best = (0.0, 0.0, [])
    for s in SLOPES:
        bars = _bars(_shear(g, s))
        sc = sum(b[1] for b in bars)
        if sc > best[0] + 1e-6 or (abs(sc - best[0]) <= 1e-6 and abs(s) < abs(best[1])):
            best = (sc, float(s), bars)
    _, s, bars = best
    xs = sorted(((c + .5) / aw, w / aw) for c, _, w in bars)
    return s, xs


def _cuts(xs):
    """Bar centres -> pane cuts, dropping bars that would leave a sliver pane."""
    keep = []
    for x, w in xs:
        if x < MIN_PANE or x > 1 - MIN_PANE:
            continue
        if keep and x - keep[-1][0] < MIN_PANE:
            continue
        keep.append((x, w))
    return [0.0] + [x for x, _ in keep] + [1.0], [w for _, w in keep]


def grid(after, before=None):
    g = _gray(after)
    if before is not None:
        # bars are the same in both visits; the dirty glass is the noisier one, so trust the clean frame's
        # edges and only keep bars both frames agree on
        gb = _gray(before)
    found = {}
    for name, f in (("x", lambda a: a), ("y", lambda a: np.ascontiguousarray(a.T))):
        s, xs = _axis(f(g))
        if before is not None and xs:
            _, xb = _axis(f(gb))
            tol = .015
            xs = [x for x in xs if any(abs(x[0] - y[0]) < tol for y in xb)]
        found[name] = (s, xs)
    (xslope, xs), (yslope, ys) = found["x"], found["y"]
    if len(xs) > MAX_BARS or len(ys) > MAX_BARS:
        return None                                   # siding, brick, blinds: a pattern, not a window grid
    (cx, wx), (cy, wy) = _cuts(xs), _cuts(ys)
    panes = (len(cx) - 1) * (len(cy) - 1)
    if panes < 2 or panes > MAX_PANES:
        return None
    # g.T maps x<->y: a horizontal bar y = y0 + s * (x - W/2) is the transposed frame's x = x0 + s * (y' - cy')
    # in analysis pixels; slopes are px/px so they carry over unchanged between scales
    return dict(xs=[round(c, 4) for c in cx], ys=[round(c, 4) for c in cy],
                xw=[round(w, 4) for w in wx], yw=[round(w, 4) for w in wy],
                xslope=round(xslope if len(cx) > 2 else 0.0, 4), yslope=round(yslope if len(cy) > 2 else 0.0, 4))
