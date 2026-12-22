"""Hook copy follows the job's surface, not the template (run 48): house wash shoots siding, stucco, brick and fences;
a fence reel opened on "Green siding?" and its voice said "This house ... Safe on siding". The job's surface swaps in
its own lines, and the stock take is trimmed (skip / keep words) to what is true of that surface, so it still speaks."""
import json, os, re, subprocess
import pytest

from tests.test_templates import template_meta, ROOT
import sys
sys.path.insert(0, os.path.join(ROOT, "render"))
import audio  # noqa: E402

HW = "house-wash"
TAKE = os.path.join(ROOT, "assets/vo/house-wash_blain.mp3")

TEXT_JS = """
const { chromium } = require('playwright');
(async () => {
  const [tpl, params] = JSON.parse(process.argv.at(-1));
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(x => { window.PARAMS = x; }, params);
  await p.goto('file://' + tpl);
  await p.evaluate(async () => { await document.fonts.ready; window.relayout && window.relayout(); });
  console.log(JSON.stringify(await p.evaluate(() => {
    const seen = new Set();
    for (let t = 0; t < window.META.duration; t += .1) { seek(t);
      for (const id of ['hook', 'plateV']) { const e = document.getElementById(id);
        if (e && getComputedStyle(e).display !== 'none' && +getComputedStyle(e).opacity > .5) seen.add(e.textContent.trim()); } }
    return [...seen];
  })));
  await b.close();
})();"""


def on_screen(params, tpl=HW):
    arg = json.dumps([f"{ROOT}/templates/{tpl}/index.html", params])
    return json.loads(subprocess.run(["node", "-e", TEXT_JS, arg], capture_output=True, text=True, check=True,
                                     cwd=ROOT).stdout)


def vo(params, tpl=HW):
    return {l.get("field"): l for l in template_meta(tpl, params)["meta"]["vo"]}


def web_surfaces(tpl=HW):
    src = open(os.path.join(ROOT, "web/lib/templates.ts")).read()
    src = src[src.index(f'id: "{tpl}",\n'):]
    src = src[src.index("surfaces: ["):]
    rows = re.findall(r'\{ id: "(\w+)", label: "[^"]+", hook: "((?:[^"\\]|\\.)*)", method: "((?:[^"\\]|\\.)*)" \}', src[:src.index("\n    ],")])
    return {i: (json.loads(f'"{h}"'), json.loads(f'"{m}"')) for i, h, m in rows}


def test_fence_reel_says_fence_and_keeps_its_voice():
    seen = " | ".join(on_screen({"surface": "fence"}))
    assert "Grimy fence?" in seen and "siding" not in seen.lower()
    v = vo({"surface": "fence"})
    assert not v["hook"].get("mute") and "skip" not in v["hook"]          # "Look what one wash does." (run 52 take)
    assert not v["method"].get("mute") and v["method"]["keep"] == 3      # "Low-pressure soft wash."
    assert not v["result"].get("mute")


@pytest.mark.parametrize("surface", ["stucco", "brick"])
def test_house_walls_keep_the_house_line_and_drop_siding_from_the_method(surface):
    seen = " | ".join(on_screen({"surface": surface}))
    assert "siding" not in seen.lower() and surface in seen.lower()
    v = vo({"surface": surface})
    assert not v["hook"].get("mute") and "skip" not in v["hook"]          # "Look what one wash does." fits every surface
    assert not v["method"].get("mute") and v["method"]["keep"] == 3


@pytest.mark.parametrize("params", [{}, {"surface": "siding"}, {"surface": "toString"}, {"surface": "nope"}])
def test_siding_and_unknown_surfaces_are_the_template_as_it_was(params):
    v = vo(params)
    assert all("keep" not in l and "skip" not in l and not l.get("mute") for l in v.values())
    assert "Green siding?" in " | ".join(on_screen(params))


def test_a_rewritten_line_on_a_surface_is_still_muted():
    v = vo({"surface": "fence", "hook": "Moss on the fence?\n*Gone.*"})
    assert v["hook"].get("mute") and not v["method"].get("mute")


@pytest.mark.parametrize("tpl,ids", [(HW, {"siding", "stucco", "brick", "fence"}),
                                     ("driveway", {"driveway", "patio", "walkway", "pooldeck"})])
def test_web_form_offers_the_same_lines_as_the_template(tpl, ids):
    web = web_surfaces(tpl)
    assert set(web) == ids
    for sid, (hook, method) in web.items():
        seen = on_screen({"surface": sid}, tpl)
        assert any(s.replace("\n", "") == hook.replace("*", "").replace("\n", "") for s in seen), (sid, seen)
        assert method in seen, (sid, seen)


@pytest.mark.parametrize("surface", [None, "patio", "walkway", "pooldeck"])
def test_driveway_lines_hold_for_every_surface_and_invent_no_numbers(surface):
    """The stock hook said "8 years of grime. Gone in one morning." over every job, and its voice "on this driveway"."""
    p = {"surface": surface} if surface else {}
    lines = vo(p, "driveway").values()
    assert not any(l.get("mute") or "keep" in l or "skip" in l for l in lines)       # one take, true of all of them
    said = " ".join(l["text"] for l in lines) + " ".join(on_screen(p, "driveway"))
    assert not re.search(r"\d|eight|morning", said, re.I) and "this driveway" not in said


def test_trimmed_stock_take_says_only_the_true_part():
    """On the real house-wash take (run 52: "Look what one wash does." opens every surface, fences included): the fence
    hook plays whole, the method line stops after "wash." in its sentence pause."""
    lines = [dict(l) for l in template_meta(HW, {"surface": "fence"})["meta"]["vo"]]
    full_t, full_c = audio.take_timing(TAKE, [{k: v for k, v in l.items() if k not in ("keep", "skip")} for l in lines])
    timing, clips = audio.take_timing(TAKE, lines)
    assert [w["w"] for w in timing[0]["words"]] == ["Look", "what", "one", "wash", "does."]
    assert [w["w"] for w in timing[1]["words"]] == ["Low-pressure", "soft", "wash."]
    assert len(clips[0]) == len(full_c[0]) and .25 < len(clips[1]) / len(full_c[1]) < .7
    assert abs(clips[1][-1]) < 1e-3


@pytest.mark.parametrize("tpl,field,said", [
    ("windows", "method", "Hand scrub, then the squeegee."),        # not "frames and sills included"
    ("windows", "result", "Crystal clear."),                        # not "inside and out": many jobs are outside only
    ("deck", "method", "We wash it board by board."),               # not "then brighten the wood"
    ("house-wash", "result", "Same day."),                          # not "No damage."
])
def test_stock_voice_claims_nothing_the_crew_did_not_do(tpl, field, said):
    """Run 52: the stock lines said things a crew didn't necessarily do. Trimmed in the take's own pause (keep), the
    caption ends the sentence, the cut is silent, and the on-screen default says no more than the voice."""
    import numpy as np
    meta = template_meta(tpl, {})["meta"]
    lines = [dict(l) for l in meta["vo"]]
    i = next(j for j, l in enumerate(lines) if l.get("field") == field)
    timing, clips = audio.take_timing(os.path.join(ROOT, "assets", "vo", f"{tpl}_blain.mp3"), lines)
    assert " ".join(w["w"] for w in timing[i]["words"]) == said
    assert not lines[i].get("mute") and np.abs(clips[i][-200:]).max() < .02
    shown = " ".join(on_screen({}, tpl)).lower()
    for claim in ("no damage", "inside and out", "brightener", "sills"):
        assert claim not in shown
