"""The nozzle on a spray photo (run 62): a colour-coded quick-connect tip is the one small vivid blob on a muted photo;
the pan and the close keep it in frame with the fan opening ahead of it. Anything else vivid (leaves, grass, sky, a
surface cleaner) finds nothing, and the old subject framing decides."""
import os, sys
import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest

BANK = os.path.join(ROOT, "footage_cc", "bank")


def spray_photo(w=3000, h=2000, tip=(.3, .47), tip_bgr=(40, 190, 40), r=.022, extra=()):
    """Grey concrete, a dark wand from the top-left corner to the tip, a coloured tip, a pale fan opening to the right."""
    rng = np.random.default_rng(5)
    a = np.full((h, w, 3), 128, np.float32) + rng.normal(0, 8, (h, w, 1)).astype(np.float32)
    tx, ty = int(tip[0] * w), int(tip[1] * h)
    cv2.line(a, (0, int(.05 * h)), (tx, ty), (60, 65, 70), int(.03 * h))
    fan = np.array([[tx, ty], [int(tx + .35 * w), int(ty + .25 * h)], [int(tx + .25 * w), int(ty + .45 * h)]], np.int32)
    cv2.fillPoly(a, [fan], (225, 225, 225))
    cv2.circle(a, (tx, ty), int(r * h), tip_bgr, -1)
    for (x, y, c, rr) in extra:
        cv2.circle(a, (int(x * w), int(y * h)), int(rr * h), c, -1)
    return cv2.cvtColor(np.clip(a, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB)


def inside(crop, x, margin=.08):
    w = crop[2] - crop[0]
    return crop[0] + margin * w <= x <= crop[2] - margin * w


@pytest.mark.parametrize("bgr", [(40, 190, 40), (40, 40, 210), (30, 200, 230)])     # green 25, red 0, yellow 15
def test_a_colour_coded_tip_is_found(bgr):
    t = ingest.photo_tip(spray_photo(tip_bgr=bgr))
    assert t is not None and abs(t[0] - .3) < .02 and abs(t[1] - .47) < .02


@pytest.mark.parametrize("extra", [
    [(.7, .2, (20, 90, 200), .02), (.8, .8, (20, 110, 210), .018), (.15, .85, (30, 80, 190), .02)],  # leaves
    [(.5, .1, (230, 160, 60), .2)],                                                                # sky / a cleaner
])
def test_other_vivid_things_find_no_tip(extra):
    assert ingest.photo_tip(spray_photo(extra=extra)) is None


def test_no_tip_on_a_muted_photo():
    assert ingest.photo_tip(spray_photo(tip_bgr=(120, 125, 130))) is None


@pytest.mark.parametrize("flip", [False, True])
def test_pan_keeps_the_tip_in_frame_with_the_fan_ahead(flip):
    a = spray_photo()
    if flip:
        a = a[:, ::-1].copy()
    h, w = a.shape[:2]
    cx, _ = ingest.photo_subject(a)
    tip = ingest.photo_tip(a)
    assert tip is not None
    c0, c1 = ingest.photo_pan(w, h, cx, tip)
    for c in (c0, c1):
        assert inside(c, tip[0])
        assert 0 <= c[0] and c[2] <= 1
    # the window travels toward the fan: away from the tool
    d = (c1[0] + c1[2]) / 2 - (c0[0] + c0[2]) / 2
    assert (d < 0) if flip else (d > 0)
    assert abs(d) > .03


def test_close_holds_the_tip_and_the_fan(tmp_path):
    from PIL import Image
    a = spray_photo(w=4000, h=3000)
    p = tmp_path / "action1.jpg"
    Image.fromarray(a).save(p, quality=95)
    got = ingest.photo_detail(str(p), str(tmp_path / "close.jpg"))
    assert got is not None
    cw, ch = ingest.DETAIL_SHARE, ingest.DETAIL_SHARE
    x0, y0 = got[0] - cw / 2, got[1] - ch / 2
    assert x0 + .1 * cw <= .3 <= x0 + .6 * cw            # the tip left of centre, the fan opening to its right
    assert y0 + .2 * ch <= .47 <= y0 + .8 * ch


@pytest.mark.skipif(not os.path.exists(os.path.join(BANK, "roofone", "action1.jpg")), reason="real bank not fetched")
def test_real_spray_photo_tip_and_nothing_elsewhere_on_the_bank():
    import glob, color
    a = color.load_photo(os.path.join(BANK, "roofone", "action1.jpg"))
    t = ingest.photo_tip(a)
    assert t is not None and abs(t[0] - .296) < .02 and abs(t[1] - .475) < .03
    for s in ("driveone", "deckone", "sidingone", "windowshd", "drivehd", "deckhd"):
        for f in glob.glob(os.path.join(BANK, s, "action*.jpg")):
            assert ingest.photo_tip(color.load_photo(f)) is None, f
