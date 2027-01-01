"""Web API contract (needs a production build: cd web && npx next build). Starts its own server."""
import json, os, socket, subprocess, sys, time, urllib.request, urllib.error
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def stop(p):
    """npx leaves next-server running when only npx is terminated (runs leaked ~135 MB each until the box ran out
    of memory): end the server's whole process group."""
    import signal
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.wait()


pytestmark = pytest.mark.skipif(not os.path.exists(os.path.join(WEB, ".next", "BUILD_ID")), reason="web not built")


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    data = tmp_path_factory.mktemp("data")
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    p = subprocess.Popen(["npx", "next", "start", "-p", str(port)], cwd=WEB, start_new_session=True, env={**os.environ, "CREWREEL_DATA": str(data)},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/api/jobs", timeout=1); break
        except Exception:
            time.sleep(.5)
    yield base, data
    stop(p)


def call(base, method, path, body=None, ctype="application/json"):
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    req = urllib.request.Request(base + path, data, {"Content-Type": ctype} if data is not None else {}, method=method)
    try:
        r = urllib.request.urlopen(req); return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def get(base, path):
    try:
        r = urllib.request.urlopen(base + path); return r.status
    except urllib.error.HTTPError as e:
        return e.code


def draft(base):
    code, body = call(base, "POST", "/api/drafts")
    assert code == 201
    return body["id"]


def put(base, jid, slot, name, data):
    return call(base, "PUT", f"/api/drafts/{jid}/{slot}?name={name}", data, "application/octet-stream")


def test_rejects_missing_clips_with_plain_message(server):
    base, _ = server
    jid = draft(base)
    assert put(base, jid, "before", "b.mp4", b"x" * 10)[0] == 200
    code, body = call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway"})
    assert code == 400 and body["error"] == "Still missing: After."      # process shots are optional (run 37)


def test_a_lone_before_photo_is_taken_as_a_collage(server):
    """Run 65: a past job's before / after collage goes in Before alone (render/collage.py splits it); a lone before
    VIDEO still needs its after."""
    base, _ = server
    jid = draft(base)
    assert put(base, jid, "before", "collage.jpg", b"x")[0] == 200
    code, body = call(base, "POST", "/api/jobs", {"draft": jid, "template": "house-wash"})
    assert code == 201, body


def test_photos_from_a_past_job_make_a_reel_and_unknown_types_are_refused(server):
    """Run 37: every slot takes a photo (process shots too), so a past job's camera roll makes a reel."""
    base, _ = server
    jid = draft(base)
    for slot, name in (("before", "b.jpg"), ("action1", "a.jpg"), ("after", "c.jpg")):
        assert put(base, jid, slot, name, b"x")[0] == 200
    code, body = call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway"})
    assert code == 201, body
    jid = draft(base)                                                    # just a before and an after
    for slot, name in (("before", "b.jpg"), ("after", "c.jpg")):
        assert put(base, jid, slot, name, b"x")[0] == 200
    code, body = call(base, "POST", "/api/jobs", {"draft": jid, "template": "roof"})
    assert code == 201, body
    jid = draft(base)
    assert put(base, jid, "before", "evil.sh", b"x")[0] == 400
    assert put(base, jid, "nope", "a.mp4", b"x")[0] == 400


def test_streams_upload_and_queues_job(server):
    base, data = server
    jid = draft(base)
    big = os.urandom(20 * 1024 * 1024)
    assert put(base, jid, "before", "b.JPG", b"x")[0] == 200
    assert put(base, jid, "action1", "a.MOV", big)[1]["bytes"] == len(big)
    assert put(base, jid, "after", "c.mp4", b"x")[0] == 200
    assert put(base, jid, "after", "c2.mov", b"yy")[0] == 200            # re-pick replaces the old clip
    code, body = call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway", "title": "Drive",
                                                  "fields": {"hook": "Clean\r\n*now*"}})
    assert code == 201
    d = data / "jobs" / jid
    job = json.loads((d / "job.json").read_text())
    assert job["status"] == "queued" and job["files"] == {"before": "before.jpg", "action1": "action1.mov", "after": "after.mov"}
    assert job["params"]["hook"] == "Clean\n*now*"
    assert (d / "in" / "action1.mov").read_bytes() == big
    assert not (d / "in" / "after.mp4").exists()
    assert get(base, f"/api/jobs/{jid}") == 200
    assert put(base, jid, "before", "b.jpg", b"x")[0] == 404              # no uploads into a queued job


def test_drafts_are_hidden_from_the_reels_list(server):
    base, _ = server
    jid = draft(base)
    r = urllib.request.urlopen(base + "/api/jobs")
    assert jid not in [j["id"] for j in json.loads(r.read())]


def test_files_route_only_serves_outputs(server):
    base, _ = server
    assert get(base, "/api/files/20261126-deadbeef/job.json") == 404
    assert get(base, "/api/files/..%2F..%2Fetc/reel.mp4") == 404
    assert get(base, "/api/jobs/..%2Fprofile") == 404


def leads(data):
    d = data / "leads"
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))] if d.exists() else []


def test_quote_request_is_stored_and_credited_to_the_reel(server):
    base, data = server
    jid = draft(base)                                                  # any existing job id counts as a reel ref
    before = len(leads(data))
    code, _ = call(base, "POST", "/api/leads", {"name": "  Sigga  ", "contact": "+354 555 1234", "address": "Laugavegur 1",
                                                "services": ["Roof", "Hot tub"], "message": "Moss on the north side", "ref": jid})
    assert code == 201
    assert len(leads(data)) == before + 1
    l = next(x for x in leads(data) if x["name"] == "Sigga")
    assert l["name"] == "Sigga" and l["services"] == ["Roof"] and l["ref"] == jid and not l.get("seen")
    # unknown reel ids are dropped, not trusted
    assert call(base, "POST", "/api/leads", {"name": "Anna", "contact": "a@b.is", "ref": "20990101-ffffffff"})[0] == 201
    assert next(x for x in leads(data) if x["name"] == "Anna").get("ref") is None


def test_quote_request_needs_a_way_to_reply_and_drops_bots(server):
    base, data = server
    n = len(leads(data))
    code, body = call(base, "POST", "/api/leads", {"name": "Jón", "contact": "12"})
    assert code == 400 and "phone number or email" in body["error"]
    assert call(base, "POST", "/api/leads", {"name": "", "contact": "a@b.is"})[1]["error"] == "Add your name."
    assert call(base, "POST", "/api/leads", {"name": "Bot", "contact": "a@b.is", "website": "http://spam"})[0] == 201
    assert len(leads(data)) == n                                       # honeypot: looks accepted, nothing stored
    assert get(base, "/q") == 200 and get(base, "/quotes") == 200


def test_guided_camera_films_keeps_and_sends_clips(server, tmp_path):
    """Film the before in the browser camera, leave, come back: it's still there, the after shows it as a
    ghost, and the filmed clips upload like picked ones (fake camera device)."""
    base, data = server
    clip = tmp_path / "a.mp4"; clip.write_bytes(b"\x00" * 2048)
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [base, clip] = JSON.parse(process.argv.at(-1));
      const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
      const c = await b.newContext({ viewport: { width: 390, height: 844 } });
      const p = await c.newPage(); const out = {};
      await p.goto(base + '/jobs/new');
      const film = async (n) => {
        await p.locator('.drop').nth(n).locator('.drop-acts .btn:not(.ghost)').click();
        await p.waitForFunction(() => document.querySelector('.cam-view')?.videoWidth > 0);
        // the ghost is read out of the before clip, a moment after the camera is up
        const t0 = Date.now(); if (n === 2) await p.waitForSelector('.cam-ghost', { timeout: 6000 }).catch(() => {});
        out['wait' + n] = Date.now() - t0;
        out['ghost' + n] = await p.locator('.cam-ghost').count();
        await p.click('.cam-rec');
        out['good' + n] = await p.waitForSelector('.cam-time.ok', { timeout: 15000 }).then(() => 1, () => 0);
        await p.click('.cam-rec'); await p.getByRole('button', { name: 'Use this clip' }).click();
      };
      await film(0);                                         // before
      await p.waitForTimeout(300);
      await p.reload(); await p.waitForSelector('.drop.filled', { timeout: 15000 });   // crew closes the app, comes back
      out.keptBefore = await p.locator('.drop').nth(0).locator('.small').first().innerText();
      await film(1);                                         // the cleaning: filmed with its sound
      await film(2);                                         // after, with the before as ghost
      await p.click('button[type=submit]');
      await p.waitForURL(/\\/jobs\\/[0-9]/, { timeout: 45000 });
      out.url = p.url();
      await p.goto(base + '/jobs/new'); await p.waitForTimeout(800);
      out.cleared = await p.locator('.drop.filled').count();
      console.log(JSON.stringify(out)); await b.close();
    })();"""
    r = subprocess.run(["node", "-e", js, json.dumps([base, str(clip)])], capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    out = json.loads(r.stdout)
    assert out["ghost0"] == 0 and out["ghost2"] == 1, out          # ghost only on the after shot
    assert out["good0"] == 1 and out["good2"] == 1, out            # timer says long enough at ~5 s
    assert "before-" in out["keptBefore"], out                     # survived the reload
    jid = out["url"].rstrip("/").split("/")[-1]
    job = json.loads((data / "jobs" / jid / "job.json").read_text())
    assert job["status"] == "queued" and job["files"]["before"].startswith("before.") and job["files"]["after"].startswith("after.")
    assert (data / "jobs" / jid / "in" / job["files"]["before"]).stat().st_size > 20_000   # real video bytes
    audio = lambda f: subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
                                      "-of", "csv=p=0", str(data / "jobs" / jid / "in" / job["files"][f])],
                                     capture_output=True, text=True).stdout.strip()
    assert audio("action1") == "audio" and audio("before") == ""   # process shot keeps the spray; before stays silent
    assert out["cleared"] == 0, out                                 # sent clips are forgotten on the phone


@pytest.fixture(scope="module")
def locked(tmp_path_factory):
    """Same build, started with CREWREEL_PASSWORD: everything but the quote page needs the sign-in cookie."""
    data = tmp_path_factory.mktemp("locked")
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    env = {**os.environ, "CREWREEL_DATA": str(data), "CREWREEL_PASSWORD": "hunter2-long", "CREWREEL_INSECURE_COOKIE": "1"}
    p = subprocess.Popen(["npx", "next", "start", "-p", str(port)], cwd=WEB, start_new_session=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/q", timeout=1); break
        except Exception:
            time.sleep(.5)
    yield base, data
    stop(p)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def test_password_protects_the_app_but_not_the_quote_page(locked):
    base, data = locked
    op = urllib.request.build_opener(NoRedirect)
    def status(path, cookie=None):
        req = urllib.request.Request(base + path, headers={"Cookie": cookie} if cookie else {})
        try:
            return op.open(req).status
        except urllib.error.HTTPError as e:
            return e.code
    assert status("/") == 307 and status("/quotes") == 307 and status("/api/jobs") == 401
    assert status("/q") == 200 and status("/manifest.webmanifest") == 200 and status("/icons/icon-192.png") == 200
    assert call(base, "POST", "/api/leads", {"name": "Ann", "contact": "ann@example.com"})[0] == 201
    assert status("/api/files/20261126-deadbeef/poster.jpg") == 404          # public route, just no such file
    assert status("/api/files/20261126-deadbeef/reel.mp4") == 404           # public proof, just no such file
    assert status("/api/files/20261126-deadbeef/feed.mp4") == 401           # everything else needs sign-in
    assert status("/api/files/20261126-deadbeef/photo.jpg") == 401          # the contractor's Google post photo too
    assert status("/api/files/20261126-deadbeef/photo-feed.jpg") == 401     # and the 4:5 feed photo
    assert status("/", "cr_session=9999999999999.forged") == 307
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const base = process.argv.at(-1); const b = await chromium.launch(); const p = await b.newPage();
      await p.goto(base + '/quotes'); await p.fill('input[name=password]', 'wrong'); await p.click('button[type=submit]');
      await p.waitForSelector('.error'); const bad = p.url();
      await p.fill('input[name=password]', 'hunter2-long'); await p.click('button[type=submit]');
      await p.waitForURL(/\\/quotes$/); const h = await p.textContent('h1');
      console.log(JSON.stringify({ bad, h })); await b.close();
    })();"""
    r = subprocess.run(["node", "-e", js, base], capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert r.returncode == 0, r.stderr[-1200:]
    out = json.loads(r.stdout)
    assert "bad=1" in out["bad"] and out["h"] == "Quote requests"


def test_clip_upload_route_checks_sign_in_itself(locked):
    base, _ = locked
    code, body = call(base, "PUT", "/api/drafts/20261126-deadbeef/before?name=b.mp4", b"x" * 10, "application/octet-stream")
    assert code == 401


def test_push_alerts_subscribe_and_never_block_a_quote(server):
    base, data = server
    r = urllib.request.urlopen(base + "/api/push"); key = json.loads(r.read())["publicKey"]
    assert len(key) > 80 and (data / "vapid.json").exists()                  # keys made on first use, kept
    assert call(base, "POST", "/api/push", {"endpoint": "http://x"})[0] == 400
    # a real-looking subscription whose push service is unreachable
    keys = json.loads(subprocess.run(["node", "-e", """
      const c = require('crypto'); const e = c.createECDH('prime256v1'); e.generateKeys();
      console.log(JSON.stringify({ p256dh: e.getPublicKey('base64url'), auth: c.randomBytes(16).toString('base64url') }));"""],
      capture_output=True, text=True, check=True).stdout)
    sub = {"endpoint": "https://127.0.0.1:9/push/abc", "keys": keys}
    assert call(base, "POST", "/api/push", sub)[0] == 201
    assert len(list((data / "push").glob("*.json"))) == 1
    code, _ = call(base, "POST", "/api/leads", {"name": "Push Test", "contact": "p@example.com", "services": ["Roof"]})
    assert code == 201 and any(l["name"] == "Push Test" for l in leads(data))
    # a finished reel rings once per version (.told), a dead push service doesn't matter; stale drafts go, fresh stay
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jid, f = finished(base, data, finishedAt=now)
    old, _ = finished(base, data, finishedAt="2026-01-01T00:00:00Z")
    keep = draft(base)
    told = data / "jobs" / jid / ".told"
    for _ in range(40):
        if told.exists():
            break
        time.sleep(.5)
    assert told.read_text() == now and not (data / "jobs" / old / ".told").exists() and (data / "jobs" / keep).exists()
    assert call(base, "DELETE", "/api/push", {"endpoint": sub["endpoint"]})[0] == 200
    assert list((data / "push").glob("*.json")) == []


def test_resumable_upload_survives_a_dropped_connection(server):
    """Chunked protocol: what arrived is kept, GET says how much, the next chunk continues; out-of-step
    chunks are refused (no corrupt clips); half-sent clips don't travel with the job."""
    base, data = server
    jid = draft(base)
    clip = os.urandom(3 * 1024 * 1024 + 123)
    q = lambda off: f"/api/drafts/{jid}/action1?name=a.mov&offset={off}&total={len(clip)}"
    assert call(base, "GET", f"/api/drafts/{jid}/action1?name=a.mov") == (200, {"received": 0, "done": False})
    code, body = call(base, "PUT", q(0), clip[:1_000_000], "application/octet-stream")
    assert code == 200 and body == {"slot": "action1", "received": 1_000_000, "done": False}
    # a chunk from the wrong place is refused and says where the server is
    code, body = call(base, "PUT", q(500_000), clip[500_000:900_000], "application/octet-stream")
    assert code == 409 and body["received"] == 1_000_000
    # connection drops mid-chunk: the bytes that made it are kept
    host, port = base.split("//")[1].split(":")
    s = socket.create_connection((host, int(port)))
    s.sendall((f"PUT {q(1_000_000)} HTTP/1.1\r\nHost: x\r\nContent-Type: application/octet-stream\r\n"
               f"Content-Length: 1500000\r\n\r\n").encode() + clip[1_000_000:1_600_000])
    time.sleep(.5); s.close(); time.sleep(.8)
    code, body = call(base, "GET", f"/api/drafts/{jid}/action1?name=a.mov")
    have = body["received"]
    assert code == 200 and not body["done"] and 1_000_000 < have <= 1_600_000
    code, body = call(base, "PUT", q(have), clip[have:], "application/octet-stream")
    assert code == 200 and body["done"] is True and body["bytes"] == len(clip)
    assert (data / "jobs" / jid / "in" / "action1.mov").read_bytes() == clip
    assert call(base, "GET", f"/api/drafts/{jid}/action1?name=a.mov")[1] == {"received": len(clip), "done": True}
    # bad ranges, and the total still capped at 500 MB
    assert call(base, "PUT", f"/api/drafts/{jid}/before?name=b.mp4&offset=5&total=5", b"x", "application/octet-stream")[0] == 400
    assert call(base, "PUT", f"/api/drafts/{jid}/before?name=b.mp4&offset=0&total={600 * 1024 * 1024}", b"x",
                "application/octet-stream")[0] == 413
    # an abandoned half clip for an optional shot is dropped when the job is queued
    assert put(base, jid, "before", "b.mp4", b"x")[0] == 200 and put(base, jid, "after", "c.mp4", b"x")[0] == 200
    assert call(base, "PUT", f"/api/drafts/{jid}/action2?name=x.mp4&offset=0&total=100", b"y" * 10, "application/octet-stream")[0] == 200
    assert call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway"})[0] == 201
    assert not list((data / "jobs" / jid / "in").glob("*.part"))


def test_phone_upload_resumes_after_signal_loss(server, tmp_path):
    """The New reel form, a 20 MB clip, and the network failing twice mid-upload: the reel still gets
    queued, the clip arrives byte-identical, and no chunk is sent twice in full."""
    base, data = server
    big = os.urandom(20 * 1024 * 1024 + 7)
    (tmp_path / "a.mov").write_bytes(big)
    (tmp_path / "b.jpg").write_bytes(b"\xff\xd8" + b"x" * 1000)
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [base, a, b] = JSON.parse(process.argv.at(-1));
      const br = await chromium.launch(); const p = await br.newPage();
      const out = { puts: 0, bytes: 0, notes: [] };
      let killed = 0;
      await p.route('**/api/drafts/*/action1?*', async route => {
        const r = route.request();
        if (r.method() === 'PUT') {
          out.puts++; out.bytes += (r.postDataBuffer() || []).length;
          if (out.puts === 2 || out.puts === 4) { killed++; return route.abort('connectionreset'); }
        }
        return route.continue();
      });
      await p.goto(base + '/jobs/new');
      await p.locator('.drop').nth(0).locator('input[type=file]').setInputFiles(b);
      await p.locator('.drop').nth(1).locator('input[type=file]').setInputFiles(a);
      await p.locator('.drop').nth(2).locator('input[type=file]').setInputFiles(b);
      await p.evaluate(() => { window.__notes = []; new MutationObserver(() => {
        const t = document.querySelector('[aria-live]')?.textContent || '';
        if (t.startsWith('Signal') && !window.__notes.includes(t)) window.__notes.push(t);
      }).observe(document.body, { subtree: true, childList: true, characterData: true }); });
      await p.click('button[type=submit]');
      await p.waitForFunction(() => window.__notes.length > 0, null, { timeout: 30000 }).catch(() => {});
      out.notes = await p.evaluate(() => window.__notes).catch(() => []);
      await p.waitForURL(/\\/jobs\\/[0-9]/, { timeout: 60000 });
      out.url = p.url(); out.killed = killed;
      console.log(JSON.stringify(out)); await br.close();
    })();"""
    r = subprocess.run(["node", "-e", js, json.dumps([base, str(tmp_path / "a.mov"), str(tmp_path / "b.jpg")])],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    out = json.loads(r.stdout)
    jid = out["url"].rstrip("/").split("/")[-1]
    assert out["killed"] == 2
    assert (data / "jobs" / jid / "in" / "action1.mov").read_bytes() == big
    assert out["bytes"] <= len(big) + 2 * 8 * 1024 * 1024        # only the two dropped chunks were resent
    assert out["notes"], out                                      # the crew was told what's happening


def test_landing_page_is_public_and_signups_stay_private(locked):
    """The ad's landing page and its trial form work without sign-in; the list of sign-ups needs it."""
    base, data = locked
    op = urllib.request.build_opener(NoRedirect)
    def status(path):
        try:
            return op.open(base + path).status
        except urllib.error.HTTPError as e:
            return e.code
    assert status("/start") == 200 and status("/start?plan=pro&utm_source=fb") == 200
    assert status("/signups") == 307
    assert call(base, "POST", "/api/signups", {"name": "Bo", "business": "Bo Wash", "email": "bo@example.com"})[0] == 201
    assert len(list((data / "signups").glob("*.json"))) == 1


def test_trial_signup_keeps_the_ad_it_came_from(server, tmp_path):
    base, data = server
    code, body = call(base, "POST", "/api/signups", {"name": "Ann", "business": "Ann's Wash", "email": "nope"})
    assert code == 400 and "email" in body["error"]
    assert call(base, "POST", "/api/signups", {"name": "Bot", "business": "x", "email": "b@x.io", "website": "spam"})[0] == 201
    assert not (data / "signups").exists()                                   # honeypot: nothing stored
    # through the real page on a phone: plan from the pricing button, utm params from the ad link
    js = """
    const { chromium, devices } = require('playwright');
    (async () => {
      const base = process.argv.at(-1); const b = await chromium.launch();
      const p = await (await b.newContext({ ...devices['iPhone 13'] })).newPage();
      await p.goto(base + '/start?plan=pro&utm_source=facebook&utm_campaign=driveway-v1&fbclid=abc#trial');
      const noScroll = await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
      await p.fill('input[name=name]', 'Ann Lee'); await p.fill('input[name=business]', 'Shine Exterior');
      await p.fill('input[name=email]', 'Ann@Shine.co'); await p.selectOption('select[name=trade]', 'Soft washing');
      await p.click('form.lp-form button'); await p.waitForSelector('.lp-done');
      console.log(JSON.stringify({ noScroll })); await b.close();
    })();"""
    r = subprocess.run(["node", "-e", js, base], capture_output=True, text=True, cwd=ROOT, timeout=90)
    assert r.returncode == 0, r.stderr[-1200:]
    assert json.loads(r.stdout)["noScroll"]                                  # no sideways scroll on a phone
    [f] = list((data / "signups").glob("*.json"))
    s = json.loads(f.read_text())
    assert s["plan"] == "pro" and s["email"] == "ann@shine.co" and s["trade"] == "Soft washing"
    assert s["src"] == {"utm_source": "facebook", "utm_campaign": "driveway-v1", "fbclid": "abc"}
    html = urllib.request.urlopen(base + "/signups").read().decode()
    assert "Shine Exterior" in html and "facebook · driveway-v1" in html


@pytest.fixture(scope="module")
def limited(tmp_path_factory):
    """A Starter deployment with limits switched on (CREWREEL_ENFORCE_LIMITS=1)."""
    data = tmp_path_factory.mktemp("limited")
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    p = subprocess.Popen(["npx", "next", "start", "-p", str(port)], cwd=WEB, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env={**os.environ, "CREWREEL_DATA": str(data), "CREWREEL_PLAN": "starter", "CREWREEL_ENFORCE_LIMITS": "1"})
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/api/jobs", timeout=1); break
        except Exception:
            time.sleep(.5)
    yield base, data
    stop(p)


def _job(data, jid, status, created):
    d = data / "jobs" / jid
    d.mkdir(parents=True)
    (d / "job.json").write_text(json.dumps({"id": jid, "createdAt": created, "template": "driveway", "title": "x",
                                            "status": status, "params": {}, "files": {}}))


def test_monthly_allowance_counts_real_reels_and_stops_at_the_limit(limited):
    import datetime
    base, data = limited
    now = datetime.datetime.now(datetime.timezone.utc)
    this = now.strftime("%Y-%m-01T08:00:00.000Z")
    last = (now.replace(day=1) - datetime.timedelta(days=3)).strftime("%Y-%m-%dT08:00:00.000Z")
    for i in range(7):
        _job(data, f"20260101-aaaa000{i}", "done", this)
    _job(data, "20260101-bbbb0000", "failed", this)                       # failed render: doesn't count
    _job(data, "20260101-cccc0000", "done", last)                         # last month: doesn't count
    u = call(base, "GET", "/api/usage")[1]
    assert (u["used"], u["limit"], u["left"], u["blocked"]) == (7, 8, 1, False)
    assert "7 of 8 reels this month" in urllib.request.urlopen(base + "/").read().decode()
    # the 8th goes through end to end
    jid = draft(base)
    for slot, name in (("before", "b.jpg"), ("action1", "a.mp4"), ("after", "c.jpg")):
        assert put(base, jid, slot, name, b"x")[0] == 200
    assert call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway"})[0] == 201
    # the 9th is stopped before anything is uploaded, with a message that says what to do
    code, body = call(base, "POST", "/api/drafts")
    assert code == 403 and body["limit"] and "8 reels on Starter" in body["error"] and "Pro" in body["error"]
    u = call(base, "GET", "/api/usage")[1]
    assert u["blocked"] and u["message"] == body["error"]


def test_done_job_offers_the_before_after_photo(server):
    """Google shows post photos 4:3: the job page puts the 4:3 before|after photo (render/still.py) with the
    Google Business post text, and serves it; older jobs without one keep the poster button."""
    base, data = server
    for jid, photo in (("20261209-ph000001", True), ("20261209-ph000002", False)):
        d = data / "jobs" / jid
        d.mkdir(parents=True)
        (d / "job.json").write_text(json.dumps(dict(id=jid, createdAt="2026-12-09T00:00:00Z", template="driveway",
                                                    title="Drive", status="done", params={}, files={})))
        (d / "reel.mp4").write_bytes(b"\0" * 100)
        (d / "poster.jpg").write_bytes(b"\xff\xd8" + b"\0" * 50)
        if photo:
            (d / "photo.jpg").write_bytes(b"\xff\xd8" + b"\0" * 80)
            (d / "photo-feed.jpg").write_bytes(b"\xff\xd8" + b"\0" * 90)
    html = urllib.request.urlopen(base + "/jobs/20261209-ph000001").read().decode()
    assert "Before/after photo" in html and "/api/files/20261209-ph000001/photo.jpg" in html
    assert "this before/after photo" in html
    assert "/api/files/20261209-ph000001/photo-feed.jpg" in html and "photo post with this before/after" in html
    r45 = urllib.request.urlopen(base + "/api/files/20261209-ph000001/photo-feed.jpg")
    assert r45.headers["Content-Type"] == "image/jpeg" and len(r45.read()) == 92
    r = urllib.request.urlopen(base + "/api/files/20261209-ph000001/photo.jpg")
    assert r.headers["Content-Type"] == "image/jpeg" and len(r.read()) == 82
    old = urllib.request.urlopen(base + "/jobs/20261209-ph000002").read().decode()
    assert "Poster image" in old and "photo.jpg" not in old and "photo-feed.jpg" not in old


def test_reshoot_hints_are_grouped_and_the_line_up_tip_leads(server):
    """One cause (a phone filming at 720p) warned on every clip: five identical cards under 'For next time'. Same
    message -> one card naming the clips in filming order; the line-up tip (it changes the reel most) comes first."""
    base, data = server
    jid = "20261211-hint0001"
    d = data / "jobs" / jid
    d.mkdir(parents=True)
    low = dict(code="low_res", message="This clip is low resolution and will look soft. Film in 1080p or 4K.")
    lined = dict(code="not_lined_up", message="The after wasn't filmed from the same spot as the before.")
    hints = {"after": [low, lined], "before": [low], "action1": [low]}
    (d / "job.json").write_text(json.dumps(dict(id=jid, createdAt="2026-12-11T00:00:00Z", template="driveway",
                                                title="Drive", status="done", params={}, files={}, hints=hints)))
    (d / "reel.mp4").write_bytes(b"\0" * 100)
    html = urllib.request.urlopen(base + "/jobs/" + jid).read().decode().split("self.__next_f")[0]   # page, not RSC data
    assert html.count("low resolution") == 1 and html.count("same spot as the before") == 1
    assert html.index("same spot as the before") < html.index("low resolution")
    assert "Every shot" in html                       # driveway: before, cleaning, after all warned
    listing = urllib.request.urlopen(base + "/").read().decode()
    assert "2 tips for next time" in listing                  # distinct tips, not one per clip


def test_quote_page_starts_with_the_reels_service_picked(server):
    """A homeowner who tapped the roof reel's link most likely wants the roof done: 'Roof' starts picked (one tap
    less, still changeable). Without a known reel nothing is picked."""
    import re
    base, data = server
    jid = "20261211-roof0001"
    d = data / "jobs" / jid
    d.mkdir(parents=True)
    (d / "job.json").write_text(json.dumps(dict(id=jid, createdAt="2026-12-11T01:00:00Z", template="roof",
                                                title="Roof", status="done", params={}, files={})))
    (d / "reel.mp4").write_bytes(b"\0" * 100)
    page = lambda q: urllib.request.urlopen(base + "/q" + q).read().decode().split("self.__next_f")[0]
    picked = lambda html: re.findall(r'<input type="checkbox"[^>]*checked=""[^>]*/?><span>([^<]+)</span>', html)
    assert [x.strip() for x in picked(page("?r=" + jid))] == ["Roof"]
    assert picked(page("")) == [] and picked(page("?r=nope")) == []


def test_film_flow_capture_for_ad_b(tmp_path):
    """Ad B footage: the guided camera filming a before, then the after over its ghost, captured at 1080x1920."""
    import numpy as np, cv2
    for n, v in (("b", 90), ("a", 170)):
        img = np.full((1280, 720, 3), v, np.uint8); cv2.rectangle(img, (200, 300), (520, 900), (40, 60, 80), -1)
        cv2.imwrite(str(tmp_path / f"{n}.jpg"), img)
    out = tmp_path / "cap.mp4"
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "capture_film.py"), str(tmp_path / "b.jpg"),
                        str(tmp_path / "a.jpg"), str(out)], capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stderr[-1500:]
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:format=duration", "-of", "json",
                           str(out)], capture_output=True, text=True).stdout
    j = json.loads(info)
    assert (j["streams"][0]["width"], j["streams"][0]["height"]) == (1080, 1920)
    assert 12 < float(j["format"]["duration"]) < 25          # before + review + after with ghost + review


# ---- run 51: changing a reel after seeing it ----
def finished(base, data, **kw):
    """A job that has been through the renderer (driveway, all three shots)."""
    jid = draft(base)
    for slot, name in (("before", "a.jpg"), ("action1", "b.mp4"), ("after", "c.jpg")):
        assert put(base, jid, slot, name, slot.encode() * 50)[0] == 200
    assert call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway", "title": "Drive, 14 Oak Street"})[0] == 201
    f = data / "jobs" / jid / "job.json"
    f.write_text(json.dumps({**json.loads(f.read_text()), "status": "done", "version": 1, **kw}))
    for n in ("reel.mp4", "poster.jpg"):
        (data / "jobs" / jid / n).write_bytes(b"v1")
    return jid, f


def test_change_words_and_one_shot_keeps_the_rest(server):
    base, data = server
    jid, f = finished(base, data)
    d2 = call(base, "POST", "/api/drafts", {"for": jid})[1]["id"]
    assert put(base, d2, "after", "new.mov", b"better after")[0] == 200
    code, b = call(base, "PATCH", f"/api/jobs/{jid}", {"draft": d2, "remove": ["action1", "before"], "surface": "patio",
                                                       "fields": {"hook": "Moss?\n*Gone.*", "nope": "x"}, "title": "Patio"})
    assert code == 200 and b["rendering"] is True
    j = json.loads(f.read_text())
    assert j["status"] == "queued" and j["title"] == "Patio" and j["params"] == {"hook": "Moss?\n*Gone.*", "surface": "patio"}
    assert j["files"] == {"before": "before.jpg", "after": "after.mov"}           # the before is required: it stays
    assert sorted(os.listdir(data / "jobs" / jid / "in")) == ["after.mov", "before.jpg"]
    assert (data / "jobs" / jid / "in" / "after.mov").read_bytes() == b"better after"
    assert not (data / "jobs" / d2).exists()
    assert get(base, f"/api/files/{jid}/reel.mp4") == 200                          # the last version is still up
    html = urllib.request.urlopen(f"{base}/jobs/{jid}").read().decode()
    assert "Making the new version" in html and "reel.mp4?v=1" in html
    assert call(base, "PATCH", f"/api/jobs/{jid}", {"title": "x"})[0] == 409      # not while it's being made


def test_change_limits_and_no_needless_renders(server):
    base, data = server
    jid, f = finished(base, data)
    code, b = call(base, "PATCH", f"/api/jobs/{jid}", {"title": "New name", "surface": "driveway", "fields": {}})
    j = json.loads(f.read_text())
    assert code == 200 and b["rendering"] is False and j["status"] == "done" and j["title"] == "New name"
    f.write_text(json.dumps({**j, "edits": 5}))
    assert call(base, "PATCH", f"/api/jobs/{jid}", {"fields": {"hook": "Hi"}})[0] == 409
    assert call(base, "POST", "/api/drafts", {"for": jid})[0] == 409
    f.write_text(json.dumps({**j, "edits": 5, "status": "failed", "version": 0, "bad": ["after"]}))   # a failed job can always be fixed
    html = urllib.request.urlopen(f"{base}/jobs/{jid}").read().decode()
    assert "open the After shot" in html.replace("<!-- -->", "") and f"/jobs/{jid}/edit" in html
    d2 = call(base, "POST", "/api/drafts", {"for": jid})[1]["id"]
    put(base, d2, "after", "x.jpg", b"ok")
    assert call(base, "PATCH", f"/api/jobs/{jid}", {"draft": d2})[0] == 200
    j = json.loads(f.read_text())
    assert j["status"] == "queued" and not j.get("bad") and j["version"] == 0


def test_source_clips_are_private_and_the_quote_page_never_shows_the_job_name(locked):
    base, data, jar = locked[0], locked[1], None
    jid = "20261221-abcd1234"
    d = data / "jobs" / jid
    (d / "in").mkdir(parents=True)
    (d / "in" / "before.jpg").write_bytes(b"x")
    (d / "job.json").write_text(json.dumps(dict(id=jid, createdAt="2026-12-21T01:00:00Z", template="driveway", status="done",
                                                title="Mrs Hall, 14 Oak Street", params={}, files={"before": "before.jpg"})))
    assert get(base, f"/api/jobs/{jid}/in/before") == 401
    html = urllib.request.urlopen(f"{base}/q?r={jid}").read().decode()
    assert jid in html and "Oak Street" not in html


def test_reel_ready_alert_says_what_happened_and_old_drafts_are_cleared(tmp_path):
    """lib/ready.ts on its own: one alert per finished version, the failed ones say what to do, 3-day-old drafts go."""
    def job(i, **kw):
        d = tmp_path / "jobs" / f"20261221-aaaa000{i}"
        (d / "in").mkdir(parents=True)
        (d / "job.json").write_text(json.dumps({**dict(id=d.name, createdAt="2026-12-21T00:00:00Z", template="roof", title=f"Job {i}",
                                                       params={}, files={}, finishedAt="2026-12-21T10:00:00Z"), **kw}))
        return d
    job(1, status="done", version=1); job(2, status="done", version=2); job(3, status="failed", bad=["after"])
    job(4, status="rendering"); stale = job(5, status="draft", createdAt="2026-12-17T00:00:00Z"); fresh = job(6, status="draft")
    out = tmp_path / "out"
    subprocess.run(["npx", "tsc", "--outDir", str(out), "--module", "commonjs", "--target", "es2022", "--esModuleInterop", "--skipLibCheck",
                    "--moduleResolution", "node", "lib/ready.ts"], cwd=WEB, check=True, capture_output=True)
    js = """const r = require(process.argv[1]); (async () => { const sent = [], s = async (...a) => { sent.push(a); };
      const now = Date.parse('2026-12-21T10:05:00Z'); await r.tellReady(now, s); await r.tellReady(now, s); await r.clearDrafts(now);
      console.log(JSON.stringify(sent)); })();"""
    ready = next(out.rglob("ready.js"))
    sent = json.loads(subprocess.run(["node", "-e", js, str(ready)], capture_output=True, text=True, check=True, cwd=WEB,
                                     env={**os.environ, "CREWREEL_DATA": str(tmp_path), "NODE_PATH": os.path.join(WEB, "node_modules")}).stdout)
    by = {s[2][-1]: s for s in sent}
    assert len(sent) == 3 and by["1"][0] == "Your reel is ready" and by["2"][0] == "Your new version is ready"
    assert "Swap it" in by["3"][1] and by["1"][3] == "reel-20261221-aaaa0001"
    assert not stale.exists() and fresh.exists()


def test_words_preview_is_the_template_itself(server, tmp_path):
    """The job form shows the crew's words over their own photo with the reel's own HTML (api/preview), updated as they type."""
    base, _ = server
    for bad in ("/api/preview/_lib/../../worker/worker.py", "/api/preview/_lib/%2e%2e%2f%2e%2e%2fREADME.md", "/api/preview/nope/index.html",
                "/api/preview/ad-reel-sells/index.html", "/api/preview/_lib/nope.js"):
        assert get(base, bad) == 404, bad
    assert get(base, "/api/preview/_lib/motion.js") == 200 and get(base, "/api/preview/_lib/fonts/InterDisplay-Bold.otf") == 200
    import cv2, numpy as np
    img = tmp_path / "x.jpg"; cv2.imwrite(str(img), np.full((640, 360, 3), 120, np.uint8))
    js = """
    const { chromium } = require('playwright');
    (async () => {
      const [base, img] = JSON.parse(process.argv.at(-1)); const b = await chromium.launch(); const out = { errs: [] };
      const p = await b.newPage({ viewport: { width: 390, height: 844 } }); p.on('pageerror', e => out.errs.push(e.message));
      await p.goto(base + '/jobs/new'); await p.getByText('Roof soft wash').click();
      const inp = p.locator('.drop input[type=file]');
      await inp.nth(0).setInputFiles(img); await inp.nth(1).setInputFiles(img); await inp.nth(3).setInputFiles(img);
      const said = async i => { const f = await (await p.locator('.still iframe').nth(i).elementHandle()).contentFrame();
        await f.waitForSelector('body[data-ready]', { state: 'attached' });
        return f.evaluate(() => ['hook', 'plateV', 'big'].filter(i => { const e = document.getElementById(i), w = e.querySelector('.w') || e;
          return getComputedStyle(e).display !== 'none' && +getComputedStyle(w).opacity > .9 && w.getBoundingClientRect().height > 0; }).map(i => document.getElementById(i).textContent)); };
      await p.waitForTimeout(900); out.stock = [await said(0), await said(1), await said(2)];
      await p.locator('textarea[name=hook]').fill('<img src=x onerror=alert(1)> Moss?\\n*Gone.*'); await p.waitForTimeout(1500);
      out.mine = await said(0); out.n = await p.locator('.still').count(); out.wide = await p.evaluate(() => document.documentElement.scrollWidth);
      console.log(JSON.stringify(out)); await b.close();
    })();"""
    r = json.loads(subprocess.run(["node", "-e", js, json.dumps([base, str(img)])], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert r["errs"] == [] and r["n"] == 3 and r["wide"] == 390
    assert "Black streaks?" in r["stock"][0][0] and "Soft wash" in r["stock"][1][0] and "Ridge to gutter." in r["stock"][2][0], r
    assert "Moss?" in r["mine"][0] and "<img" in r["mine"][0]              # shown as text, never run


def test_what_the_guide_said_is_kept_per_take(server):
    """Run 73: job.filmed (the guided camera's state when each take was started) — known codes, sent slots only; a
    re-shot take brings its own, a replaced / removed one takes its record with it."""
    base, data = server
    jid = draft(base)
    for slot, name in (("before", "a.mp4"), ("action1", "b.mp4"), ("after", "c.mp4")):
        assert put(base, jid, slot, name, b"x" * 50)[0] == 200
    code, _ = call(base, "POST", "/api/jobs", {"draft": jid, "template": "driveway",
                                               "filmed": {"after": "back", "action1": "evil", "nope": "ok", "before": 3}})
    assert code == 201
    f = data / "jobs" / jid / "job.json"
    assert json.loads(f.read_text())["filmed"] == {"after": "back"}
    f.write_text(json.dumps({**json.loads(f.read_text()), "status": "done", "version": 1}))
    d2 = call(base, "POST", "/api/drafts", {"for": jid})[1]["id"]
    assert put(base, d2, "after", "new.mp4", b"y" * 50)[0] == 200
    assert call(base, "PATCH", f"/api/jobs/{jid}", {"draft": d2, "filmed": {"after": "ok", "before": "left"}})[0] == 200
    assert json.loads(f.read_text())["filmed"] == {"after": "ok"}               # the before wasn't re-shot
    f.write_text(json.dumps({**json.loads(f.read_text()), "status": "done"}))
    d3 = call(base, "POST", "/api/drafts", {"for": jid})[1]["id"]
    assert put(base, d3, "after", "c.jpg", b"z" * 50)[0] == 200                 # replaced by a camera-roll photo
    assert call(base, "PATCH", f"/api/jobs/{jid}", {"draft": d3})[0] == 200
    assert json.loads(f.read_text())["filmed"] == {}
