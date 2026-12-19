// Shared end card: a framed before|after proof shot, the business, and one clear call to action.
// EndCard.mount(P) once; every frame: EndCard.seek(t, start) for graphics and
// layers.push(...EndCard.layers(t, start)) for footage (background + the proof card's two halves).
// The CTA is readable from ~0.8 s in: viewers who reach the end card decide in the first second.
window.EndCard = (() => {
  // Card geometry (px, 1080x1920). Keeps clear of the top 300 px and bottom 520 px UI zones.
  const BOX = [96, 316, 888, 560], R = 44;
  let P, els, card, divider, chipB, chipA, DY = 0;
  const mount = P_ => {
    P = P_;
    const d = document.createElement('div');
    d.className = 'layer end'; d.id = 'end';
    const logo = P.logoUrl ? `<img src="${M.esc(P.logoUrl)}">` : M.esc(P.initials || (P.business || '?')[0]);
    // aligned: one shot split by a divider; unaligned: side by side, each visit in its own framing (the format
    // contractors post themselves) — the after-only card dropped the comparison right where viewers decide
    const split = P.aligned !== false || !!P.proofBefore;
    d.innerHTML = `
      <div class="proof" style="left:${BOX[0]}px;top:${BOX[1]}px;width:${BOX[2]}px;height:${BOX[3]}px;border-radius:${R}px">
        ${split ? `<div class="pdiv"></div><div class="ec-chip b">Before</div>` : ''}<div class="ec-chip a">After</div>
      </div>
      <div class="id"><div class="logo">${logo}</div><div class="who"><div class="biz">${M.esc(P.business)}</div>
        <div class="area">${M.esc(P.area)}</div></div></div>
      <div class="cta"><span>${M.esc(P.cta || 'Get a free quote')}</span><span class="arr">→</span></div>
      <div class="url">${M.esc(P.url)}</div>`;
    document.body.appendChild(d);
    // 4:5 feed: the block (316..1340) re-centres in the crop band (285..1635)
    DY = P.frame === 'feed' ? Math.round((M.FEED_Y0 + M.FEED_Y1) / 2 - (BOX[1] + 1340) / 2) : 0;
    if (DY) d.style.transform = `translateY(${DY}px)`;
    card = d.querySelector('.proof'); divider = d.querySelector('.pdiv');
    chipB = d.querySelector('.ec-chip.b'); chipA = d.querySelector('.ec-chip.a');
    els = ['.id', '.cta', '.url'].map(c => d.querySelector(c));
  };
  // long business names shrink to fit one line (down to 44 px) instead of crowding the CTA.
  // Runs on the first visible frame, after web fonts have loaded.
  let fitted = false;
  const fit = () => {
    const biz = document.querySelector('#end .biz');
    let fs = 66;
    for (; fs > 50 && biz.scrollWidth > biz.clientWidth + 1; fs -= 2) biz.style.fontSize = fs + 'px';
    if (biz.scrollWidth > biz.clientWidth + 1) {        // still too long: two balanced lines
      biz.style.whiteSpace = 'normal'; biz.style.textWrap = 'balance';
      for (fs = 56; fs > 38 && (biz.scrollHeight > 2.3 * fs * 1.02 || biz.scrollWidth > biz.clientWidth + 1); fs -= 2)
        biz.style.fontSize = fs + 'px';
    }
    const cta = document.querySelector('#end .cta');
    for (let fs = 58; fs > 40 && cta.scrollWidth > cta.clientWidth - 40; fs -= 2) cta.style.fontSize = fs + 'px';
    fitted = true;
  };
  // Entrance: the last shot doesn't cut away. The full-frame close-up shrinks into the proof card (box, corner
  // radius and framing all move together) while the blurred backdrop opens up around it, so the clean result the
  // viewer was just looking at *becomes* the proof. Then the before wipes in from the left to the middle.
  // A cut to an empty dark frame, with the card fading in over it, read as the reel ending early.
  // cubic-bezier(.35, 0, .05, 1) over .65 s: eases off the close-up (an instant fast start read as a jump at
  // 30 fps), then a long settle; ~90 % landed by .4 s, before the name fades in under it
  const bezier = (x1, y1, x2, y2) => x => {
    let lo = 0, hi = 1;
    for (let i = 0; i < 32; i++) {
      const u = (lo + hi) / 2, bx = 3 * (1 - u) * (1 - u) * u * x1 + 3 * (1 - u) * u * u * x2 + u * u * u;
      if (bx < x) lo = u; else hi = u;
    }
    const u = (lo + hi) / 2;
    return 3 * (1 - u) * (1 - u) * u * y1 + 3 * (1 - u) * u * u * y2 + u * u * u;
  };
  const land = bezier(.35, 0, .05, 1);
  const cardK = e => e <= 0 ? 0 : e >= .65 ? 1 : land(e / .65);
  const cardZoom = e => 1.15 + .07 * M.inOutSine(M.prog(e, 1.2, 3.2));
  // Side-by-side (unaligned, both tiles framed): one move, not two. The full card can show only ~.29 of the frame's
  // height (a wide box on a 9:16 frame) while the after's own tile shows ~.58: landing the after alone on the card
  // and then widening it into its tile zoomed in and back out (real fence: the lattice left the top of the card for
  // ~.8 s and came back; high-rise: a shadow band). So the after shrinks straight into its tile — the divider rides
  // the card's entrance — and the before slides in beside it; the after never shows less than its tile does.
  const REG = () => P.registered && P.stacked && P.aligned === false;   // one registered picture, split by the divider
  const SBS = () => P.aligned === false && !REG() && !!(P.proofBefore && P.proofAfter);
  const divX = e => SBS() ? .5 * cardK(e) : .5 * M.inOutCubic(M.prog(e, .55, 1.35));
  // card rectangle in screen px at entrance k (0 = the whole frame, 1 = BOX) and its corner radius
  // FROM: a stacked reveal's after card ([x, y, w, h], radius) the card grows out of instead of the whole frame
  // (EndCard.from(); null = the full-frame last shot)
  let FROM = null;
  const geo = k => {
    const [x, y0, w, h] = BOX, y = y0 + DY;
    const [fx, fy, fw, fh, fr] = FROM ? [...FROM.box, FROM.r] : [0, 0, 1080, 1920, 0];
    return { box: [fx + (x - fx) * k, fy + (y - fy) * k, fw + (w - fw) * k, fh + (h - fh) * k], r: fr + (R - fr) * k };
  };
  // Stacked before/after (motion.js stack): the card starts as the after card and its footage stays the
  // native-aspect readers ('after@wide' / 'before@wide'), framed in box space, so nothing jumps at the join.
  // srcs = { after, before, fxA, fxB } (fx = where in the wide frame each tile centres).
  let SRC = { after: 'after', before: 'before' };
  const from = (box, r, srcs) => { FROM = box ? { box, r } : null; SRC = Object.assign({ after: 'after', before: 'before' }, srcs || {}); };
  const seek = (t, start) => {
    const e = t - start, on = e >= 0, root = document.getElementById('end');
    root.style.display = on ? 'flex' : 'none';
    if (!on) return;
    if (!fitted) fit();
    const k = cardK(e), g = geo(k);
    // the frame line fades in as the card lands (a white inset around the whole screen would read as a border)
    card.style.opacity = k;
    Object.assign(card.style, { left: g.box[0] + 'px', top: (g.box[1] - DY) + 'px', width: g.box[2] + 'px',
                                height: g.box[3] + 'px', borderRadius: g.r + 'px', transform: 'none' });
    if (divider) {
      const x = divX(e);
      divider.style.left = (x * g.box[2]) + 'px';
      divider.style.opacity = M.clamp(x / .03);
      chipB.style.opacity = M.outExpo((e - .95) / .45);   // once the divider has passed it
    }
    chipA.style.opacity = M.outExpo((e - .5) / .45);
    [.42, .6, .8].forEach((dl, i) => M.show(els[i], M.outExpo((e - dl) / .6), 34));
    // a single soft pulse on the CTA once everything has landed, to pull the eye there
    const p = Math.max(0, Math.sin(Math.PI * M.prog(e, 1.6, 2.2)));
    els[1].style.transform += ` scale(${1 + .035 * p})`;
  };
  // Footage under the card. Only runs once the end card is on; P.focus[0] frames the proof
  // on the spot where the clean-up shows most. `from` = the last frame before the end card
  // ({ t, zoom, fx, fy } of the full-frame 'after' shot): the card starts as exactly that framing, and its clip time
  // carries on from that frame's (tripod-locked footage still has drips, leaves and shadows moving: a jump back in
  // clip time at the join would show as a glitch). One time per source per frame (backdrop, before, after) keeps
  // the sequential decoders from re-opening.
  const layers = (t, start, from) => {
    const e = Math.max(0, t - start), k = cardK(e), g = geo(k), box = g.box;
    // P.proof: framed for this wide card (both halves hold the clean-up, no window sliced); else the close-up point
    const f = P.proof || M.focusAt(P, 0, { fx: .5, fy: .55 });
    const at = (from && from.t !== undefined ? from.t : 1.2) + e * .3;   // slow drift keeps the proof alive
    const fr = Object.assign({ zoom: 1, fx: f.fx, fy: f.fy }, from || {});
    // framing moves with the box: from the last shot's zoom/focus to the card's (zoom eased in log space)
    const zc = cardZoom(e), z = Math.exp(Math.log(Math.max(fr.zoom, 1)) * (1 - k) + Math.log(zc) * k);
    const fx = fr.fx + (f.fx - fr.fx) * k, fy = fr.fy + (f.fy - fr.fy) * k;
    // soft enough that windows/doors don't ghost behind the text; graded to a fixed deep luma (render.tone) so any
    // footage, even grey siding, ends up as the same dark, slightly coloured backdrop for white text
    const L = [{ src: 'after', t: at, zoom: 1.12, blur: 64, tone: { luma: 34, sat: 1.35, fall: .4, lift: P.accent } },
               { color: '#000000', alpha: .45 * k, box: [box[0], box[1] + 24, box[2], box[3]], radius: g.r, boxFeather: 60 }];
    // once the divider has settled, the proof keeps a slow push toward the clean-up (the card never sits still
    // for its last ~1.5 s; slow and small so the eye stays on the CTA)
    const inCard = { t: at, box, radius: g.r, zoom: z, fx, fy, feather: 1.5 };
    const x = divX(e);
    const AS = SRC.after, BS = SRC.before;
    if (REG()) {
      // the card the reveal cleaned in place, split down the middle: same picture both sides, the last shot's push
      // carried on (never re-framed, so it never jumps or zooms back out)
      // the proof card is wider than the picture (or narrower): the slack goes to where the dirt was, eased with the box
      const m = P.registered.mid || [.5, .5], to = v => .5 + (M.clamp(v, .2, .8) - .5) * k;
      const c = Object.assign(inCard, { zoom: Math.max(fr.zoom, 1) + .012 * e, fx: to(m[0]), fy: to(m[1]) });
      L.push({ src: BS, ...c });
      L.push({ src: AS, ...c, mask: [x > 0 ? (box[0] + x * box[2]) / 1080 : -1, 2] });
    } else if (P.aligned !== false) {
      L.push({ src: 'before', ...inCard });
      L.push({ src: 'after', ...inCard, mask: [x > 0 ? (box[0] + x * box[2]) / 1080 : -1, 2] });
    } else {
      const push = .05 * M.inOutSine(M.prog(e, 1.2, 3.2));
      // wide readers: tiles framed in the native frame (centred where the 9:16 window sat, so the subject holds)
      const wide = AS !== 'after';
      // (renderer: endTile = a tile's zoom + height when it keeps the framing it had in the 9:16 window)
      const pa = wide ? Object.assign({ zoom: 1, fx: SRC.fxA === undefined ? .5 : SRC.fxA, fy: .5 }, SRC.tileA) : P.proofBefore && P.proofAfter;
      const pbF = wide ? Object.assign({ zoom: 1, fx: SRC.fxB === undefined ? .5 : SRC.fxB, fy: .5 }, SRC.tileB) : P.proofBefore;
      if (pa && x > 0) {
        // the after makes room: its box's left edge rides the divider (extended by the corner radius under the
        // before, so no rounded notch shows at the seam) and its framing eases from the card's to its own tile's,
        // so both tiles end at the same scale — a whole frame width each (renderer: proofAfter / proofBefore)
        const u = M.clamp(x / .5), left = box[0] + x * box[2] - g.r * u;
        const ab = [left, box[1], box[0] + box[2] - left, box[3]];
        const tz = (pa.zoom || 1.12) + push;
        L.push({ src: AS, t: at, box: ab, radius: g.r, feather: 1.5,
                 zoom: Math.exp(Math.log(SBS() ? Math.max(fr.zoom, 1) : z) * (1 - u) + Math.log(tz) * u),
                 // straight from the last shot's framing to the tile's (no detour via the card framing)
                 fx: fr.fx + (pa.fx - fr.fx) * u, fy: fr.fy + (pa.fy - fr.fy) * u,
                 mask: [(box[0] + x * box[2]) / 1080, 2] });
      } else L.push({ src: AS, ...inCard });
      if (pbF && x > 0) {
        // the before's own tile: left half of the card (+ the corner radius, hidden past the divider), framed on
        // its own subject, revealed by the same divider wipe; a slow push of its own
        const pb = pbF, bw = box[2] * .5 + g.r;
        L.push({ src: BS, t: at, box: [box[0], box[1], bw, box[3]], radius: g.r, feather: 1.5,
                 zoom: (pb.zoom || 1.12) + push, fx: pb.fx, fy: pb.fy,
                 mask: [-1, (box[0] + x * box[2]) / 1080] });
      }
    }
    return L;
  };
  // how far the card has landed (0 before the end card, 1 once it sits on BOX). Templates fade their text scrim
  // with it: the scrim stays on across the join (a scrim lifting off the last shot brightened it ~50 % in 0.3 s,
  // right before the backdrop went dark: a visible pump), then leaves while the backdrop darkens anyway.
  const entrance = (t, start) => cardK(t - start);
  return { mount, seek, layers, entrance, from, BOX, cardZoom };
})();
