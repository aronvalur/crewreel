"""Before/after auto-alignment.

Crews never stand in exactly the same spot twice. The split reveal only looks
'agency' when the after shot lines up with the before shot, so we estimate a
transform that maps the AFTER frame onto the BEFORE frame and warp every after
frame with it.

Strategy: ORB features + RANSAC similarity (robust to the big colour change
between dirty and clean), refined with ECC on edge maps. If neither is
confident we return None and the template falls back to a crossfade.
"""
import os
import cv2
import numpy as np

WORK = 540  # working width for estimation
MIN_TILES = .15  # align.tile_agreement: edges must agree across the frame, not just on average
LINED_UP = .3    # identity scoring this already shows the same structure in the same place
MIN_SCORE = .12  # below this the two visits don't show the same structure: no split reveal (zoom-through cut)


def _edges(img):
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    g = cv2.createCLAHE(2.0, (8, 8)).apply(g)          # dirt vs clean: equalise contrast
    e = cv2.Canny(cv2.GaussianBlur(g, (5, 5), 0), 30, 90)
    return cv2.GaussianBlur(e, (0, 0), 2).astype(np.float32) / 255.0, g


def _pyramid_ecc(eb, ea, M, levels=(4, 2, 1), motion=cv2.MOTION_EUCLIDEAN):
    """Refine M (maps after->before, cv2.warpAffine convention) with ECC.
    ECC solves the inverse map (before coords -> after coords), so invert around it."""
    M = cv2.invertAffineTransform(M).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)
    for lv in levels:
        b = cv2.resize(eb, None, fx=1 / lv, fy=1 / lv, interpolation=cv2.INTER_AREA)
        a = cv2.resize(ea, None, fx=1 / lv, fy=1 / lv, interpolation=cv2.INTER_AREA)
        Ml = M.copy(); Ml[:, 2] /= lv
        try:
            _, Ml = cv2.findTransformECC(b, a, Ml, motion, crit, None, 3)
            M = Ml.copy(); M[:, 2] *= lv
        except cv2.error:
            pass
    return cv2.invertAffineTransform(M).astype(np.float32)


def _grid_search(b, a):
    """Brute-force rotation x translation search on tiny low-pass luminance, then ECC.
    Robust to the dirty->clean colour change, where feature matching fails."""
    q = 8
    bs = cv2.resize(b, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA)
    as_ = cv2.resize(a, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA)
    h, w = bs.shape
    m = 8
    bc = bs[m:-m, m:-m].ravel(); bc = (bc - bc.mean()) / (bc.std() + 1e-6)
    best, bestM = -2, np.eye(2, 3, dtype=np.float32)
    r = int(0.12 * w) + 1
    for ang in np.arange(-4, 4.01, 1.0):
        R = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0).astype(np.float32)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                M = R.copy(); M[0, 2] += dx; M[1, 2] += dy
                wa = cv2.warpAffine(as_, M, (w, h))[m:-m, m:-m].ravel()
                c = float(np.dot((wa - wa.mean()) / (wa.std() + 1e-6), bc)) / bc.size
                if c > best:
                    best, bestM = c, M
    bestM[:, 2] *= q
    return _pyramid_ecc(b, a, bestM, levels=(4, 2, 1))


def tile_agreement(gb, ga, M, nx=3, ny=5):
    """Median over a 3x5 grid of how well edge orientations agree once `ga` is warped by M (WORK-size grey, M in
    the same coordinates). The global score is half low-pass luminance, which any two shots of 'bushes left, path
    in the middle, lawn right' share; a viewpoint change that no similarity can fix (real contractor pairs: a
    walkway from the other side, a deck from three steps back) still scored .38-.56 and got a split that broke the
    path at the divider. True pairs agree tile by tile (placeholder pairs: median .31-.80; those two: .02-.07)."""
    def orient(g):
        g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.5)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        m, th = np.hypot(gx, gy), np.arctan2(gy, gx)
        w = np.clip(m / (np.percentile(m, 70) + 1e-6), 0, 1)
        return np.cos(2 * th) * w, np.sin(2 * th) * w, w
    h, w = gb.shape
    aw = _warp(ga, M, (w, h))
    valid = _warp(np.ones_like(ga), M, (w, h)) > 0
    B, A = orient(gb), orient(aw)
    out = []
    for i in range(ny):
        for j in range(nx):
            sl = (slice(i * h // ny, (i + 1) * h // ny), slice(j * w // nx, (j + 1) * w // nx))
            v = valid[sl]
            if v.mean() < .6:
                continue
            num = ((B[0][sl] * A[0][sl] + B[1][sl] * A[1][sl]) * v).sum()
            den = np.sqrt(((B[2][sl] * v) ** 2).sum() * ((A[2][sl] * v) ** 2).sum()) + 1e-6
            out.append(num / den)
    return float(np.median(out)) if out else 0.0


def warp(img, M, size, **kw):
    """warpAffine for a 2x3 M, warpPerspective for a 3x3 homography (same flags / border either way)."""
    M = np.asarray(M, np.float64)
    return cv2.warpPerspective(img, M, size, **kw) if M.shape == (3, 3) else cv2.warpAffine(img, M, size, **kw)


_warp = warp


def scale_px(M, k):
    """The same warp in k x pixel space (a detail reader decodes the upload at k x the canvas)."""
    M = np.asarray(M, np.float64)
    if M.shape == (3, 3):
        S = np.diag([k, k, 1.0])
        return S @ M @ np.linalg.inv(S)
    M = M.copy()
    M[:, 2] *= k
    return M


def estimate_homography(before_rgb, after_rgb, min_inliers=8, min_cover=.75):
    """Diagnostic for the next alignment step (not used by the renderer yet): a crew back on site a step to the
    side sees the wall in a different perspective, which no similarity/affine lines up (real 'door' pair: tile
    agreement .13 with the best similarity, .62 with a homography). SIFT + ratio test + RANSAC at WORK size.
    -> (H 3x3 float64 mapping after -> before in full-res px, or None, tile agreement, cover) where cover is the
    share of the before frame the warped after still fills."""
    h, w = before_rgb.shape[:2]
    s = WORK / w
    size = (WORK, int(h * s))
    gb = cv2.cvtColor(cv2.resize(before_rgb, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    ga = cv2.cvtColor(cv2.resize(after_rgb, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    sift = cv2.SIFT_create(4000)
    kb, db = sift.detectAndCompute(gb, None)
    ka, da = sift.detectAndCompute(ga, None)
    if db is None or da is None or len(kb) < min_inliers or len(ka) < min_inliers:
        return None, 0.0, 0.0
    good = [m for m, n in (p for p in cv2.BFMatcher().knnMatch(da, db, k=2) if len(p) == 2) if m.distance < .75 * n.distance]
    if len(good) < min_inliers:
        return None, 0.0, 0.0
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    cv2.setRNGSeed(0)                                            # same pair -> same answer
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
    if H is None or inl is None or int(inl.sum()) < min_inliers:
        return None, 0.0, 0.0
    cover = float((_warp(np.ones_like(ga), H, size) > 0).mean())
    tiles = tile_agreement(gb, ga, H)
    S = np.diag([s, s, 1.0])
    Hf = np.linalg.inv(S) @ H @ S
    ok = tiles >= MIN_TILES and cover >= min_cover
    return (Hf if ok else None), float(tiles), cover


def estimate(before_rgb, after_rgb):
    """Returns (M 2x3 float32 in full-res coords, score) or (None, score)."""
    h, w = before_rgb.shape[:2]
    s = WORK / w
    b = cv2.resize(before_rgb, (WORK, int(h * s)), interpolation=cv2.INTER_AREA)
    a = cv2.resize(after_rgb, (WORK, int(h * s)), interpolation=cv2.INTER_AREA)
    eb, gb = _edges(b)
    ea, ga = _edges(a)

    cands = [np.eye(2, 3, dtype=np.float32)]
    orb = cv2.ORB_create(3000)
    kb, db = orb.detectAndCompute(gb, None)
    ka, da = orb.detectAndCompute(ga, None)
    if db is not None and da is not None and len(kb) > 20 and len(ka) > 20:
        matches = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
        if len(matches) >= 12:
            src = np.float32([ka[m.queryIdx].pt for m in matches])
            dst = np.float32([kb[m.trainIdx].pt for m in matches])
            est, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3)
            if est is not None and inl is not None and inl.sum() >= 12:
                cands.append(est.astype(np.float32))

    def corr(M):
        valid = cv2.warpAffine(np.ones_like(ea), M, (eb.shape[1], eb.shape[0])) > .5
        out = 0.0
        for x, y in ((ea, eb), (la, lb)):
            warped = cv2.warpAffine(x, M, (eb.shape[1], eb.shape[0]))
            out += float(np.corrcoef(warped[valid], y[valid])[0, 1]) / 2
        return out

    # coarse structure (lawn edge, walls, roofline) survives the dirty->clean change
    blur = lambda g, k: cv2.GaussianBlur(g.astype(np.float32) / 255, (0, 0), k)
    Mb = np.eye(2, 3, dtype=np.float32)
    for k in (16, 8, 4):
        Mb = _pyramid_ecc(blur(gb, k), blur(ga, k), Mb, levels=(4, 2))
    cands.append(Mb)
    cands.append(_grid_search(blur(gb, 6), blur(ga, 6)))
    lb, la = blur(gb, 6), blur(ga, 6)

    base = corr(cands[0])
    best, score = cands[0], base
    for M0 in cands:
        M = _pyramid_ecc(eb, ea, M0.copy())
        for m in (M0, M):
            sc_ = corr(m)
            if sc_ > score:
                best, score = m, sc_
    M = best
    # sanity: reject wild transforms (>12% shift, >8 deg, >10% scale)
    sc = np.hypot(M[0, 0], M[1, 0])
    ang = np.degrees(np.arctan2(M[1, 0], M[0, 0]))
    shift = np.hypot(M[0, 2], M[1, 2]) / WORK
    # and an absolute floor: on real footage a pair filmed from a different spot (another storey of the wall, a
    # boom swung through the frame) still "improved" on identity by a hair (0.06) and got a split reveal that
    # sliced the machine in two; same-spot placeholder pairs score 0.2 (driveway: grime -> bright concrete) to 0.75
    # identity that already lines up (a landscape pair cut to one shared window, a tripod) is an alignment too:
    # "must beat identity by .03" only guards the low end, where any transform can edge out noise
    lined_up = base >= LINED_UP and score >= MIN_SCORE
    if os.environ.get("ALIGN_DEBUG"): print("align dbg", round(base, 3), round(score, 3), round(float(ang), 2), round(float(sc), 3), round(float(shift), 3))
    if (score < max(base + 0.03, MIN_SCORE) and not lined_up) or abs(ang) > 8 or abs(sc - 1) > .1 or shift > .12:
        return None, score
    if tile_agreement(gb, ga, M) < MIN_TILES:
        return None, score
    # the crew stood a little more square-on, or a little higher, the second time: on the first real same-spot
    # pair (a house wash) the best similarity matched the lattice and the window's left side but left its right
    # side ~2 % of the frame off, and the rinse front visibly broke the window frame as it crossed. A gentle
    # affine (a little shear / one-axis stretch, nothing a camera can't do) takes up most of a small viewpoint
    # change; kept only when it lines up clearly better everywhere and stays close to a similarity.
    Ma = _pyramid_ecc(eb, ea, M.copy(), levels=(2, 1), motion=cv2.MOTION_AFFINE)
    if _gentle(Ma) and corr(Ma) > score + .015 and tile_agreement(gb, ga, Ma) >= tile_agreement(gb, ga, M):
        M, score = Ma, corr(Ma)
    Mf = M.copy()
    Mf[:, 2] /= s
    # zoom in slightly so warped borders never show
    return Mf, score


def _gentle(M, aniso=1.06, shear=.04):
    """True when M's linear part is close to a similarity: singular values within 6 % of each other (one-axis
    stretch) and less than 4 % shear (a viewpoint a step to the side, not a different view)."""
    L = np.asarray(M, np.float64)[:, :2]
    s1, s2 = np.linalg.svd(L, compute_uv=False)
    if not np.all(np.isfinite(L)) or s2 <= 0 or s1 / s2 > aniso:
        return False
    sc = np.sqrt(abs(np.linalg.det(L)))
    R = L / sc
    return abs(R[0, 1] + R[1, 0]) < shear


def _sqrt2(L):
    """Principal square root of a 2x2 matrix with positive real eigenvalues (close to a rotation-scale):
    sqrt(L) = (L + sqrt(det) I) / sqrt(tr + 2 sqrt(det))."""
    d = np.sqrt(np.linalg.det(L))
    return (L + d * np.eye(2)) / np.sqrt(np.trace(L) + 2 * d)


def crop_zoom_for(M, w, h):
    """Smallest centred zoom (>=1) that hides the empty borders created by warping with M."""
    s = 0.25
    mask = warp(np.ones((int(h * s), int(w * s)), np.uint8), scale_px(M, s), (int(w * s), int(h * s)))
    hh, ww = mask.shape
    for z in np.arange(1.0, 1.3, 0.005):
        cw, ch = int(ww / z), int(hh / z)
        x0, y0 = (ww - cw) // 2, (hh - ch) // 2
        if mask[y0:y0 + ch, x0:x0 + cw].min() > 0:
            return float(z) + 0.005
    return 1.3


def meet_halfway(M):
    """Split after->before transform M into (Mb, Ma) so BOTH clips move half-way.
    Halves the zoom needed to hide borders compared with warping only the after clip."""
    Rh = _sqrt2(np.asarray(M, np.float64)[:, :2])      # similarity or gentle affine: half of it each way
    th_ = np.linalg.solve(Rh + np.eye(2), np.asarray(M, np.float64)[:, 2])
    Ah = np.c_[Rh, th_].astype(np.float32)           # after -> midpoint
    Bh = cv2.invertAffineTransform(Ah).astype(np.float32)  # before -> midpoint
    return Bh, Ah


def homography_halfway(H):
    """Split an after->before homography into (Hb, Ha), both 3x3, so each clip takes half of the perspective
    change: Ha = H^(1/2) maps after -> midpoint, Hb = Ha^-1 maps before -> midpoint (Hb . H = Ha). Half the
    magnification each way (real 'door' pair: 1.28x on the after alone, ~1.13x each when split)."""
    H = np.asarray(H, np.float64) / H[2, 2]
    Y, Z = H.copy(), np.eye(3)                  # Denman-Beavers: Y -> H^(1/2) (no scipy on the render boxes)
    for _ in range(30):
        Y, Z = (Y + np.linalg.inv(Z)) / 2, (Z + np.linalg.inv(Y)) / 2
    Ha = Y
    Ha /= Ha[2, 2]
    Hb = np.linalg.inv(Ha)
    return Hb / Hb[2, 2], Ha


MAX_H_ZOOM = 1.2         # a homography that needs more crop than this loses too much of the frame: no split
MAX_H_MAG = 1.3          # nor one that magnifies either clip past this anywhere: a soft, upscaled half next to a
                         # sharp one reads worse than the zoom-through cut (real 'door' pair, shot from much farther
                         # back: >= 1.3x whichever way it is split; stays a cut)


H_BETTER = .05          # tile agreement a homography must add over the accepted similarity to replace it


def _tiles(before_rgb, after_rgb, M):
    """tile_agreement of a full-res warp, measured at WORK size like estimate()."""
    h, w = before_rgb.shape[:2]
    s = WORK / w
    size = (WORK, int(h * s))
    g = lambda x: cv2.cvtColor(cv2.resize(x, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    return tile_agreement(g(before_rgb), g(after_rgb), scale_px(M, s))


def _max_mag(M, w, h):
    """Largest local linear magnification of 3x3 M over a w x h frame (the Jacobian's top singular value)."""
    M = np.asarray(M, np.float64)
    out = 0.0
    for x in np.linspace(0, w, 7):
        for y in np.linspace(0, h, 9):
            d = M[2] @ (x, y, 1)
            u = M[:2] @ (x, y, 1) / d
            J = (M[:2, :2] - np.outer(u, M[2, :2])) / d
            out = max(out, float(np.linalg.svd(J, compute_uv=False)[0]))
    return out


FINAL_TILES, FINAL_MOVED = .22, .02


def _stands(before_rgb, after_rgb, plan):
    """Last look at an accepted plan, as the viewer will see it (both frames warped and cropped): the pieces must agree and
    nothing may have moved. The real deck pair at phone resolution, shot from another spot, slipped past the estimate's own
    gate by a hair (.15): the hook glued the lower half of one photo to the upper half of the other. It reads .12 and
    6.7 % flipped here; the true pairs .30-.82 and 0."""
    h, w = before_rgb.shape[:2]
    size = (WORK, int(round(h * WORK / w)))
    k, z = WORK / w, plan["zoom"]
    Z = np.array([[z, 0, (1 - z) * size[0] / 2], [0, z, (1 - z) * size[1] / 2], [0, 0, 1.0]])
    out = []
    for f, M in ((before_rgb, plan["before"]), (after_rgb, plan["after"])):
        M = scale_px(M, k)
        M = M if M.shape == (3, 3) else np.vstack([M, [0, 0, 1]])
        out.append(warp(cv2.resize(f, size, interpolation=cv2.INTER_AREA), Z @ M, size))
    cb, ca = out
    b, a = (cv2.cvtColor(x, cv2.COLOR_RGB2GRAY) for x in out)
    d = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 3) - cv2.GaussianBlur(b.astype(np.float32), (0, 0), 3)
    d -= np.median(d)
    tiles, flipped = tile_agreement(b, a, np.eye(2, 3)), min((d > 60).mean(), (d < -60).mean())
    if os.environ.get("ALIGN_DEBUG"): print("align final", round(tiles, 3), round(float(flipped), 3))
    return tiles >= FINAL_TILES and flipped <= FINAL_MOVED and not arrived(cb, ca)


def plan_alignment(before_rgb, after_rgb):
    """_plan, kept only when the result really lines up (_stands)."""
    p = _plan(before_rgb, after_rgb)
    if p["ok"] and not _stands(before_rgb, after_rgb, p):
        return dict(before=None, after=None, zoom=1.0, score=p["score"], ok=False, kind=None)
    return p


def _plan(before_rgb, after_rgb):
    """-> dict(before=M|None, after=M|None, zoom=float, score=float, ok=bool, kind="similarity"|"homography")
    M is 2x3 for a similarity / gentle affine, 3x3 when only a homography lines the pair up (filmed a step to
    the side: same wall, different perspective)."""
    h, w = before_rgb.shape[:2]
    M, score = estimate(before_rgb, after_rgb)
    sim = None
    if M is not None:
        Mb, Ma = meet_halfway(M)
        z = max(crop_zoom_for(Mb, w, h), crop_zoom_for(Ma, w, h))
        sim = dict(before=Mb, after=Ma, zoom=z, score=score, ok=True, kind="similarity")
    # a homography too: a step to the side is a perspective change. The best similarity still "aligns" a mild one
    # (tiles agree well enough) but leaves the far side of the frame ~4 % off — the wipe visibly breaks the wall
    # at the divider. Used when it lines up clearly better tile by tile and stays mild.
    H, tiles, cover = estimate_homography(before_rgb, after_rgb)
    if H is not None and (sim is None or tiles > _tiles(before_rgb, after_rgb, M) + H_BETTER):
        # warp the after onto the before, both half-way, or the before onto the after: whichever magnifies least
        I, Hi = np.eye(3), np.linalg.inv(H)
        best = None
        for Bm, Am in ((I, H / H[2, 2]), homography_halfway(H), (Hi / Hi[2, 2], I)):
            z = max(crop_zoom_for(Bm, w, h), crop_zoom_for(Am, w, h))
            mag = max(_max_mag(Bm, w, h), _max_mag(Am, w, h)) * z
            if best is None or mag < best[0]:
                best = (mag, z, Bm, Am)
        mag, z, Bm, Am = best
        if os.environ.get("ALIGN_DEBUG"): print("align H", round(tiles, 2), round(cover, 2), round(z, 3), round(mag, 3))
        if z <= MAX_H_ZOOM and mag <= MAX_H_MAG and (sim is None or z <= sim["zoom"] + .08):
            return dict(before=Bm, after=Am, zoom=z, score=max(score, tiles), ok=True, kind="homography")
    if sim:
        return sim
    return dict(before=None, after=None, zoom=1.0, score=score, ok=False, kind=None)


# ---------- whole-photo registration (run 40): landscape gallery photos taken from (nearly) the same spot ----------
# plan_alignment() judges the 9:16 slices, centred crops where both visits are cut to one shared zoom. A gallery pair
# often lines up as a whole picture and fails there: the real siding pair (after shot ~14 % wider, window .14 vs .15)
# scores .82 tile by tile on the whole photo, but its slices kept too little shared frame, so the reel showed two
# separate cards although the crew had stood in the same spot. Here the before stays as shot, the after is warped onto
# it, and both are cut to the largest card-shaped rectangle they share (anywhere in the frame, not centred).
REG_TILES = .5         # far stricter than MIN_TILES: in a card that is cleaned in place any misfit shows at the front
REG_COVER = .55        # the shared rectangle keeps at least this much of the before's width
MOVED = .01            # share of the picture that flips pale -> dark, and dark -> pale, before something has moved
REG_MAG = 1.7          # and the after is never magnified past this against the before's pixels
CARD_ASPECTS = (968 / 646, 1.67, 1.85)     # the process cards' 3:2 first; wider when the shared strip is low


def card_rect(valid, aspect=CARD_ASPECTS[0], score=None, steps=40):
    """Largest rectangle of `aspect` (w / h) made only of True pixels of `valid`; among equals the one holding
    the most of `score` (a map like valid: where the clean-up shows), and of those the most central.
    -> (x, y, w, h) in px, or None."""
    h, w = valid.shape
    bad = cv2.integral((~valid).astype(np.uint8))
    sc = cv2.integral((score if score is not None else np.zeros((h, w))).astype(np.float64))
    top = float(sc[-1, -1]) + 1e-9
    for k in np.linspace(1, .3, steps):
        rw = min(w, h * aspect) * k
        iw, ih = int(rw), int(rw / aspect)
        if iw < 8 or ih < 8:
            return None
        xs, ys = np.arange(0, w - iw + 1, 2), np.arange(0, h - ih + 1, 2)
        box = lambda I: I[ys + ih][:, xs + iw] - I[ys][:, xs + iw] - I[ys + ih][:, xs] + I[ys][:, xs]
        n = box(bad)
        ok = np.argwhere(n == 0)
        if len(ok):
            off = ((xs[ok[:, 1]] + iw / 2) / w - .5) ** 2 + ((ys[ok[:, 0]] + ih / 2) / h - .5) ** 2
            j, i = ok[int((box(sc)[ok[:, 0], ok[:, 1]] / top - .1 * off).argmax())]
            return int(xs[i]), int(ys[j]), iw, ih
    return None


def _orient(g):
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.5)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    m, th = np.hypot(gx, gy), np.arctan2(gy, gx)
    w = np.clip(m / (np.percentile(m, 70) + 1e-6), 0, 1)
    return np.cos(2 * th) * w, np.sin(2 * th) * w, w


def wide_fit(gb, ga, nx=4, ny=3):
    """(median tile agreement, moved) of two registered grey crops.
    Agreement is measured against the plainer of the two in each tile: mould speckle over a wall's courses adds edges the
    clean wall doesn't have (a perfectly registered, very dirty pair scored .5 against the geometric mean), but the
    clean wall's own edges are still there underneath.
    moved: something stood in a different place the second time (real windows set: the washer himself; a van), or the
    view changed. It turns pale to dark where it went and dark to pale where it was, while a clean-up turns a picture
    one way. A wipe would cut it in two. Bank: the true pairs read 0 / 0, every false one .013-.20 on its smaller side
    except the roof (.004 / .05), whose tiles don't agree (.13)."""
    B, A = _orient(gb), _orient(ga)
    h, w = gb.shape
    c = []
    for i in range(ny):
        for j in range(nx):
            s = (slice(i * h // ny, (i + 1) * h // ny), slice(j * w // nx, (j + 1) * w // nx))
            c.append(float((B[0][s] * A[0][s] + B[1][s] * A[1][s]).sum()
                           / (min((B[2][s] ** 2).sum(), (A[2][s] ** 2).sum()) + 1e-6)))
    d = cv2.GaussianBlur(ga.astype(np.float32), (0, 0), 3) - cv2.GaussianBlur(gb.astype(np.float32), (0, 0), 3)
    d -= np.median(d)
    return float(np.median(c)), bool(min((d > 60).mean(), (d < -60).mean()) > MOVED)


ARRIVED, LEFT = .015, .08  # share of the picture where colour edges appeared / vanished between visits


def _ab(rgb):
    lab = cv2.cvtColor(cv2.GaussianBlur(rgb, (0, 0), 1.2).astype(np.float32) / 255, cv2.COLOR_RGB2Lab)
    return lab[..., 1], lab[..., 2]


def arrived(b_rgb, a_rgb):
    """Something stands in the after that wasn't in the before (or a lot left): edges in colour (Lab a / b) where the
    before had none, and the colour changed under them. The flip test (wide_fit) misses a thing that moved onto where
    another dark thing was: the real windows pair, where the washer's bucket hangs where his leg was and the wipe cut him
    in two. Colour, not brightness: the sun moving between visits throws new shadow edges (dappled shade over a third of
    the after: 7 of 15 bank photos read as moved on grey edges), but a shadow keeps the hue; a bucket, a vest, a van don't.
    A clean-up takes colour edges away (green speckle), never adds them. Bank: windows pair .067; every real same-spot
    pair and the dappled-shade test at most .003; 'left' at most .012 (moss off siding)."""
    E, C = [], []
    for im in (b_rgb, a_rgb):
        x, y = _ab(im)
        m = sum(np.hypot(cv2.Sobel(c, cv2.CV_32F, 1, 0), cv2.Sobel(c, cv2.CV_32F, 0, 1)) for c in (x, y))
        E.append(cv2.GaussianBlur(m, (0, 0), 4))
        C.append(np.stack([cv2.GaussianBlur(c, (0, 0), 3) for c in (x, y)], -1))
    Eb, Ea = E
    ref = .15 * (np.percentile(np.maximum(Eb, Ea), 90) + 1e-3)
    d = C[1] - C[0]
    d -= np.median(d.reshape(-1, 2), 0)
    t = np.hypot(d[..., 0], d[..., 1]) > 8
    come, gone = float(((Ea > 2.5 * Eb + ref) & t).mean()), float(((Eb > 2.5 * Ea + ref) & t).mean())
    if os.environ.get("ALIGN_DEBUG"): print("arrived", round(come, 4), "left", round(gone, 4))
    return come > ARRIVED or gone > LEFT or people_moved(b_rgb, a_rgb)


SAME_PERSON = .3   # IoU of a person's box in the two visits for 'stood still' (a washer shifting his weight: .5-.8)


def people_moved(b_rgb, a_rgb):
    """Someone is in one visit and not at the same place in the other (render/people.py, run 47). The colour test misses a
    grey figure on a grey wall; a wipe across a person who moved cuts them in two whatever their colour. A person who
    stood still in both (a homeowner at the door) passes: the wipe shows them unchanged."""
    from people import people
    pb, pa = people(b_rgb), people(a_rgb)
    if not pb and not pa:
        return False

    def iou(p, q):
        ix = max(0., min(p[3], q[3]) - max(p[1], q[1]))
        iy = max(0., min(p[4], q[4]) - max(p[2], q[2]))
        u = (p[3] - p[1]) * (p[4] - p[2]) + (q[3] - q[1]) * (q[4] - q[2]) - ix * iy
        return ix * iy / u if u > 0 else 0.

    lone = [p for p in pb if not any(iou(p, q) >= SAME_PERSON for q in pa)] + \
           [q for q in pa if not any(iou(q, p) >= SAME_PERSON for p in pb)]
    if os.environ.get("ALIGN_DEBUG"): print("people", pb, pa, "moved" if lone else "still")
    return bool(lone)


def _polish(b, a, H):
    """Refine an after -> before homography on edge maps (a SIFT affine on the real siding pair: .40 -> .88)."""
    eb, ea = _edges(b)[0], _edges(a)[0]
    X = np.linalg.inv(np.asarray(H, np.float64))
    for lv in (2, 1):
        D = np.diag([1 / lv, 1 / lv, 1.0])
        try:
            _, Y = cv2.findTransformECC(cv2.resize(eb, None, fx=1 / lv, fy=1 / lv, interpolation=cv2.INTER_AREA),
                                        cv2.resize(ea, None, fx=1 / lv, fy=1 / lv, interpolation=cv2.INTER_AREA),
                                        (D @ X @ np.linalg.inv(D)).astype(np.float32), cv2.MOTION_HOMOGRAPHY,
                                        (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-6), None, 5)
            X = np.linalg.inv(D) @ Y.astype(np.float64) @ D
        except cv2.error:
            return H
    return np.linalg.inv(X)


PLAIN_TILES = .2       # the tile gate when the matches themselves prove the spot (_consensus)


def _consensus(H, src, dst, w, h):
    """True when the point matches alone prove both pictures show one surface from one spot. Tile agreement needs edges
    under the dirt: pale concrete and stucco have few, so right warps (within a pixel) read .23-.47 and the jobs these
    crews do most fell back to two cards. Chance matches pile up on one spot or scatter; a real pair's fit one
    homography to 1.5 px, many of them (distinct places), all over the picture. Bank: 10 of 11 hard true pairs (test grime on
    real photos) read >= 52 places, >= 37 % of all matches, >= 5 of 12 cells; the 39 false ones at most 38, 60 %, 3."""
    e = np.linalg.norm(cv2.perspectiveTransform(src[None], H.astype(np.float64))[0] - dst, axis=1)
    d = dst[e < 1.5]
    if len(d) < .35 * len(dst):
        return False
    cells = np.zeros((3, 4), int)
    for x, y in d:
        cells[int(np.clip(y * 3 / h, 0, 2)), int(np.clip(x * 4 / w, 0, 3))] += 1
    return len({(int(x) // 3, int(y) // 3) for x, y in d}) >= 45 and int((cells >= 2).sum()) >= 5


def _wide_candidates(b, a):
    """After -> before warps (3x3, WORK-size px) worth testing: SIFT homography, SIFT affine, the edge / ECC estimate.
    Yields (kind, H, proven): proven = _consensus holds."""
    h, w = b.shape[:2]
    gb, ga = cv2.cvtColor(b, cv2.COLOR_RGB2GRAY), cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    eq = cv2.createCLAHE(2.0, (8, 8))
    sift = cv2.SIFT_create(6000)
    kb, db = sift.detectAndCompute(eq.apply(gb), None)
    ka, da = sift.detectAndCompute(eq.apply(ga), None)
    if db is not None and da is not None and len(kb) > 12 and len(ka) > 12:
        good = [m for m, n in (p for p in cv2.BFMatcher().knnMatch(da, db, k=2) if len(p) == 2) if m.distance < .8 * n.distance]
        if len(good) >= 12:
            src, dst = np.float32([ka[m.queryIdx].pt for m in good]), np.float32([kb[m.trainIdx].pt for m in good])
            cv2.setRNGSeed(0)
            H, inl = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
            if H is not None and inl is not None and int(inl.sum()) >= 14:
                yield "homography", H, _consensus(H, src, dst, w, h)
            cv2.setRNGSeed(0)
            A, inl = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=4)
            if A is not None and inl is not None and int(inl.sum()) >= 12 and _gentle(A, 1.15, .1):
                yield "affine", np.vstack([A, [0, 0, 1]]), False
    # few features in common (grey boards -> oiled boards): the edge / ECC estimate, on equal-height strips. The two can
    # have lost a different strip to a label crop (real deck2: the after's bottom 19 %), so top, middle and bottom.
    n = min(h, a.shape[0])
    for u in sorted({0.0, .5, 1.0} if abs(h - a.shape[0]) > 4 else {0.0}):
        yb, ya = int((h - n) * u), int((a.shape[0] - n) * u)
        M, _ = estimate(b[yb:yb + n], a[ya:ya + n])
        if M is not None:
            yield "similarity", np.array([[1, 0, 0], [0, 1, yb], [0, 0, 1.0]]) @ np.vstack([M, [0, 0, 1]]) @ np.array(
                [[1, 0, 0], [0, 1, -ya], [0, 0, 1.0]]), False


def _cleaned_map(gb, gaw, valid):
    """Where the clean-up shows between two registered greys (0..1 per px): tone that changed against the picture's
    overall shift, and fine speckle that is gone (mould on siding barely moves the average tone: the real siding pair
    reads +2 % there, but the wall's texture drops by half). Edges both pictures share cancel out."""
    b, a = gb.astype(np.float32), gaw.astype(np.float32)
    if not valid.any():
        return np.zeros_like(b)
    d = cv2.GaussianBlur(a - b, (0, 0), 6)
    d = np.abs(d - np.median(d[valid]))
    hp = lambda g: cv2.GaussianBlur((g - cv2.GaussianBlur(g, (0, 0), 3)) ** 2, (0, 0), 8) ** .5
    s = np.clip(hp(b) - hp(a), 0, None)
    # sharp edges leave a residue even a pixel off: only where the after is fairly plain does lost texture mean dirt
    s = s * np.clip(1.5 - hp(a) / (np.median(hp(a)[valid]) + 1e-3) / 2, 0, 1)
    out = np.zeros_like(b)
    for m in (d, s):
        lo, hi = np.percentile(m[valid], [40, 98])
        out += np.clip((m - lo) / max(hi - lo, 1e-3), 0, 1) * (1 if hi - lo > 1.5 else 0)
    return np.where(valid, out / 2, 0).astype(np.float32)


def register_wide(before, after, avoid_before=(), avoid_after=(), work=720, out_w=1500, aspects=CARD_ASPECTS, min_out=1080,
                  mask_before=None, mask_after=None, tall=None):
    """Line up two whole photos (RGB). -> dict(before, after (RGB crops of one size, one of `aspects`, min_out..out_w wide),
    tiles, cover, kind) or None when they weren't taken from the same spot. avoid_*: boxes (x, y, w, h in px of that
    photo: kept burned-in labels) the shared rectangle must leave out. mask_*: bool map (any size) of the part of that
    picture that stays filled for the whole clip once a handheld take is locked to its first frame (video).
    tall: (aspect, min px): a taller cut than `aspects`, taken when it is at least that many of the before's px wide.
    Also returns warp_before / warp_after: the 3x3 warps from each picture's own px to the crop, for a clip's frames."""
    hb, wb = before.shape[:2]
    ha, wa = after.shape[:2]
    sb, sa = work / wb, work / wa
    b = cv2.resize(before, (work, int(round(hb * sb))), interpolation=cv2.INTER_AREA if sb < 1 else cv2.INTER_CUBIC)
    a = cv2.resize(after, (work, int(round(ha * sa))), interpolation=cv2.INTER_AREA if sa < 1 else cv2.INTER_CUBIC)
    h = b.shape[0]
    gb, ga = cv2.cvtColor(b, cv2.COLOR_RGB2GRAY), cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    va, vb = np.ones(a.shape[:2], np.uint8), np.ones(b.shape[:2], np.uint8)
    for m, boxes, s in ((vb, avoid_before, sb), (va, avoid_after, sa)):
        for x, y, w_, h_ in boxes:
            p = 6
            m[max(0, int(y * s) - p):int((y + h_) * s) + p, max(0, int(x * s) - p):int((x + w_) * s) + p] = 0
    for m, keep in ((vb, mask_before), (va, mask_after)):
        if keep is not None:
            m[cv2.resize(keep.astype(np.uint8), m.shape[::-1], interpolation=cv2.INTER_NEAREST) == 0] = 0
    best = None
    dbg = os.environ.get("ALIGN_DEBUG")
    for kind, H0, proven in _wide_candidates(b, a):
        if best and (best["tiles"] > .5 or best["proven"]):
            break                                       # already a clear fit: skip the slow estimates
        for Hm in (H0, _polish(b, a, H0)):
            if proven and best and best["proven"]:
                break                                   # matched to the pixel already: polishing on dirt's edges only drifts
            if abs(Hm[2, 2]) < 1e-9 or not np.all(np.isfinite(Hm)):
                continue
            Hm = Hm / Hm[2, 2]
            valid = (warp(va, Hm, (work, h), flags=cv2.INTER_NEAREST) > 0) & (vb > 0)
            valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=1) > 0
            # the shape that shows the most of the shared picture (a wider card must win clearly: 3:2 is the family)
            dirt = _cleaned_map(gb, _warp(ga, Hm, (work, h)), valid)
            rs = [(q[2] * q[3] * (1 if i == 0 else .92), q) for i, q in enumerate(card_rect(valid, v, dirt) for v in aspects) if q]
            if not rs:
                continue
            x, y, rw, rh = r = max(rs)[1]
            T = np.array([[1, 0, -x], [0, 1, -y], [0, 0, 1.0]])
            tiles, moved = wide_fit(gb[y:y + rh, x:x + rw], _warp(ga, T @ Hm, (rw, rh)), *((4, 3) if rw >= rh else (3, 5)))
            moved = moved or (tiles >= PLAIN_TILES and arrived(b[y:y + rh, x:x + rw], _warp(a, T @ Hm, (rw, rh))))
            mag = _max_mag(Hm, a.shape[1], a.shape[0]) * sa / sb   # the after's own pixels against the before's
            cover = max(rw / work, rh / h)
            if dbg: print("wide", kind, r, "tiles", round(tiles, 3), "moved", moved, "cover", round(cover, 2), "mag", round(mag, 2))
            gate = PLAIN_TILES if proven else REG_TILES
            if tiles >= gate and not moved and cover >= REG_COVER and mag <= REG_MAG and (best is None or tiles > best["tiles"]):
                q = card_rect(valid, tall[0], dirt) if tall else None
                if q and q[2] / sb >= tall[1]:
                    X, Y, QW, QH = q
                    fit = wide_fit(gb[Y:Y + QH, X:X + QW], _warp(ga, np.array([[1, 0, -X], [0, 1, -Y], [0, 0, 1.0]]) @ Hm, (QW, QH)), 3, 3)
                    if fit[0] >= gate and not fit[1]:
                        r = x, y, rw, rh = q
                col = dirt[y:y + rh, x:x + rw].sum(0)
                row = dirt[y:y + rh, x:x + rw].sum(1)
                # middle of the clean-up (half of the lost dirt on either side), for the end card's tighter cut
                mids = [float(np.searchsorted(np.cumsum(v), v.sum() / 2) / len(v)) if v.sum() > 0 else .5 for v in (col, row)]
                lw = max(3, int(rw * .19) | 1)              # the lane-wide column that loses the most dirt (hook teaser)
                m = np.convolve(col, np.ones(lw) / lw, "valid")
                best = dict(kind=kind, H=Hm, rect=r, tiles=tiles, cover=cover, mid=mids, proven=proven, lane=(int(m.argmax()) + lw / 2) / rw)
    if best is None:
        return None
    x, y, rw, rh = best["rect"]
    ow = int(round(min(out_w, max(min_out, rw / sb)) / 2)) * 2
    oh = int(round(ow * rh / rw / 2)) * 2
    k = ow / rw
    C = np.diag([k, k, 1.0]) @ np.array([[1, 0, -x], [0, 1, -y], [0, 0, 1.0]])     # work px of the before -> card px
    flags = dict(flags=cv2.INTER_AREA if k * sb < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    Wb, Wa = C @ np.diag([sb, sb, 1.0]), C @ best["H"] @ np.diag([sa, sa, 1.0])
    return dict(before=warp(before, Wb, (ow, oh), **flags), after=warp(after, Wa, (ow, oh), **flags), warp_before=Wb, warp_after=Wa,
                lane=round(float(best["lane"]), 3), mid=[round(v, 3) for v in best["mid"]], px=round(rw / sb, 1), tiles=round(best["tiles"], 3), cover=round(best["cover"], 3), kind=best["kind"])
