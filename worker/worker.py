"""Render worker: picks queued jobs from the job store and turns them into reels.

  python worker/worker.py            # run forever, polling every 2 s
  python worker/worker.py --once     # render at most one job, then exit (tests, cron)
  python worker/worker.py --remote github   # web box: ship jobs to GitHub Actions (render-job.yml), collect reels

Job store layout (shared with web/lib/store.ts):
  $CREWREEL_DATA/profile.json
  $CREWREEL_DATA/jobs/<id>/job.json, in/<slot>.<ext>  ->  reel.mp4, poster.jpg, render.log
A job can come back (retry after a failure, or the contractor changed a line or a shot): each new version renders in
new/ and only replaces the finished reel once it is complete, so there is always a reel to post.
"""
import argparse, fcntl, json, os, shutil, subprocess, sys, time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.abspath(os.environ.get("CREWREEL_DATA", os.path.join(ROOT, "data")))
TEMPLATES = {"driveway", "house-wash", "roof", "windows", "deck"}
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif")
OUTPUTS = ("poster.jpg", "photo.jpg", "photo-feed.jpg", "feed.mp4", "reel.footage.json", "reel.meta.json", "reel.mp4")
POSTER_AT = {"driveway": 9.9, "house-wash": 10.6, "roof": 9.5, "windows": 8.5, "deck": 8.6}   # split at 50 % / sweep mid-wall / rinse mid-roof / blade mid-glass

# render.py prints these as it moves through the pipeline -> what the contractor sees
STAGES = [("align:", "Drawing graphics"), ("overlay:", "Steadying shots"),
          ("stabilise:", "Composing frames"), ("composite done", "Mixing sound")]


def now():
    return datetime.now(timezone.utc).isoformat()


def jobs_dir():
    return os.path.join(DATA, "jobs")


def read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write(path, data):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


LOCKS = {}          # job id -> open file holding the job's flock (this process works on it)
MAX_TRIES = 2       # a render that dies with its worker (restart, out of memory) is started again once


def lock(jid):
    """True if this process now holds the job. flock, not an O_EXCL file: the kernel drops it when the worker dies,
    and a finished job can be queued again (the O_EXCL file stayed behind, so 'Try again' waited forever)."""
    if jid in LOCKS:
        return False
    try:
        f = open(os.path.join(jobs_dir(), jid, ".lock"), "a")
    except OSError:
        return False
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return False
    LOCKS[jid] = f
    return True


def unlock(jid):
    f = LOCKS.pop(jid, None)
    if f:
        f.close()


def all_jobs():
    try:
        ids = sorted(os.listdir(jobs_dir()))
    except OSError:
        return []
    return [j for j in (read(os.path.join(jobs_dir(), i, "job.json")) for i in ids) if j and j.get("id")]


def claim_next():
    """Oldest queued job, locked so two workers never take the same one (unlock() when done with it)."""
    for j in sorted((j for j in all_jobs() if j.get("status") == "queued"), key=lambda j: j.get("queuedAt") or j["createdAt"]):
        if not lock(j["id"]):
            continue
        cur = read(os.path.join(jobs_dir(), j["id"], "job.json"), j)   # another worker may have finished it meanwhile
        if cur.get("status") == "queued":
            return cur
        unlock(j["id"])
    return None


def recover():
    """Jobs left 'rendering' by a worker that died (nobody holds their lock) go back in the queue, once."""
    for j in all_jobs():
        if j.get("status") != "rendering" or j.get("remote") or not lock(j["id"]):
            continue
        jf = os.path.join(jobs_dir(), j["id"], "job.json")
        cur = read(jf, j)
        if cur.get("status") == "rendering" and not cur.get("remote"):
            tries = cur.get("tries", 0) + 1
            if tries >= MAX_TRIES:
                cur.update(status="failed", stage=None, tries=0, error=OUR_SIDE, finishedAt=now())
            else:
                cur.update(status="queued", stage=None, tries=tries)
            write(jf, cur)
            print(f"worker: {j['id']} was left half-rendered -> {cur['status']}", flush=True)
        unlock(j["id"])


OUR_SIDE = "Something went wrong on our side. Your clips are safe: try again."
UNREADABLE = "We couldn't open one of the clips."


def unreadable(ind):
    """Slots whose file can't be opened at all, so a failed job names the clip to swap instead of 'one of the clips'."""
    bad = []
    for f in sorted(os.listdir(ind)) if os.path.isdir(ind) else []:
        slot, ext = os.path.splitext(f)
        path = os.path.join(ind, f)
        try:
            if ext.lower() in PHOTO_EXT:
                from PIL import Image
                try:
                    import pillow_heif
                    pillow_heif.register_heif_opener()
                except ImportError:
                    if ext.lower() in (".heic", ".heif"):
                        continue                          # can't judge it here
                try:
                    with Image.open(path) as im:
                        im.load()
                except Exception:
                    bad.append(slot)
            elif ext.lower() != ".part":
                r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", "-vf", "scale=16:16", "-f", "rawvideo",
                                    "-pix_fmt", "gray", "-"], capture_output=True, timeout=60)
                if len(r.stdout) < 256:
                    bad.append(slot)
        except (ImportError, FileNotFoundError, subprocess.TimeoutExpired):
            continue                                      # no PIL / ffmpeg on this box: no verdict
    return bad


def failure(d, log_tail):
    """What the contractor reads when a render failed: {error, bad: [slots to swap]}."""
    if "not a before / after collage" in log_tail:       # a lone before photo that doesn't split (render/collage.py)
        return {"error": "We couldn't find a before and an after in that one picture. Add the after photo.",
                "bad": ["after"]}
    if "missing footage" in log_tail:
        return {"error": "A clip is missing. Add it and try again.", "bad": []}
    bad = unreadable(os.path.join(d, "in"))
    return {"error": UNREADABLE if bad else OUR_SIDE, "bad": bad}


def build_params(job):
    prof = read(os.path.join(DATA, "profile.json"), {}) or {}
    business = prof.get("business") or "Your Business"
    p = {
        "business": business,
        "initials": "".join(w[0] for w in business.split()[:2]).upper() or "C",
        "area": prof.get("area", ""),
        "url": prof.get("url") or os.environ.get("CREWREEL_PUBLIC_HOST", "crewreel.app").split("://")[-1].rstrip("/") + "/q",
        "accent": prof.get("accent") or "#7FD1FF",
        "cta": prof.get("cta") or "Get a free quote",
        "musicSeed": job.get("id", ""),         # each reel gets its own key / chords / arp (render/music.py)
    }
    for k in ("hook", "method", "result", "surface"):   # surface: what was washed (templates' SURFACES)
        if job.get("params", {}).get(k):
            p[k] = job["params"][k]
    return p


def render(job):
    d = os.path.join(jobs_dir(), job["id"])
    jf = os.path.join(d, "job.json")

    def update(**kw):
        cur = read(jf, job)
        cur.update(kw)
        write(jf, cur)
        return cur

    update(status="rendering", stage="Preparing footage", startedAt=now(), error=None, bad=[])
    if job.get("template") not in TEMPLATES:
        return update(status="failed", error="Unknown reel style.", finishedAt=now())
    pfile = os.path.join(d, "params.json")
    write(pfile, build_params(job))
    new = os.path.join(d, "new")            # the reel being made; the last finished one stays up until it's complete
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(new)
    out = os.path.join(new, "reel.mp4")
    cmd = [sys.executable, os.path.join(ROOT, "render/render.py"), os.path.join(ROOT, "templates", job["template"]),
           os.path.join(d, "in"), out, "--params", pfile]
    if os.environ.get("CREWREEL_MAX_SECONDS"):
        cmd += ["--seconds", os.environ["CREWREEL_MAX_SECONDS"]]
    # Stock voiceover: template VO lines are generic (no business name), so one studio take per
    # template serves every customer at no per-reel cost. Custom per-job VO comes with the API key.
    take = os.path.join(ROOT, "assets", "vo", f"{job['template']}_blain.mp3")
    if os.path.exists(take):
        cmd += ["--vo-take", take]
    log = open(os.path.join(d, "render.log"), "w")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1,
                            env={**os.environ, "PYTHONUNBUFFERED": "1"})
    for line in proc.stdout:
        log.write(line)
        for key, stage in STAGES:
            if line.startswith(key):
                update(stage=stage)
    rc = proc.wait()
    log.close()
    if rc != 0 or not os.path.exists(out):
        tail = open(os.path.join(d, "render.log"), errors="replace").read()[-600:]
        shutil.rmtree(new, ignore_errors=True)
        return update(status="failed", stage=None, tries=0, finishedAt=now(), **failure(d, tail))

    make_poster(out, job["template"], os.path.join(new, "poster.jpg"))
    # before|after photo (4:3, render.py): the Google Business post's image
    # and its 4:5 side-by-side version for a Facebook / Instagram photo post
    for src, dst in (("reel.still.jpg", "photo.jpg"), ("reel.still45.jpg", "photo-feed.jpg")):
        if os.path.exists(os.path.join(new, src)):
            os.replace(os.path.join(new, src), os.path.join(new, dst))
    if job.get("feed"):
        # 4:5 feed post: same job, text re-flowed for the feed crop. Optional extra; the reel stands on its own.
        update(stage="Making the 4:5 feed version")
        feed = os.path.join(new, "feed.mp4")
        with open(os.path.join(d, "render-feed.log"), "w") as flog:
            r = subprocess.run([*cmd[:4], feed, *cmd[5:], "--frame", "feed"], stdout=flog, stderr=flog)
        if r.returncode != 0 and os.path.exists(feed):
            os.remove(feed)
    hints = hints_for(out, job.get("filmed"))
    publish(new, d)
    return update(status="done", stage=None, tries=0, hints=hints, finishedAt=now(), version=(read(jf, job).get("version") or 0) + 1)


def publish(new, d):
    """The finished version replaces the last one: every output, and none left over from it (a feed cut that wasn't
    asked for this time). The reel goes last."""
    for name in OUTPUTS:
        if os.path.exists(os.path.join(new, name)):
            os.replace(os.path.join(new, name), os.path.join(d, name))
        elif os.path.exists(os.path.join(d, name)):
            os.remove(os.path.join(d, name))
    shutil.rmtree(new, ignore_errors=True)


def make_poster(out, template, dest):
    """Poster for the reels grid, the job page and the Google Business post, at the moment that sells the job
    (mid-reveal). The template's own META.poster (written next to the reel by render.py) wins: it knows the pane /
    board count and whether the reveal is a split or a crossfade; POSTER_AT is the fallback for older renders.
    An unaligned reel has no frame with both visits, so render.py makes its poster (stacked before|after)."""
    made = os.path.splitext(out)[0] + ".poster.jpg"      # unaligned: render.py's before|after poster
    if os.path.exists(made):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", made, "-vf", "scale=540:-2", "-q:v", "3", dest])
        return
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                               capture_output=True, text=True).stdout or 0)
    at = (read(os.path.splitext(out)[0] + ".meta.json", {}) or {}).get("posterAt")
    if not isinstance(at, (int, float)):
        at = POSTER_AT.get(template, 1.0)
    at = min(max(0.0, at), max(0.0, dur - 0.1))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", out, "-frames:v", "1",
                    "-vf", "scale=540:-2", "-q:v", "3", dest])


# Ingest words its re-shoot tips for clips. A crew sending photos from a past job (the form's own suggestion) was told
# "This clip is low resolution ... Film in 1080p or 4K" about a WhatsApp-shrunk photo: wrong noun, wrong fix.
PHOTO_HINTS = {
    "low_res": "This photo is small (a shrunk copy, a screenshot or a very old phone) and will look soft. "
               "Send the original from the phone's photos, not one forwarded through a chat app.",
    "too_dark": "This photo is very dark. Take it in daylight or turn on more light.",
    "overexposed": "This photo is washed out. Tap the surface on screen before you take it to set the exposure.",
}
PHOTO_NOT_LINED_UP = ("The after wasn't taken from the same spot as the before, so the reel cuts from one to the other. "
                      "Next time, stand where you took the before and frame it the same way, or use the Film button: "
                      "it shows the before as a see-through guide and tells you when it's lined up. Then the reel "
                      "cleans the picture on screen.")


def photo_words(code, message):
    """A clip's tip reworded for a photo (same code, so the job page groups and ranks it as before)."""
    if code in PHOTO_HINTS:
        return PHOTO_HINTS[code]
    if code == "not_lined_up":
        return PHOTO_NOT_LINED_UP
    if code == "landscape":
        return (message.replace("Filmed sideways", "Taken sideways").replace("the whole shot", "the whole photo")
                .replace("keep the whole shot", "keep the whole photo"))
    return message


# The after was filmed WITH the Film button and still didn't line up: "use the Film button next time" was advice they had
# already followed (run 73, fake-camera walkthrough: the guide said "Step back a little", the crew pressed record anyway).
# Say back what the guide said, or, when it said lined up, that the pictures still differed too much.
GUIDE_SAID = {"back": "Step back a little", "closer": "Step a little closer", "left": "Aim a little left",
              "right": "Aim a little right", "higher": "Aim a little higher", "lower": "Aim a little lower",
              "find": "Find the spot you filmed the before from",
              "tiltleft": "Tilt the phone's top a little left", "tiltright": "Tilt the phone's top a little right"}


def guided_words(code):
    if code == "ok":
        return ("The after was lined up in the camera, but it still didn't match the before closely enough for the "
                "split-screen reveal (someone or something moved, or the light changed a lot), so the reel cuts from "
                "one to the other. Next time, film the after with the same things in the picture as the before.")
    said = GUIDE_SAID.get(code, GUIDE_SAID["find"])
    return (f"When you started filming the after, the camera said \"{said}\", so it didn't line up with the before and "
            "the reel cuts from one to the other. Next time, move until the guide turns green, then press record: "
            "the reel gets the split-screen reveal.")


def hints_for(out, filmed=None):
    report = read(os.path.splitext(out)[0] + ".footage.json", {}) or {}
    hints = {}
    for slot, r in report.items():
        ws = r.get("warnings") or []
        if r.get("kind") == "image":
            ws = [dict(w, message=photo_words(w.get("code"), w.get("message", ""))) for w in ws]
        elif slot == "after" and (filmed or {}).get("after"):
            ws = [dict(w, message=guided_words(filmed["after"])) if w.get("code") == "not_lined_up" else w for w in ws]
        if ws:
            hints[slot] = ws
    return hints


# ---- remote mode: the web box ships jobs to GitHub Actions (worker/remote.py) ----
def remote_step(gh):
    """Ship every newly queued job, collect every finished one. Returns True if anything happened."""
    import remote
    busy = False
    recover()
    for i in [j["id"] for j in all_jobs()]:
        d = os.path.join(jobs_dir(), i)
        jf = os.path.join(d, "job.json")
        j = read(jf)
        if not j or j.get("status") != "rendering" or not j.get("remote"):
            continue
        state, err = remote.poll(gh, d, j)
        if state == "waiting":
            continue
        busy = True
        cur = read(jf, j)
        if state == "done":
            cur.update(status="done", stage=None, remote=None, hints=hints_for(os.path.join(d, "reel.mp4"), cur.get("filmed")), finishedAt=now(),
                       version=(cur.get("version") or 0) + 1)
        else:
            cur.update(status="failed", stage=None, remote=None, finishedAt=now(),
                       **(failure(d, err) if state == "broke" else {"error": err, "bad": []}))
        write(jf, cur)
        print(f"worker: {i} -> {cur['status']} (remote)", flush=True)
    job = claim_next()
    if job:
        busy = True
        d = os.path.join(jobs_dir(), job["id"])
        jf = os.path.join(d, "job.json")
        if job.get("template") not in TEMPLATES:
            cur = read(jf, job); cur.update(status="failed", error="Unknown reel style.", finishedAt=now())
            write(jf, cur)
            unlock(job["id"])
            return busy
        pfile = os.path.join(d, "params.json")
        write(pfile, build_params(job))
        cur = read(jf, job)
        cur.update(status="rendering", stage="Uploading to the render machine", startedAt=now(), error=None, bad=[], remote=None)
        write(jf, cur)
        try:
            rec = remote.ship(gh, d, job, pfile)
        except Exception as e:                 # network/API trouble: put it back in the queue
            print(f"worker: ship {job['id']} failed: {e}", flush=True)
            cur.update(status="queued", stage=None)
            write(jf, cur)
            unlock(job["id"])
            return busy
        cur.update(stage="Rendering (about 5 minutes)", remote=rec)
        write(jf, cur)
        unlock(job["id"])
        print(f"worker: {job['id']} shipped to {rec['host']} ({rec['tag']})", flush=True)
    return busy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--remote", choices=["github"], default=os.environ.get("CREWREEL_REMOTE") or None,
                    help="ship jobs to GitHub Actions instead of rendering here (needs GITHUB_REPO + GITHUB_TOKEN)")
    args = ap.parse_args()
    print(f"worker: data at {DATA}", flush=True)
    if args.remote:
        import remote
        gh = remote.GitHub(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"],
                           api=os.environ.get("GITHUB_API", remote.API))
        print(f"worker: remote rendering on GitHub Actions ({gh.repo})", flush=True)
        while True:
            busy = remote_step(gh)
            if args.once:
                return
            time.sleep(2 if busy else 15)
    while True:
        recover()
        job = claim_next()
        if job:
            print(f"worker: rendering {job['id']} ({job['template']})", flush=True)
            try:
                res = render(job)
            finally:
                unlock(job["id"])
            print(f"worker: {job['id']} -> {res['status']}", flush=True)
        if args.once:
            return
        if not job:
            time.sleep(2)


if __name__ == "__main__":
    main()
