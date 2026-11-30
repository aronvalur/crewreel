// Public: the landing page's trial form posts here. Never returns stored sign-ups.
import { NextResponse } from "next/server";
import { cleanSignup, saveSignup } from "@/lib/signups";

export const runtime = "nodejs";

export async function POST(req: Request) {
  let body: Record<string, unknown>;
  try { body = await req.json(); } catch { return NextResponse.json({ error: "Something went wrong. Try again." }, { status: 400 }); }
  const { signup, error, spam } = cleanSignup(body);
  if (spam) return NextResponse.json({ ok: true }, { status: 201 });
  if (error || !signup) return NextResponse.json({ error }, { status: 400 });
  await saveSignup(signup);
  return NextResponse.json({ ok: true }, { status: 201 });
}
