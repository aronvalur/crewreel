// "Your reel is ready" on the contractor's phone. The renderer (worker/worker.py, or GitHub's machine) only writes
// job.json; this watches for jobs that just finished and sends the alert, once per finished version (in/../.told).
// Also clears uploads that were started and never sent (the phone keeps its own copy for the same 3 days, lib/keep.ts).
import { promises as fs } from "fs";
import path from "path";
import { DATA, getJob, jobDir, listJobs, type Job } from "./store";
import { notifyAll } from "./push";

const RECENT = 30 * 60e3;                 // after a restart: nobody wants an alert about yesterday's reel
const DRAFT_DAYS = 3;

export function readyText(j: Job): { title: string; body: string } {
  if (j.status === "failed") {
    return { title: "Your reel needs a hand", body: j.bad?.length ? `${j.title}: one of the clips didn't open. Swap it and we'll carry on.` : `${j.title}: it didn't render. Tap to try again.` };
  }
  return { title: (j.version || 1) > 1 ? "Your new version is ready" : "Your reel is ready", body: `${j.title}. Tap to watch and post it.` };
}

export async function tellReady(now = Date.now(), send = notifyAll) {
  let told = 0;
  for (const j of await listJobs()) {
    if ((j.status !== "done" && j.status !== "failed") || !j.finishedAt || now - Date.parse(j.finishedAt) > RECENT) continue;
    const mark = path.join(jobDir(j.id), ".told");
    if ((await fs.readFile(mark, "utf8").catch(() => "")) === j.finishedAt) continue;
    await fs.writeFile(mark, j.finishedAt);                       // first, so a slow push service can't make it ring twice
    const { title, body } = readyText(j);
    await send(title, body, `/jobs/${j.id}`, `reel-${j.id}`);
    told++;
  }
  return told;
}

export async function clearDrafts(now = Date.now()) {
  const ids = await fs.readdir(path.join(DATA, "jobs")).catch(() => [] as string[]);
  for (const id of ids) {
    const j = /^[a-z0-9-]{6,40}$/.test(id) ? await getJob(id) : null;
    if (!j || j.status !== "draft" || !(now - Date.parse(j.createdAt) > DRAFT_DAYS * 864e5)) continue;
    await fs.rm(jobDir(id), { recursive: true, force: true });
  }
}

export function watchReady() {
  const g = globalThis as { __crewreelReady?: boolean };
  if (g.__crewreelReady) return;
  g.__crewreelReady = true;
  let busy = false, n = 0;
  setInterval(async () => {
    if (busy) return;
    busy = true;
    try {
      await tellReady();
      if (n++ % 720 === 0) await clearDrafts();                    // at start, then about hourly
    } catch (e) { console.error("ready:", e); }
    busy = false;
  }, 5000).unref();
}
