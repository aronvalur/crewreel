"""Before|after photo: one 4:3 still per job, for the Google Business post (Google shows post photos 4:3; the 9:16
poster lost ~60 % of its height to that crop and carried the reel's text) and for a plain feed photo.

Real footage only, the same frames the reel's proof uses:
  aligned   -> one view split down the middle (before left, after right), centred on the proof point: the same
               surface continues across the divider, like the reel's split reveal
  unaligned -> two side-by-side tiles, each on its own framing (the end card's proofBefore / proofAfter)
Chips (BEFORE / AFTER) in the end card's style (Inter Display SemiBold, tracked caps, dark frosted plate).
No logo, no CTA, no text beyond the chips: Google already shows the business name on the post.

make_feed: the same comparison as a 4:5 portrait photo (1080x1350, the tallest a Facebook / Instagram feed photo
shows), stacked: before on top, after below, so each visit gets the full width of a phone screen.
  aligned   -> the same landscape window on the proof point in both halves (the visits are registered, so the two
               halves frame exactly the same piece of surface). Not one view split across the middle: on a
               wall that put the clean-up above the divider and the lattice / lawn below it (bank siding)
  unaligned -> two landscape tiles, each on its own framing
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 810                     # 4:3; native to the 1080-wide render space, so nothing is upscaled at zoom 1
DIV = 6                              # divider width, as the reel's (.divider / .pdiv)
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "_lib", "fonts",
                    "InterDisplay-SemiBold.otf")


def view(img, fx, fy, vw, vh, out_w, out_h):
    """Crop a vw x vh pixel window centred near (fx, fy) (fractions of img), clamped inside img, resized to out."""
    h, w = img.shape[:2]
    s = min(1.0, w / vw, h / vh)                  # never ask for more than the frame holds: shrink, same aspect
    vw, vh = vw * s, vh * s
    x0 = min(max(fx * w - vw / 2, 0), w - vw)
    y0 = min(max(fy * h - vh / 2, 0), h - vh)
    # sub-pixel window through an affine map: no rounding jitter between the two halves of an aligned split
    M = np.float32([[out_w / vw, 0, -x0 * out_w / vw], [0, out_h / vh, -y0 * out_h / vh]])
    interp = cv2.INTER_AREA if vw > out_w else cv2.INTER_LANCZOS4
    return cv2.warpAffine(img, M, (out_w, out_h), flags=interp, borderMode=cv2.BORDER_REFLECT)


def _chip(canvas, text, corner, pad=28, bottom=None):
    """Frosted plate + tracked caps, bottom-left ('b') or bottom-right ('a') — the reel's .ec-chip, a size up: in a
    still the chips carry the whole message, and Google Maps shows the photo ~390 pt wide (24 px type read ~9 pt)."""
    font = ImageFont.truetype(FONT, 30)
    track = 5
    widths = [font.getlength(c) for c in text]
    tw = sum(widths) + track * (len(text) - 1)
    asc, desc = font.getmetrics()
    cw, ch = int(round(tw + 2 * 21)), int(asc + 2 * 13)
    H, W = canvas.shape[:2]
    x = pad if corner == "b" else W - pad - cw
    y = (H if bottom is None else bottom) - pad - ch
    # frosted: blur what's under the plate, then darken it to 55 % like rgba(12,14,16,.55)
    roi = canvas[y:y + ch, x:x + cw]
    frost = cv2.GaussianBlur(roi, (0, 0), 8)
    frost = (frost.astype(np.float32) * .45 + np.float32([16, 14, 12]) * .55)
    mask = np.zeros((ch, cw), np.uint8)
    r = 11
    cv2.rectangle(mask, (r, 0), (cw - r - 1, ch - 1), 255, -1)
    cv2.rectangle(mask, (0, r), (cw - 1, ch - r - 1), 255, -1)
    for cx, cy in ((r, r), (cw - r - 1, r), (r, ch - r - 1), (cw - r - 1, ch - r - 1)):
        cv2.circle(mask, (cx, cy), r, 255, -1, lineType=cv2.LINE_AA)
    a = (mask.astype(np.float32) / 255)[..., None]
    canvas[y:y + ch, x:x + cw] = (roi * (1 - a) + frost * a).astype(np.uint8)
    # text in PIL (real OTF hinting + kerning per glyph), composited onto the plate
    im = Image.fromarray(cv2.cvtColor(canvas[y:y + ch, x:x + cw], cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    cx = 21.0
    for c, cwid in zip(text, widths):
        d.text((cx, 13), c, font=font, fill=(255, 255, 255))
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


def make(before, after, dest, aligned, proof=None, proof_before=None, proof_after=None, zoom=1.12):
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
        # two framings can't share a divider: each tile shows its own whole-width view at its card zoom
        for img, p, x in ((before, proof_before, 0), (after, proof_after, hw)):
            p = p or {"fx": .5, "fy": .5, "zoom": zoom}
            vw = img.shape[1] / p.get("zoom", zoom)
            canvas[:, x:x + hw] = view(img, p["fx"], p["fy"], vw, vw * H / hw, hw, H)
    _divider(canvas, hw)
    _chip(canvas, "BEFORE", "b")
    _chip(canvas, "AFTER", "a")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


FW, FH = 1080, 1350                  # 4:5 feed photo


def make_feed(before, after, dest, aligned, proof=None, proof_before=None, proof_after=None, zoom=1.12):
    """4:5 stacked before|after (see the module doc). Same inputs as make(); writes a 1080x1350 JPEG."""
    before, after = (cv2.cvtColor(np.ascontiguousarray(x), cv2.COLOR_RGB2BGR) for x in (before, after))
    canvas = np.zeros((FH, FW, 3), np.uint8)
    hh = FH // 2
    if aligned:
        # one window, both visits: each half shows the same piece of surface around the proof point
        p = proof or {"fx": .5, "fy": .5}
        vw = before.shape[1]
        for img, y in ((before, 0), (after, hh)):
            canvas[y:y + hh] = view(img, p["fx"], p["fy"], vw, vw * hh / FW, FW, hh)
    else:
        # two landscape tiles, each on its own framing at its card zoom (matched scale when the visits share one)
        for img, p, y in ((before, proof_before, 0), (after, proof_after, hh)):
            p = p or {"fx": .5, "fy": .5, "zoom": zoom}
            vw = img.shape[1] / p.get("zoom", zoom)
            canvas[y:y + hh] = view(img, p["fx"], p["fy"], vw, vw * hh / FW, FW, hh)
    _divider(canvas, hh, horizontal=True)
    _chip(canvas, "BEFORE", "b", bottom=hh - DIV // 2)
    _chip(canvas, "AFTER", "b")
    cv2.imwrite(dest, canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest
