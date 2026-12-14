"""Stacked before/after (run 37): landscape before/after that would be soft at full bleed are shown whole as two
cards, read from native-aspect copies; the after card grows into the end card's proof card."""
import json, os, subprocess, sys
import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render  # noqa: E402
import ingest  # noqa: E402

W, H = render.W, render.H


def test_into_box_covers_from_a_landscape_source():
    """A native-aspect (landscape) frame fills a card: marker at the focus lands mid-card, no bars, nothing outside."""
    img = np.zeros((600, 1000, 3), np.float32)
    img[:, :] = 40
    img[280:320, 480:520] = 255
    box = [56, 300, 968, 580]
    out = render.into_box(img, box, zoom=1.0, fx=.5, fy=.5)
    ys, xs = np.where(out[..., 0] > 128)
    assert abs(xs.mean() - (56 + 484)) < 6 and abs(ys.mean() - (300 + 290)) < 6
    inside = out[302:878, 58:1022, 0]
    assert inside.min() >= 39                                          # covered: no black bars in the card
    # (outside the box the frame is the replicated border; box_alpha cuts it in the composite)


def test_stack_pair_rules():
    L = lambda px: dict(wide="x.png", wide_size=[851, 506], src_px=px)
    assert render.stack_pair({"before": L(.26), "after": L(.26)}, aligned=False)
    assert not render.stack_pair({"before": L(.26), "after": L(.26)}, aligned=True)      # aligned keeps its wipe
    assert not render.stack_pair({"before": L(1.2), "after": L(1.3)}, aligned=False)     # 4K landscape: full bleed
    assert render.stack_pair({"before": L(1.2), "after": L(.56)}, aligned=False)         # one soft side is enough
    assert not render.stack_pair({"before": {"src_px": .3, "wide_size": None}, "after": L(.3)}, aligned=False)  # portrait
    vid = dict(wide_pre=["crop=1920:1080:0:0"], wide_size=[1920, 1080], src_px=.5625)    # 1080p landscape video
    assert render.stack_pair({"before": vid, "after": vid}, aligned=False)
    os.environ["CREWREEL_NO_STACK"] = "1"
    try:
        assert not render.stack_pair({"before": L(.26), "after": L(.26)}, aligned=False)
    finally:
        del os.environ["CREWREEL_NO_STACK"]


def test_ingest_keeps_a_native_copy_of_landscape_photos_only(tmp_path):
    land = np.random.default_rng(1).integers(0, 255, (506, 850, 3), dtype=np.uint8)
    cv2.imwrite(str(tmp_path / "l.jpg"), land)
    m = ingest.ingest_image(str(tmp_path / "l.jpg"), str(tmp_path / "l.png"))
    assert m["wide_size"] == [850, 506] and cv2.imread(m["wide"]).shape[:2] == (506, 850)
    c = render.Clip(m["wide"], 30, size=m["wide_size"])
    assert c.frame(0).shape == (506, 850, 3)                          # the reader keeps the native aspect
    cv2.imwrite(str(tmp_path / "p.jpg"), land.transpose(1, 0, 2).copy())
    assert "wide" not in ingest.ingest_image(str(tmp_path / "p.jpg"), str(tmp_path / "p.png"))
    big = np.zeros((3024, 4032, 3), np.uint8)
    cv2.imwrite(str(tmp_path / "b.jpg"), big)
    assert ingest.ingest_image(str(tmp_path / "b.jpg"), str(tmp_path / "b.png"))["wide_size"] == [2160, 1620]   # capped


STACK_JS = """
const { chromium } = require('playwright');
(async () => {
  const tpl = process.argv.at(-1);
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(() => { window.PARAMS = { aligned: false, stacked: true, closeScale: .35, wideFx: { before: .6, after: .4 },
    proofBefore: { fx: .5, fy: .5, zoom: 1.12 }, proofAfter: { fx: .5, fy: .5, zoom: 1.12 } }; });
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const cards = () => window.__plan.layers.filter(l => l.box && l.src);
    const rect = id => { const e = document.getElementById(id); if (!e || getComputedStyle(e).display === 'none' || +getComputedStyle(e).opacity < .5) return null;
                         const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
    const end = META.cuts.at(-1), out = { frames: [] };
    let firstAfter = null;
    for (let t = 0; t < end; t += 1 / 30) {
      seek(t); const c = cards();
      if (c.some(l => l.src === 'after@wide') && firstAfter === null) firstAfter = t;
      if (c.length) out.frames.push({ t, c: c.map(l => [l.src, l.box]), big: rect('big'), tb: rect('tagB'), ta: rect('tagA') });
    }
    out.firstAfter = firstAfter;
    seek(end - 1 / 30); out.last = cards().map(l => [l.src, l.box]);
    seek(end); out.join = window.__plan.layers.filter(l => l.src).map(l => [l.src, l.box || null, l.alpha === undefined ? 1 : l.alpha]);
    seek(end + 2.5); out.settled = window.__plan.layers.filter(l => l.src && l.box).map(l => l.src);
    return out;
  })));
  await b.close();
})();"""


def _inside(r, box, pad=0):
    return r[0] >= box[0] + pad and r[1] >= box[1] + pad and r[2] <= box[0] + box[2] - pad and r[3] <= box[1] + box[3] - pad


def test_stacked_reveal_in_every_template():
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        r = json.loads(subprocess.run(["node", "-e", STACK_JS, f"{ROOT}/templates/{tpl}/index.html"], capture_output=True,
                                      text=True, check=True, cwd=ROOT).stdout)
        assert r["frames"] and r["firstAfter"] is not None, tpl
        settled = [f for f in r["frames"] if f["t"] > r["firstAfter"] + .7]
        assert settled, tpl
        for f in settled:
            (sb, b), (sa, a) = f["c"]
            assert (sb, sa) == ("before@wide", "after@wide"), (tpl, f)
            assert b[0] >= 40 and b[0] + b[2] <= 1040 and b[1] >= 200 and a[1] + a[3] <= 1700, (tpl, f)
            assert a[1] >= b[1] + b[3] + 20, (tpl, f)                         # stacked, no overlap
            if f["big"]:                                                      # the result line sits between the cards
                assert f["big"][1] >= b[1] + b[3] + 16 and f["big"][3] <= a[1] - 16, (tpl, f["big"], b, a)
            if f["tb"]:
                assert _inside(f["tb"], b, 8), (tpl, f["tb"], b)
            if f["ta"]:
                assert _inside(f["ta"], a, 8), (tpl, f["ta"], a)
        if tpl != "driveway":
            assert any(f["big"] for f in settled), tpl                       # the line is shown while stacked
        # the join: the end card's first frame starts from the after card exactly where it was, the before card
        # still on (fading), and nothing full-frame-sharp flashes in
        la = dict((s, bx) for s, bx in r["last"])["after@wide"]
        ja = [x for x in r["join"] if x[0] == "after@wide" and x[1]]
        assert ja and max(abs(u - v) for u, v in zip(ja[0][1], la)) < 1.5, (tpl, ja, la)
        assert any(x[0] == "before@wide" and x[2] > .95 for x in r["join"]), (tpl, r["join"])
        assert set(r["settled"]) == {"before@wide", "after@wide"}, (tpl, r["settled"])   # proof tiles stay sharp


def test_stacked_cards_fit_the_4x5_feed_band():
    js = STACK_JS.replace("closeScale: .35,", "closeScale: .35, frame: 'feed',")
    for tpl in ("roof", "driveway"):
        r = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/{tpl}/index.html"], capture_output=True,
                                      text=True, check=True, cwd=ROOT).stdout)
        settled = [f for f in r["frames"] if f["t"] > r["firstAfter"] + .7]
        for f in settled:
            (_, b), (_, a) = f["c"]
            assert b[1] >= 285 + 20 and a[1] + a[3] <= 1635 - 20 and a[1] >= b[1] + b[3] + 20, (tpl, f)
            if f["big"]:
                assert f["big"][1] >= b[1] + b[3] + 8 and f["big"][3] <= a[1] - 8, (tpl, f["big"])
