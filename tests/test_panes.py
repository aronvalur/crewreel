"""Window reveal: one squeegee per real pane, stopping at the mullions."""
import os, sys
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import panes  # noqa: E402

W, H = 1080, 1920


def scene(seed=0, dirt=False):
    """Garden seen through glass: soft green/blue blobs (what a phone sees behind a window)."""
    r = np.random.default_rng(seed)
    n = cv2.GaussianBlur(r.random((H // 8, W // 8)).astype(np.float32), (0, 0), 3)
    n = cv2.resize((n - n.min()) / (np.ptp(n) + 1e-6), (W, H))
    img = np.empty((H, W, 3), np.float32)
    img[:] = np.array([120, 150, 190], np.float32)
    img = img * (1 - n[..., None]) + np.array([50, 110, 55], np.float32) * n[..., None]
    if dirt:
        spots = cv2.GaussianBlur((r.random((H, W)) > .995).astype(np.float32), (0, 0), 4) * 60
        img = img * .85 + 30 + spots[..., None]
    return img


def window(xs=(.45,), ys=(.52,), bar=36, colour=(235, 235, 230), xslope=0.0, yslope=0.0, seed=0, dirt=False):
    img = scene(seed, dirt)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for x in xs:
        img[np.abs(xx - (x * W + xslope * (yy - H / 2))) < bar / 2] = colour
    for y in ys:
        img[np.abs(yy - (y * H + yslope * (xx - W / 2))) < bar / 2] = colour
    return np.clip(img, 0, 255).astype(np.uint8)


def _on(cuts, want, tol=.01):
    inner = cuts[1:-1]
    return len(inner) == len(want) and all(abs(a - b) < tol for a, b in zip(inner, want))


def test_two_by_two_white_mullions():
    g = panes.grid(window())
    assert g is not None
    assert _on(g["xs"], [.45]) and _on(g["ys"], [.52])
    assert g["xs"][0] == 0 and g["xs"][-1] == 1 and g["ys"][0] == 0 and g["ys"][-1] == 1
    assert abs(g["xslope"]) < .01 and abs(g["yslope"]) < .01


def test_dark_frames_three_columns():
    g = panes.grid(window(xs=(.33, .66), ys=(), colour=(30, 28, 26), bar=28))
    assert g is not None and _on(g["xs"], [.33, .66]) and g["ys"] == [0, 1]


def test_tilted_window_reports_slopes():
    g = panes.grid(window(xslope=.04, yslope=-.03))
    assert g is not None and _on(g["xs"], [.45], .015) and _on(g["ys"], [.52], .015)
    assert abs(g["xslope"] - .04) < .012 and abs(g["yslope"] + .03) < .012


def test_dirty_before_agrees_with_clean_after():
    g = panes.grid(window(seed=1), window(seed=2, dirt=True))
    assert g is not None and _on(g["xs"], [.45]) and _on(g["ys"], [.52])


def test_bars_only_in_one_visit_are_dropped():
    # something leaning across the glass in the after shot only (a ladder rung, a hose) is not a mullion
    g = panes.grid(window(xs=(.45, .75)), window(xs=(.45,), seed=3))
    assert g is not None and _on(g["xs"], [.45])


def test_one_big_pane_has_no_grid():
    assert panes.grid(window(xs=(), ys=())) is None


def test_siding_is_not_a_window():
    # lap siding: many evenly spaced lines -> a pattern, not panes
    assert panes.grid(window(xs=(), ys=tuple(np.arange(.08, 1, .08)), colour=(90, 90, 92), bar=14)) is None


def test_sliver_panes_are_ignored():
    # a bar hugging the frame edge (the window's outer frame) does not make a pane
    g = panes.grid(window(xs=(.05, .5), ys=()))
    assert g is not None and _on(g["xs"], [.5])


def test_bar_widths_are_measured():
    g = panes.grid(window(bar=40))
    assert len(g["xw"]) == 1 and len(g["yw"]) == 1
    assert abs(g["xw"][0] * W - 40) < 8 and abs(g["yw"][0] * H - 40) < 8
