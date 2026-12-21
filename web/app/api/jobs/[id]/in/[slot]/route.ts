// The clip a job was made from, for its thumbnail on the change-a-reel page. Behind the sign-in (middleware): raw
// footage of a customer's house is never public, unlike the finished reel.
import path from "path";
import { getJob, jobDir } from "@/lib/store";
import { serveFile } from "@/lib/serve";

export const runtime = "nodejs";

const TYPE: Record<string, string> = { ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
  ".mkv": "video/x-matroska", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".heic": "image/heic" };

export async function GET(req: Request, { params }: { params: Promise<{ id: string; slot: string }> }) {
  const { id, slot } = await params;
  let job = null;
  try { job = await getJob(id); } catch { /* bad id */ }
  const file = job && Object.hasOwn(job.files, slot) ? path.basename(job.files[slot]) : "";
  const type = TYPE[path.extname(file)];
  if (!type) return new Response("Not found", { status: 404 });
  return serveFile(req, path.join(jobDir(id), "in", file), type);
}
