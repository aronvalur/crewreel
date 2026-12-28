"""Camera-roll sweep: the bank's real jobs, as a contractor's phone actually hands them over.

The bank is web photos and clean 12 MP upscales. A crew's first upload is more likely a WhatsApp-forwarded JPEG, a
screenshot of the photo in the gallery (status bar + black or white bars), a portrait after next to a landscape before,
a sideways-stored iPhone photo with an EXIF turn, a tiny thumbnail, a PNG, an underexposed after, or a composite with
BEFORE / AFTER already burned in. Each variant is derived from a fetched bank set (run `realbank.py fetch` first) into
footage_cc/bank/roll_<name>/ (gitignored; testing only, never published) and rendered with its template.

usage:
  python scripts/roll.py make            # derive every roll_* set
  python scripts/roll.py render [name]   # render (realbank.render: sheet + log lines) roll_* sets
  python scripts/roll.py audit [name]    # realbank's payoff + sound audit on them
"""
import os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realbank as rb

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


def darker(im, k=.45):
    a = np.asarray(im).astype(np.float32) / 255
    return Image.fromarray((np.clip(a ** 1.6 * k / .45 * .6, 0, 1) * 255).astype(np.uint8))


# name -> (bank set it comes from, template, {file: transform}); a missing transform copies the file as it is
V = {
    "whatsapp": ("sidinghd", "house-wash", "*", lambda im: fit(im, 1600), dict(quality=55)),
    "shotdark": ("drivehd", "driveway", "ba", lambda im: screenshot(im, True), {}),
    "shotlight": ("drivehd", "driveway", "ba", lambda im: screenshot(im, False), {}),
    "mixed": ("windowshd", "windows", "a", lambda im: portrait(im, .42), {}),
    "small": ("roofhd", "roof", "*", lambda im: fit(im, 720), dict(quality=80)),
    "dark": ("stuccohd", "house-wash", "a", darker, {}),
    "burned": ("drivehd", "driveway", "ba", None, {}),
    "sideways": ("deckhd", "deck", "*", None, {}),
    "png": ("fencehd", "house-wash", "ba", None, {}),
    "screenrec": ("sidingvid1080", "house-wash", "ba", None, {}),   # the clips, screen-recorded off the gallery
}
SURFACE = {"shotdark": "walkway", "shotlight": "walkway", "burned": "walkway", "png": "fence", "dark": "stucco"}


def make():
    for name, (src, tpl, which, tf, save) in V.items():
        s, d = os.path.join(BANK, src), os.path.join(BANK, "roll_" + name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for f in sorted(os.listdir(s)):
            stem, ext = os.path.splitext(f)
            if name == "screenrec" and ext.lower() == ".mp4":
                screenrec(os.path.join(s, f), os.path.join(d, f))
                continue
            hit = which == "*" or (stem == "before" and "b" in which) or (stem == "after" and "a" in which)
            if ext.lower() not in (".jpg", ".jpeg", ".png") or not hit:
                shutil.copy(os.path.join(s, f), d)
                continue
            im = Image.open(os.path.join(s, f)).convert("RGB")
            if name == "burned":
                burn(im, stem.upper()).save(os.path.join(d, f), quality=88)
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


def register():
    for name, (src, tpl, *_r) in V.items():
        rb.SETS["roll_" + name] = (tpl, {})
        if name in SURFACE:
            rb.SURFACE["roll_" + name] = SURFACE[name]


if __name__ == "__main__":
    register()
    cmd, names = sys.argv[1], ["roll_" + n.removeprefix("roll_") for n in sys.argv[2:]] or ["roll_" + n for n in V]
    {"make": make, "render": lambda: rb.render(names), "audit": lambda: rb.audit(names)}[cmd]()
