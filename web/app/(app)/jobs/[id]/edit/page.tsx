import { notFound, redirect } from "next/navigation";
import path from "path";
import { getJob, getProfile } from "@/lib/store";
import { lookOf } from "@/lib/look";
import { templateById } from "@/lib/templates";
import { canEdit } from "@/lib/edit";
import { VIDEO_EXT } from "@/lib/upload";
import type { Current } from "../../slot";
import EditForm from "./form";

export const dynamic = "force-dynamic";

export default async function EditPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let job = null;
  try { job = await getJob(id); } catch { /* bad id */ }
  const tpl = job && templateById(job.template);
  if (!job || !tpl) notFound();
  if (!canEdit(job)) redirect(`/jobs/${id}`);
  const current: Record<string, Current> = {};
  for (const [slot, file] of Object.entries(job.files)) {
    current[slot] = { url: `/api/jobs/${id}/in/${slot}?v=${job.version || 0}.${job.edits || 0}`, video: VIDEO_EXT.includes(path.extname(file)),
      bad: job.bad?.includes(slot) };
  }
  return <EditForm id={id} tplId={tpl.id} title={job.title} params={job.params} feed={!!job.feed} current={current} failed={job.status === "failed"} look={lookOf(await getProfile())} />;
}
