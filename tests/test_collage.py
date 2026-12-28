"""Run 65: a before / after collage uploaded as the job's only picture is split into its two photos (render/collage.py)."""
import os, sys
import numpy as np
import pytest
from PIL import Image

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
