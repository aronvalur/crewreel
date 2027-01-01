import Link from "next/link";
import { notFound } from "next/navigation";
import { existsSync } from "fs";
import path from "path";
import { getJob, getProfile, hasReel, saveJob, jobDir } from "@/lib/store";
import { canEdit, editsLeft } from "@/lib/edit";
import { templateById } from "@/lib/templates";
import { caption, gbpPost, reviewText } from "@/lib/caption";
import { statusText } from "@/lib/status";
import { revalidatePath } from "next/cache";
import Poll from "./poll";
import Alerts from "../../alerts";
import CopyButton from "./copy";
import { groupHints } from "@/lib/hints";

export const dynamic = "force-dynamic";

async function retry(form: FormData) {
  "use server";
  const job = await getJob(String(form.get("id")));
  if (job && job.status === "failed") {
    await saveJob({ ...job, status: "queued", queuedAt: new Date().toISOString(), error: undefined, stage: undefined, remote: undefined, tries: 0 });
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
  const hints = groupHints(job.hints, tpl?.slots || []);

  const reel = hasReel(job);
  const again = reel && job.status !== "done";          // a changed version: the last one stays up until it's ready
  const labels = (job.bad || []).map(b => tpl?.slots.find(x => x.name === b)?.label || b);
  const state = job.status === "failed" ? (
    <>
      <p className="error">{again ? "The new version didn't render." : "This reel didn't render."}</p>
      <p className="muted small">{labels.length ? `We couldn't open the ${labels.join(" and ")} shot${labels.length > 1 ? "s" : ""}. Pick ${labels.length > 1 ? "them" : "it"} again from your phone, or use another shot.`
        : job.error || "Something went wrong on our side."}{again && " Your last version is still here."}</p>
      <div className="row">
        {labels.length > 0 && <Link className="btn" href={`/jobs/${job.id}/edit`}>Swap {labels.length > 1 ? "the clips" : "the clip"}</Link>}
        <form action={retry}><input type="hidden" name="id" value={job.id} />
          <button className={labels.length ? "btn ghost" : "btn"} type="submit">Try again</button></form>
        {!labels.length && <Link className="btn ghost" href={`/jobs/${job.id}/edit`}>Change words or shots</Link>}
      </div>
    </>
  ) : job.status !== "done" ? (
    <>
      <p className={again ? "" : "muted"}>{again ? <><b>Making the new version.</b> {statusText(job)}. This one stays up until it&apos;s ready.</>
        : `${statusText(job)}. Usually two to three minutes. You can leave this page; the reel will be on your Reels page.`}</p>
      <div className="bar"><i style={{ width: job.status === "queued" ? "4%" : stagePct(job.stage) }} /></div>
      <Poll id={job.id} status={job.status} stage={job.stage || ""} />
    </>
  ) : null;

  if (!reel) return <div style={{ maxWidth: 560 }} className="stack"><h1>{job.title}</h1>{state}{job.status !== "failed" && <Alerts reel />}</div>;

  const v = `?v=${job.version || 1}`;                     // a new version is a new address, or the browser plays the old reel
  const text = caption(job, profile);
  // 4:3 before|after photo (render/still.py): Google shows post photos 4:3, so the 9:16 poster lost most of itself
  const photo = existsSync(path.join(jobDir(job.id), "photo.jpg")) ? `/api/files/${job.id}/photo.jpg${v}` : null;
  // 4:5 side-by-side before|after: the tallest photo a Facebook / Instagram feed shows, for a photo post of the same job
  const feedPhoto = existsSync(path.join(jobDir(job.id), "photo-feed.jpg")) ? `/api/files/${job.id}/photo-feed.jpg${v}` : null;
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
    <>
    {state && <div className="card stack" role="status" style={{ marginBottom: 20 }}>{state}</div>}
    <div className="player">
      <video key={v} src={`/api/files/${job.id}/reel.mp4${v}`} poster={`/api/files/${job.id}/poster.jpg${v}`} controls playsInline />
      <div className="stack">
        <div>
          <h1>{job.title}</h1>
          <p className="muted" style={{ marginTop: 6 }}>{[tpl?.title !== job.title && tpl?.title, !again && "Ready to post"].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="row">
          <a className="btn" href={`/api/files/${job.id}/reel.mp4${v}&download`}>Download reel</a>
          {existsSync(path.join(jobDir(job.id), "feed.mp4")) && (
            <a className="btn ghost" href={`/api/files/${job.id}/feed.mp4${v}&download`}>4:5 feed version</a>
          )}
          {photo ? <a className="btn ghost" href={`${photo}&download`}>Before/after photo</a>
                 : <a className="btn ghost" href={`/api/files/${job.id}/poster.jpg${v}&download`}>Poster image</a>}
        </div>
        {job.status === "done" && canEdit(job) && (
          <p className="small"><Link href={`/jobs/${job.id}/edit`}>Change the words or a shot</Link>
            <span className="muted">{editsLeft(job) <= 2 ? ` · ${editsLeft(job)} change${editsLeft(job) > 1 ? "s" : ""} left on this reel` : " · doesn't use up a reel"}</span></p>
        )}
        {texts.map(t => (
          <div key={t.title} className="card stack">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div style={{ flex: "1 1 0", minWidth: 0 }}><h2>{t.title}</h2><p className="muted small">{t.note}</p></div>
              <CopyButton text={t.body} />
            </div>
            {t.image && (
              <a href={`${t.image}&download`} className={t.tall ? "photo tall" : "photo"} title="Download the photo">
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
              <div key={i} className="hint"><b>{h.who}</b>{h.message}</div>
            ))}
          </div>
        )}
      </div>
    </div>
    </>
  );
}

function stagePct(stage?: string) {
  const order = ["Preparing footage", "Lining up before and after", "Drawing graphics", "Steadying shots", "Composing frames", "Mixing sound"];
  const i = order.findIndex(s => stage?.startsWith(s));
  return `${Math.round(((i < 0 ? 0 : i) + 1) / (order.length + 1) * 100)}%`;
}
