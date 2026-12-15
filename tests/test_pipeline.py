"""Pipeline tests. Run: pytest -q   (needs ffmpeg, node + playwright, numpy, opencv)"""
import json, os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import align  # noqa: E402
import audio  # noqa: E402


def synthetic_pair(dx=40, dy=-30, ang=1.5):
    rng = np.random.default_rng(0)
    small = rng.random((60, 34)).astype(np.float32)
    base = cv2.resize(small, (1080 * 2, 1920 * 2), interpolation=cv2.INTER_CUBIC)
    base = (np.dstack([base] * 3) * 200 + 30).astype(np.uint8)
    cx, cy = 1080, 1920
    crop = lambda M: cv2.warpAffine(base, M, (1080, 1920))
    Mb = np.float32([[1, 0, -cx / 2], [0, 1, -cy / 2]])
    R = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    R[0, 2] += -cx / 2 + dx
    R[1, 2] += -cy / 2 + dy
    before = crop(Mb)
    after = (crop(R.astype(np.float32)) * .8 + 40).astype(np.uint8)  # 'cleaner' = brighter, lower contrast
    return before, after


def test_align_recovers_offset():
    b, a = synthetic_pair()
    M, score = align.estimate(b, a)
    assert M is not None, score
    warped = cv2.warpAffine(a, M, (1080, 1920))
    g = lambda x: cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)[200:-200, 200:-200].astype(np.float32)
    assert np.corrcoef(g(warped).ravel(), g(b).ravel())[0, 1] > .95


def test_align_rejects_unrelated_frames():
    b, _ = synthetic_pair()
    noise = np.random.default_rng(5).integers(0, 255, b.shape, dtype=np.uint8)
    M, _ = align.estimate(b, noise)
    assert M is None


def test_meet_halfway_composes_to_full_transform():
    M = np.float32([[np.cos(.03), -np.sin(.03), 50], [np.sin(.03), np.cos(.03), -20]])
    Mb, Ma = align.meet_halfway(M)
    full = lambda A: np.vstack([A, [0, 0, 1]])
    np.testing.assert_allclose(np.linalg.inv(full(Mb)) @ full(Ma), full(M), atol=1e-3)


def test_align_takes_up_a_small_viewpoint_change_with_a_gentle_affine():
    """A crew back on site stands a little more square-on: a one-axis stretch no similarity can match (the real
    house-wash pair broke the window frame at the rinse front). The gentle affine lines it up."""
    b, _ = synthetic_pair(0, 0, 0)
    S = np.float32([[1.035, .015, -30], [0, .99, 12]])                      # wider, a touch of shear
    a = (cv2.warpAffine(b, cv2.invertAffineTransform(S), (1080, 1920), borderMode=cv2.BORDER_REFLECT) * .8 + 40).astype(np.uint8)
    M, score = align.estimate(b, a)
    assert M is not None, score
    np.testing.assert_allclose(M[:, :2], S[:, :2], atol=.008)                # stretch + shear recovered
    g = lambda x: cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)[300:-300, 300:-300].astype(np.float32)
    assert np.corrcoef(g(cv2.warpAffine(a, M, (1080, 1920))).ravel(), g(b).ravel())[0, 1] > .95
    Mb, Ma = align.meet_halfway(M)                                          # half each way, still composes
    full = lambda A: np.vstack([A, [0, 0, 1]])
    np.testing.assert_allclose(np.linalg.inv(full(Mb)) @ full(Ma), full(M), atol=1e-3)
    assert not align._gentle(np.float32([[1, .12, 0], [0, 1, 0]]))          # a different view stays rejected


def test_audio_mix_without_vo(tmp_path):
    out = audio.build_mix({"duration": 4, "cuts": [1, 2], "impacts": [2]}, str(tmp_path / "m.wav"), str(tmp_path))
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                             capture_output=True, text=True).stdout)
    assert abs(d - 4) < .05


@pytest.mark.parametrize("tpl,n", [("driveway", 3), ("house-wash", 5), ("roof", 4), ("windows", 4), ("deck", 4)])
def test_template_plan_is_deterministic(tmp_path, tpl, n):
    """Seeking the same t twice must give the same plan; sources must be declared."""
    js = f"""
    const {{ chromium }} = require('playwright');
    (async () => {{
      const b = await chromium.launch(); const p = await b.newPage({{ viewport: {{ width: 1080, height: 1920 }} }});
      await p.goto('file://{ROOT}/templates/{tpl}/index.html');
      const r = await p.evaluate(() => {{
        const out = []; for (const t of [0, 4, 9.5, 10.5, 13, 16, 19.9, 4]) {{ seek(t); out.push(JSON.stringify(window.__plan)); }}
        return {{ plans: out, meta: window.META }};
      }});
      console.log(JSON.stringify(r)); await b.close();
    }})();"""
    # node -e resolves require() from cwd (the repo), so it finds the repo's playwright in CI too
    r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert r["plans"][1] == r["plans"][-1]
    assert len(r["meta"]["sources"]) == n
    for p in r["plans"]:
        for L in json.loads(p)["layers"]:
            assert "color" in L or L["src"] in r["meta"]["sources"]


@pytest.mark.slow
def test_render_two_seconds(tmp_path):
    foot = tmp_path / "foot"
    subprocess.run([sys.executable, f"{ROOT}/scripts/gen_placeholder.py", "pavers", str(foot)], check=True)
    out = tmp_path / "r.mp4"
    subprocess.run([sys.executable, f"{ROOT}/render/render.py", f"{ROOT}/templates/driveway", str(foot), str(out),
                    "--seconds", "2"], check=True)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)],
                                     capture_output=True, text=True).stdout)
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert int(v["nb_frames"]) == 60
    assert any(s["codec_type"] == "audio" for s in info["streams"])


def test_homography_diagnostic_lines_up_a_step_to_the_side():
    """A crew back on site a step to the side: the wall in another perspective (real 'door' pair). The diagnostic
    homography recovers it and the tile gate agrees; a different view stays rejected."""
    rng = np.random.default_rng(1)
    wall = np.full((1920, 1080, 3), 200, np.uint8)
    for _ in range(260):                                                   # siding, a door, fixtures: corners
        x, y = rng.integers(0, 1000), rng.integers(0, 1850)
        w_, h_ = rng.integers(20, 120), rng.integers(10, 80)
        wall[y:y + h_, x:x + w_] = rng.integers(30, 180, 3)
    H = np.array([[1.02, .03, -25], [.01, 1.0, 10], [2e-5, 0, 1]])        # a step to the side
    after = (cv2.warpPerspective(wall, np.linalg.inv(H), (1080, 1920), borderMode=cv2.BORDER_REFLECT) * .85 + 30).astype(np.uint8)
    Hf, tiles, cover = align.estimate_homography(wall, after)
    assert Hf is not None and tiles > .5 and cover > .9
    pts = np.float32([[[200, 300]], [[900, 1700]], [[540, 960]]])
    np.testing.assert_allclose(cv2.perspectiveTransform(pts, Hf), cv2.perspectiveTransform(pts, H), atol=3)
    other = np.full_like(wall, 120); other[::40] = 30                       # stripes: nothing in common
    assert align.estimate_homography(wall, other)[0] is None


def test_unlined_pair_gets_a_reshoot_tip_and_a_made_poster(tmp_path):
    """Visits that can't be lined up cut instead of wiping: the after's report says why and how to get the reveal
    next time (Film + ghost), and render.py writes the before|after poster. A lined-up pair gets neither."""
    foot = tmp_path / "foot"
    subprocess.run([sys.executable, f"{ROOT}/scripts/gen_placeholder.py", "pavers", str(foot)], check=True)

    def run(name):
        out = tmp_path / f"{name}.mp4"
        subprocess.run([sys.executable, f"{ROOT}/render/render.py", f"{ROOT}/templates/driveway", str(foot), str(out),
                        "--seconds", "1"], check=True, capture_output=True)
        rep = json.loads((tmp_path / f"{name}.footage.json").read_text())
        return {w["code"] for w in rep["after"].get("warnings", [])}, (tmp_path / f"{name}.poster.jpg").exists()

    assert run("lined") == (set(), False)
    a = foot / "after.mp4"                                   # an after from somewhere else entirely: mirrored + flipped
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-vf", "hflip,vflip", "-c:v", "libx264",
                    "-crf", "18", "-preset", "veryfast", str(tmp_path / "x.mp4")], check=True)
    os.replace(tmp_path / "x.mp4", a)
    codes, poster = run("cut")
    assert "not_lined_up" in codes and poster


def test_light_profile_reads_ground_brightness_per_band():
    import numpy as np
    import focus
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[960:] = 230                                   # pale concrete in the lower half, dark above
    p = focus.light_profile(img)
    assert len(p) == focus.BINS
    assert max(p[:focus.BINS // 2 - 1]) < .05 and min(p[focus.BINS // 2 + 1:]) > .85


def test_nat_segments_follow_full_frame_process_clips():
    """The spray sound plays where a process clip fills the frame at its own speed, from the clip time shown:
    not under a boxed layer (the hook peek, the end card proof), not for slowed clips or photos."""
    import render as R
    fps = 30
    class C:                                                  # stand-in for render.Clip
        def __init__(self, speed=1.0): self.speed = speed
    frames = []
    for i in range(150):                                      # 0–5 s
        t = i / fps
        if t < 1:   L = [{"src": "before", "t": t}, {"src": "action1", "t": t, "box": [0, 0, 100, 100]}]
        elif t < 3: L = [{"src": "action1", "t": .5 + t - 1}]                     # full frame, 1:1 from .5 s
        elif t < 4: L = [{"src": "action2", "t": t - 3}]                          # slowed clip
        else:       L = [{"src": "action3", "t": t - 4}]                          # a photo
        frames.append({"layers": L})
    clips = {"before": C(), "action1": C(), "action2": C(.7), "action3": C()}
    report = {"action1": {"kind": "video", "src": "/x/a1.mp4"}, "action2": {"kind": "video", "src": "/x/a2.mp4"},
              "action3": {"kind": "image", "src": "/x/a3.jpg"}, "before": {"kind": "video", "src": "/x/b.mp4"}}
    segs = R.nat_segments({"frames": frames}, clips, report, fps)
    assert segs == [{"at": 1.0, "dur": 2.0, "path": "/x/a1.mp4", "from": .5}]


def test_ad_alert_names_the_reels_job():
    """A roof reel in the ad must not get 'from your driveway reel'."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import make_ad
    assert make_ad.ad_params("roof")["noteP"] == "Roof · from your roof reel"
    assert make_ad.ad_params("house-wash", {"hook": "x"}) == {"noteP": "House wash · from your house wash reel", "hook": "x"}


def test_ad_a_cues_the_reel_so_the_alert_lands_on_its_result(tmp_path, monkeypatch):
    """Concept A: the quote alert (ad 9.4 s = reel 9 s after the phone starts) lands on the reel's poster frame;
    the phone never asks for reel time past the reel's end; B / C keep their own cues."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import make_ad
    reel = tmp_path / "roof.mp4"
    (tmp_path / "roof.meta.json").write_text(json.dumps({"posterAt": 12.4}))
    monkeypatch.setattr(make_ad, "duration", lambda p: 18.0)
    assert make_ad.a_reel_from(str(reel)) == 3.4                    # poster at the alert beat
    monkeypatch.setattr(make_ad, "duration", lambda p: 16.0)       # held-wide roof reel: 2 s shorter
    assert make_ad.a_reel_from(str(reel)) == 2.9                    # capped: the phone never runs off the reel
    (tmp_path / "roof.meta.json").write_text(json.dumps({"posterAt": 7.0}))
    assert make_ad.a_reel_from(str(reel)) == 0.0                    # short reel: from its start, as before


def test_ad_a_and_b_speak_their_takes_c_stays_silent():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import make_ad
    assert make_ad.vo_args({"reelFrom": 2.9}) == ["--vo-take", make_ad.VO_A]
    assert make_ad.vo_args({"concept": "B"}) == ["--vo-take", make_ad.VO_B] and make_ad.vo_args({"concept": "C"}) == ["--vo-take", make_ad.VO_C]
    assert make_ad.vo_args({"vo": [{"at": 1, "text": "custom"}]}) == []     # a custom script doesn't match the take


def test_ad_a_take_splits_into_its_lines_on_their_beats(tmp_path):
    """The cached ad take holds exactly A's lines (split on its pauses); each line ends before the next starts and
    before the beat it belongs to changes (alert line inside the alert, offer line inside the offer card)."""
    import render as R
    sys.path.insert(0, os.path.join(ROOT, "scripts")); import make_ad
    take = os.path.join(ROOT, "assets", "vo", "ad-reel-sells_blain.mp3")
    pf = tmp_path / "p.json"
    pf.write_text("{}")
    lines = R.template_meta(os.path.join(ROOT, "templates", "ad-reel-sells", "index.html"), str(pf))["vo"]
    timing, clips = audio.take_timing(take, lines)
    assert len(timing) == len(lines) == 5
    ends = [t["at"] + t["dur"] for t in timing]
    assert all(e + .2 < n["at"] for e, n in zip(ends, timing[1:]))
    assert ends[0] < 2.4 and 9.4 <= timing[3]["at"] and ends[3] < 13.0 and 13.0 <= timing[4]["at"] and ends[4] < 16.0
    pf.write_text(json.dumps({"concept": "B"}))                        # B: its own take, its own beats
    lines = R.template_meta(os.path.join(ROOT, "templates", "ad-reel-sells", "index.html"), str(pf))["vo"]
    timing, _ = audio.take_timing(os.path.join(ROOT, "assets", "vo", "ad-guided-camera_blain.mp3"), lines)
    ends = [t["at"] + t["dur"] for t in timing]
    assert len(timing) == 4 and all(e + .2 < n["at"] for e, n in zip(ends, timing[1:]))
    assert ends[0] < 2.6 and 9.4 <= timing[2]["at"] and ends[2] < 13.0 and 13.0 <= timing[3]["at"] and ends[3] < 16.0
    pf.write_text(json.dumps({"concept": "C"}))                        # C (run 39): hook held to 4.2 s, note at 9.0 s
    lines = R.template_meta(os.path.join(ROOT, "templates", "ad-reel-sells", "index.html"), str(pf))["vo"]
    timing, _ = audio.take_timing(make_ad.VO_C, lines)
    ends = [t["at"] + t["dur"] for t in timing]
    assert len(timing) == 4 and all(e + .2 < n["at"] for e, n in zip(ends, timing[1:]))
    assert ends[0] < 4.2 and 4.2 <= timing[1]["at"] and 9.0 <= timing[2]["at"] and ends[2] < 13.0
    assert 13.0 <= timing[3]["at"] and ends[3] < 16.0
