"use client";
import type { Template } from "@/lib/templates";

// The words of a reel: what was washed + the template's lines. Blank = the suggestion (which the voiceover reads).
export default function Words({ tpl, text, onText, surfaceId, onSurface }: {
  tpl: Template; text: Record<string, string>; onText: (t: Record<string, string>) => void;
  surfaceId?: string; onSurface: (id: string) => void;
}) {
  const surface = tpl.surfaces?.find(s => s.id === surfaceId) || tpl.surfaces?.[0];
  return (
    <>
      {tpl.surfaces && (
        <label className="field"><span>What did you wash?</span>
          <select value={surface?.id} onChange={e => onSurface(e.target.value)}>
            {tpl.surfaces.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
          <small>Sets the suggested opening line and method below.</small>
        </label>
      )}
      {tpl.fields.map(f => (
        <label key={tpl.id + f.name} className="field"><span>{f.label}</span>
          <textarea rows={2} maxLength={f.max} name={f.name}
            placeholder={surface && (f.name === "hook" || f.name === "method") ? surface[f.name] : f.placeholder}
            value={text[f.name] || ""} onChange={e => onText({ ...text, [f.name]: e.target.value })} />
          {f.hint && <small>{f.hint}</small>}
        </label>
      ))}
    </>
  );
}
