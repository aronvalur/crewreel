import { getProfile } from "@/lib/store";
import { lookOf } from "@/lib/look";
import NewReel from "./form";

export const dynamic = "force-dynamic";

export default async function NewReelPage() {
  return <NewReel look={lookOf(await getProfile())} />;
}
