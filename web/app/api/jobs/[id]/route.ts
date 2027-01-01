import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import path from "path";
import { getJob, jobDir, saveJob, type Job } from "@/lib/store";
import { templateById } from "@/lib/templates";
import { canEdit, cleanParams, editsLeft, MAX_EDITS } from "@/lib/edit";
import { PHOTO_EXT, VIDEO_EXT } from "@/lib/upload";
import { cleanFilmed } from "@/lib/lineup";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

async function find(id: string) {
  try { return await getJob(id); } catch { return null; /* bad id */ }
}

export async function GET(_: Request, { params }: Ctx) {
  const job = await find((await params).id);
  if (!job) return NextResponse.json({ error: "Not found" }, { status: 404 });
  return NextResponse.json(job);
}

const no = (error: string, status = 400) => NextResponse.json({ error }, { status });

// Change a reel: {fields, surface, feed, title} as in POST /api/jobs, plus `draft` (a folder from POST /api/drafts {for: id}
// holding only the shots that replace the current ones) and `remove` (optional shots to leave out). Everything else the
// job already has. The finished reel stays up until the worker has the new one.
export async function PATCH(req: Request, { params }: Ctx) {
  let body: Record<string, unknown>;
  try { body = await req.json(); } catch { return no("Bad request."); }
  const job = await find((await params).id);
  const tpl = job && templateById(job.template);
  if (!job || !tpl || job.status === "draft") return no("Not found", 404);
  if (!canEdit(job)) {
    return no(job.status === "done" ? `This reel has been changed ${MAX_EDITS} times. Make a new one from the clips instead.`
                                    : "This reel is being made right now. Change it when it's done.", 409);
  }

  const fresh: Record<string, string> = {};            // slot -> new file name
  let draft: Job | null = null;
  if (body.draft) {
    draft = await find(String(body.draft));
    if (!draft || draft.status !== "draft") return no("Upload expired. Start again.", 404);
    let names: string[] = [];
    try { names = await fs.readdir(path.join(jobDir(draft.id), "in")); } catch { /* nothing sent */ }
    for (const n of names) {
      const { name, ext } = path.parse(n);
      const slot = tpl.slots.find(s => s.name === name);
      if (!slot || ![...VIDEO_EXT, ...PHOTO_EXT].includes(ext)) continue;
      if (slot.kind === "video" && !VIDEO_EXT.includes(ext)) return no(`${slot.label}: needs a video, not a photo.`);
      fresh[name] = n;
    }
  }
  const remove = (Array.isArray(body.remove) ? body.remove : [])
    .filter((s): s is string => tpl.slots.some(x => x.name === s && x.optional) && !!job.files[s] && !fresh[s]);
  const title = String(body.title || "").trim().slice(0, 60) || job.title;
  const words = cleanParams(tpl, (body.fields || {}) as Record<string, unknown>, body.surface);
  const feed = body.feed === true;
  const same = (a: Record<string, string>, b: Record<string, string>) =>
    [...new Set([...Object.keys(a), ...Object.keys(b)])].every(k => (a[k] || "") === (b[k] || ""));
  const changed = Object.keys(fresh).length > 0 || remove.length > 0 || (feed && !job.feed) ||
    !same({ surface: tpl.surfaces?.[0].id || "", ...words }, { surface: tpl.surfaces?.[0].id || "", ...job.params });
  if (!changed) {                                       // only the name (which isn't in the reel), or nothing at all
    if (title !== job.title || feed !== !!job.feed) await saveJob({ ...job, title, feed });
    return NextResponse.json({ id: job.id, rendering: false });
  }

  const dir = path.join(jobDir(job.id), "in");
  const files = { ...job.files };
  for (const s of remove) { await fs.rm(path.join(dir, files[s]), { force: true }); delete files[s]; }
  for (const [s, n] of Object.entries(fresh)) {
    if (files[s] && files[s] !== n) await fs.rm(path.join(dir, files[s]), { force: true });   // before.jpg -> before.mov
    await fs.rename(path.join(jobDir(draft!.id), "in", n), path.join(dir, n));
    files[s] = n;
  }
  if (draft) await fs.rm(jobDir(draft.id), { recursive: true, force: true });
  // a re-shot take brings what the guide said when it was filmed; a replaced or removed one takes its record with it
  const filmed = { ...(job.filmed || {}) };
  for (const sl of [...remove, ...Object.keys(fresh)]) delete filmed[sl];
  Object.assign(filmed, cleanFilmed(body.filmed, Object.keys(fresh)));
  const had = job.status === "done" ? 1 : 0;            // a job that never rendered has no version to count from
  await saveJob({ ...job, title, params: words, files, feed, filmed, status: "queued", queuedAt: new Date().toISOString(),
    stage: undefined, error: undefined, bad: undefined, remote: undefined, tries: 0,
    version: job.version || had, edits: MAX_EDITS - editsLeft(job) + (job.status === "done" ? 1 : 0) });
  return NextResponse.json({ id: job.id, rendering: true });
}
