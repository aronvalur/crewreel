// Process rail: one segment per action clip, the current segment fills with the clip, and the
// step number + name sit directly above (or below) the method plate as one column. Replaces the
// small detached "01 — WASH" corner label: the process section reads as chapters with a clock,
// and the screen keeps a designed element after the method plate has faded.
// Steps.mount(names, bounds) once (bounds = [[start, end], ...] per action clip);
// Steps.layout(plate, zone, S) inside relayout() while the plate is displayed;
// Steps.seek(t) every frame.
window.Steps = (() => {
  let el, segs, rows, B = [];
  const mount = (names, bounds) => {
    B = bounds;
    el = document.createElement('div');
    el.className = 'steps'; el.id = 'steps'; el.style.setProperty('--n', names.length);
    el.innerHTML = `<div class="st-bar">${names.map(() => '<i><b></b></i>').join('')}</div>
      <div class="st-rows">${names.map((n, i) =>
        `<div class="st-row"><span class="st-n">${String(i + 1).padStart(2, '0')}</span><span class="st-name">${M.esc(n)}</span></div>`).join('')}</div>`;
    document.body.appendChild(el);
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
  const seek = t => {
    const t0 = B[0][0], t1 = B[B.length - 1][1];
    const on = t >= t0 && t < t1;
    el.style.display = on ? 'block' : 'none';
    if (!on) return;
    M.show(el, M.outExpo((t - t0 - .1) / .5) * (1 - M.inOutSine(M.prog(t, t1 - .25, t1))), 20);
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
  return { mount, layout, seek };
})();
