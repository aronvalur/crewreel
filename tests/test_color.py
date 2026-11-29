"""Colour survives the pipeline: phone clip (BT.709) -> mezzanine -> composite -> reel, as a phone plays it.
Before this test, every rgb->yuv hop used ffmpeg's BT.601 default under BT.709 tags: greens came out ~12% darker."""
import os, subprocess, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render, ingest  # noqa: E402

# grass/algae green, clean concrete, terracotta, sky, deck wood
SWATCHES = [(40, 160, 60), (190, 188, 180), (180, 80, 50), (90, 150, 220), (200, 140, 90)]


def phone_clip(path, w=1080, h=1920, tagged=True):
    img = np.zeros((h, w, 3), np.uint8)
    for i, c in enumerate(SWATCHES):
        img[i * h // len(SWATCHES):(i + 1) * h // len(SWATCHES)] = c
    vf = ["-vf", "scale=out_color_matrix=bt709:out_range=tv"]
    tags = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"] if tagged else []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", "30", "-i", "-", *vf, "-c:v", "libx264", "-crf", "4", "-pix_fmt", "yuv420p", *tags, str(path)],
                   input=img.tobytes() * 15, check=True)


def as_phone_sees(path, w, h):
    """Decode the way a player does: the file's YUV through the BT.709 matrix (what its tags say)."""
    out = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "yuv444p", "-"], capture_output=True, check=True).stdout
    y, u, v = (np.frombuffer(out, np.uint8).reshape(3, h, w).astype(np.float32))
    y, u, v = y - 16, u - 128, v - 128
    rgb = np.stack([1.164 * y + 1.793 * v, 1.164 * y - .213 * u - .533 * v, 1.164 * y + 2.112 * u], -1)
    return np.clip(rgb, 0, 255)


def centres(img):
    h = img.shape[0]
    return [img[int((i + .5) * h / len(SWATCHES)), img.shape[1] // 2] for i in range(len(SWATCHES))]


def tags(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=color_space,color_primaries,color_transfer", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return out.split(",")


def test_phone_colours_survive_ingest_and_final_encode(tmp_path):
    src, mezz, reel = tmp_path / "clip.mp4", tmp_path / "mezz.mp4", tmp_path / "reel.mp4"
    phone_clip(src)
    ingest.ingest(str(src), str(mezz))
    assert tags(mezz) == ["bt709"] * 3
    for got, want in zip(centres(render.Clip(str(mezz), 30).frame(0)), SWATCHES):
        assert np.abs(np.int16(got) - want).max() <= 4, (got, want)
    # final encode through the real compositor
    frames = tmp_path / "ov"; frames.mkdir()
    Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)).save(frames / "0000.png")
    plan = {"frames": [{"layers": [{"src": "x", "t": 0}], "ov": 0}] * 3}
    render.composite(str(frames), plan, {"x": render.Clip(str(mezz), 30)}, str(reel), 30)
    assert tags(reel) == ["bt709"] * 3
    for got, want in zip(centres(as_phone_sees(reel, 1080, 1920)), SWATCHES):
        assert np.abs(got - want).max() <= 5, (got, want)


def test_untagged_hd_upload_is_read_as_709(tmp_path):
    src, mezz = tmp_path / "clip.mp4", tmp_path / "mezz.mp4"
    phone_clip(src, tagged=False)
    ingest.ingest(str(src), str(mezz))
    for got, want in zip(centres(render.Clip(str(mezz), 30).frame(0)), SWATCHES):
        assert np.abs(np.int16(got) - want).max() <= 4, (got, want)
