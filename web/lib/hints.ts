// Re-shoot hints on the job page ("For next time"). Ingest warns per clip, so one cause (an old phone filming at
// 720p) came back as five identical cards. Group by message, name the clips in filming order, and put the tip
// that changes the reel most (film the after lined up -> split-screen reveal) first.
import type { Hint } from "./store";

const FIRST = ["not_lined_up", "dark_after"];

export function groupHints(hints: Record<string, Hint[]> | undefined, slots: { name: string; label: string }[]) {
  const order = (s: string) => { const i = slots.findIndex(x => x.name === s); return i < 0 ? 99 : i; };
  const label = (s: string) => slots.find(x => x.name === s)?.label || s;
  const groups: { code: string; message: string; slots: string[] }[] = [];
  Object.keys(hints || {}).sort((a, b) => order(a) - order(b)).forEach(slot => {
    (hints![slot] || []).forEach(h => {
      const g = groups.find(x => x.message === h.message);
      if (g) { if (!g.slots.includes(slot)) g.slots.push(slot); }
      else groups.push({ code: h.code, message: h.message, slots: [slot] });
    });
  });
  const rank = (c: string) => { const i = FIRST.indexOf(c); return i < 0 ? FIRST.length : i; };
  return groups
    .map((g, i) => ({ ...g, i }))
    .sort((a, b) => rank(a.code) - rank(b.code) || a.i - b.i)
    .map(g => ({
      code: g.code, message: g.message,
      who: g.slots.length === slots.length && slots.length > 1 ? "Every shot" : list(g.slots.map(label)),
    }));
}

function list(xs: string[]) {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}
