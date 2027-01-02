"""Camera-roll sweep: the bank's real jobs, as a contractor's phone actually hands them over.

The bank is web photos and clean 12 MP upscales. A crew's first upload is more likely a WhatsApp-forwarded JPEG, a
screenshot of the photo in the gallery (status bar + black or white bars), a portrait after next to a landscape before,
a sideways-stored iPhone photo with an EXIF turn, a tiny thumbnail, a PNG, an underexposed after, or a composite with
BEFORE / AFTER already burned in. Each variant is derived from a fetched bank set (run `realbank.py fetch` first) into
footage_cc/bank/roll_<name>/ (gitignored; testing only, never published) and rendered with its template.

usage:
  python scripts/roll.py make            # derive every roll_* set + collage_* (a collage as the only picture;
                                         # collage_grid_*: two spots of one job in a 2 x 2, run 67)
  python scripts/roll.py render [name]   # render (realbank.render: sheet + log lines) roll_* sets
  python scripts/roll.py audit [name]    # realbank's payoff + sound audit on them
"""
import os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realbank as rb
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "render"))

BANK = os.path.join(rb.CC, "bank")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(px):
    try:
        return ImageFont.truetype(FONT, px)
    except OSError:
        return ImageFont.load_default()


def fit(im, long_side):
    k = long_side / max(im.size)
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS) if k < 1 else im


def screenshot(im, dark=True, size=(1170, 2532)):
    """The photo as the gallery shows it on an iPhone, screenshotted: fitted to the width, centred, the status bar
    (time, battery) on top and the toolbar at the bottom, on black (dark mode) or white (light mode)."""
    bg, fg = ((0, 0, 0), (255, 255, 255)) if dark else ((255, 255, 255), (0, 0, 0))
    W, H = size
    c = Image.new("RGB", size, bg)
    p = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    if p.height > H * .8:
        p = im.resize((round(im.width * H * .8 / im.height), round(H * .8)), Image.LANCZOS)
    c.paste(p, ((W - p.width) // 2, (H - p.height) // 2))
    d = ImageDraw.Draw(c)
    d.text((110, 52), "9:41", fill=fg, font=font(46))
    d.rounded_rectangle((W - 160, 60, W - 80, 96), 9, outline=fg, width=4)
    d.rectangle((W - 152, 68, W - 110, 88), fill=fg)
    for i in range(4):                                   # toolbar icons (share, heart, info, bin)
        x = 140 + i * (W - 280) // 3
        d.ellipse((x - 26, H - 190, x + 26, H - 138), outline=(128, 128, 128), width=5)
    d.text((W // 2 - 140, 140), "Today  14:02", fill=fg, font=font(40))
    return c


def screenrec(src, dst, size=(1170, 2532)):
    """A clip as a phone screen recording of it playing in the gallery: fitted to the width on black, with the status
    bar, the date and a playback scrubber drawn over the bars (static UI over moving picture)."""
    import subprocess, tempfile
    ui = screenshot(Image.new("RGB", (16, 9), (0, 0, 0)), True, size).convert("RGBA")
    a = np.asarray(ui).copy()
    a[..., 3] = np.where(a[..., :3].max(axis=2) > 20, 255, 0)          # only the marks: the picture shows through
    d = ImageDraw.Draw(ui := Image.fromarray(a))
    d.rounded_rectangle((80, size[1] - 300, size[0] - 80, size[1] - 290), 5, fill=(150, 150, 150, 255))
    d.ellipse((380, size[1] - 312, 414, size[1] - 278), fill=(255, 255, 255, 255))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        ui.save(t.name)
    W, H = size
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", t.name, "-filter_complex",
                    f"[0:v]scale={W}:-2,pad={W}:{H}:0:(oh-ih)/2:black[v];[v][1:v]overlay=0:0,format=yuv420p",
                    "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-an", dst], check=True)
    os.unlink(t.name)


def fbpost(im, dark=False, size=(1170, 2532)):
    """The crew's own Facebook post, screenshotted: app bar, avatar + page name, two caption lines, the photo full width,
    reactions, the Like / Comment / Share bar and a comment under it."""
    bg, fg, mut = ((24, 25, 26), (228, 230, 235), (176, 179, 184)) if dark else ((255, 255, 255), (5, 5, 5), (101, 103, 107))
    W, H = size
    c = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(c)
    d.text((110, 52), "9:41", fill=fg, font=font(46))
    d.text((40, 160), "facebook", fill=(8, 102, 255), font=font(64))
    m = Image.new("L", (110, 110), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 109, 109), fill=255)
    c.paste(im.resize((110, 110)), (30, 330), m)
    d.text((160, 340), "Valur Exterior Cleaning", fill=fg, font=font(40))
    d.text((160, 395), "2h · Reykjavik", fill=mut, font=font(32))
    for i, line in enumerate(["Another driveway back to new! Book your spring wash now,",
                              "link in bio. #pressurewashing #beforeandafter"]):
        d.text((30, 480 + i * 56), line, fill=fg, font=font(38))
    p = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    if p.height > H - 1100:
        p = p.crop((0, (p.height - (H - 1100)) // 2, W, (p.height + H - 1100) // 2))
    c.paste(p, (0, 620))
    y = 620 + p.height + 30
    d.text((30, y), "128 reactions", fill=mut, font=font(34))
    d.text((W - 330, y), "24 comments", fill=mut, font=font(34))
    d.line((30, y + 70, W - 30, y + 70), fill=mut, width=2)
    for i, t in enumerate(["Like", "Comment", "Share"]):
        d.text((90 + i * 380, y + 100), t, fill=mut, font=font(38))
    d.text((30, y + 220), "Jon Jonsson  Looks amazing, can you do mine?", fill=fg, font=font(34))
    return c


def igpost(im, dark=False, size=(1170, 2532), n=2):
    """The crew's own Instagram carousel post, screenshotted (run 69): app bar, avatar + handle, the photo as a 4:5
    crop full width with the "1/2" counter pill on its top right corner, the like / comment / share / save row with the
    carousel dots under the photo, likes and the caption."""
    bg, fg, mut = ((0, 0, 0), (245, 245, 245), (168, 168, 168)) if dark else ((255, 255, 255), (0, 0, 0), (115, 115, 115))
    W, H = size
    c = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(c)
    d.text((110, 52), "9:41", fill=fg, font=font(46))
    d.text((40, 160), "Instagram", fill=fg, font=font(60))
    m = Image.new("L", (90, 90), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 89, 89), fill=255)
    c.paste(im.resize((90, 90)), (30, 290), m)
    d.text((140, 310), "valur.exterior", fill=fg, font=font(36))
    ph = round(W * 5 / 4)
    k = max(W / im.width, ph / im.height)
    r = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x0, y0 = (r.width - W) // 2, (r.height - ph) // 2
    p = r.crop((x0, y0, x0 + W, y0 + ph))
    pd = ImageDraw.Draw(p, "RGBA")
    pd.rounded_rectangle((W - 150, 30, W - 30, 92), 31, fill=(18, 18, 18, 190))     # the carousel counter
    pd.text((W - 120, 40), f"1/{n}", fill=(255, 255, 255), font=font(36))
    c.paste(p, (0, 410))
    y = 410 + ph + 30
    for i in range(3):
        d.ellipse((40 + i * 110, y, 100 + i * 110, y + 60), outline=fg, width=5)
    d.rectangle((W - 90, y, W - 40, y + 60), outline=fg, width=5)
    for i in range(n):                                    # carousel dots
        cx = W // 2 + (i - (n - 1) / 2) * 26
        d.ellipse((cx - 7, y + 23, cx + 7, y + 37), fill=(0, 149, 246) if i == 0 else mut)
    d.text((30, y + 100), "212 likes", fill=fg, font=font(36))
    d.text((30, y + 160), "valur.exterior  Driveway back to new. Swipe for the after!", fill=fg, font=font(34))
    return c


def burn(im, word):
    """A contractor's composite: BEFORE / AFTER in big white letters, bottom left (like the bank's own originals)."""
    im = im.copy()
    d = ImageDraw.Draw(im)
    px = max(24, im.height // 9)
    d.text((im.width * .04, im.height * .82), word, fill=(255, 255, 255), font=font(px), stroke_width=px // 18,
           stroke_fill=(0, 0, 0))
    return im


def portrait(im, cx=.5):
    w = round(im.height * 3 / 4)
    x0 = int(min(max(cx * im.width - w / 2, 0), im.width - w))
    return im.crop((x0, 0, x0 + w, im.height))


def guided(src, dst, cx=.5, seconds=5):
    """The after FILMED with the app's Film button on the before photo's ghost: an upright 9:16 clip of the after's
    middle (the ghost is the before drawn cover-fit), phone-sized, with a little hand shake. Run 73: this pair came out
    "not lined up" because only two landscape pictures were paired (ingest.footprint_window)."""
    import subprocess
    im = Image.open(src).convert("RGB")
    w = round(im.height * 9 / 16)
    x0 = int(min(max(cx * im.width - w / 2, 0), im.width - w))
    tmp = dst + ".png"
    im.crop((x0, 0, x0 + w, im.height)).resize((1080, 1920), Image.LANCZOS).save(tmp)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", tmp, "-t", str(seconds), "-r", "30",
                    "-vf", "scale=1120:1992,crop=1080:1920:20+6*sin(t*2.1):36+5*sin(t*1.7+1),format=yuv420p",
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", dst], check=True)
    os.unlink(tmp)


def square(im, side=1080):
    """Saved back from the crew's own Instagram post: a centred square, 1080 px, recompressed."""
    c = min(im.size)
    x0, y0 = (im.width - c) // 2, (im.height - c) // 2
    return im.crop((x0, y0, x0 + c, y0 + c)).resize((side, side), Image.LANCZOS)


def insta_collage(*ims, side=1080, gutter=8):
    """An Instagram before / after post: upright panels of a 1080 square with a white gutter (two, or before | during |
    after)."""
    n = len(ims)
    w = (side - gutter * (n - 1)) // n
    c = Image.new("RGB", (side, side), (255, 255, 255))
    for i, im in enumerate(ims):
        k = max(w / im.width, side / im.height)
        r = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x0, y0 = (r.width - w) // 2, (r.height - side) // 2
        c.paste(r.crop((x0, y0, x0 + w, y0 + side)), (i * (w + gutter), 0))
    return c


def grid4(cells, gutter=10, color=(255, 255, 255), side=2048, words=None):
    """A 2 x 2 collage app grid (TL, TR, BL, BR), each cell cover-cropped to one size, `gutter` px between (0 = butted);
    `words` burns a label on each cell after the crop (as the collage app does)."""
    cw = (side - gutter) // 2
    ch = cw                                                # a collage app's square cells
    c = Image.new("RGB", (cw * 2 + gutter, ch * 2 + gutter), color)
    for i, im in enumerate(cells):
        k = max(cw / im.width, ch / im.height)
        r = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x0, y0 = (r.width - cw) // 2, (r.height - ch) // 2
        cell = r.crop((x0, y0, x0 + cw, y0 + ch))
        c.paste(burn(cell, words[i]) if words else cell, ((i % 2) * (cw + gutter), (i // 2) * (ch + gutter)))
    return c


def gridn(cells, cols, rows, gutter=10, color=(255, 255, 255), side=2048, words=None):
    """A collage app's bigger grid (cells in reading order, cols x rows square cells), as grid4."""
    cw = (side - gutter * (cols - 1)) // cols
    c = Image.new("RGB", (cw * cols + gutter * (cols - 1), cw * rows + gutter * (rows - 1)), color)
    for i, im in enumerate(cells):
        k = max(cw / im.width, cw / im.height)
        r = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x0, y0 = (r.width - cw) // 2, (r.height - cw) // 2
        cell = r.crop((x0, y0, x0 + cw, y0 + cw))
        c.paste(burn(cell, words[i]) if words else cell, ((i % cols) * (cw + gutter), (i // cols) * (cw + gutter)))
    return c


def three_spots(src):
    """A job's before / after as three spots of it (its left, middle and right 30 %) -> ([b1, b2, b3], [a1, a2, a3])."""
    b, a = (Image.open(os.path.join(BANK, src, n + ".jpg")).convert("RGB") for n in ("before", "after"))
    cut = lambda im, x0, x1: im.crop((round(im.width * x0), 0, round(im.width * x1), im.height))
    xs = ((0, .3), (.35, .65), (.7, 1))
    return [cut(b, *x) for x in xs], [cut(a, *x) for x in xs]


def two_spots(src):
    """A job's before / after as two spots of it: its left and right 45 % (a gap between, so two cells side by side
    don't join up into the original photo) -> (b1, a1, b2, a2)."""
    b, a = (Image.open(os.path.join(BANK, src, n + ".jpg")).convert("RGB") for n in ("before", "after"))
    L = lambda im: im.crop((0, 0, round(im.width * .45), im.height))
    R = lambda im: im.crop((round(im.width * .55), 0, im.width, im.height))
    return L(b), L(a), R(b), R(a)


# run 67: two before / afters of one job in a 2 x 2 grid (collage.grid): name -> (bank set, template, layout, gutter,
# burn labels). rows = [b1 a1 / b2 a2], cols = [b1 b2 / a1 a2]
GRID = {"grid_rows": ("drivehd", "driveway", "rows", 10, False),
        "grid_cols": ("windowshd", "windows", "cols", 0, False),
        "grid_labels": ("roofhd", "roof", "rows", 12, True),
        # run 69: butted cells with weak seams, no divider anywhere (collage._butted)
        "grid_butted": ("drivehd", "driveway", "cols", 0, False)}


# run 74: three before / afters of one job in one picture (collage.multi): name -> (bank set, template, cols, rows,
# gutter, burn labels). 2 columns = every row is a before | after; 2 rows = befores on top, afters below
GRID6 = {"grid6_rows": ("drivehd", "driveway", 2, 3, 10, False),
         "grid6_cols": ("windowshd", "windows", 3, 2, 12, False),
         "grid6_butted": ("deckhd", "deck", 2, 3, 0, False),
         "grid6_labels": ("roofhd", "roof", 3, 2, 10, True)}


def _dt(word):
    """ffmpeg drawtext: a collage app's label, white bold with a black outline, bottom left of its panel."""
    return (f"drawtext=fontfile={FONT}:text={word}:fontsize=96:fontcolor=white:borderw=5:bordercolor=black:"
            "x=w*0.05:y=h*0.80")


VIDEO = {"collage_vidstack": "[0:v]scale=-2:960,crop=1080:960[t];[1:v]scale=-2:960,crop=1080:960[b];"
                            "color=white:s=1080x8:d=7[g];[t][g][b]vstack=3",
         "collage_vidside": "[0:v]scale=960:540[l];[1:v]scale=960:540[r];[l][r]hstack",
         # run 69: CapCut's before / after with its BEFORE / AFTER burned on each half (labels.clean_sources on clips)
         "collage_vidlabels": "[0:v]scale=-2:960,crop=1080:960," + _dt("BEFORE") + "[t];[1:v]scale=-2:960,crop=1080:960,"
                              + _dt("AFTER") + "[b];color=white:s=1080x8:d=7[g];[t][g][b]vstack=3"}


def darker(im, k=.45):
    """An underexposed after: the whole tone range down one exposure slip. A BEFORE / AFTER label burned onto the
    photo stays white (run 68): an app stamps it on after the shot, so a dim photo still carries white letters. Run 66's
    fixture darkened the letters to grey too, which labels.find doesn't read, so roll_dark kept its AFTER in the reel."""
    src = np.asarray(im.convert("RGB"))
    a = src.astype(np.float32) / 255
    out = np.clip(a ** 1.6 * k / .45 * .6, 0, 1)
    return Image.fromarray((burned_back(src, out) * 255).astype(np.uint8))


def burned_back(src, out):
    """out (0-1 float) with the white letters of src's burned labels put back: inside each label's text box (padded by
    an eighth of its height; a third reached the collage gutter next to stuccohd's AFTER and stamped a white bar on it,
    which dropped the OCR to 71), a pixel's share of the original rises with its whiteness (V 150 -> 205, low
    saturation: labels.find's own white test), so the letters and their soft edges come back and the photo behind them
    stays dim."""
    import labels
    out = out.copy()
    h, w = src.shape[:2]
    for hit in labels.find(src):
        x, y, bw, bh = hit["text_box"]
        p = max(2, round(bh / 8))
        x0, y0, x1, y1 = max(0, x - p), max(0, y - p), min(w, x + bw + p), min(h, y + bh + p)
        s = src[y0:y1, x0:x1].astype(np.float32)
        v, lo = s.max(2), s.min(2)
        sat = (v - lo) / np.maximum(v, 1) * 255
        al = (np.clip((v - 150) / 55, 0, 1) * (sat < 60))[..., None]
        out[y0:y1, x0:x1] = al * s / 255 + (1 - al) * out[y0:y1, x0:x1]
    return out


# name -> (bank set it comes from, template, {file: transform}); a missing transform copies the file as it is
V = {
    "whatsapp": ("sidinghd", "house-wash", "*", lambda im: fit(im, 1600), dict(quality=55)),
    "shotdark": ("drivehd", "driveway", "ba", lambda im: screenshot(im, True), {}),
    "shotlight": ("drivehd", "driveway", "ba", lambda im: screenshot(im, False), {}),
    "mixed": ("windowshd", "windows", "a", lambda im: portrait(im, .42), {}),
    "guided": ("sidingpo", "house-wash", "a", None, {}),      # after filmed on the before photo's ghost (9:16 clip)
    "small": ("roofhd", "roof", "*", lambda im: fit(im, 720), dict(quality=80)),
    "dark": ("stuccohd", "house-wash", "a", darker, {}),
    "burned": ("drivehd", "driveway", "ba", None, {}),
    # run 69: the same labels on a WhatsApp-size copy: white AFTER on clean concrete was missed at 1600 / 2000 px
    "burnedwa": ("drivehd", "driveway", "ba", lambda im: fit(im, 1600), dict(quality=70)),
    "sideways": ("deckhd", "deck", "*", None, {}),
    "png": ("fencehd", "house-wash", "ba", None, {}),
    "screenrec": ("sidingvid1080", "house-wash", "ba", None, {}),   # the clips, screen-recorded off the gallery
    "insta": ("drivehd", "driveway", "*", square, dict(quality=75)),
    "fbpost": ("sidinghd", "house-wash", "ba", lambda im: fbpost(im, False), dict(quality=85)),
    "igpost": ("drivehd", "driveway", "ba", lambda im: igpost(im, True), dict(quality=85)),
}
# a past job's only picture is its before / after collage (render/collage.py splits it): bank originals, uploaded alone
COLLAGE = {"collage_stucco": ("6f6af1e2-5e36-404f-8f1b-004016e20665", "house-wash", "stucco"),
           "collage_drive": ("3a3f2ce1-5d6a-499b-b900-43d53a7161f7", "driveway", "drive"),
           "collage_door": ("e179cbb3-aaf9-4804-acad-a10c9e28f0e7", "house-wash", None)}
SURFACE = {"collage_stucco": "stucco", "collage_drive": "walkway", "shotdark": "walkway", "shotlight": "walkway", "burned": "walkway", "burnedwa": "walkway", "igpost": "walkway", "png": "fence", "dark": "stucco"}


def make():
    for name, (src, tpl, which, tf, save) in V.items():
        s, d = os.path.join(BANK, src), os.path.join(BANK, "roll_" + name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for f in sorted(os.listdir(s)):
            stem, ext = os.path.splitext(f)
            if name == "guided" and stem == "after":
                guided(os.path.join(s, f), os.path.join(d, "after.mp4"))
                continue
            if name == "screenrec" and ext.lower() == ".mp4":
                screenrec(os.path.join(s, f), os.path.join(d, f))
                continue
            hit = which == "*" or (stem == "before" and "b" in which) or (stem == "after" and "a" in which)
            if ext.lower() not in (".jpg", ".jpeg", ".png") or not hit:
                shutil.copy(os.path.join(s, f), d)
                continue
            im = Image.open(os.path.join(s, f)).convert("RGB")
            if name.startswith("burned"):
                burn(tf(im) if tf else im, stem.upper()).save(os.path.join(d, stem + ".jpg"), quality=save.get("quality", 88))
            elif name == "sideways":          # stored on its side with an EXIF turn, as an iPhone held sideways does
                ex = Image.Exif()
                ex[0x0112] = 6
                im.transpose(Image.Transpose.ROTATE_90).save(os.path.join(d, f), quality=90, exif=ex)
            elif name == "png":
                im.putalpha(255)
                im.save(os.path.join(d, stem + ".png"))
            else:
                tf(im).save(os.path.join(d, stem + ".jpg"), quality=save.get("quality", 90))
        print("made", d, sorted(os.listdir(d)))
    # an Instagram before / after square as the job's only picture (the collage split + 540 px halves)
    d = os.path.join(BANK, "collage_insta")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    s = os.path.join(BANK, "sidinghd")
    insta_collage(*(Image.open(os.path.join(s, n + ".jpg")).convert("RGB") for n in ("before", "after"))).save(
        os.path.join(d, "before.jpg"), quality=78)
    print("made", d)
    d = os.path.join(BANK, "collage_three")               # before | during | after in one square
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    insta_collage(*(Image.open(os.path.join(s, n + ".jpg")).convert("RGB") for n in ("before", "action2", "after"))).save(
        os.path.join(d, "before.jpg"), quality=78)
    print("made", d)
    for name, (src, tpl, lay, gut, lab) in GRID.items():
        d = os.path.join(BANK, "collage_" + name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        b1, a1, b2, a2 = two_spots(src)
        cells = [b1, a1, b2, a2] if lay == "rows" else [b1, b2, a1, a2]
        w = ["BEFORE", "AFTER"] * 2 if lay == "rows" else ["BEFORE"] * 2 + ["AFTER"] * 2
        grid4(cells, gut, words=w if lab else None).save(os.path.join(d, "before.jpg"), quality=85)
        for f in sorted(os.listdir(os.path.join(BANK, src))):
            if f.startswith("action"):
                shutil.copy(os.path.join(BANK, src, f), d)
        print("made", d, sorted(os.listdir(d)))
    for name, (src, tpl, C, R, gut, lab) in GRID6.items():
        d = os.path.join(BANK, "collage_" + name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        B, A = three_spots(src)
        cells = [x for p in zip(B, A) for x in p] if C == 2 else B + A
        w = (["BEFORE", "AFTER"] * 3 if C == 2 else ["BEFORE"] * 3 + ["AFTER"] * 3) if lab else None
        gridn(cells, C, R, gut, words=w).save(os.path.join(d, "before.jpg"), quality=85)
        for f in sorted(os.listdir(os.path.join(BANK, src))):
            if f.startswith("action"):
                shutil.copy(os.path.join(BANK, src, f), d)
        print("made", d, sorted(os.listdir(d)))
    # run 67: the siding clips as ONE before / after video (CapCut-style): stacked 9:16 with a white bar, and side by side
    import subprocess
    s = os.path.join(BANK, "sidingvid1080")
    for name, fc in VIDEO.items():
        d = os.path.join(BANK, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(s, "before.mp4"), "-i", os.path.join(s, "after.mp4"),
                        "-filter_complex", fc, "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                        "-an", os.path.join(d, "before.mp4")], check=True)
        for f in sorted(os.listdir(s)):
            if f.startswith("action"):
                shutil.copy(os.path.join(s, f), d)
        print("made", d, sorted(os.listdir(d)))
    # run 69: a diagonal before / after (a collage app's slanted template, white gutter) as the only picture
    d = os.path.join(BANK, "collage_diagonal")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    s = os.path.join(BANK, "drivehd")
    B, A = (Image.open(os.path.join(s, n + ".jpg")).convert("RGB").resize((1080, 1350), Image.LANCZOS) for n in ("before", "after"))
    m = Image.new("L", B.size, 0)
    ImageDraw.Draw(m).polygon([(670, 0), (1080, 0), (1080, 1350), (410, 1350)], fill=255)
    B.paste(A, (0, 0), m)
    ImageDraw.Draw(B).line([(670, 0), (410, 1350)], fill="white", width=10)
    B.save(os.path.join(d, "before.jpg"), quality=85)
    for f in sorted(os.listdir(s)):
        if f.startswith("action"):
            shutil.copy(os.path.join(s, f), d)
    print("made", d, sorted(os.listdir(d)))
    for name, (raw, tpl, steps) in COLLAGE.items():
        d = os.path.join(BANK, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        shutil.copy(os.path.join(rb.CC, "raw", raw + ".jpg"), os.path.join(d, "before.jpg"))
        for f in sorted(os.listdir(os.path.join(BANK, steps))) if steps else []:
            if f.startswith("action"):
                shutil.copy(os.path.join(BANK, steps, f), d)
        print("made", d, sorted(os.listdir(d)))


def register():
    rb.SETS["collage_insta"] = ("house-wash", {})
    rb.SETS["collage_three"] = ("house-wash", {})
    rb.SETS["collage_diagonal"] = ("driveway", {})
    for name, (raw, tpl, steps) in COLLAGE.items():
        rb.SETS[name] = (tpl, {})
    for name, (src, tpl, *_r) in list(GRID.items()) + list(GRID6.items()):
        rb.SETS["collage_" + name] = (tpl, {})
    for name in VIDEO:
        rb.SETS[name] = ("house-wash", {})
    rb.SURFACE.update({"collage_grid_rows": "walkway", "collage_grid_butted": "walkway", "collage_diagonal": "walkway",
                       "collage_grid6_rows": "walkway"})
    for name, (src, tpl, *_r) in V.items():
        rb.SETS["roll_" + name] = (tpl, {})
        if name in SURFACE:
            rb.SURFACE["roll_" + name] = SURFACE[name]
    rb.SURFACE.update({n: SURFACE[n] for n in COLLAGE if n in SURFACE})


if __name__ == "__main__":
    register()
    cmd = sys.argv[1]
    grids = ["collage_" + n for n in list(GRID) + list(GRID6)] + list(VIDEO)
    names = [n if n in COLLAGE or n in grids or n in ("collage_insta", "collage_three", "collage_diagonal") else "roll_" + n.removeprefix("roll_") for n in sys.argv[2:]] or ["roll_" + n for n in V] + list(COLLAGE) + ["collage_insta", "collage_three", "collage_diagonal"] + grids
    {"make": make, "render": lambda: rb.render(names), "audit": lambda: rb.audit(names)}[cmd]()
