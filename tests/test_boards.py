"""Deck reveal bands land on the real seams between boards."""
import os, sys
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import boards  # noqa: E402

W, H = 1080, 1920


def deck(pitch=170, slope=0.0, offset=40, grime=False, seed=0, perspective=0.0):
    """Wood boards with dark gaps along y = y0 + slope*(x - W/2); perspective widens boards towards the bottom."""
    r = np.random.default_rng(seed)
    img = np.empty((H, W, 3), np.float32)
    img[:] = (176, 112, 62)
    img += r.normal(0, 9, (H, W, 1))
    img += 10 * np.sin(np.arange(W) / 23.0)[None, :, None]           # grain
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u = ys - slope * (xs - W / 2)
    seams = []
    y, p = float(offset), float(pitch)
    while y < H + 200:
        seams.append(y)
        y += p
        p *= 1 + perspective
    gap = np.zeros((H, W), bool)
    for sy in seams:
        gap |= np.abs(u - sy) < 6
    img[gap] = (38, 26, 18)
    if grime:
        img = img * .55 + 70
        img[gap] = (58, 56, 50)                                      # gaps half filled with grime
    return np.clip(img, 0, 255).astype(np.uint8), [s / H for s in seams if 0 < s < H]


def _near(cuts, seams, tol):
    """Every inner cut sits on a real seam (within tol, in frame heights)."""
    return all(min(abs(c - s) for s in seams) < tol for c in cuts[1:-1])


def test_bands_snap_to_horizontal_seams():
    img, seams = deck()
    b = boards.seams(img)
    assert b is not None
    assert b["axis"] == "h" and b["cuts"][0] == 0 and b["cuts"][-1] == 1
    assert boards.MIN_BANDS <= len(b["cuts"]) - 1 <= boards.MAX_BANDS
    assert _near(b["cuts"], seams, 4 / H)
    assert abs(b["slope"]) < .02


def test_tilted_deck_reports_its_slope():
    img, seams = deck(slope=.12)
    b = boards.seams(img)
    assert b is not None and abs(b["slope"] - .12) < .03
    assert _near(b["cuts"], seams, 8 / H)


def test_perspective_spacing_still_counts_as_boards():
    img, seams = deck(pitch=110, perspective=.06, offset=20)
    b = boards.seams(img)
    assert b is not None and _near(b["cuts"], seams, 6 / H)


def test_grimy_before_keeps_the_seams():
    after, seams = deck(seed=1)
    before, _ = deck(seed=2, grime=True)
    b = boards.seams(after, before)
    assert b is not None and _near(b["cuts"], seams, 4 / H)


def test_narrow_boards_are_grouped_but_cuts_stay_on_seams():
    img, seams = deck(pitch=70, offset=30)
    b = boards.seams(img)
    assert b is not None
    assert len(b["cuts"]) - 1 <= boards.MAX_BANDS
    assert _near(b["cuts"], seams, 4 / H)


def test_no_boards_no_bands():
    r = np.random.default_rng(3)
    flat = np.clip(np.full((H, W, 3), 140.0) + r.normal(0, 12, (H, W, 3)), 0, 255).astype(np.uint8)
    assert boards.seams(flat) is None


def test_boards_running_away_from_the_camera_give_columns():
    img, seams = deck(pitch=150, slope=.06)
    vertical = cv2.resize(np.ascontiguousarray(np.transpose(img, (1, 0, 2))), (W, H))
    xs = [s * H / H for s in seams]                 # seam positions keep their fraction of the side they cross
    b = boards.seams(vertical)
    assert b is not None and b["axis"] == "v"
    assert _near(b["cuts"], [x for x in xs if x < 1], 8 / W)
    # the frame was squeezed H->W across the seams, so the slope scales by W/H
    assert abs(b["slope"] - .06 * W / H) < .03


def test_one_dark_object_is_not_a_seam():
    img, _ = deck(pitch=4000)                       # a single board face, no gaps in view
    img[900:930, 300:700] = 30                      # a dark mark, not across the deck
    assert boards.seams(img) is None


def test_tilted_band_mask_follows_the_seam():
    import render as R

    class C:
        def frame(self, t): return np.full((R.H, R.W, 3), 200, np.uint8)
    s = .1
    _, a = R.render_layer({"src": "x", "vmask": [-1, .5], "vfeather": 2, "slope": s}, {"x": C()})
    a = a[..., 0]
    for x in (0, R.W // 2, R.W - 1):
        edge = .5 * R.H + s * (x - R.W / 2)
        assert a[int(edge - 6), x] > .99 and a[int(edge + 6), x] < .01
    # without a slope: straight edge, and a separate vfeather doesn't change the horizontal feather
    _, a = R.render_layer({"src": "x", "vmask": [-1, .5], "vfeather": 2, "mask": [-1, .5], "feather": 200}, {"x": C()})
    assert a[R.H // 2 - 6, R.W // 2 - 60, 0] < .9 < a[R.H // 2 - 6, 100, 0]


def _deck_plans(params, ts):
    import json as _j, subprocess as _s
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
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    arg = _j.dumps([f"{root}/templates/deck/index.html", params, ts])
    return _j.loads(_s.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=root).stdout)


def test_deck_close_up_wipes_the_boards_in_view_on_their_seams():
    cuts = [i / 10 for i in range(11)]
    params = {"aligned": True, "focus": [{"fx": .5, "fy": .5, "score": 9}],
              "boards": {"axis": "h", "slope": 0, "cuts": cuts}}
    frames = _deck_plans(params, [12.0, 12.3, 12.6, 12.9, 13.1])
    bands = [L for L in frames[2] if L["src"] == "after"]
    assert bands and all("vmask" in L and L["vfeather"] <= 6 and "mask" in L for L in bands)
    # each band's edges sit on a seam as seen through the zoom (focus at the centre)
    for L in bands:
        z = L["zoom"]; o = .5 - .5 / z
        for edge, pad in ((L["vmask"][0], .002), (L["vmask"][1], -.002)):
            c = (edge + pad) / z + o
            assert min(abs(c - x) for x in cuts) < 1e-6
    # boards wipe one after another, never the whole frame at once
    xs = [L["mask"][1] for L in bands]
    assert xs == sorted(xs, reverse=True) and xs[0] > xs[-1]
    assert [L["src"] for L in frames[-1]] == ["before", "after"] and "vmask" not in frames[-1][1]
