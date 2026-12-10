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
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1",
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
