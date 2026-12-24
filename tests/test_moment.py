"""A crew's long clip is cut to its best seconds before the reel uses it (render/moment.py). Until run 50 every reel
showed the first 4 s of a clip: the phone coming up, not the spray."""
import os, subprocess, sys
import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest, moment  # noqa: E402

W, H, FPS = 640, 360, 30


def wall(seed=3):
    r = np.random.default_rng(seed)
    a = cv2.resize(r.normal(120, 28, (H // 12 + 30, W // 12 + 100)).astype(np.float32), None, fx=12, fy=12, interpolation=cv2.INTER_CUBIC)
    a[::40] -= 50                                                  # siding rows
    return np.clip(a, 20, 235)


def phone_clip(path, spray=(10, 18), secs=22, gop=30, hold=(4, 19), audio=True, codec="libx264"):
    """Phone swings up (0-4 s), idle wall, the wand works at `spray`, phone drops. A tone plays only while it sprays."""
    base, r = wall(), np.random.default_rng(1)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-f", "lavfi", "-t", str(secs), "-i", f"sine=f=700,volume='between(t,{spray[0]},{spray[1]})':eval=frame", "-c:a", "aac"]
    p = subprocess.Popen(cmd + ["-c:v", codec, "-preset", "ultrafast", "-g", str(gop), "-crf", "20", "-pix_fmt", "yuv420p", str(path)],
                         stdin=subprocess.PIPE)
    for i in range(secs * FPS):
        t = i / FPS
        out = max(0, hold[0] - t, t - hold[1])                     # s outside the steady part: the phone is moving
        x = 200 + 110 * np.sin(out * 5) * min(1, out) + 3 * np.sin(t * 2)
        y = 150 + 80 * np.sin(out * 6) * min(1, out) + 2 * np.sin(t * 1.7)
        f = cv2.warpAffine(base, np.float32([[1, 0, -x], [0, 1, -y]]), (W, H))
        if spray[0] <= t < spray[1]:
            cx = int(200 + 150 * np.sin(t * 1.5))
            f[60:300, cx:cx + 160] += cv2.resize(r.normal(40, 45, (15, 10)), (160, 240))   # spray: soft, bright, never still
        p.stdin.write(np.clip(f + r.normal(0, 2, (H, W)), 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    assert p.wait() == 0


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    p = tmp_path_factory.mktemp("moment") / "action1.mov"
    phone_clip(p)
    return str(p)


def frames(path, n=1, ss=0):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(ss), "-i", path, "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt",
                        "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.uint8).reshape(-1, H, W).astype(np.float32)


def test_process_clip_starts_where_the_work_is(clip, tmp_path):
    out, at, why = moment.pick(clip, "action1", str(tmp_path / "cut.mov"))
    assert 9.9 <= at <= 13.1, (at, why)                            # 5 s of spray from here on
    d = ingest.probe(out)["duration"]
    assert moment.KEEP - .5 <= d <= moment.KEEP + 1.1
    # really those frames, untouched by the cut
    assert np.abs(frames(out)[0] - frames(clip, ss=at)[0]).mean() < .5


def test_sound_is_cut_with_the_picture(clip, tmp_path):
    out, at, _ = moment.pick(clip, "action1", str(tmp_path / "cut.mov"))
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", out, "-vn", "-f", "f32le", "-ac", "1", "-ar", "8000", "-"],
                         capture_output=True, check=True).stdout
    a = np.abs(np.frombuffer(raw, np.float32))
    k = int((18 - at) * 8000)                                      # the tone stops at 18 s of the original
    assert a[k - 2400:k - 800].max() > .05
    assert k + 800 >= len(a) or a[k + 800:k + 2400].max() < .01


def test_before_after_skips_the_phone_coming_up_and_the_worker(clip, tmp_path):
    out, at, why = moment.pick(clip, "before", str(tmp_path / "cut.mov"))
    assert 4 <= at <= 5.1, (at, why)                               # calm wall, before anyone sprays


def test_steady_clip_keeps_its_start(tmp_path):
    """Nothing better later on: the crew's own start stands (no arbitrary jumps), but the tail is still dropped."""
    p = tmp_path / "before.mp4"
    phone_clip(p, spray=(99, 100), secs=16, hold=(0, 99), audio=False)
    out, at, _ = moment.pick(str(p), "before", str(tmp_path / "cut.mp4"))
    assert at == 0 and ingest.probe(out)["duration"] < 9.2


def test_short_clip_is_left_alone(tmp_path):
    p = tmp_path / "action1.mp4"
    phone_clip(p, spray=(1, 7), secs=7, hold=(0, 99), audio=False)            # under MIN_SCAN: never even scanned
    assert moment.pick(str(p), "action1", str(tmp_path / "cut.mp4"))[0] == str(p)


def test_a_9s_clip_that_starts_steady_keeps_its_start_uncut(tmp_path):
    p = tmp_path / "action1.mp4"
    phone_clip(p, spray=(0, 9), secs=9, hold=(0, 99), audio=False)
    out, at, why = moment.pick(str(p), "action1", str(tmp_path / "cut.mp4"))
    assert out == str(p) and at == 0, why


def test_a_9s_clip_skips_the_phone_coming_up(tmp_path):
    """Run 57: clips of 7.5-9.5 s were never scanned (the form asks for about 10 s, so these are common), and one that
    opened on the phone still swinging up showed the swing as the shot's first second. Now it starts once the phone is
    up, and is never cut below KEEP_MIN."""
    p = tmp_path / "action1.mp4"
    phone_clip(p, spray=(0, 9), secs=9, gop=10, hold=(1.6, 99), audio=False)   # gop 10: a keyframe every second
    out, at, why = moment.pick(str(p), "action1", str(tmp_path / "cut.mp4"))
    assert out != str(p) and 1.5 <= at <= 2.5, (at, why)
    assert ingest.probe(out)["duration"] >= moment.KEEP_MIN - .05


def test_an_edit_inside_the_window_is_avoided():
    n = 300
    s = dict(cam=np.full(n, .02), work=np.full(n, .5), sharp=np.full(n, 100.), luma=np.full(n, 120.), cut=np.zeros(n, bool))
    s["cut"][20] = True
    assert moment.best_start(s, list(range(0, 20)), 5, True)[0] == 3       # first start past the cut at 2 s


def test_scan_reads_the_frames_it_was_given():
    """Run 57: cv2.phaseCorrelate windows its inputs in place at sizes that need no padding (160 x 90 does). scan() read
    every frame vignetted (b once, a twice), so `work` measured the two windows' mismatch on texture as much as the spray,
    and `luma` read ~40 % of the true level (the `lit` gate then marked ordinary shade as a pocket). Same frames, same
    numbers, before and after the scan."""
    r = np.random.default_rng(7)
    base = cv2.resize(wall()[:720, :1280], (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)
    fr = [base + r.normal(0, 1, base.shape).astype(np.float32) for _ in range(12)]
    keep = [f.copy() for f in fr]
    s = moment.scan(fr)
    assert all(np.array_equal(a, b) for a, b in zip(fr, keep))
    assert np.allclose(s["luma"], [f.mean() for f in keep[1:]], atol=.01)
    # a still textured wall with sensor noise is no work at all (vignetted, the texture itself scored)
    assert s["work"].max() < .05, s["work"]
