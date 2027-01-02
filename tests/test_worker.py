"""Worker: a queued job in the store comes out as a reel + poster + hints."""
import json, os, shutil, subprocess, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_job(data, jid, template, footage, files):
    d = data / "jobs" / jid
    (d / "in").mkdir(parents=True)
    for slot in files:
        shutil.copy(footage / f"{slot}.mp4", d / "in" / f"{slot}.mp4")
    job = dict(id=jid, createdAt="2026-11-26T12:00:00Z", template=template, title="Test", status="queued",
               params={"hook": "Clean in\n*one* morning."}, files={s: f"{s}.mp4" for s in files})
    (d / "job.json").write_text(json.dumps(job))
    return d


def run_worker(data, seconds="2"):
    env = {**os.environ, "CREWREEL_DATA": str(data), "CREWREEL_MAX_SECONDS": seconds}
    subprocess.run([sys.executable, f"{ROOT}/worker/worker.py", "--once"], check=True, env=env, capture_output=True)


@pytest.mark.slow
def test_worker_renders_a_queued_job(tmp_path):
    foot = tmp_path / "foot"
    subprocess.run([sys.executable, f"{ROOT}/scripts/gen_placeholder.py", "pavers", str(foot)], check=True,
                   capture_output=True)
    data = tmp_path / "data"
    (data).mkdir()
    (data / "profile.json").write_text(json.dumps({"business": "Valur Exterior", "area": "Reykjavík", "url": "v.is/q"}))
    d = make_job(data, "20261126-aaaa0001", "driveway", foot, ["before", "after", "action1"])
    jf = d / "job.json"; jf.write_text(json.dumps({**json.loads(jf.read_text()), "feed": True}))
    run_worker(data)
    job = json.loads((d / "job.json").read_text())
    assert job["status"] == "done", (d / "render.log").read_text()[-800:]
    assert (d / "reel.mp4").stat().st_size > 10_000
    assert (d / "poster.jpg").stat().st_size > 1_000
    assert not (d / "reel.still.jpg").exists()       # renamed for the web: the Google Business post photo
    import cv2
    assert cv2.imread(str(d / "photo.jpg")).shape == (810, 1080, 3)
    assert cv2.imread(str(d / "photo-feed.jpg")).shape == (1350, 1080, 3)   # 4:5 stacked, for a feed photo post
    assert not (d / "reel.still45.jpg").exists()
    assert json.loads((d / "params.json").read_text())["initials"] == "VE"
    assert job["hints"] == {}                        # placeholder footage is clean, upright, full-res
    wh = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                         str(d / "feed.mp4")], capture_output=True, text=True).stdout.split()[0]
    assert wh == "1080,1350"                         # the 4:5 feed version came along


def test_worker_fails_gracefully_on_missing_clip(tmp_path):
    foot = tmp_path / "foot"
    foot.mkdir()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "mandelbrot=s=1080x1920:r=30", "-t", "1",
                    "-pix_fmt", "yuv420p", str(foot / "before.mp4")], check=True)
    data = tmp_path / "data"
    d = make_job(data, "20261126-bbbb0002", "driveway", foot, ["before"])
    run_worker(data)
    job = json.loads((d / "job.json").read_text())
    assert job["status"] == "failed"
    assert "missing" in job["error"].lower()


def test_worker_never_double_claims(tmp_path):
    sys.path.insert(0, f"{ROOT}/worker")
    import worker
    worker.DATA = str(tmp_path)
    d = tmp_path / "jobs" / "20261126-cccc0003"
    d.mkdir(parents=True)
    (d / "job.json").write_text(json.dumps(dict(id="20261126-cccc0003", createdAt="x", status="queued", template="driveway")))
    assert worker.claim_next()["id"] == "20261126-cccc0003"
    assert worker.claim_next() is None


def test_poster_uses_the_templates_own_moment(tmp_path):
    """render.py writes the template's META.poster next to the reel; the poster is grabbed there, not at a fixed
    per-template second (which misses with more panes/boards, or lands mid-crossfade on unaligned footage)."""
    sys.path.insert(0, os.path.join(ROOT, "worker"))
    import worker
    out = tmp_path / "reel.mp4"
    # luma ramps with time: 0 s black -> 4 s white
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=108x192:d=4:r=30",
                    "-vf", "geq=lum='255*T/4':cb=128:cr=128", "-pix_fmt", "yuv420p", str(out)], check=True)
    def luma(at):
        (tmp_path / "reel.meta.json").write_text(json.dumps({"posterAt": at}))
        worker.make_poster(str(out), "windows", str(tmp_path / "p.jpg"))
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(tmp_path / "p.jpg"), "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        return sum(raw) / len(raw)
    assert abs(luma(1.0) - 64) < 20 and abs(luma(3.0) - 191) < 20   # (video range shifts it a little)
    (tmp_path / "reel.meta.json").unlink()
    worker.make_poster(str(out), "windows", str(tmp_path / "p.jpg"))      # no sidecar: fixed fallback, clamped
    assert (tmp_path / "p.jpg").stat().st_size > 100


def test_unaligned_poster_is_the_made_before_after_not_a_reel_frame(tmp_path):
    """An unaligned reel cuts from before to after: no frame shows both, so render.py writes reel.poster.jpg
    (stacked before|after) and the worker uses it, scaled to the grid's 540 px."""
    sys.path.insert(0, os.path.join(ROOT, "worker"))
    import worker
    import cv2
    import numpy as np
    out = tmp_path / "reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=108x192:d=2:r=30",
                    "-pix_fmt", "yuv420p", str(out)], check=True)
    made = np.zeros((1920, 1080, 3), np.uint8); made[:960] = (40, 200, 40)
    cv2.imwrite(str(tmp_path / "reel.poster.jpg"), made)
    worker.make_poster(str(out), "roof", str(tmp_path / "p.jpg"))
    p = cv2.imread(str(tmp_path / "p.jpg"))
    assert p.shape[:2] == (960, 540) and p[200, 270, 1] > 150 and p[700, 270].max() < 30


# ---- run 51: jobs come back (retry, a changed line or shot), workers die, clips don't open ----
def store(tmp_path, monkeypatch, jid="20261221-dddd0001", **kw):
    monkeypatch.syspath_prepend(f"{ROOT}/worker")
    import worker
    monkeypatch.setattr(worker, "DATA", str(tmp_path))
    d = tmp_path / "jobs" / jid
    (d / "in").mkdir(parents=True)
    (d / "job.json").write_text(json.dumps({**dict(id=jid, createdAt="x", status="queued", template="driveway"), **kw}))
    return worker, d, lambda: json.loads((d / "job.json").read_text())


def test_a_job_can_be_queued_again(tmp_path, monkeypatch):
    """'Try again' set the job back to queued but the first claim's lock file stayed: it waited forever."""
    worker, d, job = store(tmp_path, monkeypatch)
    for _ in range(2):
        j = worker.claim_next()
        assert j and worker.claim_next() is None         # held: nobody else takes it
        worker.unlock(j["id"])


def test_a_dead_workers_job_is_started_again_once(tmp_path, monkeypatch):
    worker, d, job = store(tmp_path, monkeypatch, status="rendering", stage="Composing frames")
    hold = subprocess.Popen([sys.executable, "-c", "import fcntl,sys,time\nf=open(sys.argv[1],'a')\nfcntl.flock(f,2)\nprint('x',flush=True)\ntime.sleep(60)",
                             str(d / ".lock")], stdout=subprocess.PIPE)
    hold.stdout.readline()
    worker.recover()
    assert job()["status"] == "rendering"                # its worker is alive
    hold.kill(); hold.wait()
    worker.recover()
    assert job()["status"] == "queued" and job()["tries"] == 1
    (d / "job.json").write_text(json.dumps({**job(), "status": "rendering"}))
    worker.recover()                                     # it killed the worker twice: stop, say so
    assert job()["status"] == "failed" and "our side" in job()["error"]


def test_recover_leaves_remote_renders_alone(tmp_path, monkeypatch):
    worker, d, job = store(tmp_path, monkeypatch, status="rendering", remote={"tag": "job-x"})
    worker.recover()
    assert job()["status"] == "rendering"


def test_failure_names_the_clip_that_does_not_open(tmp_path, monkeypatch):
    import numpy as np, cv2
    worker, d, job = store(tmp_path, monkeypatch)
    cv2.imwrite(str(d / "in" / "before.jpg"), np.full((64, 36, 3), 90, np.uint8))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=1", "-pix_fmt", "yuv420p",
                    str(d / "in" / "action1.mp4")], check=True)
    (d / "in" / "after.mov").write_bytes((d / "in" / "action1.mp4").read_bytes()[:3000])     # cut off while copying
    assert worker.unreadable(str(d / "in")) == ["after"]
    assert worker.failure(str(d), "Traceback ...")["bad"] == ["after"]
    os.remove(d / "in" / "after.mov")
    f = worker.failure(str(d), "Traceback ...")
    assert f["bad"] == [] and "our side" in f["error"]   # every clip opens: don't blame the contractor's phone


def test_new_version_replaces_every_output_and_a_failed_one_replaces_nothing(tmp_path, monkeypatch):
    worker, d, job = store(tmp_path, monkeypatch, version=1)
    for n in ("reel.mp4", "poster.jpg", "photo.jpg", "feed.mp4"):
        (d / n).write_text("old")
    res = worker.render(job())                           # no clips: render.py fails
    assert res["status"] == "failed" and res["version"] == 1
    assert (d / "reel.mp4").read_text() == "old" and not (d / "new").exists()
    new = d / "new"; new.mkdir()
    for n in ("reel.mp4", "poster.jpg", "photo.jpg"):
        (new / n).write_text("new")
    worker.publish(str(new), str(d))
    assert (d / "reel.mp4").read_text() == "new" and (d / "photo.jpg").read_text() == "new"
    assert not (d / "feed.mp4").exists() and not new.exists()   # the old feed cut doesn't match the new reel


def test_photo_hints_speak_of_photos(tmp_path):
    """Photos from a past job got clip advice ("This clip is low resolution ... Film in 1080p or 4K")."""
    sys.path.insert(0, f"{ROOT}/worker")
    import worker
    clip_low = dict(code="low_res", message="This clip is low resolution and will look soft. Film in 1080p or 4K.")
    side = dict(code="landscape", message="Filmed sideways: the reel shows the whole shot as a card so it stays sharp. "
                                          "Hold the phone upright next time to fill the screen.")
    apart = dict(code="not_lined_up", message="The after wasn't filmed from the same spot as the before ...")
    (tmp_path / "reel.footage.json").write_text(json.dumps({
        "before": {"kind": "image", "warnings": [clip_low]},
        "action1": {"kind": "image", "warnings": [side]},
        "after": {"kind": "image", "warnings": [clip_low, apart]},
        "action2": {"kind": "video", "warnings": [clip_low]},
        "action3": {"kind": "image", "warnings": []},
    }))
    h = worker.hints_for(str(tmp_path / "reel.mp4"))
    assert set(h) == {"before", "action1", "after", "action2"}
    for slot in ("before", "action1", "after"):
        for w in h[slot]:
            assert "clip" not in w["message"].lower() and "filmed" not in w["message"].lower(), w
    assert h["before"][0]["code"] == "low_res" and "original" in h["before"][0]["message"]
    assert h["before"][0]["message"] == h["after"][0]["message"]          # still one card on the job page
    assert h["action1"][0]["message"].startswith("Taken sideways") and "whole photo" in h["action1"][0]["message"]
    assert "taken from the same spot" in h["after"][1]["message"]
    assert h["action2"] == [clip_low]                                     # a real clip keeps the clip advice


def test_a_guided_after_that_missed_gets_told_what_the_guide_said(tmp_path):
    """The after was filmed with the Film button: 'use the Film button next time' was advice already followed."""
    sys.path.insert(0, f"{ROOT}/worker")
    import worker
    apart = dict(code="not_lined_up", message="The after wasn't filmed from the same spot ... Film the after with the "
                                               "Film button next time ...")
    (tmp_path / "reel.footage.json").write_text(json.dumps({"after": {"kind": "video", "warnings": [apart]},
                                                            "before": {"kind": "video", "warnings": []}}))
    out = str(tmp_path / "reel.mp4")
    back = worker.hints_for(out, {"after": "back"})["after"][0]
    assert back["code"] == "not_lined_up" and '"Step back a little"' in back["message"]
    assert "Film button" not in back["message"] and "turns green" in back["message"]
    ok = worker.hints_for(out, {"after": "ok"})["after"][0]["message"]
    assert "lined up in the camera" in ok and "Film button" not in ok
    assert worker.hints_for(out, {"before": "ok"})["after"] == [apart]   # after not filmed on the guide: unchanged
    assert worker.hints_for(out)["after"] == [apart]


def test_every_guide_code_has_words():
    """Each code the camera can record (web/lib/lineup.ts GUIDE_CODES) is said back in words, not as "Find the spot"
    by default (run 75 added tiltleft / tiltright)."""
    import re
    sys.path.insert(0, f"{ROOT}/worker")
    import worker
    src = open(f"{ROOT}/web/lib/lineup.ts").read()
    codes = re.findall(r'"([a-z]+)"', re.search(r"GUIDE_CODES = \[([^\]]*)\]", src).group(1))
    assert "tiltleft" in codes and "tiltright" in codes
    for c in codes:
        if c != "ok":
            assert c in worker.GUIDE_SAID, c
            assert worker.GUIDE_SAID[c] in src, c                       # the same words the crew saw on the camera
