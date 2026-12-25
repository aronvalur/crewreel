"""Every process slot is optional in the job form, so any subset has to make a reel. Until run 50 a house wash with one
or two of its three process shots failed at the end of the render ("missing footage: action2")."""
import itertools
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_noprocess import meta  # noqa: E402

SLOTS = {"house-wash": 3, "roof": 2, "deck": 2, "windows": 2}


def test_any_subset_of_the_process_shots_makes_a_reel():
    for tpl, n in SLOTS.items():
        every = [f"action{i + 1}" for i in range(n)]
        for aligned in (True, False):
            full = meta(tpl, {"aligned": aligned})
            assert meta(tpl, {"aligned": aligned, "process": every}) == full            # nothing changes for a full job
            for k in range(1, n):
                for have in itertools.combinations(every, k):
                    r = meta(tpl, {"aligned": aligned, "process": list(have)})
                    used = {s for s in r["sources"] + r["srcs"] if s.startswith("action")}
                    assert used == set(have), (tpl, have, used)
                    assert {s for s in r["srcs"] if s.startswith("action")} == set(have)       # each one is really shown
                    # the method line still plays, and no line is squeezed into the one before it
                    assert not any(l.get("drop") for l in r["vo"])
                    assert [l.get("text") for l in r["vo"]] == [l.get("text") for l in full["vo"]]
                    gap = min(b["at"] - a["at"] for a, b in zip(r["vo"], r["vo"][1:]))
                    assert gap >= min(2.5, min(b["at"] - a["at"] for a, b in zip(full["vo"], full["vo"][1:]))), (tpl, have, r["vo"])
                    assert full["dur"] - 1.8 <= r["dur"] <= full["dur"]


def test_a_closer_shot_of_one_photo_keeps_a_lone_shots_length():
    """Run 59: one process photo gets a closer second shot of itself (render.py photo_detail: P.moments + P.detail). It
    cuts in, under the one step name, and the reel stays as long as with the photo alone (two shots would stretch the
    section to the template's full length: house wash +1.7 s of one picture). Two-slot templates take their own timing."""
    for tpl in SLOTS:
        one = meta(tpl, {"aligned": False, "process": ["action1"]})
        two = meta(tpl, {"aligned": False, "process": ["action1", "action2"], "moments": {"action2": "action1"},
                         "detail": "action2"})
        # two-slot templates (roof / deck / windows) fill both slots: their own timing, at most .4 s more than one shot
        assert one["dur"] <= two["dur"] <= one["dur"] + .5, (tpl, one["dur"], two["dur"])
        if SLOTS[tpl] == 3:
            assert two["dur"] == one["dur"], tpl
        assert {s for s in two["srcs"] if s.startswith("action")} == {"action1", "action2"}, tpl
