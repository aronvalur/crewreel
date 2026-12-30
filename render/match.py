"""Colour-match the before and after shots.

The crew films the before at 8 am in shade and the after at noon in sun (or the phone re-meters). In a split
reveal that shows as a hard brightness/white-balance edge across things that never changed — sky, windows,
trim, lawn — the tell of a cheap edit, and it either exaggerates or hides the real clean-up. An editor would
grade the two shots to match. So do we, from the parts of the frame that did NOT change:

  stable pixels   lowest before->after change (focus.change_map: global exposure shift already removed),
                  not clipped, not near-black
  gain            per channel, in linear light, after/before over the stable pixels (trimmed means)
  meet halfway    before *= sqrt(g), after /= sqrt(g): neither shot drifts far from what the phone saw
  consistency     a real light change moves every unchanged pixel by the same ratio; a wide spread means the
                  "unchanged" set is really part of the clean-up -> back off (none above 0.30 log spread)
  safety          the clean-up itself (most-changed pixels) must keep >= 60 % of its lightness change and its
                  direction; otherwise the correction is scaled back. Never more than +-25 % exposure or
                  +-12 % white balance. Too few stable pixels -> no correction.

Returns per-clip 256-entry LUTs applied by the compositor (cv2.LUT on uint8, cheap per frame).
"""
import cv2
import numpy as np

import focus

GAMMA = 2.2


def _lin(x):
    return (np.asarray(x, np.float32) / 255.0) ** GAMMA


def lut_for(gain):
    """(256, 3) uint8 LUT: multiply linear light by gain per channel."""
    v = np.arange(256, dtype=np.float32) / 255.0
    out = [np.clip((v ** GAMMA * g) ** (1 / GAMMA), 0, 1) * 255 for g in gain]
    return np.round(np.stack(out, 1)).astype(np.uint8)


def apply(img, lut):
    return cv2.LUT(img, lut.reshape(1, 256, 3)) if lut is not None else img


def _lightness(img):
    return cv2.cvtColor(img, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32)


def _trimmed_mean(x):
    lo, hi = np.percentile(x, [20, 80])
    m = (x >= lo) & (x <= hi)
    return float(x[m].mean()) if m.any() else float(x.mean())


def estimate(before, after, stable_pct=35, min_stable=.10, keep=.6, registered=False):
    """before/after: render-space RGB uint8 frames (same framing). -> dict(gain, before_lut, after_lut, why).

    registered: the two are whole pictures lined up to a pixel or two (align.register_wide). Then the light can be read
    off the cleanest things in the before — its brightest quarter: white trim, the least dirty siding — pixel by pixel,
    with the median (grime coming off elsewhere doesn't move it). Real siding pair: trim and siding agree on -.31 log
    (the after was shot a third of a stop darker), so the clean lane no longer reads as a shadow on the wall."""
    b = cv2.resize(before, (focus.SW, focus.SH), interpolation=cv2.INTER_AREA)
    a = cv2.resize(after, (focus.SW, focus.SH), interpolation=cv2.INTER_AREA)
    d = focus.change_map(before, after)
    ok = (b.min(2) > 12) & (a.min(2) > 12) & (b.max(2) < 245) & (a.max(2) < 245)
    if ok.mean() < min_stable:
        return dict(gain=[1.0] * 3, before_lut=None, after_lut=None, why="too few usable pixels")
    # near-black pixels (window glass, shadow gaps) say nothing about the light: their after/before ratio is noise and
    # reflections. On the real siding pair they filled the "unchanged" set (21 % of the frame under 2 % linear light)
    # and their spread (.53) vetoed the match, though trim and siding agreed on one ~-.25 exposure shift.
    lum = np.array([.2126, .7152, .0722], np.float32)
    lit = ok & (_lin(b) @ lum > .08) & (_lin(a) @ lum > .08)
    if lit.mean() >= .25:
        ok = lit
    thr = np.percentile(d[ok], stable_pct)
    stable = ok & (d <= thr)
    if stable.mean() < min_stable:
        return dict(gain=[1.0] * 3, before_lut=None, after_lut=None, why="too few unchanged pixels")
    bl, al = _lin(b), _lin(a)
    # one light change explains every unchanged pixel the same way. A wide spread of after/before ratios over
    # the "stable" set means it's really a mix (most of the frame was cleaned, plus a lawn that wasn't):
    # then a match would grade the clean-up away and mis-colour the rest, so back off.
    Y = np.array([.2126, .7152, .0722], np.float32)
    yb, ya = cv2.GaussianBlur(bl @ Y, (0, 0), 2), cv2.GaussianBlur(al @ Y, (0, 0), 2)
    if registered:
        stable = ok & (yb >= np.percentile(yb[ok], 75))
    r = np.log(np.maximum(ya[stable], 1e-4) / np.maximum(yb[stable], 1e-4))
    spread = float(np.subtract(*np.percentile(r, [75, 25] if registered else [90, 10])))
    trust = float(np.clip((.30 - spread) / (.30 - .12), 0, 1))
    if trust == 0:
        return dict(gain=[1.0] * 3, before_lut=None, after_lut=None, why=f"light change not uniform (spread {spread:.2f})")
    g = np.array([_trimmed_mean(al[..., c][stable]) / max(_trimmed_mean(bl[..., c][stable]), 1e-4) for c in range(3)])
    if registered:
        g = np.array([np.median(al[..., c][stable] / np.maximum(bl[..., c][stable], 1e-3)) for c in range(3)])
    # split into exposure (luma) and white balance (chroma ratios), cap each
    if registered and float(g @ np.array([.2126, .7152, .0722])) > 1:
        # the after is the brighter one. Its brightest quarter was dirty too (a whole roof, a whole drive), so most of
        # that is the clean-up itself: grading it out would hide the work. Only what surely didn't change counts.
        return estimate(before, after, stable_pct, min_stable, keep)
    cap = 1.35 if registered else 1.25
    y = float(np.clip(g @ np.array([.2126, .7152, .0722]), 1 / cap, cap))
    wb = np.clip(g / max(g @ np.array([.2126, .7152, .0722]), 1e-4), 1 / 1.12, 1.12)
    g = (y * wb) ** trust
    if np.allclose(g, 1, atol=.015):
        return dict(gain=[1.0] * 3, before_lut=None, after_lut=None, why="already matched")
    # safety: the clean-up (most-changed pixels) keeps most of its lightness change. Not for a registered pair whose
    # after was shot darker: lifting it can only show the clean-up better, and there the "change" is the light itself
    hot = ok & (d >= np.percentile(d[ok], 90)) & (d > 4)
    if hot.sum() > 50 and not (registered and y < 1):
        d0 = float((_lightness(a)[hot] - _lightness(b)[hot]).mean())
        s = 1.0
        for _ in range(12):
            gs = g ** s
            bb = apply(b, lut_for(np.sqrt(gs)))
            aa = apply(a, lut_for(1 / np.sqrt(gs)))
            d1 = float((_lightness(aa)[hot] - _lightness(bb)[hot]).mean())
            if abs(d0) < 2 or (np.sign(d1) == np.sign(d0) and abs(d1) >= keep * abs(d0)):
                break
            s *= .7
        g = g ** s
    gh = np.sqrt(g)
    return dict(gain=[round(float(x), 4) for x in g], before_lut=lut_for(gh), after_lut=lut_for(1 / gh), why="matched")


LEVEL_TO, LEVEL_CAP = 225, 1.35


def _p98(img):
    s = cv2.resize(img, (270, max(2, round(270 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA).astype(np.float32)
    return float(np.percentile(s @ np.array([.2126, .7152, .0722], np.float32), 98))


def level(img, to=LEVEL_TO, cap=LEVEL_CAP):
    """Exposure lift (LUT, or None) for a photo / clip of a pair that can't be lined up, judged on its own highlights.
    A phone meters a clean white fence or pale concrete darker than the dirty one, so the after — the money shot —
    comes out dull: on 6 of the real bank's 8 unaligned pairs its highlights sit 10-30 levels under the before's
    (fence 194 vs 213, roof 179 vs 209). An editor would bring both up to a normal exposure; so do we: the 98th
    percentile to `to`, at most +35 % light, the same rule for before and after (never relative to each other, so a
    before can't be pushed down to flatter the after). Colour isn't touched; a photo already that bright is left alone."""
    p = _p98(img)
    if p < 60:                                        # a night shot (or a black frame): not an exposure slip
        return None
    g = min((to / p) ** GAMMA, cap)
    return lut_for([g] * 3) if g >= 1.06 else None


DIM_TOP, DIM_GAP = 200, 25
# the most the after's median / 75th / 98th percentile may be of the before's (run 68; run 66 had .80 for all three).
# One exposure slip darkens every tone by one ratio, but level()'s gamma lifts the mid-tones more than the highlights,
# so after the lift the slip shows as a ramp: roll_dark (its burned AFTER kept white, as an app stamps it) measures
# .86 / .81 / .74 in render space and escaped the flat .80. Every honest bank / roll / collage set with highlights
# under .80 has its 75th at 1.04 or above (roof, roofhd, collage_grid_labels: a brighter wall, a duller sky). The honest
# siding clips (sidingvid / sidingvid1080 / collage_vidside, .86 / .84 / .83) sit closest: the 75th's .83 keeps them out on
# a second measure, not on the highlights alone.
DIM_RATIO = np.array([.90, .83, .80])


def _levels(img):
    s = cv2.resize(img, (270, max(2, round(270 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA).astype(np.float32)
    return np.percentile(s @ np.array([.2126, .7152, .0722], np.float32), [50, 75, 98])


def dim_after(before, after):
    """The after shown darker than the before, after every lift we may give it (run 66): the money shot undersells the
    job and no grade can fix it (an underexposed after needs ~2x light; level / lift_pair stop at +35 %). An exposure
    slip darkens the whole tone range by one ratio, so it fires only when the after's median, 75th AND 98th percentile
    sit at most DIM_RATIO (.90 / .83 / .80) of the before's, its highlights under DIM_TOP and DIM_GAP levels under the
    before's. One measure alone flags honest pairs: whole-frame luma calls fencehd dark (median 59 vs 132: more lawn, same highlights
    253 / 250), highlights alone call the real siding pair dark (trim 178 vs 204 at the same mid-tones, 168 / 165).
    -> dict(before, after) of the two highlight levels, or None."""
    if before is None or after is None:
        return None
    lb, la = _levels(before), _levels(after)
    pb, pa = float(lb[2]), float(la[2])
    if pb < 60 or pa >= DIM_TOP or pb - pa < DIM_GAP or np.any(la > DIM_RATIO * lb):
        return None
    return dict(before=round(pb), after=round(pa), ratio=[round(float(x), 2) for x in la / np.maximum(lb, 1)])


def lift_pair(before, after, before_lut=None, after_lut=None):
    """Lined-up pairs get the same normal exposure (run 43): one lift for both, from the brighter of the two, on top of
    the match. The in-place reveal was the dullest of all layouts: white trim at ~200 on the real siding pair, where the
    unaligned cards are brought to 225. One shared gain can't favour the after. -> (before_lut, after_lut)"""
    b, a = apply(before, before_lut), apply(after, after_lut)
    top = [_p98(x) for x in (b, a)]
    if min(top) < 60:
        return before_lut, after_lut
    g = min((LEVEL_TO / max(top)) ** GAMMA, LEVEL_CAP)
    if g < 1.06:
        return before_lut, after_lut
    L = lut_for([g] * 3)
    over = lambda lut: L if lut is None else np.stack([L[lut[:, c], c] for c in range(3)], 1)
    return over(before_lut), over(after_lut)
