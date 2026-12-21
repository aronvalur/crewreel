// Resumable clip upload from the phone. Job sites have bad signal: a 300 MB 4K clip must survive the
// connection dropping. The clip goes up in 8 MB chunks (PUT ?offset=&total=); after any failure the
// server is asked how much it has (GET) and the next chunk continues from there, with backoff and a
// wait for the phone to come back online. Nothing already sent is ever sent twice.
export const CHUNK = 8 * 1024 * 1024;
const WAITS = [1, 2, 4, 8, 15, 15, 15, 15];   // seconds between attempts (~75 s of patience per chunk)

export class UploadError extends Error {
  constructor(msg: string, public fatal = false) { super(msg); }
}

function putChunk(url: string, body: Blob, onProgress: (n: number) => void) {
  return new Promise<{ received: number; done: boolean }>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.upload.onprogress = ev => onProgress(ev.loaded);   // XHR, not fetch: fetch has no upload progress
    xhr.onload = () => {
      let b: { error?: string; received?: number; done?: boolean } = {};
      try { b = JSON.parse(xhr.responseText); } catch { /* not JSON */ }
      if (xhr.status < 300) return resolve({ received: b.received ?? 0, done: !!b.done });
      // 4xx other than "out of step"/"interrupted" won't get better by retrying (expired, wrong type, too big)
      const fatal = [401, 404, 413].includes(xhr.status) || (xhr.status === 400 && b.error !== "Upload interrupted. Try again.");
      reject(new UploadError(b.error || "Upload failed. Try again.", fatal));
    };
    xhr.onerror = xhr.ontimeout = () => reject(new UploadError("Connection dropped."));
    xhr.send(body);
  });
}

async function received(base: string): Promise<{ received: number; done: boolean }> {
  const r = await fetch(base, { cache: "no-store" });
  const b = await r.json().catch(() => ({}));
  if (!r.ok) throw new UploadError(b.error || "Upload failed. Try again.", [401, 404].includes(r.status));
  return { received: b.received || 0, done: !!b.done };
}

const sleep = (s: number) => new Promise(r => setTimeout(r, s * 1000));
const online = () => typeof navigator === "undefined" || navigator.onLine !== false
  ? Promise.resolve()
  : new Promise<void>(r => window.addEventListener("online", () => r(), { once: true }));

// Sends several shots one after the other; onProgress(0..1) over all of them.
export async function sendAll(id: string, shots: { slot: string; file: File }[], onProgress: (p: number) => void,
                              onNote?: (s: string) => void) {
  const total = shots.reduce((n, t) => n + t.file.size, 0) || 1;
  let done = 0;
  for (const t of shots) {
    await sendClip(id, t.slot, t.file, n => onProgress((done + n) / total), onNote);
    done += t.file.size;
  }
}

// Sends `file` as shot `slot` of draft `id`. onProgress(bytesOnServer + bytesInFlight).
// onNote(text | "") tells the crew what's happening when the signal drops.
export async function sendClip(id: string, slot: string, file: File, onProgress: (n: number) => void,
                               onNote: (s: string) => void = () => {}, chunk = CHUNK) {
  const base = `/api/drafts/${id}/${slot}?name=${encodeURIComponent(file.name)}`;
  let at = 0;
  // resuming a send that was cut off earlier (same draft): pick up where the server is
  try {
    const r = await received(base);
    if (r.done && r.received === file.size) { onProgress(file.size); return; }
    if (!r.done && r.received < file.size) at = r.received;
  } catch (e) { if ((e as UploadError).fatal) throw e; }
  let tries = 0;
  while (at < file.size) {
    try {
      const end = Math.min(file.size, at + chunk);
      const r = await putChunk(`${base}&offset=${at}&total=${file.size}`, file.slice(at, end), n => onProgress(at + n));
      at = r.done ? file.size : r.received;
      tries = 0;
      onNote("");
    } catch (e) {
      if ((e as UploadError).fatal || tries >= WAITS.length) throw e;
      onNote("Signal dropped. Keeping what's sent and retrying…");
      await online();
      await sleep(WAITS[tries++]);
      try {
        const r = await received(base);
        if (r.done) break;                       // the last chunk did land; only the reply was lost
        at = Math.min(r.received, file.size - 1);
      } catch (e2) { if ((e2 as UploadError).fatal) throw e2; }
      onProgress(at);
    }
  }
  onProgress(file.size);
}
