"""A landscape before + a portrait after (or the other way round): the 9:16 window of the landscape one sits where the
portrait one was taken (ingest.footprint_window).

Found run 73 with a fake camera: a before PHOTO from the camera roll (landscape) and an after FILMED with the Film
button, lined up on its ghost ("Lined up — hold it there"), came out "not lined up" with the tip to use the Film button.
pair_window only pairs two landscape pictures; the before's window was chosen off the crew (x .38) instead of where
the after was filmed (x .50), so the two 9:16 frames showed different parts of the window and align refused them."""
import os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest  # noqa: E402


def scene(seed=3, w=1600, h=1200, boards="h"):
    """A house front: siding boards, windows, a door; grain so it reads like a photo. boards "v": a board fence."""
    rng = np.random.default_rng(seed)
    img = np.full((h, w, 3), (150, 160, 170), np.float32)
    for y in range(0, h, 22):                                    # siding boards
        if boards == "h":
            img[y:y + 3] -= 35
        else:
            img[:, y:y + 3] -= 35
    for _ in range(14):                                          # windows and a door, irregular
        x, y = int(rng.integers(0, w - 160)), int(rng.integers(0, h - 260))
        ww, hh = int(rng.integers(80, 170)), int(rng.integers(120, 260))
        img[y:y + hh, x:x + ww] = rng.integers(20, 90, 3)
        img[y + hh // 2 - 3:y + hh // 2 + 3, x:x + ww] = 230
    img += rng.normal(0, 6, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def portrait_of(img, cx, zoom=1.0, lift=0):
    """The 9:16 view a phone held upright at the same spot would take, centred at cx (fraction of the width)."""
    h, w = img.shape[:2]
    ch = int(h / zoom)
    cw = int(ch * 9 / 16)
    x0 = int(np.clip(cx * w - cw / 2, 0, w - cw))
    y0 = (h - ch) // 2
    crop = img[y0:y0 + ch, x0:x0 + cw].astype(np.int16) + lift   # the after is a little brighter: it's clean
    return cv2.resize(np.clip(crop, 0, 255).astype(np.uint8), (720, 1280), interpolation=cv2.INTER_CUBIC)


def save(tmp_path, name, rgb):
    p = str(tmp_path / name)
    cv2.imwrite(p, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return p


def clip(tmp_path, name, rgb, seconds=3):
    png = save(tmp_path, name + ".png", rgb)
    out = str(tmp_path / name)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", png, "-t", str(seconds), "-r", "15",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", out], check=True)
    return out


@pytest.mark.parametrize("cx", [.5, .3, .68])
def test_filmed_after_finds_its_place_in_a_landscape_before_photo(tmp_path, cx):
    s = scene()
    b = save(tmp_path, "before.jpg", s)
    a = clip(tmp_path, "after.mp4", portrait_of(s, cx, lift=18))
    got = ingest.footprint_window(b, a, max_seconds=30)
    assert got is not None
    xb, xa = got
    assert xa is None                                            # the portrait side has nothing to choose
    assert abs(xb - cx) < .02, (xb, cx)


def test_a_step_closer_still_finds_it(tmp_path):
    s = scene(5)
    b = save(tmp_path, "before.jpg", s)
    a = save(tmp_path, "after.jpg", portrait_of(s, .45, zoom=1.12, lift=12))
    xb, _ = ingest.footprint_window(b, a)
    assert abs(xb - .45) < .03, xb


def test_portrait_before_landscape_after(tmp_path):
    """Before filmed with the guide, the after taken sideways with the phone's own camera."""
    s = scene(7)
    b = clip(tmp_path, "before.mp4", portrait_of(s, .6))
    a = save(tmp_path, "after.jpg", np.clip(s.astype(np.int16) + 15, 0, 255).astype(np.uint8))
    xb, xa = ingest.footprint_window(b, a, max_seconds=30)
    assert xb is None and abs(xa - .6) < .02, (xb, xa)


def test_another_place_is_not_placed(tmp_path):
    """(Two walls of the same siding agree on edge directions almost as well as one wall: .62 vs .96. The guide can't
    tell them apart either; align's own gates judge the pair afterwards.)"""
    b = save(tmp_path, "before.jpg", scene(3, boards="v"))
    a = save(tmp_path, "after.jpg", portrait_of(scene(11), .5))
    assert ingest.footprint_window(b, a) is None


def test_two_landscape_or_two_portrait_are_not_its_job(tmp_path):
    s = scene()
    land = save(tmp_path, "land.jpg", s)
    port = save(tmp_path, "port.jpg", portrait_of(s, .5))
    assert ingest.footprint_window(land, land) is None           # pair_window's job
    assert ingest.footprint_window(port, port) is None           # nothing to choose
