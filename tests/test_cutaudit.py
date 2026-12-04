"""scripts/cutaudit.py tells cuts from glitches and catches a brightness pump at a join."""
import os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import cutaudit  # noqa: E402


def write(path, frames):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "270x480",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", path],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()


def test_cut_glitch_and_pump(tmp_path):
    rng = np.random.default_rng(0)
    a, b = rng.uniform(60, 140, (480, 270)), rng.uniform(60, 140, (480, 270))
    fr = [a] * 30 + [b] * 15                                   # 1.0 s: a cut
    fr += [b + 60] + [b] * 14                                  # 1.5 s: a one-frame flash (glitch)
    fr += [b * (1 + .6 * np.sin(np.pi * k / 20)) for k in range(21)] + [b] * 9   # a pump around 2.33 s
    path = str(tmp_path / "r.mp4")
    write(path, fr)
    r = cutaudit.audit(path, cuts=[1.0, 2.33])
    cut = [j for j in r["jumps"] if j["cut"]]
    assert any(abs(j["t"] - 1.0) < .04 for j in cut)
    off = [j for j in r["jumps"] if j["spike"] and not j["cut"]]
    assert any(abs(j["t"] - 1.5) < .07 for j in off)
    assert any(p["cut"] == 2.33 and p["luma"][1] > 150 for p in r["pumps"])
