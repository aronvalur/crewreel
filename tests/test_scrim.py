"""Scrim, round 2 (run 54): the ellipse follows the words across the frame, and is lighter on ground that is dark."""
import json, os, subprocess
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BINS = 24
TPLS = ["driveway", "house-wash", "roof", "windows", "deck"]

JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params, shift] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  const r = await p.evaluate(shift => {
    const h = document.getElementById('hook');
    if (shift) { h.style.textAlign = 'right'; M.scrimReset(); }
    seek(1.5);
    const el = document.getElementById('scrim'), g = k => el.style.getPropertyValue(k);
    const rg = document.createRange(); rg.selectNodeContents(h);
    const rs = [...rg.getClientRects()].filter(r => r.width > 1);
    return { tx: parseFloat(g('--tx')), trx: parseFloat(g('--trx')), slt: g('--slt'), slb: g('--slb'),
             l: Math.min(...rs.map(r => r.left)), r: Math.max(...rs.map(r => r.right)),
             across: [M.scrimAcross(80, 700), M.scrimAcross(80, 1000), M.scrimAcross(500, 1000)],
             bg: getComputedStyle(el).backgroundImage };
  }, shift);
  console.log(JSON.stringify(r)); await b.close();
})();"""


def probe(tpl, params=None, shift=False):
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params or {}, shift])
    return json.loads(subprocess.run(["node", "-e", JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)


def test_across_geometry():
    """Left-aligned hook (x 80..700): about the run-53 ellipse (centre 380, radius 1000). Wide or right-set words: the
    centre follows, the radius grows only as much as keeps both ends + 40 px within half of it."""
    r = probe("driveway")
    left, wide, right = r["across"]
    assert abs(left["cx"] - 390) <= 1 and left["rx"] == 1000
    assert wide["cx"] == 540 and wide["rx"] == 1000           # 460 + 40 = 500 = half of 1000
    assert right["cx"] == 750 and right["rx"] == 1000
    assert all(abs(a["cx"] - b) <= (a["rx"] * .5) - 40 + 1 for a, b in ((left, 80), (left, 700), (right, 500), (right, 1000)))


@pytest.mark.parametrize("tpl", TPLS)
def test_the_ellipse_is_centred_on_the_hook(tpl):
    r = probe(tpl)
    assert r["tx"] == pytest.approx((r["l"] + r["r"]) / 2, abs=40)   # the top zone holds the hook (+ any tag beside it)
    assert "var(" not in r["bg"]


@pytest.mark.parametrize("tpl", ["driveway", "house-wash"])
def test_right_set_words_move_the_ellipse(tpl):
    a, b = probe(tpl), probe(tpl, shift=True)
    assert b["r"] > 950 and b["tx"] > a["tx"] + 100   # it went with the words (driveway: a left tag shares the zone)


@pytest.mark.parametrize("tpl", TPLS)
def test_lighter_only_where_every_clip_is_dark(tpl):
    dark = {"before": [.2] * BINS, "after": [.22] * BINS}
    r = probe(tpl, {"light": dark})
    assert float(r["slt"]) == pytest.approx(.6) and float(r["slb"]) == pytest.approx(.6)
    mid = probe(tpl, {"light": {"before": [.375] * BINS}})
    assert float(mid["slt"]) == pytest.approx(.8)
    # one pale clip in the zone keeps the base depth (it's the frame the text must read on)
    r = probe(tpl, {"light": {"before": [.2] * BINS, "after": [.55] * BINS}})
    assert float(r["slt"]) == 1 and float(r["slb"]) == 1
    assert probe(tpl)["slt"] in ("", "1.000")                  # no profiles: the base depth
