"""Focus + calm-zone: close-ups land on the clean-up, text sits off the subject."""
import json, os, subprocess, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import focus  # noqa: E402

W, H = 1080, 1920


def wall(seed=0):
    r = np.random.default_rng(seed)
    img = np.full((H, W, 3), 150, np.float32) + r.normal(0, 6, (H, W, 1))
    img[(np.arange(H) % 60) < 4] *= .6                      # board joints
    return np.clip(img, 0, 255).astype(np.uint8)


def test_change_points_find_the_cleaned_patch():
    b = wall()
    a = b.copy()
    a[1000:1300, 650:950] = np.clip(a[1000:1300, 650:950].astype(int) + 70, 0, 255)   # cleaned patch
    pts = focus.change_points(b, a)
    assert pts, "a clear clean-up must yield a focus point"
    fx, fy = pts[0]["fx"], pts[0]["fy"]
    assert abs(fx * W - 800) < 160 and abs(fy * H - 1150) < 260


def test_change_points_empty_when_nothing_changed():
    b = wall()
    assert focus.change_points(b, b.copy()) == []


def test_change_points_ignore_global_exposure_shift():
    b = wall()
    a = np.clip(b.astype(int) + 25, 0, 255).astype(np.uint8)       # phone exposed brighter, nothing cleaned
    a[300:600, 100:400] = np.clip(a[300:600, 100:400].astype(int) + 60, 0, 255)
    pts = focus.change_points(b, a, n=1)
    assert pts and pts[0]["fy"] < .45                        # the patch, not the whole frame


def test_busy_profile_peaks_on_a_window_and_is_flat_on_a_plain_wall():
    plain = focus.busy_profile(wall())
    assert max(plain) / min(plain) < 1.5
    img = wall()
    img[350:750, 300:780] = (60, 75, 90)                     # dark window with frame
    img[540:560, 300:780] = 235
    p = np.array(focus.busy_profile(img))
    top = p[4:9].mean()                                      # rows ~320-720
    low = p[13:17].mean()                                    # rows ~1040-1360
    assert top > 1.4 * low


def test_to_render_space_matches_size_and_zoom():
    img = wall()
    out = focus.to_render_space(img, np.eye(2, 3, dtype=np.float32), 1.2)
    assert out.shape == img.shape


def layout(tpl, params):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
      const r = await p.evaluate(() => {
        seek(1.5); const hook = document.getElementById('hook').getBoundingClientRect();
        const plans = [14.2, 15.0, 16.2].map(t => { seek(t); return window.__plan.layers; });
        return { zone: window.HOOK_ZONE, hookTop: hook.top, plans };
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
    out = subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


def band(lo, hi, n=24):
    p = np.full(n, .5)
    p[lo:hi] = 2.0
    return list(p / p.sum())


@pytest.mark.parametrize("tpl", ["driveway", "house-wash", "roof", "windows", "deck"])
def test_hook_moves_off_a_busy_top(tpl):
    r = layout(tpl, {"busy": {"before": band(3, 9), "after": band(3, 9)}})
    assert r["zone"] == 1 and r["hookTop"] > 1920 * .5
    r = layout(tpl, {"busy": {"before": band(12, 18), "after": band(12, 18)}})
    assert r["zone"] == 0 and r["hookTop"] < 1920 * .3
    assert layout(tpl, {})["zone"] == 0                      # no data: designed default


def test_house_wash_close_ups_follow_focus():
    f = [{"fx": .7, "fy": .6, "score": 9}, {"fx": .3, "fy": .4, "score": 7}]
    plans = layout("house-wash", {"aligned": True, "focus": f})["plans"]
    first, mid, second = plans
    # close-up 1: before + the rinse running down through it, both aimed at focus point 1
    assert [l["src"] for l in mid] == ["before", "after"] and "vmask" in mid[1] and mid[1]["ragged"]["amp"] > 0
    assert all(abs(l["fx"] - .7) < 1e-6 and abs(l["fy"] - .6) < 1e-6 for l in mid)
    assert second[-1]["fx"] == .3 and second[-1]["fy"] == .4
    # no focus data -> designed fallback, single after layer
    plans = layout("house-wash", {"aligned": True})["plans"]
    assert len(plans[1]) == 1 and plans[1][0]["src"] == "after"


def roof_plans(params, ts):
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.addInitScript(x => { window.PARAMS = x; }, params);
      await p.goto('file://' + tpl);
      const r = await p.evaluate(ts => ts.map(t => { seek(t); return window.__plan.layers; }), ts);
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    arg = json.dumps([f"{ROOT}/templates/roof/index.html", params, ts])
    return json.loads(subprocess.run(["node", "-e", js, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)


def test_roof_rinse_wipes_ridge_to_gutter():
    a, b, c = roof_plans({"aligned": True}, [8.9, 9.6, 12.0])
    assert a[-1]["vmask"][1] < b[-1]["vmask"][1]            # wipe edge moves down the roof (over the hook's held lane)
    assert "vmask" not in c[1] and c[1]["src"] == "after"   # settled on the clean roof
    (cf,) = roof_plans({"aligned": False}, [9.6])
    assert len(cf) == 1 and "vmask" not in cf[0] and "alpha" not in cf[0]   # no alignment: one shot at a time, never a broken wipe


def test_roof_close_up_follows_focus():
    (p,) = roof_plans({"aligned": True, "focus": [{"fx": .25, "fy": .55, "score": 9}]}, [13.6])
    assert [l["src"] for l in p] == ["before", "after"]
    assert all(l["fx"] == .25 and l["fy"] == .55 for l in p)


def test_vertical_mask_in_compositor():
    import render as R
    class C:
        def frame(self, t): return np.full((R.H, R.W, 3), 200, np.uint8)
    img, a = R.render_layer({"src": "x", "vmask": [-1, .5], "feather": 2}, {"x": C()})
    col = a[:, 0, 0]
    assert col[100] == 1 and col[-100] == 0 and abs(col[R.H // 2]) - .5 < .3


def test_close_up_framing_does_not_slice_through_a_window():
    """The cleaned patch sits just under a window. The most-change view would cut the window in half at its
    top edge; the chosen view keeps the window either whole or out of the crop."""
    b = wall()
    b[1000:1500, 150:930] = np.clip(b[1000:1500, 150:930].astype(int) - 45, 0, 255)       # grime
    a = b.copy()
    a[1000:1500, 150:930] = np.clip(a[1000:1500, 150:930].astype(int) + 45, 0, 255)       # cleaned
    for img in (a, b):
        img[620:1060, 300:780] = (40, 48, 60)                                              # window, both frames
    zoom_end = 1.75
    vw, vh = W / zoom_end, H / zoom_end
    p = focus.change_points(b, a, n=1)[0]
    x0, x1 = p["fx"] * W - vw / 2, p["fx"] * W + vw / 2
    y0, y1 = p["fy"] * H - vh / 2, p["fy"] * H + vh / 2
    cuts_h = (x0 < 780 and x1 > 300) and (300 < x0 < 780 or 300 < x1 < 780)
    cuts_v = (y0 < 1060 and y1 > 620) and (620 < y0 < 1060 or 620 < y1 < 1060)
    inside = x0 <= 300 and x1 >= 780 and y0 <= 620 and y1 >= 1060
    overlaps = x0 < 780 and x1 > 300 and y0 < 1060 and y1 > 620
    assert inside or not overlaps or not (cuts_h or cuts_v), (p, (x0, y0, x1, y1))
    assert 1000 - 80 < p["fy"] * H < 1500 + 80                                              # still on the clean-up


def proof_view(p, zoom=focus.PROOF_ZOOM):
    vw, vh = W / zoom, H * focus.PROOF_H / zoom
    return p["fx"] * W - vw / 2, p["fy"] * H - vh / 2, vw, vh


def test_proof_point_straddles_the_clean_up():
    """The end card's proof is split down the middle (before | after): both halves must hold the clean-up."""
    b = wall()
    a = b.copy()
    a[900:1400, 0:700] = np.clip(a[900:1400, 0:700].astype(int) + 70, 0, 255)    # cleaned: the left part of the wall
    p = focus.proof_point(b, a)
    x, y, vw, vh = proof_view(p)
    assert p and x + vw / 2 < 700 - 40               # the divider sits inside the cleaned area, not on its edge
    assert y >= 900 - 60 and y + vh <= 1400 + 60


def test_proof_point_does_not_slice_a_window():
    b = wall(1)
    b[700:1000, 300:780] = 40                         # a window, dark in both visits
    a = b.copy()
    sl = (slice(500, 1500), slice(0, W))
    a[sl] = np.clip(a[sl].astype(int) + 60, 0, 255)
    a[700:1000, 300:780] = 40
    p = focus.proof_point(b, a)
    x, y, vw, vh = proof_view(p)
    inside = y <= 700 and y + vh >= 1000
    clear = y + vh <= 700 + 10 or y >= 1000 - 10
    assert inside or clear, (p, y, y + vh)


def test_proof_point_none_when_nothing_changed():
    b = wall()
    assert focus.proof_point(b, b.copy()) is None


def test_proof_divider_does_not_run_along_a_bar():
    """The before|after divider must not sit on (or right next to) a vertical mullion: it reads as a double line."""
    b = wall(2)
    a = b.copy()
    sl = (slice(400, 1600), slice(0, W))
    a[sl] = np.clip(a[sl].astype(int) + 60, 0, 255)
    for img in (a, b):
        img[:, 520:560] = 245                         # a white vertical bar down the middle, in both visits
    p = focus.proof_point(b, a)
    assert p and abs(p["fx"] * W - 540) > 60, p


def test_card_framing_keeps_a_window_whole_or_out():
    a = wall(4)
    a[620:900, 250:800] = 40                          # a window
    p = focus.card_framing(a)
    x, y, vw, vh = proof_view(p)
    assert (y <= 620 and y + vh >= 900) or y + vh <= 630 or y >= 890, (p, y, y + vh)


def test_card_framing_prefers_a_whole_window_to_blank_wall():
    a = wall(5)
    a[900:1150, 300:780] = 40                         # a window that fits inside the card's view
    p = focus.card_framing(a)
    x, y, vw, vh = proof_view(p)
    assert y <= 900 and y + vh >= 1150, (p, y, y + vh)


def test_unaligned_close_ups_avoid_blown_out_and_blank_areas():
    """Real footage of a white wall in sun: half the frame clips to flat white. Close-ups of unaligned footage aim
    at well-exposed detail instead of fixed coordinates."""
    import cv2
    rng = np.random.default_rng(4)
    img = np.full((1920, 1080, 3), 255, np.uint8)                       # left: blown out
    tex = (cv2.resize(rng.random((96, 27)).astype(np.float32), (540, 1920)) * 120 + 60).astype(np.uint8)
    img[:, 540:] = tex[..., None]                                        # right: textured, well exposed
    pts = focus.detail_points(img)
    assert pts and all(p["fx"] > .55 for p in pts)
    assert focus.detail_points(np.full((1920, 1080, 3), 255, np.uint8)) == []   # nothing worth a close-up


def test_unaligned_close_ups_skip_plants():
    """Real driveway photos: the shrubs are the most detailed thing in frame; the close-up belongs on the concrete."""
    import cv2
    rng = np.random.default_rng(6)
    img = (cv2.resize(rng.random((96, 54)).astype(np.float32), (1080, 1920)) * 30 + 150).astype(np.uint8)
    img = np.repeat(img[..., None], 3, 2)                                  # grey concrete with some grain
    leaves = (rng.random((1920, 540)) * 140).astype(np.uint8)
    img[:, :540] = np.stack([leaves // 3, 60 + leaves, leaves // 4], -1)     # busy green hedge on the left
    pts = focus.detail_points(img)
    assert pts and all(p["fx"] > .5 for p in pts)


def test_card_framing_keeps_a_frame_filling_subject_over_shaded_lawn():
    """Real fence pair: white panels + posts fill the top half (every card-sized view slices a post), shaded lawn
    (barely green: Lab a 122, b 143) the bottom. The after half of the end card framed the lawn."""
    import numpy as np, focus
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[:420] = (60, 70, 60)                                          # trees
    img[420:1150] = (225, 228, 230)                                   # vinyl fence
    for x in range(40, 1080, 170):
        img[380:1150, x:x + 34] = (245, 246, 248)                     # posts
        img[380:400, x - 6:x + 40] = (120, 120, 120)                  # post caps' shadow line
    for y in range(470, 560, 30):
        img[y:y + 10, :] = (150, 150, 150)                            # lattice band
    img[1150:] = (52, 58, 32)                                         # lawn in shade
    rng = np.random.default_rng(0)
    img[1150:] = np.clip(img[1150:].astype(int) + rng.integers(-12, 12, img[1150:].shape), 0, 255).astype(np.uint8)
    f = focus.card_framing(img, focus.PROOF_ZOOM, view_w=.5, shade=True)
    assert f["fy"] < .6, f


def test_ground_card_framing_aims_at_the_walkway_not_the_house_behind_it():
    """Real walkway pair: the after tile showed shrubs and a front door (objects reward 'a house'); for driveway /
    deck the job is the surface itself."""
    import numpy as np, focus
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[:500] = (200, 200, 205); img[150:420, 600:760] = (60, 80, 120)       # house wall + a door
    img[500:] = (70, 60, 50)                                                   # dark beds
    img[350:900, 100:500] = (40, 90, 40)                                       # shrubs
    for y in range(500, 1920):                                                 # the walkway widening toward us
        w = 120 + (y - 500) * .35
        img[y, int(400 - w / 2):int(400 + w / 2)] = (185, 185, 180)
    img[1100:, 750:] = (60, 120, 40)                                           # lawn
    f = focus.card_framing(img, focus.PROOF_ZOOM, view_w=.5, shade=True, ground=True)
    assert f["fy"] > .5 and abs(f["fx"] - .4) < .15, f


def test_edge_cut_reads_the_last_row_inside_a_view_flush_with_the_frame():
    """Off by one: the bottom/right borders were read one past the view, outside the frame (0) for a view flush with
    the bottom or right edge, so those views looked like they sliced nothing there and won (real fence: both
    end-card tiles slid down onto the lawn; 6 of 9 real before tiles sat flush on the bottom)."""
    import numpy as np, focus
    obj = np.zeros((focus.SH, focus.SW), np.float32)
    obj[-1, :] = 1                                              # something along the frame's very last row
    obj[:, -1] = 1                                              # and its last column
    vw, vh = 60, 80
    cut = focus.edge_cut(obj, vw, vh)
    y, x = focus.SH - vh // 2, focus.SW // 2                    # bottom border = the frame's last row
    assert cut[y, x] > .2, cut[y, x]
    y, x = focus.SH // 2, focus.SW - vw // 2                    # right border = the frame's last column
    assert cut[y, x] > .2, cut[y, x]


def test_fits_drops_a_surface_bigger_than_the_view_and_keeps_a_window():
    """A white fence across the whole shot is the subject: an edge through it slices nothing. A window the view could
    hold whole still counts."""
    import numpy as np, focus
    obj = np.zeros((focus.SH, focus.SW), np.float32)
    obj[100:350, :] = 1                                         # frame-wide panel, taller than the view
    obj[30:60, 100:140] = 1                                     # a window
    f = focus.fits(obj, 120, 140)
    assert f[200, 50:220].max() < .05
    assert f[45, 120] > .9


def test_card_framing_of_a_frame_filling_fence_shows_the_fence_not_the_lawn_edge():
    """Real fence after: white panels fill the frame's width over the middle; every view through them used to count
    as slicing, so the tile hugged the panel's bottom edge with the lawn under it (~45 % lawn)."""
    import numpy as np, focus
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[:330] = (70, 72, 70)                                          # grey trees
    img[330:440] = (205, 195, 160)                                    # house behind
    img[440:1150] = (232, 234, 236)                                   # vinyl fence, wider than the frame
    for y in range(470, 560, 30):
        img[y:y + 12, :] = (150, 150, 150)                            # lattice band
    for x in range(80, 1080, 300):
        img[440:1150, x:x + 40] = (245, 246, 248)                     # posts
        img[1100:1150, x - 10:x + 50] = (200, 200, 200)               # post feet
    img[1150:] = (52, 58, 32)                                         # lawn in shade
    f = focus.card_framing(img, focus.PROOF_ZOOM, view_w=.5, shade=True)
    vh = focus.PROOF_H / focus.PROOF_ZOOM
    # the tile sits on the fence: not in the lawn, not up in the trees/house (was: top-right corner, flush)
    assert f["fy"] + vh / 2 < 1150 / 1920 + .02 and f["fy"] - vh / 2 > 330 / 1920, f


def test_matched_y_follows_a_step_lower_and_near_fy_pulls_the_before_tile():
    """The side-by-side tiles should show the same thing. A before shot a step lower (content sits higher in the
    frame) maps the after tile's height up; unrelated views give None (own framing)."""
    import numpy as np, cv2, focus
    rng = np.random.default_rng(3)
    base = (rng.random((1100, 600)) * 255).astype(np.uint8)
    base = cv2.GaussianBlur(base, (0, 0), 6)
    base = cv2.normalize(base, None, 0, 255, cv2.NORM_MINMAX)
    tex = cv2.cvtColor(cv2.resize(base, (1200, 2200)), cv2.COLOR_GRAY2RGB)
    after = cv2.resize(tex[100:2020, 60:1140], (1080, 1920))
    before = cv2.resize(tex[250:2170, 60:1140], (1080, 1920))     # the same wall, the camera 150 px lower
    y = focus.matched_y(before, after, .5)
    assert y is not None and abs(y - (.5 - 150 / 1920)) < .03, y
    other = cv2.resize(cv2.flip(tex, -1)[100:2020, 60:1140], (1080, 1920))
    assert focus.matched_y(other, after, .5) is None
    flat = np.full((1920, 1080, 3), 200, np.uint8)
    lo = focus.card_framing(flat, 1.12, view_w=1, view_h=.6455, near_fy=.62)
    hi = focus.card_framing(flat, 1.12, view_w=1, view_h=.6455, near_fy=.32)
    assert lo["fy"] > hi["fy"] + .2, (lo, hi)


def test_landing_view_stays_inside_the_tile_it_widens_into():
    """Side-by-side card: it lands on the after alone, then widens into the after tile. The real fence landing sat
    .17 of the frame right of the tile (picture that then slid away, lattice sliced ~1 s). `inside` keeps the
    landing centred within the tile's view, even when a whole window elsewhere would score better."""
    a = wall(5)
    a[900:1150, 620:1040] = 40                        # a window the card alone would frame, right of the tile
    free = focus.card_framing(a)
    tile = (.4, .45, 1 / 1.3, focus.TILE_H / 1.3)
    p = focus.card_framing(a, inside=tile)
    lw, lh = 1 / focus.PROOF_ZOOM, focus.PROOF_H / focus.PROOF_ZOOM
    assert abs(p["fx"] - tile[0]) <= max(0, (tile[2] - lw) / 2) + .025, (p, free)
    assert abs(p["fy"] - tile[1]) <= max(0, (tile[3] - lh) / 2) + .025, (p, free)
    # a tile hugging the frame edge the landing can't reach: the nearest view, not an arbitrary one
    q = focus.card_framing(a, inside=(.5, .02, .77, .1))
    assert q["fy"] < .2, q


def test_card_framing_shows_the_crew_whole_or_not_at_all(monkeypatch):
    """Real windows pair (run 55): the washer hangs in the middle of both visits and every end-card tile has to hold part
    of him; framed by edges alone both tiles showed his legs and the bucket, no head. A tile now keeps his head in (or
    him out): head + torso at work reads as a crew, legs under a card edge read as a mistake."""
    import people
    tile_h = focus.TILE_H / focus.TILE_ZOOM
    a = wall(6)
    for man in ((.6, .2, .0, .66, .41),               # his upper body (the real after's best box): it fits out of view
                (.6, .2, .0, .72, .78)):              # all of him (taller than the free space): his head stays in
        monkeypatch.setattr(people, "people", lambda img, min_score=.5, min_area=.01, m=man: [m])
        p = focus.card_framing(a, focus.TILE_ZOOM, view_w=1, view_h=focus.TILE_H)
        top, bottom = p["fy"] - tile_h / 2, p["fy"] + tile_h / 2
        head_bottom = man[2] + people.HEAD_SHARE * (man[4] - man[2])
        whole_head = top <= man[2] + .02 and bottom >= head_bottom
        out = top >= man[4] - .02
        assert whole_head or out, (man, p, top, bottom)
        assert not (top > man[2] + .02 and top < man[4] - .02), (man, p)     # never legs under a head cut off
    monkeypatch.setattr(people, "people", lambda img, min_score=.5, min_area=.01: [(.6, .2, .0, .72, .78)])
    p = focus.card_framing(a, focus.TILE_ZOOM, view_w=1, view_h=focus.TILE_H)
    # with nobody there, the same wall frames lower (near the middle), on his legs: what the real card did
    monkeypatch.setattr(people, "people", lambda img, min_score=.5, min_area=.01: [])
    q = focus.card_framing(a, focus.TILE_ZOOM, view_w=1, view_h=focus.TILE_H)
    assert q["fy"] > p["fy"] + .1, (p, q)


def test_people_cut_halved_face_costs_most():
    import people
    found = [(.9, .4, .3, .6, .7)]                     # a person in the middle, head .30-.46
    c = focus.people_cut(None, focus.SW * .5, focus.SH * .5, boxes=found)
    at = lambda fx, fy: float(c[min(int(fy * focus.SH), focus.SH - 1), int(fx * focus.SW)])
    out, whole, halved, headless = at(.95, .5), at(.5, .5), at(.5, .63), at(.5, .75)
    assert out == 0 and whole < .3, (out, whole)
    assert halved > .8 and headless > .6, (halved, headless)
    assert focus.people_cut(None, 10, 10, boxes=[]) is None
