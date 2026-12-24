"""How text leaves (run 57): the hook and the result line used to fade linearly over 0.3 s into their cut, ~9 frames of
half-transparent, washed-out words over the picture. Now they stay crisp until the last (M.TEXT_OUT||{outDur:.16}).outDur (5 frames)
and are gone on the cut; the hook (and its byline) rises as it goes, the result line stays in its plate."""
import json, os, subprocess
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPLS = ["driveway", "house-wash", "roof", "windows", "deck"]

JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  const r = await p.evaluate(() => {
    const op = sel => Math.max(0, ...[...document.querySelectorAll(sel)].map(w => +w.style.opacity || 0));
    const hook = [], big = [], peek = [];
    for (let i = 0; i < Math.round(META.duration * 30); i++) {
      const t = i / 30;
      seek(t);
      const vis = id => { const e = document.getElementById(id); return !!e && getComputedStyle(e).display !== 'none'; };
      hook.push([t, vis('hook') ? op('#hook .w') : 0]);
      big.push([t, vis('big') ? op('#big .w') : 0]);
      peek.push([t, vis('peekRing') ? +document.getElementById('peekRing').style.opacity || 0 : 0]);
    }
    return { hook, big, peek, H: T.hook, out: (M.TEXT_OUT||{outDur:.16}).outDur };
  });
  console.log(JSON.stringify(r)); await b.close();
})();"""


def frames(tpl, params=None):
    return json.loads(subprocess.run(["node", "-e", JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", params or {}])],
                                     capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def ghosts(series):
    """Frames where the words are up but washed out (not arriving: after they first reached full opacity)."""
    full, n = False, 0
    for _, o in series:
        full = full or o > .99
        if full and .05 < o < .7:
            n += 1
    return n


@pytest.mark.parametrize("tpl", TPLS)
def test_the_hook_is_crisp_until_it_leaves_with_its_cut(tpl):
    r = frames(tpl)
    H, out = r["H"], r["out"]
    assert out <= .2
    assert all(o > .99 for t, o in r["hook"] if 1.0 <= t <= H - out - 1 / 30), tpl     # crisp while it reads
    assert all(o == 0 for t, o in r["hook"] if t >= H), tpl                          # gone on the cut
    assert ghosts(r["hook"]) <= 3, r["hook"]


@pytest.mark.parametrize("tpl", TPLS)
def test_the_peek_card_leaves_with_the_hook(tpl):
    """An unaligned reel's AFTER peek card faded over .35 s: ~10 frames of a see-through card over the before."""
    r = frames(tpl, {"aligned": False})
    assert any(o > .99 for _, o in r["peek"]), tpl
    assert ghosts(r["peek"]) <= 3 and all(o == 0 for t, o in r["peek"] if t >= r["H"]), r["peek"]


@pytest.mark.parametrize("tpl", ["house-wash", "roof", "windows", "deck"])   # driveway has no #big result line
def test_the_result_line_leaves_the_same_way(tpl):
    r = frames(tpl)
    assert any(o > .99 for _, o in r["big"]), tpl
    assert ghosts(r["big"]) <= 3, [f for f in r["big"] if .05 < f[1] < .7]


GHOST_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, ids] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  const r = await p.evaluate(ids => {
    const out = Object.fromEntries(ids.map(i => [i, []]));
    for (let i = 0; i < Math.round(META.duration * 30); i++) {
      seek(i / 30);
      for (const id of ids) {
        let o = 1, x = document.getElementById(id);
        if (!x) continue;
        while (x && x !== document.body) { const cs = getComputedStyle(x); if (cs.display === 'none') { o = 0; break; } o *= +cs.opacity; x = x.parentElement; }
        out[id].push([i / 30, o]);
      }
    }
    return out;
  }, ids);
  console.log(JSON.stringify(r)); await b.close();
})();"""


@pytest.mark.parametrize("tpl", TPLS)
def test_plates_and_labels_leave_crisply_too(tpl):
    """The method plate (.4 s inOutSine), close-up labels (.2 s) and the AFTER tag (.3 s) left with 4-6 washed-out
    frames each; they leave the same way as the hook now (M.leave). Aligned wipes still fade tags with the divider: an
    aligned tag isn't checked here (the default placeholders are aligned only on driveway, which has no tagA exit)."""
    ids = ["plate", "label"] + (["tagA"] if tpl != "driveway" else [])
    r = json.loads(subprocess.run(["node", "-e", GHOST_JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", ids])],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    for i in ids:
        # each separate appearance (a label per close-up) may spend 3 frames leaving
        shows = sum(1 for (_, a), (_, b) in zip(r[i], r[i][1:]) if a > .99 >= b)
        assert ghosts(r[i]) <= 3 * max(1, shows) + 2, (tpl, i, [f for f in r[i] if .05 < f[1] < .7])
