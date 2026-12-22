"""The pay-off audit (render.Payoff): how much of its own light the before and the after keep on screen. Run 51 found the
driveway's after playing at 61 % under a caption's scrim, darker than the dirty before; contact sheets had hidden it for
five runs. Every render now measures it and writes it to <reel>.meta.json."""
import os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import render  # noqa: E402

H, W = render.H, render.W


class Flat:
    """stand-in for render.Clip: one flat grey picture"""
    def __init__(self, v): self.v, self.proc = v, None
    def frame(self, t): return np.full((H, W, 3), self.v, np.uint8)


def run(tmp_path, frames, overlay=None, end=None):
    d = tmp_path / "ov"; d.mkdir(exist_ok=True)
    o = np.zeros((H, W, 4), np.uint8)
    if overlay is not None:
        o[overlay[0]:overlay[1]] = (0, 0, 0, overlay[2])            # a black band at that alpha
    Image.fromarray(o, "RGBA").save(d / "0000.png")
    plan = {"frames": [{"layers": L, "ov": 0} for L in frames], "meta": {"end": end}}
    return render.composite(str(d), plan, {"before": Flat(90), "after": Flat(170)}, str(tmp_path / "r.mp4"), 30)


def test_untouched_after_keeps_all_its_light(tmp_path):
    p = run(tmp_path, [[{"src": "after", "t": 0}]] * 9)
    assert p["after"]["keep"] > .99 and p["after"]["covered"] == 0 and abs(p["after"]["luma"] - 170) < 2
    assert "before" not in p


def test_a_scrim_over_the_after_is_measured(tmp_path):
    """the run-51 bug in miniature: a half-black band over the bottom 40 % of the reveal"""
    p = run(tmp_path, [[{"src": "after", "t": 0}]] * 9, overlay=(int(H * .6), H, 128))
    assert .75 < p["after"]["keep"] < .85 and .38 < p["after"]["covered"] < .42


def test_dim_counts_and_cards_and_blurred_backdrops_do_not(tmp_path):
    p = run(tmp_path, [[{"src": "after", "t": 0, "dim": .4}]] * 3)
    assert abs(p["after"]["keep"] - .6) < .02                       # a dimmed after is a dimmed pay-off
    end_card = [[{"src": "after", "t": 0, "blur": 40}, {"src": "before", "t": 0, "box": [100, 100, 880, 800]}]] * 3
    assert run(tmp_path, end_card, end=0) == {}                     # the end card (META.end on): backdrop and tiles aren't the reveal
    p = run(tmp_path, end_card)
    assert "after" not in p                                         # a blurred backdrop never counts
    assert abs(p["before"]["share"] - 880 * 800 / (1080 * 1920)) < .02 and p["before"]["keep"] > .99


def test_stacked_cards_are_measured_with_their_share_of_the_screen(tmp_path):
    """Run 53: stacked reveals (two cards on a dark ground) weren't measured at all. Each card is its half, with the share of
    the screen it gets; a plate over part of the after card is counted against it."""
    cards = [{"color": "#101010"}, {"src": "before", "t": 0, "box": [40, 200, 1000, 700]},
             {"src": "after", "t": 0, "box": [40, 1000, 1000, 700]}]
    p = run(tmp_path, [cards] * 6, overlay=(1000, 1175, 160))       # a dark band over the after card's top quarter
    share = 1000 * 700 / (1080 * 1920)
    assert abs(p["before"]["share"] - share) < .02 and abs(p["after"]["share"] - share) < .02
    assert p["before"]["keep"] > .99 and .7 < p["after"]["keep"] < .85 and .2 < p["after"]["covered"] < .3
    full = run(tmp_path, [[{"src": "after", "t": 0}]] * 3)
    assert full["after"]["share"] == 1


def test_a_wipe_measures_only_the_after_that_shows(tmp_path):
    """before on top of the after over the left 30 %: those pixels aren't the after's; the rest are untouched"""
    p = run(tmp_path, [[{"src": "after", "t": 0}, {"src": "before", "t": 0, "mask": [0, .3]}]] * 3)
    assert p["after"]["keep"] > .99 and p["after"]["covered"] == 0


def test_bank_audit_bar():
    """realbank.py audit: the bar every bank reel's after must clear (keep, plates, time on screen); a darker after than
    before is not a fault (clean wood is darker than grey weathered wood: real fencehd 118 vs 150)."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import realbank
    good = {"after": dict(secs=3.8, keep=.99, low=.99, covered=.02, luma=118, share=.27), "before": dict(luma=150)}
    assert realbank.payoff_faults(good) == []
    assert realbank.payoff_faults({"after": dict(good["after"], keep=.61, low=.6, covered=.4)}) != []      # the run-51 driveway
    assert realbank.payoff_faults({"after": dict(good["after"], secs=1.0)}) != []
    assert realbank.payoff_faults({"before": {}}) != [] and realbank.payoff_faults(None) != []
