// Step 3 of an upload: turn a draft (clips already streamed to disk) into a queued job.
import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import path from "path";
import { getJob, jobDir, saveJob, listJobs } from "@/lib/store";
import { templateById } from "@/lib/templates";
import { cleanParams } from "@/lib/edit";
import { PHOTO_EXT, VIDEO_EXT } from "@/lib/upload";
import { usage, blocked, limitMessage } from "@/lib/plan";
import { GUIDE_CODES } from "@/lib/lineup";

export const runtime = "nodejs";

export async function GET() {
  return NextResponse.json(await listJobs());
}

export async function POST(req: Request) {
  let body: Record<string, unknown>;
  try { body = await req.json(); } catch { return NextResponse.json({ error: "Bad request." }, { status: 400 }); }
  const tpl = templateById(String(body.template || ""));
  if (!tpl) return NextResponse.json({ error: "Pick a reel style." }, { status: 400 });
  let job = null;
  try { job = await getJob(String(body.draft || "")); } catch { /* bad id */ }
  if (!job || job.status !== "draft") return NextResponse.json({ error: "Upload expired. Start again." }, { status: 404 });

  let present: string[] = [];
  try { present = await fs.readdir(path.join(jobDir(job.id), "in")); } catch { /* none yet */ }
  const files: Record<string, string> = {};
  const missing: string[] = [];
  for (const slot of tpl.slots) {
    const f = present.find(n => path.parse(n).name === slot.name && !n.endsWith(".part"));
    if (!f) { if (!slot.optional) missing.push(slot.label); continue; }
    if (slot.kind === "video" && !VIDEO_EXT.includes(path.extname(f))) {
      return NextResponse.json({ error: `${slot.label}: needs a video, not a photo.` }, { status: 400 });
    }
    if (![...VIDEO_EXT, ...PHOTO_EXT].includes(path.extname(f))) continue;
    files[slot.name] = f;
  }
  // a lone before photo is a before / after collage: the renderer splits it (render/collage.py), so no after is needed
  const after = tpl.slots.find(s => s.name === "after");
  if (after && !files.after && files.before && PHOTO_EXT.includes(path.extname(files.before))) {
    const i = missing.indexOf(after.label);
    if (i >= 0) missing.splice(i, 1);
  }
  if (missing.length) return NextResponse.json({ error: `Still missing: ${missing.join(", ")}.` }, { status: 400 });
  const u = usage(await listJobs());
  if (blocked(u)) return NextResponse.json({ error: limitMessage(u), limit: true }, { status: 403 });

  const params = cleanParams(tpl, (body.fields || {}) as Record<string, unknown>, body.surface);
  const title = String(body.title || "").trim().slice(0, 60) || tpl.title;
  // half-sent clips the crew gave up on (resumable uploads) don't travel with the job
  for (const n of present) if (n.endsWith(".part")) await fs.rm(path.join(jobDir(job.id), "in", n), { force: true });
  // what the guided camera said when each take was started (only slots that were sent, only known codes)
  const filmed: Record<string, string> = {};
  for (const [k, v] of Object.entries((body.filmed || {}) as Record<string, unknown>))
    if (files[k] && (GUIDE_CODES as readonly string[]).includes(String(v))) filmed[k] = String(v);
  await saveJob({ ...job, createdAt: new Date().toISOString(), template: tpl.id, title, status: "queued", params, files, feed: body.feed === true,
    ...(Object.keys(filmed).length ? { filmed } : {}) });
  return NextResponse.json({ id: job.id }, { status: 201 });
}
