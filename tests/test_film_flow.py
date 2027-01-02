"""The Film button end to end, on a phone-sized page with a fake camera (Chromium's file-fed capture device): the
line-up tip reads the live view against the before's ghost, a take is recorded, used and uploaded, and the renderer
places the landscape before's window where the after was filmed.

Run 73 found with exactly this that a lined-up after ("Lined up — hold it there") next to a camera-roll before photo
came out "not lined up" (ingest.footprint_window). Needs the web build (cd web && npx next build)."""
import json, os, subprocess, sys
import numpy as np
import cv2
import pytest

from test_web_api import WEB, server, stop  # noqa: F401  (server: the module fixture)
from test_footprint import scene

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import ingest  # noqa: E402

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not os.path.exists(os.path.join(WEB, ".next", "BUILD_ID")), reason="web not built")]


def feed(path, img, cx, gain=1.0, deg=0):
    """A y4m the fake camera plays in a loop: the phone held upright at the before's spot, aimed at cx. gain < 1: the
    light has dropped since the before (dusk, the wall now in shade). deg: the phone rolled (the scene turns the other
    way on screen; cv2 counts anticlockwise)."""
    h, w = img.shape[:2]
    if deg:
        img = cv2.warpAffine(img, cv2.getRotationMatrix2D((cx * w, h / 2), deg, 1), (w, h), borderMode=cv2.BORDER_REFLECT)
    cw = int(h * 9 / 16)
    x0 = int(np.clip(cx * w - cw / 2, 0, w - cw))
    png = str(path) + ".png"
    crop = np.clip(img[:, x0:x0 + cw].astype(np.float32) * gain, 0, 255).astype(np.uint8)
    cv2.imwrite(png, cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", png, "-t", "2", "-r", "15",
                    "-vf", "scale=360:640,format=yuv420p", str(path)], check=True)
    return str(path)


JS = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, y4m, before, record] = process.argv.slice(1);
  const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
    `--use-file-for-fake-video-capture=${y4m}`] });
  const ctx = await b.newContext({ ...devices['iPhone 13'], permissions: ['camera', 'microphone'] });
  const p = await ctx.newPage();
  const out = {};
  try {
    await p.goto(base + '/jobs/new');
    await p.getByText('House wash transformation').click();
    await p.locator('input[type=file]').first().setInputFiles(before);
    await p.getByRole('button', { name: 'Film' }).last().click();            // the After slot
    await p.locator('.cam-tip').first().waitFor();
    await p.waitForTimeout(2500);                                            // the tip settles (2 agreeing reads)
    out.tip = await p.locator('.cam-tip').first().textContent();
    out.cls = await p.locator('.cam-tip').first().getAttribute('class');
    if (record === '1') {
      await p.getByRole('button', { name: 'Record' }).click();
      await p.waitForTimeout(5500);
      await p.getByRole('button', { name: 'Stop' }).click();
      await p.getByRole('button', { name: 'Use this clip' }).click();
      out.slot = await p.locator('.drop').last().textContent();
      await p.getByRole('button', { name: 'Make my reel' }).click();
      await p.waitForURL(/\/jobs\/\d{8}-/, { timeout: 60000 });
      out.url = p.url();
    }
  } catch (e) { out.error = String(e); }
  console.log(JSON.stringify(out));
  await b.close();
})();
"""


def film(base, y4m, before, record=False):
    r = subprocess.run(["node", "-e", JS, base, y4m, before, "1" if record else "0"], capture_output=True, text=True,
                       cwd=ROOT, timeout=180)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert "error" not in out, out
    return out


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    d = tmp_path_factory.mktemp("film")
    s = scene(13)
    before = str(d / "before.jpg")
    cv2.imwrite(before, cv2.cvtColor(s, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return d, s, before


def test_the_tip_says_which_way_to_aim(server, site):
    base, _ = server
    d, s, before = site
    # aimed right of the ghost's middle: the content sits too far left in the view -> aim left
    assert film(base, feed(d / "right.y4m", s, .64), before)["tip"] == "Aim a little left"
    assert film(base, feed(d / "left.y4m", s, .36), before)["tip"] == "Aim a little right"


def test_a_darker_after_is_told_before_it_is_filmed(server, site):
    # run 75: lined up, but the light has dropped: the tip says so (amber), and it still counts as lined up
    base, _ = server
    d, s, before = site
    out = film(base, feed(d / "dusk.y4m", s, .5, gain=.6), before)
    assert out["tip"] == "Lined up — but darker than the before", out
    assert "dim" in out["cls"].split(), out


def test_a_phone_rolled_against_the_before_is_told_which_way_to_tilt(server, site):
    # run 75: rolled 5 degrees the aim tip sent the crew left / right; the camera now says to tilt, and which way
    base, _ = server
    d, s, before = site
    assert film(base, feed(d / "ccw.y4m", s, .5, deg=5), before)["tip"] == "Tilt the phone's top a little left"
    assert film(base, feed(d / "cw.y4m", s, .5, deg=-5), before)["tip"] == "Tilt the phone's top a little right"


def test_a_lined_up_take_is_uploaded_and_placed(server, site):
    base, data = server
    d, s, before = site
    out = film(base, feed(d / "ok.y4m", s, .5), before, record=True)
    assert out["tip"].startswith("Lined up"), out
    jid = out["url"].rstrip("/").split("/")[-1]
    job = json.loads((data / "jobs" / jid / "job.json").read_text())
    assert job["status"] == "queued" and job["template"] == "house-wash"
    assert job["filmed"] == {"after": "ok"}                              # what the guide said at record time
    after = data / "jobs" / jid / "in" / job["files"]["after"]
    assert after.suffix in (".mp4", ".webm") and after.stat().st_size > 1000
    info = ingest.probe(str(after))
    assert info["height"] > info["width"]                                  # filmed upright
    src_before = data / "jobs" / jid / "in" / job["files"]["before"]
    xb, xa = ingest.footprint_window(str(src_before), str(after), max_seconds=30)
    assert xa is None and abs(xb - .5) < .03, xb                           # where the guide lined it up
