"""An unaligned reveal has one moment (from the parallel 00:39 run 40, ported): the cut, the music's drop
(META.impacts[0]), the whoosh and the result line hang off it in every template, and every spoken line fits: after the
one before it, inside the reel. Photo-only house wash never said its CTA: it was timed by a hard-coded 17 s."""
import json, os, subprocess, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import audio  # noqa: E402

JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  console.log(JSON.stringify(await p.evaluate(() => {
    const isAfter = () => window.__plan.layers.some(l => /^after/.test(l.src || '') && !(l.box && l.box[2] < 400));
    let cut = null;                                    // the hook's AFTER peek card (340 px) is not the reveal
    for (let f = 0; f < META.duration * 30 && cut === null; f++) { seek(f / 30); if (isAfter()) cut = f / 30; }
    return { cut, drop: META.impacts[0], sfx: META.sfx, vo: META.vo, dur: META.duration, start: T.action,
             end: T.reveal || T.sweep, card: T.close || T.details };
  })));
  await b.close();
})();"""

STACK = {"aligned": False, "closeScale": .35, "stacked": True}
PHOTOS = {**STACK, "stackHook": True, "noProcess": True}
CASES = {"plain": {"aligned": False}, "held": {"aligned": False, "closeScale": .35}, "stacked": STACK,
         "photo-only": PHOTOS, "in-place": {**PHOTOS, "registered": {"aspect": 1.5}}}


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
@pytest.mark.parametrize("case", list(CASES))
def test_cut_drop_and_result_line_share_one_moment(tpl, case):
    r = json.loads(subprocess.run(["node", "-e", JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", CASES[case]])],
                                  capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    hit = r["drop"] if case == "in-place" else r["cut"]                              # in place: no cut, the wipe's end
    if case != "in-place":
        assert abs(r["cut"] - r["drop"]) < .1, (r["cut"], r["drop"])                  # the music lands on the picture
        assert any(s["kind"] == "whoosh" and abs(s["at"] + .32 - r["drop"]) < .01 for s in r["sfx"])
        assert .5 < r["cut"] - r["start"] < 1.3, (r["start"], r["cut"])                # the before isn't left hanging
    assert r["end"] - hit > 1.4, (hit, r["end"])                                     # time to look at the after
    timing, _ = audio.take_timing(os.path.join(ROOT, "assets", "vo", tpl + "_blain.mp3"), r["vo"])
    spoken = [(t["at"], t["at"] + t["dur"]) for t, l in zip(timing, r["vo"]) if not l.get("drop")]
    assert all(b[0] >= a[1] + .1 for a, b in zip(spoken, spoken[1:])), spoken          # no line over another
    assert spoken[-1][1] < r["dur"] - .3, (spoken, r["dur"])                          # the CTA is said before the end
    assert spoken[-1][0] >= r["card"], (spoken, r["card"])                            # ... on the end card
    assert hit + .1 <= spoken[-2][0] <= hit + 1.0, (spoken, hit)                      # the result, once it shows
