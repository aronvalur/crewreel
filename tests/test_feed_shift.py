"""Feed cut (4:5) keeps the crew's heads (run 55): the band is the middle 1350 px of the 9:16 frame, and a washer whose head
is in the top 285 px lost it on the feed (real windows: hook and reveal showed legs and a bucket). The full-bleed before /
after is lowered until the head is inside the band; the text zones follow."""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import people, render  # noqa: E402


def test_heads_above_the_band_lower_the_picture(monkeypatch):
    img = np.zeros((render.H, render.W, 3), np.uint8)
    boxes = {"after": [(.6, .3, .02, .6, .5)], "before": []}
    frames = {"before": img, "after": img.copy()}
    monkeypatch.setattr(people, "people", lambda im, **k: boxes["after"] if im is frames["after"] else boxes["before"])
    got = render.feed_shifts(frames)
    assert got == {"after": render.FEED_BAND[0]}                  # head at .02 * 1920 = 38 px: as far as the band allows
    boxes["after"] = [(.6, .3, .12, .6, .5)]                       # head at 230 px: lowered to 285 + 40
    assert render.feed_shifts(frames) == {"after": 325 - 230}
    assert render.feed_shifts(frames, same=True) == {"before": 95, "after": 95}   # one picture (aligned): together
    boxes["after"] = [(.6, .3, .3, .6, .9)]                        # already inside the band
    assert render.feed_shifts(frames) == {}


def test_lower_and_shift_rows():
    img = np.arange(render.H, dtype=np.float32)[:, None, None] * np.ones((1, 4, 3), np.float32)
    lo = render.lower(img, 100)
    assert lo.shape == img.shape and lo[100, 0, 0] == 0 and lo[render.H - 1, 0, 0] == render.H - 101
    p = [0] * 23 + [1]
    q = render.shift_rows([1] + [0] * 23, 160)                     # 2 bins of 80 px
    assert abs(sum(q) - 1) < 1e-6 and int(np.argmax(q)) == 2
    assert render.shift_rows(p, 0)[-1] == 1


def test_light_profile_shifts_without_renormalising():
    light = [.9] + [.3] * 23
    out = render.shift_rows(light, 160, norm=False)               # 2 bins down; the top repeats the first row
    assert out[:3] == [.9, .9, .9] and out[3] == .3 and len(out) == 24


def test_a_clip_counts_its_highest_head_over_its_frames(monkeypatch):
    a, b = np.zeros((4, 4, 3), np.uint8), np.ones((4, 4, 3), np.uint8)
    monkeypatch.setattr(people, "people", lambda im, **k: [(.6, .3, .1, .6, .5)] if im is b else [])
    assert render.feed_shifts({"action1": [a, b]}) == {"action1": 325 - 192}     # .1 * 1920 = 192 px, only mid-clip
    assert render.feed_shifts({"action1": [a, None]}) == {}


def test_a_tall_weak_find_lowers_the_picture_a_squat_one_doesnt(monkeypatch):
    """Run 59: the real windows before's washer scores ~.40 (the window frame cuts him off); shaped like someone standing,
    his head now keeps the 4:5 band too. A squat box at that score (a shrub) still moves nothing."""
    img = np.zeros((render.H, render.W, 3), np.uint8)
    found = {"b": [(.4, .5, .05, .7, .4)]}
    monkeypatch.setattr(people, "people", lambda im, **k: [f for f in found["b"] if f[0] >= k.get("min_score", .5)])
    monkeypatch.setattr(people, "tall_look", people.people)          # one look (run 63's square looks are tested apart)
    assert render.feed_shifts({"before": img}) == {"before": render.FEED_BAND[0] + render.FEED_HEAD_PAD - 96}
    found["b"] = [(.4, .0, .05, .4, .15)]
    assert render.feed_shifts({"before": img}) == {}
