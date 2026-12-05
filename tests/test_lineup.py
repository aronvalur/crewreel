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


def test_unrelated_view_asks_to_find_the_spot():
    a, b = view(wall(1), 0, 0), view(wall(7), 0, 0)
    rng = np.random.default_rng(3)
    sky = cv2.resize(rng.random((6, 4)).astype(np.float32), (LW, LH)) * 30 + 180
    out = run([(sky, b)])[0]
    assert not out["hint"]["ok"] and out["hint"]["text"].startswith("Find")
