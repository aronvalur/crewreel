"""Lock a handheld clip to its first frame ("tripod look").

The before/after split only reads as agency work when the two shots stay registered for
the whole reveal. align.py registers frame 0 of after onto frame 0 of before; this module
removes each clip's own handheld drift so that registration holds on every frame.

track(path) -> list of 3x3 matrices S_k (2x3 from the rigid fallback; cv2 warp convention) that map
frame k onto frame 0, in full-resolution coordinates.
"""
import numpy as np
import cv2

import ingest

SW, SH = 270, 480          # tracking resolution (1/4)


def _gray(f):
    g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    return cv2.GaussianBlur(g, (0, 0), 1.2)


def _track_rigid(path, seconds=None, fps=30):
    """Drift and roll only, from the whole picture (ECC): for a surface with next to no corners to follow."""
    frames = [_gray(f) for f in ingest.decode(path, [], SW, SH, fps=fps, limit=seconds)]
    if not frames:
        return []
    ref = frames[0]
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-5)
    M = np.eye(2, 3, dtype=np.float32)       # ECC: maps ref coords -> frame k coords
    params = [(0.0, 0.0, 0.0)]
    for g in frames[1:]:
        try:
            _, M = cv2.findTransformECC(ref, g, M.copy(), cv2.MOTION_EUCLIDEAN, crit, None, 5)
        except cv2.error:
            pass                              # keep the previous estimate (spray / occlusion)
        params.append((float(np.arctan2(M[1, 0], M[0, 0])), float(M[0, 2]), float(M[1, 2])))
    p = np.array(params)
    # light temporal smoothing removes estimation jitter without letting drift back in
    k = np.array([1, 2, 3, 2, 1], np.float32); k /= k.sum()
    pad = np.pad(p, ((2, 2), (0, 0)), mode="edge")
    p = np.stack([np.convolve(pad[:, i], k, "valid") for i in range(3)], 1)
    out = []
    s = W_SCALE = 1080 / SW
    for th, tx, ty in p:
        F = np.float32([[np.cos(th), -np.sin(th), tx * s], [np.sin(th), np.cos(th), ty * s]])  # ref -> k
        out.append(cv2.invertAffineTransform(F).astype(np.float32))                             # k -> ref
    return out


def _smooth(params):
    """Light temporal smoothing (5 frames) removes estimation jitter without letting drift back in."""
    p = np.array(params)
    k = np.array([1, 2, 3, 2, 1], np.float64); k /= k.sum()
    pad = np.pad(p, ((2, 2), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, i], k, "valid") for i in range(p.shape[1])], 1)


def _settle(ref, g, F, steps=12):
    """Polish ref -> frame homography F (px of twice these half-size greys) on the whole picture. Corners alone leave
    plain siding to guesswork: a clean wall has courses (edges, no corners) on one whole side, and there the corner fit
    drifted ~10 px. The courses pin it. Kept only when it stays near F (spray or a person can pull it away)."""
    D = np.diag([.5, .5, 1.0])
    X = (D @ F @ np.linalg.inv(D)).astype(np.float32)
    try:
        _, Y = cv2.findTransformECC(ref, g, X.copy(), cv2.MOTION_HOMOGRAPHY,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, steps, 1e-6), None, 3)
    except cv2.error:
        return F
    h, w = ref.shape
    c = np.float32([[[0, 0]], [[w, 0]], [[w, h]], [[0, h]]])
    if np.abs(cv2.perspectiveTransform(c, Y) - cv2.perspectiveTransform(c, X)).max() > .025 * max(w, h):
        return F
    Y = np.linalg.inv(D) @ Y.astype(np.float64) @ D
    return Y / Y[2, 2]


def _misfit(ref, g, F):
    """Mean grey difference between half-size ref and g looked up through F (as in _settle), trimmed: what moves by itself
    (spray, a person) shouldn't decide."""
    D = np.diag([.5, .5, 1.0])
    X = D @ F @ np.linalg.inv(D)
    w = cv2.warpPerspective(g, X, ref.shape[::-1], flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    d = cv2.absdiff(ref, w).ravel()
    return float(np.mean(np.sort(d)[:int(.9 * d.size)]))


def track(path, seconds=None, fps=30, pre=(), size=(1080, 1920), work=720):
    """Per-frame lock onto the first frame, following the surface itself (run 43): a step forward or a turning phone (a
    perspective change) is taken out too, not only drift and roll. `size`: px of the picture the matrices are for: the
    mezzanine, or a landscape upload's whole frame with `pre` = its ffmpeg input filters. A rigid lock left ~8 px at the
    far corner after 4 s of a slow walk-up: at the wipe's edge every siding course broke.
    Corners of the first frame are found again in each frame (LK from the last position, always against frame 0, so errors
    don't add up); RANSAC leaves out what moves by itself. -> list of 3x3 (frame k -> frame 0, size px)."""
    work = work if size[0] > size[1] else 540
    h = max(2, int(round(work * size[1] / size[0] / 2)) * 2)
    gs = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (0, 0), 1.0)
          for f in ingest.decode(path, list(pre), work, h, fps=fps, limit=seconds)]
    if not gs:
        return []
    ref = gs[0]
    pts = cv2.goodFeaturesToTrack(ref, 900, .004, 9)
    lk = dict(winSize=(25, 25), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, .005))
    half = cv2.resize(ref, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    lost = 0
    F, out = np.eye(3), [np.eye(3).ravel()]                          # F: ref -> frame k
    for g in gs[1:]:
        N = None
        if pts is not None and len(pts) >= 12:
            guess = cv2.perspectiveTransform(pts, F).astype(np.float32)
            q, ok, _ = cv2.calcOpticalFlowPyrLK(ref, g, pts, guess.copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **lk)
            back, ok2, _ = cv2.calcOpticalFlowPyrLK(g, ref, q, pts.copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **lk)
            good = (ok[:, 0] > 0) & (ok2[:, 0] > 0) & (np.abs(back - pts).max((1, 2)) < .5)
            a, b = pts[good], q[good]
            if len(a) >= 12:
                # a homography only where the points surround the picture; else its far corner is a guess
                wide = cv2.contourArea(cv2.convexHull(a)) > .35 * work * h and len(a) >= 30
                cv2.setRNGSeed(0)
                if wide:
                    N, inl = cv2.findHomography(a, b, cv2.RANSAC, 1.0)
                else:
                    N, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=1.0)
                    N = None if N is None else np.vstack([N, [0, 0, 1]])
                if N is not None and (inl.sum() < max(10, .3 * len(a)) or not .6 < np.linalg.det(N[:2, :2]) < 1.7):
                    N = None
        lost += N is None
        # the corner fit now and then picks a wrong plane for a few frames (repeating courses: 38 px off at one corner,
        # a visible lurch), so it only leads when it explains the frame better than simply staying where we were
        hg = cv2.resize(g, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        starts = [F] + ([N / N[2, 2]] if N is not None else [])
        N = min(starts, key=lambda X: _misfit(half, hg, X))
        N = min([N, _settle(half, hg, N)], key=lambda X: _misfit(half, hg, X))
        F = N
        out.append(F.ravel())
    if lost > .3 * len(gs) and tuple(size) == (1080, 1920):
        return _track_rigid(path, seconds, fps)
    K = np.diag([size[0] / work, size[1] / h, 1.0])
    Ki = np.linalg.inv(K)
    return [(lambda X: X / X[2, 2])(np.linalg.inv(K @ q.reshape(3, 3) @ Ki)) for q in _smooth(out)]


def compose(A, B):
    """A after B, each 2x3 (warpAffine convention) or 3x3 (a homography); 3x3 if either is."""
    A, B = np.asarray(A, np.float64), np.asarray(B, np.float64)
    if A.shape == (3, 3) or B.shape == (3, 3):
        C = (A if A.shape == (3, 3) else np.vstack([A, [0, 0, 1]])) @ (B if B.shape == (3, 3) else np.vstack([B, [0, 0, 1]]))
        return C / C[2, 2]
    return (np.vstack([A, [0, 0, 1]]) @ np.vstack([B, [0, 0, 1]]))[:2].astype(np.float32)
