"""Crewreel's own ad from one finished customer reel (docs/ADS.md concept A; templates/ad-reel-sells).

  python scripts/make_ad.py <reel.mp4> <out.mp4> --job roof [--params ad.json]                  # concept A
  python scripts/make_ad.py <reel.mp4> <out.mp4> --job roof --capture capture.mp4               # concept B
  python scripts/make_ad.py <reel.mp4> <out.mp4> --job roof --reel2 <other job's reel.mp4>     # concept C
(capture.mp4 from scripts/capture_film.py with the same job's before + after clips)

The reel must be a real customer's (with their OK) — never test / CC footage in anything published (DECISIONS).
Params override the copy: hook, mid, noteLine, noteH, noteP ("Roof · from your roof reel"), say, btn, fine, reelFrom.
Aron reviews and publishes every ad."""
import argparse, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the alert names the job the reel shows (a roof reel saying "from your driveway reel" would be a lie in an ad)
JOBS = {"driveway": "Driveway", "house-wash": "House wash", "roof": "Roof", "windows": "Windows", "deck": "Deck"}


def reveal_at(reel):
    """Where B cuts into the reel: 2 s before its poster frame (the template's own 'still that sells'), so the phone
    shows the reveal happening. From <reel>.meta.json next to the reel (render.py writes it); else 6.5 s."""
    try:
        return max(0.0, float(json.load(open(os.path.splitext(reel)[0] + ".meta.json"))["posterAt"]) - 2.0)
    except (OSError, ValueError, KeyError, TypeError):
        return 6.5


def ad_params(job, extra=None):
    p = {"noteP": f"{JOBS[job]} · from your {JOBS[job].lower()} reel"}
    p.update(extra or {})
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel"); ap.add_argument("out"); ap.add_argument("--params", default=None)
    ap.add_argument("--job", required=True, choices=sorted(JOBS), help="the template the reel was made with")
    ap.add_argument("--capture", default=None, help="concept B: the guided-camera capture (scripts/capture_film.py)")
    ap.add_argument("--reel2", default=None, help="concept C: a second customer reel (a different job)")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="crewreel-ad-")
    try:
        os.makedirs(os.path.join(d, "in"))                # footage folder: the reel only
        shutil.copy(a.reel, os.path.join(d, "in", "reel" + os.path.splitext(a.reel)[1].lower()))
        pf = os.path.join(d, "params.json")
        extra = json.load(open(a.params)) if a.params else {}
        if a.capture:
            shutil.copy(a.capture, os.path.join(d, "in", "capture" + os.path.splitext(a.capture)[1].lower()))
            extra = {"concept": "B", "reelFrom": reveal_at(a.reel), **extra}
        elif a.reel2:
            shutil.copy(a.reel2, os.path.join(d, "in", "reel2" + os.path.splitext(a.reel2)[1].lower()))
            # first reel: the 9 s ending just past its poster frame (never into its end card); second: its reveal
            extra = {"concept": "C", "reelFrom": max(0.0, reveal_at(a.reel) - 6.6),   # ends .4 s past its poster
                     "reel2From": max(0.0, reveal_at(a.reel2) - .5), **extra}
        json.dump(ad_params(a.job, extra), open(pf, "w"))
        cmd = [sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "ad-reel-sells"),
               os.path.join(d, "in"), a.out, "--params", pf]
        sys.exit(subprocess.run(cmd).returncode)
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
