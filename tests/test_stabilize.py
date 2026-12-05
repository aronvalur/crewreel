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
