"use client";
// Recent work strip: posters (before|after: a mid-reveal frame, or a made stacked pair); tap one to watch the reel.
import { useState } from "react";

export default function Work({ items }: { items: { id: string; title: string; v: number }[] }) {
  const [open, setOpen] = useState<{ id: string; v: number } | null>(null);
  return (
    <>
      <div className="q-strip">
        {items.map(j => (
          <button key={j.id} type="button" className="q-shot" onClick={() => setOpen(j)} aria-label={`Watch: ${j.title}`}>
            <img src={`/api/files/${j.id}/poster.jpg?v=${j.v}`} alt="" loading="lazy" />
            <span className="q-play" aria-hidden="true" />
          </button>
        ))}
      </div>
      {open && (
        <div className="q-watch" role="dialog" aria-label="Reel" onClick={() => setOpen(null)}>
          <video src={`/api/files/${open.id}/reel.mp4?v=${open.v}`} poster={`/api/files/${open.id}/poster.jpg?v=${open.v}`} autoPlay controls playsInline
            onClick={e => e.stopPropagation()} />
          <button type="button" className="cam-x q-close" onClick={() => setOpen(null)} aria-label="Close">✕</button>
        </div>
      )}
    </>
  );
}
