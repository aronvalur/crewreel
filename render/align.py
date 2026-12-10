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


def plan_alignment(before_rgb, after_rgb):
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
