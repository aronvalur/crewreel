"""Template layout behaviour: text must stay off the action and get out of the way."""
import json, os, subprocess
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BINS = 24


def run(tpl, params, t_list):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(ts => {
        const el = document.getElementById('plate');
        const out = ts.map(t => { seek(t); const r = el.getBoundingClientRect();
          return { t, op: +getComputedStyle(el).opacity, disp: getComputedStyle(el).display, top: r.top, bottom: r.bottom }; });
        return { zone: window.PLATE_ZONE, frames: out };
      }, ts);
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params, t_list])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


def profile(center, width=.12):
    import numpy as np
    y = (np.arange(BINS) + .5) / BINS
    p = np.exp(-.5 * ((y - center) / width) ** 2)
    return list(p / p.sum())


def act(names, prof):
    return {"activity": {n: {"profile": prof} for n in names}}


@pytest.mark.parametrize("tpl,names", [("driveway", ["action1"]), ("house-wash", ["action1", "action2", "action3"]), ("roof", ["action1", "action2"]), ("windows", ["action1", "action2"]), ("deck", ["action1", "action2"])])
def test_plate_moves_low_when_action_is_up_top(tpl, names):
    r = run(tpl, act(names, profile(.25, .07)), [4.0])
    assert r["zone"] == 1
    assert r["frames"][0]["top"] > 1920 * .55       # plate now sits in the lower part of the frame


@pytest.mark.parametrize("tpl,names", [("driveway", ["action1"]), ("house-wash", ["action1", "action2", "action3"]), ("roof", ["action1", "action2"]), ("windows", ["action1", "action2"]), ("deck", ["action1", "action2"])])
def test_plate_stays_high_when_action_is_low_or_unknown(tpl, names):
    r = run(tpl, act(names, profile(.66)), [4.0])
    assert r["zone"] == 0 and r["frames"][0]["bottom"] < 1920 * .45
    assert run(tpl, {}, [4.0])["zone"] == 0


def test_plate_leaves_after_reading_time():
    r = run("driveway", {}, [4.5, 7.8])
    a, b = r["frames"]
    assert a["op"] > .95                     # readable early in the action segment
    assert b["op"] < .05                     # gone before the reveal so the action breathes


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_bundled_fonts_load(tpl):
    """Type must come from the repo, not whatever the render machine has installed."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage();
      await p.goto('file://' + process.argv.at(-1));
      await p.evaluate(() => document.fonts.ready);
      const r = await p.evaluate(async () => {
        await Promise.all(['500', '600', '700', '800'].map(w => document.fonts.load(w + ' 40px "Crewreel Display"')));
        return [...document.fonts].filter(f => f.family.includes('Crewreel') && f.status === 'loaded').length;
      });
      console.log(r); await b.close();
    })();"""
    out = subprocess.run(["node", "-e", js, f"{ROOT}/templates/{tpl}/index.html"], capture_output=True, text=True,
                         check=True, cwd=ROOT).stdout
    assert int(out) == 4


def rail(tpl, params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(ts => ts.map(t => { seek(t);
        const s = document.getElementById('steps'), pl = document.getElementById('plate');
        const rs = s.getBoundingClientRect(), rp = pl.getBoundingClientRect();
        const rows = [...s.querySelectorAll('.st-row')].filter(r => getComputedStyle(r).display !== 'none' && +r.style.opacity > .5)
          .map(r => r.textContent.trim());
        const fill = [...s.querySelectorAll('.st-bar b')].map(b => new DOMMatrix(getComputedStyle(b).transform).a);
        return { t, disp: getComputedStyle(s).display, op: +s.style.opacity, top: rs.top, bottom: rs.bottom,
                 ptop: rp.top, pbottom: rp.bottom, rows, fill };
      }), ts);
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params, ts])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


STEPPED = [("house-wash", ["action1", "action2", "action3"], 3), ("roof", ["action1", "action2"], 2),
           ("windows", ["action1", "action2"], 2), ("deck", ["action1", "action2"], 2)]


@pytest.mark.parametrize("tpl,names,n", STEPPED)
@pytest.mark.parametrize("where", [None, .25, .66])
@pytest.mark.parametrize("frame", ["reel", "feed"])
def test_process_rail_tracks_clips_and_sits_with_the_plate(tpl, names, n, where, frame):
    params = {"frame": frame, **(act(names, profile(where, .07)) if where else {})}
    r = rail(tpl, params, [1.0, 4.0, 6.0, 9.5])
    hook, a, b, after = r
    assert hook["disp"] == "none" and after["disp"] == "none"          # only during the process clips
    assert a["op"] > .95 and len(a["rows"]) == 1 and a["rows"][0].startswith("01")
    assert b["rows"][0].startswith("02") and b["fill"][0] == 1 and 0 < b["fill"][1] < 1
    assert all(f == 0 for f in a["fill"][1:])
    # one column with the plate: right above it, never overlapping, inside the text-safe band
    assert a["bottom"] <= a["ptop"] and a["ptop"] - a["bottom"] < 60
    y0, y1 = (330, 1920 - 600) if frame == "reel" else (285 + 60, 1635 - 60)
    assert a["top"] >= y0 - 1 and a["pbottom"] <= y1 + 1


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_result_line_is_spoken_after_the_reveal_lands(tpl, tmp_path):
    """'Same day. No damage.' over a still-dirty wall undercuts the reveal: the result VO line starts just
    after the reveal impact (the music drop), never before it."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import render
    p = tmp_path / "p.json"
    p.write_text("{}")
    m = render.template_meta(os.path.join(ROOT, "templates", tpl, "index.html"), str(p))
    hit, at = m["impacts"][0], m["vo"][2]["at"]
    assert hit + .1 <= at <= hit + 1.0, (tpl, hit, at)
