// Trial sign-ups from the public landing page (/start). One JSON file per sign-up under $CREWREEL_DATA/signups/.
// Until Stripe and accounts exist, a sign-up is a request for a trial: Aron sets the contractor up by hand.
// `src` keeps where the visitor came from (utm_* / fbclid from the ad link) so ad spend can be judged by sign-ups.
import { promises as fs } from "fs";
import path from "path";
import crypto from "crypto";
import { DATA } from "./store";

export const TRADES = ["Pressure washing", "Soft washing", "Window cleaning", "Roof cleaning", "A bit of everything"] as const;
export const PLANS = ["starter", "pro"] as const;
export type Plan = (typeof PLANS)[number];

export type Signup = {
  id: string;
  createdAt: string;
  name: string;
  business: string;
  email: string;
  phone: string;
  country: string;
  trade: string;
  plan: Plan;
  src: Record<string, string>;   // utm_source, utm_campaign, utm_content, fbclid, ...
};

const dir = () => path.join(DATA, "signups");
const ID = /^[0-9]{8}-[0-9a-f]{8}$/;
const SRC_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "ref"];

export type SignupInput = Record<string, unknown>;

export function cleanSignup(b: SignupInput): { signup?: Omit<Signup, "id" | "createdAt">; error?: string; spam?: boolean } {
  if (String(b.website || "")) return { spam: true };                    // honeypot
  const s = (v: unknown, max: number) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, max);
  const name = s(b.name, 60), business = s(b.business, 80), email = s(b.email, 120).toLowerCase();
  const phone = s(b.phone, 30), country = s(b.country, 60);
  const trade = (TRADES as readonly string[]).includes(String(b.trade)) ? String(b.trade) : "";
  const plan: Plan = (PLANS as readonly string[]).includes(String(b.plan)) ? (String(b.plan) as Plan) : "starter";
  if (!name) return { error: "Add your name." };
  if (!business) return { error: "Add your business name." };
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(email)) return { error: "Add an email we can send your login to." };
  const raw = (b.src && typeof b.src === "object" ? b.src : {}) as Record<string, unknown>;
  const src: Record<string, string> = {};
  for (const k of SRC_KEYS) { const v = s(raw[k], 200); if (v) src[k] = v; }
  return { signup: { name, business, email, phone, country, trade, plan, src } };
}

export async function saveSignup(x: Omit<Signup, "id" | "createdAt">): Promise<Signup> {
  const now = new Date();
  const su: Signup = { id: `${now.toISOString().slice(0, 10).replace(/-/g, "")}-${crypto.randomBytes(4).toString("hex")}`,
    createdAt: now.toISOString(), ...x };
  await fs.mkdir(dir(), { recursive: true });
  const file = path.join(dir(), `${su.id}.json`), tmp = `${file}.${process.pid}.tmp`;
  await fs.writeFile(tmp, JSON.stringify(su, null, 1));
  await fs.rename(tmp, file);
  return su;
}

export async function listSignups(): Promise<Signup[]> {
  let names: string[] = [];
  try { names = await fs.readdir(dir()); } catch { return []; }
  const out = await Promise.all(names.filter(n => n.endsWith(".json") && ID.test(n.slice(0, -5))).map(async n => {
    try { return JSON.parse(await fs.readFile(path.join(dir(), n), "utf8")) as Signup; } catch { return null; }
  }));
  return (out.filter(Boolean) as Signup[]).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}
