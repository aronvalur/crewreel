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


def deck_bands(params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      const r = await p.evaluate(ts => ts.map(t => { seek(t);
        const edges = [...document.querySelectorAll('#edges .edge')].filter(e => getComputedStyle(e).display !== 'none')
          .map(e => ({ top: parseFloat(e.style.top), h: parseFloat(e.style.height) }));
        return { t, layers: window.__plan.layers, edges }; }), ts);
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/deck/index.html", params, ts])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_deck_reveal_wipes_board_by_board_on_the_measured_seams():
    cuts = [0, .11, .2, .29, .38, .47, .56, .65, .74, .83, 1]
    params = {"aligned": True, "boards": {"slope": .05, "cuts": cuts}}
    seen = set()
    for fr in deck_bands(params, [8.0 + .1 * i for i in range(14)]):
        for L in fr["layers"]:
            if "vmask" not in L:
                continue
            assert L["seams"] and L["slope"] == .05 and L["vfeather"] <= 8
            z = L["zoom"]
            # the band's ends are cuts under the layer's push-in (centre zoom), give or take the gap overlap
            band = [(L["vmask"][0] + .002 - .5) / z + .5, (L["vmask"][1] - .002 - .5) / z + .5]
            i = min(range(len(cuts) - 1), key=lambda k: abs(cuts[k] - band[0]))
            assert abs(cuts[i] - band[0]) < 1e-6 and abs(cuts[i + 1] - band[1]) < 1e-6
            seen.add(i)
        for e in fr["edges"]:                         # the sheen covers one board, not a fixed eighth
            assert any(abs(e["h"] - (b - a) * 1920 * 1.02) < 1920 * .01 for a, b in zip(cuts, cuts[1:]))
    assert seen == set(range(len(cuts) - 1))          # every board gets its own wipe


def test_deck_hook_teaser_washes_one_real_board():
    cuts = [0, .11, .2, .29, .38, .47, .56, .65, .74, .83, 1]
    params = {"aligned": True, "boards": {"slope": .05, "cuts": cuts}, "focus": [{"fx": .5, "fy": .6, "score": 9}]}
    fr = deck_bands(params, [.5, 1.2, 1.4, 2.5])
    assert [L["src"] for L in fr[0]["layers"]] == ["before"]           # hook lands on the plain grey deck
    xs = []
    for f in fr[1:]:
        b, a = f["layers"]
        assert a["src"] == "after" and a["zoom"] == b["zoom"] and a["t"] == b["t"] and a["seams"] is True
        band = [(a["vmask"][0] + .002 - .5) / a["zoom"] + .5, (a["vmask"][1] - .002 - .5) / a["zoom"] + .5]
        assert abs(band[0] - .56) < 1e-6 and abs(band[1] - .65) < 1e-6     # the board under the focus, on its seams
        xs.append(a["mask"][1])
    assert xs[0] < xs[1] < xs[2] and xs[2] > 1                         # wipes along the board, then stays clean


def test_deck_hook_has_no_teaser_without_seams_or_alignment():
    for params in ({"aligned": True}, {"aligned": False, "boards": {"cuts": [0, .2, .4, .6, .8, 1]}}):
        fr = deck_bands(params, [1.3, 2.4])
        # (unaligned: the after only peeks in as a boxed card, never as a board wash over the before)
        assert all([L["src"] for L in f["layers"] if "box" not in L] == ["before"] for f in fr)


def test_deck_without_seams_keeps_even_soft_bands():
    for fr in deck_bands({"aligned": True}, [8.3, 8.6]):
        bands = [L for L in fr["layers"] if "vmask" in L]
        assert bands and all("seams" not in L and L["feather"] == 40 for L in bands)
        assert all(abs((L["vmask"][1] - L["vmask"][0]) / L["zoom"] - .125) < .01 for L in bands)


def test_deck_boards_running_away_wipe_down_each_board_left_first():
    cuts = [0, .18, .35, .52, .69, .86, 1]
    params = {"aligned": True, "boards": {"axis": "v", "slope": -.04, "cuts": cuts}}
    frames = deck_bands(params, [7.9 + .1 * i for i in range(16)])
    first = {}
    for fr in frames:
        for L in fr["layers"]:
            if "vmask" not in L:
                continue
            assert L["seams"] == "x" and L["mslope"] == -.04 and L["feather"] <= 8 and L["vmask"][0] == -1
            band = [(L["mask"][0] + .002 - .5) / L["zoom"] + .5, (L["mask"][1] - .002 - .5) / L["zoom"] + .5]
            i = min(range(len(cuts) - 1), key=lambda k: abs(cuts[k] - band[0]))
            assert abs(cuts[i + 1] - band[1]) < 1e-6
            first.setdefault(i, fr["t"])
    assert sorted(first) == list(range(len(cuts) - 1))
    held = [i for i in first if first[i] == 7.9]                          # the hook's board: clean from the cut
    assert len(held) == 2 and 0 in held                                  # (board 0 has just started too)
    order = [first[i] for i in sorted(first) if i != 2]
    assert order == sorted(order)                                        # left board starts first


def window_plan(params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      const r = await p.evaluate(ts => ts.map(t => { seek(t);
        const blades = [...document.querySelectorAll('#blades .blade')].filter(e => getComputedStyle(e).display !== 'none')
          .map(e => ({ left: parseFloat(e.style.left), top: parseFloat(e.style.top), h: parseFloat(e.style.height) }));
        const op = id => parseFloat(document.getElementById(id).style.opacity || 0);
        return { t, layers: window.__plan.layers, blades, tagA: op('tagA'), tagB: op('tagB') }; }), ts);
      console.log(JSON.stringify({ frames: r }));
      const meta = await p.evaluate(() => window.META); console.log(JSON.stringify(meta));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/windows/index.html", params, ts])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout.splitlines()
    return json.loads(out[0])["frames"], json.loads(out[1])


def test_windows_squeegee_cleans_pane_by_pane_and_stops_at_the_bars():
    grid = {"xs": [0, .45, 1], "ys": [0, .52, 1], "xslope": 0, "yslope": 0}
    frames, meta = window_plan({"aligned": True, "panes": grid}, [7.4 + .05 * i for i in range(36)])
    started, seen_blades = {}, 0
    for fr in frames:
        z = next(L["zoom"] for L in fr["layers"] if L["src"] == "before")
        to = lambda c: .5 + (c - .5) * z
        for L in fr["layers"]:
            if L["src"] != "after" or "mask" not in L:
                continue
            assert L["seams"] == "xy" and L["feather"] <= 8
            col = 0 if L["mask"][0] < 0 else 1
            row = 0 if L["vmask"][0] < 0 else 1
            # the pane's own edges sit in the middle of the bars; the wipe never runs past its pane
            if col == 1:
                assert abs(L["mask"][0] + .002 - to(.45)) < 1e-6
            else:
                assert L["mask"][1] <= to(.45) + .002 + 1e-6
            if row == 1:
                assert abs(L["vmask"][0] + .002 - to(.52)) < 1e-6
            else:
                assert abs(L["vmask"][1] - .002 - to(.52)) < 1e-6
            started.setdefault((row, col), fr["t"])
        for b in fr["blades"]:                       # each blade is one pane tall, not the whole frame
            seen_blades += 1
            assert b["h"] < 1920 * .6
    assert sorted(started) == [(0, 0), (0, 1), (1, 0), (1, 1)]
    assert started[(0, 1)] == frames[0]["t"]                   # the hook's pane (under the centre): clean from the cut
    order = sorted([k for k in started if k != (0, 1)], key=lambda k: started[k])
    assert order == [(0, 0), (1, 0), (1, 1)]                   # the rest in reading order (the squeegee skips it)
    assert seen_blades > 0
    assert len([s for s in meta["sfx"] if s["kind"] == "squeegee"]) >= 4   # a pull per pane (+ the close-up)


def test_windows_pane_edges_in_a_bar_cross_fade_over_the_bar_but_the_blade_stays_crisp():
    grid = {"xs": [0, .45, 1], "ys": [0, .52, 1], "xw": [.04], "yw": [.025], "xslope": 0, "yslope": 0}
    frames, _ = window_plan({"aligned": True, "panes": grid}, [8.0, 9.0])
    for fr in frames:
        z = next(L["zoom"] for L in fr["layers"] if L["src"] == "before")
        for L in fr["layers"]:
            if L["src"] != "after" or "feathers" not in L:
                continue
            l, r = L["feathers"]
            t, b = L["vfeathers"]
            if L["mask"][0] > 0:                                        # left edge sits in the mullion
                assert abs(l - .9 * .04 * 1080 * z) < 1e-6
            else:
                assert l == 6
            if L["mask"][1] < 1.5 and L["mask"][1] != L["mask"][0]:   # mid-pull: the blade edge is crisp
                assert r == 6 or abs(L["mask"][1] - .002 - (.5 + (.45 - .5) * z)) < 1e-6   # finished: soft in the bar
            if L["vmask"][0] > 0:
                assert abs(t - .9 * .025 * 1920 * z) < 1e-6


def test_windows_hook_teaser_pulls_once_across_the_focus_pane():
    grid = {"xs": [0, .45, 1], "ys": [0, .52, 1], "xslope": 0, "yslope": 0}
    focus = [{"fx": .7, "fy": .7, "score": 9}]                       # bottom-right pane
    frames, meta = window_plan({"aligned": True, "panes": grid, "focus": focus}, [.5, 1.15, 1.3, 1.45, 2.5])
    assert [L["src"] for L in frames[0]["layers"]] == ["before"] and not frames[0]["blades"]
    xs = []
    for fr in frames[1:]:
        b, a = fr["layers"]
        z = b["zoom"]
        to = lambda c: .5 + (c - .5) * z
        assert a["src"] == "after" and a["zoom"] == z and a["t"] == b["t"] and a["seams"] == "xy"
        assert abs(a["mask"][0] + .002 - to(.45)) < 1e-6 and abs(a["vmask"][0] + .002 - to(.52)) < 1e-6   # that pane only
        xs.append(a["mask"][1])
    assert xs[0] < xs[1] < xs[2] and xs[3] == 2                       # pulled across, then the pane stays clear
    assert len(frames[1]["blades"]) == 1 and frames[1]["blades"][0]["h"] < 1920 * .6 and not frames[-1]["blades"]
    assert meta["sfx"][0]["kind"] == "squeegee" and meta["sfx"][0]["at"] == 1.0
    # no grid (one blade would be the whole reveal) or no alignment: the hook stays a plain before
    for params in ({"aligned": True, "focus": focus}, {"aligned": False, "panes": grid}):
        frames, meta = window_plan(params, [1.3, 2.0])
        assert all([L["src"] for L in fr["layers"] if "box" not in L] == ["before"] and not fr["blades"] for fr in frames)
        assert all(s["at"] > 2.6 for s in meta["sfx"] if s["kind"] != "peek")


def test_windows_without_a_grid_keeps_one_full_frame_blade():
    frames, meta = window_plan({"aligned": True}, [8.2, 8.6, 9.0])
    for fr in frames:
        afters = [L for L in fr["layers"] if L["src"] == "after"]
        assert len(afters) == 1 and afters[0]["mask"][0] == -1 and "vmask" not in afters[0]
        assert all(b["h"] > 1920 for b in fr["blades"])
    assert meta["impacts"][0] == pytest.approx(7.4 + 1.75 - .05)


def test_windows_close_up_centres_on_a_pane_and_eases_off_on_faint_change():
    grid = {"xs": [0, .45, 1], "ys": [0, .52, 1], "xslope": 0, "yslope": 0}
    focus = [{"fx": .47, "fy": .55, "score": 12}]          # strongest change right next to the mullion cross
    frames, _ = window_plan({"aligned": True, "panes": grid, "focus": focus}, [12.5])
    L = [L for L in frames[0]["layers"] if L["src"] == "before"][0]
    assert L["fx"] == pytest.approx((.45 + 1) / 2) and L["fy"] == pytest.approx((.52 + 1) / 2) and L["zoom"] >= 1.6
    frames, _ = window_plan({"aligned": True, "focus": [{"fx": .3, "fy": .6, "score": 1.5}]}, [12.5])
    L = [L for L in frames[0]["layers"] if L["src"] == "before"][0]
    assert L["fx"] == pytest.approx(.3) and L["zoom"] < 1.45


def test_deck_reveal_keeps_the_hook_board_clean():
    """Continuity: the board the hook washed is still clean when the reveal comes back to the same shot; the
    cascade (and its sheen) skips it instead of washing it a second time."""
    cuts = [0, .11, .2, .29, .38, .47, .56, .65, .74, .83, 1]
    params = {"aligned": True, "boards": {"slope": .05, "cuts": cuts}, "focus": [{"fx": .5, "fy": .6, "score": 9}]}
    for fr in deck_bands(params, [7.45, 8.4, 9.0]):
        held = [L for L in fr["layers"] if L.get("vmask") and L["mask"][1] > 1.07]
        bands = [[(L["vmask"][0] + .002 - .5) / L["zoom"] + .5, (L["vmask"][1] - .002 - .5) / L["zoom"] + .5] for L in held]
        assert any(abs(a - .56) < 1e-6 and abs(b - .65) < 1e-6 for a, b in bands), (fr["t"], bands)
        moving = [L for L in fr["layers"] if L.get("vmask") and L["mask"][1] <= 1.07]
        for L in moving:
            a = (L["vmask"][0] + .002 - .5) / L["zoom"] + .5
            assert abs(a - .56) > 1e-6                                   # never wiped again
        y56 = (.56 - .5) * fr["layers"][0]["zoom"] + .5
        assert all(abs(e["top"] - y56 * 1920) > 30 for e in fr["edges"])  # and no sheen runs along it


def template_meta(tpl, params):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(() => {
        const m = window.META; seek(m.poster); return { meta: m, layers: window.__plan.layers }; })));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_poster_is_mid_reveal_and_never_a_crossfade():
    """The poster (reels grid, job page, Google Business post) is the reveal half done when the footage is
    aligned, and the settled 'after' when it isn't: a frame from the middle of a crossfade is a double exposure."""
    grid = {"xs": [0, .5, 1], "ys": [0, .33, .66, 1], "xslope": 0, "yslope": 0}
    boards = {"slope": 0, "cuts": [0, .14, .28, .42, .56, .7, .84, 1]}
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        r = template_meta(tpl, {"aligned": True, "panes": grid, "boards": boards})
        m, L = r["meta"], r["layers"]
        cuts = m["cuts"]
        start = max(c for c in cuts if c <= m["impacts"][0])
        end = min(c for c in cuts if c > start)
        assert start < m["poster"] < end, (tpl, m["poster"], start, end)            # in the reveal shot
        srcs = [l["src"] for l in L]
        assert "before" in srcs and "after" in srcs, (tpl, L)                       # half clean: both on screen
        assert all("alpha" not in l or l["alpha"] in (None, 1) for l in L if l.get("src")), (tpl, L)
        u = template_meta(tpl, {"aligned": False})
        assert all(l.get("alpha", 1) >= .999 for l in u["layers"] if l.get("src") == "after"), (tpl, u["layers"])
        assert u["meta"]["poster"] < min(c for c in u["meta"]["cuts"] if c > u["meta"]["poster"]) - .3


def plan_at(tpl, params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(ts => ({ meta: window.META, frames: ts.map(t => { seek(t);
        const op = id => parseFloat(document.getElementById(id).style.opacity || 0);
        return { t, layers: window.__plan.layers.filter(l => l.src), tagA: op('tagA'), tagB: op('tagB') }; }) }), ts)));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params, ts])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_unaligned_reveal_is_a_zoom_through_cut_never_a_crossfade():
    """Footage that can't be lined up (handheld, hours apart): a crossfade between two framings is a double
    exposure. Every template cuts before -> after on the beat, out of a short zoom + blur rush, tags switching on it."""
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        meta = plan_at(tpl, {"aligned": False}, [0])["meta"]
        cuts = meta["cuts"]
        tc = meta["impacts"][0]
        start = max(c for c in cuts if c < tc)
        ts = [start + .1, tc - .3, tc - .1, tc - .01, tc + .01, tc + .2, tc + .6]
        fr = plan_at(tpl, {"aligned": False}, ts)["frames"]
        for f in fr:
            assert len(f["layers"]) == 1 and "alpha" not in f["layers"][0], (tpl, f)   # one shot at a time
        srcs = [f["layers"][0]["src"] for f in fr]
        assert srcs == ["before"] * 4 + ["after"] * 3, (tpl, srcs)
        bl = [f["layers"][0].get("blur", 0) for f in fr]
        assert bl[0] == 0 and bl[1] == 0 and 0 < bl[2] < bl[3] and bl[4] > 0 and bl[6] == 0, (tpl, bl)  # rush peaks at the cut
        assert fr[1]["tagB"] > .9 and fr[1]["tagA"] == 0 and fr[5]["tagA"] > .9 and fr[5]["tagB"] == 0, (tpl, fr[1], fr[5])


def test_unaligned_reels_whoosh_into_the_cut_instead_of_tool_sounds():
    for tpl in ("driveway", "house-wash", "roof", "windows", "deck"):
        meta = plan_at(tpl, {"aligned": False}, [0])["meta"]
        assert [s["kind"] for s in meta["sfx"]] == ["peek", "whoosh"], (tpl, meta["sfx"])
        assert meta["sfx"][0]["at"] < 1                                       # the hook's peek card, not a tool
        assert any(abs(s["at"] + .32 - meta["impacts"][0]) < .01 for s in meta["sfx"])


def plan_layers(tpl, params, ts):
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


@pytest.mark.parametrize("tpl,t", [("driveway", 11.5)])
def test_close_ups_hold_wide_when_there_is_nothing_to_punch_into(tpl, t):
    """Real footage of a clean wall: two 1.6x close-ups of blank beige. P.closeScale (set by the renderer when no
    detail is found or the after is low-res) turns the punch-in into a calm result hold. (Unaligned driveway has no
    separate close-up any more when held — run 25 — so this is the aligned surface-cleaner close-up.)"""
    full, held = (max(L.get("zoom", 1) for L in plan_layers(tpl, dict(aligned=True, **x), [t])[0] if "box" not in L)
                  for x in ({}, {"closeScale": .35}))
    assert full > 1.3 and 1.05 < held < 1.3


def test_driveway_aligned_keeps_its_surface_cleaner_close_up_when_held():
    """Held wide only skips the close-up when it would replay the reveal's still. Aligned driveway footage keeps
    it: the surface-cleaner passes are new picture."""
    base = plan_at("driveway", {"aligned": True}, [0])["meta"]
    meta = plan_at("driveway", {"aligned": True, "closeScale": .35}, [0])["meta"]
    assert meta["duration"] == base["duration"] == 15.0 and meta["cuts"] == base["cuts"]


@pytest.mark.parametrize("aligned", [False, True])
@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
def test_footage_never_freezes_before_the_end_card(tpl, aligned):
    """Driveway read its unaligned reveal at a fixed t=1.5 s: on real phone video both visits froze for 3.6 s (bank
    stills can't show it). Scan the whole reel up to the card at 5 fps: no stretch over .6 s where the footage on
    screen stops advancing."""
    P = dict(aligned=aligned, focus=[{"fx": .4, "fy": .6, "score": 5}])
    end = plan_at(tpl, P, [0])["meta"]["cuts"][-1]
    ts = [round(i / 5, 2) for i in range(int(end * 5))]
    prev, start = None, None
    for t, f in zip(ts, plan_layers(tpl, P, ts)):
        key = tuple((L["src"], round(L["t"], 3)) for L in f if "t" in L)
        if key == prev:
            start = t - .2 if start is None else start
            assert t - start <= .6, (tpl, start, t, key)
        else:
            start = None
        prev = key


@pytest.mark.parametrize("aligned", [False, True])
@pytest.mark.parametrize("tpl,cut,dt", [("house-wash", 14.0, 3.0), ("roof", 13.0, 2.0), ("deck", 11.8, 1.6), ("windows", 11.8, 1.6),
                                        ("driveway", 10.4, 1.6)])
def test_held_wide_reveal_grows_straight_into_the_end_card(tpl, cut, dt, aligned):
    """Held-wide close-up (blank surface / low-res after) in roof, deck, windows: the 'close-up' was the same still
    after again at nearly the reveal's framing (real roof reel: the after held 10.3 -> 15 s, a jump cut at 13 s
    into the same picture). No separate shot: the card grows out of the reveal's last frame, dt sooner, CTA with it."""
    if tpl == "driveway" and aligned:
        pytest.skip("aligned driveway keeps its close-up (test_driveway_aligned_keeps_its_surface_cleaner_close_up)")
    P = dict(aligned=aligned, focus=[{"fx": .4, "fy": .6, "score": 5}])
    if not aligned:      # the before's recap is .9 s and everything after it moves up (M.tightStack, run 40)
        cut = round(cut - {"house-wash": 1.2, "roof": 1.2, "deck": .9, "windows": .8, "driveway": .3}[tpl], 3)
    base = plan_at(tpl, P, [0])["meta"]
    r = plan_at(tpl, dict(P, closeScale=.35), [cut - .04, cut + .04])
    meta = r["meta"]
    assert abs(meta["duration"] - (base["duration"] - dt)) < 1e-6
    assert meta["cuts"][-1] == cut and len(set(meta["cuts"])) == len(meta["cuts"])
    assert abs(meta["vo"][-1]["at"] - (base["vo"][-1]["at"] - dt)) < 1e-6 and meta["vo"][2] == base["vo"][2]
    pre, post = r["frames"]
    assert not any("box" in l for l in pre["layers"]) and any("box" in l for l in post["layers"])
    # the card starts as exactly the reveal's picture: the same after, same zoom, nothing replayed
    a = [l for l in pre["layers"] if l["src"] == "after" and not l.get("blur") and "mask" not in l][-1]
    b = [l for l in post["layers"] if l["src"] == "after" and "box" in l][-1]
    assert abs(a["zoom"] - b["zoom"]) < .03 and abs(a.get("fx", .5) - b.get("fx", .5)) < .02
    assert abs(a.get("fy", .5) - b.get("fy", .5)) < .02


OVERLAP_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const out = [], vis = e => e && getComputedStyle(e).display !== 'none' && +getComputedStyle(e).opacity > .05;
    const hit = (a, c) => a.left < c.right && c.left < a.right && a.top < c.bottom && c.top < a.bottom;
    for (let t = 0; t < META.duration; t += 1 / 30) {
      seek(t);
      const big = document.getElementById('big');
      const words = big && vis(big) ? [...big.querySelectorAll('span')].filter(vis) : [];
      const cap = document.getElementById('cap');
      const capWords = cap && vis(cap) ? [...cap.querySelectorAll('span')].filter(vis) : [];
      for (const id of ['tagA', 'tagB']) {
        const e = document.getElementById(id);
        if (!vis(e)) continue;
        const a = e.getBoundingClientRect();
        if (words.concat(capWords).some(w => hit(a, w.getBoundingClientRect()))) out.push([+t.toFixed(2), id]);
      }
    }
    return out;
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
@pytest.mark.parametrize("params", [{"aligned": False}, {"aligned": True}, {"aligned": False, "frame": "feed"}])
def test_before_after_chips_never_cover_the_result_line(tpl, params):
    """Unaligned reveal: the AFTER chip stays ~.7 s past the cut to be read while 'Same day.' is already rising in
    the same top zone — on real footage the chip sat under the first word for ~.7 s (house wash, roof, deck,
    windows). Chips now go to the zone the result line isn't in."""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
    hits = json.loads(subprocess.run(["node", "-e", OVERLAP_JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)
    assert not hits, hits[:3]


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
def test_unaligned_chips_swap_in_one_spot(tpl):
    """Unaligned: BEFORE shows until the cut, AFTER from it. On deck / windows they sat at opposite sides (left/right
    of the old split), so the swap read as two labels jumping across the frame."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(() => { window.PARAMS = { aligned: false }; });
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      console.log(JSON.stringify(await p.evaluate(() => ['tagA', 'tagB'].map(id => { seek(META.impacts[0]);
        const r = document.getElementById(id).getBoundingClientRect(); return [r.left, r.top]; }))));
      await b.close();
    })();"""
    (ax, ay), (bx, by) = json.loads(subprocess.run(["node", "-e", js, json.dumps([f"{ROOT}/templates/{tpl}/index.html"])],
                                                   capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert abs(ax - bx) < 2 and abs(ay - by) < 2
    # inside the text margin, not flush on the frame's edge (they were hidden at layout time -> offsetLeft 0)
    assert 60 <= ax <= 90, ax


PURE_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const els = [...document.body.querySelectorAll('[id]')], out = [];
    const snap = () => els.map(e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
      return [s.display, (+s.opacity).toFixed(2), Math.round(r.left), Math.round(r.top), Math.round(r.width)].join(); });
    for (let t = .5; t < META.duration; t += .1) {
      seek(t - 1 / 30); seek(t); const a = snap();
      seek(0); seek(t); const c = snap();
      els.forEach((e, i) => { if (a[i] !== c[i]) out.push([+t.toFixed(2), e.id, a[i], c[i]]); });
    }
    return out;
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
@pytest.mark.parametrize("aligned", [False, True])
def test_seek_depends_only_on_t(tpl, aligned):
    """seek(t) must give the same frame whatever was seeked before. Measuring an element while it is display:none
    reads 0 (run 28: chips flush on the frame's edge; run 29: deck / windows aligned BEFORE/AFTER tags measured
    hidden, so a direct seek showed BEFORE at full opacity over boards the wipe had already cleaned)."""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", {"aligned": aligned}])
    diffs = json.loads(subprocess.run(["node", "-e", PURE_JS, arg], capture_output=True, text=True, check=True,
                                      cwd=ROOT).stdout)
    assert not diffs, diffs[:3]


MARGIN_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const op = e => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden') return 0; o *= +s.opacity; } return o; };
    const texts = [...document.body.querySelectorAll('*')]
      .filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
    const out = [];
    for (let t = 0; t < META.duration; t += .1) { seek(t);
      for (const e of texts) { if (op(e) < .3) continue; const r = e.getBoundingClientRect();
        if (r.width && (r.left < 40 || r.right > 1040 || r.top < 40 || r.bottom > 1880))
          out.push([+t.toFixed(2), e.id || e.className, e.textContent.trim().slice(0, 24), Math.round(r.left), Math.round(r.right)]); } }
    return out;
  })));
  await b.close();
})();"""

LONGEST = {"business": "Westwood Window & Wall Washing Wizards", "area": "Wolverhampton & West Midlands, Worcester",
           "url": "westwoodwindowwallwashingwizards.co.uk/q", "cta": "Get your FREE quote this week",
           "method": "Low-pressure soft wash, then a wood brightener, board by board, sealed",
           "hook": "Moss & mildew everywhere?\n*Wiped* out.", "result": "Wonderful\nwhite walls, wow."}


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
@pytest.mark.parametrize("aligned", [False, True])
def test_text_stays_inside_the_frame_margins_with_the_longest_allowed_copy(tpl, aligned):
    """Every visible piece of text, at every 0.1 s, keeps 40 px off the frame's edges — with the web form's longest
    allowed (and widest) business name, area, link, button, method, hook and result lines."""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", dict(LONGEST, aligned=aligned)])
    hits = json.loads(subprocess.run(["node", "-e", MARGIN_JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)
    assert not hits, hits[:3]


PEEK_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const op = e => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden') return 0; o *= +s.opacity; } return o; };
    const texts = [...document.body.querySelectorAll('*')].filter(e => e.id !== 'peekChip' &&
      [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
    let seen = 0; const hits = [];
    for (let t = 0; t < 4; t += .05) { seek(t);
      const ring = document.getElementById('peekRing');
      if (!ring || op(ring) < .05) continue; seen++;
      const R = ring.getBoundingClientRect();
      if (R.left < 40 || R.right > 1040) hits.push([+t.toFixed(2), 'ring outside margins']);
      for (const e of texts) { if (op(e) < .05) continue;
        for (const r of e.getClientRects()) if (r.width && r.left < R.right && r.right > R.left && r.top < R.bottom && r.bottom > R.top)
          hits.push([+t.toFixed(2), e.id || e.className, e.textContent.trim().slice(0, 20)]); } }
    return { seen, hits };
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
@pytest.mark.parametrize("frame", ["reel", "feed"])
def test_unaligned_hook_peek_shows_the_after_clear_of_all_text(tpl, frame):
    """Unaligned hooks used to hold a still dirty surface for ~2.5 s (the lane / stripe / pane teasers need the
    visits registered). The after now peeks in as a small card with an AFTER chip during the hook — never over the
    hook, byline or captions, with the longest allowed copy, reel and feed; aligned reels keep their teaser."""
    for aligned in (False, True):
        arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", dict(LONGEST, aligned=aligned, frame=frame)])
        r = json.loads(subprocess.run(["node", "-e", PEEK_JS, arg], capture_output=True, text=True, check=True,
                                      cwd=ROOT).stdout)
        if aligned and tpl not in ("deck", "windows"):
            assert r["seen"] == 0                     # their in-place teaser runs instead
        else:                                         # (deck / windows aligned but no seams / grid here: no teaser)
            assert r["seen"] > 10 and not r["hits"], r["hits"][:3]


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
def test_stock_vo_never_contradicts_rewritten_text(tpl):
    """The stock take says the template's default hook / method / result. A crew that rewrote one (their own
    method) must not hear the voice claim the default ("No harsh chemicals") over it: that line is muted and
    uncaptioned. Untouched fields (or only *accent* / spacing changes) keep the voice."""
    base = plan_at(tpl, {}, [0])["meta"]["vo"]
    assert not any(l.get("mute") for l in base) and [l.get("field") for l in base][:2] == ["hook", "method"]
    meta = plan_at(tpl, {"method": "Hot water and a degreaser, then sealed."}, [0])["meta"]["vo"]
    assert [bool(l.get("mute")) for l in meta] == [l.get("field") == "method" for l in base]
    assert not any(l.get("caption") for l in meta if l.get("mute"))
    if tpl == "driveway":                                     # same words, accent moved / spacing: still theirs
        same = plan_at(tpl, {"hook": "*Years* of grime.  Gone in one visit."}, [0])["meta"]["vo"]
        assert not any(l.get("mute") for l in same)


def caption_backdrop(tpl, light):
    """--capa on the caption at the first captioned VO line, with fake word timing for every line."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, light] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, light === null ? {} : { light });
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(() => {
        const lines = window.META.vo, i = lines.findIndex(l => l.caption);
        if (i < 0) return null;
        const timing = lines.map(l => ({ at: l.at, dur: 1.2, words: [{ w: 'Same', t0: 0, t1: .4 }, { w: 'morning.', t0: .4, t1: .9 }] }));
        window.PARAMS.voTiming = timing;
        Captions.seek(lines[i].at + .5, timing, lines);
        const c = document.getElementById('cap'), r = c.getBoundingClientRect();
        return { capa: +c.style.getPropertyValue('--capa'), disp: getComputedStyle(c).display, top: r.top, bottom: r.bottom };
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", light])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


def test_caption_sits_on_a_plate_stronger_on_pale_ground():
    """White captions sit ~2/3 down the frame, no scrim there: on pale concrete they read grey-on-grey (real 'pool'
    reel). A plate behind the words, strength from the ground under them."""
    pale, dark = [.9] * BINS, [.3] * BINS
    a = caption_backdrop("driveway", {"before": dark, "after": pale})       # brightest clip under the caption counts
    assert a["disp"] == "block" and abs(a["capa"] - .6) < 1e-3
    assert caption_backdrop("driveway", {"before": dark, "after": dark})["capa"] == .35
    assert caption_backdrop("driveway", None)["capa"] == .35                # no measurement
    # only the bands the caption sits on count: a bright sky up top doesn't darken a caption over dark ground
    band = lambda y: int(y / 1920 * BINS)
    sky = [.95 if i < band(a["top"]) - 2 else .3 for i in range(BINS)]
    assert caption_backdrop("driveway", {"before": sky})["capa"] == .35


def scrim_depth(tpl, light):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, light] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, { light });
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(() => { seek(1.5); const el = document.getElementById('scrim');
        return { t: +el.style.getPropertyValue('--sct'), b: +el.style.getPropertyValue('--scb') }; });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", light])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_scrim_deepens_only_where_the_text_ground_is_pale(tpl):
    """Real deck reel: hook + result over a pale sky (85th-pct luma ~.87) read soft with the base scrim. The top
    deepens when the top text zone is pale, the bottom when the bottom one is; dark footage is untouched."""
    sky = [.88] * 10 + [.35] * 14                     # pale sky over the top ~40 %, dark deck below
    r = scrim_depth(tpl, {"before": sky, "after": [.3] * BINS})
    assert r["t"] == 1 and r["b"] == 0
    r = scrim_depth(tpl, {"before": [.3] * BINS, "after": [.35] * BINS})
    assert r["t"] == 0 and r["b"] == 0
    assert scrim_depth(tpl, {"before": [.35] * 14 + [.9] * 10})["b"] == 1


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_feed_scrim_sits_on_the_feed_band(tpl):
    """4:5 feed posts keep y 285..1635 of the page: a scrim anchored to the 9:16 page lost its dark edges to the crop
    and the feed hook sat on its faded middle (real 'pool' feed)."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      const out = [];
      for (const frame of ['feed', 'reel']) {
        await p.addInitScript(x => { window.PARAMS = x; }, { frame });
        await p.goto('file://' + tpl);
        await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
        out.push(await p.evaluate(() => { seek(1.5); const r = document.getElementById('scrim').getBoundingClientRect();
          return [r.top, r.bottom]; }));
      }
      console.log(JSON.stringify(out)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html"])
    feed, reel = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert feed == [285, 1635] and reel == [0, 1920]


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
@pytest.mark.parametrize("low", [False, True])
def test_scrim_is_darkest_behind_the_text_not_at_the_empty_edge(tpl, low, tmp_path):
    """Run 43: under a low hook / result line the bottom third of the clean wall played at ~25 % of its brightness with
    nothing written there, while the words themselves sat on the lightest part of the scrim."""
    busy = [.9 / 10] * 10 + [.1 / 14] * 14 if low else [.1 / 14] * 14 + [.9 / 10] * 10          # subject up top -> text low
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, busy, out] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, { aligned: true, busy: { before: busy, after: busy } });
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(() => { seek(1.5); const r = document.getElementById('hook').getBoundingClientRect();
        document.body.style.background = '#fff';
        for (const e of document.body.children) if (e.id !== 'scrim') e.style.display = 'none'; return [r.top, r.bottom]; });
      await p.screenshot({ path: out }); console.log(JSON.stringify(r)); await b.close();
    })();"""
    out = str(tmp_path / "s.png")
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", busy, out])
    y0, y1 = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    import cv2
    col = 1 - cv2.imread(out)[:, 540, 1].astype(float) / 255                                    # darkness per row
    text = col[int(y0) + 10:int(y1) - 10]
    assert (y0 > 900) == low
    assert .33 < text.max() < .6 and text.min() > .85 * text.max()                                                  # words: enough, evenly
    assert text.min() > .85 * col.max()                                                          # nothing darker elsewhere
    assert col[-200:].mean() < .6 * text.max() and col[1100 if not low else 500] < .2                         # the edge and the middle stay clear


def test_accent_word_keeps_trailing_punctuation_white():
    """'Now it's a *reel*.' showed the stars: *word* only matched with nothing after the closing star."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage();
      await p.goto('file://' + process.argv.at(-1));
      const r = await p.evaluate(() => { const el = document.createElement('div');
        M.words(el, "Now it's a *reel*. *Gone* in *one,* morning"); return el.innerHTML; });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    html = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/driveway/index.html"], capture_output=True,
                                     text=True, check=True, cwd=ROOT).stdout)
    assert "*" not in html
    assert '<span class="acc">reel</span>.</span>' in html and '<span class="acc">Gone</span></span>' in html
    assert '<span class="acc">one,</span></span>' in html     # punctuation inside the stars stays accented


@pytest.mark.parametrize("concept", ["A", "B", "C"])
def test_ad_template_layout(concept):
    """Crewreel's own ad (docs/ADS.md A): every text block inside the frame at every 0.1 s, the alert sits on the
    phone screen, the offer card is centred and on screen at the end, and seek(t) is a pure function of t."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [html, concept] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = { concept: x }; }, concept);
      await p.goto('file://' + html);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout(); });
      const r = await p.evaluate(() => {
        const out = { bad: [], note: null, end: null, pure: true, cap: 0, srcs: META.sources };
        const vis = id => { const e = document.getElementById(id); return +getComputedStyle(e).opacity > .01 ? e.getBoundingClientRect() : null; };
        for (let i = 0; i <= META.duration * 10; i++) {
          const t = i / 10; seek(t);
          ['hook', 'line', 'note', 'end'].forEach(id => { const r = vis(id);
            if (r && r.width && (r.left < 39 || r.right > 1041 || r.top < 39 || r.bottom > 1881)) out.bad.push([id, t]); });
          __plan.layers.forEach(L => { if (L.src === 'capture') out.cap = Math.max(out.cap, L.t); });
          if (Math.abs(t - 11) < 1e-6) { const s = __plan.layers.find(L => L.src && L.box).box, n = vis('note');
            out.note = n ? n.left >= s[0] && n.right <= s[0] + s[2] && n.top >= s[1] && n.bottom <= s[1] + s[3] : 'none'; }
          if (Math.abs(t - 16) < 1e-6) { const e = vis('end'); out.end = e && Math.abs((e.top + e.bottom) / 2 - 880) < 60;
            out.late = __plan.layers.filter(L => L.src).length; }
        }
        seek(12); const a = JSON.stringify(__plan); seek(3); seek(12); out.pure = a === JSON.stringify(__plan);
        return out;
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/ad-reel-sells/index.html", concept])
    r = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert r["bad"] == [] and r["end"] and r["pure"]
    if concept == "A":
        assert r["note"] is True and r["srcs"] == ["reel"] and r["cap"] == 0
    elif concept == "B":        # the guided-camera capture first (fits a ~17 s capture without slow-down), no alert
        assert r["note"] == "none" and r["srcs"] == ["capture", "reel"] and 15 < r["cap"] <= 16.5
    else:                       # C: two customer reels back to back, no alert
        assert r["note"] == "none" and r["srcs"] == ["reel", "reel2"]
    assert r["late"] == 0          # no reel time asked after the phone leaves (it would slow the reel to fill)


SCRIM_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params, caption] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(caption => {
    let cap = null;
    if (caption) {                      // a captioned VO line: words on screen in the bottom half
      const lines = META.vo, i = lines.findIndex(l => l.caption);
      P.voTiming = lines.map(l => ({ at: l.at, dur: 1.2, words: [{ w: 'Same', t0: 0, t1: .4 }, { w: 'morning.', t0: .4, t1: .9 }] }));
      cap = i < 0 ? null : lines[i].at;
      M.scrimReset();
    }
    const el = document.getElementById('scrim'), z = () => [+el.style.getPropertyValue('--zt'), +el.style.getPropertyValue('--zb')];
    const seq = [];
    for (let i = 0; i * .1 < META.duration; i++) { const t = i / 10; seek(t); seq.push([t, ...z()]); }
    const direct = seq.map(([t]) => { seek(0); seek(t); return z(); });
    const sc = M.scrimSpansNow().cuts, at = sc.map(c => { seek(c - 1 / 30); const a = z(); seek(c); return [c, a, z()]; });
    return { seq, direct, cuts: sc, at, metaCuts: META.cuts, dur: META.duration, floor: M.SCRIM_FLOOR, cap,
             bg: getComputedStyle(el).backgroundImage };
  }, caption)));
  await b.close();
})();"""


def scrim_track(tpl, params=None, caption=False):
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params or {}, caption])
    return json.loads(subprocess.run(["node", "-e", SCRIM_JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
@pytest.mark.parametrize("aligned", [False, True])
def test_scrim_is_dark_only_around_the_text(tpl, aligned):
    """Run 36: the scrim sat at full depth for the whole reel — the real windows reveal kept 25 % of its brightness
    along the bottom with nothing written there. Now: full top scrim under the hook, the floor where no text is, the
    bottom at the floor through the reveal when nothing is captioned, a pure function of t, and steps only on cuts
    or eases of at most .25 per 0.1 s (~.08 a frame)."""
    r = scrim_track(tpl, {"aligned": aligned})
    seq, floor = r["seq"], r["floor"]
    assert seq[5][1] == 1                                         # hook (0.5 s) up top: full top scrim
    tops, bots = [s[1] for s in seq], [s[2] for s in seq]
    assert min(tops) == pytest.approx(floor) and min(bots) == pytest.approx(floor)
    assert sum(b == pytest.approx(floor) for b in bots) / len(bots) > .6   # most of the reel: bottom half lifted
    assert "var(" not in r["bg"] and "calc(" not in r["bg"]      # the zone depth resolves into the gradients
    for (t, a, b), d in zip(seq, r["direct"]):
        assert [a, b] == pytest.approx(d, abs=1e-3), t           # same value whatever was seeked before
    cuts = r["cuts"]
    for (t0, a0, b0), (t1, a1, b1) in zip(seq, seq[1:]):
        for v0, v1 in ((a0, a1), (b0, b1)):
            if abs(v1 - v0) > .25:                                # a jump: only across a cut
                assert any(t0 - 1e-6 <= c <= t1 + 1e-6 for c in cuts), (t0, v0, v1)


@pytest.mark.parametrize("aligned", [False, True])
def test_a_caption_never_darkens_the_reveal(aligned):
    """Run 51: "Same morning." has its own plate but counted as bare text, so the bottom scrim came up over the clean
    driveway for the whole reveal: it played at 61 % brightness, darker than the dirty before it replaced."""
    r = scrim_track("driveway", {"aligned": aligned}, caption=True)
    assert r["cap"] is not None and r["floor"] == 0
    reveal = [s for s in r["seq"] if r["cap"] - .5 <= s[0] <= r["cap"] + 2]
    assert reveal and all(s[2] == 0 for s in reveal)


@pytest.mark.parametrize("tpl", ["house-wash", "roof", "windows", "deck"])
@pytest.mark.parametrize("aligned", [False, True])
def test_result_line_brings_a_plate_not_a_scrim_over_the_clean_surface(tpl, aligned):
    """Run 51: the result line pulled the top scrim over the after for its whole hold (real roof: the clean top half at
    ~60 %). It sits on a plate now; the plate is up while its words are, covers them, and the frame stays at full light."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      console.log(JSON.stringify(await p.evaluate(() => {
        const out = [], e = document.getElementById('big'), sc = document.getElementById('scrim');
        for (let i = 0; i / 10 < META.duration; i++) { seek(i / 10); const r = e.getBoundingClientRect();
          const w = [...e.querySelectorAll('.w')];
          out.push({ t: i / 10, shown: e.style.display !== 'none', word: Math.max(...w.map(x => +getComputedStyle(x).opacity)),
            on: +e.style.getPropertyValue('--on'), zt: +sc.style.getPropertyValue('--zt'), zb: +sc.style.getPropertyValue('--zb'),
            left: r.left, right: r.right, wr: Math.max(...w.map(x => x.getBoundingClientRect().right)) }); }
        return out;
      })));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", {"aligned": aligned, "result": "Ridge to gutter, all of it.\nStreak-free."}])
    r = json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    up = [s for s in r if s["shown"] and s["word"] > .9]
    assert len(up) >= 12
    for s in up:
        assert s["on"] > .3 and s["zt"] == s["zb"] == 0, s
        assert s["left"] - 34 == 80 and s["right"] + 34 <= 1000 and s["wr"] <= s["right"] + 8, s


# ---- run 44: one zone per step -------------------------------------------------------------------------------------
def run_steps(tpl, params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(ts => {
        const pl = document.getElementById('plate'), st = document.getElementById('steps');
        const out = ts.map(t => { seek(t); const a = pl.getBoundingClientRect(), b = st.getBoundingClientRect();
          return { t, op: +getComputedStyle(pl).opacity, top: a.top, bottom: a.bottom, rail: b.top, railOp: +getComputedStyle(st).opacity }; });
        return { zones: window.PLATE_ZONES, out: window.PLATE_OUT, frames: out };
      }, ts);
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params, ts])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


STEP2 = {"roof": 5.4, "deck": 5.0, "windows": 5.0, "house-wash": 4.6}


@pytest.mark.parametrize("tpl", ["roof", "deck", "windows", "house-wash"])
def test_each_step_keeps_its_own_work_clear(tpl):
    """The real roof at phone resolution: the nozzle low in step 1, the surface cleaner high in step 2. One zone for
    both put the plate on the cleaner for ~2 s; now the column follows each step."""
    names = ["action1", "action2", "action3"][:3 if tpl == "house-wash" else 2]
    params = {"activity": {"action1": {"profile": profile(.72, .08), "still": True},
                           "action2": {"profile": profile(.25, .08), "still": True},
                           "action3": {"profile": profile(.25, .08), "still": True}}}
    params["activity"] = {k: v for k, v in params["activity"].items() if k in names}
    a = STEP2[tpl]
    r = run_steps(tpl, params, [a - .6, a + .8])
    assert r["zones"][:2] == [0, 1]
    s1, s2 = r["frames"]
    assert s1["bottom"] < 1920 * .45 and s1["op"] > .95                  # step 1: high, over the calm top
    assert s2["top"] > 1920 * .55                                         # step 2: low, off the cleaner
    assert s2["rail"] > 1920 * .5 and s2["rail"] < s2["top"]             # the rail went with it, still above the plate


def test_column_rises_back_in_after_a_move_and_not_otherwise():
    moved = {"activity": {"action1": {"profile": profile(.72, .08), "still": True},
                          "action2": {"profile": profile(.25, .08), "still": True}}}
    still = {"activity": {"action1": {"profile": profile(.72, .08), "still": True},
                          "action2": {"profile": profile(.75, .08), "still": True}}}
    m = run_steps("roof", moved, [5.41, 5.9])["frames"]
    s = run_steps("roof", still, [5.41, 5.9])["frames"]
    assert m[0]["op"] < .5 and m[0]["railOp"] < .5 and m[1]["op"] > .9   # re-enters with the new step
    assert s[0]["op"] > .95 and s[0]["top"] == s[1]["top"]               # same zone: no blink, no move


def test_plate_that_barely_crosses_a_cut_ends_on_it():
    # roof: plate in at 3.1, step 2 from 5.4. A 4-word method reads until 3.1 + 2.2 + .4 = 5.7: .3 s into step 2
    r = run_steps("roof", {"methodLabel": "The method", "method": "Soft wash only."}, [5.2, 5.5])
    assert r["out"] == 5.4
    assert r["frames"][1]["op"] < .05
    # a long method keeps reading across the cut (2 s into step 2)
    r = run_steps("roof", {"method": "Soft wash, not pressure. Kills the algae, spares the shingles."}, [6.0])
    assert r["out"] > 7 and r["frames"][0]["op"] > .9


SCRIM_HOLE_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const out = [];
    for (let t = 0; t < 6; t += .1) { seek(t);
      const ring = document.getElementById('peekRing'), sc = document.getElementById('scrim');
      const on = !!ring && getComputedStyle(ring).display !== 'none' && +ring.style.opacity > .9;
      const m = decodeURIComponent(sc.style.maskImage || sc.style.webkitMaskImage || '');
      const R = ring && ring.getBoundingClientRect();
      const my = parseFloat((m.split('H0ZM')[1] || 'NaN NaN').split(' ')[1]) + parseFloat((sc.style.maskPosition || '0 0').split(' ')[1]) + sc.getBoundingClientRect().top;
      out.push({ t: +t.toFixed(1), on, shown: !!ring && getComputedStyle(ring).display !== 'none', mask: m.includes('<svg'),
                 dy: R ? Math.round(Math.abs(my - R.top) * 10) / 10 : null,
                 at: R ? Math.abs(parseFloat((m.split('H0ZM')[1] || 'NaN')) - (R.left + parseFloat(ring.style.borderRadius))) < 1.5 : false });
    }
    return out;
  })));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "deck", "windows"])
@pytest.mark.parametrize("frame", ["reel", "feed"])
def test_peek_cuts_a_hole_in_the_scrim(tpl, frame):
    """Run 47: the scrim (DOM, above every footage layer) halved the clean after in the peek (real stucco: 116 grey on an
    89 grey wall; the clean wall is 210). While the card is up the scrim has a hole its shape; gone with the card.
    Run 51: also on the 4:5 feed cut, whose scrim starts lower (the hole showed as a pale box under the card)."""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", dict(aligned=False, **({"frame": "feed"} if frame == "feed" else {}))])
    r = json.loads(subprocess.run(["node", "-e", SCRIM_HOLE_JS, arg], capture_output=True, text=True, check=True,
                                  cwd=ROOT).stdout)
    full = [f for f in r if f["on"]]
    assert len(full) > 5 and all(f["mask"] and f["at"] and f["dy"] < 1.5 for f in full), full[:3]
    assert all(not f["mask"] for f in r if not f["shown"]), [f for f in r if not f["shown"] and f["mask"]][:3]
