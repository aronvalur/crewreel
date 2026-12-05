// Live "line up with the before shot" check for the guided camera.
// Most real before/after pairs aren't shot from the same spot (run 20: 4 of 6 openly licensed contractor pairs failed
// the renderer's alignment gate), and then the reel can't do its split reveal. The ghost overlay alone leaves the
// crew guessing; this compares the live view with the before frame a few times a second and says which way to aim.
//
// Same idea as the renderer's ingest._offset: edge ORIENTATION agreement (a clean-up flips edge contrast, so the
// sign is dropped) with saturating weights (one bright ladder or boom can't outvote the wall), searched over small
// shifts on a tiny grey frame. Pure function: no DOM, so it runs in tests under plain node.

export const LW = 54, LH = 96;                 // analysis size (9:16), ~5k pixels: well under a millisecond per shift

export type Lineup = { score: number; dx: number; dy: number };   // dx/dy: live content offset, fractions of the frame
export type Hint = { text: string; ok: boolean };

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

/** Compare a live frame with the before frame (both grey, LW x LH, row-major, 0..255). */
export function lineup(live: Float32Array, before: Float32Array, maxX = .2, maxY = .14): Lineup {
  const A = orient(live), B = orient(before);
  let best: Lineup = { score: -1, dx: 0, dy: 0 };
  const rx = Math.round(LW * maxX), ry = Math.round(LH * maxY);
  for (let dy = -ry; dy <= ry; dy++) for (let dx = -rx; dx <= rx; dx++) {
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
    const sc = num / (Math.sqrt(wa * wb) + 1e-6);
    if (sc > best.score + 1e-9 || (Math.abs(sc - best.score) < 1e-9 && Math.hypot(dx, dy) < Math.hypot(best.dx * LW, best.dy * LH)))
      best = { score: sc, dx: dx / LW, dy: dy / LH };
  }
  return best;
}

/** What to tell the crew. Content too far right means the phone points too far left: aim right. */
export function hint(l: Lineup | null): Hint {
  if (!l || l.score < .18) return { text: "Find the spot you filmed the before from", ok: false };
  const ax = Math.abs(l.dx), ay = Math.abs(l.dy);
  if (ax < .035 && ay < .035) return { text: "Lined up — hold it there", ok: true };
  if (ax >= ay) return { text: l.dx > 0 ? "Aim a little right" : "Aim a little left", ok: false };
  return { text: l.dy > 0 ? "Aim a little lower" : "Aim a little higher", ok: false };
}

/** Grey LW x LH pixels of an image/video drawn cover-fit (like the camera view's object-fit: cover). */
export function grey(ctx: CanvasRenderingContext2D, src: CanvasImageSource, sw: number, sh: number): Float32Array {
  const k = Math.max(LW / sw, LH / sh), w = sw * k, h = sh * k;
  ctx.drawImage(src, (LW - w) / 2, (LH - h) / 2, w, h);
  const d = ctx.getImageData(0, 0, LW, LH).data, g = new Float32Array(LW * LH);
  for (let i = 0; i < g.length; i++) g[i] = .2126 * d[4 * i] + .7152 * d[4 * i + 1] + .0722 * d[4 * i + 2];
  return g;
}
