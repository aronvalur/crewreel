"""A logo, title or text card is never a moment of the job (run 56). Clips people download from their own channel or
export from an editor open and close on a card (the Houston take: 20 s of logo + title + text, 17 s of logo at the end).
Until run 56 a before clip that opened on a card *picked the card* (still, sharp, nothing moving: the perfect 'calm'
window, score 1.00), and an after that ended on one picked the closing logo."""
import glob, os, subprocess, sys
import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moment  # noqa: E402
from test_moment import W, H, FPS, wall  # noqa: E402

BANK = os.path.join(ROOT, "footage_cc", "bank")


def card(tone=240):
    """A plain card: one background tone, a logo block and two lines of 'text' in the middle."""
    f = np.full((H, W), float(tone), np.float32)
    cv2.circle(f, (W // 2, H // 2 - 30), 55, 40, -1)
    cv2.rectangle(f, (W // 2 - 150, H // 2 + 45), (W // 2 + 150, H // 2 + 58), 60, -1)
    cv2.rectangle(f, (W // 2 - 110, H // 2 + 70), (W // 2 + 110, H // 2 + 80), 60, -1)
    return f


def edited_clip(path, cards, secs):
    """A steady handheld shot of a wall with cards over it at `cards` [(t0, t1)], hard cuts both ways."""
    base, r = wall(), np.random.default_rng(5)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r",
                          str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-g", "30", "-crf", "20", "-pix_fmt",
                          "yuv420p", str(path)], stdin=subprocess.PIPE)
    c = card()
    for i in range(secs * FPS):
        t = i / FPS
        if any(a <= t < b for a, b in cards):
            f = c                                              # an editor's card: no grain, no shake
        else:
            x, y = 200 + 3 * np.sin(t * 2), 150 + 2 * np.sin(t * 1.7)
            f = cv2.warpAffine(base, np.float32([[1, 0, -x], [0, 1, -y]]), (W, H)) + r.normal(0, 2, (H, W))
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    assert p.wait() == 0


def small(f):
    return cv2.resize(f.astype(np.float32), (160, 90), interpolation=cv2.INTER_AREA)


def test_card_frames_are_graphics_and_footage_is_not():
    assert moment.graphic(small(card())) and moment.graphic(small(card(30)))      # light or dark card
    w = wall()[:H, :W] + np.random.default_rng(1).normal(0, 2, (H, W))
    assert not moment.graphic(small(w))
    sky = w.copy()
    sky[:H // 2] = 255                                         # a blown-out sky over half the frame is still footage
    assert not moment.graphic(small(sky))
    sky[:2 * H // 3] = 255                                     # a roof shot into a white sky: two thirds clipped
    assert not moment.graphic(small(sky))
    banner = np.full((H, W), 224, np.float32)                  # a title on a lower-third banner (Houston 8-12 s)
    banner[int(H * .72):] = cv2.resize(np.random.default_rng(2).normal(150, 40, (8, 40)), (W, H - int(H * .72)))
    assert moment.graphic(small(banner))


@pytest.mark.skipif(not os.path.isdir(BANK), reason="real bank not fetched")
def test_no_real_photo_in_the_bank_reads_as_a_graphic():
    ps = sorted(glob.glob(os.path.join(BANK, "*", "*.jpg")))
    assert ps
    for p in ps:
        a = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        g = cv2.resize(a, (160, max(16, int(160 * a.shape[0] / a.shape[1]))), interpolation=cv2.INTER_AREA).astype(np.float32)
        assert not moment.graphic(g), p


def test_a_before_that_opens_on_a_card_starts_after_it(tmp_path):
    p = tmp_path / "before.mov"
    edited_clip(p, [(0, 5)], 20)
    out, at, why = moment.pick(str(p), "before", str(tmp_path / "b.mov"))
    assert at >= 5 + moment.GRAPHIC_PAD - .05, (at, why)


def test_an_after_that_ends_on_a_card_stops_before_it(tmp_path):
    p = tmp_path / "after.mov"
    edited_clip(p, [(8, 10), (19, 26)], 26)                   # a text card mid-clip, then the closing logo
    out, at, why = moment.pick(str(p), "after", str(tmp_path / "a.mov"))
    # the window a template reads (5 s scored + TAIL) holds no card
    end = at + 5 + moment.TAIL
    assert all(end <= a - moment.GRAPHIC_PAD + .05 or at >= b + moment.GRAPHIC_PAD - .05 for a, b in [(8, 10), (19, 26)]), (at, why)
    assert "0.00" not in why.split(" vs ")[0]                   # a real window, not the fallback


def test_further_moments_of_a_take_never_land_on_a_card(tmp_path):
    p = tmp_path / "action1.mov"
    edited_clip(p, [(0, 6), (30, 40)], 40)
    _, at, _ = moment.pick(str(p), "action1", str(tmp_path / "a1.mov"))
    got = moment.more(str(p), [at], [str(tmp_path / "m1.mov"), str(tmp_path / "m2.mov")])
    for t in [at] + [t for _, t, _ in got]:
        assert t >= 6 and t + 3 <= 30, (at, got)


def test_a_clip_that_is_all_cards_but_one_gap_takes_the_gap(tmp_path):
    p = tmp_path / "after.mov"
    edited_clip(p, [(0, 4), (9, 16)], 16)                     # 5 s of footage between an intro and an outro
    _, at, why = moment.pick(str(p), "after", str(tmp_path / "a.mov"))
    assert 3 <= at <= 5.5, (at, why)


@pytest.mark.skipif(not os.path.exists(os.path.join(BANK, "longtake", "action1.mp4")), reason="real bank not fetched")
def test_the_houston_take_offers_no_card(tmp_path):
    """Real edited upload: logo / title / text 0-~21 s, logo from ~80 s. Every moment picked is footage."""
    p = os.path.join(BANK, "longtake", "action1.mp4")
    moment._SCANS.pop(p, None)
    _, at, _ = moment.pick(p, "action1", str(tmp_path / "a1.mp4"))
    got = moment.more(p, [at], [str(tmp_path / "m1.mp4"), str(tmp_path / "m2.mp4")])
    _, _, s, _ = moment._scanned(p)
    assert s["card"][:150].mean() > .9 and s["card"][850:].mean() > .9   # it does see the cards
    assert not s["card"][300:700].any()                               # and not the job
    for t in [at] + [t for _, t, _ in got]:
        assert 21 <= t and t + 3 <= 80, (at, got)
    b, _, _ = moment.best_start(s, moment._scanned(p)[1], 5.0, False)  # as a before, too
    assert 21 <= b <= 75
