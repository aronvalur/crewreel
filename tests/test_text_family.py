"""Text motion, round 3 (run 58): one exit for every piece of text, captions included.

Run 57 made every exit crisp (M.TEXT_OUT / M.leave). Left over, found at 30 fps on the real bank: the driveway's
BEFORE / AFTER chips still faded linearly over .3 s on unaligned reels (5 washed-out frames over the after: the default
placeholders are aligned, so no test saw it); the stacked chips did the same on every template; plates and labels sank
as they left while the hook rose; captions came in on a linear .1 s fade and left on a linear .15 s one (3 washed-out
frames), and weren't audited because the default params carry no VO timing."""
import json, os, subprocess
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPLS = ["driveway", "house-wash", "roof", "windows", "deck"]

# real word timing of the driveway take on drivehd (render.py --vo-take assets/vo/driveway_blain.mp3, run 58)
DRIVE_TIMING = [
    {"at": 0.35, "dur": 2.33, "words": [{"w": w, "t0": a, "t1": b} for w, a, b in
        [("Years", 0, .32), ("of", .32, .63), ("grime,", .63, .94), ("gone", 1.13, 1.38), ("in", 1.38, 1.62),
         ("one", 1.62, 1.85), ("visit.", 1.85, 2.33)]]},
    {"at": 3.1, "dur": 2.2, "words": [{"w": w, "t0": a, "t1": b} for w, a, b in
        [("Surface", 0, .42), ("cleaner,", .42, .83), ("then", 1.01, 1.32), ("a", 1.32, 1.61), ("soft", 1.61, 1.9),
         ("rinse.", 1.9, 2.2)]]},
    {"at": 8.05, "dur": 0.59, "words": [{"w": "Same", "t0": 0, "t1": .3}, {"w": "day.", "t0": .3, "t1": .59}]},
    {"at": 10.5, "dur": 1.47, "words": [{"w": w, "t0": i * .2, "t1": i * .2 + .2} for i, w in
        enumerate(["Get", "your", "free", "quote", "at", "the", "link."])]},
]

JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params, ids] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  const r = await p.evaluate(ids => {
    const out = Object.fromEntries(ids.map(i => [i, []]));
    for (let i = 0; i < Math.round(META.duration * 30); i++) {
      seek(i / 30);
      for (const id of ids) {
        const e = document.getElementById(id); if (!e) continue;
        let o = 1, x = e;
        while (x && x !== document.body) { const cs = getComputedStyle(x); if (cs.display === 'none') { o = 0; break; } o *= +cs.opacity; x = x.parentElement; }
        out[id].push([i / 30, o, new DOMMatrix(getComputedStyle(e).transform).f]);
      }
    }
    return { out, cuts: META.cuts || [] };
  }, ids);
  console.log(JSON.stringify(r)); await b.close();
})();"""


def run(tpl, ids, params=None):
    return json.loads(subprocess.run(["node", "-e", JS, json.dumps([f"{ROOT}/templates/{tpl}/index.html", params or {}, ids])],
                                     capture_output=True, text=True, check=True, cwd=ROOT).stdout)


def exits(series):
    """Each exit: the frames from the last fully-up frame to the first gone one (both included)."""
    out, i = [], 1
    while i < len(series):
        if series[i - 1][1] > .99 >= series[i][1]:
            j = i
            while j < len(series) and series[j][1] > .02:
                j += 1
            out.append(series[i - 1:j + 1])
            i = j
        i += 1
    return out


def washed(ex):
    return sum(1 for f in ex if .05 < f[1] < .7)


@pytest.mark.parametrize("aligned", [False, True])
def test_driveway_chips_leave_crisply(aligned):
    r = run("driveway", ["tagA", "tagB"], {"aligned": aligned})["out"]
    seen = [ex for i in ("tagA", "tagB") for ex in exits(r[i])]
    assert seen or aligned
    for ex in seen:
        if aligned:          # the divider wipes them: only the section's end is checked (the last exit)
            continue
        assert washed(ex) <= 2, ex


@pytest.mark.parametrize("tpl", TPLS)
def test_plates_and_labels_rise_as_they_leave(tpl):
    """Like the hook (and its byline): up and out. They sank by their entry distance before."""
    r = run(tpl, ["plate", "label"])["out"]
    n = 0
    for i in ("plate", "label"):
        for ex in exits(r[i]):
            mid = [f for f in ex[1:] if .02 < f[1] < .99]
            if not mid:
                continue                            # a hard cut (a column moving on a cut): nothing to see
            n += 1
            ys = [f[2] for f in ex[:-1] if f[1] > .02]
            assert all(y <= .5 for y in ys[1:]), (tpl, i, ex)
            assert all(b <= a + .01 for a, b in zip(ys, ys[1:])), (tpl, i, ex)   # one direction
            assert min(ys) < -10, (tpl, i, ex)
            assert washed(ex) <= 2, (tpl, i, ex)
    assert n >= 2, tpl


def test_captions_come_in_and_leave_like_the_rest():
    r = run("driveway", ["cap"], {"aligned": False, "voTiming": DRIVE_TIMING})["out"]["cap"]
    up = [f for f in r if f[1] > .02]
    assert up, "the driveway's 'Same day.' caption never showed"
    first = up[0]
    assert first[1] >= .3 and first[2] > 0           # arrives rising, not from nothing
    k = r.index(first)
    assert max(f[1] for f in r[k:k + 4]) > .95       # in within 4 frames
    ex = exits(r)
    assert ex
    for e in ex:
        assert washed(e) <= 2, e
        assert all(f[2] <= .5 for f in e[1:-1]), e   # rising
    assert all(f[1] == 0 for f in r if f[0] > 8.05 + .59 + .35 + .01)


def test_a_caption_ends_on_a_cut_in_its_tail():
    """The voice is done; the next shot shouldn't open under a leftover caption."""
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const b = await chromium.launch(); const p = await b.newPage();
      await p.goto('file://' + process.argv.at(-1));
      const r = await p.evaluate(() => {
        const L = { at: 8, dur: .6, words: [{ w: 'Same', t0: 0, t1: .3 }, { w: 'day.', t0: .3, t1: .6 }] };
        const keep = window.META; const out = [];
        for (const cuts of [[], [8.8], [8.65], [9.1], [8.2]]) { window.META = Object.assign({}, keep, { cuts }); out.push(Captions.tailEnd(L)); }
        window.META = keep; return out;
      });
      console.log(JSON.stringify(r)); await b.close();
    })();"""
    r = json.loads(subprocess.run(["node", "-e", js, f"{ROOT}/templates/driveway/index.html"], capture_output=True,
                                  text=True, check=True, cwd=ROOT).stdout)
    no_cut, in_tail, too_soon, after, mid_line = r
    assert abs(no_cut - 8.95) < 1e-6
    assert abs(in_tail - 8.8) < 1e-6                # ends on the cut
    assert abs(too_soon - 8.95) < 1e-6               # a cut right on the last word: keep the read time
    assert abs(after - 8.95) < 1e-6                  # a cut past the tail changes nothing
    assert abs(mid_line - 8.95) < 1e-6               # a cut while the voice is still speaking isn't the caption's end


@pytest.mark.parametrize("tpl", TPLS)
def test_feed_cut_exits_are_crisp_too(tpl):
    """Run 59: the 4:5 feed cut (P.frame 'feed': other zones, plates moved into the band) leaves the same way."""
    r = run(tpl, ["hook", "plate", "label", "big", "tagA", "tagB"], {"frame": "feed", "aligned": False})["out"]
    bad = [(i, e[0][0], washed(e)) for i in r for e in exits(r[i]) if washed(e) > 2]
    assert not bad, (tpl, bad)


def _bank_params():
    """(set, template, params) for every bank reel rendered here (render.py writes <reel>.page.json beside it)."""
    import glob, importlib.util
    spec = importlib.util.spec_from_file_location("realbank", os.path.join(ROOT, "scripts", "realbank.py"))
    rb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rb)
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "footage_cc", "out", "*.page.json"))):
        name = os.path.basename(f)[:-len(".page.json")]
        base = name[:-len(".feed")] if name.endswith(".feed") else name
        if base in rb.SETS:
            out.append((name, rb.SETS[base][0], f))
    return out


def test_real_bank_text_leaves_crisply():
    """NEXT run 58 #6c: the exit tests run on placeholder params; the real reels move text into other zones, cut steps
    differently (moments, a lone photo's close, stacked cards) and carry real VO timing. Probe every text element on every
    bank reel rendered in this checkout (realbank.py render): no exit may wash out for more than 2 frames."""
    sets = _bank_params()
    if not sets:
        pytest.skip("no bank reels rendered here (python scripts/realbank.py render)")
    bad = []
    for name, tpl, f in sets:
        params = json.load(open(f))
        r = run(tpl, ["hook", "byline", "plate", "label", "big", "tagA", "tagB", "cap", "peekChip", "steps"], params)["out"]
        bad += [(name, i, e[0][0], washed(e)) for i in r for e in exits(r[i]) if washed(e) > 2]
    assert not bad, bad


@pytest.mark.parametrize("tpl", ["house-wash", "roof", "windows", "deck"])
def test_process_rail_leaves_like_the_rest(tpl):
    """Run 61 (real-bank probe): the numbered process rail sank 20 px over a .25 s sine fade at the section's end, 3-4
    washed-out frames over the first frames of the reveal on every reel with process shots."""
    r = run(tpl, ["steps"])["out"]["steps"]
    ex = exits(r)
    assert ex, tpl
    for e in ex:
        assert washed(e) <= 2, (tpl, e)
        ys = [f[2] for f in e[:-1] if f[1] > .02]
        assert all(b <= a + .01 for a, b in zip(ys, ys[1:])), (tpl, e)      # rising, not sinking
