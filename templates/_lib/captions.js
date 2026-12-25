// Word-timed captions for VO lines that no on-screen text already carries.
// Timing comes from the VO audio itself (render/audio.py: take_timing -> PARAMS.voTiming).
// Captions.mount(); Captions.seek(t, P.voTiming, P.vo)  (line i is captioned when P.vo[i].caption)
window.Captions = (() => {
  let root, cache = new Map();
  const CHUNK = 18;                                  // max chars on screen: short chunks read at a glance
  const chunks = words => {
    const out = []; let cur = [];
    words.forEach((w, i) => {
      const len = cur.reduce((n, x) => n + x.w.length + 1, 0) + w.w.length;
      if (cur.length && len > CHUNK) { out.push(cur); cur = []; }
      cur.push({ ...w, i });
      if (/[.,!?;:]$/.test(w.w)) { out.push(cur); cur = []; }
    });
    if (cur.length) out.push(cur);
    return out;
  };
  // Backdrop strength under a caption from the ground it sits on (P.light: per clip, per band, 85th-pct luma from
  // render/focus.py). Always a plate behind the words (no scrim comes up for a caption, motion.js scrimNeed): .35 on dark
  // ground (fainter is a ghost box) up to .6 on pale concrete / sunlit siding / sky. Brightest clip counts (the
  // caption can span a cut). Layout read only while the caption is visible.
  const LIGHT_LO = .45, LIGHT_HI = .75, CAPA = .6, CAPA_MIN = .35;
  const backdrop = (y0, y1) => {
    const light = (window.PARAMS || {}).light || {};
    let L = 0;
    Object.values(light).forEach(p => {
      const bh = 1920 / p.length;
      p.forEach((v, i) => { if ((i + 1) * bh > y0 - 30 && i * bh < y1 + 30) L = Math.max(L, v); });
    });
    const k = M.clamp((L - LIGHT_LO) / (LIGHT_HI - LIGHT_LO));
    return CAPA_MIN + (CAPA - CAPA_MIN) * k;
  };
  // when line L's caption is gone (absolute seconds): .35 s after the line, or on the first cut after its last word
  const TAIL = 0.35;
  const tailEnd = L => {
    const last = L.words.length ? L.at + L.words[L.words.length - 1].t1 : L.at;
    const cut = ((window.META || {}).cuts || []).filter(c => c > last + M.TEXT_OUT.outDur && c < L.at + L.dur + TAIL);
    return cut.length ? Math.min(...cut) : L.at + L.dur + TAIL;
  };
  const mount = () => {
    root = document.createElement('div');
    root.className = 'cap'; root.id = 'cap';
    document.body.appendChild(root);
  };
  const seek = (t, timing, lines) => {
    root.style.display = 'none';
    if (!timing || !lines) return;
    timing.forEach((L, li) => {
      if (!lines[li] || !lines[li].caption || !L.words.length) return;
      const rel = t - L.at;
      if (rel < -0.05 || rel > L.dur + TAIL) return;
      if (!cache.has(li)) cache.set(li, chunks(L.words));
      const cs = cache.get(li);
      let ci = cs.findIndex(c => rel < c[c.length - 1].t1 + 0.05);
      if (ci < 0) ci = cs.length - 1;
      const c = cs[ci];
      // In like the reel's other text (outExpo, rising 18 px; was a linear 0.1 s fade); out like it too (run 58): crisp
      // until the last M.TEXT_OUT.outDur, rising as it goes (was a linear 0.15 s fade: 3-4 washed-out frames). It ends
      // on a cut that falls in its tail (the voice is done by then), so a caption never rides into the next shot.
      const fadeIn = M.outExpo(M.clamp((rel - c[0].t0 + 0.05) / 0.3));
      const end = tailEnd(L);
      const q = M.prog(t, end - M.TEXT_OUT.outDur, end), fadeOut = 1 - q * q;
      if (t >= end) return;
      root.innerHTML = '<span class="cap-in">' + c.map(w => `<span class="w${rel >= w.t0 && rel < w.t1 + 0.08 ? ' on' : ''}">${M.esc(w.w.replace(/[.,;:]$/, ''))}</span>`).join(' ') + '</span>';
      root.style.display = 'block';
      // card reels: on the dark backdrop above / between the cards, never over the clean surface
      const mid = M.capSpot(window.PARAMS || {});
      if (mid !== null) Object.assign(root.style, { bottom: 'auto', top: Math.round(mid - root.offsetHeight / 2) + 'px' });
      root.style.setProperty('--capa', mid !== null ? 0 : backdrop(root.offsetTop, root.offsetTop + root.offsetHeight).toFixed(3));
      root.style.opacity = Math.min(fadeIn, fadeOut);
      root.style.transform = `translateY(${(1 - fadeIn) * 18 - q * M.TEXT_OUT.outRise}px)`;
    });
  };
  return { mount, seek, backdrop, tailEnd, TAIL, LIGHT_LO, LIGHT_HI, CAPA };
})();
