"""Run 38: burned-in BEFORE / AFTER labels (and watermark URLs) on gallery photos are cropped off before ingest,
so the reel never shows two labels on one picture; a label too big to crop stays and the crew gets a hint."""
import os, sys
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import labels  # noqa: E402

FONT = os.path.join(ROOT, "templates", "_lib", "fonts", "InterDisplay-Bold.otf")
need = pytest.mark.skipif(not labels.available(), reason="tesseract not installed")


def photo(w=860, h=510, seed=0, text=None, at=(30, 10), size=56, fill=(250, 250, 250)):
    """A busy outdoor-ish photo: grass-green bottom, grey shingles with noise, optional stamped text."""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.uint8)
    a[:] = (95, 100, 105)
    a[h // 2:] = (60, 110, 50)
    a = np.clip(a.astype(int) + rng.integers(-25, 25, a.shape), 0, 255).astype(np.uint8)
    for y in range(0, h, 24):                      # shingle courses
        a[y:y + 2] = 70
    im = Image.fromarray(a)
    if text:
        ImageDraw.Draw(im).text(at, text, font=ImageFont.truetype(FONT, size), fill=fill)
    return np.asarray(im)


def test_similar_words():
    assert labels._similar("BEFORE", "BEFORE") and labels._similar("EFORE", "BEFORE") and labels._similar("BEFO", "BEFORE")
    assert labels._similar("AFTFR", "AFTER") and not labels._similar("ART", "AFTER") and not labels._similar("SAFE", "AFTER")


def test_plan_picks_cheapest_side_and_budget():
    c = labels.plan([dict(box=[30, 10, 200, 50], kind="label", text="BEFORE")], 860, 510)
    assert c["t"] == pytest.approx(60 / 510 + labels.PAD, abs=1e-3) and c["b"] == c["l"] == c["r"] == 0
    c = labels.plan([dict(box=[700, 450, 150, 40], kind="label", text="AFTER")], 860, 510)
    assert c["b"] > 0 and c["t"] == 0
    # a label a third of the way down the side: no crop within budget
    assert labels.plan([dict(box=[300, 150, 200, 50], kind="label", text="AFTER")], 860, 510) is None
    assert labels.union(dict(l=0, t=.1, r=0, b=0), dict(l=0, t=0, r=0, b=.1)) == dict(l=0, t=.1, r=0, b=.1)
    assert labels.union(dict(l=0, t=.12, r=0, b=0), dict(l=0, t=0, r=0, b=.12)) is None


@need
def test_finds_stamped_label_not_plain_photo():
    hits = labels.find(photo(text="BEFORE"))
    assert any(h["kind"] == "label" for h in hits)
    x, y, w, h = hits[0]["box"]
    assert x < 80 and y < 40 and w > 120
    assert labels.find(photo(seed=1)) == []
    # text in the middle of the picture is the subject's own (a sign, a van): left alone
    assert labels.find(photo(text="AFTER", at=(330, 220))) == []


@need
def test_watermark_url_found():
    hits = labels.find(photo(text="SupremeCrete.com", at=(500, 470), size=24))
    assert any(h["kind"] == "mark" for h in hits)


@need
def test_clean_sources_pair_shares_crop(tmp_path):
    d = tmp_path / "f"
    d.mkdir()
    Image.fromarray(photo(text="BEFORE", at=(24, 6), size=40)).save(d / "before.jpg", quality=92)
    Image.fromarray(photo(seed=2, text="AFTER", at=(680, 462), size=34)).save(d / "after.jpg", quality=92)
    Image.fromarray(photo(seed=3)).save(d / "action1.jpg")
    srcs = {n: str(d / (n + ".jpg")) for n in ("action1", "after", "before")}
    new, info = labels.clean_sources(srcs, str(tmp_path / "clean"), (".jpg", ".png"))
    assert new["action1"] == srcs["action1"] and "action1" not in info
    assert info["before"]["crop"] == info["after"]["crop"]            # one crop for the pair
    c = info["before"]["crop"]
    assert c["t"] > 0 and c["b"] > 0
    b, a = Image.open(new["before"]), Image.open(new["after"])
    assert b.size == a.size and b.size[1] < 510
    assert labels.find(np.asarray(b.convert("RGB"))) == [] and labels.find(np.asarray(a.convert("RGB"))) == []


@need
def test_label_too_big_to_crop_is_kept(tmp_path):
    p = tmp_path / "after.jpg"
    Image.fromarray(photo(text="AFTER", at=(640, 120), size=56)).save(p, quality=92)
    new, info = labels.clean_sources({"after": str(p)}, str(tmp_path / "c"), (".jpg",))
    assert new["after"] == str(p) and info["after"].get("kept")


def test_no_tesseract_changes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(labels.shutil, "which", lambda _: None)
    s = {"before": "x.jpg"}
    assert labels.clean_sources(s, str(tmp_path), (".jpg",)) == (s, {})


JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  console.log(JSON.stringify(await p.evaluate(() => {
    seek(META.duration * .5);
    const v = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).visibility : null; };
    return { b: v('tagB'), a: v('tagA') };
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
def test_own_label_hides_our_chip(tpl):
    import json, subprocess
    run = lambda params: json.loads(subprocess.run(
        ["node", "-e", JS, json.dumps([os.path.join(ROOT, "templates", tpl, "index.html"), params])],
        capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert run({"ownLabel": {"after": True}}) == {"b": "visible", "a": "hidden"}
    assert run({}) == {"b": "visible", "a": "visible"}


def test_window_clear_moves_the_slice_off_a_kept_label():
    """Run 39: real pool after (506x496, AFTER at x 358-501): a 9:16 slice is .55 of the width, so moving its
    centre from .50 to ~.43 leaves the label out of the reel entirely."""
    box = [358, 109, 143, 31]
    nx = labels.window_clear([box], 506, 496, .50)
    ww = 496 * 9 / 16 / 506
    assert nx is not None and nx + ww / 2 <= 358 / 506 and abs(nx - .50) < .1
    assert labels.window_clear([box], 506, 496, .30) == .30                    # already clear: unchanged
    assert labels.window_clear([box], 400, 700, .5) is None                    # portrait: the slice is the photo
    assert labels.window_clear([[200, 100, 100, 30]], 506, 496, .5) is None    # label mid-picture: can't avoid
    assert labels.window_clear([box], 506, 496, .50, max_shift=.02) is None    # too far from the chosen subject


def test_a_label_takes_its_banner_with_it():
    """Run 65: black letters on a red corner triangle (a contractor's collage): the crop clears the whole triangle,
    not only the letters; white letters straight on the photo keep their own box."""
    import cv2
    rng = np.random.default_rng(3)
    a = np.clip(rng.normal(150, 25, (800, 600, 3)), 0, 255).astype(np.uint8)
    tri = np.array([[0, 620], [0, 799], [330, 799]], np.int32)
    cv2.fillPoly(a, [tri], (170, 5, 5))
    text = [20, 740, 200, 40]
    cv2.rectangle(a, (30, 750), (200, 770), (0, 0, 0), -1)        # the letters, black on the red
    got = labels.banner(a, text)
    assert got[1] <= 625 and got[0] == 0 and got[2] >= 320         # the triangle's top and its whole width
    c = labels.plan([dict(box=got, text_box=text, kind="label", text="BEFORE")], 600, 800)
    assert c["b"] >= 180 / 800 and c["t"] == c["l"] == c["r"] == 0
    plain = np.clip(rng.normal(150, 25, (800, 600, 3)), 0, 255).astype(np.uint8)
    cv2.rectangle(plain, (30, 750), (200, 770), (255, 255, 255), -1)
    assert labels.banner(plain, text) == text


def concrete(w=1600, h=1060, seed=3):
    """Clean light concrete, as an after shows it: pale grey with bright grain (patches of it over 205)."""
    import cv2
    rng = np.random.default_rng(seed)
    g = cv2.GaussianBlur(rng.normal(0, 1, (h, w)), (0, 0), 2.5)
    g = np.clip(192 + g / g.std() * 14, 0, 236)
    return np.repeat(g[..., None], 3, axis=2).astype(np.uint8)


@need
def test_white_label_on_light_concrete_is_found():
    """Run 69: a stroked white AFTER on clean concrete (bank drivehd at 1600 / 2000 px) read as nothing — at > 205 the
    concrete's grain joins the letters. The paper-white pass finds it; the bare surface still finds nothing."""
    im = Image.fromarray(concrete())
    px = im.height // 9
    ImageDraw.Draw(im).text((60, im.height * .82), "AFTER", font=ImageFont.truetype(FONT, px), fill=(255, 255, 255),
                            stroke_width=px // 18, stroke_fill=(0, 0, 0))
    hits = labels.find(np.asarray(im))
    assert any(h["kind"] == "label" and labels._similar(h["text"], "AFTER") for h in hits)
    assert hits[0]["box"][1] > im.height * .7
    assert labels.find(concrete(seed=4)) == []


def carousel(at="tr", n="1/2"):
    """A photo from an Instagram post screenshot: the carousel counter pill on it (dark rounded box, white digits)."""
    im = Image.fromarray(photo(w=1170, h=1460, seed=5))
    d = ImageDraw.Draw(im, "RGBA")
    x0, y0 = (1170 - 150, 30) if at == "tr" else (30, 1460 - 100)
    d.rounded_rectangle((x0, y0, x0 + 120, y0 + 62), 31, fill=(18, 18, 18, 190))
    d.text((x0 + 30, y0 + 10), n, fill=(255, 255, 255), font=ImageFont.truetype(FONT, 36))
    return np.asarray(im)


@need
def test_instagram_carousel_counter_is_cropped_off():
    """Run 69: a screenshot of the crew's Instagram post keeps the "1/2" pill on the photo's top right corner; the feed
    (4:5) cut and the end tiles showed it. Only there, and only as digit / digit."""
    a = carousel()
    hits = [h for h in labels.find(a) if labels.COUNTER.match(h["text"])]
    assert hits and all(h["kind"] == "mark" for h in hits)
    c = labels.plan(hits, a.shape[1], a.shape[0])
    assert c and c["t"] * a.shape[0] >= 92 and c["l"] == c["r"] == c["b"] == 0
    assert not [h for h in labels.find(carousel("bl")) if labels.COUNTER.match(h["text"])]


@need
def test_a_burned_label_is_cropped_off_a_clip(tmp_path):
    """Run 69: a CapCut before / after video's halves carry BEFORE / AFTER; labels only read photos, so the reel showed
    the app's label beside our chip. The median still finds it (it stays put, the scene moves) and the clip is cut."""
    import subprocess, ingest
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    if not os.path.exists(font):
        pytest.skip("no DejaVu font")
    p = str(tmp_path / "after.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=960x540:r=15", "-vf",
                    f"drawtext=fontfile={font}:text=AFTER:fontsize=80:fontcolor=white:borderw=4:bordercolor=black:"
                    "x=w*0.05:y=h*0.80", "-t", "2", "-pix_fmt", "yuv420p", p], check=True)
    new, info = labels.clean_sources({"after": p}, str(tmp_path / "clean"), (".jpg", ".png"))
    assert info["after"]["crop"]["b"] > .15 and new["after"].endswith(".mp4")
    i = ingest.probe(new["after"])
    assert i["width"] == 960 and i["height"] < 540 * .85 and i["duration"] > 1.5
    x, y, w, h = info["after"]["found"][0]["box"]                 # in the clip's own px
    assert y > 540 * .7 and x < 960 * .2
