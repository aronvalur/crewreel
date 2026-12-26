// Process rail: one segment per action clip, the current segment fills with the clip, and the
// step number + name sit directly above (or below) the method plate as one column. Replaces the
// small detached "01 — WASH" corner label: the process section reads as chapters with a clock,
// and the screen keeps a designed element after the method plate has faded.
// Steps.mount(names, bounds) once (bounds = [[start, end], ...] per action clip);
// Steps.layout(plate, zone, S) inside relayout() while the plate is displayed (one zone for every step), or
// Steps.layoutSteps(plate, zones, S) for a zone per step (M.plateSteps); Steps.seek(t) every frame, and the plate's
// opacity times Steps.enter(t) (the column re-enters after a cut that moved it).
// Neighbouring shots with the same name are one step (two moments of one long take, M.process): one row, one segment.
window.Steps = (() => {
  let el, segs, rows, B = [], POS = [], Z = [], FIRST = [], plateEl = null;
  const mount = (names0, bounds) => {
    const names = [];
    B = []; FIRST = [];
    names0.forEach((n, i) => {
      if (i && n === names0[i - 1]) { B[B.length - 1] = [B[B.length - 1][0], bounds[i][1]]; return; }
      names.push(n); B.push(bounds[i].slice()); FIRST.push(i);
    });
    el = document.createElement('div');
    el.className = 'steps'; el.id = 'steps'; el.style.setProperty('--n', names.length);
    el.innerHTML = `<div class="st-bar">${names.map(() => '<i><b></b></i>').join('')}</div>
      <div class="st-rows">${names.map((n, i) =>
        `<div class="st-row"><span class="st-n">${String(i + 1).padStart(2, '0')}</span><span class="st-name">${M.esc(n)}</span></div>`).join('')}</div>`;
    document.body.appendChild(el);
    if (names.length < 2) el.querySelector('.st-n').style.display = 'none';   // one shot: a title and a clock, no "01" of one
    segs = [...el.querySelectorAll('.st-bar b')];
    rows = [...el.querySelectorAll('.st-row')];
  };
  // zone 0: rail at the top of the safe area, plate under it. zone 1: plate stays low, rail sits on top of it.
  const GAP = 22;
  const layout = (plate, zone, S) => {
    const d = el.style.display;
    el.style.display = 'block';
    el.querySelector('.st-bar').style.width = plate.offsetWidth + 'px';   // bar spans the plate: one column
    const rh = el.offsetHeight;
    el.style.display = d;
    if (zone === 0) {
      el.style.top = S.t + 'px';
      plate.style.bottom = 'auto'; plate.style.top = (S.t + rh + GAP) + 'px';
    } else {
      el.style.top = (1920 - S.b - plate.offsetHeight - GAP - rh) + 'px';
    }
    return rh;
  };
  // one layout per step, measured once; seek() puts the column where the current step wants it
  const layoutSteps = (plate, zones, S) => {
    plateEl = plate; Z = FIRST.map(i => zones[i]); POS = [];
    for (const z of Z) {
      plate.style.top = ''; plate.style.bottom = '';
      layout(plate, z, S);
      POS.push({ rail: el.style.top, top: plate.style.top, bottom: plate.style.bottom });
    }
    place(0);
  };
  const place = i => {
    const p = POS[i]; if (!p) return;
    el.style.top = p.rail; plateEl.style.top = p.top; plateEl.style.bottom = p.bottom;
  };
  const stepAt = t => { let i = 0; while (i < B.length - 1 && t >= B[i + 1][0]) i++; return i; };
  const ENTER = .4;
  // 1 except just after a cut that moved the column: then it rises back in with the new step
  const enter = t => {
    const i = stepAt(t);
    if (!i || Z[i] === undefined || Z[i] === Z[i - 1]) return 1;
    return M.outExpo((t - B[i][0]) / ENTER);
  };
  const seek = t => {
    const t0 = B[0][0], t1 = B[B.length - 1][1];
    const on = t >= t0 && t < t1;
    el.style.display = on ? 'block' : 'none';
    if (POS.length) place(stepAt(t));
    if (!on) return;
    // leaves like every other piece of text (run 61, real-bank probe): crisp, rising, gone on the section's last cut. It
    // used to sink 20 px over a .25 s sine fade (3-4 washed-out frames over the reveal's first frames, on every reel)
    M.show(el, M.outExpo((t - t0 - .1) / .5) * enter(t), 20, M.leave(t, t1));
    B.forEach(([a, b], i) => {
      segs[i].style.transform = `scaleX(${M.prog(t, a, b)})`;
      // name swaps on the cut: old one lifts out just before, new one rises in just after
      const k = i === 0 ? 1 : M.outExpo((t - a - .05) / .45);
      const o = i === B.length - 1 ? 1 : 1 - M.prog(t, b - .18, b);
      const vis = t >= (i === 0 ? -1 : a) && t < (i === B.length - 1 ? Infinity : b);
      rows[i].style.display = vis ? 'flex' : 'none';
      if (vis) { rows[i].style.opacity = k * o; rows[i].style.transform = `translateY(${(1 - k) * 26 - (1 - o) * 14}px)`; }
    });
  };
  return { mount, layout, layoutSteps, seek, enter, stepAt };
})();
