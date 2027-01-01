// Live "line up with the before shot" check for the guided camera.
// Most real before/after pairs aren't shot from the same spot (run 20: 4 of 6 openly licensed contractor pairs failed
// the renderer's alignment gate), and then the reel can't do its split reveal. The ghost overlay alone leaves the
// crew guessing; this compares the live view with the before frame a few times a second and says which way to aim.
//
// Same idea as the renderer's ingest._offset: edge ORIENTATION agreement (a clean-up flips edge contrast, so the
// sign is dropped) with saturating weights (one bright ladder or boom can't outvote the wall), searched over small
// shifts on a tiny grey frame. Pure function: no DOM, so it runs in tests under plain node.

export const LW = 54, LH = 96;                 // analysis size (9:16), ~5k pixels: well under a millisecond per shift

// dx/dy: live content offset, fractions of the frame; zoom: how much the live view had to be magnified to match
// (> 1: the scene looks smaller live than in the before = standing further back)
export type Lineup = { score: number; dx: number; dy: number; zoom: number };
// code: what the crew was told when they pressed record, kept with the take (the renderer's hint says it back, run 73)
export type Hint = { text: string; ok: boolean; code: GuideCode };
export const GUIDE_CODES = ["ok", "find", "closer", "back", "left", "right", "higher", "lower"] as const;
export type GuideCode = typeof GUIDE_CODES[number];

type Orient = { c: Float32Array; s: Float32Array; w: Float32Array };

function orient(g: Float32Array, w = LW, h = LH): Orient {
  const n = w * h, c = new Float32Array(n), s = new Float32Array(n), wt = new Float32Array(n), mag = new Float32Array(n);
  const gx = new Float32Array(n), gy = new Float32Array(n);
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x;
    gx[i] = g[i + 1] - g[i - 1]; gy[i] = g[i + w] - g[i - w];
    mag[i] = Math.hypot(gx[i], gy[i]);
  }
  const sorted = Array.from(mag).sort((a, b) => a - b);
  const p70 = sorted[Math.floor(n * .7)] + 1e-6;
  for (let i = 0; i < n; i++) {
    if (!mag[i]) continue;
    const k = Math.min(1, mag[i] / p70), cs = gx[i] / mag[i], sn = gy[i] / mag[i];
    c[i] = (cs * cs - sn * sn) * k; s[i] = 2 * cs * sn * k; wt[i] = k;    // cos 2θ, sin 2θ
  }
  return { c, s, w: wt };
}

/** live magnified by z about the centre (bilinear; z < 1 shrinks, edges repeat). */
function zoomed(g: Float32Array, z: number): Float32Array {
  if (z === 1) return g;
  const out = new Float32Array(LW * LH), cx = (LW - 1) / 2, cy = (LH - 1) / 2;
  for (let y = 0; y < LH; y++) for (let x = 0; x < LW; x++) {
    const sx = Math.min(LW - 1.001, Math.max(0, cx + (x - cx) / z)), sy = Math.min(LH - 1.001, Math.max(0, cy + (y - cy) / z));
    const x0 = Math.floor(sx), y0 = Math.floor(sy), fx = sx - x0, fy = sy - y0, i = y0 * LW + x0;
    out[y * LW + x] = (g[i] * (1 - fx) + g[i + 1] * fx) * (1 - fy) + (g[i + LW] * (1 - fx) + g[i + LW + 1] * fx) * fy;
  }
  return out;
}

export const ZOOMS = [.86, .93, 1, 1.07, 1.15];

/** Compare a live frame with the before frame (both grey, LW x LH, row-major, 0..255): best shift at each of a few
 *  zooms (a step closer or back is the commonest miss after aiming; the renderer can't fix ~15 % of scale). */
export function lineup(live: Float32Array, before: Float32Array, maxX = .2, maxY = .14): Lineup {
  const B = orient(before);
  const all = ZOOMS.map(z => ({ ...shift(orient(zoomed(live, z)), B, maxX, maxY), zoom: z }));
  const top = all.reduce((a, b) => (b.score > a.score ? b : a));
  const same = all[ZOOMS.indexOf(1)];
  return same.score >= top.score - .02 ? same : top;              // near-ties go to "no step needed"
}

function score(A: Orient, B: Orient, dx: number, dy: number): number {
  // live(x) ~ before(x - d): the scene sits d further right/down in the live view
  let num = 0, wa = 0, wb = 0;
  for (let y = Math.max(1, dy + 1); y < Math.min(LH - 1, LH - 1 + dy); y++) {
    const ra = y * LW, rb = (y - dy) * LW;
    for (let x = Math.max(1, dx + 1); x < Math.min(LW - 1, LW - 1 + dx); x++) {
      const i = ra + x, j = rb + x - dx;
      num += A.c[i] * B.c[j] + A.s[i] * B.s[j];
      wa += A.w[i] * A.w[i]; wb += B.w[j] * B.w[j];
    }
  }
  return num / (Math.sqrt(wa * wb) + 1e-6);
}

// every 2nd shift, then the 3x3 around the best: ~4x fewer sums (this runs on the phone's main thread)
function shift(A: Orient, B: Orient, maxX: number, maxY: number): Lineup {
  const rx = Math.round(LW * maxX), ry = Math.round(LH * maxY);
  let bx = 0, by = 0, bs = -2;
  const take = (dx: number, dy: number) => {
    const sc = score(A, B, dx, dy);
    if (sc > bs + 1e-9 || (Math.abs(sc - bs) < 1e-9 && Math.hypot(dx, dy) < Math.hypot(bx, by))) { bs = sc; bx = dx; by = dy; }
  };
  for (let dy = -ry; dy <= ry; dy += 2) for (let dx = -rx; dx <= rx; dx += 2) take(dx, dy);
  const cx = bx, cy = by;
  for (let dy = cy - 1; dy <= cy + 1; dy++) for (let dx = cx - 1; dx <= cx + 1; dx++)
    if ((dx !== cx || dy !== cy) && Math.abs(dx) <= rx && Math.abs(dy) <= ry) take(dx, dy);
  return { score: bs, dx: bx / LW, dy: by / LH, zoom: 1 };
}

/** What to tell the crew. Content too far right means the phone points too far left: aim right. */
export function hint(l: Lineup | null): Hint {
  if (!l || l.score < .18) return { text: "Find the spot you filmed the before from", ok: false, code: "find" };
  if (l.zoom > 1.05) return { text: "Step a little closer", ok: false, code: "closer" };
  if (l.zoom < .95) return { text: "Step back a little", ok: false, code: "back" };
  const ax = Math.abs(l.dx), ay = Math.abs(l.dy);
  if (ax < .035 && ay < .035) return { text: "Lined up — hold it there", ok: true, code: "ok" };
  if (ax >= ay) return l.dx > 0 ? { text: "Aim a little right", ok: false, code: "right" } : { text: "Aim a little left", ok: false, code: "left" };
  return l.dy > 0 ? { text: "Aim a little lower", ok: false, code: "lower" } : { text: "Aim a little higher", ok: false, code: "higher" };
}

/** Grey LW x LH pixels of an image/video drawn cover-fit (like the camera view's object-fit: cover). */
export function grey(ctx: CanvasRenderingContext2D, src: CanvasImageSource, sw: number, sh: number): Float32Array {
  const k = Math.max(LW / sw, LH / sh), w = sw * k, h = sh * k;
  ctx.drawImage(src, (LW - w) / 2, (LH - h) / 2, w, h);
  const d = ctx.getImageData(0, 0, LW, LH).data, g = new Float32Array(LW * LH);
  for (let i = 0; i < g.length; i++) g[i] = .2126 * d[4 * i] + .7152 * d[4 * i + 1] + .0722 * d[4 * i + 2];
  return g;
}

/** Hysteresis for the hint a crew reads while moving the phone: a new hint shows once it has come up twice in a
 *  row, so it doesn't flicker between "Aim a little left" and "Lined up" at the boundary. */
export function settle(shown: Hint | null, pending: Hint | null, next: Hint): { shown: Hint; pending: Hint | null } {
  if (!shown || next.text === shown.text) return { shown: shown || next, pending: null };
  if (pending && pending.text === next.text) return { shown: next, pending: null };
  return { shown, pending: next };
}

/** The guide's state at record time travels in the take's file name ("after-1700000000000.guide-back.mp4"): the clip
 *  is kept on the phone between visits (lib/keep.ts stores the File), so the name is the one place it survives. */
export const guideName = (slot: string, ext: string, code?: GuideCode | null) =>
  `${slot}-${Date.now()}${code ? `.guide-${code}` : ""}.${ext}`;
export function guideOf(name?: string): GuideCode | null {
  const m = /\.guide-([a-z]+)\./.exec(name || "");
  return m && (GUIDE_CODES as readonly string[]).includes(m[1]) ? (m[1] as GuideCode) : null;
}

/** job.filmed from a request body: known codes only, for the slots given (server side, jobs API). */
export function cleanFilmed(raw: unknown, slots: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries((raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>))
    if (slots.includes(k) && (GUIDE_CODES as readonly string[]).includes(String(v))) out[k] = String(v);
  return out;
}
