"""End card: footage drawn inside the proof card (compositor `box` layers) and the card's layout."""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render  # noqa: E402

W, H = render.W, render.H


def test_box_alpha_is_a_rounded_rect():
    a = render.box_alpha([100, 300, 880, 560], radius=44)[..., 0]
    assert a[580, 540] == 1 and a[100, 540] == 0 and a[580, 50] == 0     # inside / above / left
    assert a[302, 102] == 0                                               # corner cut by the radius
    assert a[300 + 44, 100 + 1] == 1                                      # straight edge below the corner
    # square corners (the end card's first frame is the whole screen): fully opaque inside, soft only at the edge
    sq = render.box_alpha([0, 0, W, H], radius=0)[..., 0]
    assert sq.min() >= .5 and sq[1:-1, 1:-1].min() == 1 and sq[H // 2, W // 2] == 1
    sq = render.box_alpha([96.5, 316, 888, 560], radius=2)[..., 0]
    assert sq[320:870, 100:980].min() == 1 and sq[600, 90] == 0


def test_into_box_frames_the_focus_point():
    """A marker at the focus point must land in the middle of the box, filling it (cover, no bars)."""
    img = np.zeros((H, W, 3), np.float32)
    img[1150:1250, 500:600] = 255                                         # marker around (550, 1200)
    box = [96, 316, 888, 560]
    out = render.into_box(img, box, zoom=1.0, fx=550 / W, fy=1200 / H)
    ys, xs = np.where(out[..., 0] > 128)
    cy, cx = ys.mean(), xs.mean()
    assert abs(cx - (box[0] + box[2] / 2)) < 30 and abs(cy - (box[1] + box[3] / 2)) < 30
    assert out[:box[1] - 2].max() == 0 and out[box[1] + box[3] + 2:].max() == 0   # nothing outside the box


def test_end_card_layout_fits_safe_zones_and_long_names():
    """Proof card, name and CTA sit between the top 300 px and bottom 520 px UI zones; long names shrink."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; });
      const r = await p.evaluate(() => {
        seek(META.duration - .1);
        const box = s => document.querySelector('#end ' + s).getBoundingClientRect();
        const biz = document.querySelector('#end .biz');
        const kinds = window.__plan.layers.map(L => L.box ? (L.src || 'shadow') : 'bg');
        return { proof: box('.proof'), id: box('.id'), cta: box('.cta'), url: box('.url'), over: biz.scrollWidth - biz.clientWidth,
                 lines: Math.round(biz.scrollHeight / parseFloat(getComputedStyle(biz).fontSize) / 1.02), kinds };
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    params = {"business": "Northern Lights Pressure Washing & Soft Wash Co", "area": "Greater Reykjavík",
              "url": "example.com/quote", "aligned": True}
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
        r = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True,
                                      cwd=ROOT).stdout)
        assert r["proof"]["top"] >= 300 and r["url"]["bottom"] <= H - 520, (tpl, r)
        assert r["cta"]["height"] > 100 and r["id"]["bottom"] < r["cta"]["top"] - 16, (tpl, r)
        assert r["lines"] <= 2, (tpl, r)
        assert r["over"] <= 1, f"{tpl}: business name overflows ({r['over']} px)"
        assert r["kinds"] == ["bg", "shadow", "before", "after"], r["kinds"]


def test_feed_frame_keeps_every_text_inside_the_4x5_crop():
    """frame=feed: hook, byline, plates, captions and the whole end card sit inside y 285..1635."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { frame: 'feed', aligned: true, business: 'Golden Exterior Care' }; });
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(() => {
        const out = [];
        for (let t = 0; t < META.duration; t += .25) {
          seek(t);
          for (const el of document.querySelectorAll('body *')) {
            if (!el.childElementCount && el.textContent.trim()) {
              const s = getComputedStyle(el), r = el.getBoundingClientRect();
              let vis = r.height > 0 && s.visibility !== 'hidden';
              for (let a = el; a && vis; a = a.parentElement) if (getComputedStyle(a).display === 'none' || +getComputedStyle(a).opacity < .05) vis = false;
              if (vis && (r.top < 285 || r.bottom > 1635)) out.push([t, el.className || el.id || el.parentElement.className, Math.round(r.top), Math.round(r.bottom)]);
            }
          }
        }
        return out;
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html"])
        out = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
        assert out == [], f"{tpl}: text outside the feed crop: {out[:5]}"


def test_end_card_backdrop_has_the_same_depth_whatever_the_footage():
    """Grey siding, bright concrete or dark decking: the graded backdrop lands on one deep luma (white text
    always has the same contrast), keeps the scene's colour as a tint and falls off towards the bottom."""
    for rgb in ((150, 150, 150), (235, 232, 225), (60, 42, 30), (90, 140, 70)):
        img = np.broadcast_to(np.array(rgb, np.float32), (H, W, 3)).copy()
        out = render.tone(img, luma=34, sat=1.35, fall=.4)
        y = out @ render.LUMA
        assert abs(y.mean() - 34) < 6, (rgb, y.mean())
        assert y[:300].mean() > y[-300:].mean() * 1.3                     # deeper at the bottom
        hue_in, hue_out = np.argsort(rgb), np.argsort(out[H // 2, W // 2])
        if max(rgb) - min(rgb) > 20:
            assert hue_in[-1] == hue_out[-1]                              # dominant channel survives
    # white text (area line is 72% white) stays above WCAG AA on the backdrop's brightest part
    out = render.tone(np.full((H, W, 3), 240, np.float32), luma=34)
    lum = lambda v: (lambda c: np.where(c <= .03928, c / 12.92, ((c + .055) / 1.055) ** 2.4))(np.asarray(v) / 255) @ render.LUMA
    bg = float(lum(out[:H // 2].reshape(-1, 3).max(0)))
    fg = float(lum([.72 * 255 + .28 * out[:H // 2].max()] * 3))
    assert (fg + .05) / (bg + .05) > 4.5


def test_end_card_proof_keeps_a_slow_push_after_the_divider_settles():
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: true }; });
      await p.goto('file://' + process.argv.at(-1));
      console.log(JSON.stringify(await p.evaluate(() => [.8, 1.0, 1.2, 1.6, 2.2, 2.9].map(e => {
        const L = EndCard.layers(13.4 + e, 13.4); return L.filter(l => l.src === 'before')[0].zoom; }))));
      await b.close();
    })();"""
    zs = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/windows/index.html"], capture_output=True,
                                   text=True, check=True, cwd=ROOT).stdout)
    assert all(abs(z - 1.15) < 1e-3 for z in zs[:3])          # still once the card has landed, while the divider moves
    assert zs[2] < zs[3] < zs[4] < zs[5] <= 1.22 + 1e-9       # then a slow push to the end (<= ~6 %)
    assert zs[5] - zs[4] < .05


def test_into_box_full_frame_is_the_ken_burns_frame_and_detail_matches():
    """The end card starts as the last close-up: a full-frame box at the close-up's zoom/focus draws exactly
    what transform() drew, and a 2x detail frame lands on the same picture."""
    rng = np.random.default_rng(3)
    small = cv2_resize(rng.uniform(0, 255, (96, 54, 3)).astype(np.float32), (W, H))
    a = render.transform(small, 1.77, .4, .62)
    b = render.into_box(small, [0, 0, W, H], 1.77, .4, .62)
    assert np.abs(a - b)[4:-4, 4:-4].mean() < 1.0
    big = cv2_resize(small, (2 * W, 2 * H))
    c = render.into_box(big, [96, 316, 888, 560], 1.15, .4, .62)
    d = render.into_box(small, [96, 316, 888, 560], 1.15, .4, .62)
    assert np.abs(c - d)[330:860, 110:970].mean() < 2.0
    # sub-pixel boxes: a box half a pixel wider moves the content by at most a pixel, no black edge inside
    e = render.into_box(small, [96.4, 316.4, 888.6, 560.6], 1.15, .4, .62)
    assert e[318:874, 98:982].min() > 0 or small.min() == 0


def cv2_resize(img, size):
    import cv2
    return cv2.resize(img, size, interpolation=cv2.INTER_LINEAR)


def test_end_card_grows_out_of_the_last_shot_in_every_template():
    """No cut to an empty dark frame: on the end card's first frame the proof card is the whole screen, square
    cornered, framed like the close-up's last frame, all 'after' (the divider hasn't entered); it then lands on
    BOX with the card's own framing, the before wiping in from the left."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const tpl = process.argv.at(-1);
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: true, focus: [{ fx: .35, fy: .6, score: 9 }] }; });
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(() => {
        const start = META.cuts.at(-1), out = {};
        const top = t => { seek(t); const L = window.__plan.layers; return L[L.length - 1]; };
        out.last = top(start - 1 / 30);
        seek(start);
        out.first = window.__plan.layers.filter(l => l.src);
        out.cardFirst = getComputedStyle(document.querySelector('#end .proof')).opacity;
        seek(start + 2.5);
        out.settled = window.__plan.layers.filter(l => l.src);
        return out;
      })));
      await b.close();
    })();"""
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        r = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/{tpl}/index.html"], capture_output=True,
                                      text=True, check=True, cwd=ROOT).stdout)
        last, first, settled = r["last"], r["first"], r["settled"]
        assert last["src"] == "after" and "box" not in last, (tpl, last)
        card = [l for l in first if "box" in l]
        assert [l["src"] for l in card] == ["before", "after"], (tpl, card)
        bef, aft = card
        assert bef["box"] == [0, 0, 1080, 1920] and bef["radius"] == 0, (tpl, bef)
        assert aft["mask"][0] < 0, (tpl, aft)                       # all after: the divider hasn't entered
        # same picture as the frame before: zoom grows by at most one frame of the close-up push
        assert abs(aft["zoom"] - last["zoom"]) < .02, (tpl, aft["zoom"], last["zoom"])
        assert 0 < aft["t"] - last["t"] < .06 and bef["t"] == aft["t"], (tpl, aft["t"], last["t"])   # clip time runs on
        assert abs(aft["fx"] - last.get("fx", .5)) < .005 and abs(aft["fy"] - last.get("fy", .5)) < .005, (tpl, aft, last)
        assert float(r["cardFirst"]) < .05                          # no frame line round the whole screen
        sb, sa = [l for l in settled if "box" in l]
        assert [round(v) for v in sb["box"]] == [96, 316, 888, 560] and abs(sb["zoom"] - 1.22) < .03, (tpl, sb)
        assert abs(sa["mask"][0] - .5) < .01                         # divider settled mid-card (96 + 444 px)


def test_scrim_stays_on_across_the_end_card_join():
    """The text scrim must not lift off the last shot before the cut (that brightened the frame ~50 % in 0.3 s, right
    before the end-card backdrop darkened it again: a pump). It stays on through the join and leaves as the card lands."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: true, focus: [{ fx: .4, fy: .6, score: 9 }] }; });
      await p.goto('file://' + process.argv.at(-1));
      console.log(JSON.stringify(await p.evaluate(() => {
        const s = META.cuts.at(-1), o = t => { seek(t); return +getComputedStyle(document.getElementById('scrim')).opacity; };
        return [o(s - .25), o(s - 1 / 30), o(s), o(s + .2), o(s + .7)];
      })));
      await b.close();
    })();"""
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        o = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/{tpl}/index.html"], capture_output=True,
                                      text=True, check=True, cwd=ROOT).stdout)
        assert o[0] == o[1] == o[2] == 1, (tpl, o)
        assert 0 < o[3] < 1 and o[4] == 0, (tpl, o)


def test_unaligned_end_card_is_side_by_side():
    """Real before/after pairs are rarely shot from the same spot (4 of 4 openly licensed contractor pairs failed
    the alignment gate). The end card still compares: the after fills the card, then the before wipes in on the
    left in its own tile and framing, behind the same divider; chips for both."""
    import focus
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: false, proof: { fx: .4, fy: .5 },
                                                      proofBefore: { fx: .6, fy: .45 } }; });
      await p.goto('file://' + process.argv.at(-1));
      console.log(JSON.stringify(await p.evaluate(() => {
        EndCard.seek(13.4 + 2.5, 13.4);
        return { L: [.3, 2.5].map(e => EndCard.layers(13.4 + e, 13.4)),
                 chips: [...document.querySelectorAll('#end .ec-chip')].map(c => [c.textContent, +c.style.opacity]),
                 div: !!document.querySelector('#end .pdiv') };
      })));
      await b.close();
    })();"""
    out = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/driveway/index.html"], capture_output=True,
                                    text=True, check=True, cwd=ROOT).stdout)
    early, late = out["L"]
    assert not [l for l in early if l.get("src") == "before"]                 # card lands on the after first
    bef = [l for l in late if l.get("src") == "before"]
    aft = [l for l in late if l.get("src") == "after" and "box" in l]
    assert len(bef) == 1 and len(aft) == 1
    bx, by, bw, bh = bef[0]["box"]
    ax, ay, aw, ah = aft[0]["box"]
    assert abs(bx - ax) < 1 and bw < .6 * aw and abs(bh - ah) < 1           # its own tile on the left
    assert abs(bef[0]["mask"][1] - (ax + .5 * aw) / 1080) < .01              # up to the divider in the middle
    assert (bef[0]["fx"], bef[0]["fy"]) == (.6, .45)                          # framed on its own subject
    assert out["div"] and all(o > .9 for _, o in out["chips"])


def test_unaligned_card_framing_avoids_lawn():
    import focus, cv2
    rng = np.random.default_rng(8)
    img = np.repeat((cv2.resize(rng.random((40, 24)).astype(np.float32), (1080, 1920)) * 40 + 140)
                    .astype(np.uint8)[..., None], 3, 2)
    img[:, :540] = (60, 150, 50)                                              # lawn on the left half
    f = focus.card_framing(img, focus.PROOF_ZOOM, view_w=.5)
    assert f["fx"] > .5


def test_side_by_side_tiles_show_both_visits_at_the_same_scale():
    """The after used to stay at card scale in the right half (half the frame, ~1.0 px/px) beside a before tile
    showing its whole frame width (~.5 px/px): a 2x mismatch, so the job looked twice as big in the after (fence:
    a blank panel beside post + lattice). With proofAfter the after slides into its own tile: same box size, same
    magnification, its own framing, and it stays right of the divider."""
    import render
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: false, proof: { fx: .4, fy: .5 },
          proofBefore: { fx: .6, fy: .45, zoom: 1.12 }, proofAfter: { fx: .3, fy: .55, zoom: 1.12 } }; });
      await p.goto('file://' + process.argv.at(-1));
      console.log(JSON.stringify(await p.evaluate(() =>
        [.3, .9, 2.5].map(e => EndCard.layers(13.4 + e, 13.4)))));
      await b.close();
    })();"""
    early, mid, late = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/house-wash/index.html"],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    tiles = lambda L: ([l for l in L if l.get("src") == "before" and "box" in l],
                       [l for l in L if l.get("src") == "after" and "box" in l])
    bef, aft = tiles(late)
    assert len(bef) == 1 and len(aft) == 1
    mb, ma = render.box_mag(bef[0]["box"], bef[0]["zoom"]), render.box_mag(aft[0]["box"], aft[0]["zoom"])
    assert abs(mb / ma - 1) < .03, (mb, ma)                                   # same scale (was ~2x)
    assert abs(aft[0]["box"][2] - bef[0]["box"][2]) < 2                       # mirrored tiles
    div = bef[0]["mask"][1]
    assert abs(aft[0]["mask"][0] - div) < 1e-6                                # the after starts at the divider
    assert (aft[0]["fx"], aft[0]["fy"]) == (.3, .55)                          # its own tile framing
    # run 26: no separate landing on the after alone — the after is already making room as the card lands
    _, a0 = tiles(early)
    assert len(a0) == 1 and a0[0]["box"][2] < 888
    _, am = tiles(mid)
    assert abs(render.box_mag(am[0]["box"], am[0]["zoom"]) / ma - 1) < .05     # settled in its tile by .9 s


def test_tile_zooms_magnify_the_visit_shot_from_further_back():
    import focus
    assert focus.tile_zooms(None) == (focus.TILE_ZOOM, focus.TILE_ZOOM)
    zb, za = focus.tile_zooms(.9)                     # after a step closer: magnify the before
    assert abs(zb - focus.TILE_ZOOM / .9) < 1e-6 and za == focus.TILE_ZOOM
    zb, za = focus.tile_zooms(1.11)                   # after further back: magnify the after
    assert zb == focus.TILE_ZOOM and abs(za - focus.TILE_ZOOM * 1.11) < 1e-6
    assert focus.tile_zooms(.5)[0] == focus.TILE_ZMAX  # capped


def test_matched_scale_reads_an_after_shot_a_step_closer():
    import cv2, focus
    rng = np.random.default_rng(5)
    base = cv2.GaussianBlur((rng.random((1100, 600)) * 255).astype(np.uint8), (0, 0), 6)
    base = cv2.normalize(base, None, 0, 255, cv2.NORM_MINMAX)
    tex = cv2.cvtColor(cv2.resize(base, (1200, 2200)), cv2.COLOR_GRAY2RGB)
    before = cv2.resize(tex[140:2060, 60:1140], (1080, 1920))
    after = cv2.resize(tex[230:1970, 109:1091], (1080, 1920))   # the middle ~91 %: a step closer
    off = focus.matched(before, after)
    assert off is not None and abs(off[0] - .9) < .03, off


def test_side_by_side_after_shrinks_straight_into_its_tile():
    """The full card can show ~.29 of the frame's height, the after's tile ~.58: landing the after alone on the card
    and then widening it into the tile zoomed in and back out (real fence: lattice gone from the top for ~.8 s, then
    back; high-rise: a shadow band). Now one move: from the first frame of the card to the settled tile, the after
    never shows less of the frame's height than its tile does, its scale only falls, and the before is in by the
    time the card has landed."""
    import render
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: false, proof: { fx: .4, fy: .5 },
          proofBefore: { fx: .6, fy: .45, zoom: 1.12 }, proofAfter: { fx: .3, fy: .55, zoom: 1.12 } }; });
      await p.goto('file://' + process.argv.at(-1));
      console.log(JSON.stringify(await p.evaluate(() =>
        Array.from({ length: 40 }, (_, i) => EndCard.layers(13.4 + i / 30, 13.4,
                                                              { t: 3, zoom: 1.05, fx: .5, fy: .5 })))));
      await b.close();
    })();"""
    frames = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/house-wash/index.html"],
                                       capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    cov, mag = [], []
    for L in frames:
        a = [l for l in L if l.get("src") == "after" and "box" in l][-1]
        m = render.box_mag(a["box"], a["zoom"])
        cov.append(a["box"][3] / (m * render.H)); mag.append(m)
    assert min(cov) >= cov[-1] - .01, [round(c, 3) for c in cov]
    assert all(b <= a + 1e-3 for a, b in zip(mag, mag[1:])), [round(m, 3) for m in mag]
    late = frames[int(.7 * 30)]
    assert [l for l in late if l.get("src") == "before"]                       # before in as the card lands
    assert abs(cov[0] - 1 / 1.05) < .02                                        # starts as the last shot's frame
