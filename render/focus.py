"""Where to look and where to write.

Two questions every template asks of the crew's footage, answered from the first frames of the
before/after pair in *render space* (after alignment warp + crop zoom, i.e. what the viewer sees):

change_points(before, after)  -> the spots where the clean-up is most visible. Detail push-ins go
                                 there instead of to hard-coded coordinates, so a close-up always
                                 lands on a transformation, never on a bush or a blank wall.
busy_profile(img)             -> how much visual detail (edges, texture contrast) each horizontal
                                 band holds. Text goes over the calm bands (sky, lawn, plain
                                 siding), not over windows, doors and rooflines.
"""
import cv2
import ingest
import align
import people
import numpy as np

SW, SH = 270, 480          # analysis size (1080x1920 / 4)
BINS = 24


def to_render_space(img, M=None, zoom=1.0, size=(1080, 1920)):
    """Apply the same warp + centred crop zoom the compositor applies to a clip."""
    W, H = size
    if img.shape[1] != W or img.shape[0] != H:
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    if M is not None:
        img = align.warp(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if zoom > 1.0001:
        cw, ch = int(W / zoom), int(H / zoom)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        img = cv2.resize(img[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_AREA)
    return img


def _small(img):
    return cv2.resize(img, (SW, SH), interpolation=cv2.INTER_AREA)


def change_map(before, after):
    """Perceptual before->after difference, low-passed so it follows surfaces, not pixels.
    Lightness change counts most (grime -> clean is mostly a lightness lift), colour too (green algae)."""
    lb = cv2.cvtColor(_small(before), cv2.COLOR_RGB2LAB).astype(np.float32)
    la = cv2.cvtColor(_small(after), cv2.COLOR_RGB2LAB).astype(np.float32)
    lb = cv2.GaussianBlur(lb, (0, 0), 5)
    la = cv2.GaussianBlur(la, (0, 0), 5)
    d = np.sqrt(1.0 * (la[..., 0] - lb[..., 0]) ** 2 + .6 * (la[..., 1] - lb[..., 1]) ** 2
                + .6 * (la[..., 2] - lb[..., 2]) ** 2)
    d = np.maximum(d - np.percentile(d, 30), 0)        # ignore global exposure/white-balance shifts
    return d


def cleaned_map(before, after, glass=False):
    """change_map for a pair lined up to a pixel or two: plus the fine speckle that is gone. Mould on siding hardly
    moves the wall's average tone, so change_map missed it and the close-up went to the reflections that changed in a
    dark window (siding at 12 MP: 'Up close' on a black pane). Where both visits are dark the change counts less,
    except when the glass is the job (glass=True)."""
    d = change_map(before, after)
    size = (2 * SW, 2 * SH)
    g = [cv2.cvtColor(cv2.resize(x, size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
         for x in (before, after)]
    hp = [np.sqrt(cv2.GaussianBlur((x - cv2.GaussianBlur(x, (0, 0), 3)) ** 2, (0, 0), 8)) for x in g]
    lost = np.clip(hp[0] - hp[1], 0, None) * np.clip(1.5 - hp[1] / (np.median(hp[1]) + 1e-3) / 2, 0, 1)
    d = d + 2 * cv2.resize(lost, (SW, SH), interpolation=cv2.INTER_AREA)
    if not glass:
        lum = cv2.GaussianBlur(np.maximum(_small(np.ascontiguousarray(before)).mean(2), _small(after).mean(2)).astype(np.float32), (0, 0), 3)
        d = d * np.clip((lum - 50) / 50, .15, 1)
    return d


def objectness(img):
    """0..1 per analysis pixel: how much it belongs to a distinct object (dark window on pale siding, a door,
    a gutter line). Flat surfaces -> ~0."""
    g = cv2.cvtColor(_small(img), cv2.COLOR_RGB2GRAY).astype(np.float32)
    big = cv2.GaussianBlur(g, (0, 0), 2)
    return np.clip(np.abs(big - np.median(g)) / 50 - .25, 0, 1)


def edge_cut(obj, vw, vh):
    """For every view centre: mean objectness along the view's four borders (0..1). High = the crop slices
    through a window/door/roofline — the framing tell of an amateur close-up."""
    hl = cv2.blur(obj, (vw, 1), borderType=cv2.BORDER_CONSTANT)      # mean along a horizontal line, centred
    vl = cv2.blur(obj, (1, vh), borderType=cv2.BORDER_CONSTANT)
    def shift(a, dy, dx):                       # out[y, x] = a[y + dy, x + dx] (0 outside)
        out = np.zeros_like(a)
        H_, W_ = a.shape
        ys, ye = max(0, -dy), min(H_, H_ - dy)
        xs, xe = max(0, -dx), min(W_, W_ - dx)
        if ye > ys and xe > xs:
            out[ys:ye, xs:xe] = a[ys + dy:ye + dy, xs + dx:xe + dx]
        return out
    # the view covers rows y - vh//2 .. y - vh//2 + vh - 1 (same for columns): its bottom/right borders are the last
    # rows/columns INSIDE it. Reading one past them made a view flush with the frame's bottom or right edge look
    # like it sliced nothing there (0 outside) — real fence: both end-card tiles slid down onto the lawn.
    top, bot = shift(hl, -(vh // 2), 0), shift(hl, vh - vh // 2 - 1, 0)
    lef, rig = shift(vl, 0, -(vw // 2)), shift(vl, 0, vw - vw // 2 - 1)
    return (top + bot + lef + rig) / 4


def fits(obj, vw, vh):
    """Objectness of things a vw x vh view could hold whole. A surface that fills more than the view in both
    directions (a white fence across a wide shot, a wall of siding) is the subject itself: a crop edge through it
    slices nothing. A grey opening with the view-sized box keeps exactly those surfaces; what's left — windows,
    doors, a lattice band, a roofline — is what an edge must not cut."""
    big = cv2.morphologyEx(obj, cv2.MORPH_OPEN, np.ones((vh, vw), np.uint8))
    return np.clip(obj - big, 0, 1)


def change_points(before, after, n=2, zoom=1.6, min_dist=.3, end_zoom=1.75, change=None):
    """Up to n focus points (fx, fy in 0..1) where the clean-up is most visible in a push-in of `zoom`.

    Each point is the centre of the zoomed view with the most change inside it. Views stay inside the
    frame and clear of the UI safe zones (top 300 / bottom 520 px) where possible. Returns
    [dict(fx, fy, score)] (score = mean change in the view, 0..~60) — may be empty if nothing changed."""
    d = change_map(before, after) if change is None else change
    vw, vh = int(SW / zoom), int(SH / zoom)
    win = cv2.boxFilter(d, -1, (vw, vh), normalize=True, borderType=cv2.BORDER_CONSTANT)
    # centre-weighted: among views that contain the change, prefer the one centred on it
    cen = cv2.GaussianBlur(d, (0, 0), sigmaX=vw / 5, sigmaY=vh / 5, borderType=cv2.BORDER_CONSTANT)
    cen = cen / (cen.max() + 1e-6)
    # valid centres: view inside the frame, and the view's middle out of the UI zones
    ys, xs = np.mgrid[0:SH, 0:SW]
    lo_y = max(vh / 2, 300 / 1920 * SH + vh * .15)
    hi_y = min(SH - vh / 2, SH - 520 / 1920 * SH - vh * .15)
    valid = (xs >= vw / 2) & (xs <= SW - vw / 2) & (ys >= min(lo_y, SH / 2)) & (ys <= max(hi_y, SH / 2))
    # clean framing: avoid views whose final (most zoomed) crop slices through a window or door. Objects are
    # judged on both frames (a dark grimy area is not an object; a window is dark in both).
    obj = np.minimum(objectness(before), objectness(after))
    cut = edge_cut(obj, int(SW / end_zoom), int(SH / end_zoom))
    frame = 1 - .7 * np.clip(cut / .35, 0, 1)
    score = np.where(valid, win * (.5 + .5 * cen) * frame, -1)
    pts = []
    for _ in range(n):
        y, x = np.unravel_index(int(np.argmax(score)), score.shape)
        s = float(score[y, x])
        if s <= 0.5 or (pts and s < .35 * pts[0]["score"]):
            break
        pts.append(dict(fx=round(float(x) / SW, 3), fy=round(float(y) / SH, 3), score=round(s, 2)))
        # suppress everything too close to this point (distance in frame-width units)
        dist = np.hypot((xs - x) / SW, (ys - y) / SW)
        score = np.where(dist < min_dist, -1, score)
    return pts


def detail_points(after, n=2, zoom=1.6, min_dist=.3, end_zoom=1.75, avoid_people=True):
    """Close-up points (same shape as `change_points`) for footage that couldn't be aligned: no clean-up to aim at,
    so the views with the most visible surface detail that is properly exposed (real phone footage of a white wall
    in sun clips to flat white; a push-in there is a blank frame), nothing sliced by the crop, toward the middle.
    The fixed fallback coordinates landed on exactly such a blown-out patch on real footage."""
    sm = _small(after)
    g = cv2.cvtColor(sm, cv2.COLOR_RGB2GRAY).astype(np.float32)
    mu = cv2.GaussianBlur(g, (0, 0), 3)
    tex = np.sqrt(np.maximum(cv2.GaussianBlur(g * g, (0, 0), 3) - mu * mu, 0))     # local contrast
    expo = np.clip((246 - mu) / 20, 0, 1) * np.clip((mu - 12) / 20, 0, 1)        # 0 where clipped or crushed
    # plants and sky are never what was cleaned, yet they are the most detailed things in most exterior shots
    # (real driveway photos: both close-ups landed on the shrubs). Detail saturates early: concrete grain or a
    # siding edge is enough, a hedge isn't worth more.
    d = np.minimum(tex, 14) * expo * (1 - ingest.scenery(sm, shade=True))
    # nor is the crew: a washer, his legs and the bucket on his belt are the most detailed thing on a pane of clear
    # glass (real windows after: both "UP CLOSE" shots were his legs and the blue bucket). The view must not hold them.
    crew = people.mask(after, (SH, SW)) if avoid_people else None
    vw, vh = int(SW / zoom), int(SH / zoom)
    win = cv2.boxFilter(d, -1, (vw, vh), normalize=True, borderType=cv2.BORDER_CONSTANT)
    ys, xs = np.mgrid[0:SH, 0:SW]
    lo_y = max(vh / 2, 300 / 1920 * SH + vh * .15)
    hi_y = min(SH - vh / 2, SH - 520 / 1920 * SH - vh * .15)
    valid = (xs >= vw / 2) & (xs <= SW - vw / 2) & (ys >= min(lo_y, SH / 2)) & (ys <= max(hi_y, SH / 2))
    cut = edge_cut(objectness(after), int(SW / end_zoom), int(SH / end_zoom))
    frame = 1 - .7 * np.clip(cut / .35, 0, 1)
    centre = 1 - .6 * np.hypot(xs / SW - .5, ys / SH - .55)     # the crew framed the job in the middle
    if crew is not None:
        # share of the final (most zoomed) view that is crew: a view half on him is out, a sliver at the edge is fine
        held = cv2.boxFilter(crew, -1, (int(SW / end_zoom), int(SH / end_zoom)), normalize=True,
                             borderType=cv2.BORDER_CONSTANT)
        frame = frame * np.clip(1 - held / .25, 0, 1)
    score = np.where(valid, win * frame * centre, -1)
    pts = []
    for _ in range(n):
        y, x = np.unravel_index(int(np.argmax(score)), score.shape)
        sc = float(score[y, x])
        if sc <= .3 or (pts and sc < .35 * pts[0]["score"]):
            break
        pts.append(dict(fx=round(float(x) / SW, 3), fy=round(float(y) / SH, 3), score=round(sc, 2)))
        score = np.where(np.hypot((xs - x) / SW, (ys - y) / SW) < min_dist, -1, score)
    return pts


# The end card's proof crop (templates/_lib/endcard.js: BOX 888x560, cover-fitted, zoom 1.15 -> 1.22): a wide,
# short view, 1080/z x 681/z full-frame px. The close-up points above are for tall views and often slice
# a window in half when reused for it.
PROOF_ZOOM, PROOF_H = 1.22, 681 / 1920


def proof_point(before, after, zoom=PROOF_ZOOM, change=None):
    """Framing (fx, fy, score) for the end card's before|after proof, or None if nothing changed.

    The card splits one view down the middle: before on the left, after on the right. It only proves anything
    when BOTH halves hold the clean-up (a left half of plain wall shows no 'before'), so a view scores by the
    weaker half's change. Views that slice through a window/door/roofline are penalised harder than for a
    close-up: the proof is the last, longest-held frame of the reel."""
    d = change_map(before, after) if change is None else change
    vw, vh = int(SW / zoom), int(SH * PROOF_H / zoom)
    half = cv2.boxFilter(d, -1, (vw // 2, vh), normalize=True, borderType=cv2.BORDER_CONSTANT)
    q = vw // 4
    left, right = np.zeros_like(half), np.zeros_like(half)
    left[:, q:] = half[:, :-q]                  # left[y, x] = mean change in the half-view centred at x - q
    right[:, :-q] = half[:, q:]
    win = np.minimum(left, right)
    ys, xs = np.mgrid[0:SH, 0:SW]
    valid = (xs >= vw / 2) & (xs <= SW - vw / 2) & (ys >= vh / 2) & (ys <= SH - vh / 2)
    obj = np.minimum(objectness(before), objectness(after))
    frame = 1 - .85 * np.clip(edge_cut(obj, vw, vh) / .35, 0, 1)
    # the divider runs down the middle of the view: next to a mullion, post or door edge it reads as a double line
    # (or hides in the bar). Penalise views whose centre column runs along an object, within ~8 % of the width.
    col = cv2.blur(obj, (1, vh), borderType=cv2.BORDER_CONSTANT)
    div = cv2.dilate(col, np.ones((1, 2 * max(1, int(SW * .08)) + 1), np.uint8))
    frame = frame * (1 - .95 * np.clip(div / .35, 0, 1))
    centre = 1 - .15 * np.hypot(xs / SW - .5, ys / SH - .55)      # tie-break toward the middle of the shot
    score = np.where(valid, win * frame * centre, -1)
    y, x = np.unravel_index(int(np.argmax(score)), score.shape)
    s = float(score[y, x])
    # a low bar on purpose: faint change (glass spots) still deserves a clean framing; the close-up point it would
    # fall back to was chosen for a tall view and knows nothing about the divider
    if s <= .1:
        return None
    return dict(fx=round(float(x) / SW, 3), fy=round(float(y) / SH, 3), score=round(s, 2))


def headroom(f, boxes, vw, vh, margin=.025):
    """f (a framing dict with fx / fy) moved up so no head in its width is sliced by its top edge: the view is vw x vh
    (fractions of the frame), boxes the people in that frame ([x0, y0, x1, y1] fractions, render.py's P.crewAt). Same
    rule as motion.js M.headroom and still.view(heads=) (run 63: the end card's after tile cut the washer at the cap)."""
    if not boxes or not f:
        return f
    fx, fy = f["fx"], f["fy"]
    x0 = min(max(fx - vw / 2, 0), 1 - vw)
    for bx0, by0, bx1, by1 in boxes:
        if min(bx1, x0 + vw) - max(bx0, x0) >= .3 * (bx1 - bx0) and by0 - margin < fy - vh / 2:
            fy = max(vh / 2, by0 - margin + vh / 2)
    return f if fy == f["fy"] else dict(f, fy=round(float(fy), 3))


LEGS_Y = .6       # a person box ending above this share of the picture's height is read as going on below (people_cut)


def people_cut(img, vw, vh, min_score=people.CLOSE_SCORE, boxes=None):
    """(SH, SW) map, 0..1, for a view vw x vh (analysis px) centred at each pixel: how badly it cuts through a person
    in img. A head halved by a card edge is the worst (1 once a quarter of it is in or out); a body shown without its
    head nearly as bad (the real windows end card: his legs and bucket in both tiles); someone whole inside costs a
    little (the card's proof is the clean surface, not the crew); out of view is free.
    Run 54's NEXT #7: the end card's tiles and the stacked cards were framed by edges and scenery alone, and the real
    windows pair's washer stands in the middle of both pictures. boxes: people.people() result already computed."""
    found = people.people(img, min_score=min_score) if boxes is None else boxes
    if not found:
        return None
    ys, xs = np.mgrid[0:SH, 0:SW]
    cx, cy, hw, hh = (xs + .5) / SW, (ys + .5) / SH, vw / SW / 2, vh / SH / 2

    def share(a, b, c, half):                       # share of [a, b] inside [c - half, c + half]
        return np.clip(np.minimum(b, c + half) - np.maximum(a, c - half), 0, None) / max(b - a, 1e-6)

    cost = np.zeros((SH, SW), np.float32)
    for sc, x0, y0, x1, y1 in found:
        fx = share(x0, x1, cx, hw)
        head = fx * share(y0, y0 + people.HEAD_SHARE * (y1 - y0), cy, hh)
        body = fx * share(y0, y1, cy, hh)
        # someone whose box ends high in the picture goes on below it: the detector boxes the upper body of a man on a
        # bosun chair or behind a sill, and his legs below the box were "out of view, free" (a portrait crop of the real
        # windows pair: both end tiles and the poster were his boot and the bucket, run 63). The headless term reads a
        # box as long again below; the whole-person and halved-face terms keep the box.
        y1l = min(1., y1 + (y1 - y0)) if y1 < LEGS_Y else y1
        legs = fx * share(y0, y1l, cy, hh) * (y1l - y0) / max(y1 - y0, 1e-6)
        c = (np.clip(np.minimum(head, 1 - head) * 4, 0, 1)          # a face halved by the edge
             + .8 * np.clip(legs * (1 - head) * 3, 0, 1)                # legs and a bucket, no head (real windows)
             + .15 * body)
        cost = np.maximum(cost, np.clip(c, 0, 1) * min(1., sc / .5))
    return cost


def card_framing(img, zoom=PROOF_ZOOM, view_w=1.0, view_h=PROOF_H, shade=False, ground=False, near_fy=None,
                 inside=None, avoid_people=True):
    """Framing (fx, fy, score) for an end card of footage that couldn't be aligned: no clean-up to aim at, so the
    cleanest wide view — no window/door/roofline sliced by its edges, not lawn or sky, near the middle. The view
    is view_w x view_h of the frame (fractions) at `zoom`: the whole card by default, or one tile of the
    side-by-side card (endcard.js: before in the left tile, after's right half).
    near_fy: where the other tile's subject sits in this frame (matched_y): views centred near it win ties, so the
    two tiles show the same thing. Dull lawn and grey trees read as neither scenery nor object on a 'before'.
    inside: (fx, fy, w, h) of another view (fractions): only views centred so they sit inside it (or, where this
    view is bigger, around the same centre) count. The side-by-side card lands on the after alone, then widens
    into the after tile: a landing outside the tile's view showed picture that slid away (real fence: landing .17
    of the frame to the right of the tile, lattice sliced at the top for ~1 s)."""
    obj = objectness(img)
    vw, vh = max(2, int(SW * view_w / zoom)), max(2, int(SH * view_h / zoom))
    ys, xs = np.mgrid[0:SH, 0:SW]
    valid = (xs >= vw / 2) & (xs <= SW - vw / 2) & (ys >= vh / 2) & (ys <= SH - vh / 2)
    scen = cv2.boxFilter(ingest.scenery(_small(img), shade), -1, (vw, vh), normalize=True, borderType=cv2.BORDER_REPLICATE)
    cut = edge_cut(fits(obj, vw, vh), vw, vh)
    # a subject bigger than the card (a fence, a wall of panels) can't be framed whole: every view of it slices
    # something, so slicing is judged against the least any view of the job (not lawn/sky) can manage. Without
    # this the real fence pair's card framed the lawn — the only view that sliced nothing.
    job = valid & (scen < .3)
    floor = float(cut[job].min()) if job.any() else 0.
    frame = 1 - .85 * np.clip((cut - floor) / .35, 0, 1)
    centre = 1 - .3 * np.hypot(xs / SW - .5, ys / SH - .55)
    # a whole window or door inside the card says 'a house' better than plain siding: mild reward for content
    inner = cv2.boxFilter(obj, -1, (vw, vh), normalize=True, borderType=cv2.BORDER_CONSTANT)
    score = np.where(valid, frame * centre * (.8 + .2 * np.clip(inner / .15, 0, 1)) * (1 - .7 * scen), -1)
    if ground:
        # driveway / deck: the job is the ground itself. Every view slices a walkway or the deck (it reads as one
        # big 'object'), and a door inside the card rewards the house behind it — the real walkway's after tile
        # showed shrubs and a front door. Here: the surface under the middle of the frame, away from plants/sky
        # and from deep shadow (beds, mulch, shrubs read dark next to paving).
        dark = cv2.boxFilter(np.clip((90 - cv2.cvtColor(_small(img), cv2.COLOR_RGB2GRAY).astype(np.float32)) / 50, 0, 1),
                             -1, (vw, vh), normalize=True, borderType=cv2.BORDER_REPLICATE)
        centre = 1 - .45 * np.hypot(xs / SW - .5, (ys / SH - .62) * 1.2)
        score = np.where(valid, centre * (1 - .85 * scen) * (1 - .6 * dark), -1)
    crew = people_cut(img, vw, vh) if avoid_people else None
    if crew is not None:            # a card edge through someone's face: the least sliced view wins (see people_cut)
        score = np.where(valid, score * (1 - .85 * crew), -1)
    if near_fy is not None:
        score = np.where(valid, score * (1 - 1.2 * np.clip(np.abs(ys / SH - near_fy), 0, .5)), -1)
    if inside is not None:
        ix, iy, iw, ih = inside
        dx = max(0., (iw - vw / SW) / 2) + .02
        dy = max(0., (ih - vh / SH) / 2) + .02
        win = (np.abs(xs / SW - ix) <= dx) & (np.abs(ys / SH - iy) <= dy)
        if (valid & win).any():
            score = np.where(valid & win, score, -1)
        else:      # the other view hugs a frame edge this one can't reach: the nearest valid centre
            d = np.where(valid, np.hypot(xs / SW - ix, ys / SH - iy), 9)
            score = np.where(d <= d.min() + 1e-6, np.maximum(score, 0), -1)
    y, x = np.unravel_index(int(np.argmax(score)), score.shape)
    out = dict(fx=round(float(x) / SW, 3), fy=round(float(y) / SH, 3), score=round(float(score[y, x]), 2))
    if crew is not None:
        out["crew"] = round(float(crew[y, x]), 2)          # 0 = nobody sliced; reported in render's card: line
    return out


SUBJECT_H = .35   # a person this tall (share of the picture's height) at the text gate is what the photo is of


def subject_person(img, min_h=SUBJECT_H):
    """(x0, y0, x1, y1) fractions of the person a wide picture is OF, or None: the tallest find at the text gate
    (people.MIN_SCORE) at least min_h of the picture's height. NEXT run 59 #5a: the real windows pair's washer fills
    a pane in both photos; the end card's tiles, framed on edges and scenery (sky through the glass reads as
    scenery), landed on the plain curtain beside him (before x .65, after x .57) and showed him sliced at a tile
    edge. When someone fills the frame like that, he and the glass he works on are the proof."""
    found = [f for f in people.people(img) if f[4] - f[2] >= min_h]
    if not found:
        return None
    return tuple(float(v) for v in max(found, key=lambda f: f[4] - f[2])[1:])


def subject_tiles(before, after, vw):
    """End card tile centres {before, after} (fractions of each wide picture's width) for a stacked pair whose after is
    of a person (subject_person), or None. The after tile centres on him; the before tile shows the same spot through
    the camera offset between the visits (matched), so the two tiles are the same pane dirty | clean. Without a
    match the before keeps its own framing (None for it). vw: the tile's width at zoom 1, a fraction of the width."""
    box = subject_person(after)
    if box is None or vw >= 1:
        return None
    lo, hi = vw / 2, 1 - vw / 2
    xa = float(np.clip((box[0] + box[2]) / 2, lo, hi))
    out = dict(after=round(xa, 3))
    if before.shape[1] / before.shape[0] > 1 and abs(before.shape[1] / before.shape[0] - after.shape[1] / after.shape[0]) < .05:
        g = lambda im: cv2.cvtColor(cv2.resize(im, (640, int(round(640 * im.shape[0] / im.shape[1]))),
                                               interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
        gb, ga = g(before), g(after)
        off = ingest._offset(gb, ga)
        if off is not None and ingest._offset.score >= .12:
            s, dx, _ = off
            out["before"] = round(float(np.clip((s * xa * ga.shape[1] - dx) / gb.shape[1], lo, hi)), 3)
    return out


def matched(before, after, min_score=.12):
    """Camera offset between the two visits (ingest._offset on 360x640 greys): (s, dx, dy) with after content at
    (x, y) sitting at (s*x - dx, s*y - dy) in the before (s < 1: the after was shot closer), or None when the views
    don't share enough structure to say (different views of the job: real stucco and roof pairs score < .1, the
    a-step-lower fence .16)."""
    g = lambda im: cv2.cvtColor(cv2.resize(im, (360, 640), interpolation=cv2.INTER_AREA),
                                cv2.COLOR_RGB2GRAY).astype(np.float32)
    off = ingest._offset(g(before), g(after))
    if off is None or ingest._offset.score < min_score:
        return None
    return off


def matched_y(before, after, fy, min_score=.12, off=False):
    """Height fy (0..1) of the after frame, mapped into the before frame (matched), or None. `off`: a matched()
    result already computed (None = unmatched)."""
    if off is False:
        off = matched(before, after, min_score)
    if off is None:
        return None
    s, _, dy = off
    return float(np.clip((s * fy * 640 - dy) / 640, 0, 1))


TILE_ZOOM, TILE_H, TILE_ZMAX = 1.12, .6455, 1.3   # side-by-side tile: frame width / 1.12 in a 488 x 560 box


def tile_zooms(s):
    """(before zoom, after zoom) for the side-by-side tiles so the job shows at the same size in both: the visit
    shot from further back is magnified by the scale between them (s from matched; < 1 = after closer), capped
    at TILE_ZMAX (a low-res still pushed further is mush). Unmatched views: both at TILE_ZOOM."""
    if not s:
        return TILE_ZOOM, TILE_ZOOM
    if s < 1:
        return min(TILE_ZOOM / s, TILE_ZMAX), TILE_ZOOM
    return TILE_ZOOM, min(TILE_ZOOM * s, TILE_ZMAX)


def light_profile(img):
    """How bright the ground under white text is, per horizontal band (BINS floats 0..1, top->bottom): the 85th
    percentile of luma over the text column (x 7–93 %). White captions need a backdrop where this runs high
    (pale concrete, sunlit siding, sky): a text-shadow alone leaves them grey-on-grey."""
    g = cv2.cvtColor(_small(img), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    h, w = g.shape
    g = g[:, int(w * .07):int(w * .93)]
    return [round(float(np.percentile(b, 85)), 3) for b in np.array_split(g, BINS, axis=0)]


def busy_profile(img):
    """Visual detail per horizontal band (BINS floats, top->bottom, sum 1).
    Edges on contrast-equalised luminance + local texture contrast. Flat frames -> flat profile."""
    g = cv2.cvtColor(_small(img), cv2.COLOR_RGB2GRAY)
    g = cv2.createCLAHE(2.0, (8, 8)).apply(g)
    e = cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), 40, 120).astype(np.float32) / 255
    gf = g.astype(np.float32)
    mu = cv2.GaussianBlur(gf, (0, 0), 4)
    var = np.sqrt(np.maximum(cv2.GaussianBlur(gf * gf, (0, 0), 4) - mu * mu, 0)) / 64
    # distinct objects (a dark window on pale siding, a door, a roofline against sky) read as subject
    # even when their insides are flat
    big = cv2.GaussianBlur(gf, (0, 0), 6)
    dist = np.abs(big - np.median(gf)) / 64
    m = cv2.GaussianBlur(e, (0, 0), 3) + .5 * var + .8 * dist
    rows = m.sum(1)
    prof = rows.reshape(BINS, -1).sum(1)
    tot = float(prof.sum())
    if tot < 1e-6:
        return [1 / BINS] * BINS
    return [round(float(p / tot), 4) for p in prof]
