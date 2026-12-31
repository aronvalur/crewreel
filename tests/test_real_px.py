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
    orig = [f for f in glob.glob(os.path.join(BANK, "*", "*.jpg")) if max(cv2.imread(f).shape[:2]) <= 1100]
    assert hd and orig
    for f in hd:
        a = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB)
        assert ingest.real_share(a) <= .32, f
    for f in orig:
        a = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB)
        assert ingest.real_share(a) >= .75, f
