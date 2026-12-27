"""Before|after photo: one 4:3 still per job, for the Google Business post (Google shows post photos 4:3; the 9:16
poster lost ~60 % of its height to that crop and carried the reel's text) and for a plain feed photo.

Real footage only, the same frames the reel's proof uses:
  aligned   -> one view split down the middle (before left, after right), centred on the proof point: the same
               surface continues across the divider, like the reel's split reveal
  unaligned -> two side-by-side tiles, each on its own framing (the end card's proofBefore / proofAfter)
Chips (BEFORE / AFTER) in the end card's style (Inter Display SemiBold, tracked caps, dark frosted plate).
No logo, no CTA, no text beyond the chips: Google already shows the business name on the post.

make_feed: the same comparison as a 4:5 portrait photo (1080x1350, the tallest a Facebook / Instagram feed photo
shows), side by side like the 4:3: before left, after right, each tile the full height of the frame.
  aligned   -> one 4:5 view on the proof point, split down the middle (the 4:3's layout, taller)
  unaligned -> two 540x1350 tiles, each on its own framing, as wide as the visits' relative scale allows
  Run 28 stacked two landscape tiles instead (before above, after below): from upright phone footage each tile kept
  ~30 % of the shot and became an anonymous crop (bank chimney: a brick corner above, a brick face below; stucco:
  two textures). Side by side keeps ~70 % of each shot: the whole chimney, the path with the house beside it.
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 810                     # 4:3; native to the 1080-wide render space, so nothing is upscaled at zoom 1
DIV = 6                              # divider width, as the reel's (.divider / .pdiv)
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "_lib", "fonts",
                    "InterDisplay-SemiBold.otf")


HEADROOM = .025


def view(img, fx, fy, vw, vh, out_w, out_h, heads=None):
    """Crop a vw x vh pixel window centred near (fx, fy) (fractions of img), clamped inside img, resized to out.
    heads: person boxes in img ([x0, y0, x1, y1] fractions, render.py's P.crewAt): the window moves up so no head in
    its width is sliced by its top edge (motion.js M.headroom, run 63: a portrait windows pair's 4:3 photo cut the
    washer at the nose)."""
    h, w = img.shape[:2]
    s = min(1.0, w / vw, h / vh)                  # never ask for more than the frame holds: shrink, same aspect
    vw, vh = vw * s, vh * s
    x0 = min(max(fx * w - vw / 2, 0), w - vw)
    y0 = min(max(fy * h - vh / 2, 0), h - vh)
    for bx0, by0, bx1, by1 in heads or ():
        if min(bx1 * w, x0 + vw) - max(bx0 * w, x0) >= .3 * (bx1 - bx0) * w and (by0 - HEADROOM) * h < y0:
            y0 = max(0., (by0 - HEADROOM) * h)
    # sub-pixel window through an affine map: no rounding jitter between the two halves of an aligned split
    M = np.float32([[out_w / vw, 0, -x0 * out_w / vw], [0, out_h / vh, -y0 * out_h / vh]])
    interp = cv2.INTER_AREA if vw > out_w else cv2.INTER_LANCZOS4
    return cv2.warpAffine(img, M, (out_w, out_h), flags=interp, borderMode=cv2.BORDER_REFLECT)


def _chip(canvas, text, corner, pad=28, bottom=None, size=30):
    """Frosted plate + tracked caps, bottom-left ('b') or bottom-right ('a') — the reel's .ec-chip, a size up: in a
    still the chips carry the whole message, and Google Maps shows the photo ~390 pt wide (24 px type read ~9 pt)."""
    font = ImageFont.truetype(FONT, size)
    k = size / 30
    track = 5 * k
    widths = [font.getlength(c) for c in text]
    tw = sum(widths) + track * (len(text) - 1)
    asc, desc = font.getmetrics()
    px, py = 21 * k, 13 * k
    cw, ch = int(round(tw + 2 * px)), int(asc + 2 * py)
    H, W = canvas.shape[:2]
    x = pad if corner == "b" else W - pad - cw
    y = (H if bottom is None else bottom) - pad - ch
    # frosted: blur what's under the plate, then darken it to 55 % like rgba(12,14,16,.55)
    roi = canvas[y:y + ch, x:x + cw]
    frost = cv2.GaussianBlur(roi, (0, 0), 8)
    frost = (frost.astype(np.float32) * .45 + np.float32([16, 14, 12]) * .55)
    mask = np.zeros((ch, cw), np.uint8)
    r = int(round(11 * k))
    cv2.rectangle(mask, (r, 0), (cw - r - 1, ch - 1), 255, -1)
    cv2.rectangle(mask, (0, r), (cw - 1, ch - r - 1), 255, -1)
    for cx, cy in ((r, r), (cw - r - 1, r), (r, ch - r - 1), (cw - r - 1, ch - r - 1)):
        cv2.circle(mask, (cx, cy), r, 255, -1, lineType=cv2.LINE_AA)
    a = (mask.astype(np.float32) / 255)[..., None]
    canvas[y:y + ch, x:x + cw] = (roi * (1 - a) + frost * a).astype(np.uint8)
    # text in PIL (real OTF hinting + kerning per glyph), composited onto the plate
    im = Image.fromarray(cv2.cvtColor(canvas[y:y + ch, x:x + cw], cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    cx = px
    for c, cwid in zip(text, widths):
        d.text((cx, py), c, font=font, fill=(255, 255, 255))
        cx += cwid + track
    canvas[y:y + ch, x:x + cw] = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def _divider(canvas, x, horizontal=False):
    """White bar with a soft shadow either side (box-shadow 0 0 24px rgba(0,0,0,.35)); vertical at column x, or
    horizontal at row x."""
    shade = np.zeros(canvas.shape[:2], np.float32)
    bar = (slice(x - DIV // 2, x + DIV // 2), slice(None)) if horizontal else (slice(None), slice(x - DIV // 2, x + DIV // 2))
    shade[bar] = 1
    shade = cv2.GaussianBlur(shade, (0, 0), 10) * .35
    canvas[:] = (canvas.astype(np.float32) * (1 - shade[..., None])).astype(np.uint8)
    canvas[bar] = 255


def make(before, after, dest, aligned, proof=None, proof_before=None, proof_after=None, zoom=1.12, crew=None):
    """before / after: RGB frames (Clip.frame) in render space (1080x1920, warped + colour-matched when aligned;
    that space already carries the alignment's crop zoom, so the aligned split adds none).
    proof: {fx, fy} of the aligned proof point; proof_before / proof_after: {fx, fy, zoom} tile framings.
    Writes a 1080x810 JPEG and returns dest."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((H, W, 3), np.uint8)
    hw = W // 2
    if aligned:
        # one window, both visits: the divider lands on the proof point, the surface carries straight across
        p = proof or {"fx": .5, "fy": .5}
        vw = before.shape[1]
        b = view(before, p["fx"], p["fy"], vw, vw * H / W, W, H)
        a = view(after, p["fx"], p["fy"], vw, vw * H / W, W, H)
        canvas[:, :hw] = b[:, :hw]
        canvas[:, hw:] = a[:, hw:]
    else:
        # two framings can't share a divider: each tile shows its own whole-width view; the card zooms only keep
        # their ratio (as make_feed), so the wider visit shows its whole width (~84 % of the shot's height)
        pb, pa = (p or {"fx": .5, "fy": .5, "zoom": zoom} for p in (proof_before, proof_after))
        z0 = min(pb.get("zoom", zoom), pa.get("zoom", zoom))
        for img, p, x, n in ((before, pb, 0, "before"), (after, pa, hw, "after")):
            vw = img.shape[1] / (p.get("zoom", zoom) / z0)
            canvas[:, x:x + hw] = view(img, p["fx"], p["fy"], vw, vw * H / hw, hw, H, (crew or {}).get(n))
    _divider(canvas, hw)
    _chip(canvas, "BEFORE", "b")
    _chip(canvas, "AFTER", "a")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


FW, FH = 1080, 1350                  # 4:5 feed photo


def make_feed(before, after, dest, aligned, proof=None, proof_before=None, proof_after=None, zoom=1.12, crew=None):
    """4:5 side-by-side before|after (see the module doc). Same inputs as make(); writes a 1080x1350 JPEG."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((FH, FW, 3), np.uint8)
    hw = FW // 2
    if aligned:
        # one window, both visits: the divider lands on the proof point, the surface carries straight across
        p = proof or {"fx": .5, "fy": .5}
        vw = before.shape[1]
        b = view(before, p["fx"], p["fy"], vw, vw * FH / FW, FW, FH)
        a = view(after, p["fx"], p["fy"], vw, vw * FH / FW, FW, FH)
        canvas[:, :hw] = b[:, :hw]
        canvas[:, hw:] = a[:, hw:]
    else:
        # each visit on its own framing, as much of the shot as the tile holds. The card zooms only keep their
        # ratio (they match the two visits' scale when the crew stood closer for one): the wider one shows its
        # whole height, the other zooms in by the difference.
        pb, pa = (p or {"fx": .5, "fy": .5, "zoom": zoom} for p in (proof_before, proof_after))
        z0 = min(pb.get("zoom", zoom), pa.get("zoom", zoom))
        for img, p, x, n in ((before, pb, 0, "before"), (after, pa, hw, "after")):
            vh = img.shape[0] / (p.get("zoom", zoom) / z0)
            canvas[:, x:x + hw] = view(img, p["fx"], p["fy"], vh * hw / FH, vh, hw, FH, (crew or {}).get(n))
    _divider(canvas, hw)
    _chip(canvas, "BEFORE", "b")
    _chip(canvas, "AFTER", "a")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


PW, PH = 1080, 1920                  # 9:16 poster (the reels grid, the job page, the quote page's recent work)


def make_poster(before, after, dest, proof_before=None, proof_after=None, zoom=1.12, crew=None):
    """9:16 before|after poster for an unaligned job, stacked: before on top, after below, each half on its own
    framing (the card's), chips bottom-left of each half. An aligned job's poster is the reel's own half-clean
    split frame; an unaligned reel has no frame with both visits (it cuts), so its poster was the after alone —
    the quote page's "recent work" showed homeowners a clean wall with nothing to compare it to."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((PH, PW, 3), np.uint8)
    hh = PH // 2
    pb, pa = (p or {"fx": .5, "fy": .5, "zoom": zoom} for p in (proof_before, proof_after))
    z0 = min(pb.get("zoom", zoom), pa.get("zoom", zoom))
    for img, p, y, n in ((before, pb, 0, "before"), (after, pa, hh, "after")):
        vw = img.shape[1] / (p.get("zoom", zoom) / z0)
        canvas[y:y + hh] = view(img, p["fx"], p["fy"], vw, vw * hh / PW, PW, hh, (crew or {}).get(n))
    _divider(canvas, hh, horizontal=True)
    _chip(canvas, "BEFORE", "b", pad=44, bottom=hh - DIV // 2, size=46)   # a grid thumbnail is ~1/8 of this
    _chip(canvas, "AFTER", "b", pad=44, size=46)
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


# ---------- stacked reels (run 37): landscape before/after, from the native-aspect originals ----------
# When the reel stacks its before/after (render: params["stacked"]), the 9:16 render-space frames are slices of a
# landscape picture blown up 3-5x; these photos read the wide originals instead. The 4:5 goes back to stacked
# tiles: run 28 dropped them for upright phone footage (each tile kept ~30 % of a portrait shot), but a landscape
# shot fits a 1080x672 tile almost whole (bank roof: ~100 % of the width, the whole roof + chimney). The 4:3 keeps
# its side-by-side layout, each tile centred where the reel's 9:16 window sat (fx), now at ~1.6x instead of ~4x.

def _wide_view(img, fx, fy, out_w, out_h):
    """The largest out-aspect window of img around (fx, fy) (cover), resized to out."""
    h, w = img.shape[:2]
    return view(img, fx, fy, w, w * out_h / out_w, out_w, out_h)


def make_wide(before, after, dest, fx_before=.5, fx_after=.5, one_view=False, mid=(.5, .5)):
    """4:3 side-by-side from wide RGB originals; writes a 1080x810 JPEG. one_view: the two are registered (the reel
    cleans them in place) -> one picture split down the middle, the surface carrying straight across the divider, its slack given to `mid` (where the dirt was)."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((H, W, 3), np.uint8)
    hw = W // 2
    if one_view:
        canvas[:, :hw] = _wide_view(before, *mid, W, H)[:, :hw]
        canvas[:, hw:] = _wide_view(after, *mid, W, H)[:, hw:]
    for img, fx, x in () if one_view else ((before, fx_before, 0), (after, fx_after, hw)):
        canvas[:, x:x + hw] = _wide_view(img, fx, .5, hw, H)
    _divider(canvas, hw)
    _chip(canvas, "BEFORE", "b")
    _chip(canvas, "AFTER", "a")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


def make_feed_wide(before, after, dest, mid=(.5, .5)):
    """4:5 stacked from wide RGB originals: before above, after below, each 1080 x 672; writes a 1080x1350 JPEG."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((FH, FW, 3), np.uint8)
    hh = FH // 2
    for img, y in ((before, 0), (after, hh)):
        canvas[y:y + hh] = _wide_view(img, *mid, FW, hh)
    _divider(canvas, hh, horizontal=True)
    _chip(canvas, "BEFORE", "b", bottom=hh - DIV // 2)
    _chip(canvas, "AFTER", "b")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest
