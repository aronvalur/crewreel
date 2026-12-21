"""The colours a phone recorded are the colours in the reel (render/color.py): Display P3 photos, HDR clips."""
import os, subprocess, sys
import numpy as np
import pytest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import color, ingest, labels  # noqa: E402

SWATCHES = [(40, 40, 40), (128, 128, 128), (200, 180, 150), (150, 70, 50), (70, 110, 50), (90, 140, 200)]


def lin(c):
    c = np.asarray(c, np.float64) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def board(cols, w=320, h=480):
    a = np.zeros((h, w, 3))
    for i, c in enumerate(cols):
        a[i * h // len(cols):(i + 1) * h // len(cols)] = c
    return a


def centres(a, n):
    return [a[int((i + .5) * a.shape[0] / n), a.shape[1] // 2].astype(int) for i in range(n)]


def as_p3(srgb):
    """The same colours in Display P3 numbers, as an iPhone stores them."""
    x = lin(srgb) @ (np.linalg.inv(color.XYZ["smpte432"]) @ color.XYZ["bt709"]).T
    return np.round(color.srgb_encode(x) * 255).astype(np.uint8)


@pytest.mark.parametrize("ext", ["jpg", "png", "heic"])
def test_iphone_photo_keeps_its_colour(tmp_path, ext):
    raw, p = as_p3(board(SWATCHES)), tmp_path / f"before.{ext}"
    kw = {"jpg": dict(quality=97, subsampling=0), "heic": dict(quality=97, chroma=444)}.get(ext, {})
    if ext == "heic":
        pytest.importorskip("pillow_heif")
    Image.fromarray(raw).save(p, icc_profile=color.p3_profile(), **kw)
    assert max(np.abs(a - b).max() for a, b in zip(centres(raw, 6), SWATCHES)) >= 10      # read bare, it is a different colour
    for load in (color.load_photo, labels._load):
        for got, want in zip(centres(load(str(p)), 6), SWATCHES):
            assert np.abs(got - want).max() <= 4, (ext, got, want)


def test_photo_with_a_broken_profile_still_loads(tmp_path):
    p, a = tmp_path / "x.jpg", board(SWATCHES).astype(np.uint8)
    Image.fromarray(a).save(p, quality=97, subsampling=0, icc_profile=b"not a profile" * 20)
    for got, want in zip(centres(color.load_photo(str(p)), 6), SWATCHES):
        assert np.abs(got - want).max() <= 3


def hdr_clip(path, scene, trc):
    """scene: linear BT.709 light, 1 = diffuse white (203 nits, ITU-R BT.2408)."""
    L = np.maximum(scene @ (np.linalg.inv(color.XYZ["bt2020"]) @ color.XYZ["bt709"]).T, 0) * 203
    if trc == "smpte2084":
        y = (L / 10000) ** .1593017578125
        v = ((.8359375 + 18.8515625 * y) / (1 + 18.6875 * y)) ** 78.84375
    else:
        d = L / 1000
        e = d * np.maximum(d @ color.XYZ["bt2020"][1], 1e-9)[..., None] ** (1 / 1.2 - 1)
        v = np.where(e <= 1 / 12, np.sqrt(3 * e), .17883277 * np.log(np.maximum(12 * e - .28466892, 1e-9)) + .55991073)
    h, w = scene.shape[:2]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{w}x{h}", "-r", "30", "-i", "-",
                    "-vf", "scale=out_color_matrix=bt2020nc:out_range=tv", "-pix_fmt", "yuv420p10le", "-c:v", "libx265", "-preset", "ultrafast",
                    "-crf", "8", "-x265-params", "log-level=error", "-color_primaries", "bt2020", "-color_trc", trc, "-colorspace", "bt2020nc",
                    "-color_range", "tv", str(path)], input=(np.clip(v, 0, 1) * 65535).astype("<u2").tobytes() * 10, check=True)


@pytest.mark.parametrize("trc", ["arib-std-b67", "smpte2084"])
def test_hdr_clip_looks_like_the_sdr_camera(tmp_path, trc):
    """Mid tones as an SDR camera shows them, and a clean white wall is white (was 193 of 255)."""
    p, cols = tmp_path / "after.mov", SWATCHES + [(255, 255, 255)]
    hdr_clip(p, lin(board(cols, h=560)), trc)
    f = next(ingest.decode(str(p), ingest.input_vf(ingest.probe(str(p))), 320, 560))
    got = centres(f, 7)
    for g, want in zip(got, SWATCHES):
        assert np.abs(g - want).max() <= 5, (g, want)
    assert got[-1].min() >= 232


def test_highlights_roll_off_and_never_clip_early():
    x = np.linspace(0, 4.9, 400)
    y = color.shoulder(x)
    assert (np.diff(y) > 0).all() and y[-1] <= 1
    assert np.allclose(y[x <= color.KNEE], x[x <= color.KNEE])
    grey = color.to_srgb(np.linspace(0, 1, 64)[:, None].repeat(3, 1), "arib-std-b67", "bt2020")
    assert np.ptp(grey, axis=1).max() < .004                       # neutral stays neutral


def test_colour_table_runs_last_and_sdr_clips_have_none():
    vf = color.video_vf("arib-std-b67", "bt2020", "bt2020nc")
    chain = color.last(vf + ["crop=100:100:0:0", "fps=30", "scale=50:50"])
    assert chain[:3] == ["crop=100:100:0:0", "fps=30", "scale=50:50"] and chain[3:] == vf
    assert color.last(["fps=30"]) == ["fps=30"]
    assert ingest.input_vf(dict(hdr=False, trc="bt709", primaries="bt709", matrix="bt709", width=1920, height=1080)) == []
