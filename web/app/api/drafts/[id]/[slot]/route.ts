// Streams one clip straight to disk. Never buffers the file in memory, so 4K phone
// clips don't exhaust a small server. The extension comes from ?name=, validated.
// Resumable: the phone sends the clip in chunks (?offset=&total=); a dropped connection on site
// keeps what arrived (.part), GET says how much, and the next chunk continues from there.
// Without offset/total a PUT is the whole file (older clients, tests).
import { NextResponse } from "next/server";
import { createWriteStream, promises as fs, type WriteStream } from "fs";
import path from "path";
import { getJob, jobDir } from "@/lib/store";
import { TEMPLATES } from "@/lib/templates";
import { MAX_BYTES, PHOTO_EXT, VIDEO_EXT } from "@/lib/upload";
import { COOKIE, authOn, validSession } from "@/lib/session";

export const runtime = "nodejs";

const SLOTS = new Set(TEMPLATES.flatMap(t => t.slots.map(s => s.name)));

async function signedIn(req: Request) {
  // middleware skips this route (it would buffer the whole clip in memory), so check the sign-in here
  return !authOn() || (await validSession(req.headers.get("cookie")?.match(new RegExp(`(?:^|; )${COOKIE}=([^;]+)`))?.[1]));
}

type Ctx = { params: Promise<{ id: string; slot: string }> };

// Validates the request; returns the target path or an error response.
async function target(req: Request, ctx: Ctx) {
  if (!(await signedIn(req))) return NextResponse.json({ error: "Sign in again." }, { status: 401 });
  const { id, slot } = await ctx.params;
  let job = null;
  try { job = await getJob(id); } catch { /* bad id */ }
  if (!job || job.status !== "draft") return NextResponse.json({ error: "Upload expired. Start again." }, { status: 404 });
  if (!SLOTS.has(slot)) return NextResponse.json({ error: "Unknown shot." }, { status: 400 });
  const ext = path.extname(new URL(req.url).searchParams.get("name") || "").toLowerCase();
  if (![...VIDEO_EXT, ...PHOTO_EXT].includes(ext)) {
    return NextResponse.json({ error: `That file type (${ext || "unknown"}) isn't a photo or video.` }, { status: 400 });
  }
  const dir = path.join(jobDir(id), "in");
  return { dir, slot, file: path.join(dir, slot + ext), ext };
}

const size = async (p: string) => { try { return (await fs.stat(p)).size; } catch { return -1; } };

// How much of this clip the server already has: {received, done}.
export async function GET(req: Request, ctx: Ctx) {
  const t = await target(req, ctx);
  if (t instanceof NextResponse) return t;
  const full = await size(t.file);
  if (full >= 0) return NextResponse.json({ received: full, done: true });
  return NextResponse.json({ received: Math.max(0, await size(t.file + ".part")), done: false });
}

const TOO_BIG = "File is over 500 MB. Trim it to the best 10 seconds.";

export async function PUT(req: Request, ctx: Ctx) {
  const t = await target(req, ctx);
  if (t instanceof NextResponse) return t;
  const q = new URL(req.url).searchParams;
  const chunked = q.has("total");
  const offset = Number(q.get("offset") || 0), total = Number(q.get("total") || 0);
  if (chunked && (!Number.isSafeInteger(offset) || !Number.isSafeInteger(total) || offset < 0 || total <= 0 || offset >= total)) {
    return NextResponse.json({ error: "Bad upload range." }, { status: 400 });
  }
  if ((chunked ? total : Number(req.headers.get("content-length") || 0)) > MAX_BYTES) {
    return NextResponse.json({ error: TOO_BIG }, { status: 413 });
  }
  if (!req.body) return NextResponse.json({ error: "Empty upload." }, { status: 400 });

  const tmp = t.file + ".part";
  await fs.mkdir(t.dir, { recursive: true });
  if (offset === 0) {
    // a fresh clip for this shot replaces whatever was there (re-picked clip, other extension)
    for (const old of await fs.readdir(t.dir)) if (old.split(".")[0] === t.slot) await fs.rm(path.join(t.dir, old), { force: true });
  } else {
    const have = await size(tmp);
    if (have !== offset) return NextResponse.json({ error: "Upload out of step.", received: Math.max(0, have) }, { status: 409 });
  }
  const out: WriteStream = createWriteStream(tmp, { flags: offset ? "a" : "w" });
  let bytes = offset;
  const limit = chunked ? total : MAX_BYTES;
  try {
    const reader = req.body.getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > limit) throw new Error("too big");
      if (!out.write(value)) await new Promise<void>(r => out.once("drain", () => r()));
    }
    await new Promise<void>((res, rej) => out.end((e?: Error | null) => (e ? rej(e) : res())));
  } catch (e) {
    await new Promise<void>(r => out.end(() => r()));
    const big = (e as Error).message === "too big";
    // chunked: keep what arrived, the phone resumes from there. Whole-file: nothing to resume.
    if (big || !chunked) await fs.rm(tmp, { force: true });
    return NextResponse.json({ error: big ? TOO_BIG : "Upload interrupted. Try again.", received: big || !chunked ? 0 : await size(tmp) },
      { status: big ? 413 : 400 });
  }
  if (bytes === 0) { await fs.rm(tmp, { force: true }); return NextResponse.json({ error: "Empty upload." }, { status: 400 }); }
  if (chunked && bytes < total) return NextResponse.json({ slot: t.slot, received: bytes, done: false });
  await fs.rename(tmp, t.file);
  return NextResponse.json({ slot: t.slot, file: t.slot + t.ext, bytes, received: bytes, done: true });
}
