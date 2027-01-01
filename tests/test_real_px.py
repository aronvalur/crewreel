"""Run 71: real_share — how much of a photo's resolution holds detail. A blown-up or out-of-focus photo passed as sharp on
pixel count (src_px) and got close-ups of mush (roofhd's "Up close"); now render holds those wide and the crew is told."""
import glob, os, sys

import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest  # noqa: E402


def natural(h, w, seed=0):
    """A photo-like texture: 1/f amplitude spectrum (natural images), detail at every scale down to the pixel."""
    rng = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1
    spec = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) / f
    img = np.fft.irfft2(spec, s=(h, w))
    img = (img - img.mean()) / img.std() * 40 + 128
    g = np.clip(img, 0, 255).astype(np.uint8)
    return np.dstack([g, g, g])


def test_sharp_photo_is_whole():
    assert ingest.real_share(natural(2268, 3024)) == 1.0


def test_blown_up_photo_is_measured_at_its_source_size():
    small = natural(504, 672, seed=1)
    big = cv2.resize(small, (4032, 3024), interpolation=cv2.INTER_CUBIC)    # 6x, like the bank's *hd sets
    s = ingest.real_share(big)
    assert .1 <= s <= .24, s                       # ~672 / 4032 = .17


def test_out_of_focus_photo_is_soft():
    blurred = cv2.GaussianBlur(natural(2268, 3024, seed=2), (0, 0), 5)
    assert ingest.real_share(blurred) <= .32


def test_jpeg_of_a_sharp_photo_stays_sharp():
    ok, buf = cv2.imencode(".jpg", natural(2268, 3024, seed=3), [cv2.IMWRITE_JPEG_QUALITY, 80])
    assert ingest.real_share(cv2.imdecode(buf, cv2.IMREAD_COLOR)) == 1.0


def test_flat_and_tiny_pictures_are_left_alone():
    assert ingest.real_share(np.full((3000, 4000, 3), 120, np.uint8)) == 1.0
    assert ingest.real_share(natural(300, 400)) == 1.0


def test_soft_photo_hint():
    w = ingest.quality_warnings(dict(src_px=1.2, real_px=.3), [np.full((8, 8, 3), 128, np.uint8)])
    assert [x["code"] for x in w] == ["soft_photo"]
    w = ingest.quality_warnings(dict(src_px=.4, real_px=.4), [np.full((8, 8, 3), 128, np.uint8)])
    assert [x["code"] for x in w] == ["low_res"]          # one hint for one cause
    assert ingest.quality_warnings(dict(src_px=1.2, real_px=1.2), [np.full((8, 8, 3), 128, np.uint8)]) == []


BANK = os.path.join(ROOT, "footage_cc", "bank")


@pytest.mark.skipif(not os.path.isdir(BANK), reason="real bank not fetched (scripts/realbank.py fetch)")
def test_real_bank_upscales_are_seen_and_originals_are_not():
    """Every *hd photo is a 4-8x cubic upscale of a web photo: seen as such. The web originals (500-1000 px, real
    detail) are not: none below .75."""
    hd = [f for f in glob.glob(os.path.join(BANK, "*hd", "*.jpg"))]
    # not the camera-roll sets scripts/roll.py makes FROM the *hd upscales (roll_insta: a 1080 px square of drivehd)
    orig = [f for f in glob.glob(os.path.join(BANK, "*", "*.jpg")) if max(cv2.imread(f).shape[:2]) <= 1100
            and not os.path.basename(os.path.dirname(f)).startswith(("roll_", "collage_"))]
    assert hd and orig
    for f in hd:
        a = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB)
        assert ingest.real_share(a) <= .32, f
    for f in orig:
        a = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB)
        assert ingest.real_share(a) >= .75, f


# ---- run 72: clips (NEXT #5a) -------------------------------------------------------------------------------------

import subprocess  # noqa: E402


def _clip(path, frames, fps=30, crf=20):
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    assert p.wait() == 0
    return path


def _pan(src, w, h, n=30):
    return [src[i // 2:i // 2 + h, i:i + w] for i in range(n)]


def test_sharp_1080p_clip_is_whole(tmp_path):
    src = natural(1140, 1960, seed=7)
    p = _clip(str(tmp_path / "sharp.mp4"), _pan(src, 1920, 1080), crf=26)
    assert ingest.clip_share(p, [], 1.0) >= .75


def test_4k_clip_blown_up_from_540p_is_seen(tmp_path):
    small = natural(560, 990, seed=8)
    big = cv2.resize(small, (990 * 4, 560 * 4), interpolation=cv2.INTER_CUBIC)
    p = _clip(str(tmp_path / "up.mp4"), _pan(big, 3840, 2160, n=12))
    s = ingest.clip_share(p, [], .4)
    assert s <= .32, s                            # ~960 / 3840 = .25


def test_encoder_softness_is_not_a_soft_clip(tmp_path):
    """A 2x upscale and x264's smoothing of fine texture read alike (.42-.56); neither counts (CLIP_SOFT)."""
    small = natural(760, 1320, seed=11)
    big = cv2.resize(small, (2640, 1520), interpolation=cv2.INTER_CUBIC)
    p = _clip(str(tmp_path / "two.mp4"), _pan(big, 2560, 1440, n=12))
    assert ingest.clip_share(p, [], .4) == 1.0


def test_one_blurred_frame_does_not_make_a_clip_soft(tmp_path):
    src = natural(1140, 1960, seed=9)
    fr = _pan(src, 1920, 1080)
    fr = [cv2.GaussianBlur(f, (0, 0), 4) if i < 12 else f for i, f in enumerate(fr)]   # a whip at the start
    p = _clip(str(tmp_path / "whip.mp4"), fr)
    assert ingest.clip_share(p, [], 1.0) >= .75


def test_blown_up_clip_gets_real_px_and_the_clip_hint(tmp_path):
    small = natural(720, 405, seed=10)          # 405 x 720 portrait source
    big = cv2.resize(small, (1080 * 2, 1920 * 2), interpolation=cv2.INTER_CUBIC)[:1920 * 2, :1080 * 2]
    p = _clip(str(tmp_path / "port.mp4"), [big] * 10)
    meta = ingest.ingest_video(p, str(tmp_path / "out.mp4"))
    assert meta["src_px"] >= 1.9 and meta["real_px"] < .55, meta
    w = ingest.quality_warnings(meta, [np.full((8, 8, 3), 128, np.uint8)])
    assert [x["code"] for x in w] == ["soft_clip"]
    assert "clip" in w[0]["message"]


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "sidingvid4k")), reason="real bank not fetched")
def test_real_bank_4k_clip_is_seen_as_the_photo_it_was_filmed_from():
    """sidingvid4k is the ~700 px siding photo filmed as a 3840 x 2160 handheld clip: src_px 1.125 said sharp (full
    bleed + punch-ins); its real pixels say .2 (stacked, held wide). The 720p copy of the same photo stays the honest
    720p it is (.56 share: encoder-soft band, taken as whole; already stacked on pixel count)."""
    s4 = ingest.clip_share(os.path.join(BANK, "sidingvid4k", "after.mp4"), [], 4.0)
    s7 = ingest.clip_share(os.path.join(BANK, "sidingvid", "after.mp4"), [], 4.0)
    assert s4 <= .24 and s7 == 1.0, (s4, s7)
