// Step 1 of an upload: reserve a job folder. Clips are then streamed one by one
// (PUT /api/drafts/<id>/<slot>) and the job is queued with POST /api/jobs.
import { NextResponse } from "next/server";
import { newId, saveJob, listJobs, getJob } from "@/lib/store";
import { canEdit } from "@/lib/edit";
import { usage, blocked, limitMessage } from "@/lib/plan";

export const runtime = "nodejs";

// {for: <job>}: a folder for the shots that replace some of a finished reel's (PATCH /api/jobs/<job>); no allowance used.
export async function POST(req: Request) {
  const body = await req.json().catch(() => ({})) as { for?: unknown };
  let edit = null;
  if (body.for) {
    try { edit = await getJob(String(body.for)); } catch { /* bad id */ }
    if (!edit || !canEdit(edit)) return NextResponse.json({ error: "This reel can't be changed right now." }, { status: 409 });
  }
  const u = usage(await listJobs());       // stop before the crew uploads anything they can't use this month
  if (!edit && blocked(u)) return NextResponse.json({ error: limitMessage(u), limit: true }, { status: 403 });
  const id = newId();
  await saveJob({ id, createdAt: new Date().toISOString(), template: "", title: "", status: "draft", params: {}, files: {} });
  return NextResponse.json({ id }, { status: 201 });
}
