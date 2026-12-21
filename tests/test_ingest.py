"""Ingest tests: the footage problems real crews will hand us."""
import json, os, subprocess, sys
import numpy as np
import cv2
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest  # noqa: E402


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def textured(h, w):
    """Bright top half, dark-but-detailed bottom half (a shadowed driveway, not a letterbox bar)."""
    n = np.random.default_rng(2).integers(0, 40, (h, w))
    a = np.where(np.arange(h)[:, None] < h // 2, 215, 15) + n
    return a.astype(np.uint8)


def frames_of(path, n=None):
    return list(ingest.decode(path, [], 270, 480, limit=n))


def size_of(path):
    s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height", "-of", "json", path], capture_output=True, text=True).stdout)
    return s["streams"][0]["width"], s["streams"][0]["height"]


def test_letterboxed_landscape_follows_the_action(tmp_path):
    """16:9 clip with black bars and a bright 'spray' blob moving right -> 9:16 crop follows it."""
    src = tmp_path / "lb.mp4"
    w, h, n = 640, 360, 60
    rng = np.random.default_rng(1)
    tex = cv2.resize(rng.random((24, 64)).astype(np.float32), (w, 270)) * 60 + 90
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)], stdin=subprocess.PIPE)
    for i in range(n):
        f = np.zeros((h, w), np.float32)
        img = tex.copy()
        x = int(80 + 480 * i / n)
        cv2.circle(img, (x + int(6 * np.sin(i)), 135), 40, 255 if i % 2 else 200, -1)   # flickering spray
        f[45:315] = img
        p.stdin.write(f.astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()
    out = tmp_path / "o.mp4"
    meta = ingest.ingest(str(src), str(out))
    assert meta["crop"] is not None and meta["crop"][1] >= 45 and meta["crop"][1] + meta["crop"][3] <= 315
    assert size_of(str(out)) == (1080, 1920)
    assert meta["pan"][-1] > meta["pan"][0] + 200          # crop pans right with the action
    fr = frames_of(str(out))
    assert min(f[:6].mean() for f in fr) > 40              # no black bar left at the top


def test_hdr_hlg_is_tonemapped_to_sdr(tmp_path):
    src = tmp_path / "hlg.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30:d=1", "-c:v", "libx265", "-x265-params", "log-level=error",
       "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
       str(src))
    assert ingest.probe(str(src))["hdr"]
    out = tmp_path / "o.mp4"
    meta = ingest.ingest(str(src), str(out))
    assert meta["hdr"]
    fr = frames_of(str(out))
    assert fr[0].std() > 30                                # not a washed-out flat grey
    trc = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                          "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip()
    assert trc == "bt709"


def test_rotation_metadata_is_applied(tmp_path):
    """Landscape-encoded clip flagged as rotated 90 deg must come out portrait without cropping it to a sliver."""
    raw = tmp_path / "raw.mp4"
    # top half white, bottom half black when upright (portrait 360x640) -> encode rotated as 640x360
    up = textured(640, 360)
    stored = cv2.rotate(up, cv2.ROTATE_90_CLOCKWISE)        # what the sensor wrote
    cv2.imwrite(str(tmp_path / "s.png"), stored)
    ff("-loop", "1", "-i", str(tmp_path / "s.png"), "-t", "1", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw))
    rot = tmp_path / "rot.mp4"
    ff("-display_rotation", "90", "-i", str(raw), "-c", "copy", str(rot))
    info = ingest.probe(str(rot))
    assert abs(info["rotation"]) == 90 and info["height"] > info["width"]
    out = tmp_path / "o.mp4"
    meta = ingest.ingest(str(rot), str(out))
    assert meta["pan"] is None                             # treated as portrait, not landscape
    f = frames_of(str(out))[0].astype(np.float32).mean(axis=(1, 2))
    assert f[:220].mean() - f[260:].mean() > 120           # upright: bright half on top, dark half kept


def test_photo_exif_orientation(tmp_path):
    from PIL import Image
    up = np.dstack([textured(800, 600)] * 3)                  # upright portrait: bright top, dark bottom
    stored = np.ascontiguousarray(np.rot90(up, 1))            # camera stored it sideways
    im = Image.fromarray(stored)
    exif = im.getexif(); exif[0x0112] = 6                    # 'rotate 90 CW to display'
    src = tmp_path / "p.jpg"
    im.save(src, exif=exif)
    out = tmp_path / "o.png"
    ingest.ingest(str(src), str(out))
    a = cv2.imread(str(out), cv2.IMREAD_GRAYSCALE).astype(np.float32)
    assert a.shape == (1920, 1080)
    assert a[:900].mean() > 180 and a[1020:].mean() < 70


def test_quality_gate_flags_low_res_dark_clip(tmp_path):
    src = tmp_path / "dim.mp4"                               # 240x426 night shot: dark but detailed
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "240x426",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)], stdin=subprocess.PIPE)
    rng = np.random.default_rng(4)
    for i in range(30):
        p.stdin.write(rng.integers(10, 40, (426, 240), dtype=np.uint8).tobytes())
    p.stdin.close(); p.wait()
    meta = ingest.ingest(str(src), str(tmp_path / "o.mp4"))
    codes = {w["code"] for w in meta["warnings"]}
    assert {"low_res", "too_dark"} <= codes


def test_quality_gate_quiet_on_good_clip(tmp_path):
    src = tmp_path / "ok.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1", "-pix_fmt", "yuv420p", str(src))
    assert ingest.ingest(str(src), str(tmp_path / "o.mp4"))["warnings"] == []


def test_short_clip_plays_slow_instead_of_freezing(tmp_path):
    import render
    assert render.clip_speed(2.0, 4.0) == .5
    assert render.clip_speed(1.0, 4.0) == .5          # floor: never a slideshow
    assert render.clip_speed(5.0, 4.0) == 1.0
    # a 1 s ramp clip played at 0.5x over 2 s keeps moving (no frozen second half) and blends frames
    src = tmp_path / "ramp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "108x192",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv444p", str(src)],
                         stdin=subprocess.PIPE)
    for i in range(30):
        p.stdin.write(np.full((192, 108), i * 8, np.uint8).tobytes())
    p.stdin.close(); p.wait()
    c = render.Clip(str(src), 30, speed=.5)
    lum = [float(c.frame(t).mean()) for t in np.arange(0, 2, 1 / 30)]
    assert all(b >= a - 1 for a, b in zip(lum, lum[1:]))   # monotonic: plays forward smoothly
    assert lum[45] > lum[30] + 20                           # still moving in the second half
    assert abs(lum[1] - (lum[0] + lum[2]) / 2) < 3          # in-between frame is a blend


def write_gray(path, frames, fps=30):
    h, w = frames[0].shape
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(path)],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()


def wall(w=760, h=360, seed=3):
    """A facade: window rows + soft texture; wider than the frame so the camera can shift across it."""
    rng = np.random.default_rng(seed)
    f = cv2.resize(rng.random((18, 38)).astype(np.float32), (w, h)) * 40 + 150
    for y in range(30, h - 60, 110):
        x = 20 + int(rng.integers(0, 30))
        while x < w - 60:                                # windows not on a strict grid (no aliasing in tests)
            f[y:y + 55, x:x + 55] = 40
            x += 80 + int(rng.integers(0, 50))
    return f


def boom_clip(base, x0, dx, cam, n=45, dirt=None):
    """640-wide view at camera offset `cam` of `base`, with a bright diagonal boom whose root swings from x0 by dx."""
    out = []
    for i in range(n):
        f = base.copy()
        if dirt is not None:
            f = f - dirt
        x = int(x0 + dx * np.sin(i / n * 2 * np.pi))
        cv2.line(f, (x, 360), (x + 120, 0), 245, 34)
        out.append(f[:, cam:cam + 640])
    return out


def test_landscape_pair_shares_one_window_on_the_surface_not_the_machine(tmp_path):
    """Real footage: the lift's boom is the biggest mover and sits in a different place on each visit; following
    the action framed the boom twice and the split sliced it. The pair gets one still window on the wall, offset by
    how far the camera moved between visits."""
    base = wall()
    dirt = np.zeros_like(base); dirt[:, 120:420] = 45                       # grime on the left half of the wall
    write_gray(tmp_path / "before.mp4", boom_clip(base, 470, 40, 40, dirt=dirt))
    write_gray(tmp_path / "after.mp4", boom_clip(base, 380, 60, 80))         # camera 40 px right, boom moved
    xb, xa = ingest.pair_window(str(tmp_path / "before.mp4"), str(tmp_path / "after.mp4"))
    cw = (1080 / 1920) / (640 / 360) / 2                                     # half the window, as a fraction
    assert xb + cw < 470 / 640 and xb - cw < 300 / 640                      # left of the boom, over the clean-up
    assert abs((xb - xa) * 640 - 40) < 8                                     # same wall in both: camera offset out
    out = tmp_path / "b.mp4"
    meta = ingest.ingest(str(tmp_path / "before.mp4"), str(out), fixed_x=xb)
    assert len(set(meta["pan"])) == 1                                         # held still, no pan


def test_unpairable_landscape_holds_still_away_from_what_moves(tmp_path):
    base = wall()
    write_gray(tmp_path / "c.mp4", boom_clip(base, 470, 80, 0))
    x = ingest.still_window(str(tmp_path / "c.mp4"))
    cw = (1080 / 1920) / (640 / 360) / 2
    assert x + cw < 470 / 640
    assert ingest.pair_window(str(tmp_path / "c.mp4"), str(tmp_path / "c.mp4")) is not None
    write_gray(tmp_path / "p.mp4", [np.full((640, 360), 120.)] * 10)          # portrait: not this helper's job
    assert ingest.still_window(str(tmp_path / "p.mp4")) is None


def test_landscape_photo_pair_shares_the_window_too(tmp_path):
    """Before/after photos (camera roll, 4:3 landscape) used to be centred on their own detail each; the pair gets
    the same window on the same surface as a video pair does."""
    from PIL import Image
    base = wall()
    dirt = np.zeros_like(base); dirt[:, 120:420] = 45
    b = boom_clip(base, 470, 40, 40, n=1, dirt=dirt)[0]
    a = boom_clip(base, 380, 60, 80, n=1)[0]
    for name, g in (("before.jpg", b), ("after.jpg", a)):
        Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGB").save(tmp_path / name, quality=95)
    xb, xa = ingest.pair_window(str(tmp_path / "before.jpg"), str(tmp_path / "after.jpg"))
    assert abs((xb - xa) * 640 - 40) < 8
    m1 = ingest.ingest(str(tmp_path / "before.jpg"), str(tmp_path / "b.png"), fixed_x=xb)
    m2 = ingest.ingest(str(tmp_path / "after.jpg"), str(tmp_path / "a.png"), fixed_x=xa)
    fb = cv2.imread(str(tmp_path / "b.png"), 0).astype(np.float32)
    fa = cv2.imread(str(tmp_path / "a.png"), 0).astype(np.float32)
    win = lambda f: (f[:900, :800] < 70).mean(0)                             # where the windows are, per column
    assert np.corrcoef(win(fb), win(fa))[0, 1] > .9                          # the same windows in both crops


def test_landscape_photo_pair_a_step_closer_still_shares_the_window_and_aligns(tmp_path):
    """The first real same-spot pair (a house wash) has the after shot ~10 % closer and well to the side. With a
    translation-only offset the two 9:16 windows landed on different windows of the wall (shift .21) and the pair
    lost its rinse reveal; the offset search now includes a step closer / further back."""
    from PIL import Image
    import align
    base = wall()                                                            # 360 x 1000
    dirt = np.zeros_like(base); dirt[:, 100:700] = 45
    b = (base - dirt)[:, 60:700]                                             # 640 wide view
    big = cv2.resize(base, None, fx=1.1, fy=1.1, interpolation=cv2.INTER_AREA)   # after: a step closer...
    y0 = (big.shape[0] - 360) // 2
    a = big[y0:y0 + 360, 200:840]                                            # ...and to the side
    for name, g in (("before.jpg", b), ("after.jpg", a)):
        Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGB").save(tmp_path / name, quality=95)
    xb, xa = ingest.pair_window(str(tmp_path / "before.jpg"), str(tmp_path / "after.jpg"))
    # the before window's centre column, in the after view: ((xb*640 + 60) * 1.1 - 200) / 640
    assert abs(xa - ((xb * 640 + 60) * 1.1 - 200) / 640) < .03
    ingest.ingest(str(tmp_path / "before.jpg"), str(tmp_path / "b.png"), fixed_x=xb)
    ingest.ingest(str(tmp_path / "after.jpg"), str(tmp_path / "a.png"), fixed_x=xa)
    rgb = lambda p: cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
    assert align.plan_alignment(rgb(tmp_path / "b.png"), rgb(tmp_path / "a.png"))["ok"]


def test_landscape_pair_a_step_to_the_side_picks_the_window_the_split_can_line_up(tmp_path):
    """Back on site a step to the side: one side of the after is closer than the other (perspective). The offset
    search still found the wall but put the window mid-frame, where the after is ~1.4x the before's scale (past
    align's 1.3x cap): the reel lost its split. A homography of the stills puts the window where the two visits
    are near the same scale and maps its centre into the after exactly."""
    from PIL import Image
    import align
    rng = np.random.default_rng(5)
    W_, H_ = 1280, 720
    g = cv2.resize(rng.random((72, 128)).astype(np.float32), (W_, H_)) * 90 + 80
    for _ in range(260):
        x, y = int(rng.integers(0, W_)), int(rng.integers(0, H_))
        cv2.rectangle(g, (x, y), (x + int(rng.integers(15, 70)), y + int(rng.integers(15, 70))),
                      float(rng.integers(20, 235)), -1)
    src = np.float32([[0, 0], [W_, 0], [W_, H_], [0, H_]])
    P = cv2.getPerspectiveTransform(src, np.float32([[-30, -20], [W_ - 165, 140], [W_ - 145, H_ - 125], [-30, H_ + 25]]))
    before = g - np.where(np.arange(W_) < W_ * .7, 35, 0)[None, :]            # grime on most of the wall
    after = cv2.warpPerspective(g, P, (W_, H_), borderMode=cv2.BORDER_REFLECT) * .9 + 20
    for name, a in (("before.jpg", before), ("after.jpg", after)):
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB").save(tmp_path / name, quality=95)
    xb, xa = ingest.pair_window(str(tmp_path / "before.jpg"), str(tmp_path / "after.jpg"))
    p = P @ (xb * W_, H_ / 2, 1)
    assert abs(xa - p[0] / p[2] / W_) < .005                                 # the same spot, through the perspective
    assert xb < .35                                                          # the near-same-scale (left) side
    ingest.ingest(str(tmp_path / "before.jpg"), str(tmp_path / "b.png"), fixed_x=xb)
    ingest.ingest(str(tmp_path / "after.jpg"), str(tmp_path / "a.png"), fixed_x=xa)
    rgb = lambda q: cv2.cvtColor(cv2.imread(str(q)), cv2.COLOR_BGR2RGB)
    assert align.plan_alignment(rgb(tmp_path / "b.png"), rgb(tmp_path / "a.png"))["ok"]


def _sharp_landscape(path, w, h):
    """Fine checkerboard (2 px squares at the source): survives a ~1x card, turns to mush when blown up 3x+."""
    y, x = np.mgrid[0:h, 0:w]
    a = (((x // 2 + y // 2) % 2) * 200 + 30).astype(np.uint8)
    cv2.imwrite(str(path), cv2.merge([a, a, a]))


def test_low_res_landscape_process_shot_is_framed_whole(tmp_path):
    src = tmp_path / "action1.jpg"
    _sharp_landscape(src, 1024, 435)                       # the real bank's wide spray photo size
    meta = ingest.ingest(str(src), str(tmp_path / "a.png"), fit=True)
    x, y, cw, ch = meta["framed"]
    assert abs(cw - 968 / 1080) < .01 and abs(ch - 774 / 1920) < .002 and .35 < y < .4 and (y + ch) * 1920 <= 1500
    assert not {w["code"] for w in meta["warnings"]} & {"low_res"}
    assert "landscape" in {w["code"] for w in meta["warnings"]}
    a = cv2.imread(str(tmp_path / "a.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32)
    assert a.shape == (1920, 1080)
    card = a[int(y * 1920) + 40:int((y + ch) * 1920) - 40, 100:980]
    bgr = a[100:400]
    assert card.std() > 40                                 # the pattern stays crisp at ~1x
    assert bgr.std() < 10 and bgr.mean() < card.mean()     # blurred, dimmed fill behind it
    # the same photo as a before/after (or without fit) keeps the full-bleed crop
    m2 = ingest.ingest(str(src), str(tmp_path / "b.png"))
    assert "framed" not in m2


def test_framing_rule():
    assert ingest.should_frame(1280, 720)                  # 720p landscape: framed
    assert not ingest.should_frame(1920, 1080)             # 1080p+: pan-crop follows the action
    assert not ingest.should_frame(3840, 2160)
    assert ingest.should_frame(3840, 1600)                 # wider than 2:1 at any size
    assert not ingest.should_frame(720, 1280)              # portrait never
    assert not ingest.should_frame(1000, 950)              # square-ish: crop is fine


def test_low_res_landscape_video_is_framed(tmp_path):
    src = tmp_path / "action2.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=1", "-pix_fmt", "yuv420p", str(src))
    meta = ingest.ingest(str(src), str(tmp_path / "o.mp4"), fit=True)
    assert meta["framed"] and meta["pan"] is None and meta["frames"] == 30
    assert size_of(str(tmp_path / "o.mp4")) == (1080, 1920)


def test_framed_photo_loses_its_white_reexport_border():
    rng = np.random.default_rng(3)
    a = rng.integers(0, 120, (435, 1024, 3)).astype(np.uint8)
    a[-8:] = 255; a[:, -14:] = 255                         # the real bank's brick photo: white frame, bottom + right
    assert ingest.trim_hairline(a).shape == (427, 1010, 3)
    sky = rng.integers(0, 255, (400, 800, 3)).astype(np.uint8)
    sky[:100] = 200                                        # flat sky running into the picture: not a border
    assert ingest.trim_hairline(sky).shape == sky.shape


def test_every_framed_shot_gets_the_same_card_centred_on_the_action(tmp_path):
    """4:3, 3:2 and 2.35:1 process photos: one card size and spot (no jump at the cuts); the crop of the wide
    one follows the detail (a busy patch near the right edge) instead of the middle."""
    rng = np.random.default_rng(5)
    geo = set()
    for name, (w, h) in {"a43": (1024, 768), "a32": (1024, 683), "awide": (1024, 435)}.items():
        a = np.full((h, w, 3), 110, np.uint8)
        a[:, int(w * .72):int(w * .95)] = rng.integers(0, 255, (h, int(w * .95) - int(w * .72), 3))
        cv2.imwrite(str(tmp_path / f"{name}.png"), a)
        m = ingest.ingest(str(tmp_path / f"{name}.png"), str(tmp_path / f"{name}.out.png"), fit=True)
        geo.add(tuple(m["framed"]))
        x0, y0, x1, y1 = m["card_crop"]
        assert abs((x1 - x0) * w / ((y1 - y0) * h) - ingest.CARD_ASPECT) < .02   # always the card's shape
        if name == "awide":
            assert x0 > .3 and x1 > .9                                    # slid toward the busy patch
    assert len(geo) == 1


def test_framed_photo_drifts_inside_its_card(tmp_path):
    """Run 35: a framed photo sat dead still for its whole slot (driveway: 4 s). Its crop now pushes in 5 % and pans
    into the slack the card's crop leaves; the start crop is the still the poster shows, and every crop stays inside."""
    src = tmp_path / "action1.jpg"
    _sharp_landscape(src, 1024, 435)                       # 2.35:1: 36 % horizontal slack
    meta = ingest.ingest(str(src), str(tmp_path / "a.png"), fit=True)
    d0, d1 = meta["card_drift"]
    assert os.path.exists(meta["card_src"])
    assert d0 == pytest.approx(meta["card_crop"], abs=1e-3)
    assert (d1[2] - d1[0]) == pytest.approx((d0[2] - d0[0]) / ingest.CARD_PUSH, rel=1e-3)
    assert abs((d1[0] + d1[2]) - (d0[0] + d0[2])) / 2 > .03      # it travels, not only zooms
    for c in (d0, d1):
        assert 0 <= c[0] < c[2] <= 1 and 0 <= c[1] < c[3] <= 1
    # a photo of the card's own shape has no slack: push-in only, centred
    s0, s1 = ingest.card_drift(1250, 1000)
    assert s1[0] > s0[0] and s1[2] < s0[2] and (s1[0] + s1[2]) / 2 == pytest.approx(.5)
    # even pace with soft ends, monotonic, never past the end
    xs = [ingest.drift_at(d0, d1, u)[0] for u in np.linspace(-.2, 1.2, 30)]
    assert xs[0] == d0[0] and xs[-1] == pytest.approx(d1[0])
    assert all((b - a) * (d1[0] - d0[0]) >= -1e-9 for a, b in zip(xs, xs[1:]))


def test_render_clip_moves_a_framed_photo_between_frames(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "render"))
    import render
    src = tmp_path / "action1.jpg"
    rng = np.random.default_rng(5)
    n = cv2.GaussianBlur(rng.random((480, 1100, 3)).astype(np.float32), (0, 0), 4)
    cv2.imwrite(str(src), cv2.normalize(n, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8))   # soft, high-contrast
    meta = ingest.ingest(str(src), str(tmp_path / "a.png"), fit=True)
    c = render.Clip(str(tmp_path / "a.png"), 30, card=dict(src=meta["card_src"], drift=meta["card_drift"], dur=4))
    f0, f1, f2 = c.frame(0).astype(np.float32), c.frame(1 / 30).astype(np.float32), c.frame(4).astype(np.float32)
    x, y, cw, ch = meta["framed"]
    box = (slice(int(y * 1920) + 30, int((y + ch) * 1920) - 30), slice(100, 980))
    still = cv2.cvtColor(cv2.imread(str(tmp_path / "a.png")), cv2.COLOR_BGR2RGB).astype(np.float32)
    assert np.abs(f0[box] - still[box]).mean() < 4          # starts on the poster still
    assert np.abs(f1[box] - f0[box]).mean() < 6             # one frame on: a small step, no jump
    assert np.abs(f2[box] - f0[box]).mean() > 15            # by the end of the slot it has visibly moved
    assert np.abs(f2[:200] - f0[:200]).mean() < 2           # the blurred backdrop holds still


def test_hairline_trim_takes_the_blend_line_and_a_border_a_corner_pokes_into():
    """Run 35: the real brick photo's 255 border ends in a 193 blend row before the picture (~60): left on, it drew a
    light line along the card's bottom edge. And a border with a bit of the photo poking into it still counts."""
    rng = np.random.default_rng(4)
    a = rng.integers(20, 110, (435, 1024, 3)).astype(np.uint8)
    a[-8:] = 255
    a[-9] = 193                                            # JPEG / resize blend between border and picture
    a[:, -12:] = 250
    a[:30, -12:-4] = rng.integers(20, 110, (30, 8, 3))     # a corner of the photo over 7 % of the border
    t = ingest.trim_hairline(a)
    assert t.shape == (426, 1012, 3)
    # flat sky into a picture is not a border (no jump), nor is a soft gradient
    sky = np.zeros((400, 900, 3), np.uint8) + np.linspace(200, 120, 400).astype(np.uint8)[:, None, None]
    assert ingest.trim_hairline(sky).shape == sky.shape


def test_iphone_heic_photos_are_read_like_jpegs(tmp_path):
    """iPhones save HEIC by default and the upload form takes .heic; without a decoder every iPhone photo job failed
    at the first Image.open (run 49). Same picture as HEIC and JPEG, rotated by EXIF: same upright pixels."""
    from PIL import Image
    assert ".heic" in ingest.IMAGE_EXT and ingest.color.pillow_heif is not None
    im = Image.new("RGB", (400, 300), (200, 30, 30))
    im.paste((30, 30, 200), (0, 0, 400, 60))                       # blue band along the top
    ex = Image.Exif()
    ex[0x0112] = 6                                                 # held upright: stored sideways
    for ext in ("heic", "jpg"):
        im.save(tmp_path / f"p.{ext}", exif=ex.tobytes(), quality=90)
    outs = {}
    for ext in ("heic", "jpg"):
        meta = ingest.ingest_image(str(tmp_path / f"p.{ext}"), str(tmp_path / f"{ext}.png"))
        outs[ext] = (meta["src_size"], cv2.imread(str(tmp_path / f"{ext}.png")).astype(np.float32))
    assert outs["heic"][0] == outs["jpg"][0] == [300, 400]
    assert np.abs(outs["heic"][1] - outs["jpg"][1]).mean() < 6
