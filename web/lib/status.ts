import type { Job } from "./store";
import { groupHints } from "./hints";

export function statusText(j: Job) {
  if (j.status === "queued") return "Waiting to render";
  if (j.status === "rendering") return j.stage || "Rendering";
  if (j.status === "failed") return (j.version ? "New version failed" : "Render failed");
  const n = groupHints(j.hints, []).length;          // one per distinct tip, as the job page shows them
  return n ? `Ready · ${n} tip${n > 1 ? "s" : ""} for next time` : "Ready";
}
