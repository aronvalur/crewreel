"""Driveway close-up: surface-cleaner passes (clean swaths with a round front) instead of a soft sideways wipe."""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render as R  # noqa: E402
import audio  # noqa: E402


def test_swath_has_straight_sides_and_a_round_front():
    r = 200
    a = R.passes_alpha({"r": r, "feather": 2, "strokes": [[.5, 1.1, .5]]})[..., 0]   # pushed up, disc at mid-frame
    cx, cy = R.W // 2, R.H // 2
    assert a[cy + 300, cx] > .99 and a[cy + 300, cx + r - 6] > .99 and a[cy + 300, cx + r + 6] < .01  # straight sides
    assert a[cy - r + 6, cx] > .99 and a[cy - r - 6, cx] < .01                                       # front at the disc
    # round front: at the disc's centre line it reaches r ahead, off-centre less far
    assert a[cy - 150, cx + 160] < .01 and a[cy - 150, cx] > .99
    assert a[100, cx] < .01                                                                          # not cleaned yet


def test_swaths_merge():
    a = R.passes_alpha({"r": 200, "strokes": [[1 / 6, 1.2, -.2], [.5, -.2, 1.2]]})[..., 0]
    assert a[R.H // 2, :730].min() > .99 and a[R.H // 2, 750:].max() < .01


def test_layer_passes_mask():
    class Flat:
        def frame(self, t):
            return np.full((R.H, R.W, 3), 100, np.uint8)
    _, al = R.render_layer({"src": "x", "passes": {"r": 100, "strokes": [[.5, -.1, 1.1]]}}, {"x": Flat()})
    assert al[R.H // 2, R.W // 2, 0] > .99 and al[R.H // 2, 10, 0] < .01


def test_surface_cleaner_sound():
    y = audio.surface(1.0)
    assert len(y) == audio.SR and np.abs(y).max() <= .46 and np.abs(y[:200]).max() < .05
    assert "surface" in audio.SFX


def plans(params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      console.log(JSON.stringify(await p.evaluate(ts => ({ meta: window.META, plans: ts.map(t => { seek(t); return window.__plan.layers; }) }), ts)));
      await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/driveway/index.html", params, ts])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def test_driveway_close_up_is_serpentine_passes():
    ts = [10.6, 10.8, 11.0, 11.25, 11.55, 11.9]
    r = plans({"aligned": True, "focus": [{"fx": .5, "fy": .5, "score": 9}]}, ts)
    counts, last = [], None
    for layers in r["plans"][:-1]:
        assert all("mask" not in L for L in layers)
        st = layers[-1]["passes"]["strokes"]
        counts.append(len(st))
        last = st
    assert counts == sorted(counts) and counts[0] == 1 and counts[-1] == 3
    xs = [s[0] for s in last]
    assert xs == sorted(xs)                                  # left to right, side by side
    assert last[0][1] > last[0][2] and last[1][1] < last[1][2]  # up, then back down (serpentine)
    # swaths overlap a little: no dirty strip left between passes
    assert (xs[1] - xs[0]) * 1080 < 2 * r["plans"][0][-1]["passes"]["r"]
    # finished: the after stands alone, and the cleaner is heard while it works
    assert [L["src"] for L in r["plans"][-1]] == ["before", "after"] and "passes" not in r["plans"][-1][-1]
    assert [s["kind"] for s in r["meta"]["sfx"]] == ["surface", "surface"]   # hook teaser + close-up


def test_driveway_hook_teaser_cuts_one_stripe():
    ts = [.5, 1.2, 1.5, 2.0, 2.7]
    r = plans({"aligned": True, "focus": [{"fx": .9, "fy": .5, "score": 9}]}, ts)
    assert [L["src"] for L in r["plans"][0]] == ["before"]                  # hook lands on the plain before
    fronts = []
    for layers in r["plans"][1:]:
        b, a = layers
        assert a["src"] == "after" and {k: a[k] for k in ("t", "zoom", "fy")} == {k: b[k] for k in ("t", "zoom", "fy")}
        (st,) = a["passes"]["strokes"]
        assert st[0] == .7                                                   # at the focus, kept off the edge
        assert st[1] > 1 and st[2] < st[1]                                   # pushed up from below the frame
        fronts.append(st[2])
    assert fronts == sorted(fronts, reverse=True) and fronts[-1] < 0           # runs the full height, then holds
    assert fronts[-2] == fronts[-1]
    teaser = r["meta"]["sfx"][0]
    assert teaser["kind"] == "surface" and .9 < teaser["at"] < 1.1         # heard while it moves, not at the cut
    un = plans({"aligned": False}, [1.5])                                    # no alignment: no stripe, no tool sound
    assert [L["src"] for L in un["plans"][0] if "box" not in L] == ["before"]   # (the after only peeks in, boxed)
    assert [s["kind"] for s in un["meta"]["sfx"]] == ["peek", "whoosh"]          # its card's breath, then the cut
