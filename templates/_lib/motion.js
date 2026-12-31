// Shared deterministic motion helpers for Crewreel templates.
// Templates must be pure functions of t: no timers, no CSS transitions/animations.
window.M = (() => {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const outCubic = x => 1 - Math.pow(1 - clamp(x), 3);
  const outExpo = x => (x = clamp(x), x === 1 ? 1 : 1 - Math.pow(2, -10 * x));
  const inOutCubic = x => (x = clamp(x), x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
  const inOutSine = x => -(Math.cos(Math.PI * clamp(x)) - 1) / 2;
  const prog = (t, a, b) => clamp((t - a) / (b - a));
  const lerp = (a, b, k) => a + (b - a) * k;
  const $ = id => document.getElementById(id);
  // A photo that kept its own burned-in BEFORE / AFTER label (render/labels.py: too big to crop off) gets no chip of
  // ours on top: P.ownLabel = { before: true, after: true }. visibility, so the templates' inline opacity can't
  // bring it back; the chip ids are shared by all five templates, the end card and the peek card.
  const OWN = { before: "#tagB, .ec-chip.b", after: "#tagA, #peekChip, .ec-chip.a" };
  const own = (window.PARAMS || {}).ownLabel || {};
  const ownCss = Object.keys(OWN).filter(k => own[k]).map(k => OWN[k]).join(", ");
  if (ownCss) {
    const st = document.createElement("style");
    st.textContent = ownCss + " { visibility: hidden !important; }";
    (document.head || document.documentElement).appendChild(st);
  }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  // Split text into word spans (\n = line break). *word* = accent word.
  const words = (el, text) => {
    el.innerHTML = String(text).split('\n').map(l => l.split(' ').map(w => {
      // *word* colours a word; trailing punctuation after the closing star stays white ("a *reel*." works too)
      const m = /^\*(.+)\*([.,!?;:]*)$/.exec(w);
      return m ? `<span class="w"><span class="acc">${esc(m[1])}</span>${esc(m[2])}</span>` : `<span class="w">${esc(w)}</span>`;
    }).join(' ')).join('<br>');
    return [...el.querySelectorAll('.w')];
  };
  // Word-by-word rise-in with stagger; returns nothing, mutates styles.
  // outRise: px the words travel up while they leave (0 = a fade in place). The hook leaves with its cut (TEXT_OUT):
  // a .3 s fade in place left ~9 washed-out ghost frames of half-transparent words over the before (run 57).
  const riseWords = (ws, t, start, { stagger = .07, dur = .5, dist = 46, out = Infinity, outDur = .3, outRise = 0, outEase = false } = {}) => {
    const q = prog(t, out - outDur, out), o = outEase ? 1 - q * q : 1 - q;   // eased: crisp until it goes
    ws.forEach((w, i) => {
      const k = outExpo((t - start - i * stagger) / dur);
      w.style.opacity = k * o;
      w.style.transform = `translateY(${(1 - k) * dist - q * outRise}px)`;
      w.style.filter = k < 1 ? `blur(${(1 - k) * 6}px)` : 'none';
    });
  };
  const TEXT_OUT = { outDur: .16, outRise: 22, outEase: true };            // how hook + result line leave: 5 frames at 30 fps, ending on the cut
  // 1 until TEXT_OUT.outDur before `end`, then eased out to 0 on it: how plates, tags and labels leave (run 57)
  const leave = (t, end) => { const q = prog(t, end - TEXT_OUT.outDur, end); return 1 - q * q; };
  // k: how far in (0..1, it drops dy px as it arrives); out: M.leave(t, end), how far it is still up. Leaving, it rises
  // TEXT_OUT.outRise like the hook (run 58: plates and labels used to sink by dy as they faded, the hook rose: two exit
  // directions on one reel). out = 1 - q*q, so the rise is q * outRise, the same path as riseWords.
  const show = (el, k, dy = 30, out = 1) => {
    el.style.opacity = k * out;
    el.style.transform = `translateY(${(1 - k) * dy - Math.sqrt(clamp(1 - out)) * TEXT_OUT.outRise}px)`;
  };
  // Pick the text zone with the least on-screen action. profiles: per-clip activity
  // profiles from ingest (BINS floats, top->bottom); zones: [[y0, y1], ...] in px.
  // Zone 0 is the designed default; we only move if another zone is clearly quieter.
  const quietZone = (profiles, zones, bias = .8) => {
    const ps = profiles.filter(Boolean);
    if (!ps.length) return 0;
    // Motion alone misses the hero: the nozzle/wand is held steady relative to the camera.
    // Operators frame the subject near the centre, so blend in a centre prior (y~0.55).
    // A process photo's profile (ingest.photo_subject) already says where the subject is: no prior on top (the real
    // surface cleaner fills the upper third of its photo, and the plate sat on it because "the action is central").
    const n = ps[0].length, bh = 1920 / n;
    const prior = Array.from({ length: n }, (_, i) => Math.exp(-.5 * (((i + .5) / n - .55) / .17) ** 2));
    const ps_ = prior.reduce((a, b) => a + b, 0);
    const energy = ([y0, y1]) => ps.reduce((s, p) => {
      let e = 0;
      for (let i = 0; i < n; i++)
        e += (p.still ? p[i] : .35 * p[i] + .65 * prior[i] / ps_) * clamp((Math.min(y1, (i + 1) * bh) - Math.max(y0, i * bh)) / bh);
      return s + e;
    }, 0);
    const es = zones.map(energy);
    let best = 0;
    es.forEach((e, i) => { if (e < es[best] * bias && e < es[best] - .04) best = i; });
    return best;
  };
  // Method plate + process rail, one zone per step (run 44). One zone for the whole process section was chosen on every
  // clip's activity summed, so a step whose work sat where the others were calm got the plate on top of it (real roof at
  // phone resolution: step 1's nozzle low, step 2's surface cleaner high, the plate covered the cleaner for ~2 s). Each step
  // now gets its own zone from its own clip; the column moves on the cut (a cut already resets the eye) and re-enters
  // (Steps.enter). A plate that would run less than PLATE_TAIL into the next step ends on the cut instead, once it has
  // been up long enough to read (PLATE_MIN): a column that moves only to leave .5 s later is noise.
  // bounds: [[start, end], ...] per step; tIn / tOut: the plate's reading window. Returns { zones, out }.
  const PLATE_TAIL = .9, PLATE_MIN = 1.8;
  const plateSteps = (P, names, bounds, tIn, tOut, zones) => {
    const prof = activity(P, names);
    const all = quietZone(prof, zones);
    const z = prof.map(p => p ? quietZone([p], zones) : null);
    z.forEach((v, i) => { if (v === null) z[i] = i ? z[i - 1] : all; });   // no clip measured: keep the column still
    let out = tOut;
    // run 61: the close of a lone process photo (P.detail) is the tool filling the frame — no zone on it is free. The
    // plate takes the wide's zone and ends on the cut to the close (M.process gives it the time to be read first).
    const di = P.detail ? names.indexOf(P.detail) : -1;
    if (di > 0 && bounds[di][0] - tIn >= PLATE_MIN) {
      const zw = quietZone([prof[di - 1]], zones);
      for (let i = 0; i <= di; i++) z[i] = prof[di - 1] ? zw : z[i];
      return { zones: z, out: Math.min(out, bounds[di][0]) };
    }
    for (let i = 1; i < bounds.length; i++) {
      const a = bounds[i][0];
      if (a < out && out - a < PLATE_TAIL && a - tIn >= PLATE_MIN) { out = a; break; }
    }
    return { zones: z, out };
  };
  // Pick the text zone over the calmest part of a still-ish shot (hooks, result lines).
  // P.busy[name] = visual-detail profile from render/focus.py (windows, doors, rooflines score high;
  // sky, lawn and plain siding low). Zone 0 stays unless another is clearly calmer.
  const calmZone = (P, names, zones, bias = .8) => {
    if (P.stackHook) return 0;                  // stacked hook: the text sits above the before card, on the backdrop
    const ps = names.map(n => (P.busy || {})[n]).filter(Boolean);
    if (!ps.length) return 0;
    const n = ps[0].length, bh = 1920 / n;
    const energy = ([y0, y1]) => ps.reduce((s, p) => {
      let e = 0;
      for (let i = 0; i < n; i++) e += p[i] * clamp((Math.min(y1, (i + 1) * bh) - Math.max(y0, i * bh)) / bh);
      return s + e / ((y1 - y0) / bh);               // mean detail per band: zones of any height compare fairly
    }, 0) / ps.length;
    const es = zones.map(energy);
    let best = 0;
    es.forEach((e, i) => { if (e < es[best] * bias) best = i; });
    return best;
  };
  // Scrim depth from the ground under the text (P.light, render/focus.py: per clip, per band, 85th-pct luma). The base
  // scrim is tuned for average footage; over pale sky / sunlit siding white hooks and accent words go soft. Where the
  // brightest clip runs pale in the top text zone (st..st+460) or the bottom one, a deeper gradient fades in there
  // (--sct / --scb 0..1 on #scrim). Dark ground: unchanged. Call at the end of relayout().
  // Text that shares the screen with a card (stacked / in-place reels) has a fixed room: the hook + the byline above the
  // hook card, the result line above the card or in the gap between the two. Three- and four-line copy (the form allows
  // 60 characters) ran over the picture: it is set smaller until it fits, never below 60 %. Called from scrimFit, i.e.
  // at the end of every template's relayout, once the fonts are in.
  const cardFit = P => {
    if (!P.stacked || P.aligned) return;
    const st = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--st')) || 330;
    const fit = (el, room) => {
      if (!el) return;
      const d = el.style.display; el.style.display = 'block'; el.style.fontSize = '';
      const f0 = parseFloat(getComputedStyle(el).fontSize);
      for (let f = f0; el.offsetHeight > room && f > f0 * .6; f -= 2) el.style.fontSize = f + 'px';
      el.style.display = d;
    };
    const G = stackGeo(P, !!$('big')), top = REG ? REG.box[1] : STACK.mid - G.h / 2;
    if (P.stackHook) fit($('hook'), top - 28 - st - 30 - 58);          // 30 + 58: the byline under it
    if ($('big')) fit($('big'), REG ? top - 60 - st : G.gap - 32);
  };
  const SCRIM_LIFT = .4;
  const scrimFit = P => {
    cardFit(P);
    const el = $('scrim'), light = Object.values(P.light || {});
    if (!el) return;
    scrimEnv = null;                     // text moved: measure the scrim envelope again
    // feed (4:5): the renderer keeps y FEED_Y0..FEED_Y1 only, so the scrim's dark edges must sit on that band's edges
    // (anchored to the 9:16 page they were cropped off and the hook sat on the faded middle)
    Object.assign(el.style, P.frame === 'feed' ? { top: FEED_Y0 + 'px', bottom: 1920 - FEED_Y1 + 'px' } : { top: '', bottom: '' });
    const cs = getComputedStyle(document.documentElement);
    const st = parseFloat(cs.getPropertyValue('--st')) || 330, sb = parseFloat(cs.getPropertyValue('--sb')) || 600;
    const zone = (y0, y1) => light.reduce((L, p) => {
      const bh = 1920 / p.length;
      p.forEach((v, i) => { if ((i + 1) * bh > y0 && i * bh < y1) L = Math.max(L, v); });
      return L;
    }, 0);
    const k = L => clamp((L - .6) / .25);
    const zt = zone(st - 40, st + 460), zb = zone(1920 - sb - 460, 1920 - sb + 40);
    el.style.setProperty('--sct', k(zt).toFixed(3));
    el.style.setProperty('--scb', k(zb).toFixed(3));
    // ... and lighter where it's dark in every clip (run 54): white words on ground whose bright parts sit below 50 %
    // luma already read; the base depth there only took light off the before the viewer is judging. Down to 60 % of the
    // base at 25 % luma and below (accent words still >= ~3:1). No profile (a missing clip): the base depth.
    const m = L => light.length ? 1 - SCRIM_LIFT * clamp((.5 - L) / .25) : 1;
    el.style.setProperty('--slt', m(zt).toFixed(3));
    el.style.setProperty('--slb', m(zb).toFixed(3));
  };
  // Detail push-in focus: P.focus[i] (where the clean-up shows most, from render/focus.py) or a fallback.
  const focusAt = (P, i, fallback) => ((P.focus || [])[i]) || fallback;
  // Hook teaser for rinsed surfaces (house wash, roof): one lane of the wall/roof rinsed top-down through footage x
  // `fx` while the hook reads. Returns the 'after' layer's mask props (to merge into a layer with the same t/zoom/fx
  // as the hook's 'before'), or null before it starts. The lane is `w` of the footage wide and moves with the
  // footage under the layer's zoom (toward lfx); its bottom is the template's water front until it lands, then the
  // clean strip holds. Soft sides (36 px): rinse water fans out, it has no blade edge.
  const rinseLane = (t, at, dur, fx, front, zoom = 1, lfx = .5, w = .2) => {
    const k = prog(t, at, at + dur);
    if (k <= 0) return null;
    const o = clamp(lfx - .5 / zoom, 0, 1 - 1 / zoom), cx = (fx - o) * zoom, hw = w / 2 * zoom;
    const run = ((front.ragged || {}).amp || 0) / 1920, kk = .4 * k + .6 * inOutSine(k);
    const L = { mask: [cx - hw, cx + hw], feather: 36 };
    if (k < 1) Object.assign(L, front, { vmask: [-1, -run - .08 + (1.16 + 2 * run) * kk] });
    return L;
  };
  // Before -> after when the two can't be lined up (handheld, hours apart): a zoom-through on the beat at `tc`.
  // The before rushes in (zoom + blur) for .22 s, hard cut, the after lands out of the same rush. A crossfade
  // between two framings is a double exposure (the amateur tell); a split or wipe would show the misalignment.
  // `base` = the shot's layer props ({ t, zoom, fx, fy }); returns the layer for time t.
  // P given: each side keeps its crew's heads in the crop (headroom, P.crewAt) at the zoom actually drawn
  const zoomThrough = (t, tc, base, d = .22, P) => {
    const pre = t < tc, u = pre ? prog(t, tc - d, tc) : 1 - prog(t, tc, tc + d * 1.6), e = u * u * u;
    const v = { src: pre ? 'before' : 'after', ...base, zoom: (base.zoom || 1) * (1 + .3 * e), blur: 36 * e };
    return P ? headroom(P, v.src, v) : v;
  };
  // In-place clean (P.registered, run 40): a landscape gallery pair that lines up as a whole picture (align.register_wide).
  // Two cards side by side ask the viewer to compare; here the one card the hook opened on comes clean in front of
  // them, with the trade's own tool: a rinse (house, roof, deck), surface-cleaner passes (driveway), a squeegee pull
  // (windows). Same box as the hook card and the process cards, so nothing moves but the dirt. 'before@wide' and
  // 'after@wide' are already registered and cut to one shape by the renderer, so both always share zoom and centre.
  // regWipe() is called once per template (null when the pair isn't registered); stack / stackHook / stackEnd /
  // stackChips / stackText then draw this instead of the two cards. o = { kind, at (section start), w0, w1, seed, fx }.
  let REG = null;
  const regWipe = (P, o) => {
    if (!(P.registered && P.stacked && !P.aligned)) return (REG = null);
    const w0 = P.noProcess ? o.at + .15 : o.w0, w1 = w0 + (o.w1 - o.w0), as = P.registered.aspect || 968 / 646;
    // up to 820 px tall when the footage has the pixels (renderer: TALL_CARD); it then sits a little higher, its bottom
    // clear of the app's caption (1500), the text zone above it still holding two lines + the byline
    const h = Math.min(820, Math.round(STACK.w / as)), w = Math.min(STACK.w, Math.round(h * as));
    const box = [(1080 - w) / 2, Math.min(STACK.mid - h / 2, 1500 - h), w, h];
    // hook teaser: one lane / one stripe comes clean while the hook reads (a pane pull would be the whole reveal on
    // a window, so windows keep the peek card)
    const tease = o.kind === 'squeegee' ? null : { at: 1.0, dur: .9, fx: clamp(o.fx === undefined ? .5 : o.fx, .28, .72) };
    // deck (run 45): seams found on the registered picture (renderer: boards.seams on the lined-up crops) -> the card is
    // washed board by board like the full-screen deck, and the hook teaser cleans one whole board instead of a lane that
    // cuts across them. Only on real seams: a band edge mid-board shows the trick.
    const bd = o.boards && o.boards.cuts && o.boards.cuts.length > 4 ? o.boards : null;
    if (bd && tease) {
      const c = clamp(bd.axis === 'v' ? tease.fx : (P.registered.mid || [.5, .5])[1], .3, .7);
      let best = 0;
      for (let i = 1; i < bd.cuts.length - 1; i++)
        if (Math.abs((bd.cuts[i] + bd.cuts[i + 1]) / 2 - c) < Math.abs((bd.cuts[best] + bd.cuts[best + 1]) / 2 - c)) best = i;
      tease.board = best;
    }
    const sound = { rinse: 'rinse', surface: 'surface', squeegee: 'squeegee' }[o.kind];
    REG = { kind: o.kind, boards: bd, w0, w1, box, tease, seed: o.seed || 0, impact: w1 - .1, poster: w0 + .55 * (w1 - w0),
            sfx: [tease ? { at: tease.at - .05, dur: tease.dur + .2, kind: sound } : { at: 1 - .08, dur: .45, kind: 'peek' },
                  { at: w0 - .05, dur: w1 - w0 + .3, kind: sound }] };
    return REG;
  };
  const regRamp = k => .4 * k + .6 * inOutSine(k);          // near-steady: a rinse is read, not flashed
  // mask props of the clean picture at wipe progress k (0..1) across the card; lane = [x0, x1] (0..1 of the card)
  const regMask = (R, k, lane) => {
    const [x, y, w, h] = R.box, q = regRamp(k);
    if (R.kind === 'surface') {
      const n = lane ? 1 : 3, r = lane ? (lane[1] - lane[0]) * w / 2 : w / 6 * 1.12, e = r + 12, strokes = [];
      for (let i = 0; i < n; i++) {
        const u = clamp(k * n - i); if (u <= 0) break;
        const v = .12 * u + .88 * inOutSine(u), up = i % 2 === 0, cx = lane ? (lane[0] + lane[1]) / 2 : (i + .5) / 3;
        const from = up ? y + h + e : y - e, to = up ? y - e : y + h + e;
        strokes.push([(x + cx * w) / 1080, from / 1920, (from + (to - from) * v) / 1920]);
      }
      return { passes: { r, feather: 7, strokes } };
    }
    if (R.kind === 'squeegee') return { mask: [-1, (x + 8 + (w - 16) * inOutCubic(k)) / 1080], feather: 6 };
    const amp = lane ? 34 : 56, L = { vmask: [-1, (y - amp - 20 + (h + 2 * amp + 40) * q) / 1920], vfeather: 16,
      ragged: { amp, seed: R.seed + (lane ? 3 : 0) }, wet: lane ? 70 : 110 };
    if (lane) Object.assign(L, { mask: [(x + lane[0] * w) / 1080, (x + lane[1] * w) / 1080], feather: 30 });
    return L;
  };
  // Board-by-board wash of the in-place card (REG.boards): one band per board between its seams, wiped along the board
  // (across: left to right, top board first; running away: top to bottom, left board first), a beat after the previous.
  // u = per-board progress function (i -> 0..1). Masks are screen fractions; seams tilt about the card's centre lines.
  const REG_BD = .6;
  const boardLayers = (R, zoom, base, u) => {
    const [x, y, w, h] = R.box, B = R.boards, n = B.cuts.length - 1, out = [];
    const at = c => .5 + (c - .5) * zoom, cy = y + h / 2;
    for (let i = 0; i < n; i++) {
      const k = u(i);
      if (k <= 0) continue;
      const f = -.08 + 1.16 * inOutCubic(k);
      if (B.axis === 'v') {
        const a = x + at(B.cuts[i]) * w, b = x + at(B.cuts[i + 1]) * w, d = B.slope * (960 - cy);   // pivot y 960 -> card centre
        out.push({ ...base, mask: [(a + d) / 1080 - .002, (b + d) / 1080 + .002], feather: 6, mslope: B.slope,
                   vmask: [-1, (y + f * h) / 1920], vfeather: 30 });
      } else {
        const a = y + at(B.cuts[i]) * h, b = y + at(B.cuts[i + 1]) * h;
        out.push({ ...base, vmask: [a / 1920 - .002, b / 1920 + .002], vfeather: 6, slope: B.slope,
                   mask: [-1, (x + f * w) / 1080], feather: 30 });
      }
    }
    return out;
  };
  const boardWash = (R, k) => {
    const n = R.boards.cuts.length - 1, dur = R.w1 - R.w0, bd = Math.min(REG_BD, dur * .5), st = n > 1 ? (dur - bd) / (n - 1) : 0;
    return i => clamp((k * dur - i * st) / bd);
  };
  const regLayers = (P, t, ft, zoom) => {
    const R = REG, b = R.box, k = prog(t, R.w0, R.w1), bg = { t: ft, zoom: 1.12, blur: 64, tone: { luma: 34, sat: 1.35, fall: .4, lift: P.accent } };
    const card = { t: ft, box: b, radius: STACK.r, zoom, fx: .5, fy: .5, feather: 1.5 }, L = [];
    if (k < 1) L.push({ src: 'before', ...bg });
    if (k > 0) L.push({ src: 'after', ...bg, ...(k < 1 ? { alpha: k } : {}) });   // no cut: the backdrop turns with the wipe
    L.push({ color: '#000000', alpha: .45, box: [b[0], b[1] + 24, b[2], b[3]], radius: STACK.r + 6, boxFeather: 60 });
    if (k < 1) {
      L.push({ src: 'before@wide', ...card });
      const T = R.tease, tk = T ? prog(t, T.at, T.at + T.dur) : 0;
      if (tk > 0 && R.boards && T.board !== undefined) {      // one whole board washed end to end; it stays clean
        L.push(...boardLayers(R, zoom, { src: 'after@wide', ...card }, i => i === T.board ? tk : 0));
      } else if (tk > 0) {                                    // the lane follows the picture under the push
        const z = zoom, at = v => .5 + (v - .5) * z, lane = [at(T.fx - .095), at(T.fx + .095)];
        const m = tk < 1 || R.kind === 'surface' ? regMask(R, tk, lane)
          : { mask: lane.map(v => (b[0] + v * b[2]) / 1080), feather: 30 };
        L.push({ src: 'after@wide', ...card, ...m });
      }
      if (k > 0 && R.boards) L.push(...boardLayers(R, zoom, { src: 'after@wide', ...card }, boardWash(R, k)));
      else if (k > 0) L.push({ src: 'after@wide', ...card, ...regMask(R, k) });
    } else L.push({ src: 'after@wide', ...card });
    regBlade(k);
    return L;
  };
  // the squeegee itself, drawn over the glass (windows)
  const regBlade = k => {
    if (!REG || REG.kind !== 'squeegee') return;
    let e = $('regBlade'), c = $('regClip');
    if (!e) {                                               // clipped to the card, so its sheen never leaves the glass
      c = document.createElement('div'); c.id = 'regClip';
      Object.assign(c.style, { position: 'absolute', overflow: 'hidden', borderRadius: STACK.r + 'px' });
      e = document.createElement('div'); e.id = 'regBlade'; e.className = 'blade';
      e.innerHTML = '<div class="wet"></div><div class="ch"></div><div class="rb"></div>'; c.append(e); document.body.append(c);
    }
    const [x, y, w, h] = REG.box, on = k > 0 && k < 1;
    Object.assign(c.style, { display: on ? 'block' : 'none', left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px' });
    if (on) Object.assign(e.style, { display: 'block', left: (8 + (w - 16) * inOutCubic(k)) + 'px', top: 0, height: h + 'px',
                                     opacity: clamp(Math.min(k, 1 - k) / .06) });
  };

  // Stacked before/after (P.stacked: the renderer found both visits landscape and soft at full bleed — gallery
  // photos, 720p/1080p landscape video). The classic contractor post, in the reel's card language: two 3:2 cards,
  // the process cards' size (968 px, radius 28), read from native-aspect copies ('before@wide' / 'after@wide') over
  // the end card's dark blurred backdrop. The before opens where the process card sat (same box: the cut into the
  // reveal changes the picture, not the layout); on the reveal cut it slides up while the after rises in beneath
  // it, so the after lands as the reveal and both stay in view. Returns { layers, before, after } (boxes for chips;
  // `after` is where the end card grows from — EndCard.from). fx = { before, after }: where in the wide frame each
  // card centres (the renderer's pair window, so the cards keep the subject the 9:16 shots framed).
  // Cards are 968 x 580 (~5:3: a gallery photo's landscape frame shows nearly whole), centred on y 940 (clear of
  // the bottom UI). Templates with a result line (P.result) open the gap to 268 px and set the line in it — before,
  // the line, after reads top to bottom as the job; over a card it would cover the picture it describes.
  const STACK = { w: 968, h: 580, r: 28, gap: 28, textGap: 268, cy: 940, mid: 1094 };
  // 4:5 feed (crop band FEED_Y0..FEED_Y1): both cards and the gap fit the band with a 24 px margin, scaled down
  const stackGeo = (P, text) => {
    const gap = text ? STACK.textGap : STACK.gap, feed = P.frame === 'feed';
    const h = feed ? Math.min(STACK.h, Math.floor((FEED_Y1 - FEED_Y0 - 48 - gap) / 2)) : STACK.h, w = Math.round(h * STACK.w / STACK.h);
    const cy = feed ? (FEED_Y0 + FEED_Y1) / 2 : STACK.cy;
    return { gap, h, w, top: Math.round(cy - (2 * h + gap) / 2), x: (1080 - w) / 2 };
  };
  // where a caption goes on a card reel (screen px, its middle), or null = the usual spot: above the card that is
  // cleaned in place, or in the gap between the two cards when the template opened one for it (driveway: no result
  // line of its own, so its "Same day." sat on the clean concrete)
  const capSpot = P => {
    if (REG) return REG.box[1] - 104;
    if (!P.stacked || P.aligned || $('big')) return null;
    const G = stackGeo(P, true);
    return G.top + G.h + G.gap / 2;
  };
  const stackBoxes = (P, t, tc, text) => {
    const G = stackGeo(P, text), k = outExpo(prog(t, tc - .04, tc + .6));
    const y0 = STACK.mid - G.h / 2, yb = y0 + (G.top - y0) * k;
    const ya1 = G.top + G.h + G.gap, ya = 1980 + (ya1 - 1980) * k;
    return { k, before: [G.x, yb, G.w, G.h], after: [G.x, ya, G.w, G.h], gap: [G.top + G.h, G.gap] };
  };
  // t0 = reveal section start, tc = the reveal cut, ft = footage time, fx = { before, after }, text = has a result line
  // Push: one constant-rate push from the stacked hook's first frame to the end card (run 39). It used to be a
  // pull-out in the hook (eased to a stop) and an eased 4 s push in the reveal: the two met at zero speed (real
  // roof, photo-only: ~0.6 s frozen before the cut) and the reveal sat dead still for its last second. Constant
  // speed never stops; the after card pushes a little faster than the before (depth: the result comes forward).
  // Kept small: gallery photos are often ~850 px wide, already ~1.14x in a 968 px card.
  const STACK_PUSH = { at0: 1.035, rate: .011, after: 1.45, max: 1.12 };
  const stackPush = (t, t0, after) => clamp(STACK_PUSH.at0 + STACK_PUSH.rate * (after ? STACK_PUSH.after : 1) * (t - t0),
                                            1, STACK_PUSH.max);
  // A card's fy that keeps every head in its width inside the card's top (run 70; same rule as M.headroom, for a card):
  // the card cover-fits the wide picture (box aspect B vs the photo's A, render.into_box) at zoom, around (fx, fy .5).
  // P.crewAt.beforeWide / afterWide = the people on each wide picture (renderer, stacked reels). Real windows: the
  // 4:3 photo in a 968 x 580 card shows 80 % of its height at fy .5 and the hook's before card cut the washer at the
  // hairline, with room above him in the photo. Only moves up; .5 when nobody is near the top.
  // more air than full bleed (HEADROOM): a card is a framed picture, a head touching its rounded top reads as cut, and a
  // weak (backlit) find's box starts ~.02 below the hair (real windows before: box .137, hair .12)
  const CARD_HEADROOM = .06;
  const wideHead = (P, name, box, zoom, fx) => {
    const C = (P.crewAt || {})[name + 'Wide'];
    const B0 = C && (C.heads || C.boxes);
    if (!B0 || !B0.length) return .5;
    const A = C.aspect, B = box[2] / box[3], z = Math.max(zoom || 1, 1);
    const vw = (A > B ? B / A : 1) / z, vh = (A > B ? 1 : A / B) / z;
    if (vh >= 1) return .5;
    const x0 = clamp((fx === undefined ? .5 : fx) - vw / 2, 0, 1 - vw), x1 = x0 + vw;
    let fy = .5;
    for (const [bx0, by0, bx1] of B0) {
      if (Math.min(bx1, x1) - Math.max(bx0, x0) < .3 * (bx1 - bx0)) continue;
      if (by0 - CARD_HEADROOM < clamp(fy - vh / 2, 0, 1 - vh)) fy = Math.max(vh / 2, by0 - CARD_HEADROOM + vh / 2);
    }
    return +fy.toFixed(4);
  };
  const stack = (P, t, t0, tc, ft, fx, text) => {
    if (REG) {                                              // in-place clean: one card, one push, both visits in it
      const zoom = stackPush(t, t0, false);
      return { layers: regLayers(P, t, ft, zoom), before: REG.box, after: REG.box, gap: null, k: 1, zoom, zoomB: zoom,
               reg: prog(t, REG.w0, REG.w1) };
    }
    const g = stackBoxes(P, t, tc, text), F = fx || {}, layers = [];
    const zb = stackPush(t, t0, false), za = stackPush(t, Math.max(t0, tc), true);   // the after starts on its cut
    const fys = {};
    const card = (src, box, f, zoom) => {
      const fy = fys[src.split('@')[0]] = wideHead(P, src.split('@')[0], box, zoom, f);
      layers.push({ color: '#000000', alpha: .45, box: [box[0], box[1] + 24, box[2], box[3]], radius: STACK.r + 6, boxFeather: 60 });
      layers.push({ src, t: ft, box, radius: STACK.r, zoom, fx: f === undefined ? .5 : f, fy, feather: 1.5 });
    };
    layers.push({ src: t < tc ? 'before' : 'after', t: ft, zoom: 1.12, blur: 64, tone: { luma: 34, sat: 1.35, fall: .4, lift: P.accent } });
    card('before@wide', g.before, F.before, zb);
    if (g.k > 0 && g.after[1] < 1920) card('after@wide', g.after, F.after, za);
    return { layers, before: g.before, after: g.after, gap: g.gap, k: g.k, zoom: za, zoomB: zb,
             fyB: fys.before === undefined ? .5 : fys.before, fyA: wideHead(P, 'after', g.after, za, F.after) };
  };
  // Stacked hook (P.stackHook: stacked and the sources are very low-res, so a full-bleed hook is a ~4-5x blow-up —
  // the first frame a viewer judges). The before opens as the same card the reveal uses, in the same spot (the
  // process card's), sharp and whole, over its own dark blurred copy; the stack's constant push (stackPush) is already
  // moving and lands on the reveal's first framing at full speed, so a reel with no process shots carries the card straight into the reveal.
  // The hook line sits above it (calmZone -> top); the peek card still promises the after.
  const stackHook = (P, t, end, ft, text) => {
    if (REG) return regLayers(P, t, ft, stackPush(t, end, false));
    const G = stackGeo(P, text), box = [G.x, STACK.mid - G.h / 2, G.w, G.h];
    const zoom = stackPush(t, end, false), fx = (P.wideFx || {}).before;   // the reveal's push, already moving
    return [{ src: 'before', t: ft, zoom: 1.12, blur: 64, tone: { luma: 34, sat: 1.35, fall: .4, lift: P.accent } },
            { color: '#000000', alpha: .45, box: [box[0], box[1] + 24, box[2], box[3]], radius: STACK.r + 6, boxFeather: 60 },
            { src: 'before@wide', t: ft, box, radius: STACK.r, zoom, fx: fx === undefined ? .5 : fx, fy: wideHead(P, 'before', box, zoom, fx), feather: 1.5 }];
  };
  // chips inside each card's top-left corner; AFTER rides in with its card
  const stackChips = (st, tagB, tagA, k) => {
    const put = (el, b) => Object.assign(el.style, { left: (b[0] + 24) + 'px', right: 'auto', top: (b[1] + 24) + 'px', bottom: 'auto' });
    if (st.reg !== undefined) {
      // in place: AFTER top-left once the clean has passed it, BEFORE bottom-right until it gets there (both tools
      // reach that corner last)
      const b = st.after, [ka, kb] = { rinse: [.36, .74], surface: [.36, .68], squeegee: [.45, .6] }[REG.kind];
      put(tagA, b);
      Object.assign(tagB.style, { left: 'auto', right: (1080 - b[0] - b[2] + 24) + 'px', top: 'auto', bottom: (1920 - b[1] - b[3] + 24) + 'px' });
      // BEFORE leaves as crisply as every other exit (run 61, found by the real-bank probe: a .08 ramp washed it out for
      // 4 frames on sidingpan): .025 of the clean is ~1-2 frames
      tagA.style.opacity = k * clamp((st.reg - ka) / .08); tagB.style.opacity = k * clamp((kb - st.reg) / .025);
      return;
    }
    put(tagB, st.before); put(tagA, st.after);
    tagB.style.opacity = k; tagA.style.opacity = k * st.k;
  };
  // the result line, centred in the gap between the cards
  const stackText = (el, st) => {
    if (st.reg !== undefined) {                              // in place: above the card, where the hook line was
      Object.assign(el.style, { top: Math.round(st.after[1] - 60 - el.offsetHeight) + 'px', bottom: 'auto' });
      return;
    }
    Object.assign(el.style, { top: Math.round(st.gap[0] + (st.gap[1] - el.offsetHeight) / 2) + 'px', bottom: 'auto' });
  };
  // the end card's join: the after card grows into the proof card (EndCard.from) and the before card fades as it
  // lands. last = the stack at the reveal's last frame (stack(P, end, ...)), start = the end card's start.
  const stackEnd = (P, t, start, last, ft, fx) => {
    const F = fx || {}, fa = F.after === undefined ? .5 : F.after, fb = F.before === undefined ? .5 : F.before;
    // the tiles land on their own framing of each wide picture (renderer: endFx); the join starts from the cards' own
    const E = P.endFx || {};
    EndCard.from(last.after, STACK.r, { after: 'after@wide', before: 'before@wide', fxA: E.after === undefined ? fa : E.after,
                                        fxB: E.before === undefined ? fb : E.before, tileA: (P.endTile || {}).after,
                                        tileB: (P.endTile || {}).before });   // zoom + fy of a tile framed in its 9:16 window
    const L = EndCard.layers(t, start, { src: 'after@wide', t: ft, zoom: last.zoom, fx: fa, fy: last.fyA === undefined ? .5 : last.fyA });
    const k = 1 - EndCard.entrance(t, start);
    if (k > .002 && !REG) L.push({ src: 'before@wide', t: ft, box: last.before, radius: STACK.r, zoom: last.zoomB || last.zoom, fx: fb, fy: last.fyB === undefined ? .5 : last.fyB,
                           feather: 1.5, alpha: k });
    return L;
  };
  // No process shots (P.noProcess, renderer: no action clip uploaded — a past job's camera roll is usually a before
  // and an after, nothing in between): the process section [T.hook, T.action) collapses to nothing, every later beat
  // moves up by its length, and the VO lines spoken over it (the method) are dropped: kept in the list so the stock
  // take still splits line by line, but never mixed, captioned or given a lifted bed (audio: `drop`). Call right
  // after T is defined, before anything derives from it. Returns the seconds removed.
  const dropProcess = (P, T) => {
    if (!P.noProcess) return 0;
    const a = T.hook, b = T.action, dt = b - a;
    Object.keys(T).forEach(k => { if (T[k] > a) T[k] = +Math.max(a, T[k] - dt).toFixed(3); });
    P.vo = (P.vo || []).map(l => l.at >= a && l.at < b ? Object.assign({}, l, { drop: true, caption: false })
      : l.at >= b ? Object.assign({}, l, { at: +(l.at - dt).toFixed(2) }) : l);
    return dt;
  };
  // The process section's shots: the ones this job really has (P.process, renderer: set when only some of the
  // template's process slots were filled — each is optional in the job form). Each keeps its own step name; the section
  // is shared out evenly. One shot alone doesn't stretch past SOLO s (house wash's section is 6.5 s: three shots
  // long), and what follows moves up. All slots filled: exactly the template's own cuts (ends = its T values).
  // Call right after dropProcess. -> { src: [clip names], b: [[start, end], ...], names: [step names] }
  const SOLO = 4.8, DETAIL_IN = [1.0, 1.4];
  // when the close of a lone process photo comes in: once the method plate has been read (it ends on that cut), but
  // never closer than DETAIL_IN[0] to the section's end nor further than DETAIL_IN[1] (the close needs a beat of its own)
  const detailAt = (P, T) => +clamp(T.hook + .35 + readTime((P.methodLabel || "The method") + " " + (P.method || "")),
    T.action - DETAIL_IN[1], T.action - DETAIL_IN[0]).toFixed(2);
  const process = (P, T, slots, ends, steps) => {
    const has = P.noProcess || !P.process ? [] : slots.filter(n => P.process.includes(n));
    // P.moments (render.py more_moments): a slot holding another moment of a long take in a neighbouring slot is that
    // slot's step, so it carries its name (Steps merges equal neighbours into one step: one title, two cuts)
    const nm = n => steps[slots.indexOf((P.moments || {})[n] || n)];
    // the close of a lone process photo comes in at detailAt (run 61): the plate reads over the wide
    const det = (src, b) => {
      const i = P.detail ? src.indexOf(P.detail) : -1;
      if (i === src.length - 1 && i > 0) { b[i - 1][1] = b[i][0] = +Math.max(b[i - 1][0] + 1.8, detailAt(P, T)).toFixed(3); }
      return { src, b, names: src.map(nm) };
    };
    if (!has.length || has.length === slots.length) {
      return det(slots, ends.map((e, i) => [i ? ends[i - 1] : T.hook, e]));
    }
    // a closer second shot of the one process photo (P.detail, render.py photo_detail, run 59) is still one shot's worth
    const solo = has.length === 1 || (has.length === 2 && P.detail && has.includes(P.detail));
    const cut = solo ? Math.max(0, +(T.action - T.hook - SOLO).toFixed(2)) : 0, b = T.action;
    if (cut) {
      Object.keys(T).forEach(k => { if (T[k] >= b) T[k] = +(T[k] - cut).toFixed(3); });
      P.vo = P.vo.map(l => l.at >= b ? Object.assign({}, l, { at: +(l.at - cut).toFixed(2) }) : l);
    }
    const d = (T.action - T.hook) / has.length, at = i => i === has.length ? T.action : +(T.hook + d * i).toFixed(3);
    return det(has, has.map((_, i) => [at(i), at(i + 1)]));
  };
  // the process shot on screen at t: { i, src, s: its start }
  const shotAt = (PR, t) => { let i = 0; while (i < PR.b.length - 1 && t >= PR.b[i][1]) i++; return { i, src: PR.src[i], s: PR.b[i][0] }; };
  // Unaligned reel with process shots: the hook already held the dirty surface and the process cards showed the work, yet
  // the before card sat alone for another ~2 s before the after rose in (real stucco 9.0 -> 11.2 s) — a dead beat right
  // before the pay-off. The after now comes .9 s in (the BEFORE chip has been readable for ~.6 s), and the section
  // ends sooner by the time saved (trim; less where the result line is long), so the after isn't held longer for it. Call after the template's HELD block. end = the
  // key of T that closes the reveal section. Returns the cut (seconds into the section), or null when it doesn't apply.
  const STACK_CUT = .9, STACK_TRIM = 1.2;
  const tightStack = (P, T, end, trim = STACK_TRIM) => {
    if (P.aligned || (P.registered && P.stacked) || P.noProcess) return null;
    const e = T[end];
    P.vo = P.vo.map(l => l.at >= e ? Object.assign({}, l, { at: +(l.at - trim).toFixed(2) }) : l);
    Object.keys(T).forEach(k => { if (T[k] >= e) T[k] = +(T[k] - trim).toFixed(3); });
    return STACK_CUT;
  };
  // The result line's words + its plate (base.css .plated), which comes up just ahead of them and leaves with them.
  // Run 54: the plate opens with the words, left to right, its edge just ahead of the word coming in. It used to arrive
  // whole and empty 0.1-0.2 s before the first word (real siding: a blank grey box over the just-cleaned wall).
  const RL = { stagger: .07, dur: .5, lead: 30 };
  const resultLine = (el, ws, t, start, end) => {
    riseWords(ws, t, start, { out: end, ...TEXT_OUT, outRise: 0, stagger: RL.stagger, dur: RL.dur });   // leaves like the hook, in its plate (run 57)
    // templates set #big's display after this call: measure it laid out (a first seek straight into the reveal measured 0)
    const d = el.style.display; if (d === 'none') el.style.display = 'block';
    let wr = 0;
    ws.forEach((w, i) => {
      const k = clamp(outExpo((t - start - i * RL.stagger) / RL.dur));
      if (k > 0) wr = Math.max(wr, w.offsetLeft + Math.min(1, k * 1.6) * w.offsetWidth + RL.lead * Math.min(1, k * 4));
    });
    const full = ws.length ? Math.max(...ws.map(w => w.offsetLeft + w.offsetWidth)) : 0;
    el.style.display = d;
    el.style.setProperty('--pw', (Math.min(full, wr) + 68).toFixed(1) + 'px');   // 68: the plate's side padding, both sides
    const q = prog(t, end - TEXT_OUT.outDur, end);
    el.style.setProperty('--on', (outCubic(prog(t, start, start + .2)) * (1 - q * q)).toFixed(3));
  };
  // Unaligned reels: the result line is spoken as the after lands. The stock times were set for the aligned reveal's
  // impact; a photo-only reel cuts ~1.7 s sooner (the line, the thump and the music's drop all came late, over an
  // after that had been on screen for two seconds), and the driveway's "Same day." came .7 s before its cut.
  // Never before 1.4 s into the reveal section: the longest hook line (deck, 3.8 s) is still finishing until then.
  const syncVo = (P, at, end, tc) => {
    if (P.aligned) return;
    const i = P.vo.findIndex(l => !l.drop && l.at >= at && l.at < end);
    if (i < 0) return;
    const t = Math.max(tc + .35, P.noProcess ? at + 1.4 : 0);
    P.vo = P.vo.map((l, j) => j === i ? Object.assign({}, l, { at: +t.toFixed(2) }) : l);
  };
  // META.sources without the process clips when there are none
  const sourcesFor = (P, names) => P.noProcess ? names.filter(n => !/^action/.test(n)) : names;
  // Unaligned hook "peek": the visits weren't filmed from one spot, so there's no lane / stripe / pane to clean
  // in place, and the hook used to be ~2.8 s of a still dirty surface. Instead the after slides in as a small
  // rounded card (the end card's language, own framing = P.proofAfter) in the corner away from the hook text,
  // with an AFTER chip: the promise inside the first two seconds, the full reveal still saved for later.
  // Returns compositor layers (shadow + footage) and drives the HTML ring + chip. zone: 1 = hook text low.
  const PEEK = { w: 340, h: 480, r: 32, margin: 72 };
  // on: whether this reel gets it — unaligned reels, and aligned ones whose template found nothing to tease in place
  // (deck without measured seams, windows without a pane grid)
  // Which side the card takes: the right corner, unless the crew in the hook's picture (P.crewAt.before, render space,
  // heads double like people.rows) is under it and the left corner is clearly freer (run 59: windowshd's washer stands
  // right of centre, the card sat on his face). y0: the card's top in page px.
  const peekBoxes = P => {
    const C = P.crewAt || {};
    if (P.stackHook && C.beforeWide) {
      // the stacked hook's before card (stackHook's box, cover-fit at fx / fy .5; its slow push ignored)
      const G = stackGeo(P, true), bw = G.w, bh = G.h, bx = G.x, by = STACK.mid - G.h / 2;
      const A = C.beforeWide.aspect, B = bw / bh, fx = (P.wideFx || {}).before === undefined ? .5 : P.wideFx.before;
      const vw = A > B ? B / A : 1, vh = A > B ? 1 : A / B;           // the share of the photo the card shows
      const fy = wideHead(P, 'before', [bx, by, bw, bh], 1, fx), ox = clamp(fx - vw / 2, 0, 1 - vw), oy = clamp(fy - vh / 2, 0, 1 - vh);
      return C.beforeWide.boxes.map(([x0, y0, x1, y1]) => [bx + clamp((x0 - ox) / vw) * bw, by + clamp((y0 - oy) / vh) * bh,
                                                            bx + clamp((x1 - ox) / vw) * bw, by + clamp((y1 - oy) / vh) * bh]);
    }
    if (P.stackHook) return [];                       // the full-bleed before isn't on screen
    const dy = (P.feedShift || {}).before || 0;
    return (C.before || []).map(([x0, y0, x1, y1]) => [x0 * 1080, y0 * 1920 + dy, x1 * 1080, y1 * 1920 + dy]);
  };
  // share of the card (page px, top-left x0 / y0) over the crew, heads double
  const peekCover = (P, x0, y0) => {
    const cx0 = x0, cx1 = x0 + PEEK.w, cy0 = y0, cy1 = y0 + PEEK.h;
    let c = 0;
    peekBoxes(P).forEach(([bx0, by0, bx1, by1]) => {
      const head = by0 + .4 * (by1 - by0);
      const ox = Math.max(0, Math.min(cx1, bx1) - Math.max(cx0, bx0));
      const part = (a, b) => Math.max(0, Math.min(cy1, b) - Math.max(cy0, a));
      c += ox * (2 * part(by0, head) + part(head, by1));
    });
    return c / (PEEK.w * PEEK.h);
  };
  const peekX = (P, y0) => {
    const right = 1080 - PEEK.margin - PEEK.w, left = PEEK.margin;
    const cr = peekCover(P, right, y0), cl = peekCover(P, left, y0);
    return cr > .08 && cl < cr * .5 ? left : right;
  };
  const peek = (P, t, start, end, zone, on = !P.aligned) => {
    let ring = $('peekRing'), chip = $('peekChip');
    if (!ring) {
      ring = document.createElement('div'); ring.id = 'peekRing';
      Object.assign(ring.style, { position: 'absolute', borderRadius: PEEK.r + 'px', opacity: 0,
        boxShadow: 'inset 0 0 0 3px rgba(255,255,255,.58)' });   // a card edge that holds on pale ground too
      chip = document.createElement('div'); chip.id = 'peekChip'; chip.className = 'tag'; chip.textContent = 'After';
      Object.assign(chip.style, { fontSize: '24px', letterSpacing: '4px', padding: '11px 16px 10px', borderRadius: '10px', opacity: 0 });
      document.body.append(ring, chip);
    }
    if (REG && REG.tease) on = false;                         // the clean lane in the card is the promise
    // leaves with the hook (TEXT_OUT): it faded over .35 s and ghosted over the before for ~10 frames (run 57)
    const qo = prog(t, end - TEXT_OUT.outDur, end), kin = outExpo(prog(t, start, start + .55)), kout = qo * qo;
    const k = on ? kin * (1 - kout) : 0;
    ring.style.display = chip.style.display = k > 0 ? 'block' : 'none';
    const sc = $('scrim');
    if (k <= 0) { if (sc) sc.style.webkitMaskImage = sc.style.maskImage = ''; return []; }
    const cs = getComputedStyle(document.documentElement);
    const st = parseFloat(cs.getPropertyValue('--st')) || 330, sb = parseFloat(cs.getPropertyValue('--sb')) || 600;
    const s = .92 + .08 * kin, w = PEEK.w * s, h = PEEK.h * s;
    const y0 = zone === 1 ? st : 1920 - sb - PEEK.h;
    const x = peekX(P, y0) + (PEEK.w - w) / 2;
    const y = y0 + (PEEK.h - h) / 2 + 36 * (1 - kin) - TEXT_OUT.outRise * qo;
    const box = [x, y, w, h], r = PEEK.r * s;
    // the scrim (DOM, over every footage layer) left the clean after at half its brightness: on the real stucco the peek
    // read 116 grey on a 89 grey wall, the clean wall raw is 210. The promise is how clean it is, so the scrim gets a hole
    // the card's shape, opening as the card fades in (run 47).
    if (sc) {
      const rr = (X, Y, W, H, R) => `M${X + R} ${Y}H${X + W - R}A${R} ${R} 0 0 1 ${X + W} ${Y + R}V${Y + H - R}A${R} ${R} 0 0 1 ${X + W - R} ${Y + H}` +
        `H${X + R}A${R} ${R} 0 0 1 ${X} ${Y + H - R}V${Y + R}A${R} ${R} 0 0 1 ${X + R} ${Y}Z`;
      const hole = rr(x, y, w, h, r);
      const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='1080' height='1920'><path fill-rule='evenodd' d='M0 0H1080V1920H0Z${hole}'/>` +
        `<path d='${hole}' fill-opacity='${(1 - k).toFixed(3)}'/></svg>`;
      sc.style.webkitMaskImage = sc.style.maskImage = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
      sc.style.webkitMaskSize = sc.style.maskSize = '1080px 1920px';
      // the mask is drawn in page px; the scrim starts lower on a 4:5 feed cut (scrimFit), where the hole sat 285 px under the card
      sc.style.webkitMaskPosition = sc.style.maskPosition = `0 ${-sc.offsetTop}px`;
      sc.style.webkitMaskRepeat = sc.style.maskRepeat = 'no-repeat';
    }
    Object.assign(ring.style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', borderRadius: r + 'px', opacity: k });
    chip.style.left = (x + 16) + 'px'; chip.style.top = (y + h - 16 - chip.offsetHeight) + 'px';
    chip.style.opacity = k * outExpo(prog(t, start + .25, start + .65));
    // stacked reels: the wide after, framed on it by the renderer (P.peekWide), not the 9:16 slice (run 39)
    const wide = P.stacked && P.peekWide;
    const f = wide || P.peekFrame || P.proofAfter || P.proof || { fx: .5, fy: .55, zoom: 1.12 };   // peekFrame: framed on the peek's own shape when people are in the after (run 55)
    // shadow a touch wider than the card + deeper: concrete-on-concrete (after card over the before) needs it to read
    return [{ color: '#000000', alpha: .55 * k, box: [x - 8, y + 12, w + 16, h + 14], radius: r + 8, boxFeather: 40 },
            { src: wide ? 'after@wide' : 'after', t, box, radius: r, zoom: (f.zoom || 1.12) + .04 * prog(t, start, end), fx: f.fx, fy: f.fy,
              feather: 1.5, alpha: k }];
  };
  // The stock VO take says each template's default hook / method / result. When the crew rewrote one of those
  // (their own method, their own opening line), the voice saying the default would contradict the screen — or
  // claim a method they didn't use ("No harsh chemicals"). That line is muted (and never captioned); the music
  // carries it. Lines with no field (the CTA, "Same day.") always play.
  const norm = s => String(s || '').replace(/[*\s]+/g, ' ').trim().toLowerCase();
  const honestVo = (P, DEF) => {
    P.vo = (P.vo || []).map(l => l.field && norm(P[l.field]) !== norm(DEF[l.field])
      ? Object.assign({}, l, { mute: true, caption: false }) : l);
  };
  // One template, several surfaces (house wash shoots siding, stucco, brick and fences): the job's P.surface swaps
  // in that surface's default lines before P is built, so a fence reel doesn't open on "Green siding?". The stock
  // take was recorded for the template's own defaults; a surface's VO tweaks (keep / skip words) keep the voice
  // saying only what is true of that surface ("Low-pressure soft wash." without "Safe on siding"), so its defaults
  // are not "rewritten" lines and stay voiced (honestVo compares against the surface's defaults). An unknown or
  // missing surface leaves DEF as it is.
  const surface = (DEF, SURFACES, name) => {
    const S = SURFACES && name && Object.prototype.hasOwnProperty.call(SURFACES, name) ? SURFACES[name] : null;
    if (!S) return DEF;
    Object.keys(S).forEach(k => { if (k !== 'vo') DEF[k] = S[k]; });
    DEF.vo = (DEF.vo || []).map(l => l.field && S.vo && S.vo[l.field]
      ? Object.assign({}, l, S.vo[l.field]) : l);
    DEF.surface = name;
    return DEF;
  };
  // Seconds a viewer needs to read a line: 0.9 s + 0.28 s per word, at least 2.2 s.
  const readTime = text => Math.max(2.2, .9 + .28 * String(text).trim().split(/\s+/).length);
  // Text safe zones per output frame. 'reel' (9:16): clear of the IG/TikTok UI. 'feed' (4:5): the renderer
  // crops y 285..1635, so text keeps ~70 px inside that band. Sets --st/--sb for CSS, returns {t, b} in px.
  const FEED_Y0 = 285, FEED_Y1 = 1635;
  const safe = P => {
    const s = P.frame === 'feed' ? { t: FEED_Y0 + 70, b: 1920 - FEED_Y1 + 80 } : { t: 330, b: 600 };
    document.documentElement.style.setProperty('--st', s.t + 'px');
    document.documentElement.style.setProperty('--sb', s.b + 'px');
    return s;
  };
  const activity = (P, names) => names.map(n => {
    const a = (P.activity || {})[n];
    return a && a.profile && Object.assign([...a.profile], { still: !!a.still });
  });
  // close-up zoom z, scaled down when the renderer says a punch-in has nothing to show (P.closeScale: blank
  // clean surface on unaligned footage, or a low-res source that would turn to mush): a calm result hold instead
  const close = (P, z) => 1 + (z - 1) * (P.closeScale === undefined ? 1 : P.closeScale);
  // A zoomed full-bleed view never slices a crew member's head (run 63): the top of every person the renderer found in
  // that picture (P.crewAt[src], render space [x0, y0, x1, y1]) and in the crop's width stays HEADROOM inside the top
  // edge, or the crop's top sits on the picture's top when the head touches it. windowshd's after (the washer's cap at
  // the photo's top): the close view at fy .5, x1.21-1.26 cut him at the eyes for the whole result hold. Only moves fy
  // up, so a push pinned on a head keeps the head's top still while it zooms. Feet and legs may go; a head may not.
  const HEADROOM = .025;
  const headroom = (P, src, v) => {
    const boxes = ((P.crewAt || {})[src]) || [], z = v.zoom || 1;
    if (!boxes.length || z <= 1.0001) return v;
    const h = .5 / z, fx = v.fx === undefined ? .5 : v.fx, x0 = clamp(fx - h, 0, 1 - 2 * h), x1 = x0 + 2 * h;
    let fy = v.fy === undefined ? .5 : v.fy;
    for (const [bx0, by0, bx1] of boxes) {
      if (Math.min(bx1, x1) - Math.max(bx0, x0) < .3 * (bx1 - bx0)) continue;     // (mostly) outside this crop
      if (by0 - HEADROOM < clamp(fy - h, 0, 1 - 2 * h)) fy = Math.max(h, by0 - HEADROOM + h);
    }
    return fy === (v.fy === undefined ? .5 : v.fy) ? v : { ...v, fy: +fy.toFixed(4) };
  };
  // Unaligned reveal: the BEFORE/AFTER chips switch on the cut and the AFTER chip stays ~.7 s to be read, while the
  // result line is already rising — in the same top zone it covered "Same day." for ~.7 s (house wash, roof, deck,
  // windows). Both chips go to the zone the result line isn't in (they swap in place on the cut). Call at the end of
  // relayout(), after BIG_ZONE is known.
  const chipsAway = (P, ids) => {
    if (P.aligned) return;
    // same spot, so the swap reads as one chip flipping. From the stylesheet, not offsetLeft: the chips are
    // display:none at layout time, where offsetLeft is 0 — every unaligned reel put them flush on the frame's edge
    const lead = $(ids[0]), l = lead ? parseFloat(getComputedStyle(lead).left) : NaN;
    const x0 = Number.isFinite(l) && l > 0 ? l : 64;
    for (const id of ids) {
      const e = $(id); if (!e) continue;
      e.style.left = x0 + "px"; e.style.right = "auto";
      if (window.BIG_ZONE === 1) { e.style.bottom = "auto"; e.style.top = "var(--st)"; }
      else { e.style.top = "auto"; e.style.bottom = "var(--sb)"; }
    }
  };
  // Scrim follows the text (run 36). The scrim used to sit at full depth for the whole reel, deepened on pale ground
  // even with no text there: the real windows reveal kept 25 % of its brightness along the bottom 20 % (source 132
  // -> 32) with nothing written there, and a driveway's concrete — the cleaned surface itself — lives in the bottom
  // half. Now each half (top / bottom) is dark only around the text that sits in it, and gone elsewhere (run 51: a
  // floor of .3 "for the app's own UI" took 15 % off every reveal; IG and TikTok draw their own shade). Text on its own
  // plate or chip (background alpha >= .3) needs no scrim, nor do captions (their plate is a pseudo-element, captions.js:
  // counted as bare text, "Same morning." pulled the bottom scrim over the just-cleaned drive for the whole reveal —
  // 61 % of its brightness, darker than the dirty before); a result line on the after brings its own
  // plate too (.plated: the real roof's clean top half played at ~60 %); hooks and the process rail do. The depth changes on a cut when one falls within 1.2 s
  // of the text arriving / leaving (the picture changes there anyway, so the light change is invisible), otherwise
  // it eases in over 0.7 s before the text and out over 0.8 s after it. Gaps under 1.6 s stay dark (no pumping).
  // Templates call M.scrimAt(t) in seek(); the envelope is measured once per layout by seeking the timeline at 10 Hz.
  const SCRIM_FLOOR = 0, SCRIM_DT = .1;
  let scrimEnv = null, scrimBusy = false;
  const scrimNeed = () => {
    const need = { top: false, bottom: false }, memo = new Map(), sc = $('scrim');
    const vis = el => {
      if (!el || el === document.body || el === document.documentElement) return { o: 1, plate: false };
      if (memo.has(el)) return memo.get(el);
      const cs = getComputedStyle(el), up = vis(el.parentElement), bg = (cs.backgroundColor.match(/[\d.]+/g) || []).map(Number);
      const a = bg.length === 4 ? bg[3] : bg.length === 3 ? 1 : 0;
      const r = { o: cs.display === 'none' || cs.visibility === 'hidden' ? 0 : up.o * +cs.opacity, plate: up.plate || a >= .3 };
      memo.set(el, r); return r;
    };
    const mid = sc ? (sc.getBoundingClientRect().top + sc.getBoundingClientRect().bottom) / 2 : 960;
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), rg = document.createRange();
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (!n.textContent.trim() || !n.parentElement || (sc && sc.contains(n)) || n.parentElement.closest('.cap, .plated')) continue;
      const v = vis(n.parentElement);
      if (v.o < .05 || v.plate) continue;
      rg.selectNodeContents(n);
      for (const r of rg.getClientRects()) {
        if (r.width < 1 || r.bottom < 0 || r.top > 1920 || r.right < 0 || r.left > 1080) continue;
        const z = (r.top + r.bottom) / 2 < mid ? 'top' : 'bottom', y = need[z + 'Y'], x = need[z + 'X'];
        need[z] = true;
        need[z + 'Y'] = y ? [Math.min(y[0], r.top), Math.max(y[1], r.bottom)] : [r.top, r.bottom];
        need[z + 'X'] = x ? [Math.min(x[0], r.left), Math.max(x[1], r.right)] : [r.left, r.right];
      }
    }
    return need;
  };
  // per-zone list of [a, b] seconds where text needs the scrim, gaps < 1.6 s merged
  // ... unless the gap opens and closes on cuts at least .8 s apart (the before's recap between the process shots and
  // the result line): the light then changes with the picture, which isn't pumping
  const scrimSpans = (samples, cuts = []) => {
    const onCuts = (b, a) => {
      const out = cuts.find(c => c >= b - SCRIM_DT - 1e-6 && c <= b + 1.2), back = cuts.filter(c => c >= a - 1.2 && c <= a + 1e-6).pop();
      return out !== undefined && back !== undefined && back - out >= .8;
    };
    const out = {};
    for (const z of ['top', 'bottom']) {
      const sp = [];
      samples.forEach((s, i) => {
        if (!s[z]) return;
        const t = i * SCRIM_DT, last = sp[sp.length - 1];
        if (last && t - last[1] < 1.6 && !onCuts(last[1], t)) last[1] = t + SCRIM_DT; else sp.push([t, t + SCRIM_DT]);
      });
      // text last seen in the sample before a cut ends on that cut, not up to 0.1 s into the next shot
      for (const g of sp) { const c = cuts.find(c => c > g[1] - SCRIM_DT && c < g[1]); if (c !== undefined) g[1] = c - 1e-4; }
      out[z] = sp;
    }
    return out;
  };
  // depth 0..1 at t for one zone: 1 inside a span; changes on a nearby cut, else eased ramps
  const scrimDepth = (spans, t, cuts) => {
    let d = 0;
    for (const [a, b] of spans) {
      let k;
      if (t >= a && t <= b) k = 1;
      else if (t < a) {
        if (a <= SCRIM_DT) k = 1;
        else {
          const c = cuts.filter(c => c >= a - 1.2 && c <= a + 1e-6).pop();
          k = c !== undefined ? (t >= c - 1e-6 ? 1 : 0) : inOutSine((t - (a - .7)) / .7);
        }
      } else {
        const c = cuts.find(c => c >= b - SCRIM_DT - 1e-6 && c <= b + 1.2);   // samples are 0.1 s: a cut at the text's end counts
        k = c !== undefined ? (t < c - 1e-6 ? 1 : 0) : 1 - inOutSine((t - b - .15) / .8);
      }
      d = Math.max(d, k);
    }
    return d;
  };
  // cuts = META.cuts + every frame where the base footage changes (an unaligned before -> after zoom-through cut is
  // not in META.cuts, and the result line arrives right after it: its scrim should land on that cut, not ease in
  // over the freshly revealed after), found to the frame by bisection
  const baseSrc = () => { const L = ((window.__plan || {}).layers || [])[0]; return L ? String(L.src || L.color || '') : ''; };
  const scrimMeasure = () => {
    const dur = (window.META && META.duration) || 0, fps = (window.META && META.fps) || 30, samples = [], srcs = [];
    const cuts = ((window.META && META.cuts) || []).slice();
    scrimBusy = true;
    try {
      for (let i = 0; i * SCRIM_DT < dur; i++) { window.seek(i * SCRIM_DT); samples.push(scrimNeed()); srcs.push(baseSrc()); }
      for (let i = 1; i < srcs.length; i++) {
        if (srcs[i] === srcs[i - 1]) continue;
        let lo = Math.round((i - 1) * SCRIM_DT * fps), hi = Math.round(i * SCRIM_DT * fps);   // frames: lo old, hi new
        while (hi - lo > 1) { const m = (lo + hi) >> 1; window.seek(m / fps); if (baseSrc() === srcs[i - 1]) lo = m; else hi = m; }
        if (!cuts.some(c => Math.abs(c - hi / fps) < .05)) cuts.push(hi / fps);
      }
    } finally { scrimBusy = false; }
    cuts.sort((x, y) => x - y);
    // where each half's text sits over the whole reel: the dark band is drawn there (base.css .scrim), in the scrim's own px (the end
    // card brings its own backdrop)
    const el = $('scrim'), y0 = el.getBoundingClientRect().top, shown = samples.slice(0, Math.max(1, Math.floor((META.cuts || []).at(-1) / SCRIM_DT) || samples.length));
    // a half that never holds text keeps its little at the very edge, under the app's own UI, off the work in the middle
    // ... and across: the ellipse is centred on the words' own box (run 54). It sat at x 380 for left-aligned text; a hook
    // whose lines run to x 1000, or a line set right / centred, had its far end on the ellipse's fading edge
    const x0 = el.getBoundingClientRect().left;
    for (const [z, a, b, c, rx, idle] of [['top', '--t0', '--t1', '--tx', '--trx', [0, 200]], ['bottom', '--b0', '--b1', '--bx', '--brx', [1760, 1920]]]) {
      const ys = shown.map(s => s[z + 'Y']).filter(Boolean), xs = shown.map(s => s[z + 'X']).filter(Boolean);
      if (!ys.length) { el.style.setProperty(a, idle[0] + 'px'); el.style.setProperty(b, idle[1] + 'px');
                        el.style.removeProperty(c); el.style.removeProperty(rx); continue; }
      el.style.setProperty(a, Math.round(Math.min(...ys.map(y => y[0])) - y0) + 'px');
      el.style.setProperty(b, Math.round(Math.max(...ys.map(y => y[1])) - y0) + 'px');
      const l = Math.min(...xs.map(x => x[0])) - x0, r = Math.max(...xs.map(x => x[1])) - x0;
      const g = scrimAcross(l, r);
      el.style.setProperty(c, g.cx + 'px'); el.style.setProperty(rx, g.rx + 'px');
    }
    return { spans: scrimSpans(samples, cuts), cuts };
  };
  // the ellipse's centre and horizontal radius for words spanning l..r px: the line's ends + 40 px stay inside half the
  // radius (depth >= ~.8 of the core's); never narrower than the run-53 ellipse (1000 px), so the fall-off stays long
  const SCRIM_RX = 1000, SCRIM_CORE = .5;
  const scrimAcross = (l, r) => {
    const cx = Math.round(clamp((l + r) / 2, 300, 780));
    const rx = Math.round(Math.max(SCRIM_RX, (Math.max(cx - l, r - cx) + 40) / SCRIM_CORE));
    return { cx, rx };
  };
  const scrimAt = t => {
    const el = $('scrim');
    if (!el || scrimBusy || !window.META) return;
    if (!scrimEnv) { scrimEnv = scrimMeasure(); window.seek(t); return; }   // the measuring seeks moved the DOM: redo t
    const z = zn => SCRIM_FLOOR + (1 - SCRIM_FLOOR) * scrimDepth(scrimEnv.spans[zn], t, scrimEnv.cuts);
    el.style.setProperty('--zt', z('top').toFixed(3));
    el.style.setProperty('--zb', z('bottom').toFixed(3));
  };
  const scrimReset = () => { scrimEnv = null; };
  const scrimSpansNow = () => scrimEnv && { ...scrimEnv.spans, cuts: scrimEnv.cuts };
  return { scrimAcross, resultLine, capSpot, tightStack, regWipe, syncVo, stackHook, dropProcess, process, DETAIL_IN, detailAt, shotAt, sourcesFor, stack, STACK, stackChips, stackText, stackEnd, scrimAt, scrimReset, scrimSpansNow, SCRIM_FLOOR, scrimFit, honestVo, surface, peek, PEEK, chipsAway, safe, FEED_Y0, FEED_Y1, quietZone, plateSteps, PLATE_TAIL, PLATE_MIN, calmZone, focusAt, close, headroom, HEADROOM, peekX, peekCover, rinseLane, zoomThrough, activity, readTime, clamp, outCubic, outExpo, inOutCubic, inOutSine, prog, lerp, $, esc, words, riseWords, TEXT_OUT, leave, show };
})();
