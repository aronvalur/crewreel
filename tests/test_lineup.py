"""Guided camera: the live line-up check (web/lib/lineup.ts) says which way to aim to match the before frame."""
import json, os, subprocess
import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LW, LH = 54, 96


def wall(seed=1):
    rng = np.random.default_rng(seed)
    f = cv2.resize(rng.random((20, 12)).astype(np.float32), (160, 240)) * 50 + 120
    x = 10
    while x < 140:                                       # windows, irregular spacing
        y = 15 + int(rng.integers(0, 20))
        while y < 220:
            f[y:y + 24, x:x + 18] = 40
            y += 50 + int(rng.integers(0, 15))
        x += 30 + int(rng.integers(0, 14))
    return f


def view(f, ox, oy):
    """LW x LH view of the wall with the camera's window offset by (ox, oy) px of the small frame."""
    x0, y0 = 50 + ox, 70 + oy
    return f[y0:y0 + LH, x0:x0 + LW].astype(np.float32)


def run(pairs):
    js = f"""
    import {{ lineup, hint }} from '{ROOT}/web/lib/lineup.ts';
    import {{ readFileSync }} from 'node:fs';
    const pairs = JSON.parse(readFileSync(0, 'utf8'));
    console.log(JSON.stringify(pairs.map(([a, b]) => {{
      const l = lineup(Float32Array.from(a), Float32Array.from(b)); return {{ ...l, hint: hint(l) }}; }})));
    """
    arg = json.dumps([[a.ravel().round(1).tolist(), b.ravel().round(1).tolist()] for a, b in pairs])
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                       input=arg, capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(r.stdout)


def test_says_which_way_to_aim_and_when_it_is_lined_up():
    f = wall()
    before = view(f, 0, 0)
    dirty = before.copy(); dirty[:, :] = before - 25 * (before > 90)       # the before is grimier: contrast differs
    after_cases = {
        "right": view(f, -6, 0),     # camera window 6 px left of the before's: scene sits further right in view
        "left": view(f, 6, 0),
        "lower": view(f, 0, -8),
        "higher": view(f, 0, 8),
        "ok": view(f, 1, 0) + 20,    # one pixel off and brighter (clean): lined up
    }
    out = dict(zip(after_cases, run([(a, dirty) for a in after_cases.values()])))
    assert abs(out["right"]["dx"] * LW - 6) <= 1 and out["right"]["hint"]["text"] == "Aim a little right"
    assert out["left"]["hint"]["text"] == "Aim a little left"
    assert abs(out["lower"]["dy"] * LH - 8) <= 1 and out["lower"]["hint"]["text"] == "Aim a little lower"
    assert out["higher"]["hint"]["text"] == "Aim a little higher"
    assert out["ok"]["hint"]["ok"] and out["ok"]["score"] > .5


def test_says_step_closer_or_back():
    import cv2
    f = wall()
    before = view(f, 0, 0)
    big = cv2.resize(f, None, fx=1.15, fy=1.15)            # stepped closer: everything 15 % bigger
    cx, cy = int((50 + LW / 2) * 1.15), int((70 + LH / 2) * 1.15)
    closer = big[cy - LH // 2:cy - LH // 2 + LH, cx - LW // 2:cx - LW // 2 + LW]
    small = cv2.resize(f, None, fx=1 / 1.15, fy=1 / 1.15)  # stepped back
    cx, cy = int((50 + LW / 2) / 1.15), int((70 + LH / 2) / 1.15)
    back = small[cy - LH // 2:cy - LH // 2 + LH, cx - LW // 2:cx - LW // 2 + LW]
    out = run([(closer, before), (back, before)])
    assert out[0]["hint"]["text"] == "Step back a little" and out[0]["hint"]["code"] == "back"
    assert out[1]["hint"]["text"] == "Step a little closer" and out[1]["hint"]["code"] == "closer"


def test_unrelated_view_asks_to_find_the_spot():
    a, b = view(wall(1), 0, 0), view(wall(7), 0, 0)
    rng = np.random.default_rng(3)
    sky = cv2.resize(rng.random((6, 4)).astype(np.float32), (LW, LH)) * 30 + 180
    out = run([(sky, b)])[0]
    assert not out["hint"]["ok"] and out["hint"]["text"].startswith("Find")


def test_hint_needs_to_repeat_before_it_changes():
    js = f"""
    import {{ settle }} from '{ROOT}/web/lib/lineup.ts';
    const A = {{ text: "Aim a little left", ok: false }}, B = {{ text: "Lined up — hold it there", ok: true }};
    let st = {{ shown: null, pending: null }}; const seen = [];
    for (const h of [A, B, A, B, B, B, A, B]) {{ st = settle(st.shown, st.pending, h); seen.push(st.shown.ok ? 1 : 0); }}
    console.log(JSON.stringify(seen));
    """
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                       capture_output=True, text=True, check=True, cwd=ROOT)
    assert json.loads(r.stdout) == [0, 0, 0, 0, 1, 1, 1, 1]      # one-off flips never show


def test_the_guide_travels_in_the_take_name():
    """What the guide said at record time is kept in the File name (the File is what lib/keep.ts stores)."""
    js = f"""
    import {{ guideName, guideOf }} from '{ROOT}/web/lib/lineup.ts';
    console.log(JSON.stringify([guideOf(guideName('after', 'mp4', 'back')), guideOf(guideName('after', 'webm', 'ok')),
      guideOf(guideName('before', 'mp4', null)), guideOf('after-1.guide-evil.mp4'), guideOf('IMG_0001.MOV'),
      guideName('after', 'mp4', 'back').endsWith('.guide-back.mp4')]));
    """
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                       capture_output=True, text=True, check=True, cwd=ROOT)
    assert json.loads(r.stdout) == ["back", "ok", None, None, None, True]


def siding(seed=2, board=4):
    """Lap siding at phone-preview size: a board edge every 4-5 px (one pixel wide), a window and a downpipe."""
    rng = np.random.default_rng(seed)
    f = np.full((240, 160), 150, np.float32) + cv2.resize(rng.random((8, 6)).astype(np.float32), (160, 240)) * 30
    y = 0
    while y < 240:
        f[y] -= 45                                           # the shadow line under each board
        y += board + int(rng.integers(0, 2))
    f[60:100, 70:96] = 60                                    # a window
    f[:, 130:133] = 200                                      # a downpipe
    return f


def test_lined_up_on_siding_says_lined_up():
    # run 75: the coarse search never tried "no shift" (every 2nd offset from -11 / -13), and on lap siding the
    # pixel-wide board edges only match at the exact offset: a crew standing where the before was taken was told
    # "Aim a little left" (4 of 4 real same-spot siding pairs on the bank, and 68 / 770 guide hints wrong on 14 bank
    # photos; 4 / 770 after, all "closer" at 3 % too far)
    f = siding()
    before = view(f, 0, 0)
    same, brighter = run([(before, before), (before * 1.1 + 8, before)])
    for o in (same, brighter):
        assert o["hint"]["code"] == "ok" and o["dx"] == 0 and o["dy"] == 0, o


def test_siding_says_the_right_way_one_board_off():
    f = siding()
    before = view(f, 0, 0)
    cases = {"right": view(f, -3, -3), "left": view(f, 5, 0), "lower": view(f, 0, -6), "higher": view(f, 0, 7)}
    out = dict(zip(cases, run([(a, before) for a in cases.values()])))
    for want, o in out.items():
        assert o["hint"]["code"] == want, (want, o)


def test_coarse_grid_holds_no_shift_and_both_ends():
    js = f"import {{ coarse }} from '{ROOT}/web/lib/lineup.ts'; console.log(JSON.stringify([coarse(11), coarse(13), coarse(1)]))"
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                       capture_output=True, text=True, check=True, cwd=ROOT)
    for g, r_ in zip(json.loads(r.stdout), (11, 13, 1)):
        assert 0 in g and min(g) == -r_ and max(g) == r_ and g == sorted(set(g))
        assert max(b - a for a, b in zip(g, g[1:])) <= 3        # the 3x3 refinement reaches every offset between


def tips(cases):
    js = f"""
    import {{ lineup, tip }} from '{ROOT}/web/lib/lineup.ts';
    import {{ readFileSync }} from 'node:fs';
    const pairs = JSON.parse(readFileSync(0, 'utf8'));
    console.log(JSON.stringify(pairs.map(([a, b]) => {{
      const l = Float32Array.from(a), r = Float32Array.from(b); return tip(lineup(l, r), l, r); }})));
    """
    arg = json.dumps([[a.ravel().round(1).tolist(), b.ravel().round(1).tolist()] for a, b in cases])
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", js],
                       input=arg, capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(r.stdout)


def test_lined_up_but_darker_than_the_before_says_so():
    # run 75: the renderer's dark-after hint (match.dim_after) only speaks once the reel is made, when the light has
    # gone; the same rule now runs live once the view is lined up. On the bank: no honest after fires, 27 / 29 afters
    # at 60 % exposure do (the two misses: stucco, whose dirty before is itself darker than the clean after)
    f = siding()
    before = view(f, 0, 0) + 40                                           # a sunny before, white trim ~250
    same, dusk, brighter, off = tips([(before, before), (before * .6, before), (np.minimum(before * 1.1, 255), before),
                                      (view(f, 6, 0) * .6 + 24, before)])
    assert same["ok"] and same["code"] == "ok" and not same.get("dark")
    assert not dusk["ok"] and dusk["code"] == "ok" and dusk["dark"] and "darker than the before" in dusk["text"]
    assert brighter["ok"]                                                 # a brighter after is what a clean looks like
    assert off["code"] == "left" and not off.get("dark")                  # aiming comes first


def turned(f, deg, ox=0, oy=0, k=4):
    """The view with the phone rolled: the wall turned by deg (anticlockwise on screen, as cv2 counts) about the view's
    centre, drawn at k x and averaged down (as the camera and lineup.grey do: a turned one-pixel board edge aliases)."""
    big = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST)
    cx, cy = (50 + ox + LW / 2) * k, (70 + oy + LH / 2) * k
    big = cv2.warpAffine(big, cv2.getRotationMatrix2D((cx, cy), deg, 1), (big.shape[1], big.shape[0]),
                         flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    crop = big[int(cy - LH * k / 2):int(cy + LH * k / 2), int(cx - LW * k / 2):int(cx + LW * k / 2)]
    return cv2.resize(crop, (LW, LH), interpolation=cv2.INTER_AREA).astype(np.float32)


def test_a_phone_rolled_against_the_before_is_told_which_way_to_tilt():
    # run 75: rolled 3-5 degrees, the guide aimed the crew left / right on boards (the edges only met at a slant);
    # now the edge directions suggest a turn, kept when the view lines up clearly better with it
    f = siding(board=7)                                  # a nearer wall: boards 7-8 px apart in the preview
    before = turned(f, 0)
    out = run([(turned(f, 4.5), before), (turned(f, -4.5), before), (turned(f, 1), before), (turned(f, 0, -6, 0), before)])
    assert out[0]["hint"]["code"] == "tiltleft" and out[0]["roll"] < -3, out[0]      # scene anticlockwise: top leans right
    assert out[1]["hint"]["code"] == "tiltright" and out[1]["roll"] > 3, out[1]
    assert out[2]["hint"]["code"] == "ok"                                              # a degree is nothing to fix
    assert out[3]["hint"]["code"] == "right" and not out[3]["roll"]
