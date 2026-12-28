"""Run 65: a screenshot of a photo (the phone's gallery: bars + status bar + toolbar) is cut to the photo when it is
loaded, so the bars and the clock never reach the hook, the peek card or the end tile."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import color


def photo(w, h, seed=0):
    """A textured stand-in for a real photo: smooth colour fields + grain (never flat)."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w] / max(w, h)
    a = np.stack([90 + 60 * np.sin(6 * x + 1), 110 + 50 * np.cos(5 * y), 80 + 40 * np.sin(4 * (x + y))], -1)
    return Image.fromarray(np.clip(a + r.normal(0, 9, a.shape), 0, 255).astype(np.uint8))


def shot(im, dark=True):
    import roll
    return np.asarray(roll.screenshot(im, dark))


def test_gallery_screenshot_is_cut_to_the_photo_dark_and_light():
    im = photo(1600, 1200)                       # landscape photo, shown fitted to a 1170 x 2532 screen
    ph = round(1200 * 1170 / 1600)
    top = (2532 - ph) // 2
    for dark in (True, False):
        a = shot(im, dark)
        y0, y1, x0, x1 = color.screen_box(a)
        assert (x0, x1) == (0, 1170)
        assert 0 <= y0 - top <= 16 and 0 <= top + ph - y1 <= 16, (dark, y0, y1, top, ph)


def test_upright_photo_fitted_by_height_loses_its_side_bars_too():
    im = photo(700, 1600, 1)                     # taller than the screen's 80 %: fitted by height, bars on 4 sides
    a = shot(im)
    y0, y1, x0, x1 = color.screen_box(a)
    pw = round(700 * 2532 * .8 / 1600)
    assert x0 > (1170 - pw) // 2 - 2 and x1 < (1170 + pw) // 2 + 2 and x1 - x0 > pw - 20
    assert a[y0:y1, x0:x1].mean(axis=(0, 1)).min() > 40             # no bar left in


def test_load_photo_returns_the_cut_picture(tmp_path):
    p = tmp_path / "before.png"
    Image.fromarray(shot(photo(1600, 1200))).save(p)
    a = color.load_photo(str(p))
    assert a.shape[1] == 1170 and abs(a.shape[0] - 877) <= 16


def test_real_photos_are_never_cut():
    """One-sided or textured dark / bright edges are scenery, not bars."""
    base = np.asarray(photo(1200, 1600, 2)).copy()
    sky = base.copy(); sky[:400] = 255                           # blown-out sky on top only
    night = (base * .12).astype(np.uint8)                        # a dark photo: dark everywhere, but grainy
    frame = base.copy(); frame[:60] = 0                          # black on one side only
    mixed = base.copy(); mixed[:200] = 0; mixed[-200:] = 255     # dark top, white bottom: not one bar level
    for a in (base, sky, night, frame, mixed):
        assert color.screen_box(a) == (0, a.shape[0], 0, a.shape[1])


def test_a_status_bar_alone_is_not_a_picture_band():
    """The longest run of picture rows wins: the clock / date lines on the bar never become the photo."""
    im = photo(1600, 500, 3)                     # a panorama: a thin band of picture
    a = shot(im)
    y0, y1, _, _ = color.screen_box(a)
    assert y0 > 900 and y1 < 1700


def test_screen_recording_clip_is_cut_to_the_picture():
    """A clip screen-recorded off the gallery: static status bar / scrubber over black, the picture moving between them.
    detect_bars read the UI marks as picture (rows 26..728 of 778); the median frame's screen test finds the clip."""
    import ingest
    import roll
    ui = np.asarray(roll.screenshot(Image.new("RGB", (16, 9)), True, (360, 778)))
    frames = []
    for k in range(6):
        f = ui.copy()
        f[289:489] = np.asarray(photo(360, 200, 10 + k))             # the clip, a new frame each time
        frames.append(f)
    x0, y0, x1, y1 = ingest.detect_bars(frames)
    assert (x0, x1) == (0, 360) and 288 <= y0 <= 296 and 482 <= y1 <= 490, (y0, y1)


def test_facebook_post_screenshot_is_cut_to_its_photo():
    """The crew's own post, screenshotted (avatar, name, caption, reactions, buttons, a comment): the photo is the longest
    run of picture rows, the UI lines around it are short runs."""
    import roll
    im = photo(1600, 1200, 20)
    for dark in (False, True):
        a = np.asarray(roll.fbpost(im, dark))
        y0, y1, x0, x1 = color.screen_box(a)
        ph = round(1200 * 1170 / 1600)
        assert (x0, x1) == (0, 1170) and 620 <= y0 <= 632 and 620 + ph - 12 <= y1 <= 620 + ph, (dark, y0, y1)


def test_partial_black_bar_on_a_process_photo_edge_is_shaved():
    """Run 65: a video screenshot's letterbox poking in over part of the top edge (sidinghd's brick photo: video black
    16) left a black notch on the detail card. Process photos only; a shaded edge with grain is scenery."""
    import ingest
    a = np.asarray(photo(1600, 700, 30)).copy()
    a[:18, 700:1000] = 16                                             # the bar: one level, 2.6 % deep, 19 % wide
    t, b, l, r = ingest.hairline(a, bars=True)
    assert 18 <= t <= 30 and b == l == r == 0
    assert ingest.hairline(a) == (0, 0, 0, 0)                         # before / after: untouched (registration)
    shade = a.copy()
    shade[:18, 700:1000] = np.clip(np.random.default_rng(1).normal(14, 6, (18, 300, 3)), 0, 255)
    assert ingest.hairline(shade, bars=True)[0] == 0                 # grainy dark scenery is not a bar
