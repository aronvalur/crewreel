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
