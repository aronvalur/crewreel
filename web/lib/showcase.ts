// Reels shown on the public landing page (/start). Read from web/public/showcase/showcase.json.
// Rule (DECISIONS): only real customer reels, filmed on real jobs, with the contractor's OK to feature them.
// Never placeholder/test footage. Empty list -> the page explains the reel without showing one.
import { promises as fs } from "fs";
import path from "path";

export type Showcase = { video: string; poster: string; trade: string; business: string; area?: string; permission: boolean };

export async function listShowcase(): Promise<Showcase[]> {
  try {
    const raw = JSON.parse(await fs.readFile(path.join(process.cwd(), "public", "showcase", "showcase.json"), "utf8"));
    return (Array.isArray(raw) ? raw : []).filter((x: Showcase) =>
      x && x.permission === true && /^\/showcase\/[\w.-]+\.mp4$/.test(x.video) && /^\/showcase\/[\w.-]+\.(jpg|png)$/.test(x.poster));
  } catch {
    return [];
  }
}
