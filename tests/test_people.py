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
