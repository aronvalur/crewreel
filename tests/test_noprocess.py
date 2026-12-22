"""Run 37: a past job with only a before and an after (no process shots) still makes a reel: every template goes
hook -> reveal, the method VO line is dropped from the mix, and nothing asks for an action clip."""
import json, os, subprocess, sys
import numpy as np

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
    const srcs = new Set(); let after = null;
    for (let t = 0; t < META.duration; t += 1 / 15) {
      seek(t);
      window.__plan.layers.forEach(l => { if (l.src) { srcs.add(l.src); if (after === null && /^after/.test(l.src) && !l.box) after = t;
        if (after === null && l.src === 'after@wide') after = t; } });
    }
    return { dur: META.duration, sources: META.sources, vo: META.vo, srcs: [...srcs], after, hook: T.hook };
  })));
  await b.close();
})();"""


def meta(tpl, params):
    return json.loads(subprocess.run(["node", "-e", JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])],
                                     capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_every_template_goes_hook_to_reveal_without_process_shots():
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        for aligned in (False, True):
            full = meta(tpl, {"aligned": aligned})
            r = meta(tpl, {"aligned": aligned, "noProcess": True})
            assert not any(s.startswith("action") for s in r["sources"] + r["srcs"]), (tpl, r["sources"], r["srcs"])
            assert full["dur"] - r["dur"] > 2.0 and r["dur"] > 8, (tpl, full["dur"], r["dur"])
            assert len(r["vo"]) == len(full["vo"])                      # the stock take still splits line by line
            dropped = [l for l in r["vo"] if l.get("drop")]
            assert dropped and all(not l.get("caption") for l in dropped), (tpl, r["vo"])
            kept = [l for l in r["vo"] if not l.get("drop")]
            assert all(0 <= l["at"] < r["dur"] for l in kept), (tpl, kept)
            assert all(b["at"] - a["at"] > .8 for a, b in zip(kept, kept[1:])), (tpl, kept)
            if not aligned:                                             # the after comes soon after the hook
                assert r["after"] is not None and r["after"] - r["hook"] < 1.0, (tpl, aligned, r["after"], r["hook"])


def test_dropped_vo_line_is_not_mixed_and_does_not_lift_the_bed(tmp_path):
    SR = audio.SR
    clip = np.full(int(.8 * SR), .3)
    base = {"duration": 4.0, "cuts": [], "impacts": []}
    _, _, vo = audio.mix_stems({**base, "vo": [{"at": .5, "text": "a", "drop": True}, {"at": 2.5, "text": "b"}]},
                               str(tmp_path), [clip, clip])
    assert np.abs(vo[int(.5 * SR):int(1.3 * SR)]).max() == 0 and np.abs(vo[int(2.6 * SR):int(3.2 * SR)]).max() > 0
    m1, _, _ = audio.mix_stems({**base, "vo": [{"at": .5, "text": "a", "drop": True}, {"at": 2.5, "text": "b"}]},
                               str(tmp_path), [clip, clip])
    m2, _, _ = audio.mix_stems({**base, "vo": [{"at": 2.5, "text": "b"}]}, str(tmp_path), [clip])
    assert np.allclose(m1, m2)                                         # same bed as if the line never existed


def test_render_flags_a_job_with_no_process_shots(tmp_path):
    """render.py sets noProcess when no action clip was uploaded (end to end on generated placeholder photos)."""
    import cv2
    d = tmp_path / "in"
    d.mkdir()
    for n, c in (("before", 90), ("after", 170)):
        img = np.random.default_rng(c).integers(c - 30, c + 30, (1920, 1080, 3), dtype=np.uint8)
        cv2.imwrite(str(d / f"{n}.jpg"), img)
    out = tmp_path / "r.mp4"
    r = subprocess.run([sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "driveway"),
                        str(d), str(out)], capture_output=True, text=True, cwd=ROOT, timeout=600)
    assert r.returncode == 0, r.stderr[-1500:]
    assert "process: none uploaded" in r.stdout and out.exists()
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                               capture_output=True, text=True).stdout)
    assert 8 < dur < 11.05
    # the pay-off keeps its light: run 51 found the driveway's after at 61 % under a caption's scrim, darker than the
    # dirty before, after five runs of contact sheets. Measured on every render now (render.Payoff -> <reel>.meta.json).
    pay = json.loads((tmp_path / "r.meta.json").read_text())["payoff"]
    assert pay["after"]["secs"] >= 2, pay
    assert pay["after"]["keep"] >= .9 and pay["after"]["low"] >= .8 and pay["after"]["covered"] <= .2, pay
    assert pay["after"]["luma"] > pay["before"]["luma"], pay          # the clean after (170) never shows darker than the before (90)
