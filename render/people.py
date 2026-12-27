"""Where people are in a photo: a small COCO object detector (NanoDet-Plus m 1.5x 416, Apache 2.0, from OpenCV Zoo,
vendored at assets/models/nanodet_plus_m_416.onnx, 3.8 MB) run through cv2.dnn, person class only.

Why: the method plate and the process rail keep off the work, and photo_subject finds the work by rare colour (steel, a
blue bucket, a fan of spray). A washer's head and shoulders are not a rare colour, so on the real windows set the plate sat
on his head for all of step 2 (run 44). Colour cues, OpenCV saliency and the built-in HOG people detector found nobody there.

The pre / post processing is written here from the model's published layout (4 strides, GFL distribution of 8 bins per side,
BGR mean / std); the zoo's demo code is not used. Fails soft: no model file or no cv2.dnn -> no people found.
"""
import os
import numpy as np
import cv2

MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models",
                     "nanodet_plus_m_416.onnx")
SIZE = 416
STRIDES = (8, 16, 32, 64)
REG_MAX = 7
MEAN = np.float32([103.53, 116.28, 123.675])
STD = np.float32([57.375, 57.12, 58.395])
MIN_SCORE = .5             # bank: the washer .67; a shoe .44, a wet leaf .36, hands at a squeegee .25 (work anyway)
MIN_AREA = .01             # share of the photo: a passer-by far down the street is not what the text must avoid

_net = None


def _load():
    global _net
    if _net is None:
        _net = False
        if os.path.exists(MODEL):
            try:
                _net = cv2.dnn.readNet(MODEL)
            except cv2.error:
                _net = False
    return _net or None


def _anchors():
    out = []
    for s in STRIDES:
        n = int(np.ceil(SIZE / s))
        ys, xs = np.mgrid[0:n, 0:n]
        out.append(np.column_stack([xs.ravel() * s + .5 * (s - 1), ys.ravel() * s + .5 * (s - 1)]))
    return out


_ANCH = _anchors()


SHADOW_A, SHADOW_B = 2.5, 6.5   # Lab a / b spread inside a box: the washer's shadow on the curtain 1.5 / 4.8; every real
                                # person find on the bank 3.5+ / 8.3+ (backlit silhouettes too: their skin, a harness)


def shadow(rgb, box):
    """True when a find's box holds one colour in shades — a silhouette cast on a surface, not someone in front of it.
    Run 60: on the whole windows before the only find (.40, x .53-.82, tall) was his shadow on the curtain; people.standing
    counted it for text and the hook peek, and the stacked card called it the crew. Only weak finds (< MIN_SCORE) are
    tested: a confident person is never dropped on colour."""
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(np.ceil(box[2] * w)), int(np.ceil(box[3] * h))
    c = rgb[y0:y1, x0:x1]
    if c.size < 3 * 64:
        return False
    if c.shape[0] * c.shape[1] > 160_000:                     # colour spread doesn't need 12 MP
        f = (160_000 / (c.shape[0] * c.shape[1])) ** .5
        c = cv2.resize(c, (max(1, int(c.shape[1] * f)), max(1, int(c.shape[0] * f))), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(np.ascontiguousarray(c), cv2.COLOR_RGB2LAB).astype(np.float32)
    return float(lab[..., 1].std()) < SHADOW_A and float(lab[..., 2].std()) < SHADOW_B


def people(rgb, min_score=MIN_SCORE, min_area=MIN_AREA):
    """[(score, x0, y0, x1, y1)] in 0..1 of the picture, people only, best first. rgb uint8 (h, w, 3)."""
    net = _load()
    if net is None:
        return []
    h, w = rgb.shape[:2]
    s = min(SIZE / h, SIZE / w)
    nh, nw = max(1, int(h * s)), max(1, int(w * s))
    top, left = (SIZE - nh) // 2, (SIZE - nw) // 2
    box = np.zeros((SIZE, SIZE, 3), np.uint8)
    box[top:top + nh, left:left + nw] = cv2.resize(np.ascontiguousarray(rgb[..., ::-1]), (nw, nh),
                                                   interpolation=cv2.INTER_AREA)
    net.setInput(cv2.dnn.blobFromImage((box.astype(np.float32) - MEAN) / STD))
    outs = net.forward(net.getUnconnectedOutLayersNames())
    proj = np.arange(REG_MAX + 1, dtype=np.float32)
    boxes, scores = [], []
    # one class map (80 wide) and one box map (32 wide) per stride; output order differs between OpenCV builds
    cls_maps = sorted((o for o in outs if o.shape[-1] == 80), key=lambda o: -o.shape[1])
    reg_maps = sorted((o for o in outs if o.shape[-1] == 4 * (REG_MAX + 1)), key=lambda o: -o.shape[1])
    for stride, cls, reg, anc in zip(STRIDES, cls_maps, reg_maps, _ANCH):
        cls = cls.reshape(-1, cls.shape[-1])
        assert len(cls) == len(anc), (stride, cls.shape)
        reg = reg.reshape(-1, 4, REG_MAX + 1)
        e = np.exp(reg - reg.max(-1, keepdims=True))
        d = (e / e.sum(-1, keepdims=True) @ proj) * stride
        b = np.column_stack([anc[:, 0] - d[:, 0], anc[:, 1] - d[:, 1], anc[:, 0] + d[:, 2], anc[:, 1] + d[:, 3]])
        boxes.append(np.clip(b, 0, SIZE))
        scores.append(cls[:, 0])                                    # COCO class 0: person
    boxes, scores = np.concatenate(boxes), np.concatenate(scores)
    keep = scores >= min_score
    boxes, scores = boxes[keep], scores[keep]
    if not len(scores):
        return []
    idx = cv2.dnn.NMSBoxes([[float(a), float(b), float(c - a), float(d - b)] for a, b, c, d in boxes],
                           scores.tolist(), min_score, .5)
    found = []
    for i in np.array(idx).ravel():
        x0, y0, x1, y1 = boxes[i]
        x0, x1 = np.clip([(x0 - left) / s / w, (x1 - left) / s / w], 0, 1)
        y0, y1 = np.clip([(y0 - top) / s / h, (y1 - top) / s / h], 0, 1)
        if (x1 - x0) * (y1 - y0) >= min_area and (scores[i] >= MIN_SCORE or not shadow(rgb, (x0, y0, x1, y1))):
            found.append((round(float(scores[i]), 3), round(float(x0), 3), round(float(y0), 3),
                          round(float(x1), 3), round(float(y1), 3)))
    return sorted(found, reverse=True)


def tall_look(rgb, min_score=.35):
    """people() on a tall frame (a 9:16 render-space picture) with a second look: the frame's top and bottom squares, each
    seen at 1.8x the size the whole frame gets in the detector's square input. Finds of all three merged (NMS, best
    score kept). Run 63: the 9:16 frame letterboxed into 416 px leaves a washer ~60 px wide, and his score hovered at the
    .35 gate with the framing (windowsport before .34-.40 across window positions: missed at .45, so neither the hook's
    peek nor the 4:5 cut knew he was there). In squares: .43 / .76 (after); no new find on the bank's other frames."""
    h, w = rgb.shape[:2]
    found = list(people(rgb, min_score=min_score))
    if h > 1.3 * w:
        for y0 in (0, h - w):
            for sc, a, b, c, d in people(rgb[y0:y0 + w], min_score=min_score):
                found.append((sc, a, round((b * w + y0) / h, 3), c, round((d * w + y0) / h, 3)))
    if len(found) < 2:
        return found
    idx = cv2.dnn.NMSBoxes([[f[1], f[2], f[3] - f[1], f[4] - f[2]] for f in found], [f[0] for f in found], min_score, .5)
    keep = [found[i] for i in np.array(idx).ravel()]
    # a box cut by a square's edge is shorter than the person: take the tallest extent among overlapping finds
    out = []
    for k in keep:
        ys = [f for f in found if min(f[3], k[3]) - max(f[1], k[1]) > .5 * (k[3] - k[1]) and min(f[4], k[4]) > max(f[2], k[2])]
        out.append((k[0], k[1], min(f[2] for f in ys), k[3], max(f[4] for f in ys)))
    return sorted(out, reverse=True)


HEAD_SHARE = .4            # the top of a person's box (head, shoulders) counts double: a face under text is the worst case


TALL_SCORE = .35           # a weaker find still counts for text when it is shaped like someone standing: the real windows
TALL_ASPECT = 1.6          # before's washer, cut off by the window frame, scores .40-.42 (box 2.8x taller than wide); what
                           # scored .31-.44 on the bank and wasn't a person (a shrub .95, a drain pipe, a leaf, a nozzle)
                           # is squat or small, and none of it reaches .35 in a 9:16 render-space frame anyway


def standing(found, shape, min_score=MIN_SCORE, low=TALL_SCORE, aspect=TALL_ASPECT):
    """found (people() at a gate <= low) -> the ones text must avoid: score >= min_score, or >= low and tall in pixels."""
    h, w = shape[:2]
    return [f for f in found if f[0] >= min_score or
            (f[0] >= low and (f[4] - f[2]) * h >= aspect * (f[3] - f[1]) * w)]


def rows(rgb, bins=24, min_score=MIN_SCORE):
    """bins floats (sum 1): where people are top to bottom in the picture, heads double; None if nobody is."""
    found = standing(people(rgb, min_score=min(min_score, TALL_SCORE)), rgb.shape, min_score)
    if not found:
        return None
    ys = (np.arange(bins * 8) + .5) / (bins * 8)
    w = np.zeros_like(ys)
    for sc, x0, y0, x1, y1 in found:
        inside = (ys >= y0) & (ys <= y1)
        head = ys <= y0 + HEAD_SHARE * (y1 - y0)
        w += sc * (x1 - x0) * inside * np.where(head, 2.0, 1.0)
    if w.sum() <= 0:
        return None
    w = w.reshape(bins, -1).sum(1)
    return w / w.sum()


def fold(profile, rgb, share=.5):
    """A text-zone profile (busy / subject rows, sum 1) with share of its weight moved onto the people in rgb."""
    r = rows(rgb, len(profile))
    if r is None:
        return profile
    out = (1 - share) * np.asarray(profile, np.float64) + share * r
    return [round(float(v), 4) for v in out / out.sum()]


CLOSE_SCORE = .35          # close-ups avoid people at a lower gate than text does: a false alarm (the washer's shadow on a
                           # curtain, .40) only moves a punch-in elsewhere; a miss is an "UP CLOSE" of a man's legs and
                           # his bucket (real windows after, 9:16 slice: whole body .40, only his top half passes .5)


def mask(rgb, shape, min_score=CLOSE_SCORE, pad=.08):
    """0..1 float map of `shape` (h, w): 1 on people (box padded by `pad` of its size each side, so what they hold or
    hang from their belt goes too), 0 elsewhere. None if nobody is there."""
    found = people(rgb, min_score=min_score)
    if not found:
        return None
    h, w = shape
    m = np.zeros((h, w), np.float32)
    for sc, x0, y0, x1, y1 in found:
        px, py = pad * (x1 - x0), pad * (y1 - y0)
        a, b = int(max(0, x0 - px) * w), int(min(1, x1 + px) * w + .999)
        c, d = int(max(0, y0 - py) * h), int(min(1, y1 + py) * h + .999)
        m[c:d, a:b] = 1
    return m
