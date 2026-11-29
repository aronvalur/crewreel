"""Close-ups read the phone's full resolution: a 4K upload's detail push-in must be sharper than the
1080 mezzanine's, and land on exactly the same framing (or the split wipe would show a double edge)."""
import os, subprocess, sys
import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render, ingest  # noqa: E402


def make_4k(path, seconds=1):
    # fine, high-contrast texture (like brick, moss, shingle grit) that only survives at full resolution
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"testsrc2=size=2160x3840:rate=30:duration={seconds}", "-vf", "noise=alls=40:allf=u",
                    "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(path)], check=True)


def sharp(img):
    g = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    return cv2.Laplacian(g, cv2.CV_64F).var()


def test_detail_scale_rules():
    assert render.detail_scale({"kind": "video", "src_px": 2.0, "pan": None, "vf_pre": []}) == 2.0
    assert render.detail_scale({"kind": "video", "src_px": 3.0, "pan": None, "vf_pre": []}) == 2.0   # capped (memory)
    assert render.detail_scale({"kind": "video", "src_px": 1.1, "pan": None, "vf_pre": []}) == 1.0   # nothing to gain
    assert render.detail_scale({"kind": "video", "src_px": 2.0, "pan": [1, 2], "vf_pre": []}) == 1.0  # landscape pan
    assert render.detail_scale({"kind": "image", "src_px": 2.0}) == 1.0
    assert render.detail_scale(None) == 1.0


def test_closeup_from_4k_is_sharper_and_registered(tmp_path):
    src, mezz = tmp_path / "before.mp4", tmp_path / "mezz.mp4"
    make_4k(src)
    r = ingest.ingest(str(src), str(mezz))
    k = render.detail_scale(r)
    assert k == 2.0
    # the same handheld correction both readers must apply (rotation + shift, in 1080 space)
    warp = cv2.getRotationMatrix2D((540, 960), 1.2, 1.0).astype(np.float32)
    warp[:, 2] += (14, -9)
    lo = render.Clip(str(mezz), 30, warp, zoom=1.05)
    hi = render.Clip(str(src), 30, warp, zoom=1.05, k=k, pre=r["vf_pre"])
    for zoom, fx, fy in ((1.6, .3, .62), (1.3, .7, .4)):
        a = render.transform(lo.frame(.5).astype(np.float32), zoom, fx, fy)
        b = render.transform(hi.frame(.5).astype(np.float32), zoom, fx, fy)
        assert a.shape == b.shape == (1920, 1080, 3)
        assert sharp(b) > 1.5 * sharp(a)                  # real detail, not an upscale
        # same framing: compare after blurring away the detail difference
        # (luma: the mezzanine's 601/709 round trip shifts saturated test colours a little; real footage ~1 level)
        bl = lambda x: cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (0, 0), 6)[100:-100, 100:-100]
        assert np.abs(bl(a) - bl(b)).mean() < 4.0
        ga = cv2.cvtColor(cv2.resize(a, (540, 960)).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        gb = cv2.cvtColor(cv2.resize(b, (540, 960)).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        (dx, dy), _ = cv2.phaseCorrelate(ga, gb)
        assert np.hypot(dx, dy) * 2 < 1.0                 # under one canvas pixel apart
    for c in (lo, hi):
        c.proc and c.proc.kill()


def test_photo_closeup_uses_the_full_resolution_photo(tmp_path):
    # a 12 MP-ish landscape phone photo with fine texture
    rng = np.random.default_rng(3)
    img = (rng.random((3000, 4000, 3)) * 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), .7)
    src, mezz = tmp_path / "before.jpg", tmp_path / "before.png"
    cv2.imwrite(str(src), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    r = ingest.ingest(str(src), str(mezz))
    k = render.detail_scale(r)
    assert 1.25 <= k <= 2.0 and os.path.exists(r["detail"])
    lo = render.Clip(str(mezz), 30)
    hi = render.Clip(r["detail"], 30, k=k)
    a = render.transform(lo.frame(0).astype(np.float32), 1.6, .4, .5)
    b = render.transform(hi.frame(0).astype(np.float32), 1.6, .4, .5)
    assert sharp(b) > 1.3 * sharp(a)
    ga = cv2.cvtColor(cv2.GaussianBlur(a, (0, 0), 4).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    gb = cv2.cvtColor(cv2.GaussianBlur(b, (0, 0), 4).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    (dx, dy), _ = cv2.phaseCorrelate(ga, gb)
    assert np.hypot(dx, dy) < 1.5                       # same framing
