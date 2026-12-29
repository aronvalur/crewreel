"""Run 66: an after that comes out darker than the before (past what any lift may give it) gets a crew hint, measured on
its highlights, never on whole-frame luma (fencehd's honest after reads 59 vs 132 on the median: more lawn)."""
import glob, os, sys
import numpy as np
import pytest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import match

BANK = os.path.join(ROOT, "footage_cc", "bank")


def scene(seed=0, top=235, size=(720, 1280)):
    """A wall in sun: mid-tones + some highlights whose 98th percentile sits near `top`."""
    r = np.random.default_rng(seed)
    w, h = size
    y, x = np.mgrid[0:h, 0:w] / max(w, h)
    a = 120 + 50 * np.sin(5 * x + 2 * y)[..., None] + r.normal(0, 8, (h, w, 3))
    a[: h // 8] = top                            # a bright band (trim, sky) that sets the highlights
    return np.clip(a, 0, 255).astype(np.uint8)


def lifted(img):
    return match.apply(img, match.level(img))


def test_underexposed_after_fires_even_after_its_lift():
    b = scene()
    a = (scene(1).astype(np.float32) * .55).astype(np.uint8)       # ~1 stop under: needs ~1.8x, the lift stops at 1.35x
    d = match.dim_after(lifted(b), lifted(a))
    assert d and d["before"] - d["after"] >= match.DIM_GAP and d["after"] < match.DIM_TOP
    assert all(r <= match.DIM_RATIO for r in d["ratio"])


def test_a_darker_framing_with_the_same_highlights_is_not_a_dark_after():
    b = scene()
    a = scene(2).copy()
    a[a.shape[0] // 3:] //= 3                    # two thirds of the frame is dark lawn / shade; the trim is as bright
    assert float(np.median(a)) < .6 * float(np.median(b))
    assert match.dim_after(lifted(b), lifted(a)) is None


def test_dimmer_highlights_at_the_same_mid_tones_are_not_a_dark_after():
    # the real siding pair: the after's white trim reads 178 vs 204, its wall as bright as the before's
    b = scene(top=235)
    a = scene(5, top=190)
    assert match.dim_after(b, a) is None


def test_a_small_gap_or_a_bright_after_never_fires():
    b = scene(top=250)
    assert match.dim_after(b, scene(3, top=230)) is None          # 20 under, still bright (deckport-like)
    assert match.dim_after(scene(top=205), scene(4, top=190)) is None  # under DIM_TOP but only 15 under the before
    assert match.dim_after(None, b) is None and match.dim_after(b, None) is None


def test_a_night_before_is_not_judged():
    night = (scene() // 6).astype(np.uint8)
    assert match.dim_after(night, (night // 2).astype(np.uint8)) is None


def bank_pairs():
    for d in sorted(glob.glob(os.path.join(BANK, "*"))):
        b, a = glob.glob(os.path.join(d, "before.*")), glob.glob(os.path.join(d, "after.*"))
        if b and a and not any(p.lower().endswith((".mp4", ".mov")) for p in b + a) \
                and not os.path.basename(d).startswith("roll_"):
            yield os.path.basename(d), b[0], a[0]


@pytest.mark.skipif(not os.path.isdir(BANK), reason="real bank not fetched (scripts/realbank.py fetch)")
def test_no_honest_bank_after_is_called_dark_and_the_darkened_one_is():
    import color, roll
    seen = 0
    for name, b, a in bank_pairs():
        B, A = color.load_photo(b), color.load_photo(a)
        assert match.dim_after(lifted(B), lifted(A)) is None, name
        seen += 1
        if name == "stuccohd":
            D = np.asarray(roll.darker(Image.fromarray(A)))
            assert match.dim_after(lifted(B), lifted(D)), "roll 'dark' (stuccohd after at -55 %) must fire"
    assert seen >= 10


def test_the_hint_is_ranked_right_after_not_lined_up_on_the_job_page():
    src = open(os.path.join(ROOT, "web", "lib", "hints.ts")).read()
    assert 'const FIRST = ["not_lined_up", "dark_after"];' in src
