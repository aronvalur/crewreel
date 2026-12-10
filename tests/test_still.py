"""Before|after photo (render/still.py): the 4:3 still for the Google Business post."""
import os, sys
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import still  # noqa: E402


def scene(seed=0, tint=(0, 0, 0)):
    """1080x1920 RGB with structure everywhere (gradients + a grid of marks) so crops are tell-tale."""
    y, x = np.mgrid[0:1920, 0:1080].astype(np.float32)
    img = np.stack([x / 1080 * 200, y / 1920 * 200, (x + y) % 97 + 60], -1)
    img[(x.astype(int) % 120 < 4) | (y.astype(int) % 120 < 4)] = 30
    return np.clip(img + np.float32(tint), 0, 255).astype(np.uint8)


def test_size_divider_and_chips(tmp_path):
    out = still.make(scene(), scene(tint=(40, 40, 40)), str(tmp_path / "s.jpg"), aligned=True,
                     proof={"fx": .5, "fy": .5})
    im = cv2.imread(out)
    assert im.shape == (810, 1080, 3)                                  # 4:3, what Google shows for post photos
    assert (im[100:700, 538:542] > 235).all()                          # white divider down the middle
    # chips: dark plate with white type in both bottom corners
    for x0, x1 in ((24, 170), (930, 1056)):
        roi = im[740:786, x0:x1].astype(int)
        assert (roi.mean(2) < 90).mean() > .4 and (roi.min(2) > 200).sum() > 40


def test_colour_order_is_kept(tmp_path):
    red = np.zeros((1920, 1080, 3), np.uint8); red[..., 0] = 200       # RGB red (Clip.frame is RGB)
    im = cv2.imread(still.make(red, red, str(tmp_path / "r.jpg"), aligned=True))
    b, g, r = im[300, 200].astype(int)
    assert r > 180 and b < 30                                          # still red on disk (was blue in the first try)


def test_aligned_split_is_one_continuous_view(tmp_path):
    # same frame both sides -> the halves join seamlessly: the divider is the only seam
    f = scene()
    im = cv2.imread(still.make(f, f, str(tmp_path / "a.jpg"), aligned=True, proof={"fx": .4, "fy": .6}))
    ref = still.view(cv2.cvtColor(f, cv2.COLOR_RGB2BGR), .4, .6, 1080, 810, 1080, 810)
    for x in (100, 400, 700, 1000):
        assert np.abs(im[200:600, x].astype(int) - ref[200:600, x].astype(int)).mean() < 4
    # centred on the proof point vertically: frame row .6*1920 = 1152 sits on the still's middle row
    assert np.abs(im[405, 100].astype(int) - ref[405, 100].astype(int)).mean() < 4


def test_unaligned_tiles_use_their_own_framing(tmp_path):
    f = scene()
    pb, pa = {"fx": .5, "fy": .3, "zoom": 1.12}, {"fx": .5, "fy": .75, "zoom": 1.3}
    im = cv2.imread(still.make(f, f, str(tmp_path / "u.jpg"), aligned=False, proof_before=pb, proof_after=pa))
    bgr = cv2.cvtColor(f, cv2.COLOR_RGB2BGR)
    for p, x0 in ((pb, 0), (pa, 540)):
        vw = 1080 / (p["zoom"] / 1.12)                                  # relative zoom: the wider visit at 1
        ref = still.view(bgr, p["fx"], p["fy"], vw, vw * 810 / 540, 540, 810)
        assert np.abs(im[100:600, x0 + 40:x0 + 500].astype(int) - ref[100:600, 40:500].astype(int)).mean() < 5
    # the two tiles really differ (different heights of the frame), so the framing was used
    assert np.abs(im[100:600, 40:500].astype(int) - im[100:600, 580:1040].astype(int)).mean() > 10


def test_view_never_leaves_the_frame():
    f = cv2.cvtColor(scene(), cv2.COLOR_RGB2BGR)
    v = still.view(f, 1.0, 1.0, 900, 1350, 540, 810)                   # asked for a corner: clamped inside
    ref = cv2.resize(f[1920 - 1350:, 1080 - 900:], (540, 810), interpolation=cv2.INTER_AREA)
    assert np.abs(v.astype(int) - ref.astype(int)).mean() < 4
    big = still.view(f, .5, .5, 2000, 3000, 540, 810)                  # bigger than the frame: shrinks, same aspect
    assert big.shape == (810, 540, 3)


def test_feed_photo_is_4x5_side_by_side_with_chips(tmp_path):
    im = cv2.imread(still.make_feed(scene(), scene(tint=(40, 40, 40)), str(tmp_path / "f.jpg"), aligned=True,
                                    proof={"fx": .5, "fy": .5}))
    assert im.shape == (1350, 1080, 3)                                 # 4:5, the tallest feed photo FB / IG show
    assert (im[100:1250, 538:542] > 235).all()                         # white divider down the middle
    for x0, x1 in ((24, 170), (930, 1056)):                            # chips in both bottom corners
        roi = im[1280:1322, x0:x1].astype(int)
        assert (roi.mean(2) < 90).mean() > .3 and (roi.min(2) > 200).sum() > 40, (x0, x1)


def test_feed_photo_aligned_is_one_continuous_view(tmp_path):
    f = scene()
    im = cv2.imread(still.make_feed(f, f, str(tmp_path / "a.jpg"), aligned=True, proof={"fx": .4, "fy": .55}))
    ref = still.view(cv2.cvtColor(f, cv2.COLOR_RGB2BGR), .4, .55, 1080, 1350, 1080, 1350)
    for x in (100, 400, 700, 1000):
        assert np.abs(im[100:1200, x].astype(int) - ref[100:1200, x].astype(int)).mean() < 4


def test_feed_photo_unaligned_tiles_keep_most_of_each_shot(tmp_path):
    """Upright phone footage: each tile shows the shot's full height (the stacked landscape tiles kept ~30 % of
    it: a chimney became a brick corner). Relative card zoom kept: the after at 1.3 vs 1.12 zooms in by 1.16."""
    f = scene()
    pb, pa = {"fx": .3, "fy": .3, "zoom": 1.12}, {"fx": .7, "fy": .75, "zoom": 1.3}
    im = cv2.imread(still.make_feed(f, f, str(tmp_path / "u.jpg"), aligned=False, proof_before=pb, proof_after=pa))
    bgr = cv2.cvtColor(f, cv2.COLOR_RGB2BGR)
    for p, x0, vh in ((pb, 0, 1920), (pa, 540, 1920 / (1.3 / 1.12))):
        ref = still.view(bgr, p["fx"], p["fy"], vh * 540 / 1350, vh, 540, 1350)
        assert np.abs(im[40:1250, x0 + 40:x0 + 500].astype(int) - ref[40:1250, 40:500].astype(int)).mean() < 5
    # the before tile spans the whole height of the shot: x .3 clamps the 768-px window to the frame's left edge
    assert np.abs(im[:, 40:500].astype(int) - cv2.resize(bgr[:, :768], (540, 1350), interpolation=cv2.INTER_AREA)[:, 40:500]).mean() < 5


def test_unaligned_poster_is_9x16_stacked_with_big_chips(tmp_path):
    f = scene()
    pb, pa = {"fx": .5, "fy": .3, "zoom": 1.12}, {"fx": .5, "fy": .75, "zoom": 1.12}
    im = cv2.imread(still.make_poster(f, scene(tint=(40, 40, 40)), str(tmp_path / "p.jpg"), pb, pa))
    assert im.shape == (1920, 1080, 3)
    assert (im[958:962, 100:1000] > 225).all()                         # white divider across the middle
    bgr = cv2.cvtColor(f, cv2.COLOR_RGB2BGR)
    ref = still.view(bgr, .5, .3, 1080, 960, 1080, 960)                 # before: whole width on its framing
    assert np.abs(im[60:800, 400:1000].astype(int) - ref[60:800, 400:1000].astype(int)).mean() < 5
    for y0, y1 in ((840, 930), (1800, 1880)):                          # chips bottom-left of each half, a size up
        roi = im[y0:y1, 44:300].astype(int)
        assert (roi.mean(2) < 90).mean() > .3 and (roi.min(2) > 200).sum() > 150, (y0, y1)
