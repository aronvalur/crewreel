// Screen capture of the guided camera (the Film flow) for ad B ("Filming takes 60 seconds", docs/ADS.md).
// Chrome's fake camera plays the customer's own before / after clips (y4m), the page is captured frame by frame
// through the DevTools screencast at 1080x1920 (crisp UI, unlike recordVideo), then stitched at 30 fps.
//   node scripts/capture_film.js <base url> <before.y4m> <after.y4m> <work dir>   -> <work dir>/frames.txt + jpgs
// scripts/capture_film.py runs the web app, converts the clips and calls this.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');

const [base, beforeY4m, afterY4m, work] = process.argv.slice(2);
const frames = [];                       // [{ file, ts }]
let n = 0;

async function session(y4m, slot, steps) {
  const c = await chromium.launchPersistentContext(path.join(work, 'profile'), {
    viewport: { width: 405, height: 720 }, deviceScaleFactor: 8 / 3, isMobile: true, hasTouch: true,
    args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--use-file-for-fake-video-capture=' + y4m],
  });
  const p = c.pages()[0] || await c.newPage();
  await p.goto(base + '/jobs/new'); await p.waitForTimeout(600);
  const drop = slot === 'last' ? p.locator('.drop').last() : p.locator('.drop').nth(slot);
  await drop.locator('.drop-acts .btn:not(.ghost)').click();
  await p.waitForFunction(() => document.querySelector('.cam-view')?.videoWidth > 0);
  const cdp = await c.newCDPSession(p);
  cdp.on('Page.screencastFrame', async f => {
    const file = path.join(work, `f${String(n++).padStart(5, '0')}.jpg`);
    fs.writeFileSync(file, Buffer.from(f.data, 'base64'));
    frames.push({ file, ts: f.metadata.timestamp });
    await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 1080, maxHeight: 1920, everyNthFrame: 1 });
  await steps(p);
  await cdp.send('Page.stopScreencast');
  await p.getByRole('button', { name: 'Use this clip' }).click().catch(() => {});
  await p.waitForTimeout(500);
  await c.close();
}

(async () => {
  const film = secs => async p => {
    await p.waitForTimeout(1200);                        // the instruction reads, the frame settles
    await p.tap('.cam-rec'); await p.waitForTimeout(secs * 1000);
    await p.tap('.cam-rec'); await p.waitForTimeout(900);   // the review screen
  };
  const parts = [];
  await session(beforeY4m, 0, film(5.6)); parts.push(frames.splice(0));
  // the after: the before shows as a ghost and the line-up hint guides; a beat longer before recording
  await session(afterY4m, 'last', async p => { await p.waitForTimeout(1500); await film(5.4)(p); }); parts.push(frames.splice(0));
  // ffconcat with each frame held until the next one (the screencast only sends changed frames)
  const lines = ['ffconcat version 1.0'];
  for (const fr of parts) fr.forEach((f, i) => {
    const d = i + 1 < fr.length ? Math.max(.001, fr[i + 1].ts - f.ts) : 1 / 30;
    lines.push(`file '${path.basename(f.file)}'`, `duration ${d.toFixed(4)}`);
  });
  const last = parts.at(-1).at(-1);
  if (last) lines.push(`file '${path.basename(last.file)}'`);
  fs.writeFileSync(path.join(work, 'frames.txt'), lines.join('\n') + '\n');
  console.log(JSON.stringify({ frames: parts.map(x => x.length) }));
})().catch(e => { console.error(e); process.exit(1); });
