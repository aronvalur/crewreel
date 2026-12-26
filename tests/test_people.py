"""render/people.py: the vendored person detector, and how photo_subject folds people into the plate's profile (run 47)."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import people as PE
import ingest

BANK = os.path.join(ROOT, "footage_cc", "bank")


def test_model_vendored_and_loads():
    assert os.path.getsize(PE.MODEL) > 3_000_000
    assert PE._load() is not None


def test_nobody_in_flat_or_noise():
    assert PE.people(np.full((600, 900, 3), 128, np.uint8)) == []
    rng = np.random.default_rng(1)
    assert PE.people(rng.integers(0, 255, (600, 900, 3), dtype=np.uint8)) == []


def test_missing_model_fails_soft(monkeypatch):
    monkeypatch.setattr(PE, "_net", None)
    monkeypatch.setattr(PE, "MODEL", "/nonexistent.onnx")
    assert PE.people(np.zeros((300, 400, 3), np.uint8)) == []
    monkeypatch.setattr(PE, "_net", None)            # next caller loads the real one again


def test_people_rows_weighs_the_head(monkeypatch):
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.7, .3, .0, .6, .5)])
    rows = ingest.people_rows(np.zeros((300, 400, 3), np.uint8))
    assert abs(sum(rows) - 1) < 1e-6
    assert sum(rows[ingest.BINS // 2 + 1:]) == 0                  # nothing below the box
    assert rows[1] > 1.5 * rows[ingest.BINS // 2 - 2]            # head and shoulders count double


def test_photo_subject_moves_weight_onto_a_person(monkeypatch):
    # a rare blue bucket low in the frame, a person (by the detector) at the top: the profile must not call the top quiet
    a = np.full((600, 800, 3), (150, 170, 200), np.uint8)
    a[380:470, 340:440] = (30, 60, 200)
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [])
    _, alone = ingest.photo_subject(a)
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.7, .35, .02, .6, .5)])
    _, both = ingest.photo_subject(a)
    top = slice(0, ingest.BINS // 3)
    assert sum(alone[top]) < .1 and sum(both[top]) > .3


@pytest.mark.skipif(not os.path.exists(os.path.join(BANK, "windowshd", "action2.jpg")), reason="real bank not fetched")
def test_real_windows_washer_found_and_others_not():
    from PIL import Image
    load = lambda s, n: np.asarray(Image.open(os.path.join(BANK, s, n + ".jpg")).convert("RGB"))
    found = PE.people(load("windowshd", "action2"), min_score=PE.MIN_SCORE)
    assert found and found[0][2] < .1 and found[0][4] < .6        # his upper body: top half of the photo
    for s, n in [("drive", "action1"), ("deck", "action1"), ("roof", "action1"), ("door", "action1")]:
        assert PE.people(load(s, n), min_score=PE.MIN_SCORE) == [], (s, n)


def test_people_moved_rules(monkeypatch):
    import align
    z = np.zeros((300, 400, 3), np.uint8)
    seq = {}
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: seq[id(a)])
    b, a = z.copy(), z.copy()
    for pb, pa, want in [([], [], False),
                         ([(.7, .1, .1, .3, .9)], [], True),                      # left
                         ([], [(.7, .1, .1, .3, .9)], True),                      # walked in
                         ([(.7, .1, .1, .3, .9)], [(.6, .12, .1, .32, .88)], False),   # stood still
                         ([(.7, .1, .1, .3, .9)], [(.6, .5, .1, .7, .9)], True)]:     # moved across
        seq[id(b)], seq[id(a)] = pb, pa
        assert align.people_moved(b, a) is want, (pb, pa)


def test_arrived_counts_a_grey_figure(monkeypatch):
    # identical grey pictures: the colour test sees nothing; a person the detector finds only in the after refuses the pair
    import align
    g = np.full((300, 400, 3), 128, np.uint8)
    b, a = g.copy(), g.copy()
    assert not align.arrived(b, a)
    monkeypatch.setattr(PE, "people", lambda x, min_score=0: [(.7, .4, .1, .6, .9)] if x is a else [])
    assert align.arrived(b, a)


@pytest.mark.skipif(not os.path.exists(os.path.join(BANK, "windows", "after.jpg")), reason="real bank not fetched")
def test_real_windows_pair_people_moved():
    import align
    from PIL import Image
    load = lambda s, n: np.asarray(Image.open(os.path.join(BANK, s, n + ".jpg")).convert("RGB"))
    assert align.people_moved(load("windowshd", "before"), load("windowshd", "after"))


def test_fold_keeps_profile_when_nobody(monkeypatch):
    prof = [1 / 24] * 24
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [])
    assert PE.fold(prof, np.zeros((10, 10, 3), np.uint8)) == prof
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.8, .2, .0, .8, .25)])
    out = PE.fold(prof, np.zeros((10, 10, 3), np.uint8))
    assert abs(sum(out) - 1) < 1e-3 and sum(out[:6]) > .5 and out[-1] < prof[-1]


def test_mask_pads_the_box(monkeypatch):
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.4, .4, .2, .6, .6)])
    m = PE.mask(np.zeros((100, 100, 3), np.uint8), (100, 100))
    assert m[40, 50] == 1 and m[18, 50] == 1 and m[50, 39] == 1      # padded 8 % of the box each side
    assert m[10, 50] == 0 and m[50, 20] == 0 and m[80, 80] == 0
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [])
    assert PE.mask(np.zeros((100, 100, 3), np.uint8), (100, 100)) is None


def test_close_ups_keep_off_the_crew(monkeypatch):
    """Real windows after (run 49): both "UP CLOSE" shots were the washer's legs and his blue bucket. A textured crew
    figure on a plain-but-exposed background: with people avoided the close-ups go to the other detail or to none."""
    import cv2, focus
    rng = np.random.default_rng(3)
    img = np.full((1920, 1080, 3), 150, np.uint8)
    fig = (cv2.resize(rng.random((60, 30)).astype(np.float32), (420, 1200)) * 200 + 20).astype(np.uint8)
    img[300:1500, 330:750] = fig[..., None]
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.4, 330 / 1080, 300 / 1920, 750 / 1080, 1500 / 1920)])
    assert focus.detail_points(img, avoid_people=False)                # the figure is the most detailed thing
    assert focus.detail_points(img) == []                              # but never a close-up


@pytest.mark.skipif(not os.path.exists(os.path.join(BANK, "windowshd", "after.jpg")), reason="real bank not fetched")
def test_real_windows_after_has_no_close_up_on_the_washer():
    import cv2, focus
    im = cv2.imread(os.path.join(BANK, "windowshd", "after.jpg"))[..., ::-1]
    h, w = im.shape[:2]
    cw = int(h * 9 / 16)
    x0 = int(.44 * w - cw / 2)
    sl = cv2.resize(np.ascontiguousarray(im[:, x0:x0 + cw]), (1080, 1920), interpolation=cv2.INTER_AREA)
    every = focus.detail_points(sl, avoid_people=False)
    assert every and every[0]["fx"] < .7 and .45 < every[0]["fy"] < .75     # the bucket, before run 49
    for p in focus.detail_points(sl):
        assert not (.15 < p["fx"] < .75 and p["fy"] > .3)


def test_standing_counts_a_tall_weak_find_only():
    shape = (1920, 1080, 3)
    strong = (.6, .1, .1, .5, .3)                  # squat but sure: counts
    tall = (.4, .5, .1, .7, .45)                   # .2 x .35 of a 9:16 frame: 5.6x taller than wide in pixels
    squat = (.4, .0, .6, .3, .7)                   # a shrub-shaped box
    weak = (.3, .5, .1, .7, .9)                    # tall but under TALL_SCORE
    assert PE.standing([strong, tall, squat, weak], shape) == [strong, tall]


def test_rows_sees_the_real_windows_washer_through_the_frame():
    """Run 59: the real windows before's washer (cut off by the window frame) scores ~.40, under MIN_SCORE, so the hook
    sat on his face. Shaped like someone standing, he counts now; the bank's other weak finds (a shrub, a drain pipe, a
    leaf, a nozzle) are squat and still don't."""
    from PIL import Image

    def load(s, n):
        im = Image.open(os.path.join(BANK, s, n + ".jpg")).convert("RGB")
        im.thumbnail((1200, 1200))
        return np.asarray(im)
    a = load("windowshd", "before")
    # the reel's 9:16 window (render: "0.41 -> 0.45"). Run 59 tested the whole photo, where the only find was in fact
    # his shadow on the curtain (dropped since run 60, people.shadow); in the window it is him, .45
    a = a[:, int(.24 * a.shape[1]):int(.24 * a.shape[1]) + a.shape[0] * 9 // 16]
    assert PE.people(a, min_score=PE.MIN_SCORE) == []
    r = PE.rows(a)
    assert r is not None and sum(r[:len(r) // 2]) > sum(r[len(r) // 2:])      # his head and shoulders: the top half
    for s, n in [("drivehd", "before"), ("drivehd", "action1"), ("fencehd", "action2"), ("drivehd", "after")]:
        assert PE.rows(load(s, n)) is None, (s, n)


def test_subject_person_needs_a_tall_confident_find(monkeypatch):
    import focus
    img = np.zeros((300, 400, 3), np.uint8)
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.6, .3, .1, .4, .3), (.6, .5, .0, .7, .6)])
    assert focus.subject_person(img) == (.5, .0, .7, .6)               # the tallest, not the first
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.6, .3, .1, .4, .3)])
    assert focus.subject_person(img) is None                           # a small figure isn't what the photo is of
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [])
    assert focus.subject_tiles(img, img, .6) is None


def test_subject_tiles_clamp_inside_the_picture(monkeypatch):
    import focus
    img = np.zeros((300, 400, 3), np.uint8)
    monkeypatch.setattr(PE, "people", lambda a, min_score=0: [(.7, .0, .0, .1, .8)])
    t = focus.subject_tiles(img, img, .6)
    assert t["after"] == .3                                            # centred on him, but the tile stays in frame
    assert "before" not in t                                           # a blank before can't be matched: own framing


def test_real_windows_end_tiles_show_the_washer():
    # NEXT run 59 #5a: the stacked windows end card showed curtain (before x .65, after x .57), him sliced at an edge
    import cv2, focus
    p = lambda n: os.path.join(BANK, "windows", n + ".jpg")
    if not os.path.exists(p("after")):
        pytest.skip("real bank not fetched")
    rgb = lambda n: cv2.cvtColor(cv2.imread(p(n)), cv2.COLOR_BGR2RGB)
    b, a = rgb("before"), rgb("after")
    vw = 444 / 560 * a.shape[0] / a.shape[1]
    t = focus.subject_tiles(b, a, vw)
    box = focus.subject_person(a)
    assert box[0] >= t["after"] - vw / 2 and box[2] <= t["after"] + vw / 2     # him whole in the after tile
    assert abs(t["before"] - t["after"]) < .1                                  # the same pane in the before
    assert t["before"] - vw / 2 <= .42 and t["before"] + vw / 2 >= .55         # him (x .42-.54) whole there too


def test_shadow_on_the_curtain_is_not_a_person():
    """Run 60: on the whole windows before the only find (.40, tall) was the washer's shadow on the curtain, and
    people.standing counted it (stacked card: 'crew at x .53-.82', the hook peek kept off it, onto him)."""
    from PIL import Image
    p = os.path.join(BANK, "windows", "before.jpg")
    if not os.path.exists(p):
        pytest.skip("real bank not fetched")
    a = np.asarray(Image.open(p).convert("RGB"))
    assert PE.people(a, min_score=.3) == []
    assert PE.shadow(a, (.53, .12, .82, .99))
    assert not PE.shadow(a, (.42, .12, .54, .85))                              # he is in front of the sky, in colour
    b = np.asarray(Image.open(os.path.join(BANK, "windows", "after.jpg")).convert("RGB"))
    assert PE.people(b, min_score=.3)                                          # the confident after find stays
    flat = np.zeros((300, 200, 3), np.uint8); flat[:] = (200, 180, 120)
    flat[50:280, 60:140] = (90, 80, 50)                                        # a dark cast of the same colour
    assert PE.shadow(flat, (.3, .15, .7, .95))
