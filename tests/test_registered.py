"""Cleaned in place (run 40): landscape / phone photos taken from (nearly) the same spot are lined up as whole pictures
(align.register_wide); soft landscape pairs are cleaned inside their card with the trade's tool (motion.js regWipe),
sharp ones get one full-screen window where the clean-up shows."""
import json, os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import align  # noqa: E402
import match  # noqa: E402
import render  # noqa: E402

TPLS = ("driveway", "house-wash", "roof", "windows", "deck")


def wall(w=900, h=560, dirt=True, seed=3, dirt_at=.75):
    """A sided wall with two windows; `dirt`: mould speckle around x = dirt_at."""
    r = np.random.default_rng(seed)
    im = np.full((h, w, 3), (214, 206, 188), np.float32) + r.normal(0, 2, (h, w, 1))
    for y in range(0, h, 26):
        im[y:y + 3] *= .72
    for x0, y0, x1, y1 in ((.06, .12, .2, .52), (.36, .08, .62, .5)):
        X0, Y0, X1, Y1 = int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)
        im[Y0 - 10:Y1 + 10, X0 - 10:X1 + 10] = 238
        im[Y0:Y1, X0:X1] = (42, 46, 58)
        im[(Y0 + Y1) // 2 - 3:(Y0 + Y1) // 2 + 3, X0:X1] = 238
    for k in range(9):                                        # fixtures: vents, a tap, a lamp (texture to match on)
        x, y = int(r.uniform(.03, .95) * w), int(r.uniform(.56, .92) * h)
        cv2.rectangle(im, (x, y), (x + int(r.uniform(8, 26)), y + int(r.uniform(8, 22))), tuple(map(float, r.uniform(60, 170, 3))), -1)
    if dirt:
        n = cv2.GaussianBlur(np.random.default_rng(9).random((h, w)).astype(np.float32), (0, 0), 1.6)
        sp = (n > np.percentile(n, 72)).astype(np.float32)
        g = np.exp(-((np.arange(w) / w - dirt_at) / .13) ** 2)[None, :] * (np.arange(h) / h > .2)[:, None]
        im *= (1 - .45 * sp * g)[..., None]
    return np.clip(im, 0, 255).astype(np.uint8)


def step_aside(im, k=.03, gain=1.0):
    h, w = im.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[-k * w, k * h * .6], [w + k * w * .3, -k * h * .4], [w + k * w * .2, h + k * h * .5], [-k * w * .4, h - k * h * .3]])
    out = cv2.warpPerspective(im, cv2.getPerspectiveTransform(src, dst), (w, h), borderMode=cv2.BORDER_REFLECT)
    return np.clip(out * gain, 0, 255).astype(np.uint8)


def test_same_spot_pair_registers_to_the_pixel():
    b, a = wall(), step_aside(wall(dirt=False))
    r = align.register_wide(b, a)
    assert r and r["cover"] > .8 and r["before"].shape == r["after"].shape
    # the windows (not cleaned) land on each other: edges agree within ~1.5 px at card size
    gb, ga = (cv2.cvtColor(r[k], cv2.COLOR_RGB2GRAY) for k in ("before", "after"))
    (dx, dy), _ = cv2.phaseCorrelate(gb.astype(np.float64), ga.astype(np.float64), cv2.createHanningWindow(gb.shape[::-1], cv2.CV_64F))
    assert abs(dx) < 1.5 and abs(dy) < 1.5
    assert abs(r["lane"] - .75) < .2                          # the hook's clean lane runs through the mould


def test_other_spot_or_moved_things_do_not_register():
    assert align.register_wide(wall(), wall(dirt=False, seed=11)[:, ::-1]) is None      # another wall
    b, a = wall(), wall(dirt=False)
    b[200:520, 560:690] = 25                                  # a van in the before, parked elsewhere in the after
    a[200:520, 730:860] = 25
    assert align.register_wide(b, a) is None


def test_shared_rectangle_leaves_out_a_kept_label():
    b, a = wall(), wall(dirt=False)
    r = align.register_wide(b, a, avoid_before=[(700, 20, 180, 60)])
    assert r
    clean = align.register_wide(b, a)
    assert r["before"].shape != clean["before"].shape or not np.array_equal(r["before"], clean["before"])
    b2 = b.copy(); b2[20:80, 700:880] = (255, 0, 255)         # same geometry: the marked box must not be in the crop
    r2 = align.register_wide(b2, a, avoid_before=[(700, 20, 180, 60)])
    assert r2 and not ((r2["before"][..., 0] > 240) & (r2["before"][..., 1] < 30)).any()


def test_narrow_window_goes_where_the_dirt_was():
    for at in (.2, .8):
        r = align.register_wide(wall(1800, 1120, dirt_at=at), wall(1800, 1120, dirt=False), aspects=(9 / 16,))
        s = r["before"].astype(np.float32).mean(2)
        lost = np.abs(r["after"].astype(np.float32).mean(2) - s).mean()
        mid = wall(1800, 1120, dirt_at=at)[:, 585:1215], wall(1800, 1120, dirt=False)[:, 585:1215]
        assert lost > 1.5 * np.abs(mid[0].astype(np.float32) - mid[1]).mean(), at     # vs a centred 9:16 cut


def test_registered_light_match_reads_the_trim():
    """The after shot darker: the wall and the white trim must come out level, or the clean lane reads as a shadow."""
    b, a = wall(), np.clip(wall(dirt=False) * .86, 0, 255).astype(np.uint8)
    m = match.estimate(b, a, registered=True)
    assert m["why"] == "matched"
    bb, aa = match.apply(b, m["before_lut"]), match.apply(a, m["after_lut"])
    trim = (slice(38, 42), slice(330, 550))
    assert abs(float(bb[trim].mean()) - float(aa[trim].mean())) < .45 * abs(float(b[trim].mean()) - float(a[trim].mean()))


JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, extra] = process.argv.slice(-2);
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = Object.assign({ aligned: false, stacked: true, stackHook: true, closeScale: .35,
    registered: { aspect: 1.5 }, focus: [{ fx: .6, fy: .5, score: 9 }], proofBefore: { fx: .5, fy: .5, zoom: 1.12 },
    proofAfter: { fx: .5, fy: .5, zoom: 1.12 }, peekWide: { fx: .5, fy: .5, zoom: 1 } }, x); }, JSON.parse(extra));
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const rect = id => { const e = document.getElementById(id); if (!e || getComputedStyle(e).display === 'none') return null;
      const r = e.getBoundingClientRect(); return { o: +getComputedStyle(e).opacity, r: [r.left, r.top, r.right, r.bottom] }; };
    const out = []; const end = META.cuts.at(-1);
    for (let i = 0; i / 30 < META.duration; i++) { const t = i / 30; seek(t);
      out.push({ t, L: __plan.layers.filter(l => l.box && l.src), hook: rect('hook'), big: rect('big'), tb: rect('tagB'), ta: rect('tagA') }); }
    return { out, end, meta: { impacts: META.impacts, cuts: META.cuts, sfx: META.sfx, poster: META.poster, vo: META.vo, duration: META.duration } };
  })));
  await b.close();
})();"""


def play(tpl, **extra):
    return json.loads(subprocess.run(["node", "-e", JS, f"{ROOT}/templates/{tpl}/index.html", json.dumps(extra)],
                                     capture_output=True, text=True, check=True, cwd=ROOT).stdout)


@pytest.mark.parametrize("tpl", TPLS)
@pytest.mark.parametrize("no_process", [True, False])
def test_one_card_cleaned_in_place(tpl, no_process):
    r = play(tpl, noProcess=no_process)
    fr, m = r["out"], r["meta"]
    hit = m["impacts"][0]
    start = max(c for c in m["cuts"] if c <= hit)                # the reveal section
    card = None
    for f in fr:
        wide = [l for l in f["L"] if l["src"].endswith("@wide") and l["box"][2] > 500]
        if f["t"] < r["end"] - 1e-6 and wide:
            for l in wide:                                       # one card, one spot, both visits at one framing
                card = card or l["box"]
                assert l["box"] == card, (tpl, f["t"])
            assert len({(l["zoom"], l["fx"], l["fy"]) for l in wide}) == 1, (tpl, f["t"])
    assert card
    at = lambda t: min(fr, key=lambda f: abs(f["t"] - t))
    masked = lambda f: any(k in l for l in f["L"] if l["src"] == "after@wide" for k in ("vmask", "mask", "passes"))
    assert masked(at(hit - .6))                                  # mid-wipe: both in the card
    done = at(hit + .3)
    assert [l["src"] for l in done["L"]] == ["after@wide"]       # then the clean picture alone
    # chips: BEFORE until the clean gets there, AFTER once it has passed; always inside the card
    assert at(hit + .6)["ta"]["o"] > .9 and at(hit + .6)["tb"]["o"] < .05
    if not no_process:
        assert at(start + .62)["tb"]["o"] > .5
    for f in fr:
        for k in ("ta", "tb"):
            if f[k] and f[k]["o"] > .05 and start <= f["t"] < r["end"]:
                x0, y0, x1, y1 = f[k]["r"]
                assert x0 >= card[0] + 8 and x1 <= card[0] + card[2] - 8 and y0 >= card[1] + 8 and y1 <= card[1] + card[3] - 8
        for k in ("hook", "big"):                                # text stays off the picture
            if f[k] and f[k]["o"] > .05 and f["t"] < r["end"] and f["L"] and all(l["src"].endswith("@wide") for l in f["L"]):
                assert f[k]["r"][3] <= card[1] - 20, (tpl, k, f["t"], f[k]["r"])
    # the hook already shows a clean lane / stripe (windows: the peek card instead)
    assert (len([l for l in at(2.1)["L"] if l["src"] == "after@wide"]) == 1)
    assert start < m["poster"] < hit                             # half clean: the still that sells the job
    vo = [l for l in m["vo"] if not l.get("drop") and start <= l["at"] < r["end"]]
    assert vo and .1 <= vo[0]["at"] - hit <= 1.0, (tpl, vo)       # the result line lands with the clean
    # the end card: the same picture split by the divider, never zooming back out
    z = [l["zoom"] for f in fr if f["t"] >= r["end"] for l in f["L"] if l["src"] == "after@wide"]
    assert z == sorted(z) and {l["src"] for l in fr[-1]["L"]} == {"before@wide", "after@wide"}
    assert len({(l["fx"], l["zoom"]) for l in fr[-1]["L"]}) == 1


@pytest.mark.parametrize("tpl", TPLS)
def test_unaligned_photo_only_sound_lands_on_the_cut(tpl):
    """The thump, the music's drop and the result line belong to the cut to the after (they came ~1.7 s after it)."""
    r = play(tpl, registered=None, stackHook=True, noProcess=True)
    cut = next(f["t"] for f in r["out"] if f["t"] >= r["meta"]["cuts"][0] - 1e-6 and any(l["src"] == "after@wide" and l["box"][2] > 500 for l in f["L"]))
    assert abs(r["meta"]["impacts"][0] - cut) < .12, (tpl, r["meta"]["impacts"], cut)
    vo = [l for l in r["meta"]["vo"] if not l.get("drop") and r["meta"]["cuts"][0] <= l["at"] < r["end"]]
    assert vo and 0 < vo[0]["at"] - cut <= 1.0, (tpl, vo, cut)


def test_photo_pair_end_to_end(tmp_path):
    """Soft landscape pair -> registered card; the same pair sharp -> full-screen aligned window. Both render."""
    for name, size, want in (("soft", (900, 560), "cleaned in place"), ("sharp", (3600, 2240), "one 9:16 window")):
        d = tmp_path / name; d.mkdir()
        b = cv2.resize(wall(), size, interpolation=cv2.INTER_CUBIC)
        a = cv2.resize(step_aside(wall(dirt=False)), size, interpolation=cv2.INTER_CUBIC)
        if name == "sharp":       # run 71: a cubic upscale is soft (ingest.real_share); a real 12 MP photo has grain
            g = np.random.default_rng(7).normal(0, 7, (size[1], size[0], 1))
            b, a = (np.clip(x.astype(np.float32) + g, 0, 255).astype(np.uint8) for x in (b, a))
        cv2.imwrite(str(d / "before.jpg"), b[..., ::-1]); cv2.imwrite(str(d / "after.jpg"), a[..., ::-1])
        out = subprocess.run([sys.executable, f"{ROOT}/render/render.py", f"{ROOT}/templates/house-wash", str(d), str(tmp_path / f"{name}.mp4"),
                              "--seconds", "1.5"], capture_output=True, text=True, cwd=ROOT)
        assert out.returncode == 0, out.stderr[-800:]
        assert want in out.stdout, out.stdout
        rep = json.load(open(tmp_path / f"{name}.footage.json"))
        codes = [w["code"] for w in rep["after"]["warnings"]]
        assert "not_lined_up" not in codes                       # they were lined up: no re-shoot tip about it
        assert os.path.exists(tmp_path / f"{name}.still.jpg") and os.path.exists(tmp_path / f"{name}.still45.jpg")


def test_close_up_goes_to_the_mould_not_to_a_changed_reflection():
    import focus
    b, a = (cv2.resize(wall(1080, 1920, dirt=d, dirt_at=.7), (1080, 1920)) for d in (True, False))
    b[200:900, 60:330], a[200:900, 60:330] = (30, 32, 40), (58, 60, 70)      # dark glass, another reflection
    p = focus.change_points(b, a, change=focus.cleaned_map(b, a))
    assert p and abs(p[0]["fx"] - .7) < .2, p
    g = focus.change_points(b, a, change=focus.cleaned_map(b, a, glass=True))
    assert g                                                     # a window job still sees the glass


def test_collage_divider_is_shaved_off_before_after_photos(tmp_path):
    """A before cut out of a side-by-side collage keeps a few px of its white divider; on the card it drew a white line."""
    import ingest
    im = wall(); im[:, -9:] = 255; im[-5:] = 255
    cv2.imwrite(str(tmp_path / "b.png"), im[..., ::-1])
    m = ingest.ingest_image(str(tmp_path / "b.png"), str(tmp_path / "o.png"))
    w = cv2.imread(m["wide"])
    assert w[:, -3:].mean() < 235 and w[-3:].mean() < 235
    assert m["crop"][2] <= 900 - 9 and m["crop"][3] <= 560 - 5 and m["src_size"] == [m["crop"][2] - m["crop"][0], m["crop"][3] - m["crop"][1]]


def test_name_is_never_cut_or_misplaced():
    """End card: the tails of g / y / p fit inside the name's box. Hook: the byline sits under the hook on any seek."""
    js = """const { chromium } = require('playwright'); (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { business: 'Gypsy Jetty Cleaning', aligned: true }; });
      await p.goto('file://' + process.argv.at(-1)); await p.evaluate(async () => { await document.fonts.ready; relayout(); });
      console.log(JSON.stringify(await p.evaluate(() => { seek(16); seek(1.5);
        const h = document.getElementById('hook').getBoundingClientRect(), y = document.getElementById('byline').getBoundingClientRect();
        seek(META.duration - .1); const z = document.querySelector('#end .biz'), c = getComputedStyle(z);
        return { gap: y.top - h.bottom, below: z.clientHeight - parseFloat(c.fontSize) * 1.02, fs: parseFloat(c.fontSize) }; })));
      await b.close(); })();"""
    r = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/roof/index.html"], capture_output=True, text=True,
                                  check=True, cwd=ROOT).stdout)
    assert 10 <= r["gap"] <= 60, r
    assert r["below"] >= .15 * r["fs"], r


@pytest.mark.parametrize("tpl", TPLS)
def test_stacked_after_comes_soon_when_the_process_was_shown(tpl):
    r = play(tpl, registered=None, stackHook=True, noProcess=False)
    start = r["meta"]["cuts"][-2]
    cut = next(f["t"] for f in r["out"] if f["t"] >= start and any(l["src"] == "after@wide" for l in f["L"]))
    assert .7 < cut - start < 1.0, (tpl, cut, start)                   # was ~2.3 s of the before alone
    assert 1.6 < r["end"] - cut < 4.2                                    # both cards held long enough, not longer
    vo = [l["at"] for l in r["meta"]["vo"]]
    assert vo == sorted(vo) and vo[-1] >= r["end"] - .01                 # the CTA line moved with the end card


def test_brighter_after_is_the_cleanup_not_the_light():
    """A wholly dirty surface: nothing in the before is clean, so a brighter after must not be graded back down."""
    a = wall(dirt=False)
    b = np.clip(a * .74, 0, 255).astype(np.uint8)
    m = match.estimate(b, a, registered=True)
    assert m["gain"][1] <= match.estimate(b, a)["gain"][1] + 1e-6      # no stronger than the conservative rule


@pytest.mark.parametrize("tpl", TPLS)
def test_feed_and_long_copy_stay_off_the_card(tpl):
    long = {"hook": "Eight years of black algae on the north side.\n*Gone* by lunch", "result": "Wonderful white walls,\nwow. Wow."}
    for extra in ({"frame": "feed"}, long, dict(long, frame="feed")):
        r = play(tpl, noProcess=True, **extra)
        for f in r["out"]:
            if f["t"] >= r["end"] or not f["L"]:
                continue
            card = next(l["box"] for l in f["L"] if l["src"].endswith("@wide") and l["box"][2] > 500)
            for k in ("hook", "big"):
                if f[k] and f[k]["o"] > .05:
                    assert f[k]["r"][3] <= card[1] - 16, (tpl, extra.get("frame"), k, f["t"], f[k]["r"], card)
                    assert f[k]["r"][1] >= (300 if extra.get("frame") == "feed" else 240), (tpl, k, f[k]["r"])


@pytest.mark.parametrize("reg", [None, {"aspect": 1.5}])
def test_driveway_caption_never_sits_on_a_card(reg):
    js = JS.replace("ta: rect('tagA') }", "ta: rect('tagA'), cap: rect('cap') }")
    words = [{"w": "Same", "t0": 0, "t1": .3}, {"w": "morning.", "t0": .3, "t1": .7}]
    for no_process in (True, False):
        base = dict(registered=reg, noProcess=no_process)
        at = play("driveway", **base)["meta"]["vo"][2]["at"]
        tim = [{"at": 0, "dur": .1, "words": []}, {"at": 0, "dur": .1, "words": []}, {"at": at, "dur": .7, "words": words}]
        r = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/driveway/index.html", json.dumps(dict(base, voTiming=tim))],
                                      capture_output=True, text=True, check=True, cwd=ROOT).stdout)
        seen = [f for f in r["out"] if f["cap"] and f["cap"]["o"] > .9]
        assert len(seen) > 10
        for f in seen:
            for l in f["L"]:
                y0, y1 = l["box"][1], l["box"][1] + l["box"][3]
                assert f["cap"]["r"][3] <= y0 + 1 or f["cap"]["r"][1] >= y1 - 1, (reg, no_process, f["t"], f["cap"]["r"], l["box"])


def slab(dirt=True, seed=5, w=1200, h=800):
    """Poured concrete: pale, next to no edges, a fine mottle and a few stones; `dirt` = heavy blotchy algae on it."""
    r = np.random.default_rng(seed)
    n = lambda s, q: cv2.GaussianBlur(q.random((h, w)).astype(np.float32) - .5, (0, 0), s) * s
    g = 188 + 26 * n(2.2, r) + 30 * n(7, r)
    for _ in range(900):
        cv2.circle(g, (int(r.uniform(0, w)), int(r.uniform(0, h))), int(r.integers(3, 7)), float(r.uniform(128, 232)), -1, cv2.LINE_AA)
    im = np.repeat(g[..., None], 3, 2)
    if dirt:
        q = np.random.default_rng(77)
        blot = np.clip(.5 + 3.2 * n(22, q), 0, 1)
        speck = (n(1.8, q) > .12).astype(np.float32)
        im *= (1 - .28 * blot - .1 * speck * blot)[..., None] * np.float32([.97, 1, .86])
    return np.clip(im, 0, 255).astype(np.uint8)


def test_plain_concrete_is_proven_by_its_matches():
    """A slab has few edges to agree on (tile gate .5: two cards, on the trade's commonest job); its matched points do
    prove the spot. Another slab, or a wall, doesn't get in by the same door."""
    b, a = slab(), step_aside(slab(dirt=False), k=.02)
    r = align.register_wide(b, a)
    assert r and r["tiles"] < align.REG_TILES, r and r["tiles"]             # (the old gate alone would refuse it)
    h, w = a.shape[:2]
    c = np.float32([[[.1 * w, .1 * h]], [[.9 * w, .1 * h]], [[.9 * w, .9 * h]], [[.1 * w, .9 * h]]])
    k = .02
    T = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(
        [[-k * w, k * h * .6], [w + k * w * .3, -k * h * .4], [w + k * w * .2, h + k * h * .5], [-k * w * .4, h - k * h * .3]]))
    on_after = cv2.perspectiveTransform(c, T)                                  # where the before's points went
    A = cv2.perspectiveTransform(on_after, r["warp_after"])
    B = cv2.perspectiveTransform(c, r["warp_before"])
    assert np.abs(A - B).max() < 2.5
    assert align.register_wide(slab(), slab(dirt=False, seed=6)) is None
    assert align.register_wide(slab(), wall(dirt=False)) is None


def test_accepted_alignment_gets_a_last_look():
    """Real deck pair at phone resolution: two spots, accepted by a hair, and the hook glued two photos together."""
    b, a = (cv2.resize(wall(1080, 1920, dirt=d), (1080, 1920)) for d in (True, False))
    I = np.eye(2, 3, dtype=np.float32)
    ok = dict(before=I, after=I, zoom=1.05)
    assert align._stands(b, a, ok)
    assert align.plan_alignment(b, a)["ok"]
    assert not align._stands(b, a, dict(ok, after=np.float32([[1, 0, 60], [0, 1, 45]])))       # two frames apart
    m, n = b.copy(), a.copy()
    m[900:1500, 150:450] = 20; n[900:1500, 600:900] = 20                                          # the van moved
    assert not align._stands(m, n, ok)


def _figure(im, x, y, w, h, col, seed):
    """A person / a bucket: a coloured, textured thing (clothes, folds, a rope)."""
    r = np.random.default_rng(seed)
    n = cv2.GaussianBlur(r.normal(0, 40, (h, w)).astype(np.float32), (0, 0), 1.5)[..., None] * 5
    im[y:y + h, x:x + w] = np.clip(np.float32(col) + n, 0, 255).astype(np.uint8)


def test_someone_who_moved_onto_where_he_stood_is_not_cleaned_through():
    """Real windows pair: between the photos the washer went up and his bucket now hangs where his leg was. Pale -> dark
    and dark -> pale don't both show (the flip test passed it) and the wipe cut him in two."""
    b, a = wall(), wall(dirt=False)
    _figure(b, 600, 260, 40, 240, (30, 30, 34), 1)            # his leg
    _figure(a, 590, 300, 110, 170, (40, 60, 150), 2)          # the bucket, where the leg was
    _figure(a, 650, 40, 150, 240, (200, 90, 40), 3)           # and him, higher up, in a hi-vis vest
    assert align.arrived(b, a) and not align.arrived(wall(), wall(dirt=False))
    assert align.register_wide(b, step_aside(a)) is None
    I = np.eye(2, 3, dtype=np.float32)
    B, A = (cv2.resize(x, (1080, 1920)) for x in (b, a))
    assert not align._stands(B, A, dict(before=I, after=I, zoom=1.05))


def test_new_shadows_are_not_something_that_moved():
    """The sun moves between visits: dappled shade over a third of the after still lines up (a shadow keeps the hue)."""
    b, a = wall(), wall(dirt=False)
    n = cv2.GaussianBlur(np.random.default_rng(3).random(a.shape[:2]).astype(np.float32), (0, 0), 25)
    m = cv2.GaussianBlur((n > np.percentile(n, 70)).astype(np.float32), (0, 0), 2)
    a = np.clip(a * (1 - .45 * m)[..., None] * np.float32([.96, .98, 1.04]), 0, 255).astype(np.uint8)
    assert not align.arrived(b, a)
    assert align.register_wide(b, step_aside(a))


@pytest.mark.parametrize("no_process", [True, False])
def test_registered_deck_washes_board_by_board(no_process):
    """Run 45 (NEXT #7): a lined-up deck card with seams is washed one board at a time on its seams (like the full-screen
    deck); the hook teaser cleans one whole board, not a lane across them. Without seams: the rinse as before."""
    cuts = [0, .1, .22, .35, .49, .63, .78, .9, 1]
    r = play("deck", noProcess=no_process, registered={"aspect": 1.5, "mid": [.5, .5],
                                                       "boards": {"axis": "h", "slope": 0, "cuts": cuts}})
    fr, hit = r["out"], r["meta"]["impacts"][0]
    at = lambda t: min(fr, key=lambda f: abs(f["t"] - t))
    card = next(l["box"] for f in fr for l in f["L"] if l["src"] == "before@wide")
    after = lambda f: [l for l in f["L"] if l["src"] == "after@wide" and "vmask" in l]
    # mid-wash: several bands at once, each between two seams (under the card's push), fronts staggered top first
    mid = at(hit - .7)
    assert len(after(mid)) >= 3, "no board-by-board wash"
    for l in after(mid):
        z = l["zoom"]
        y0, y1 = (v * 1920 for v in l["vmask"])
        ys = [card[1] + (.5 + (c - .5) * z) * card[3] for c in cuts]
        assert min(abs(y0 + .002 * 1920 - y) for y in ys) < 1.5 and min(abs(y1 - .002 * 1920 - y) for y in ys) < 1.5, (y0, y1, ys)
    going = [l for l in after(mid) if l["mask"][1] < (card[0] + card[2]) / 1080]      # (done boards and the teased one: whole)
    fronts = [l["mask"][1] for l in sorted(going, key=lambda l: l["vmask"][0])]
    assert len(fronts) >= 2 and fronts == sorted(fronts, reverse=True), fronts          # the upper board is further along
    # the hook's teaser: one band (a whole board pair), between seams
    tz = [l for l in at(1.6)["L"] if l["src"] == "after@wide"]
    assert len(tz) == 1 and "vmask" in tz[0], tz
    # no seams: the old rinse (one ragged sheet)
    r = play("deck", noProcess=no_process, registered={"aspect": 1.5, "mid": [.5, .5]})
    assert not any(len(after(f)) >= 2 for f in r["out"])
