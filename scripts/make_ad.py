"""Crewreel's own ad from one finished customer reel (docs/ADS.md concept A; templates/ad-reel-sells).

  python scripts/make_ad.py <reel.mp4> <out.mp4> [--params ad.json]

The reel must be a real customer's (with their OK) — never test / CC footage in anything published (DECISIONS).
Params override the copy: hook, mid, noteLine, noteH, noteP ("Roof · from your roof reel"), say, btn, fine, reelFrom.
Aron reviews and publishes every ad."""
import argparse, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel"); ap.add_argument("out"); ap.add_argument("--params", default=None)
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="crewreel-ad-")
    try:
        shutil.copy(a.reel, os.path.join(d, "reel" + os.path.splitext(a.reel)[1].lower()))
        cmd = [sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "ad-reel-sells"), d, a.out]
        if a.params:
            cmd += ["--params", a.params]
        sys.exit(subprocess.run(cmd).returncode)
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
