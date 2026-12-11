"""Crewreel's own ad from one finished customer reel (docs/ADS.md concept A; templates/ad-reel-sells).

  python scripts/make_ad.py <reel.mp4> <out.mp4> --job roof [--params ad.json]

The reel must be a real customer's (with their OK) — never test / CC footage in anything published (DECISIONS).
Params override the copy: hook, mid, noteLine, noteH, noteP ("Roof · from your roof reel"), say, btn, fine, reelFrom.
Aron reviews and publishes every ad."""
import argparse, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the alert names the job the reel shows (a roof reel saying "from your driveway reel" would be a lie in an ad)
JOBS = {"driveway": "Driveway", "house-wash": "House wash", "roof": "Roof", "windows": "Windows", "deck": "Deck"}


def ad_params(job, extra=None):
    p = {"noteP": f"{JOBS[job]} · from your {JOBS[job].lower()} reel"}
    p.update(extra or {})
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel"); ap.add_argument("out"); ap.add_argument("--params", default=None)
    ap.add_argument("--job", required=True, choices=sorted(JOBS), help="the template the reel was made with")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="crewreel-ad-")
    try:
        os.makedirs(os.path.join(d, "in"))                # footage folder: the reel only
        shutil.copy(a.reel, os.path.join(d, "in", "reel" + os.path.splitext(a.reel)[1].lower()))
        pf = os.path.join(d, "params.json")
        json.dump(ad_params(a.job, json.load(open(a.params)) if a.params else None), open(pf, "w"))
        cmd = [sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "ad-reel-sells"),
               os.path.join(d, "in"), a.out, "--params", pf]
        sys.exit(subprocess.run(cmd).returncode)
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
