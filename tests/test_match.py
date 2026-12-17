"""Before/after colour match: unchanged things (sky, windows, trim) match; the clean-up itself is kept."""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import match  # noqa: E402

W, H = 1080, 1920


def scene(seed=0):
    r = np.random.default_rng(seed)
    img = np.zeros((H, W, 3), np.float32)
    img[:500] = (150, 185, 225)                                   # sky
    img[500:] = (128, 124, 118)                                   # grimy wall
    img[(np.arange(H) % 60 < 4) & (np.arange(H) > 500)] *= .7     # board joints
    img[700:1100, 300:780] = (52, 60, 72)                         # window
    img[1500:] = (70, 120, 60)                                    # lawn
    img += r.normal(0, 4, (H, W, 1))
    return np.clip(img, 0, 255).astype(np.uint8)


def clean(img):
    a = img.astype(np.float32)
    a[1150:1480, 100:1000] = np.clip(a[1150:1480, 100:1000] * 1.45 + 10, 0, 255)   # the washed band
    return a.astype(np.uint8)


def relight(img, gain):
    return match.apply(img, match.lut_for(gain))


def L(img, sl):
    import cv2
    return cv2.cvtColor(img, cv2.COLOR_RGB2LAB)[sl][..., 0].astype(np.float32).mean()


def test_unchanged_parts_match_and_the_clean_up_stays():
    b = scene()
    a = relight(clean(b), (1.18 * 1.06, 1.18, 1.18 * .92))      # after: brighter and warmer (sun came out)
    m = match.estimate(b, a)
    assert m["why"] == "matched" and m["gain"][0] > m["gain"][2]
    bb, aa = match.apply(b, m["before_lut"]), match.apply(a, m["after_lut"])
    for sl in (np.s_[:450], np.s_[750:1050, 350:730], np.s_[1550:]):          # sky, window, lawn
        assert abs(L(aa, sl) - L(bb, sl)) < 2.5, sl
        assert np.abs(aa[sl].reshape(-1, 3).mean(0) - bb[sl].reshape(-1, 3).mean(0)).max() < 6
    band = np.s_[1200:1450, 150:950]
    raw = L(clean(b), band) - L(b, band)                                         # the real clean-up
    assert L(aa, band) - L(bb, band) > .8 * raw


def test_identical_light_needs_no_correction():
    b = scene()
    m = match.estimate(b, clean(b))
    assert m["after_lut"] is None and m["gain"] == [1.0, 1.0, 1.0]


def test_never_undoes_a_clean_up_that_fills_the_frame():
    """Whole wall washed (nothing much else in shot): the 'stable' pixels are mostly wall, so a naive match
    would grade the clean-up away. The safety keeps most of it."""
    b = scene()
    b[:500] = b[600:1100]                                          # no sky
    a = b.astype(np.float32)
    a[:1500] = np.clip(a[:1500] * 1.35 + 8, 0, 255)               # everything but the lawn got cleaned
    a = a.astype(np.uint8)
    m = match.estimate(b, a)
    bb = match.apply(b, m["before_lut"]) if m["before_lut"] is not None else b
    aa = match.apply(a, m["after_lut"]) if m["after_lut"] is not None else a
    wall = np.s_[1150:1450, 100:1000]
    assert L(aa, wall) - L(bb, wall) >= .6 * (L(a, wall) - L(b, wall)) - .5


def test_lut_is_identity_at_unit_gain_and_monotonic():
    lut = match.lut_for((1, 1, 1))
    assert (lut[:, 0] == np.arange(256)).all()
    lut = match.lut_for((1.3, .8, 1.0))
    assert (np.diff(lut.astype(int), axis=0) >= 0).all()


def test_mixed_change_is_left_alone():
    """Most of the frame cleaned + an untouched lawn: no consistent light change, so no grade at all
    (a grade here would tint the lawn and shrink the clean-up)."""
    b = scene()
    b[:500] = b[600:1100]
    a = b.astype(np.float32)
    a[:1500] = np.clip(a[:1500] * 1.35 + 8, 0, 255)
    m = match.estimate(b, a.astype(np.uint8))
    assert m["after_lut"] is None and "not uniform" in m["why"]


def test_level_lifts_a_dull_photo_and_leaves_a_bright_one():
    """Unaligned pairs: the phone meters a clean white fence darker than the dirty one; each photo is brought to a normal
    exposure on its own highlights, never relative to the other."""
    g = np.tile(np.linspace(20, 190, 400, dtype=np.float32)[None, :, None], (300, 1, 3)).astype(np.uint8)
    lut = match.level(g)
    out = match.apply(g, lut)
    assert 20 < np.percentile(out, 98) - np.percentile(g, 98) < 40
    assert out.max() < 255 and np.all(np.diff(out[0, :, 0].astype(int)) >= 0)      # nothing clipped, order kept
    assert np.all(lut[:, 0] == lut[:, 1]) and np.all(lut[:, 1] == lut[:, 2])       # exposure only, no colour cast
    assert match.level(np.full((300, 400, 3), 235, np.uint8)) is None               # already bright
    assert match.level(np.full((300, 400, 3), 30, np.uint8)) is None                # night: leave it


def test_lined_up_pair_is_lifted_together():
    """One exposure lift for both visits, from the brighter one: never relative, nothing on an already bright pair."""
    r = np.random.default_rng(2)
    a = np.clip(r.normal(150, 18, (400, 300, 3)), 0, 190).astype(np.uint8)
    b = np.clip(a * .8, 0, 255).astype(np.uint8)
    lb, la = match.lift_pair(b, a)
    assert np.array_equal(lb, la) and match._p98(match.apply(a, la)) > match._p98(a) + 12
    white = np.full((400, 300, 3), 235, np.uint8)
    assert match.lift_pair(b, white) == (None, None)
    half = match.lut_for([.9] * 3)
    lb, la = match.lift_pair(b, a, half, None)
    assert (lb <= la).all()                            # rides on top of the match, keeps its order
