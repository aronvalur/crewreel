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
VO_A = os.path.join(ROOT, "assets", "vo", "ad-reel-sells_blain.mp3")   # concept A's voice (one cached take)
VO_B = os.path.join(ROOT, "assets", "vo", "ad-guided-camera_blain.mp3")  # concept B's
VO_C = os.path.join(ROOT, "assets", "vo", "ad-real-footage_blain.mp3")   # concept C's (run 39)
JOBS = {"driveway": "Driveway", "house-wash": "House wash", "roof": "Roof", "windows": "Windows", "deck": "Deck"}


def poster_at(reel):
    """The reel's poster frame (the template's own 'still that sells': the clean result), from <reel>.meta.json
    next to the reel (render.py writes it); else 8.5 s."""
    try:
        return float(json.load(open(os.path.splitext(reel)[0] + ".meta.json"))["posterAt"])
    except (OSError, ValueError, KeyError, TypeError):
        return 8.5


def reveal_at(reel):
    """Where B cuts into the reel: 2 s before its poster frame, so the phone shows the reveal happening."""
    return max(0.0, poster_at(reel) - 2.0)


def duration(path):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                    capture_output=True, text=True, check=True).stdout)
    except (subprocess.CalledProcessError, ValueError, OSError):
        return 0.0


A_ALERT_REEL = 9.0      # ad A: reel seconds from the phone's start (ad .4 s) to the alert beat (ad 9.4 s)
A_PHONE_REEL = 13.1     # reel seconds the phone needs (until it drops away at ad 13 s, + a margin)


def a_reel_from(reel):
    """Concept A cues the reel so the quote alert lands on its poster frame: the clean result first, then the
    quote request (the ad's story). Played from 0 a long reel showed the before under the alert (real roof bank
    reel: reveal at reel 10 s = ad 10.4 s, after the alert). The cost is the reel's own hook, which the ad's hook
    covers anyway; as the phone drops away it shows the reel's own 'Get a free quote' end card."""
    frm = max(0.0, poster_at(reel) - A_ALERT_REEL)
    d = duration(reel)
    return round(min(frm, max(0.0, d - A_PHONE_REEL)) if d else frm, 2)


def ad_params(job, extra=None):
    p = {"noteP": f"{JOBS[job]} · from your {JOBS[job].lower()} reel"}
    p.update(extra or {})
    return p


def vo_args(extra):
    """A, B and C each speak their own cached take; custom `vo` lines in --params would not match a take, so those
    render with music + sfx only."""
    take = {None: VO_A, "B": VO_B, "C": VO_C}.get(extra.get("concept"))
    if not take or "vo" in extra or not os.path.exists(take):
        return []
    return ["--vo-take", take]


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
            extra = {"concept": "C", "reelFrom": max(0.0, reveal_at(a.reel) - 6.2),   # ends .4 s past its poster (C's note beat: 9.0 s)
                     "reel2From": max(0.0, reveal_at(a.reel2) - .5), **extra}
        else:
            extra = {"reelFrom": a_reel_from(a.reel), **extra}
        json.dump(ad_params(a.job, extra), open(pf, "w"))
        cmd = [sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", "ad-reel-sells"),
               os.path.join(d, "in"), a.out, "--params", pf] + vo_args(extra)
        sys.exit(subprocess.run(cmd).returncode)
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
