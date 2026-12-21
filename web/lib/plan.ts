// Plans and monthly reel allowance (the landing page sells Starter 8 / Pro 25 reels a month).
// One deployment = one business for now, so the plan comes from the environment (set when a trial is set up):
//   CREWREEL_PLAN=starter|pro          default starter (trials get Starter's allowance)
//   CREWREEL_ENFORCE_LIMITS=1          refuse new reels past the allowance (switch on with Stripe)
// Without enforcement the app still shows usage, so nobody is surprised the day it's switched on.
// A reel counts when it's queued; a job that never rendered doesn't (not the contractor's fault), and changing a
// finished reel (lib/edit.ts) is still the same reel.
// Months are calendar months in UTC.
import { hasReel, type Job } from "./store";

export const PLANS = {
  starter: { name: "Starter", reels: 8, price: 49 },
  pro: { name: "Pro", reels: 25, price: 99 },
} as const;
export type PlanId = keyof typeof PLANS;

export type Usage = { plan: PlanId; name: string; used: number; limit: number; left: number; enforced: boolean; resets: string };

export function planId(): PlanId {
  return process.env.CREWREEL_PLAN === "pro" ? "pro" : "starter";
}

export function usage(jobs: Job[], now = new Date()): Usage {
  const y = now.getUTCFullYear(), m = now.getUTCMonth();
  const start = Date.UTC(y, m, 1), next = Date.UTC(y, m + 1, 1);
  const used = jobs.filter(j => {
    if (!["queued", "rendering"].includes(j.status) && !hasReel(j)) return false;
    const t = Date.parse(j.createdAt);
    return t >= start && t < next;
  }).length;
  const plan = planId(), limit = PLANS[plan].reels;
  return { plan, name: PLANS[plan].name, used, limit, left: Math.max(0, limit - used),
    enforced: process.env.CREWREEL_ENFORCE_LIMITS === "1", resets: new Date(next).toISOString() };
}

export const blocked = (u: Usage) => u.enforced && u.left <= 0;

export function limitMessage(u: Usage) {
  const when = new Date(u.resets).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
  return u.plan === "starter"
    ? `You've made all ${u.limit} reels on Starter this month. More from ${when}, or ask us to move you to Pro (${PLANS.pro.reels} a month).`
    : `You've made all ${u.limit} reels on Pro this month. More from ${when}.`;
}
