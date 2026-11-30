// Reels used this month against the plan's allowance (lib/plan.ts). Behind sign-in.
import { NextResponse } from "next/server";
import { listJobs } from "@/lib/store";
import { usage, blocked, limitMessage } from "@/lib/plan";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const u = usage(await listJobs());
  return NextResponse.json({ ...u, blocked: blocked(u), message: blocked(u) ? limitMessage(u) : "" });
}
