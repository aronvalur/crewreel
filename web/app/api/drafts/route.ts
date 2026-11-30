// Step 1 of an upload: reserve a job folder. Clips are then streamed one by one
// (PUT /api/drafts/<id>/<slot>) and the job is queued with POST /api/jobs.
import { NextResponse } from "next/server";
import { newId, saveJob, listJobs } from "@/lib/store";
import { usage, blocked, limitMessage } from "@/lib/plan";

export const runtime = "nodejs";

export async function POST() {
  const u = usage(await listJobs());       // stop before the crew uploads anything they can't use this month
  if (blocked(u)) return NextResponse.json({ error: limitMessage(u), limit: true }, { status: 403 });
  const id = newId();
  await saveJob({ id, createdAt: new Date().toISOString(), template: "", title: "", status: "draft", params: {}, files: {} });
  return NextResponse.json({ id }, { status: 201 });
}
