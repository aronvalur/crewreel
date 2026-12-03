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
      console.log(JSON.stringify(await p.evaluate(() => [0, .5, 1.2, 1.6, 2.2, 2.9].map(e => {
        const L = EndCard.layers(13.4 + e, 13.4); return L.filter(l => l.src === 'before')[0].zoom; }))));
      await b.close();
    })();"""
    zs = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/windows/index.html"], capture_output=True,
                                   text=True, check=True, cwd=ROOT).stdout)
    assert zs[0] == zs[1] == zs[2] == 1.15                    # still while the card lands and the divider moves
    assert zs[2] < zs[3] < zs[4] < zs[5] <= 1.22 + 1e-9       # then a slow push to the end (<= ~6 %)
    assert zs[5] - zs[4] < .05
