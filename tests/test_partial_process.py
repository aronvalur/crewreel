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
