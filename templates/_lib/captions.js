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
  // render/focus.py). Dark ground: none (the text-shadow is enough). Pale concrete / sunlit siding / sky: a plate
  // behind the words, up to .6, so white + accent words never read grey-on-grey; never fainter than .35 (a ghost box). Brightest clip counts (the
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
    return k < .1 ? 0 : CAPA_MIN + (CAPA - CAPA_MIN) * k;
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
      if (rel < -0.05 || rel > L.dur + 0.35) return;
      if (!cache.has(li)) cache.set(li, chunks(L.words));
      const cs = cache.get(li);
      let ci = cs.findIndex(c => rel < c[c.length - 1].t1 + 0.05);
      if (ci < 0) ci = cs.length - 1;
      const c = cs[ci];
      const fadeIn = M.clamp((rel - c[0].t0 + 0.05) / 0.1), fadeOut = 1 - M.clamp((rel - L.dur - 0.2) / 0.15);
      root.innerHTML = '<span class="cap-in">' + c.map(w => `<span class="w${rel >= w.t0 && rel < w.t1 + 0.08 ? ' on' : ''}">${M.esc(w.w.replace(/[.,;:]$/, ''))}</span>`).join(' ') + '</span>';
      root.style.display = 'block';
      // card reels: on the dark backdrop above / between the cards, never over the clean surface
      const mid = M.capSpot(window.PARAMS || {});
      if (mid !== null) Object.assign(root.style, { bottom: 'auto', top: Math.round(mid - root.offsetHeight / 2) + 'px' });
      root.style.setProperty('--capa', mid !== null ? 0 : backdrop(root.offsetTop, root.offsetTop + root.offsetHeight).toFixed(3));
      root.style.opacity = Math.min(fadeIn, fadeOut);
      root.style.transform = `translateY(${(1 - M.outExpo(fadeIn)) * 18}px)`;
    });
  };
  return { mount, seek, backdrop, LIGHT_LO, LIGHT_HI, CAPA };
})();
