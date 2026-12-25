"""Which corner the hook's AFTER peek takes (run 59): the right one, unless the crew in the hook's picture is under it and
the left is clearly freer. On the real windows set the card sat on the washer's face once the hook moved off it."""
import json, os, subprocess
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JS = """
const { chromium } = require('playwright');
(async () => {
  const cases = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + process.cwd() + '/templates/windows/index.html');
  const r = await p.evaluate(cs => cs.map(([P, y0]) => M.peekX(P, y0)), cases);
  console.log(JSON.stringify(r)); await b.close();
})();"""

RIGHT, LEFT = 1080 - 72 - 340, 72
WASHER = [[.509, .124, .701, .403]]        # windowshd before in render space (his upper body; the frame cuts the rest)


def sides(cases):
    return json.loads(subprocess.run(["node", "-e", JS, json.dumps(cases)], capture_output=True, text=True,
                                     check=True, cwd=ROOT).stdout)


def test_peek_side():
    got = sides([
        [{}, 330],                                                   # nobody: right
        [{"crewAt": {"before": WASHER}}, 330],                      # his head under the right card, top: left
        [{"crewAt": {"before": WASHER}}, 1920 - 600 - 480],         # card low, he is high: right
        [{"crewAt": {"before": [[.05, .1, .95, .9]]}}, 330],        # someone across the whole frame: no freer side
        [{"crewAt": {"before": [[.75, .5, .78, .6]]}}, 330],        # a sliver at the edge of the card: right
        [{"crewAt": {"before": WASHER}, "feedShift": {"before": 700}}, 330],   # feed: picture lowered past the card
    ])
    assert got == [RIGHT, LEFT, RIGHT, RIGHT, RIGHT, RIGHT]


def test_peek_side_on_the_stacked_hook():
    """Stacked hook: the peek overlaps the before card; the crew is mapped from the wide before into the card."""
    card = lambda boxes, fx=.5: {"stackHook": True, "stacked": True, "wideFx": {"before": fx},
                                 "crewAt": {"beforeWide": {"boxes": boxes, "aspect": 4 / 3}}}
    y0 = 1920 - 600 - 480
    got = sides([
        [card([[.53, .12, .82, .99]]), y0],          # real windows (low-res): the washer right of centre -> left
        [card([[.10, .12, .35, .99]]), y0],          # someone on the left -> stays right
        [card([]), y0],
        [{"stackHook": True, "crewAt": {"before": WASHER}}, 330],  # full-bleed boxes don't apply to the card
    ])
    assert got == [LEFT, RIGHT, RIGHT, RIGHT]
