"""The split reveal must stay registered for the whole reveal, not only on frame 0.

Registration = align.py (frame 0 of after onto frame 0 of before, tested in test_pipeline)
+ stabilize.py (every frame of each clip locked onto its own frame 0, tested here)."""
import os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render, stabilize  # noqa: E402


def shift_px(a, b):
    """Shift between two frames of the same take (px), phase correlation on a central crop."""
    g = lambda x: cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (540, 960),
                             interpolation=cv2.INTER_AREA)[200:-200, 120:-120].astype(np.float32)
    win = cv2.createHanningWindow((300, 560), cv2.CV_32F)
    (dx, dy), _ = cv2.phaseCorrelate(g(a), g(b), win)
    return 2 * float(np.hypot(dx, dy))


@pytest.mark.slow
def test_handheld_takes_are_locked_to_frame_zero(tmp_path):
    foot = tmp_path / "f"
    subprocess.run([sys.executable, f"{ROOT}/scripts/gen_placeholder.py", "pavers", str(foot)], check=True,
                   capture_output=True)
    ts = np.arange(.25, 4, .25)
    for name in ("before", "after"):
        p = str(foot / f"{name}.mp4")
        S = stabilize.track(p, 4)
        assert len(S) >= 110
        locked, loose = render.Clip(p, 30, stab=S), render.Clip(p, 30)
        f0 = locked.frame(0)
        worst_locked = max(shift_px(f0, locked.frame(t)) for t in ts)
        worst_loose = max(shift_px(loose.frame(0), loose.frame(t)) for t in ts)
        print(f"{name}: drift {worst_loose:.1f}px -> {worst_locked:.1f}px")
        assert worst_loose > 8                     # the take really is handheld
        assert worst_locked < 2.0                  # ... and now holds like a tripod


def test_compose_order():
    A = np.float32([[1, 0, 10], [0, 1, 0]])
    B = np.float32([[0, -1, 0], [1, 0, 0]])        # 90 deg
    p = np.array([1, 0, 1], np.float32)
    np.testing.assert_allclose(stabilize.compose(A, B) @ p, A @ np.r_[B @ p, 1])


def test_alignment_needs_shared_structure_not_just_a_better_score_than_identity():
    """Two visits that don't show the same structure (another storey of the wall, a boom swung through) must not
    get a split reveal even if some transform beats identity by a hair: absolute floor align.MIN_SCORE."""
    import align, cv2
    rng = np.random.default_rng(5)
    b = cv2.resize(rng.random((24, 14)).astype(np.float32), (540, 960)) * 200
    a = cv2.resize(rng.random((24, 14)).astype(np.float32), (540, 960)) * 200
    rgb = lambda g: np.repeat(g.astype(np.uint8)[..., None], 3, 2)
    p = align.plan_alignment(rgb(b), rgb(a))
    assert not p["ok"] and p["score"] < align.MIN_SCORE
    p = align.plan_alignment(rgb(b), rgb(np.roll(b, 12, 1)))
    assert p["ok"] and p["score"] > align.MIN_SCORE


def test_a_viewpoint_change_no_similarity_can_fix_is_not_aligned():
    """Real pairs shot from another spot (a walkway from its other side) scored .38 overall — the low-pass half of the
    score matches any similar layout — and got a split that broke the path at the divider. Edges must agree tile by
    tile (align.tile_agreement)."""
    import align, cv2
    rng = np.random.default_rng(11)
    g = cv2.resize(rng.random((60, 34)).astype(np.float32), (540, 960)) * 120 + 60
    for _ in range(40):                                                     # objects with edges
        x, y = rng.integers(0, 500), rng.integers(0, 920)
        cv2.rectangle(g, (int(x), int(y)), (int(x + rng.integers(20, 90)), int(y + rng.integers(20, 90))),
                      float(rng.integers(0, 255)), -1)
    src = np.float32([[0, 0], [540, 0], [540, 960], [0, 960]])
    dst = np.float32([[-160, 120], [620, -60], [560, 1010], [-40, 880]])       # walked round to the side
    other = cv2.warpPerspective(g, cv2.getPerspectiveTransform(src, dst), (540, 960), borderMode=cv2.BORDER_REFLECT)
    rgb = lambda a: np.repeat(np.clip(a, 0, 255).astype(np.uint8)[..., None], 3, 2)
    I = np.eye(2, 3, dtype=np.float32)
    assert align.tile_agreement(g, other, I) < align.MIN_TILES < .3 < align.tile_agreement(g, g * .8 + 30, I)
    assert not align.plan_alignment(rgb(g), rgb(other))["ok"]
    assert align.plan_alignment(rgb(g), rgb(np.roll(g, 9, 0) * .8 + 30))["ok"]  # same spot, brighter: still fine


def _textured(seed):
    import cv2
    rng = np.random.default_rng(seed)
    g = cv2.resize(rng.random((60, 34)).astype(np.float32), (540, 960)) * 120 + 60
    for _ in range(60):
        x, y = rng.integers(0, 500), rng.integers(0, 920)
        cv2.rectangle(g, (int(x), int(y)), (int(x + rng.integers(20, 90)), int(y + rng.integers(20, 90))),
                      float(rng.integers(0, 255)), -1)
    return g


def test_a_step_to_the_side_lines_up_with_a_homography():
    """Back on site a step to the side: the same wall in a slightly different perspective. No similarity or gentle
    affine lines that up (the split would break the wall at the divider), so it used to fall back to the cut; a
    homography lines it up when it stays mild (crop <= MAX_H_ZOOM, magnification <= MAX_H_MAG)."""
    import align, cv2
    g = _textured(3)
    src = np.float32([[0, 0], [540, 0], [540, 960], [0, 960]])
    dst = np.float32([[-30, 22], [556, -14], [548, 978], [-12, 946]])        # a step left, phone a touch lower
    P = cv2.getPerspectiveTransform(src, dst)
    after = cv2.warpPerspective(g, P, (540, 960), borderMode=cv2.BORDER_REFLECT) * .85 + 25   # and brighter
    rgb = lambda a: np.repeat(np.clip(a, 0, 255).astype(np.uint8)[..., None], 3, 2)
    p = align.plan_alignment(rgb(g), rgb(after))
    assert p["ok"] and p["kind"] == "homography", p.get("kind")
    assert p["zoom"] <= align.MAX_H_ZOOM
    # registered: both warped into the shared view, the same scene point lands on the same pixel (< 1.5 px)
    for x, y in ((100, 150), (440, 200), (270, 480), (90, 800), (450, 850)):
        pa = P @ (x, y, 1); pa = pa[:2] / pa[2]                                 # where the point is in the after
        qb = p["before"] @ (x, y, 1); qa = p["after"] @ (*pa, 1)
        assert np.hypot(*(qb[:2] / qb[2] - qa[:2] / qa[2])) < 1.5


def test_homography_halfway_composes_to_the_full_homography():
    import align
    H = np.array([[.95, .03, -20], [-.05, 1.08, -30], [-2e-5, 1e-5, 1]])
    Hb, Ha = align.homography_halfway(H)
    C = np.linalg.inv(Hb) @ Ha
    np.testing.assert_allclose(C / C[2, 2], H, atol=1e-6)


def test_homography_warps_flow_through_compose_crop_and_render_space():
    import align, focus
    H = np.array([[1.02, .01, -8], [-.01, 1.03, -12], [1e-5, 0, 1]])
    S = np.float32([[1, 0, 3], [0, 1, -2]])
    C = stabilize.compose(H, S)
    assert C.shape == (3, 3)
    p = np.array([100., 200., 1.])
    q = C @ p; r = H @ np.r_[S @ p, 1]
    np.testing.assert_allclose(q[:2] / q[2], r[:2] / r[2], atol=1e-6)
    assert 1.0 < align.crop_zoom_for(H, 1080, 1920) < 1.1
    np.testing.assert_allclose(align.scale_px(H, 2) @ (200, 400, 1) / (align.scale_px(H, 2) @ (200, 400, 1))[2],
                               np.r_[2 * (H @ p)[:2] / (H @ p)[2], 1], atol=1e-6)
    img = np.zeros((1920, 1080, 3), np.uint8)
    assert focus.to_render_space(img, H, 1.05).shape == (1920, 1080, 3)
