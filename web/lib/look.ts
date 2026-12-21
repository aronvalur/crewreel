// What a reel takes from the business profile (same rules as worker.build_params), for the words preview.
import type { Profile } from "./store";

export type Look = { business: string; initials: string; accent: string };

export function lookOf(p: Profile): Look {
  const business = p.business || "Your Business";
  return { business, initials: business.split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase() || "C", accent: p.accent || "#7FD1FF" };
}
