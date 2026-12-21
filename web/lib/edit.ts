// Changing a reel after seeing it: other words, or another shot, without sending the rest of the clips again.
// Free, because a typo shouldn't cost one of the month's reels; capped, because swapping everything is a new reel.
import type { Job } from "./store";
import type { Template } from "./templates";

export const MAX_EDITS = 5;
export const editsLeft = (j: Job) => Math.max(0, MAX_EDITS - (j.edits || 0));
// a job that failed can always be fixed: nobody got a reel out of it
export const canEdit = (j: Job) => (j.status === "done" && editsLeft(j) > 0) || j.status === "failed";

// The words + surface a form sent, cleaned to what the template knows (new job and edit alike).
export function cleanParams(tpl: Template, fields: Record<string, unknown>, surface: unknown) {
  const params: Record<string, string> = {};
  for (const fld of tpl.fields) {
    const v = String(fields[fld.name] || "").replace(/\r\n/g, "\n").trim().slice(0, fld.max);
    if (v) params[fld.name] = v;
  }
  if (tpl.surfaces?.some(s => s.id === surface)) params.surface = String(surface);
  return params;
}
