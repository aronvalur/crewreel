"""One long take, two or three moments of it (run 53). A crew that films the job as one 30-60 s clip got a single held
shot (house wash: 4.8 s of one moment). The empty process slots now take further moments of that take, 8 s or more
apart and nearly as good, in clip order, under the one step name (one title, one clock, two or three cuts)."""
import json, os, subprocess, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingest, moment, render  # noqa: E402
from test_moment import phone_clip  # noqa: E402


@pytest.fixture(scope="module")
def take(tmp_path_factory):
    p = tmp_path_factory.mktemp("take") / "action1.mov"
    phone_clip(p, spray=(5, 38), secs=40, hold=(3, 39), audio=False)
    return str(p)


def test_more_moments_are_apart_good_and_in_clip_order(take, tmp_path):
    first, at, _ = moment.pick(take, "action1", str(tmp_path / "a1.mov"))
    got = moment.more(take, [at], [str(tmp_path / "m1.mov"), str(tmp_path / "m2.mov")])
    assert len(got) == 2, got
    ts = [t for _, t, _ in got]
    assert ts == sorted(ts) and all(abs(t - u) >= moment.APART for t in ts for u in [at] + [x for x in ts if x != t])
    for p, t, _ in got:                                         # real cuts of the take, KEEP s long, inside the spray
        assert moment.KEEP - 1.5 <= ingest.probe(p)["duration"] <= moment.KEEP + 1.1 and 3 <= t <= 33


def test_a_take_with_one_good_stretch_gives_no_second_moment(tmp_path):
    p = tmp_path / "action1.mov"
    phone_clip(p, spray=(10, 15), secs=30, hold=(3, 16), audio=False)     # then the phone swings away and waves about
    _, at, _ = moment.pick(str(p), "action1", str(tmp_path / "a1.mov"))
    assert moment.more(str(p), [at], [str(tmp_path / "m1.mov")]) == []


def test_empty_slots_take_moments_of_their_neighbour(take, tmp_path):
    srcs = {"before": "b.jpg", "after": "a.jpg", "action1": take}
    orig = dict(srcs)
    cut, at, _ = moment.pick(take, "action1", str(tmp_path / "a1.mov"))
    srcs["action1"] = cut
    m = render.more_moments(srcs, orig, {"action1": at}, 3, str(tmp_path))
    assert m == {"action2": "action1", "action3": "action1"}
    assert all(orig[n] == take for n in ("action1", "action2", "action3"))
    starts = [float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", srcs[n]],
                                   capture_output=True, text=True).stdout) for n in ("action1", "action2", "action3")]
    assert all(s > 5 for s in starts)
    # a short clip (not cut by pick), or a job with every slot filled: nothing changes
    assert render.more_moments({"action1": "x.mp4"}, {"action1": "x.mp4"}, {"action1": 0.0}, 2, str(tmp_path)) == {}
    assert render.more_moments({"action1": cut, "action2": "y.jpg"}, {"action1": take, "action2": "y.jpg"}, {"action1": at}, 2,
                               str(tmp_path)) == {}


STEPS_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params, ts] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  const out = [];
  for (const t of ts) out.push(await p.evaluate(t => { seek(t);
    const rows = [...document.querySelectorAll('#steps .st-row')];
    return { rows: rows.map(r => r.querySelector('.st-name').textContent), num: rows.map(r => r.querySelector('.st-n').style.display), shown: rows.filter(r => r.style.display !== 'none').map(r => r.textContent.trim()),
             segs: document.querySelectorAll('#steps .st-bar b').length, src: window.__plan.layers.map(l => l.src).filter(Boolean) }; }, t));
  console.log(JSON.stringify(out));
  await b.close();
})();"""


@pytest.mark.parametrize("tpl,process,moments,name", [
    ("house-wash", ["action1", "action2", "action3"], {"action2": "action1", "action3": "action1"}, "Soft wash"),
    ("deck", ["action1", "action2"], {"action2": "action1"}, "Wash"),
    ("roof", ["action1", "action2"], {"action1": "action2"}, None),
])
def test_moments_of_one_take_are_one_step_with_cuts(tpl, process, moments, name):
    ts = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", {"process": process, "moments": moments}, ts])
    r = json.loads(subprocess.run(["node", "-e", STEPS_JS, arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert len(r[0]["rows"]) == 1 and r[0]["segs"] == 1, r[0]          # one step: one title, one clock, no "01"
    assert r[0]["num"] == ["none"]
    if name:
        assert r[0]["rows"][0] == name
    seen = {s for x in r for s in x["src"] if s.startswith("action")}
    assert seen == set(process), seen                                    # every moment really shows: cuts, not one shot


def test_driveway_cuts_to_a_second_moment_halfway():
    arg = json.dumps([f"{ROOT}/templates/driveway/index.html", {"process": ["action1", "action2"], "moments": {"action2": "action1"}},
                      [3.2, 4.6, 5.0, 6.4]])
    r = json.loads(subprocess.run(["node", "-e", STEPS_JS.replace("#steps .st-row", "#nothing").replace("#steps .st-bar b", "#nothing"),
                                   arg], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert [[s for s in x["src"] if s.startswith("action")] for x in r] == [["action1"], ["action1"], ["action2"], ["action2"]]
    from test_templates import template_meta
    m = template_meta("driveway", {"process": ["action1", "action2"], "moments": {"action2": "action1"}})["meta"]
    assert "action2" in m["sources"] and 4.8 in m["cuts"]
    assert "action2" not in template_meta("driveway", {"process": ["action1"]})["meta"]["sources"]


def pan_clip(path, spots, secs, seed=1):
    """A handheld clip of one long wall: holds at each (x, from_s, to_s) in spots, pans between them."""
    import cv2, numpy as np
    from test_moment import wall, W, H, FPS
    base, r = wall(), np.random.default_rng(seed)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-g", "30", "-crf", "20", "-pix_fmt", "yuv420p", str(path)],
                         stdin=subprocess.PIPE)
    for i in range(int(secs * FPS)):
        t = i / FPS
        x = spots[-1][0]
        for j, (sx, a, b) in enumerate(spots):
            if t < b:
                x = sx if t >= a else spots[j - 1][0] + (sx - spots[j - 1][0]) * (t - spots[j - 1][2]) / (a - spots[j - 1][2])
                break
        x += 2 * np.sin(t * 2)
        f = cv2.warpAffine(base, np.float32([[1, 0, -x], [0, 1, -150 - 2 * np.sin(t * 1.7)]]), (W, H))
        p.stdin.write(np.clip(f + r.normal(0, 2, (H, W)), 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    assert p.wait() == 0


def test_before_and_after_windows_are_picked_on_the_same_spot(tmp_path):
    """Run 53: the before pans along the wall (spot A, then spot B); the after was filmed at B only. Picked alone, the
    before's first calm window is A: two different parts of the wall, nothing to clean in place. Picked together: B."""
    b, a = tmp_path / "before.mp4", tmp_path / "after.mp4"
    pan_clip(b, [(100, 0, 11), (900, 14, 30)], 30)
    pan_clip(a, [(900, 0, 20)], 20, seed=2)
    assert moment.pick(str(b), "before", str(tmp_path / "alone.mp4"))[1] < 6             # alone: spot A
    got = moment.pair_starts(str(b), str(a))
    assert got.get("before", 0) >= 13.5, got
    # a pair that already matches is left alone
    a2 = tmp_path / "after_a.mp4"
    pan_clip(a2, [(100, 0, 20)], 20, seed=3)
    assert moment.pair_starts(str(b), str(a2)) == {}


def test_real_siding_pan_pairs_on_the_spot_the_after_shows():
    """The bank's sidingpan (real siding photos re-filmed handheld; the before first holds 10 s on another part of the
    wall). Paired, the reel cleans it in place (registered); picked alone it compared two different parts of the wall."""
    d = os.path.join(ROOT, "footage_cc", "bank", "sidingpan")
    if not os.path.exists(os.path.join(d, "before.mp4")):
        pytest.skip("real bank not fetched (scripts/realbank.py fetch)")
    import tempfile
    got = moment.pair_starts(os.path.join(d, "before.mp4"), os.path.join(d, "after.mp4"))
    # since run 57 (scan reads unvignetted frames) the before picked alone already lands on that spot; pairing then has
    # nothing to change ({}). Either way the reel's before starts on the after's part of the wall.
    alone = moment.pick(os.path.join(d, "before.mp4"), "before", os.path.join(tempfile.mkdtemp(), "b.mp4"))[1]
    assert 9.5 <= got.get("before", alone) <= 17, (got, alone)


def test_a_tripod_take_still_gets_its_further_moments(take, tmp_path, monkeypatch):
    """Run 55: further moments that look like one already used wait until no other framing is left (see the real long
    take below). A take where every moment looks alike (one tripod view: the work further on) still gets them all."""
    _, at, _ = moment.pick(take, "action1", str(tmp_path / "a1.mov"))
    base = [t for _, t, _ in moment.more(take, [at], [str(tmp_path / "m1.mov"), str(tmp_path / "m2.mov")])]
    monkeypatch.setattr(moment, "ALIKE", -2.0)                 # everything looks alike
    alike = [t for _, t, _ in moment.more(take, [at], [str(tmp_path / "n1.mov"), str(tmp_path / "n2.mov")])]
    assert len(base) == 2 and len(alike) == 2
    assert all(abs(a - b) <= 1.01 for a, b in zip(alike, base)), (alike, base)   # the same moments, give or take a keyframe


def test_real_long_take_cuts_to_three_framings():
    """The bank's Houston take: was 45 / 62 / 70 s, the last two the same framing (lift parked); now no two of the three
    cuts look alike."""
    d = os.path.join(ROOT, "footage_cc", "bank", "longtake")
    if not os.path.exists(os.path.join(d, "action1.mp4")):
        pytest.skip("real bank not fetched (scripts/realbank.py fetch)")
    import cv2, tempfile
    p = os.path.join(d, "action1.mp4")
    out = tempfile.mkdtemp()
    _, at, _ = moment.pick(p, "action1", os.path.join(out, "a1.mp4"))
    got = moment.more(p, [at], [os.path.join(out, "m1.mp4"), os.path.join(out, "m2.mp4")])
    ts = [at] + [t for _, t, _ in got]
    assert len(ts) == 3, ts
    fr = moment._scanned(p)[3]
    look = lambda t: cv2.GaussianBlur(fr[int(round((t + 1.5) * moment.FPS))], (0, 0), moment.LOOK_BLUR)
    alike = [(a, b) for i, a in enumerate(ts) for b in ts[i + 1:] if moment._likeness(look(a), look(b)) >= moment.ALIKE]
    assert not alike, (ts, alike)
