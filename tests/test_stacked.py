"""Stacked before/after (run 37): landscape before/after that would be soft at full bleed are shown whole as two
cards, read from native-aspect copies; the after card grows into the end card's proof card."""
import json, os, subprocess, sys
import pytest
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
    # run 46: a sharp landscape pair whose after slice is blank (weak) is stacked too, so both visits are on screen
    assert render.stack_pair({"before": L(.98), "after": L(.99)}, aligned=False, weak=True)
    assert not render.stack_pair({"before": L(.98), "after": L(.99)}, aligned=True, weak=True)   # aligned keeps its wipe
    assert not render.stack_pair({"before": {"src_px": .98, "wide_size": None}, "after": L(.99)}, aligned=False, weak=True)
    os.environ["CREWREEL_NO_STACK"] = "1"
    try:
        assert not render.stack_pair({"before": L(.26), "after": L(.26)}, aligned=False)
        assert not render.stack_pair({"before": L(.98), "after": L(.99)}, aligned=False, weak=True)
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
      if (c.length) out.frames.push({ t, c: c.map(l => [l.src, l.box]), big: rect('big'), tb: rect('tagB'), ta: rect('tagA'),
                                     scrim: +getComputedStyle(document.getElementById('scrim')).opacity });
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
        stk = [f for f in r["frames"] if any(src == "before@wide" for src, _ in f["c"])]
        assert stk and all(f["scrim"] == 0 for f in stk), (tpl, [f["scrim"] for f in stk][:5])   # no dimming
        held = [f for f in settled if f["t"] < r["firstAfter"] + 1.5]
        assert held and all(f["tb"] and f["ta"] for f in held), (tpl, [(f["t"], f["tb"], f["ta"]) for f in held][:3])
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


def test_stacked_photos_come_from_the_wide_originals(tmp_path):
    """4:5 stacked (before above, after below, each the whole landscape width), 4:3 side by side; both full size."""
    import still
    b = np.zeros((506, 850, 3), np.uint8); b[:, :] = (200, 40, 40)
    a = np.zeros((506, 850, 3), np.uint8); a[:, :] = (40, 40, 200)
    b[:, :60] = (0, 255, 0)                                            # left edge marker: the tile keeps ~95 % of the width
    f = cv2.imread(still.make_feed_wide(b, a, str(tmp_path / "f.jpg")))
    assert f.shape == (1350, 1080, 3)
    assert f[300, 540, 2] > 150 and f[1000, 540, 0] > 150              # BGR: before (red) on top, after (blue) below
    assert f[300, 5, 1] > 200                                          # the before's own left edge is in the tile
    s = cv2.imread(still.make_wide(b, a, str(tmp_path / "s.jpg"), .5, .5))
    assert s.shape == (810, 1080, 3) and s[400, 200, 2] > 150 and s[400, 880, 0] > 150


def test_wide_first_frame_reads_photo_and_video(tmp_path):
    img = np.random.default_rng(2).integers(0, 255, (360, 640, 3), dtype=np.uint8)
    cv2.imwrite(str(tmp_path / "w.png"), img)
    assert render.wide_first_frame({"wide": str(tmp_path / "w.png")}).shape == (360, 640, 3)
    v = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=1",
                    "-pix_fmt", "yuv420p", v], check=True)
    f = render.wide_first_frame({"src": v, "wide_pre": [], "wide_size": [1280, 720]})
    assert f.shape == (720, 1280, 3) and f.std() > 10


HOOK_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const card = () => window.__plan.layers.find(l => l.src === 'before@wide' && l.box);
    const hook = () => { const r = document.getElementById('hook').getBoundingClientRect(); return [r.top, r.bottom]; };
    const out = { hook: [] };
    for (const t of [.2, 1.0, T.hook - .04]) { seek(t); const c = card();
      out.hook.push({ t, box: c && c.box, zoom: c && c.zoom, full: window.__plan.layers.some(l => l.src === 'before' && !l.box && !l.blur),
                      text: hook(), scrim: +getComputedStyle(document.getElementById('scrim')).opacity }); }
    seek(T.action + 1 / 30); const r = card(); out.reveal = r && { box: r.box, zoom: r.zoom };
    return out;
  })));
  await b.close();
})();"""


def test_stacked_hook_opens_on_the_before_card_and_carries_into_the_reveal():
    """Very low-res stacked footage: no full-bleed hook; the before card sits under the hook line, no scrim, and
    (no process shots) its last hook frame is the reveal's first framing."""
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        base = {"aligned": False, "stacked": True, "stackHook": True, "closeScale": .35, "noProcess": True,
                "proofBefore": {"fx": .5, "fy": .5, "zoom": 1.12}, "proofAfter": {"fx": .5, "fy": .5, "zoom": 1.12}}
        r = json.loads(subprocess.run(["node", "-e", HOOK_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", base])],
                                      capture_output=True, text=True, check=True, cwd=ROOT).stdout)
        for h in r["hook"]:
            assert h["box"] and not h["full"] and h["scrim"] == 0, (tpl, h)
            assert h["text"][1] <= h["box"][1] - 16, (tpl, h)              # the hook line sits above the card
        last = r["hook"][-1]
        assert r["reveal"] and max(abs(a - b) for a, b in zip(last["box"], r["reveal"]["box"])) < 1.5, (tpl, last, r["reveal"])
        assert abs(last["zoom"] - r["reveal"]["zoom"]) < .01, (tpl, last["zoom"], r["reveal"]["zoom"])



PUSH_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  console.log(JSON.stringify(await p.evaluate(() => {
    const z = src => { const c = window.__plan.layers.find(l => l.src === src && l.box); return c ? c.zoom : null; };
    const out = [];
    // sample until the before card leaves (the end card's entrance takes it): every template's reveal end
    for (let t = .05; t < META.duration; t += .1) { seek(t); const zb = z('before@wide');
      // the end card's proof tiles are their own before@wide layers on their own framing: stop there
      if (out.length && (zb === null || zb < out[out.length - 1][1] - .01)) break;
      out.push([+t.toFixed(2), zb, z('after@wide')]); }
    return out;
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_stacked_photo_only_cards_never_stop(tpl):
    """Run 39: a photo-only stacked reel is one constant push from the first frame to the end card. It used to
    freeze where the hook's eased pull-out met the reveal's eased push (real roof: ~0.6 s still) and sat dead still
    for the reveal's last second. Every 0.1 s step the before card moves; the after card moves faster; small zoom."""
    base = {"aligned": False, "stacked": True, "stackHook": True, "closeScale": .35, "noProcess": True,
            "proofBefore": {"fx": .5, "fy": .5, "zoom": 1.12}, "proofAfter": {"fx": .5, "fy": .5, "zoom": 1.12}}
    r = json.loads(subprocess.run(["node", "-e", PUSH_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", base])],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    zb = [(t, b) for t, b, _ in r if b is not None]
    assert len(zb) > 40, (tpl, len(zb))
    for (t0, a), (t1, b) in zip(zb, zb[1:]):
        assert b - a > .0005, (tpl, t0, a, b)                   # never a still step
    assert 1.0 <= zb[0][1] < 1.02 and zb[-1][1] <= 1.12, (tpl, zb[0], zb[-1])
    za = [(t, a, b) for t, b, a in r if a is not None and b is not None]
    assert za and za[-1][1] > za[-1][2], (tpl, za[-1])          # the after comes forward


PEEK_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  console.log(JSON.stringify(await p.evaluate(() => {
    seek(Math.min(1.8, T.hook - .4));
    return window.__plan.layers.filter(l => l.box && l.radius === 32 * (l.box[2] / 340) || (l.box && Math.abs(l.box[2] / l.box[3] - 340 / 480) < .02))
      .filter(l => l.src).map(l => ({ src: l.src, fx: l.fx, fy: l.fy, zoom: l.zoom }));
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_stacked_peek_reads_the_wide_after(tpl):
    """Run 39: a stacked reel's AFTER peek is framed on the wide after (P.peekWide), not on the 9:16 slice — the
    slice sits where the visits share structure, often what wasn't cleaned (real roof: a brick chimney under
    'Black streaks? That's algae.'). Unstacked reels keep the 9:16 after."""
    base = {"aligned": False, "stacked": True, "stackHook": True, "closeScale": .35, "noProcess": True,
            "proofBefore": {"fx": .5, "fy": .5, "zoom": 1.12}, "proofAfter": {"fx": .3, "fy": .5, "zoom": 1.12},
            "peekWide": {"fx": .56, "fy": .5, "zoom": 1.0}}
    run = lambda p: json.loads(subprocess.run(["node", "-e", PEEK_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", p])],
                                              capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    pk = run(base)
    assert pk and all(l["src"] == "after@wide" and l["fx"] == .56 and l["zoom"] < 1.05 for l in pk), (tpl, pk)
    flat = {k: v for k, v in base.items() if k not in ("stacked", "stackHook", "peekWide")}
    pk = run(flat)
    assert pk and all(l["src"] == "after" and l["fx"] == .3 for l in pk), (tpl, pk)
    # run 55: someone in the after -> the renderer frames the peek on its own shape (P.peekFrame), used over proofAfter
    pk = run(dict(flat, peekFrame={"fx": .62, "fy": .3, "zoom": 1.12}))
    assert pk and all(l["src"] == "after" and l["fx"] == .62 and l["fy"] == .3 for l in pk), (tpl, pk)


END_FX_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, P] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(P => { window.PARAMS = P; }, P);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const end = META.cuts.at(-1), tiles = () => window.__plan.layers.filter(l => l.box && l.src).map(l => ({ src: l.src, fx: l.fx, fy: l.fy, zoom: l.zoom }));
    seek(end); const join = tiles(); seek(end + 2.5); return { join, settled: tiles() };
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_stacked_end_tiles_frame_their_own_picture(tpl):
    """Run 45: the end card's tiles were centred where the 9:16 window sat (real roof: half of each tile brick chimney).
    They now land on P.endFx (focus.card_framing on each wide picture); the join still starts from the cards' framing."""
    P = {"aligned": False, "stacked": True, "closeScale": .35, "wideFx": {"before": .85, "after": .87},
         "endFx": {"before": .58, "after": .53},
         "proofBefore": {"fx": .5, "fy": .5, "zoom": 1.12}, "proofAfter": {"fx": .5, "fy": .5, "zoom": 1.12}}
    r = json.loads(subprocess.run(["node", "-e", END_FX_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", P])],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    s = {l["src"]: l["fx"] for l in r["settled"]}
    assert abs(s["after@wide"] - .53) < 1e-6 and abs(s["before@wide"] - .58) < 1e-6, (tpl, r["settled"])
    ja = [l for l in r["join"] if l["src"] == "after@wide"]
    assert ja and abs(ja[0]["fx"] - .87) < .02, (tpl, r["join"])


def test_window_tile_keeps_the_9x16_framing():
    """Run 46: a sharp pair stacked only because the after's slice was blank keeps the end tiles it had in the 9:16
    windows (real stucco: framed afresh on the wide picture, the before tile was plain wall; the 9:16 one had the streaks)."""
    vw = render.END_TILE_ASPECT * 2222 / 4032
    fx, t = render.window_tile({"fx": .54, "fy": .47, "zoom": 1.12}, .64, (2222, 4032), vw)
    assert abs(fx - (.64 + .04 * 9 / 16 * 2222 / 4032)) < 1e-3 and t["fy"] == .47
    assert abs(t["zoom"] - 1.12 * render.END_TILE_ASPECT / (9 / 16)) < 1e-3          # same view height as the 9:16 tile
    fx, t = render.window_tile({"fx": .9, "fy": .02, "zoom": 1.3}, .95, (2222, 4032), vw)
    assert fx <= 1 - vw / t["zoom"] / 2 + 1e-3 and t["fy"] >= .5 / t["zoom"] - 1e-3   # never past the picture's edges


@pytest.mark.parametrize("tpl", ["house-wash", "driveway"])
def test_stacked_end_tiles_take_their_window_framing(tpl):
    P = {"aligned": False, "stacked": True, "closeScale": .35, "wideFx": {"before": .64, "after": .66},
         "endFx": {"before": .65, "after": .34}, "endTile": {"before": {"zoom": 1.58, "fy": .47}, "after": {"zoom": 1.83, "fy": .28}},
         "proofBefore": {"fx": .5, "fy": .5, "zoom": 1.12}, "proofAfter": {"fx": .5, "fy": .5, "zoom": 1.12}}
    r = json.loads(subprocess.run(["node", "-e", END_FX_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", P])],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    s = {l["src"]: l for l in r["settled"]}
    assert abs(s["after@wide"]["fy"] - .28) < 1e-6 and abs(s["before@wide"]["fy"] - .47) < 1e-6, r["settled"]
    assert 1.83 <= s["after@wide"]["zoom"] < 1.9 and 1.58 <= s["before@wide"]["zoom"] < 1.65, r["settled"]


def test_window_tile_for_the_peek_box():
    """Run 47: the hook's peek on a blank-after stack keeps the 9:16 proof framing too, at the peek's own box shape."""
    vw = render.PEEK_ASPECT * 2222 / 4032
    fx, t = render.window_tile({"fx": .5, "fy": .46, "zoom": 1.12}, .66, (2222, 4032), vw, aspect=render.PEEK_ASPECT)
    assert abs(fx - .66) < 1e-3 and t["fy"] == .46
    assert abs(t["zoom"] - 1.12 * render.PEEK_ASPECT / (9 / 16)) < 1e-3
