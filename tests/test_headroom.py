"""A zoomed full-bleed view never slices a crew member's head (run 63, M.headroom): windowshd's after has the washer's cap
at the photo's top; the reveal's push (x1.07) and the zoom-through cut sliced his cap and face at fy .5."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JS = """
const { chromium } = require('playwright');
(async () => {
  const cases = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + process.cwd() + '/templates/windows/index.html');
  const r = await p.evaluate(cs => cs.map(([kind, P, src, v]) => kind === 'zt'
    ? M.zoomThrough(v.t, v.tc, { zoom: v.zoom }, undefined, P) : M.headroom(P, src, v)), cases);
  console.log(JSON.stringify(r)); await b.close();
})();"""

WASHER_AFTER = [[.30, .0, .62, .55]]       # windowshd after (render space): his cap touches the picture's top


def run(cases):
    return json.loads(subprocess.run(["node", "-e", JS, json.dumps(cases)], capture_output=True, text=True,
                                     check=True, cwd=ROOT).stdout)


def top(v):
    h = .5 / v["zoom"]
    return min(max(v.get("fy", .5) - h, 0), 1 - 2 * h)


def test_headroom():
    P = {"crewAt": {"after": WASHER_AFTER}}
    got = run([
        ["h", P, "after", {"zoom": 1.07, "fx": .5, "fy": .5}],            # head at the top: crop top on the picture's top
        ["h", P, "after", {"zoom": 1.26, "fx": .5, "fy": .5}],            # the close view: same
        ["h", {"crewAt": {"after": [[.3, .3, .6, .9]]}}, "after", {"zoom": 1.6, "fx": .5, "fy": .62}],   # head .3: kept inside
        ["h", {"crewAt": {"after": [[.3, .3, .6, .9]]}}, "after", {"zoom": 1.2, "fx": .5, "fy": .5}],    # already inside: untouched
        ["h", {"crewAt": {"after": [[.0, .0, .08, .5]]}}, "after", {"zoom": 1.6, "fx": .7, "fy": .5}],   # outside the crop: untouched
        ["h", P, "before", {"zoom": 1.26, "fx": .5, "fy": .5}],           # crew of the other picture: untouched
        ["h", {}, "after", {"zoom": 1.26, "fx": .5, "fy": .5}],           # nobody: untouched
        ["h", P, "after", {"zoom": 1, "fx": .5, "fy": .5}],               # no zoom: nothing to cut
        ["zt", P, "", {"t": 5.05, "tc": 5, "zoom": 1.05}],                # zoom-through, after side, mid-blur
        ["zt", P, "", {"t": 4.95, "tc": 5, "zoom": 1.05}],                # before side: the after's crew doesn't apply
    ])
    assert abs(top(got[0])) < 1e-3 and abs(top(got[1])) < 1e-3
    assert abs(top(got[2]) - (.3 - .025)) < 1e-3
    assert got[3] == {"zoom": 1.2, "fx": .5, "fy": .5}
    assert got[4]["fy"] == .5 and got[5]["fy"] == .5 and got[6]["fy"] == .5 and got[7]["fy"] == .5
    assert got[8]["src"] == "after" and got[8]["zoom"] > 1.05 and abs(top(got[8])) < 1e-3
    assert got[9]["src"] == "before" and "fy" not in got[9]


def test_real_windows_after_keeps_his_head():
    """On the real bank's windowshd (when rendered in this checkout): the renderer finds him in the after, and every frame
    of the after drawn full bleed keeps the top of his box in the crop."""
    page = os.path.join(ROOT, "footage_cc", "out", "windowshd.page.json")
    if not os.path.exists(page):
        import pytest
        pytest.skip("windowshd not rendered in this checkout")
    P = json.load(open(page))
    boxes = (P.get("crewAt") or {}).get("after")
    assert boxes, "the washer isn't found in the after"
    assert min(b[1] for b in boxes) < .05


def test_still_view_keeps_the_head_in():
    """render/still.py view(heads=): the 4:3 / 4:5 / poster tiles move up so a head in the tile's width isn't sliced by
    its top edge (a portrait windows pair's 4:3 photo cut the washer at the nose, run 63)."""
    import sys
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import still
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[0:60, 400:600] = 255                                          # his cap at the very top
    v = still.view(img, .5, .4, 1080, 1200, 540, 600, heads=[[.35, .0, .6, .5]])
    assert v[:20, 210:290].mean() > 200                               # the cap is in the tile
    v = still.view(img, .5, .4, 1080, 1200, 540, 600)
    assert v[:20, 210:290].mean() < 5                                          # without heads: sliced off (the old tile)
    v = still.view(img, .5, .4, 540, 600, 540, 600, heads=[[.9, .0, .99, .5]])     # outside the width: no move
    assert v[:20, 210:290].mean() < 5


def test_people_cut_counts_legs_below_a_high_box():
    """focus.people_cut: a box that ends high in the picture (the detector boxed the upper body of a man on a bosun chair)
    goes on below; a view of his legs alone costs like legs without a head (both end tiles and the poster of a portrait
    windows pair were his boot and the bucket, run 63)."""
    import sys
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import focus
    box = [(.6, .4, .1, .6, .38)]                                     # upper body only, ends at .38
    c = focus.people_cut(np.zeros((1920, 1080, 3), np.uint8), focus.SW * .6, focus.SH * .3, boxes=box)
    legs = c[int(focus.SH * .62), int(focus.SW * .5)]                 # a view of y .47-.77: below the box
    head = c[int(focus.SH * .25), int(focus.SW * .5)]                 # a view holding his head and torso
    assert legs > .4 and head < .3
    low = [(.6, .4, .5, .6, .9)]                                      # a box ending low: nothing added below it
    c = focus.people_cut(np.zeros((1920, 1080, 3), np.uint8), focus.SW * .6, focus.SH * .3, boxes=low)
    assert c[int(focus.SH * .2), int(focus.SW * .5)] == 0


def test_card_framing_moves_up_off_a_head():
    """focus.headroom: the end card's tiles and landing move up off a head in their width (same rule as M.headroom)."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import focus
    f = {"fx": .5, "fy": .5, "zoom": 1.12}
    g = focus.headroom(f, [[.4, .1, .6, .5]], .9, .5)
    assert abs((g["fy"] - .25) - (.1 - .025)) < 1e-3 and g["zoom"] == 1.12
    assert focus.headroom(f, [[.4, .3, .6, .5]], .9, .5) is f            # head already inside
    assert focus.headroom(f, [[.0, .1, .03, .5]], .5, .5) is f           # outside the view's width
    assert focus.headroom(f, None, .9, .5) is f
    assert focus.headroom({"fx": .5, "fy": .4}, [[.4, .0, .6, .5]], .9, .5)["fy"] == .25   # head at the top: view on top


def test_tall_look_sees_the_washer_a_single_look_misses():
    """people.tall_look (run 63): on a 9:16 frame the detector's 416 px square leaves a person ~60 px wide; the top and
    bottom squares see him 1.8x bigger. The upright windows before at the window x .45 scored .34 (under the .35 gate):
    missed by one look, found by the square looks. Boxes cut by a square's edge take the tallest overlapping extent."""
    import sys
    import cv2
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import people, color
    src = os.path.join(ROOT, "footage_cc", "bank", "windowsport", "before.jpg")
    if not os.path.exists(src):
        import pytest
        pytest.skip("real bank not fetched")
    a = color.load_photo(src)
    h, w = a.shape[:2]
    cw = int(h * 9 / 16)
    x0 = int(min(max(.45 * w - cw / 2, 0), w - cw))
    fr = cv2.resize(a[:, x0:x0 + cw], (1080, 1920), interpolation=cv2.INTER_AREA)
    assert not people.standing(people.people(fr, min_score=people.TALL_SCORE), fr.shape)
    got = people.standing(people.tall_look(fr), fr.shape)
    assert got and got[0][2] < .15 and got[0][0] > .4                 # him, head at the top of his box


HOOK_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpls, params, ts] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const out = {};
  for (const tpl of tpls) {
    const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
    await p.addInitScript(x => { window.PARAMS = x; }, params);
    await p.goto('file://' + process.cwd() + '/templates/' + tpl + '/index.html');
    out[tpl] = await p.evaluate(ts => ts.map(k => { seek(k * T.hook);
      return window.__plan.layers.find(l => l.src === 'before' && !l.box); }), ts);
    await p.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})();"""
TEMPLATES = ["driveway", "house-wash", "roof", "deck", "windows"]


def hook_layers(params, ts=(0, .5, .95)):
    arg = json.dumps([TEMPLATES, params, list(ts)])
    return json.loads(subprocess.run(["node", "-e", HOOK_JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)


def test_hook_before_push_keeps_the_head():
    """Run 64: the hook's slow push / pull on the before (every template) kept no headroom: a crew member's cap at the
    before's top was sliced for the whole hook (house wash fy .45 x1.12, roof's ridge tilt starts at fy .3 x1.14)."""
    head_top = {"crewAt": {"before": [[.3, .0, .62, .55]]}, "aligned": False}
    plain = hook_layers({"aligned": False})
    got = hook_layers(head_top)
    for tpl in TEMPLATES:
        for v, v0 in zip(got[tpl], plain[tpl]):
            assert v and v0
            if v0["zoom"] > 1.0001:
                assert abs(top(v)) < 1e-3, (tpl, v)                  # the crop's top on the picture's top: cap in
            assert v["zoom"] == v0["zoom"]                          # the push itself is unchanged
    # nobody near the top: every template's hook framing is exactly the old one
    low = hook_layers({"crewAt": {"before": [[.3, .7, .5, .99]]}, "aligned": False})
    assert low == plain


def test_peek_card_keeps_the_head():
    """Run 64: render.py moves the AFTER peek's framing (peekFrame, or the proofAfter it falls back on) up off a head,
    checked at the card's tightest zoom (+PEEK_PUSH over the hook); same rule as focus.headroom."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import focus
    from render import PEEK_ASPECT, PEEK_PUSH
    pf = {"fx": .5, "fy": .5, "zoom": 1.2}
    zk = pf["zoom"] + PEEK_PUSH
    moved = focus.headroom(pf, WASHER_AFTER, 1 / zk, 9 / 16 / PEEK_ASPECT / zk)
    vh = 9 / 16 / PEEK_ASPECT / zk
    assert moved is not pf and abs(moved["fy"] - vh / 2) < 2e-3      # the card's top on the picture's top
    assert focus.headroom(pf, [[.3, .5, .6, .9]], 1 / zk, vh) is pf  # head well inside: untouched


TEASE_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + process.cwd() + '/templates/' + tpl + '/index.html');
  const r = await p.evaluate(ts => ts.map(k => { seek(k);
    const ls = window.__plan.layers.filter(l => (l.src === 'before' || l.src === 'after') && !l.box);
    return { tease: TEASE, hook: T.hook, layers: ls.map(l => ({ src: l.src, zoom: l.zoom, fy: l.fy, vmask: l.vmask, mask: l.mask })) }; }), ts);
  console.log(JSON.stringify(r)); await b.close();
})();"""

DECK_SEAMS = {"axis": "h", "cuts": [0, .14, .27, .4, .52, .64, .76, .88, 1]}
WIN_PANES = {"xs": [0, .5, 1], "ys": [0, .5, 1], "xhw": [0, .01, 0], "yhw": [0, .01, 0]}


def tease_layers(tpl, params, ts):
    return json.loads(subprocess.run(["node", "-e", TEASE_JS, json.dumps([tpl, params, ts])], capture_output=True,
                                     text=True, check=True, cwd=ROOT).stdout)


def test_in_place_teaser_keeps_heads_of_both_pictures():
    """Run 70 (NEXT #3a): deck / windows hooks with an in-place teaser (aligned pair: a board / pane comes clean in the
    before's crop) still pushed at fy .5 over a head at the top. The crop now keeps the heads of BOTH pictures (the
    after is drawn in the same crop), and the teaser's layer and its board band move with it, so the clean board
    still lands on the board."""
    for tpl, extra in (("deck", {"boards": DECK_SEAMS}), ("windows", {"panes": WIN_PANES})):
        base = dict(aligned=True, focus=[{"fx": .5, "fy": .5}], **extra)
        plain = tease_layers(tpl, base, [1.4, 2.0])
        assert plain[0]["tease"] is not None, tpl
        for crew in ({"after": WASHER_AFTER}, {"before": WASHER_AFTER}):
            got = tease_layers(tpl, dict(base, crewAt=crew), [1.4, 2.0])
            for g, g0 in zip(got, plain):
                bef = [l for l in g["layers"] if l["src"] == "before"][0]
                aft = [l for l in g["layers"] if l["src"] == "after"]
                assert abs(top(bef)) < 1e-3, (tpl, crew, bef)        # head at the picture's top: crop top on it
                assert aft and all(a["fy"] == bef["fy"] and a["zoom"] == bef["zoom"] for a in aft), (tpl, aft)
                assert bef["zoom"] == [l for l in g0["layers"] if l["src"] == "before"][0]["zoom"]
                if tpl == "deck":
                    # the band = the teased board's cuts through the same crop the compositor uses
                    z, i = bef["zoom"], g["tease"]
                    o = min(max(bef["fy"] - .5 / z, 0), 1 - 1 / z)
                    y0, y1 = aft[0]["vmask"]
                    assert abs(y0 + .002 - (DECK_SEAMS["cuts"][i] - o) * z) < 1e-6
                    assert abs(y1 - .002 - (DECK_SEAMS["cuts"][i + 1] - o) * z) < 1e-6
    # nobody near the top: the teaser hook is exactly the old one
    for tpl, extra in (("deck", {"boards": DECK_SEAMS}), ("windows", {"panes": WIN_PANES})):
        base = dict(aligned=True, focus=[{"fx": .5, "fy": .5}], **extra)
        assert tease_layers(tpl, dict(base, crewAt={"after": [[.3, .7, .5, .99]]}), [1.4]) == tease_layers(tpl, base, [1.4])


def test_stacked_peek_on_the_wide_after_keeps_the_head():
    """Run 70 (NEXT #3a): the stacked hook's peek (P.peekWide, framed on the wide after) had no head rule."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "render"))
    from render import peek_wide_headroom, PEEK_PUSH
    pw = {"fx": .45, "fy": .5, "zoom": 1.25}
    zk = 1.25 + PEEK_PUSH
    moved = peek_wide_headroom(pw, [[.38, .02, .5, .7]], .4)          # cap near the wide after's top, in the card's width
    assert abs(moved["fy"] - (1 / zk / 2)) < 2e-3 and moved["fx"] == .45 and moved["zoom"] == 1.25
    assert peek_wide_headroom(pw, [[.38, .4, .5, .9]], .4) is pw       # head well inside: untouched
    assert peek_wide_headroom(pw, [[.9, .0, .98, .6]], .4) is pw       # outside the card's width: untouched
    assert peek_wide_headroom(pw, [], .4) is pw


CARD_JS = """
const { chromium } = require('playwright');
(async () => {
  const [params, ts] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + process.cwd() + '/templates/windows/index.html');
  const r = await p.evaluate(ts => ts.map(k => { seek(k);
    return window.__plan.layers.filter(l => l.box && String(l.src || '').endsWith('@wide')).map(l => ({ src: l.src, box: l.box, zoom: l.zoom, fx: l.fx, fy: l.fy })); }), ts);
  console.log(JSON.stringify(r)); await b.close();
})();"""

WASHER_BEFORE_WIDE = {"boxes": [], "heads": [[.44, .12, .54, .58]], "aspect": 1.3333}    # real windows before (4:3), backlit


def card_top(l, aspect):
    B = l["box"][2] / l["box"][3]
    vh = (1 if aspect > B else aspect / B) / max(l["zoom"], 1)
    return min(max(l["fy"] - vh / 2, 0), 1 - vh)


def test_stacked_cards_keep_heads():
    """Run 70: the stacked hook's before card (4:3 photo in a 968 x 580 card = 80 % of its height at fy .5) cut the real
    windows washer at the hairline; the photo has room above him. Every stacked card (hook, reveal before / after, the
    end card's join) now keeps a head in its width HEADROOM inside its top."""
    base = {"aligned": False, "stacked": True, "stackHook": True, "noProcess": True}
    plain = json.loads(subprocess.run(["node", "-e", CARD_JS, json.dumps([base, [.5, 1.5, 6, 9]])], capture_output=True,
                                      text=True, check=True, cwd=ROOT).stdout)
    got = json.loads(subprocess.run(["node", "-e", CARD_JS, json.dumps([dict(base, crewAt={
        "beforeWide": WASHER_BEFORE_WIDE, "afterWide": {"boxes": [[.31, .01, .5, .85]], "aspect": 1.3333}}), [.5, 1.5, 6, 9]])],
        capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    seen = set()
    for frame, frame0 in zip(got, plain):
        assert len(frame) == len(frame0)
        for l, l0 in zip(frame, frame0):
            assert l0["fy"] == .5 and l["zoom"] == l0["zoom"] and l["box"] == l0["box"]
            name = l["src"].split("@")[0]
            if name == "before":
                assert abs(card_top(l, 1.3333) - (.12 - .06)) < 2e-3, l       # his head .06 inside the top
            else:
                assert abs(card_top(l, 1.3333)) < 1e-3, l                      # head at the photo's top: card top on it
            seen.add(name)
    assert seen == {"before", "after"}
    # nobody: unchanged
    assert json.loads(subprocess.run(["node", "-e", CARD_JS, json.dumps([dict(base, crewAt={"beforeWide": {
        "boxes": [], "heads": [[.44, .6, .54, .9]], "aspect": 1.3333}}), [.5, 1.5, 6, 9]])], capture_output=True, text=True,
        check=True, cwd=ROOT).stdout) == plain
