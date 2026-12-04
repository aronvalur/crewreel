"""Frame-to-frame audit of a rendered reel: find every jump and say whether it's a cut or a glitch.

    python scripts/cutaudit.py out/house-wash.mp4 [templates/house-wash]

Prints each frame pair whose mean change (luma, 270x480) stands out, with the luma either side. A short burst
(one or two frames) is a spike; otherwise it's part of a move (push, end-card shrink). With the
template given, spikes are matched against META.cuts: on a cut it's a cut; off a cut it's flagged, as is a run of
frames whose luma rises then falls around a cut (a pump). Run it on every real-footage
render: a glitch at a join reads as amateur even when each shot is good.
"""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frames(path, w=270, h=480):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def cuts_of(template):
    js = """const { chromium } = require('playwright');
    (async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
      await p.goto('file://' + process.argv.at(-1)); console.log(JSON.stringify(await p.evaluate(() => META.cuts)));
      await b.close(); })();"""
    out = subprocess.run(["node", "-e", js, os.path.abspath(os.path.join(template, "index.html"))],
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


def audit(path, cuts=None, fps=30):
    f = frames(path)
    d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
    luma = f.mean(axis=(1, 2))
    med = float(np.median(d))
    out, thr = [], max(6.0, 3 * med)
    for i, v in enumerate(d):
        if v <= thr:
            continue
        t = (i + 1) / fps
        on_cut = cuts is not None and any(abs(t - c) < 1.5 / fps for c in cuts)
        # a spike is short (a cut, or a glitch such as a one-frame flash: on and off); a run of big changes is a move
        spike = int((d[max(0, i - 2):i + 3] > thr * .5).sum()) <= 2
        out.append(dict(t=round(t, 3), diff=round(float(v), 1), luma=(round(float(luma[i])), round(float(luma[i + 1]))),
                        cut=on_cut, spike=spike))
    # pumps: luma moves > 25 % one way and back within 1 s around a cut
    pumps = []
    for c in cuts or []:
        i0, i1 = max(0, int((c - .6) * fps)), min(len(luma) - 1, int((c + .6) * fps))
        seg = luma[i0:i1 + 1]
        if len(seg) < 3:
            continue
        lo, hi = float(seg.min()), float(seg.max())
        k = int(np.argmax(seg))
        if 0 < k < len(seg) - 1 and hi > 1.25 * seg[0] and hi > 1.25 * seg[-1]:
            pumps.append(dict(cut=c, luma=(round(float(seg[0])), round(hi), round(float(seg[-1])))))
    return dict(median=round(med, 2), jumps=out, pumps=pumps)


if __name__ == "__main__":
    cuts = cuts_of(sys.argv[2]) if len(sys.argv) > 2 else None
    r = audit(sys.argv[1], cuts)
    print(f"{sys.argv[1]}: median frame change {r['median']}")
    for j in r["jumps"]:
        tag = "cut" if j["cut"] else "move" if not j["spike"] else ("spike" if cuts is None else "SPIKE OFF A CUT")
        print(f"  {j['t']:6.2f}s  change {j['diff']:5.1f}  luma {j['luma'][0]}->{j['luma'][1]}  {tag}")
    for p in r["pumps"]:
        print(f"  PUMP around the cut at {p['cut']} s: luma {p['luma'][0]} -> {p['luma'][1]} -> {p['luma'][2]}")
