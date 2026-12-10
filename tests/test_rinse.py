"""Roof rinse: a water front with runs ahead of it and a wet film behind it, tilted with the shingle courses."""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render as R  # noqa: E402


class Flat:
    def frame(self, t):
        return np.full((R.H, R.W, 3), 100, np.uint8)


def test_water_front_is_fixed_bounded_and_has_runs():
    a, b = R.water_front(0), R.water_front(0)
    assert a is b and a.shape == (R.W,)
    assert np.abs(a).max() <= 1 + 1e-6 and abs(float(np.median(a))) < .05      # the sheet sits on the line, runs lead it
    assert not np.allclose(a, R.water_front(1))
    # runs: narrow peaks well ahead of the sheet's typical line
    assert (a > np.percentile(a, 50) + .5).mean() < .25 and a.max() > .8


def test_ragged_mask_follows_the_sheet_and_slope():
    """The surface is clean (fully covered) where the sheet has passed; a run ahead of it only darkens the dirt."""
    amp, s = 100, .05
    img, al = R.render_layer({"src": "x", "vmask": [-1, .5], "vfeather": 2, "slope": s, "ragged": {"amp": amp, "seed": 0}},
                             {"x": Flat()})
    f, sh = R.water_front(0), R.water_sheet(0)
    for x in (10, R.W // 3, R.W // 2, R.W - 10):
        sheet = .5 * R.H + s * (x - R.W / 2) + amp * sh[x]
        front = .5 * R.H + s * (x - R.W / 2) + amp * f[x]
        assert al[int(sheet - 5), x, 0] > .99 and al[int(max(front, sheet) + 5), x, 0] < .03   # run sides spread a few px
    x = int(np.argmax(f - sh))                         # inside the longest run: a faint dark streak, not a reveal
    y = int(.5 * R.H + s * (x - R.W / 2) + amp * (sh[x] + f[x]) / 2)
    assert abs(al[y, x, 0] - float(R.run_strength(.5))) < .02 and img[y, x, 0] < 1


def test_wet_film_only_just_behind_the_front():
    img, al = R.render_layer({"src": "x", "vmask": [-1, .5], "vfeather": 2, "ragged": {"amp": 0}, "wet": 120},
                             {"x": Flat()})
    x, front = R.W // 2, R.H // 2
    near, far = img[front - 40, x, 0], img[front - 600, x, 0]
    assert near < 96 and abs(far - 100) < 1           # wet reads darker right behind the front, untouched further back
    lip = img[front - 3:front + 1, x, 0].max()
    assert 100 < lip < 115                            # a hairline of light on the water's edge, not a white band


def test_runs_ahead_of_the_sheet_are_not_lit():
    """Thin runs whitened or revealed clean end to end read as icicles (and as white spikes on glass): a run only
    wets the dirt it runs over (darker), and the wet film trails the sheet, not the runs."""
    amp = 110
    img, al = R.render_layer({"src": "x", "vmask": [-1, .5], "vfeather": 2, "ragged": {"amp": amp, "seed": 1},
                              "wet": 150}, {"x": Flat()})
    f, sh = R.water_front(1), R.water_sheet(1)
    lead = f - sh
    x = int(np.argmax(lead))
    assert lead[x] * amp > 40                         # a real run, well ahead of the sheet
    tip = int(.5 * R.H + amp * f[x]) - 8              # inside the run, near its tip
    under = np.full(3, 100.)
    out = under * (1 - al[tip, x]) + img[tip, x] * al[tip, x]
    assert 85 < out[0] < 98                           # the dirt there, a little darker (wet), never brighter
    root = int(.5 * R.H + amp * sh[x]) + 12           # where the run leaves the sheet: wetter than at its tip
    out_root = under * (1 - al[root, x]) + img[root, x] * al[root, x]
    assert out_root[0] < out[0] - 4


def roof_plan(params, ts, tpl="roof"):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(ts => ts.map(t => { seek(t); return window.__plan.layers; }), ts)));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params, ts])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_roof_rinse_front_is_ragged_wet_and_follows_the_courses():
    frames = roof_plan({"aligned": True, "focus": [{"fx": .5, "fy": .5, "score": 9}],
                        "boards": {"axis": "h", "slope": -.04, "cuts": [0, .2, .4, .6, .8, 1]}},
                       [8.0 + .2 * i for i in range(10)] + [13.4, 13.8])
    fronts = []
    for layers in frames:
        for L in layers:
            if L["src"] == "after" and "vmask" in L:
                assert L["ragged"]["amp"] > 0 and L["wet"] > 0 and L["slope"] == -.04 and L["vfeather"] <= 100
                fronts.append(L["vmask"][1])
    assert len(fronts) >= 8
    # starts with the whole front (runs too) above the frame, ends with it below
    assert min(fronts) * 1920 + 110 < 0 and max(fronts) > .5
    # no measured courses (or boards running the other way): a level front
    for layers in roof_plan({"aligned": True, "boards": {"axis": "v", "slope": .1, "cuts": [0, .3, .6, 1]}}, [9.0]):
        assert all(L["slope"] == 0 for L in layers if "vmask" in L)


def test_house_wash_rinse_runs_down_the_wall_with_the_siding():
    """House wash used to reveal with a left-to-right light bar: no crew rinses a wall sideways under a glow."""
    params = {"aligned": True, "focus": [{"fx": .5, "fy": .5, "score": 9}],
              "boards": {"axis": "h", "slope": .03, "cuts": [0, .2, .4, .6, .8, 1]}}
    ts = [9.0 + .2 * i for i in range(14)]
    fronts = []
    for layers in roof_plan(params, ts, "house-wash"):
        # no sideways wipe left anywhere (the only side mask is the hook's lane, held clean: no front, no motion)
        assert all("mask" not in L or ("vmask" not in L and L["feather"] == 36) for L in layers)
        for L in layers:
            if L["src"] == "after" and "vmask" in L:
                assert L["ragged"]["amp"] > 0 and L["wet"] > 0 and L["slope"] == .03
                fronts.append(L["vmask"][1])
    assert len(fronts) >= 6 and fronts == sorted(fronts)       # only ever runs downhill
    assert min(fronts) * 1920 + 110 < 0 and max(fronts) > .5
    # once the rinse has passed, the after stands alone (no mask left at the end of the shot)
    last = roof_plan(params, [13.9], "house-wash")[0]
    assert [L["src"] for L in last] == ["before", "after"] and "vmask" not in last[1]
    # the close-up rinses too
    close = roof_plan(params, [14.6], "house-wash")[0]
    assert "vmask" in close[-1] and close[-1]["ragged"]["amp"] > 0
    meta = roof_plan_meta(params)
    assert [s["kind"] for s in meta["sfx"]] == ["rinse", "rinse", "rinse"]      # hook lane, main rinse, close-up


def test_hook_teaser_rinses_one_lane_down_through_the_focus():
    """House wash + roof hooks: one lane rinses clean top-down while the hook reads, then holds to the cut."""
    for tpl, hook in (("house-wash", 2.5), ("roof", 2.8)):
        params = {"aligned": True, "focus": [{"fx": .9, "fy": .4, "score": 9}],
                  "boards": {"axis": "h", "slope": .03, "cuts": [0, .2, .4, .6, .8, 1]}}
        ts = [.5, 1.1, 1.3, 1.5, 1.7, 2.0, hook - .05]
        frames = roof_plan(params, ts, tpl)
        assert [L["src"] for L in frames[0]] == ["before"]                  # the hook lands on the plain before
        fronts = []
        for layers in frames[1:]:
            b, a = layers
            assert a["src"] == "after" and all(a.get(k) == b.get(k) for k in ("t", "zoom", "fy", "fx"))
            z = a["zoom"]
            o = min(max(.5 - .5 / z, 0), 1 - 1 / z)
            cx = (a["mask"][0] + a["mask"][1]) / 2
            assert abs(cx - (.7 - o) * z) < 1e-6                             # at the focus, kept off the edge
            assert abs((a["mask"][1] - a["mask"][0]) - .2 * z) < 1e-6 and a["feather"] >= 20   # a lane, soft sides
            if "vmask" in a:
                assert a["ragged"]["amp"] > 0 and a["wet"] > 0 and a["slope"] == .03     # same water front as the rinse
                fronts.append(a["vmask"][1])
            else:
                fronts.append(9)                                             # landed: the clean strip holds
        assert fronts == sorted(fronts) and fronts[0] < .3 and fronts[-1] == 9
        meta = roof_plan_meta(params, tpl)
        assert meta["sfx"][0]["kind"] == "rinse" and .9 < meta["sfx"][0]["at"] < 1.1
        un = {"aligned": False}
        assert [L["src"] for L in roof_plan(un, [1.6], tpl)[0] if "box" not in L] == ["before"]   # (the after only peeks, boxed)
        assert all(s["at"] > hook for s in roof_plan_meta(un, tpl)["sfx"] if s["kind"] != "peek")


def roof_plan_meta(params, tpl="house-wash"):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage();
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(() => window.META)));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_water_runs_are_thin_with_round_tips_and_the_sheet_is_smooth():
    a = R.water_front(0)
    sheet = a[a < np.percentile(a, 80)]
    # the sheet barely changes pixel to pixel (no jagged skyline); only run sides are steep
    d = np.abs(np.diff(a))
    assert np.percentile(d, 90) < .004
    # each run is a narrow finger: count columns well ahead of the sheet
    ahead = a > np.percentile(a, 50) + .4
    assert 4 * 6 <= ahead.sum() <= 7 * 32
    assert sheet.max() - sheet.min() < .7


def test_mask_feathers_can_differ_per_edge():
    _, al = R.render_layer({"src": "x", "mask": [.25, .75], "feathers": [80, 4], "vmask": [.3, .7], "vfeathers": [2, 60]},
                           {"x": Flat()})
    y, x0, x1 = R.H // 2, int(.25 * R.W), int(.75 * R.W)
    assert .3 < al[y, x0 + 15, 0] < .8 and al[y, x0 + 45, 0] > .99          # left: a wide cross-fade
    assert al[y, x1 - 3, 0] > .99 and al[y, x1 + 3, 0] < .01                # right: crisp
    yb = int(.7 * R.H)
    assert al[int(.3 * R.H) + 2, R.W // 2, 0] > .99 and .2 < al[yb - 10, R.W // 2, 0] < .8


def test_main_rinse_keeps_the_hook_lane_clean():
    """Continuity: the lane the hook rinsed is still clean when the reveal returns to the same wall/roof; the
    sheet comes down over the rest. Once the sheet has passed, the after stands alone."""
    for tpl, (t0, t1, done) in (("house-wash", (9.05, 10.4, 13.9)), ("roof", (8.05, 9.4, 13.3))):
        params = {"aligned": True, "focus": [{"fx": .6, "fy": .4, "score": 9}]}
        for layers in roof_plan(params, [t0, t1], tpl):
            b = layers[0]
            lane = [L for L in layers if L["src"] == "after" and "mask" in L]
            assert len(lane) == 1 and "vmask" not in lane[0], (tpl, layers)
            z = b["zoom"]
            assert abs((lane[0]["mask"][0] + lane[0]["mask"][1]) / 2 - (.5 + (.6 - .5) * z)) < 1e-6
            assert abs(lane[0]["mask"][1] - lane[0]["mask"][0] - .2 * z) < 1e-6
        assert all("mask" not in L for L in roof_plan(params, [done], tpl)[0])
        assert all("mask" not in L for L in roof_plan({"aligned": False}, [t1], tpl)[0])


def test_water_shows_only_on_the_surface_being_cleaned():
    """Past the gutter (lawn, sky: before == after) the front leaves no streaks and no wet film."""
    L = {"src": "x", "vmask": [-1, .5], "vfeather": 2, "ragged": {"amp": 110, "seed": 1}, "wet": 150}
    f, sh = R.water_front(1), R.water_sheet(1)
    x = int(np.argmax(f - sh))
    tip, behind = int(.5 * R.H + 110 * f[x]) - 8, int(.5 * R.H + 110 * sh[x]) - 40
    same = np.full((R.H, R.W, 3), 100, np.float32)
    img, al = R.render_layer(L, {"x": Flat()}, same)
    assert al[tip, x, 0] < .01 and abs(img[behind, x, 0] - 100) < .5
    dirty = np.full((R.H, R.W, 3), 70, np.float32)
    img, al = R.render_layer(L, {"x": Flat()}, dirty)
    assert al[tip, x, 0] > .03 and img[behind, x, 0] < 97          # near its tip a run is thin (run_strength)
