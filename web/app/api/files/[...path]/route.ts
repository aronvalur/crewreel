// Serves a job's outputs (reel.mp4, poster.jpg, photo.jpg, photo-feed.jpg) with HTTP range support so the
// video scrubs in Safari/iOS. Only these whitelisted names are ever served.
import path from "path";
import { jobDir } from "@/lib/store";
import { serveFile } from "@/lib/serve";

export const runtime = "nodejs";

const SERVABLE: Record<string, string> = { "reel.mp4": "video/mp4", "feed.mp4": "video/mp4", "poster.jpg": "image/jpeg", "photo.jpg": "image/jpeg", "photo-feed.jpg": "image/jpeg" };

export async function GET(req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const [id, name, ...rest] = (await params).path;
  if (!id || !name || rest.length || !SERVABLE[name]) return new Response("Not found", { status: 404 });
  let file: string;
  try { file = path.join(jobDir(id), name); } catch { return new Response("Not found", { status: 404 }); }
  const download = new URL(req.url).searchParams.has("download") ? `crewreel-${id}-${name}` : undefined;
  return serveFile(req, file, SERVABLE[name], download);
}
