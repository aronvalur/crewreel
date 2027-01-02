"""Run 65: a before / after collage uploaded as the job's only picture is split into its two photos (render/collage.py)."""
import os, sys
import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import collage

RAW = os.path.join(ROOT, "footage_cc", "raw")
# the bank's real contractor collages: id -> (side, divider px measured by eye on the full-size picture)
REAL = {"3a3f2ce1-5d6a-499b-b900-43d53a7161f7": ("v", 477), "acc0b991-6109-41af-bd03-8902a00f84f4": ("v", 512),
        "6d9ba356-c932-4a06-a3fd-0982baf8a8b4": ("h", 512), "6f6af1e2-5e36-404f-8f1b-004016e20665": ("h", 482),
        "89fd1051-a878-483c-89f1-217ec24e6fbb": ("h", 500), "c0528382-d9f2-444e-8714-2745caebc363": ("h", 509),
        "f8d55757-909b-4a7c-9452-b2dd6556e344": ("h", 510), "e179cbb3-aaf9-4804-acad-a10c9e28f0e7": ("v", 456),
        "6f91d54c-ecb1-4e1c-b576-80d57ff19a17": ("h", 434)}
PLAIN = ["023d9070-04bc-4494-83d4-710f7a3ff39e", "0eb192c3-5048-4262-8d8a-be5aef22d12e", "324be9bb-1d57-40e8-9cf4-39558318b4af",
         "a67a2fd5-9804-4ee8-81e8-5933a923dce4", "c23a5a32-6272-45e6-a083-414b559aa665", "e7d028de-5b43-407f-9020-6c7f1a34a340",
         "f7676316-4208-4afd-b90b-1998816ef175", "a959a650-f31e-45b1-9cc1-72abd20b202d"]


def scene(w, h, seed):
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w] / max(w, h)
    ph = r.uniform(0, 6, 3)
    a = np.stack([110 + 60 * np.sin(5 * x + ph[0] + 3 * y), 120 + 50 * np.cos(4 * y + ph[1]),
                  90 + 40 * np.sin(3 * (x - y) + ph[2])], -1)
    return np.clip(a + r.normal(0, 10, a.shape), 0, 255).astype(np.uint8)


@pytest.mark.parametrize("gutter,side", [((255, 255, 255), "v"), ((0, 0, 0), "h"), ((200, 30, 30), "v"), (None, "h")])
def test_synthetic_collages_split_at_their_divider(gutter, side):
    a, b = scene(800, 600, 1), scene(800, 600, 2)
    g = 0 if gutter is None else 14
    if side == "v":
        c = np.concatenate([a, np.full((600, g, 3), gutter or 0, np.uint8), b], axis=1)
    else:
        c = np.concatenate([a, np.full((g, 800, 3), gutter or 0, np.uint8), b], axis=0)
    d = collage.divider(c)
    assert d and d[0] == side and abs(d[1] - 600 * (side == "h") - 800 * (side == "v")) <= 3, d
    bh, ah = collage.split(c)
    assert abs(bh.astype(float).mean() - a.astype(float).mean()) < 4   # the before half is the first photo
    assert abs(ah.astype(float).mean() - b.astype(float).mean()) < 4


def test_one_photo_is_not_a_collage():
    assert collage.divider(scene(1200, 900, 3)) is None


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_real_contractor_collages_split_where_they_were_joined():
    for k, (side, at) in REAL.items():
        a = np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB"))
        d = collage.divider(a)
        assert d and d[0] == side and d[1] - 8 <= at <= d[2] + 8, (k, d)
    for k in PLAIN:                                  # ordinary photos (decks, a spray, a soap close-up, a window)
        assert collage.divider(np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB"))) is None, k


def test_split_sources_only_when_the_pair_is_one_picture(tmp_path):
    c = np.concatenate([scene(800, 600, 4), np.full((600, 12, 3), 255, np.uint8), scene(800, 600, 5)], axis=1)
    p = tmp_path / "before.jpg"
    Image.fromarray(c).save(p, quality=92)
    other = tmp_path / "after.jpg"
    Image.fromarray(scene(800, 600, 6)).save(other)
    out, info = collage.split_sources({"before": str(p)}, str(tmp_path / "c"))
    assert info and info["side"] == "v" and out["after"].endswith("after.png")
    assert Image.open(out["before"]).width < 800 and Image.open(out["after"]).width < 800
    same, info2 = collage.split_sources({"before": str(p), "after": str(p)}, str(tmp_path / "d"))
    assert info2 and same["after"] != str(p)                          # the same collage in both slots
    keep, none = collage.split_sources({"before": str(p), "after": str(other)}, str(tmp_path / "e"))
    assert none is None and keep["before"] == str(p)                  # a real pair: never cut


def test_worker_says_what_to_do_when_the_one_picture_does_not_split(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "worker"))
    import worker
    f = worker.failure(str(tmp_path), "SystemExit: missing footage: after in /x (the before is not a before / after collage)")
    assert f["bad"] == ["after"] and "after photo" in f["error"]


def test_render_refuses_a_lone_plain_photo_with_a_clear_message(tmp_path):
    """No after and the before doesn't split: render.py stops at once with the message the worker turns into advice."""
    import subprocess
    foot = tmp_path / "foot"
    foot.mkdir()
    Image.fromarray(scene(1200, 900, 7)).save(foot / "before.jpg")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "driveway"),
                        str(foot), str(tmp_path / "out.mp4")], capture_output=True, text=True, timeout=120)
    assert r.returncode != 0 and "not a before / after collage" in r.stderr


def test_before_during_after_strip_gives_the_middle_as_the_process_photo(tmp_path):
    """Run 65: a three-panel collage (before | during | after): first and last are the pair, the middle one is the
    process photo when the crew sent none; a crew's own process photos are never replaced."""
    ps = [scene(360, 640, s) for s in (11, 12, 13)]
    g = np.full((640, 8, 3), 255, np.uint8)
    c = np.concatenate([ps[0], g, ps[1], g, ps[2]], axis=1)
    side, got = collage.panels(c)
    assert side == "v" and len(got) == 3
    for p, want in zip(got, ps):
        assert abs(p.astype(float).mean() - want.astype(float).mean()) < 4
    p = tmp_path / "before.jpg"
    Image.fromarray(c).save(p, quality=92)
    out, info = collage.split_sources({"before": str(p)}, str(tmp_path / "c"))
    assert info["panels"] == 3 and out["action1"].endswith("action1.png")
    own = tmp_path / "action1.jpg"
    Image.fromarray(scene(400, 300, 14)).save(own)
    out, info = collage.split_sources({"before": str(p), "action1": str(own)}, str(tmp_path / "d"))
    assert out["action1"] == str(own) and "action2" not in out


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_real_two_photo_collages_stay_two_panels():
    for k in REAL:
        got = collage.panels(np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB")))
        assert got and len(got[1]) == 2, k


# ---- run 67: 2 x 2 grids (two before / afters of one job in one picture) ----

def spot(seed, w=500, h=500):
    """A made-up spot of a job: a textured wall with a few hard-edged shapes (windows, a door) where they are."""
    r = np.random.default_rng(seed)
    a = scene(w, h, seed).astype(np.int16) + r.integers(-50, 50, 3)     # each spot in its own light
    for _ in range(6):
        x0, y0 = r.integers(0, w - 80), r.integers(0, h - 80)
        a[y0:y0 + r.integers(40, 160), x0:x0 + r.integers(40, 160)] = r.integers(0, 255, 3)
    return np.clip(a, 0, 255).astype(np.uint8)


def cleaned(a, dx=4):
    """The same spot after the wash: brighter, less yellow, framed a few px off."""
    b = np.roll(a.astype(np.int16), dx, axis=1) + np.array([45, 40, 25])
    return np.clip(b, 0, 255).astype(np.uint8)


def grid4(cells, gutter=10, fill=255):
    h, w = cells[0].shape[:2]
    gv = np.full((h, gutter, 3), fill, np.uint8)
    rows = [np.concatenate([cells[0], gv, cells[1]], 1), np.concatenate([cells[2], gv, cells[3]], 1)]
    return np.concatenate([rows[0], np.full((gutter, rows[0].shape[1], 3), fill, np.uint8), rows[1]], 0)


@pytest.mark.parametrize("layout,gutter", [("rows", 10), ("cols", 10), ("rows", 0), ("cols", 0)])
def test_a_grid_is_four_photos_and_pairs_the_same_spots(layout, gutter):
    """Run 67: a 2 x 2 went through as two halves, each two photos stacked with the gutter between them."""
    b1, b2 = spot(21), spot(22)
    a1, a2 = cleaned(b1), cleaned(b2, -3)
    cells = [b1, a1, b2, a2] if layout == "rows" else [b1, b2, a1, a2]
    g = collage.grid(grid4(cells, gutter, 0 if gutter == 0 else 255))
    assert g and g["by"] == layout and g["how"] == "likeness", g and (g["by"], g["how"], g.get("score"))
    for c in g["cells"]:
        assert 480 <= c.shape[0] <= 500 and 480 <= c.shape[1] <= 500           # one photo each, gutter shaved
    b, a = g["pairs"][0]
    assert {b, a} in ({0, 1}, {2, 3}) if layout == "rows" else {b, a} in ({0, 2}, {1, 3})
    assert b < a                                                           # left / top = before


def test_a_grid_with_no_clear_pairing_still_gives_one_photo_per_slot():
    cells = [spot(s) for s in (31, 32, 33, 34)]                           # four unrelated photos
    g = collage.grid(grid4(cells))
    assert g and g["how"] in ("one pair", "convention")
    b, a = g["pairs"][0]
    assert b < a and ({b, a} in ({0, 1}, {2, 3}) if g["by"] == "rows" else {b, a} in ({0, 2}, {1, 3}))
    if g["how"] == "convention":
        assert g["by"] == "cols"                                          # top = before


@pytest.mark.skipif(not __import__("shutil").which("tesseract"), reason="no tesseract")
def test_burned_labels_decide_a_grid():
    from PIL import ImageDraw, ImageFont
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 60)
    except OSError:
        pytest.skip("no font")
    cells = [spot(s) for s in (41, 42, 43, 44)]                           # nothing lines up: only the words say
    words = ["BEFORE", "AFTER", "BEFORE", "AFTER"]
    out = []
    for c, w in zip(cells, words):
        im = Image.fromarray(c)
        ImageDraw.Draw(im).text((20, 410), w, fill=(255, 255, 255), font=f, stroke_width=3, stroke_fill=(0, 0, 0))
        out.append(np.asarray(im))
    g = collage.grid(grid4(out))
    assert g and g["how"] == "labels" and g["by"] == "rows"


def test_split_sources_of_a_grid_gives_one_photo_per_slot(tmp_path):
    b1, b2 = spot(51), spot(52)
    c = grid4([b1, cleaned(b1), b2, cleaned(b2)])
    p = tmp_path / "before.jpg"
    Image.fromarray(c).save(p, quality=92)
    out, info = collage.split_sources({"before": str(p)}, str(tmp_path / "c"))
    assert info["grid"] == "rows" and info["panels"] == 4 and "action1" not in out
    for n in ("before", "after"):
        assert max(Image.open(out[n]).size) <= 500


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_real_two_photo_collages_and_photos_are_not_grids():
    for k in list(REAL) + PLAIN:
        assert collage.grid(np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB"))) is None, k


BANK = os.path.join(ROOT, "footage_cc", "bank")


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
@pytest.mark.parametrize("job", ["drivehd", "roofhd", "windowshd", "deckhd", "door"])
@pytest.mark.parametrize("layout", ["rows", "cols"])
def test_real_jobs_in_a_grid_pair_up_right(job, layout):
    """Two spots of one real job (its left / right 45 %), before and after, in a collage app's 2 x 2 with a gutter:
    the reel's pair is a before and the after of the SAME spot (or, when it can't tell, the stated convention)."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import roll
    b1, a1, b2, a2 = roll.two_spots(job)
    cells = [b1, a1, b2, a2] if layout == "rows" else [b1, b2, a1, a2]
    g = collage.grid(np.asarray(roll.grid4(cells, 10, side=1400)))
    assert g and g["by"] == layout, g and (g["by"], g["how"], g.get("score"))


# ---- run 67: a before / after VIDEO (CapCut-style, two clips in one frame) ----

def _ff(*a):
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)


def test_a_side_by_side_video_is_cut_into_its_two_clips(tmp_path):
    p = str(tmp_path / "before.mp4")
    _ff("-f", "lavfi", "-i", "life=s=480x540:r=15:ratio=.5:mold=8:life_color=0xcc8844:death_color=0x223344,format=yuv420p", "-f", "lavfi", "-i", "testsrc2=s=480x540:r=15",
        "-filter_complex", "color=white:s=12x540:r=15[g];[0:v][g][1:v]hstack=3", "-t", "2", "-pix_fmt", "yuv420p", p)
    out, info = collage.split_sources({"before": p}, str(tmp_path / "c"))
    assert info and info["video"] and info["side"] == "v" and abs(info["at"] - 486) <= 8
    import ingest
    for n in ("before", "after"):
        i = ingest.probe(out[n])
        assert out[n].endswith(n + ".mp4") and 440 <= i["width"] <= 480 and i["height"] == 540 and i["duration"] > 1.5


def test_an_ordinary_video_is_not_cut(tmp_path):
    p = str(tmp_path / "before.mp4")
    _ff("-f", "lavfi", "-i", "mandelbrot=s=960x540:r=15", "-t", "2", "-pix_fmt", "yuv420p", p)
    out, info = collage.split_sources({"before": p}, str(tmp_path / "c"))
    assert info is None and out == {"before": p}
    other = str(tmp_path / "after.mp4")
    _ff("-f", "lavfi", "-i", "testsrc2=s=960x540:r=15", "-t", "1", "-pix_fmt", "yuv420p", other)
    out, info = collage.split_sources({"before": p, "after": other}, str(tmp_path / "d"))
    assert info is None                                               # a real pair of clips: never touched


# ---- run 69: a butted 2 x 2 (no gutter) whose cells meet on weak seams ----

@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
@pytest.mark.parametrize("job", ["drivehd", "roofhd", "deckhd", "stuccohd", "pool", "deck2", "roof", "windowshd"])
def test_real_jobs_in_a_butted_grid_give_one_photo_per_slot(job):
    """Run 67 left these as two wide halves (each two photos side by side): the cross seam was too weak for divider().
    Both halves show it at the SAME line, at their middle (collage._shared_cut); drivehd's grid has no divider at all."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import roll
    b1, a1, b2, a2 = roll.two_spots(job)
    g = collage.grid(np.asarray(roll.grid4([b1, b2, a1, a2], 0, side=1400)))
    assert g and g["by"] == "cols", g and (g["by"], g["how"])
    for c in g["cells"]:
        assert .9 < c.shape[1] / c.shape[0] < 1.1


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_no_shared_middle_seam_in_real_collages_or_plain_photos():
    for k in list(REAL) + PLAIN:
        a = np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB"))
        assert collage._butted(a) is None, k
        h = collage.split(a)
        if h:
            assert collage._shared_cut(h, 0) is None and collage._shared_cut(h, 1) is None, k


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
def test_split_sources_of_a_butted_grid_with_no_divider(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import roll
    b1, a1, b2, a2 = roll.two_spots("drivehd")
    p = str(tmp_path / "grid.jpg")
    roll.grid4([b1, b2, a1, a2], 0, side=1400).save(p, quality=90)
    assert collage.divider(np.asarray(Image.open(p).convert("RGB"))) is None
    out, info = collage.split_sources({"before": p}, str(tmp_path / "c"))
    assert info and info["grid"] == "cols" and info["panels"] == 4 and info["at"] == 700
    for n in ("before", "after"):
        w, h = Image.open(out[n]).size
        assert .9 < w / h < 1.1


# ---- run 69: a diagonal before / after (a collage app's slanted template) ----

def _diagonal(job, size=(1080, 1080), t=.62, b=.38, horiz=False, gutter=10):
    W, H = size
    B = Image.open(os.path.join(BANK, job, "before.jpg")).convert("RGB").resize(size)
    A = Image.open(os.path.join(BANK, job, "after.jpg")).convert("RGB").resize(size)
    p = [(W * t, 0), (W, 0), (W, H), (W * b, H)] if not horiz else [(0, H * t), (0, H), (W, H), (W, H * b)]
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(p, fill=255)
    c = B.copy()
    c.paste(A, (0, 0), m)
    ImageDraw.Draw(c).line([p[0], p[3]], fill="white", width=gutter)
    return np.asarray(c)


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
@pytest.mark.parametrize("job", ["drivehd", "sidinghd", "windowshd", "stuccohd"])
@pytest.mark.parametrize("kw", [{}, dict(t=.7, b=.4), dict(horiz=True, size=(1080, 1350))])
def test_a_diagonal_collage_gives_a_photo_from_each_side(job, kw):
    """Was one photo, and the job was refused for a missing after. The two photos are the biggest straight rectangles
    either side of the slanted gutter (left / top = before)."""
    a = _diagonal(job, **kw)
    sl = collage.slanted(a)
    assert sl and sl[0] == ("h" if kw.get("horiz") else "v")
    n = a.shape[0] if kw.get("horiz") else a.shape[1]
    t, b = kw.get("t", .62), kw.get("b", .38)
    assert abs(sl[1] - t * n) <= .02 * n and abs(sl[2] - b * n) <= .02 * n
    side, ps = collage.panels(a)
    assert side == sl[0] and len(ps) == 2
    if side == "v":
        assert ps[0].shape[1] <= b * n and ps[1].shape[1] <= (1 - t) * n
    else:
        assert ps[0].shape[0] <= b * n and ps[1].shape[0] <= (1 - t) * n


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_no_slanted_gutter_in_real_photos_or_straight_collages():
    for k in list(REAL) + PLAIN:
        assert collage.slanted(np.asarray(Image.open(os.path.join(RAW, k + ".jpg")).convert("RGB"))) is None, k


# ---- run 74: bigger grids (three / four before / afters in one picture: 2 x 3, 3 x 2, 2 x 4, 4 x 2) ----

def gridn(cells, cols, gutter=10, fill=255):
    h, w = cells[0].shape[:2]
    rows = []
    for r in range(len(cells) // cols):
        row = []
        for c in range(cols):
            row += [cells[r * cols + c]] + ([np.full((h, gutter, 3), fill, np.uint8)] if c < cols - 1 and gutter else [])
        rows.append(np.concatenate(row, 1))
    out = []
    for i, row in enumerate(rows):
        out += [row] + ([np.full((gutter, row.shape[1], 3), fill, np.uint8)] if i < len(rows) - 1 and gutter else [])
    return np.concatenate(out, 0)


def _pairs(n, seed):
    bs = [spot(seed + i, 420, 420) for i in range(n)]
    return bs, [cleaned(b, 3 - i) for i, b in enumerate(bs)]


@pytest.mark.parametrize("cols,rows,gutter", [(2, 3, 10), (3, 2, 10), (2, 3, 0), (3, 2, 0), (2, 4, 8), (4, 2, 8)])
def test_a_bigger_grid_is_one_photo_per_cell_and_pairs_across_its_two_side(cols, rows, gutter):
    """Run 74: a six-photo grid went through grid() as a 2 x 2 and the reel's before was two photos and a gutter."""
    n = max(cols, rows)
    bs, afs = _pairs(n, 60)
    cells = [x for p in zip(bs, afs) for x in p] if cols == 2 else bs + afs
    c = gridn(cells, cols, gutter, 0 if gutter == 0 else 255)
    g = collage.multi(c)
    assert g and g["shape"] == (cols, rows) and len(g["cells"]) == cols * rows
    for cell in g["cells"]:
        assert 395 <= cell.shape[0] <= 420 and 395 <= cell.shape[1] <= 420, cell.shape   # one photo, gutter shaved
    want = [(2 * r, 2 * r + 1) for r in range(rows)] if cols == 2 else [(k, cols + k) for k in range(cols)]
    assert sorted(g["pairs"]) == want and g["by"] == ("rows" if cols == 2 else "cols")
    side, ps = collage.panels(c)
    assert len(ps) == 2 and all(max(p.shape[:2]) <= 420 for p in ps)


def test_a_2x2_grid_and_two_photo_collages_are_not_bigger_grids():
    b1, b2 = spot(71), spot(72)
    assert collage.multi(grid4([b1, cleaned(b1), b2, cleaned(b2)])) is None
    assert collage.multi(grid4([b1, cleaned(b1), b2, cleaned(b2)], 0, 0)) is None
    a, b = scene(800, 600, 1), scene(800, 600, 2)
    assert collage.multi(np.concatenate([a, np.full((600, 14, 3), 255, np.uint8), b], 1)) is None
    bs, afs = _pairs(3, 73)
    assert collage.multi(gridn(bs + afs, 6)) is None                       # one row of six: not a grid of pairs
    assert collage.multi(gridn(bs, 3)) is None                             # a before | during | after strip


def test_split_sources_of_a_six_photo_grid_gives_one_photo_per_slot(tmp_path):
    bs, afs = _pairs(3, 80)
    p = tmp_path / "before.jpg"
    Image.fromarray(gridn([x for q in zip(bs, afs) for x in q], 2)).save(p, quality=92)
    out, info = collage.split_sources({"before": str(p)}, str(tmp_path / "c"))
    assert info["panels"] == 6 and info["shape"] == [2, 3] and info["grid"] == "rows" and "action1" not in out
    for n in ("before", "after"):
        assert max(Image.open(out[n]).size) <= 420


@pytest.mark.skipif(not __import__("shutil").which("tesseract"), reason="no tesseract")
def test_burned_labels_turn_a_bigger_grids_pairs_round():
    from PIL import ImageFont
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 56)
    except OSError:
        pytest.skip("no font")
    bs, afs = _pairs(3, 90)
    cells = [x for q in zip(afs, bs) for x in q]                           # AFTER on the left this time
    out = []
    for c, w in zip(cells, ["AFTER", "BEFORE"] * 3):
        im = Image.fromarray(c)
        ImageDraw.Draw(im).text((20, 340), w, fill=(255, 255, 255), font=f, stroke_width=3, stroke_fill=(0, 0, 0))
        out.append(np.asarray(im))
    g = collage.multi(gridn(out, 2))
    assert g and g["how"] == "labels" and all(b % 2 == 1 and a == b - 1 for b, a in g["pairs"])


@pytest.mark.skipif(not os.path.isdir(RAW), reason="real bank not fetched")
def test_no_bigger_grid_in_real_collages_plain_photos_or_bank_pictures():
    import glob
    fs = [os.path.join(RAW, k + ".jpg") for k in list(REAL) + PLAIN] + glob.glob(os.path.join(BANK, "*", "*.jpg"))
    for f in fs:
        if "grid6" in f:
            continue
        assert collage.multi(np.asarray(Image.open(f).convert("RGB"))) is None, f


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
@pytest.mark.parametrize("job", ["drivehd", "roofhd", "windowshd", "deckhd", "stuccohd", "door"])
@pytest.mark.parametrize("cols", [2, 3])
def test_real_jobs_in_a_six_photo_grid_give_one_photo_per_slot(job, cols):
    """Three spots of one real job (its left / middle / right 30 %), before and after, in a collage app's 2 x 3 / 3 x 2
    with a gutter."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import roll
    B, A = roll.three_spots(job)
    cells = [x for p in zip(B, A) for x in p] if cols == 2 else B + A
    g = collage.multi(np.asarray(roll.gridn(cells, cols, 5 - cols, 10, side=1400)))
    assert g and g["shape"] == (cols, 5 - cols), g and g["shape"]
    for c in g["cells"]:
        assert .85 < c.shape[1] / c.shape[0] < 1.15, c.shape


@pytest.mark.skipif(not os.path.isdir(os.path.join(BANK, "drivehd")), reason="real bank not fetched")
def test_real_butted_six_photo_grids_are_read_right_or_left_alone():
    """No gutter: two neighbouring spots of one drive / wall can meet with no edge at all, and a window's frame at a
    third of the picture is a full-length seam too (line inference tried and dropped in run 74: it read the bank's
    butted 2 x 2 windows grid as 4 x 2). So a butted grid is read only when every line shows; never as the wrong shape."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import roll
    read = 0
    for job in ["drivehd", "roofhd", "windowshd", "deckhd", "stuccohd", "door"]:
        B, A = roll.three_spots(job)
        for cols in (2, 3):
            cells = [x for p in zip(B, A) for x in p] if cols == 2 else B + A
            g = collage.multi(np.asarray(roll.gridn(cells, cols, 5 - cols, 0, side=1400)))
            assert g is None or g["shape"] == (cols, 5 - cols), (job, cols, g["shape"])
            read += g is not None
    assert read >= 8, read
