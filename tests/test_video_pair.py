"""Cleaned in place, from clips (run 43): two handheld landscape clips from the same spot are locked, registered as whole
pictures and baked into one card; unregistered clips shown as cards are at least locked to their first frame."""
import os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "render"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")]
import align, ingest, realbank, render  # noqa: E402
from test_registered import wall, play, TPLS  # noqa: E402


def film(im, path, size=(1280, 720), seed=4, secs=4, walk=.03, pan=0.0, later=None):
    """im re-filmed by a hand-held phone: drift, tremor, a step forward (walk), a deliberate sideways pan (share of width).
    later: the scene from half-way through (someone walked in)."""
    W, H = size
    h, w = im.shape[:2]
    g = max(W / w, H / h) * 1.1
    frames = []
    n = int(secs * 30)
    for i, (a, b, c, z) in enumerate(zip(*realbank.shake(n, seed, 1.0, walk))):
        f = W * .78
        K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
        P = np.array([[g, 0, W / 2 - g * w / 2 - pan * W * i / n], [0, g, H / 2 - g * h / 2], [0, 0, 1.0]])
        R = cv2.Rodrigues(np.array([b, a, 0.0]))[0] @ cv2.Rodrigues(np.array([0, 0, c]))[0]
        frames.append(cv2.warpPerspective(im if later is None or i < n // 2 else later, K @ np.diag([z, z, 1]) @ R @ np.linalg.inv(K) @ P, size, flags=cv2.INTER_LINEAR,
                                          borderMode=cv2.BORDER_REFLECT))
    ingest.encode(frames, str(path), size=size)


def ingested(tmp, **ims):
    rep = {}
    for n, kw in ims.items():
        src, out = str(tmp / f"{n}_src.mp4"), str(tmp / f"{n}.mp4")
        film(path=src, **kw)
        rep[n] = ingest.ingest(src, out, max_seconds=30, fixed_x=.5)
        rep[n].update(src=src, mezz=out)
    return rep


def off(a, b):
    g = lambda x: cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (0, 0), 1.5).astype(np.float64)
    a, b = g(a), g(b)
    return max(float(np.hypot(*cv2.phaseCorrelate(a[s], b[s], cv2.createHanningWindow(a[s].shape[::-1], cv2.CV_64F))[0]))
               for s in ((slice(None), slice(0, a.shape[1] // 2)), (slice(None), slice(a.shape[1] // 2, None))))


def read(r, ts):
    c = render.Clip(r["wide"], 30, size=r["wide_size"])
    out = [c.frame(t).copy() for t in ts]
    c.proc.kill()
    return out


def test_same_spot_clips_are_registered_and_stay_so(tmp_path):
    rep = ingested(tmp_path, before=dict(im=wall(), seed=4), after=dict(im=wall(dirt=False), seed=21))
    reg = render.register_pair(rep, {})
    assert reg and reg["video"] and rep["before"]["wide_size"] == rep["after"]["wide_size"]
    ts = (0, 1.5, 3, 3.8)
    b, a = read(rep["before"], ts), read(rep["after"], ts)
    assert max(off(x, y) for x, y in zip(b, a)) < 3.0            # the wipe's edge never breaks a window frame
    # (1.3 px here, 2.05 on the CI runner's ffmpeg / OpenCV build; the rigid lock it replaced read 5 to > 100)
    assert max(off(a[0], y) for y in a[1:]) < 2.0                # and the picture stands still
    assert b[0].shape[:2] == tuple(rep["before"]["wide_size"][::-1])
    assert render.wide_first_frame(rep["before"]).shape == b[0].shape


def test_other_wall_or_a_pan_is_not_registered(tmp_path):
    rep = ingested(tmp_path, before=dict(im=wall()), after=dict(im=wall(dirt=False, seed=11)[:, ::-1], seed=21))
    assert render.register_pair(rep, {}) is None
    assert render.lock_wide(rep["after"]) is not None            # two cards, each standing still
    f = read(rep["after"], (0, 2, 3.8))
    assert max(off(f[0], y) for y in f[1:]) < 2.0
    rep = ingested(tmp_path, after=dict(im=wall(1400, 560), pan=.35))
    assert render.lock_wide(rep["after"]) is None and not rep["after"].get("wide")     # a real pan is left alone


def test_photos_never_wait_for_a_lock():
    assert render.lock_wide(dict(kind="image", wide="x.png")) is None


def test_tall_card_only_when_the_pixels_are_there():
    big = lambda d: cv2.resize(wall(dirt=d), (1920, 1195), interpolation=cv2.INTER_CUBIC)
    r = align.register_wide(big(True), big(False), tall=render.TALL_CARD)
    assert abs(r["before"].shape[1] / r["before"].shape[0] - render.TALL_CARD[0]) < .02 and r["px"] >= render.TALL_CARD[1]
    assert all(0 < v < 1 for v in r["mid"])
    s = align.register_wide(wall(), wall(dirt=False), tall=render.TALL_CARD)
    assert s["before"].shape[1] / s["before"].shape[0] > 1.4       # a web-size photo would be blown up


@pytest.mark.parametrize("tpl", TPLS)
def test_tall_card_keeps_its_text_and_the_app_ui_clear(tpl):
    long = {"hook": "Eight years of black algae on the north side.\n*Gone* by lunch", "result": "Wonderful white walls,\nwow. Wow."}
    for extra in ({}, long, dict(long, frame="feed")):
        r = play(tpl, noProcess=True, registered={"aspect": 1.18, "mid": [.3, .8]}, **extra)
        for f in r["out"]:
            wide = [l for l in f["L"] if l["src"].endswith("@wide") and l["box"][2] > 500]
            if f["t"] >= r["end"] or not wide:
                continue
            x, y, w, h = wide[0]["box"]
            assert h > 800 and y + h <= 1500, (tpl, wide[0]["box"])
            for k in ("hook", "big"):
                if f[k] and f[k]["o"] > .05:
                    assert f[k]["r"][3] <= y - 16 and f[k]["r"][1] >= 240, (tpl, k, f["t"], f[k]["r"])
        last = r["out"][-1]["L"]
        assert {(l["fx"], l["fy"]) for l in last} == {(.3, .8)}       # the proof card keeps what was dirty


def test_upright_clips_with_a_step_forward_stay_lined_up(tmp_path):
    """The Film button's own footage: upright, aligned on frame 0. Drift + roll alone left the siding's courses broken at the
    wipe's edge after a few seconds of a slow step forward (agreement .41 -> .24)."""
    import stabilize
    big = lambda d: cv2.resize(wall(dirt=d), (3600, 2240), interpolation=cv2.INTER_CUBIC)[:, 1500:3000]
    fr = {}
    for n, d, seed in (("before", True, 4), ("after", False, 21)):
        film(big(d), tmp_path / f"{n}.mp4", size=(1080, 1920), seed=seed, walk=.04)
    f0 = [render.first_frame(str(tmp_path / f"{n}.mp4")) for n in ("before", "after")]
    al = align.plan_alignment(*f0)
    assert al["ok"]
    for n in ("before", "after"):
        S = stabilize.track(str(tmp_path / f"{n}.mp4"), 4)
        z = max(align.crop_zoom_for(stabilize.compose(al[n], s), 1080, 1920) for s in S[::5])
        assert z < 1.15
        c = render.Clip(str(tmp_path / f"{n}.mp4"), 30, warp=al[n], zoom=1.13, stab=S)
        fr[n] = [cv2.cvtColor(cv2.resize(c.frame(t), (540, 960), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for t in (0, 1.5, 3, 3.8)]
        c.proc.kill()
    fits = [align.wide_fit(b, a, 3, 5)[0] for b, a in zip(fr["before"], fr["after"])]
    assert min(fits) > .8 * fits[0], fits


def test_someone_walking_into_a_clip_is_not_cleaned_through(tmp_path):
    """Run 45: a crew member walks into the after clip half-way through. Its first frame lines up with the before, the
    lock holds on the wall, and a wipe would have cut him in two: holds() looks for colour that arrives, frame by frame."""
    from test_registered import _figure
    b, a = wall(), wall(dirt=False)
    for x in (b, a):
        _figure(x, 600, 260, 40, 240, (30, 30, 34), 1)              # his leg, there from the start
    later = a.copy()
    _figure(later, 590, 300, 110, 170, (40, 60, 150), 2)           # then his bucket hangs where the leg was
    _figure(later, 650, 40, 150, 240, (200, 90, 40), 3)            # and he's higher up, in a hi-vis vest
    rep = ingested(tmp_path, before=dict(im=b, seed=4), after=dict(im=a, seed=21, later=later))
    assert render.register_pair(rep, {}) is None
