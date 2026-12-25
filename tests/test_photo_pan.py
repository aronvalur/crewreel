"""Process photos at phone resolution (run 42): a slow move over the photo that lands on the work, the method plate off
the subject, and the window of a before / after that can't be lined up."""
import json, os, subprocess, sys
import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest
import render


def job_photo(path, w=2880, h=2160, cx=.42, cy=.3):
    """Wet concrete, a blue surface cleaner at (cx, cy), and a strip of busy gravel down the right edge."""
    rng = np.random.default_rng(3)
    a = np.full((h, w, 3), 118, np.float32) + cv2.GaussianBlur(rng.normal(0, 60, (h, w, 1)).astype(np.float32), (0, 0), 3)[..., None]
    g = rng.integers(60, 200, (h // 12, w // 4 // 12)).astype(np.uint8)
    a[:, w - w // 4:] = cv2.resize(g, (w // 4, h), interpolation=cv2.INTER_NEAREST)[..., None]
    cv2.circle(a, (int(cx * w), int(cy * h)), h // 7, (200, 130, 40), -1)          # BGR blue
    cv2.imwrite(str(path), np.clip(a, 0, 255).astype(np.uint8))
    return cx


def blue(f):
    f = f.astype(int)
    return (f[..., 2] - f[..., 0]) > 80


def clip(meta, png, dur=4):
    return render.Clip(str(png), 30, card=dict(src=meta["card_src"], drift=meta["card_drift"], full=meta["card_full"], dur=dur))


def test_photo_fills_the_screen_keeps_moving_and_never_loses_the_tool(tmp_path):
    job_photo(tmp_path / "action1.jpg")
    m = ingest.ingest(str(tmp_path / "action1.jpg"), str(tmp_path / "a.png"), fit=True)
    assert m["card_full"] and not m.get("framed")
    c = clip(m, tmp_path / "a.png")
    fs = [c.frame(t / 5) for t in range(0, 21)]
    full = np.pi * (1920 / 7) ** 2                           # the disc's area on a 1920 px high frame
    for f in fs:
        assert blue(f).sum() > .85 * full                    # whole, or as good as, all the way
    steps = [np.abs(a.astype(int) - b).mean() for a, b in zip(fs, fs[1:])]
    assert min(steps) > .5                                   # was 0.0 for the whole slot
    still = cv2.cvtColor(cv2.imread(str(tmp_path / "a.png")), cv2.COLOR_BGR2RGB)
    assert np.abs(fs[-1].astype(int) - still).mean() < 1.5   # lands on the still the measurements read


@pytest.mark.parametrize("w,h", [(2160, 2880), (1080, 1920), (1440, 3200), (2880, 2160)])
@pytest.mark.parametrize("cx", [.43, .5, .57])
def test_pan_windows_stay_inside_the_photo_and_keep_the_shape(w, h, cx):
    for x0, y0, x1, y1 in ingest.photo_pan(w, h, cx):
        assert -1e-9 <= x0 < x1 <= 1 + 1e-9 and -1e-9 <= y0 < y1 <= 1 + 1e-9
        assert abs((x1 - x0) * w / ((y1 - y0) * h) - 9 / 16) < 1e-6
    a, b = ingest.photo_pan(w, h, cx)
    assert b[2] - b[0] < a[2] - a[0]                         # always at least a push-in


def test_flat_photo_has_a_middle():
    cx, prof = ingest.photo_subject(np.full((600, 800, 3), 128, np.uint8))
    assert cx == .5 and len(prof) == ingest.BINS and abs(sum(prof) - 1) < .01


def plate_zone(profile, still):
    js = """const { chromium } = require('playwright');(async () => { const [h, p] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const g = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await g.addInitScript(x => { window.PARAMS = x; }, p); await g.goto('file://' + h);
      console.log(await g.evaluate(() => { window.relayout(); return window.PLATE_ZONE; })); await b.close(); })();"""
    arg = json.dumps([f"{ROOT}/templates/driveway/index.html", {"activity": {"action1": {"profile": profile, "still": still}}}])
    return int(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_method_plate_leaves_a_tool_at_the_top_of_a_photo_alone(tmp_path):
    job_photo(tmp_path / "action1.jpg", cy=.25)
    top = ingest.ingest(str(tmp_path / "action1.jpg"), str(tmp_path / "a.png"), fit=True)["activity"]
    assert top["still"] and plate_zone(top["profile"], True) == 1
    job_photo(tmp_path / "action1.jpg", cy=.66)
    low = ingest.ingest(str(tmp_path / "action1.jpg"), str(tmp_path / "a.png"), fit=True)["activity"]
    assert plate_zone(low["profile"], True) == 0


def test_window_of_a_pair_that_cannot_line_up_comes_back_toward_the_middle():
    assert render.recentre(.5) == .5
    assert abs(render.recentre(.85) - .675) < 1e-9 and abs(render.recentre(.21) - .355) < 1e-9


def test_one_process_photo_gets_a_closer_second_shot_on_its_tool(tmp_path):
    """Run 59: driveway held one process photo for 4 s (a 6 % push: a still on a phone). A crop of it around the tool
    cuts in halfway; never from a photo too small to fill the screen, or with someone in it (a crop halves them)."""
    import people
    job_photo(tmp_path / "action1.jpg", w=4032, h=3024, cx=.44, cy=.62)
    got = ingest.photo_detail(str(tmp_path / "action1.jpg"), str(tmp_path / "d.jpg"))
    assert got is not None
    d = cv2.imread(str(tmp_path / "d.jpg"))[..., ::-1]
    assert d.shape[:2] == (int(3024 * ingest.DETAIL_SHARE), int(4032 * ingest.DETAIL_SHARE))
    ys, xs = np.nonzero(blue(d))
    assert len(xs) > .03 * d.shape[0] * d.shape[1]                    # the disc is in it, big
    assert abs(xs.mean() / d.shape[1] - .5) < .2 and abs(ys.mean() / d.shape[0] - .5) < .25
    job_photo(tmp_path / "small.jpg", w=2048, h=1536)
    assert ingest.photo_detail(str(tmp_path / "small.jpg"), str(tmp_path / "d2.jpg")) is None
    orig = people.people
    try:
        people.people = lambda a, **k: [(.7, .3, .1, .5, .9)]
        assert ingest.photo_detail(str(tmp_path / "action1.jpg"), str(tmp_path / "d3.jpg")) is None
    finally:
        people.people = orig
