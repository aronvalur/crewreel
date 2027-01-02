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
export type Lineup = { score: number; dx: number; dy: number; zoom: number; roll?: number };
// code: what the crew was told when they pressed record, kept with the take (the renderer's hint says it back, run 73)
export type Hint = { text: string; ok: boolean; code: GuideCode; dark?: boolean };
export const GUIDE_CODES = ["ok", "find", "closer", "back", "left", "right", "higher", "lower", "tiltleft", "tiltright"] as const;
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
  const sorted = mag.slice().sort();                       // typed sort: numeric, ~10x faster than Array.sort
  const p70 = sorted[Math.floor(n * .7)] + 1e-6;
  for (let i = 0; i < n; i++) {
    if (!mag[i]) continue;
    const k = Math.min(1, mag[i] / p70), cs = gx[i] / mag[i], sn = gy[i] / mag[i];
    c[i] = (cs * cs - sn * sn) * k; s[i] = 2 * cs * sn * k; wt[i] = k;    // cos 2θ, sin 2θ
  }
  return { c, s, w: wt };
}

/** live magnified by z and turned by deg (clockwise on screen) about the centre (bilinear; edges repeat). */
function zoomed(g: Float32Array, z: number, deg = 0): Float32Array {
  if (z === 1 && !deg) return g;
  const out = new Float32Array(LW * LH), cx = (LW - 1) / 2, cy = (LH - 1) / 2;
  const a = deg * Math.PI / 180, co = Math.cos(a) / z, si = Math.sin(a) / z;
  for (let y = 0; y < LH; y++) for (let x = 0; x < LW; x++) {
    const u = x - cx, v = y - cy;                                    // output px -> source px: the inverse turn
    const sx = Math.min(LW - 1.001, Math.max(0, cx + co * u + si * v)), sy = Math.min(LH - 1.001, Math.max(0, cy - si * u + co * v));
    const x0 = Math.floor(sx), y0 = Math.floor(sy), fx = sx - x0, fy = sy - y0, i = y0 * LW + x0;
    out[y * LW + x] = (g[i] * (1 - fx) + g[i + 1] * fx) * (1 - fy) + (g[i + LW] * (1 - fx) + g[i + LW + 1] * fx) * fy;
  }
  return out;
}

/** Edge directions, 1 degree a bin over 180 (doubled angles: a dark-to-light edge and a light-to-dark one agree),
 *  weighted, lightly smoothed. */
const BINS = 180;
function histo(O: Orient): Float32Array {
  const h = new Float32Array(BINS), out = new Float32Array(BINS);
  for (let i = 0; i < O.w.length; i++) {
    if (!O.w[i]) continue;
    const t = (Math.atan2(O.s[i], O.c[i]) + Math.PI) / (2 * Math.PI) * BINS;   // doubled angle -> 0..BINS
    if (O.w[i] > .999) h[Math.floor(t) % BINS] += 1;                // the strongest 30 % of edges only
  }
  for (let i = 0; i < BINS; i++) out[i] = (h[(i + BINS - 1) % BINS] + 2 * h[i] + h[(i + 1) % BINS]) / 4;
  return out;
}

export const MAX_ROLL = 8, ROLL_MIN = 1.5, TILT = 3;
/** How far the live view is turned against the before (degrees, clockwise on screen): the edge-direction histograms
 *  slid over each other. 0 unless one turn clearly wins (a wall of boards or a roofline says it to the degree; a
 *  lawn or gravel has no direction to go by). Run 75: a phone rolled 3-4 degrees against the before sent the
 *  aim tip left / right on siding, although the renderer straightens up to 8. */
export function rollOf(live: Orient, before: Orient): number {
  const a = histo(live), b = histo(before);
  let na = 0, nb = 0;
  for (let i = 0; i < BINS; i++) { na += a[i] * a[i]; nb += b[i] * b[i]; }
  const corr = (d: number) => {                                      // live bin i ~ before bin i - d
    let t = 0;
    for (let i = 0; i < BINS; i++) t += a[i] * b[(i - d + 2 * BINS) % BINS];
    return t / (Math.sqrt(na * nb) + 1e-9);
  };
  const c0 = corr(0);
  let best = 0, bc = c0;
  for (let d = -MAX_ROLL; d <= MAX_ROLL; d++) { const c = corr(d); if (c > bc) { bc = c; best = d; } }
  if (!best || bc - c0 < .005) return 0;
  const l = corr(best - 1), r = corr(best + 1), den = l - 2 * bc + r;   // parabola through the peak: sub-degree
  return best + (den < 0 ? Math.max(-.5, Math.min(.5, (l - r) / (2 * den))) : 0);
}

export const ZOOMS = [.86, .93, 1, 1.07, 1.15];

/** Compare a live frame with the before frame (both grey, LW x LH, row-major, 0..255): best shift at each of a few
 *  zooms (a step closer or back is the commonest miss after aiming; the renderer can't fix ~15 % of scale). */
export function lineup(live: Float32Array, before: Float32Array, maxX = .2, maxY = .14): Lineup {
  let B = cache.get(before);
  if (!B) cache.set(before, B = both(before));                    // the before is the same frame every tick
  const search = (r: number) => {
    const at = (z: number) => ({ ...shift(both(zoomed(live, z, -r)), B, maxX, maxY), zoom: z, roll: r });
    // the near zooms first; a far one only past a near one that beat "no step" (a step and a half either way is rare):
    // 3 searches a read instead of 5 on most frames
    const same = at(1), all = [same, at(ZOOMS[1]), at(ZOOMS[3])];
    const near = all.reduce((a, b) => (b.score > a.score ? b : a));
    if (near.zoom !== 1) all.push(at(near.zoom < 1 ? ZOOMS[0] : ZOOMS[4]));
    return { same, top: all.reduce((a, b) => (b.score > a.score ? b : a)) };
  };
  let { same, top } = search(0);
  // the turn the edge directions suggest is only a candidate, tried at the zoom the flat search liked (a phone both
  // rolled and a step off, run 75): it's kept when the view lines up clearly better with it
  const r0 = rollOf(orient(soft(live)), B.broad);
  if (Math.abs(r0) >= ROLL_MIN) {
    // the histogram peak overshoots on staircased low-res edges (a 3 degree turn read as 3.3 on real boards, 5 on
    // crisp synthetic ones): try three turns up to it and keep the one the picture agrees with
    let bs = top.score + .03, br = 0;
    for (const k of [.5, .75, 1]) {
      const sc = shift(both(zoomed(live, top.zoom, -r0 * k)), B, maxX, maxY).score;
      if (sc > bs) { bs = sc; br = r0 * k; }
    }
    if (br) ({ same, top } = search(br));
  }
  return same.score >= top.score - .02 ? same : top;              // near-ties go to "no step needed""
}

/** 3x3 box blur (edges repeat). */
function soft(g: Float32Array): Float32Array {
  const out = new Float32Array(LW * LH);
  for (let y = 0; y < LH; y++) for (let x = 0; x < LW; x++) {
    let t = 0;
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++)
      t += g[Math.min(LH - 1, Math.max(0, y + j)) * LW + Math.min(LW - 1, Math.max(0, x + i))];
    out[y * LW + x] = t / 9;
  }
  return out;
}

type Pair = { fine: Orient; broad: Orient };
const cache = new WeakMap<Float32Array, Pair>();
const both = (g: Float32Array): Pair => ({ fine: orient(g), broad: orient(soft(g)) });

/** Fine edges place the view to the pixel; the same edges a little blurred (run 75) keep a wall of lap siding, whose
 *  fine edges match again one board further on, from pulling the answer a board away. */
function score(A: Pair, B: Pair, dx: number, dy: number, coarse = false): number {
  return coarse ? one(A.broad, B.broad, dx, dy) : (one(A.fine, B.fine, dx, dy) + one(A.broad, B.broad, dx, dy)) / 2;
}

function one(A: Orient, B: Orient, dx: number, dy: number): number {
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

/** Coarse offsets: every 3rd one, ANCHORED AT 0, out to r (run 75: the old grid of every 2nd from -r ran -11, -9 ..
 *  -1, 1 .. and never held "no shift"; on siding, whose lap lines peak one pixel wide, a crew standing exactly where
 *  the before was taken was told "Aim a little left"). The 3x3 refinement then covers every offset in between. */
export function coarse(r: number, step = 3): number[] {
  const out = [0];
  for (let d = step; d < r + step; d += step) out.push(Math.min(d, r), -Math.min(d, r));
  return out.sort((a, b) => a - b);
}

const REFINE = 4;   // coarse peaks refined: on repetitive walls a one-period miss can top the coarse pass

// every 2nd shift on the blurred edges only, then the full score on the 3x3 around each of the best few: ~5x fewer
// sums than a full search at both scales (this runs on the phone's main thread, ~3x a second)
function shift(A: Pair, B: Pair, maxX: number, maxY: number): Lineup {
  const rx = Math.round(LW * maxX), ry = Math.round(LH * maxY);
  let bx = 0, by = 0, bs = -2;
  const seen = new Set<number>(), peaks: [number, number, number][] = [];
  for (const dy of coarse(ry)) for (const dx of coarse(rx)) peaks.push([score(A, B, dx, dy, true), dx, dy]);
  peaks.sort((a, b) => b[0] - a[0] || Math.hypot(a[1], a[2]) - Math.hypot(b[1], b[2]));
  for (const [, cx, cy] of peaks.slice(0, REFINE))
    for (let dy = cy - 1; dy <= cy + 1; dy++) for (let dx = cx - 1; dx <= cx + 1; dx++) {
      const key = (dy + 128) * 256 + dx + 128;
      if (Math.abs(dx) > rx || Math.abs(dy) > ry || seen.has(key)) continue;
      seen.add(key);
      const sc = score(A, B, dx, dy);
      if (sc > bs + 1e-9 || (Math.abs(sc - bs) < 1e-9 && Math.hypot(dx, dy) < Math.hypot(bx, by))) { bs = sc; bx = dx; by = dy; }
    }
  return { score: bs, dx: bx / LW, dy: by / LH, zoom: 1 };
}

/** What to tell the crew. Content too far right means the phone points too far left: aim right. */
export function hint(l: Lineup | null): Hint {
  if (!l || l.score < .18) return { text: "Find the spot you filmed the before from", ok: false, code: "find" };
  // turned against the before (run 75): the renderer straightens up to 8 degrees, but pays with a zoom to hide the
  // corners, and the crew's level line can't help when the before itself was taken a little crooked. The scene
  // turned anticlockwise on screen (roll < 0) = the phone's top leans right: bring it back left.
  // (only on a clear match: two unrelated walls of boards can agree on a slant, best .27 on the bank, tilted views .42+)
  if (l.score >= .3 && Math.abs(l.roll || 0) >= TILT) return (l.roll || 0) < 0
    ? { text: "Tilt the phone's top a little left", ok: false, code: "tiltleft" }
    : { text: "Tilt the phone's top a little right", ok: false, code: "tiltright" };
  if (l.zoom > 1.05) return { text: "Step a little closer", ok: false, code: "closer" };
  if (l.zoom < .95) return { text: "Step back a little", ok: false, code: "back" };
  const ax = Math.abs(l.dx), ay = Math.abs(l.dy);
  if (ax < .035 && ay < .035) return { text: "Lined up — hold it there", ok: true, code: "ok" };
  if (ax >= ay) return l.dx > 0 ? { text: "Aim a little right", ok: false, code: "right" } : { text: "Aim a little left", ok: false, code: "left" };
  return l.dy > 0 ? { text: "Aim a little lower", ok: false, code: "lower" } : { text: "Aim a little higher", ok: false, code: "higher" };
}

// The after filmed darker than the before (dusk, a cloud, the wall now in shade): the renderer's dark-after hint
// (render/match.py dim_after, run 66) says so only once the reel is made, when the light is gone. Same rule, live:
// the median, 75th and 98th percentile all at most DIM_RATIO of the before's, highlights under DIM_TOP and DIM_GAP
// under the before's. A lined-up reveal gets one shared lift for both pictures (match.lift_pair), so no grade fixes it.
export const DIM_RATIO = [.90, .83, .80], DIM_TOP = 200, DIM_GAP = 25;

export function levels(g: Float32Array): [number, number, number] {
  const s = g.slice().sort(), at = (q: number) => s[Math.min(s.length - 1, Math.floor(q * s.length))];
  return [at(.5), at(.75), at(.98)];
}

export function dim(live: Float32Array, before: Float32Array): boolean {
  const lb = levels(before), la = levels(live);
  return lb[2] >= 60 && la[2] < DIM_TOP && lb[2] - la[2] >= DIM_GAP && la.every((v, i) => v <= DIM_RATIO[i] * lb[i]);
}

/** The tip for a live frame: where to aim first; once lined up, whether the light matches the before's. The code stays
 *  "ok" (it is lined up: that's what job.filmed records); ok: false keeps the tip from turning green. */
export function tip(l: Lineup | null, live: Float32Array, before: Float32Array): Hint {
  const h = hint(l);
  return h.ok && dim(live, before)
    ? { text: "Lined up — but darker than the before", ok: false, code: "ok", dark: true }
    : h;
}

export const OVER = 4;   // drawn at 4x the analysis size, then averaged in 4 x 4 blocks

/** Grey LW x LH pixels of an image/video drawn cover-fit (like the camera view's object-fit: cover). The canvas is
 *  resized to OVER x the analysis size: a one-step drawImage of a VIDEO frame 20x smaller samples it (run 75: on a
 *  siding wall a lined-up view scored .49 that way, .93 averaged), and how well a browser filters varies; the block
 *  average here is the same on every phone. */
export function grey(ctx: CanvasRenderingContext2D, src: CanvasImageSource, sw: number, sh: number): Float32Array {
  const W = LW * OVER, H = LH * OVER;
  if (ctx.canvas.width !== W || ctx.canvas.height !== H) { ctx.canvas.width = W; ctx.canvas.height = H; }
  const k = Math.max(W / sw, H / sh), w = sw * k, h = sh * k;
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
  ctx.drawImage(src, (W - w) / 2, (H - h) / 2, w, h);
  return boxed(ctx.getImageData(0, 0, W, H).data);
}

/** RGBA at OVER x (LW x LH) -> grey LW x LH, each pixel the mean of its OVER x OVER block. */
export function boxed(d: ArrayLike<number>): Float32Array {
  const W = LW * OVER, g = new Float32Array(LW * LH), n = OVER * OVER;
  for (let y = 0; y < LH * OVER; y++) for (let x = 0; x < W; x++) {
    const i = 4 * (y * W + x);
    g[((y / OVER) | 0) * LW + ((x / OVER) | 0)] += (.2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]) / n;
  }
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
