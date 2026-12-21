// Runs once when the web server starts (Next.js convention).
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") (await import("./lib/ready")).watchReady();
}
