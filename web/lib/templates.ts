// Reel templates the contractor can pick, with the shots each one needs.
// Slot names match the footage names the renderer expects (render/render.py).

export type Slot = {
  name: string;
  label: string;
  hint: string;          // what to film, in crew language
  // process slots take a photo too (run 37): a past job's camera roll often has a mid-job photo but no clip; the
  // renderer frames it as a card that drifts (ingest Framer). Video stays the better shot: it moves and it carries
  // the spray's sound. The camera flow always films video.
  kind: "video" | "photo-or-video";
  optional?: boolean;    // process shots (run 37): a past job may only have a before and an after; the reel then
                         // goes hook -> reveal (render: noProcess). Filming them still makes the better reel.
  min?: number;          // seconds of video this slot needs (shorter clips play in slow motion)
};

export type Field = { name: string; label: string; placeholder: string; max: number; hint?: string };

// What was washed, for templates that shoot several surfaces (house wash: siding, stucco, brick, a fence). Each one
// swaps in its own opening line and method (the template's SURFACES table, same text: tests/test_surface.py), so a
// fence reel doesn't open on "Green siding?", and the stock voiceover still plays (trimmed to what's true).
export type Surface = { id: string; label: string; hook: string; method: string };

export type Template = {
  id: "driveway" | "house-wash" | "roof" | "windows" | "deck";
  title: string;
  length: string;
  blurb: string;
  slots: Slot[];
  fields: Field[];
  surfaces?: Surface[];  // first one is the default
};

export const TEMPLATES: Template[] = [
  {
    id: "driveway",
    title: "Driveway before / after",
    length: "13–15 s",
    blurb: "Hook over the dirty drive, the surface cleaner at work, then a split-screen reveal.",
    slots: [
      { name: "before", min: 3, label: "Before", kind: "photo-or-video",
        hint: "Stand at the end of the drive, phone upright, chest height. Hold still for 5 seconds." },
      { name: "action1", min: 5, optional: true, label: "Cleaning", kind: "photo-or-video",
        hint: "The surface cleaner or wand mid-pass, clean line in shot. 10 seconds or more: we use the best part. From 30 seconds, one clip can give the reel several cuts." },
      { name: "after", min: 3, label: "After", kind: "photo-or-video",
        hint: "Same spot as the before shot. Line it up, hold still for 5 seconds." },
    ],
    fields: [
      { name: "hook", label: "Opening line", placeholder: "Years of grime.\n*Gone* in one visit.", max: 60,
        hint: "Wrap one word in *stars* to colour it." },
      { name: "method", label: "How you cleaned it", placeholder: "Surface clean + soft rinse. An even finish, edge to edge.", max: 70 },
    ],
    surfaces: [
      { id: "driveway", label: "Driveway", hook: "Years of grime.\n*Gone* in one visit.", method: "Surface clean + soft rinse. An even finish, edge to edge." },
      { id: "patio", label: "Patio", hook: "Grimy patio?\n*One* visit.", method: "Surface clean + soft rinse. An even finish, edge to edge." },
      { id: "walkway", label: "Path / walkway", hook: "Grimy walkway?\n*One* visit.", method: "Surface clean + soft rinse. An even finish, edge to edge." },
      { id: "pooldeck", label: "Pool deck", hook: "Grimy pool deck?\n*One* visit.", method: "Surface clean + soft rinse. An even finish, edge to edge." },
    ],
  },
  {
    id: "house-wash",
    title: "House wash transformation",
    length: "17–20 s",
    blurb: "Green siding, three numbered steps, then a top-down rinse reveal and two close-ups.",
    slots: [
      { name: "before", min: 2.5, label: "Before", kind: "photo-or-video",
        hint: "Whole wall in frame, phone upright. Hold still for 5 seconds." },
      { name: "action1", min: 2.2, optional: true, label: "Step 1", kind: "photo-or-video", hint: "Applying the soft wash. 10 seconds or more: we use the best part. From 30 seconds, one clip can give the reel several cuts." },
      { name: "action2", min: 2.2, optional: true, label: "Step 2", kind: "photo-or-video", hint: "Rinsing. 10 seconds or more: we use the best part." },
      { name: "action3", min: 2.2, optional: true, label: "Step 3", kind: "photo-or-video", hint: "Detail work: windows, trim or gutters. 10 seconds or more: we use the best part." },
      { name: "after", min: 3.5, label: "After", kind: "photo-or-video",
        hint: "Same spot as the before shot. Hold still for 5 seconds." },
    ],
    fields: [
      { name: "hook", label: "Opening line", placeholder: "Green siding?\n*One* visit.", max: 40,
        hint: "Wrap one word in *stars* to colour it." },
      { name: "method", label: "How you cleaned it", placeholder: "Low-pressure soft wash. Safe on siding, tough on algae.", max: 70 },
      { name: "result", label: "Result line", placeholder: "Clean again.\nSame day.", max: 30 },
    ],
    surfaces: [
      { id: "siding", label: "Siding", hook: "Green siding?\n*One* visit.", method: "Low-pressure soft wash. Safe on siding, tough on algae." },
      { id: "stucco", label: "Stucco / render", hook: "Stained stucco?\n*One* visit.", method: "Low-pressure soft wash. Safe on stucco, tough on algae." },
      { id: "brick", label: "Brick", hook: "Stained brick?\n*One* visit.", method: "Low-pressure soft wash. Safe on brick, tough on algae." },
      { id: "fence", label: "Fence", hook: "Grimy fence?\n*One* visit.", method: "Low-pressure soft wash. Safe on fences, tough on algae." },
    ],
  },
  {
    id: "roof",
    title: "Roof soft wash",
    length: "16–18 s",
    blurb: "The streaked roof, the soft wash, then a ridge-to-gutter rinse reveal and a close-up.",
    slots: [
      { name: "before", min: 3, label: "Before", kind: "photo-or-video",
        hint: "From the street or a ladder, phone upright, ridge to gutter in frame. Hold still for 5 seconds." },
      { name: "action1", min: 2.7, optional: true, label: "Applying", kind: "photo-or-video", hint: "Spraying the soft wash on the roof. 10 seconds or more: we use the best part. From 30 seconds, one clip can give the reel several cuts." },
      { name: "action2", min: 2.7, optional: true, label: "Rinsing", kind: "photo-or-video", hint: "Rinsing down the slope. 10 seconds or more: we use the best part." },
      { name: "after", min: 3.5, label: "After", kind: "photo-or-video",
        hint: "Same spot as the before shot, ideally once it has dried. Hold still for 5 seconds." },
    ],
    fields: [
      { name: "hook", label: "Opening line", placeholder: "Black streaks?\nThat's *algae.*", max: 40,
        hint: "Wrap one word in *stars* to colour it." },
      { name: "method", label: "How you cleaned it", placeholder: "Soft wash, not pressure. Kills the algae, spares the shingles.", max: 70 },
      { name: "result", label: "Result line", placeholder: "Ridge to gutter.\nStreak-free.", max: 32 },
    ],
  },
  {
    id: "windows",
    title: "Window cleaning",
    length: "15–16 s",
    blurb: "The spotted glass, scrub and squeegee, then a squeegee-pull reveal and a close-up.",
    slots: [
      { name: "before", min: 3, label: "Before", kind: "photo-or-video",
        hint: "Straight at the window, phone upright, whole pane in frame. Hold still for 5 seconds." },
      { name: "action1", min: 2.5, optional: true, label: "Scrubbing", kind: "photo-or-video", hint: "Scrubbing the glass with the applicator. 10 seconds or more: we use the best part. From 30 seconds, one clip can give the reel several cuts." },
      { name: "action2", min: 2.5, optional: true, label: "Squeegee", kind: "photo-or-video", hint: "One clean squeegee pull across the glass. 10 seconds or more: we use the best part." },
      { name: "after", min: 3.5, label: "After", kind: "photo-or-video",
        hint: "Same spot as the before shot, once the glass is dry. Hold still for 5 seconds." },
    ],
    fields: [
      { name: "hook", label: "Opening line", placeholder: "Can't see out?\n*Now* you can.", max: 40,
        hint: "Wrap one word in *stars* to colour it." },
      { name: "method", label: "How you cleaned it", placeholder: "Hand scrub, then the squeegee.", max: 70 },
      { name: "result", label: "Result line", placeholder: "Crystal clear.", max: 32 },
    ],
  },
  {
    id: "deck",
    title: "Deck cleaning",
    length: "15–16 s",
    blurb: "The grey deck, the wash, then a board-by-board reveal and a close-up.",
    slots: [
      { name: "before", min: 3, label: "Before", kind: "photo-or-video",
        hint: "From the steps or a corner, phone upright, boards running across the frame. Hold still for 5 seconds." },
      { name: "action1", min: 2.5, optional: true, label: "Washing", kind: "photo-or-video", hint: "The wand or surface cleaner going along a board. 10 seconds or more: we use the best part. From 30 seconds, one clip can give the reel several cuts." },
      { name: "action2", min: 2.5, optional: true, label: "Rinse", kind: "photo-or-video", hint: "The rinse showing the wood colour (or your brightener going on, if you use one). 10 seconds or more: we use the best part." },
      { name: "after", min: 3.5, label: "After", kind: "photo-or-video",
        hint: "Same spot as the before shot, once the wood has dried a bit. Hold still for 5 seconds." },
    ],
    fields: [
      { name: "hook", label: "Opening line", placeholder: "Grey deck?\nIt's *not* old.", max: 40,
        hint: "Wrap one word in *stars* to colour it." },
      { name: "method", label: "How you cleaned it", placeholder: "Low-pressure wash, board by board.", max: 70 },
      { name: "result", label: "Result line", placeholder: "Back to\nthe real colour.", max: 32 },
    ],
  },
];

export const templateById = (id: string) => TEMPLATES.find(t => t.id === id);
