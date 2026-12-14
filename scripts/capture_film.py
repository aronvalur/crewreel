"""Ad B footage: a 1080x1920 screen capture of the guided camera filming a job's before, then its after with the
before as a ghost (docs/ADS.md B). Needs the web app built (cd web && npx next build).

  python scripts/capture_film.py <before clip> <after clip> <out.mp4>

The clips play through Chrome's fake camera, so the capture shows the real UI over the customer's real footage.
Only a real customer's clips (with their OK) for anything published; CC bank clips for internal checks only."""
import os, shutil, socket, subprocess, sys, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def y4m(src, out, seconds=12):
    """Chrome's fake camera wants raw y4m; it loops the file. 720x1280 portrait, 30 fps, cover-cropped."""
    loop = ["-loop", "1"] if src.lower().endswith((".jpg", ".jpeg", ".png")) else ["-stream_loop", "-1"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *loop, "-i", src, "-t", str(seconds), "-vf",
                    "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p", out], check=True)


def main(before, after, out):
    work = tempfile.mkdtemp(prefix="crewreel-cap-")
    data = os.path.join(work, "data")
    os.makedirs(data)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = subprocess.Popen(["npx", "next", "start", "-p", str(port)], cwd=os.path.join(ROOT, "web"), start_new_session=True,
                           env={**os.environ, "CREWREEL_DATA": data}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/api/jobs", timeout=1); break
            except Exception:
                time.sleep(.5)
        y4m(before, os.path.join(work, "before.y4m")); y4m(after, os.path.join(work, "after.y4m"))
        r = subprocess.run(["node", os.path.join(ROOT, "scripts", "capture_film.js"), base, os.path.join(work, "before.y4m"),
                            os.path.join(work, "after.y4m"), work], cwd=ROOT, capture_output=True, text=True, timeout=180)
        if r.returncode:
            raise SystemExit(r.stderr[-1500:])
        print("capture:", r.stdout.strip())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "frames.txt"),
                        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
                        "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-movflags", "+faststart", out], check=True)
    finally:
        import signal                                  # npx's next-server child outlives npx: end the whole group
        try:
            os.killpg(srv.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        srv.wait()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
