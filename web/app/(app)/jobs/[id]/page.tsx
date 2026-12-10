import { notFound } from "next/navigation";
import { existsSync } from "fs";
import path from "path";
import { getJob, getProfile, saveJob, jobDir } from "@/lib/store";
import { templateById } from "@/lib/templates";
import { caption, gbpPost, reviewText } from "@/lib/caption";
import { statusText } from "@/lib/status";
import { revalidatePath } from "next/cache";
import Poll from "./poll";
import CopyButton from "./copy";

export const dynamic = "force-dynamic";

async function retry(form: FormData) {
  "use server";
  const job = await getJob(String(form.get("id")));
  if (job && job.status === "failed") {
    await saveJob({ ...job, status: "queued", error: undefined, stage: undefined });
    revalidatePath(`/jobs/${job.id}`);
  }
}

export default async function JobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let job = null;
  try { job = await getJob(id); } catch { /* bad id */ }
  if (!job) notFound();
  const tpl = templateById(job.template);
  const profile = await getProfile();
  const hints = Object.entries(job.hints || {}).flatMap(([slot, hs]) =>
    hs.map(h => ({ slot: tpl?.slots.find(s => s.name === slot)?.label || slot, ...h })));

  if (job.status !== "done") {
    return (
      <div style={{ maxWidth: 560 }} className="stack">
        <h1>{job.title}</h1>
        {job.status === "failed" ? (
          <>
            <p className="error">This reel didn&apos;t render.</p>
            <p className="muted small">{job.error || "Something went wrong on our side."}</p>
            <form action={retry}><input type="hidden" name="id" value={job.id} />
              <button className="btn" type="submit">Try again</button></form>
          </>
        ) : (
          <>
            <p className="muted">{statusText(job)}. Usually two to three minutes. You can leave this page; the reel will be on your Reels page.</p>
            <div className="bar"><i style={{ width: job.status === "queued" ? "4%" : stagePct(job.stage) }} /></div>
            <Poll id={job.id} status={job.status} stage={job.stage || ""} />
          </>
        )}
      </div>
    );
  }

  const text = caption(job, profile);
  // 4:3 before|after photo (render/still.py): Google shows post photos 4:3, so the 9:16 poster lost most of itself
  const photo = existsSync(path.join(jobDir(job.id), "photo.jpg")) ? `/api/files/${job.id}/photo.jpg` : null;
  // 4:5 side-by-side before|after: the tallest photo a Facebook / Instagram feed shows, for a photo post of the same job
  const feedPhoto = existsSync(path.join(jobDir(job.id), "photo-feed.jpg")) ? `/api/files/${job.id}/photo-feed.jpg` : null;
  const texts: { title: string; note: string; body: string; image?: string; tall?: boolean }[] = [
    { title: "Caption", body: text, image: feedPhoto || undefined, tall: true,
      note: feedPhoto ? "Instagram, Facebook, TikTok. Post it with the reel, or as a photo post with this before/after."
                      : "Instagram, Facebook, TikTok." },
    { title: "Google Business post", body: gbpPost(job, profile), image: photo || undefined,
      note: photo ? "Add it as an update with this before/after photo. Local searches see it."
                  : "Add it as an update with the poster image. Local searches see it." },
    ...(profile.reviewUrl ? [{ title: "Review request", note: "Text it to the customer today, while they're happy.", body: reviewText(job, profile) }] : []),
  ];
  return (
    <div className="player">
      <video src={`/api/files/${job.id}/reel.mp4`} poster={`/api/files/${job.id}/poster.jpg`} controls playsInline />
      <div className="stack">
        <div>
          <h1>{job.title}</h1>
          <p className="muted" style={{ marginTop: 6 }}>{tpl?.title} · ready to post</p>
        </div>
        <div className="row">
          <a className="btn" href={`/api/files/${job.id}/reel.mp4?download`}>Download reel</a>
          {existsSync(path.join(jobDir(job.id), "feed.mp4")) && (
            <a className="btn ghost" href={`/api/files/${job.id}/feed.mp4?download`}>4:5 feed version</a>
          )}
          {photo ? <a className="btn ghost" href={`${photo}?download`}>Before/after photo</a>
                 : <a className="btn ghost" href={`/api/files/${job.id}/poster.jpg?download`}>Poster image</a>}
        </div>
        {texts.map(t => (
          <div key={t.title} className="card stack">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div style={{ flex: "1 1 0", minWidth: 0 }}><h2>{t.title}</h2><p className="muted small">{t.note}</p></div>
              <CopyButton text={t.body} />
            </div>
            {t.image && (
              <a href={`${t.image}?download`} className={t.tall ? "photo tall" : "photo"} title="Download the photo">
                <img src={t.image} alt="Before and after" width={1080} height={t.tall ? 1350 : 810} loading="lazy" />
              </a>
            )}
            <p className="copy">{t.body}</p>
          </div>
        ))}
        {!profile.reviewUrl && (
          <p className="muted small">Add your Google review link under <a href="/settings">Business</a> to get a ready-made review request for each job.</p>
        )}
        {hints.length > 0 && (
          <div className="stack">
            <h2>For next time</h2>
            {hints.map((h, i) => (
              <div key={i} className="hint"><b>{h.slot}</b>{h.message}</div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function stagePct(stage?: string) {
  const order = ["Preparing footage", "Lining up before and after", "Drawing graphics", "Steadying shots", "Composing frames", "Mixing sound"];
  const i = order.findIndex(s => stage?.startsWith(s));
  return `${Math.round(((i < 0 ? 0 : i) + 1) / (order.length + 1) * 100)}%`;
}
