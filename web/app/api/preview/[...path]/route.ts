// The reel's own templates (templates/), so the job form can show the words exactly as the reel will set them: same HTML,
// fonts, line breaks and text zones, over the crew's own photo. Only text comes in, through the address' #hash (never
// sent here); a template draws its graphics, the footage under them is the page's (app/(app)/jobs/preview.tsx).
import { promises as fs } from "fs";
import path from "path";
import { TEMPLATES } from "@/lib/templates";

export const runtime = "nodejs";

const DIR = path.resolve(process.env.CREWREEL_TEMPLATES || path.join(process.cwd(), "..", "templates"));
const TYPE: Record<string, string> = { ".js": "text/javascript", ".css": "text/css", ".otf": "font/otf" };

// before the template's own scripts: its params. After them: hold on one moment (hook | method | result).
const HEAD = `<style>#peekRing,#peekChip,.tag,.chip,#tagA,#tagB{display:none!important}</style><script>
window.PARAMS = (() => { try {
  const x = JSON.parse(decodeURIComponent(location.hash.slice(1))), out = { aligned: false, closeScale: .35 };
  for (const k of ["hook", "method", "result", "surface", "business", "initials", "accent"]) if (typeof x[k] === "string" && x[k]) out[k] = x[k];
  window.__at = x.at; return out;
} catch { return { aligned: false }; } })();
addEventListener("hashchange", () => location.reload());
</script>`;
const TAIL = `<script>
document.fonts.ready.then(() => { window.relayout && relayout(); const c = META.cuts;
  seek(__at === "method" ? c[0] + 1.8 : __at === "result" ? c[c.length - 1] - .6 : .98); document.body.dataset.ready = "1"; });
</script>`;

export async function GET(_: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const p = (await params).path;
  const headers = { "Cache-Control": "private, max-age=300", "Content-Security-Policy": "frame-ancestors 'self'", "X-Content-Type-Options": "nosniff" };
  try {
    if (p.length === 2 && p[1] === "index.html" && TEMPLATES.some(t => t.id === p[0])) {
      const html = await fs.readFile(path.join(DIR, p[0], "index.html"), "utf8");
      return new Response(html.replace('<meta charset="utf-8">', m => m + HEAD).replace("</body>", m => TAIL + m), { headers: { ...headers, "Content-Type": "text/html; charset=utf-8" } });
    }
    const type = TYPE[path.extname(p[p.length - 1])];
    if (p[0] === "_lib" && type && p.slice(1).every(x => /^[\w-]+(\.\w+)?$/.test(x)))
      return new Response(new Uint8Array(await fs.readFile(path.join(DIR, ...p))), { headers: { ...headers, "Content-Type": type } });
  } catch { /* no such file */ }
  return new Response("Not found", { status: 404 });
}
