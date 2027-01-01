"""Real-footage test bank: openly licensed photos/clips of real exterior-cleaning jobs, for tuning the pipeline only.

NEVER in customer reels, ads, the landing page or the showcase (docs/DECISIONS.md, run 20). Downloaded into
footage_cc/ (gitignored); credits below and in docs/LOG.md. Contractor composites have BEFORE/AFTER burned in.

usage:
  python scripts/realbank.py fetch            # download + cut into footage_cc/bank/<set>/{before,after,action*}
  python scripts/realbank.py render [set ...] # render each set with its template to footage_cc/out/<set>.mp4
  python scripts/realbank.py render --feed [set ...]   # the 4:5 feed cut instead: footage_cc/out/<set>.feed.mp4
                                              # (+ <set>.sheet.jpg contact sheet) and print the pair window /
                                              # alignment / focus lines
"""
import json, os, shutil, subprocess, sys, time
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CC = os.path.join(ROOT, "footage_cc")
OV = "https://api.openverse.org/v1/images/{}/thumb/?full_size=true&compressed=false"

# id -> (credit, licence)
SRC = {
    "3a3f2ce1-5d6a-499b-b900-43d53a7161f7": ("Decorative Concrete Kingdom, Flickr", "CC BY 2.0"),
    "6d9ba356-c932-4a06-a3fd-0982baf8a8b4": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "6f6af1e2-5e36-404f-8f1b-004016e20665": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "acc0b991-6109-41af-bd03-8902a00f84f4": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "6f91d54c-ecb1-4e1c-b576-80d57ff19a17": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "0eb192c3-5048-4262-8d8a-be5aef22d12e": ("Decorative Concrete Kingdom, Flickr", "CC BY 2.0"),
    "e7d028de-5b43-407f-9020-6c7f1a34a340": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "023d9070-04bc-4494-83d4-710f7a3ff39e": ("Maplewood NJ deck series, Flickr", "CC BY-SA 2.0"),
    "f7676316-4208-4afd-b90b-1998816ef175": ("Maplewood NJ deck series, Flickr", "CC BY-SA 2.0"),
    "324be9bb-1d57-40e8-9cf4-39558318b4af": ("Maplewood NJ deck series, Flickr", "CC BY-SA 2.0"),
    "89fd1051-a878-483c-89f1-217ec24e6fbb": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "a67a2fd5-9804-4ee8-81e8-5933a923dce4": ("waynewalterberry, Flickr", "CC BY-SA 2.0"),
    "c0528382-d9f2-444e-8714-2745caebc363": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "f8d55757-909b-4a7c-9452-b2dd6556e344": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    "e179cbb3-aaf9-4804-acad-a10c9e28f0e7": ("ppressurewash, Flickr", "CC BY-SA 2.0"),
    # run 36: the first real windows set (a rope-access washer outside one window, shot from inside, same spot)
    "323db5ae-6eef-476d-a25e-4fb616da6067": ("stevendamron, Flickr", "CC BY 2.0"),
    "a959a650-f31e-45b1-9cc1-72abd20b202d": ("stevendamron, Flickr", "CC BY 2.0"),
    "dd168e6d-5159-4133-993b-0fe02adaeee4": ("stevendamron, Flickr", "CC BY 2.0"),
    "c23a5a32-6272-45e6-a083-414b559aa665": ("aqua.mech, Flickr", "CC BY 2.0"),
}
HOUSTON = ("https://archive.org/download/CommercialPressureWashingInHoustonTX/"
           "Commercial%20Pressure%20Washing%20in%20Houston%2C%20TX.mp4")   # Pressure Washing America LLC, PD mark

# set -> (template, {slot: (source id | "houston@<start s>", split)}); split: None | "top" | "bottom" | "left" | "right",
# optionally ":<px>" where the composite's divider is not at the middle (e.g. "top:500")
SETS = {
    # drive / stucco: dividers measured by render/collage.py (run 65); the middle cut left a strip of the after in the before
    "drive": ("driveway", {"before": ("3a3f2ce1-5d6a-499b-b900-43d53a7161f7", "left:477"),
                           "after": ("3a3f2ce1-5d6a-499b-b900-43d53a7161f7", "right:477"),
                           "action1": ("0eb192c3-5048-4262-8d8a-be5aef22d12e", None)}),
    "pool": ("driveway", {"before": ("acc0b991-6109-41af-bd03-8902a00f84f4", "left"),
                          "after": ("acc0b991-6109-41af-bd03-8902a00f84f4", "right"),
                          "action1": ("0eb192c3-5048-4262-8d8a-be5aef22d12e", None)}),
    "roof": ("roof", {"before": ("6d9ba356-c932-4a06-a3fd-0982baf8a8b4", "top"),
                      "after": ("6d9ba356-c932-4a06-a3fd-0982baf8a8b4", "bottom"),
                      "action1": ("e7d028de-5b43-407f-9020-6c7f1a34a340", None),
                      "action2": ("0eb192c3-5048-4262-8d8a-be5aef22d12e", None)}),
    "stucco": ("house-wash", {"before": ("6f6af1e2-5e36-404f-8f1b-004016e20665", "top:484"),
                              "after": ("6f6af1e2-5e36-404f-8f1b-004016e20665", "bottom:484"),
                              "action1": ("e7d028de-5b43-407f-9020-6c7f1a34a340", None),
                              "action2": ("6f91d54c-ecb1-4e1c-b576-80d57ff19a17", "bottom"),
                              "action3": ("0eb192c3-5048-4262-8d8a-be5aef22d12e", None)}),
    "deck": ("deck", {"before": ("023d9070-04bc-4494-83d4-710f7a3ff39e", None),
                      "after": ("f7676316-4208-4afd-b90b-1998816ef175", None),
                      "action1": ("324be9bb-1d57-40e8-9cf4-39558318b4af", None),
                      "action2": ("324be9bb-1d57-40e8-9cf4-39558318b4af", None)}),
    # siding: the first real pair shot from (nearly) the same spot -> exercises the aligned path on real pixels
    "siding": ("house-wash", {"before": ("89fd1051-a878-483c-89f1-217ec24e6fbb", "top:500"),
                              "after": ("89fd1051-a878-483c-89f1-217ec24e6fbb", "bottom:500"),
                              "action1": ("a67a2fd5-9804-4ee8-81e8-5933a923dce4", None),
                              "action2": ("e7d028de-5b43-407f-9020-6c7f1a34a340", None),
                              "action3": ("6f91d54c-ecb1-4e1c-b576-80d57ff19a17", "bottom")}),
    # run 22: more same-spot composites (fence: vinyl, same tripod-like spot; deck2: railing + boards, same spot;
    # door: siding + door, a step to the side) -> the aligned paths of house wash and deck on real pixels
    "fence": ("house-wash", {"before": ("c0528382-d9f2-444e-8714-2745caebc363", "top:509"),
                             "after": ("c0528382-d9f2-444e-8714-2745caebc363", "bottom:509"),
                             "action1": ("a67a2fd5-9804-4ee8-81e8-5933a923dce4", None),
                             "action2": ("e7d028de-5b43-407f-9020-6c7f1a34a340", None),
                             "action3": ("6f91d54c-ecb1-4e1c-b576-80d57ff19a17", "bottom")}),
    "deck2": ("deck", {"before": ("f8d55757-909b-4a7c-9452-b2dd6556e344", "top:510"),
                       "after": ("f8d55757-909b-4a7c-9452-b2dd6556e344", "bottom:510"),
                       "action1": ("324be9bb-1d57-40e8-9cf4-39558318b4af", None),
                       "action2": ("324be9bb-1d57-40e8-9cf4-39558318b4af", None)}),
    "door": ("house-wash", {"before": ("e179cbb3-aaf9-4804-acad-a10c9e28f0e7", "left:456"),
                            "after": ("e179cbb3-aaf9-4804-acad-a10c9e28f0e7", "right:456"),
                            "action1": ("a67a2fd5-9804-4ee8-81e8-5933a923dce4", None),
                            "action2": ("e7d028de-5b43-407f-9020-6c7f1a34a340", None),
                            "action3": ("6f91d54c-ecb1-4e1c-b576-80d57ff19a17", "bottom")}),
    "highrise": ("house-wash", {"before": ("houston@21", None), "action1": ("houston@30", None),
                                "action2": ("houston@44", None), "action3": ("houston@58", None),
                                "after": ("houston@74.5", None)}),
    # windows: same-spot frames of one real window (mullions = real panes for panes.py) + a soap/squeegee close-up
    "windows": ("windows", {"before": ("323db5ae-6eef-476d-a25e-4fb616da6067", None),
                            "after": ("a959a650-f31e-45b1-9cc1-72abd20b202d", None),
                            "action1": ("c23a5a32-6272-45e6-a083-414b559aa665", None),
                            "action2": ("dd168e6d-5159-4133-993b-0fe02adaeee4", None)}),
}


# photo-only jobs (a past job's camera roll: a before + an after, no process shot), derived from the sets above
for _n, _of in (("roofpo", "roof"), ("sidingpo", "siding"), ("fencepo", "fence"), ("deckpo", "deck2")):
    SETS[_n] = (SETS[_of][0], {k: v for k, v in SETS[_of][1].items() if not k.startswith("action")})
# The same jobs at a phone's resolution (12 MP, upscaled: soft, but every framing / layout decision is the one a crew's
# own photos get). The web-size originals above only ever exercise the card and stacked paths; run 42 found a frozen
# method shot, a cropped-out surface cleaner and a roof reel of a chimney that none of them could show.
PHONE = ("drive", "roof", "stucco", "fence", "deck", "windows", "siding")
for _n in PHONE:
    SETS[_n + "hd"] = (SETS[_n][0], {})   # derived in fetch() (phone): not downloaded
SETS["sidestep"] = ("house-wash", {})     # derived from siding in fetch() (sidestep): not downloaded
# one process photo and nothing else (run 59: a closer second shot of it cuts in, render.py photo_detail), per template
ONE = {"driveone": "drivehd", "sidingone": "sidinghd", "roofone": "roofhd", "deckone": "deckhd"}
for _n, _of in ONE.items():
    SETS[_n] = (SETS[_of[:-2]][0], {})   # derived in fetch() (one_photo) from the phone set
# upright phone photos (most crews hold the phone upright): a 3:4 crop of the phone set's before / after, each on its own
# spot, plus its process photo (run 63: the portrait windows pair showed the washer's boot and bucket in every proof tile)
PORT = {"windowsport": ("windowshd", .42, .40), "deckport": ("deckhd", .5, .5)}
for _n, (_of, _bx, _ax) in PORT.items():
    SETS[_n] = (SETS[_of[:-2]][0], {})   # derived in fetch() (upright) from the phone set
# the same real siding pair as two handheld landscape clips (handheld()): no real same-spot video pair exists in the bank
for _n in ("sidingvid", "sidingvid1080", "sidingvid4k"):
    SETS[_n] = ("house-wash", {})
# a crew that films the job as one long take: the siding pair at phone size + the whole 57 s Houston clip as its only
# process shot (render.more_moments cuts two or three moments of it into the empty slots)
SETS["longtake"] = ("house-wash", {})   # derived in fetch() (longtake): not downloaded
# the siding clips again, but the before first holds 10 s on another part of the wall (a crew walking along it): picked
# alone, the before's calm window is that other part; moment.pair_starts picks the one the after shows (run 53)
SETS["sidingpan"] = ("house-wash", {})  # derived in fetch() (sidingpan): not downloaded


def get(url, path):
    # curl, not urllib: Openverse refuses urllib's default client (403)
    subprocess.run(["curl", "-sfL", "-m", "120", "-o", path, url], check=True)


def fetch():
    raw = os.path.join(CC, "raw")
    os.makedirs(raw, exist_ok=True)
    for i in SRC:
        p = os.path.join(raw, i + ".jpg")
        if not os.path.exists(p):
            get(OV.format(i), p)
            time.sleep(1)
    hp = os.path.join(raw, "houston.mp4")
    if not os.path.exists(hp):
        get(HOUSTON, hp)
    for name, (_, slots) in SETS.items():
        if not slots:
            continue
        d = os.path.join(CC, "bank", name)
        os.makedirs(d, exist_ok=True)
        for slot, (src, split) in slots.items():
            if src.startswith("houston@"):
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", src.split("@")[1], "-t", "6", "-i", hp,
                                "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k",   # keep the
                                # clip's own sound: real phone clips have it, and the reel keeps the spray (audio.nat_clip)
                                os.path.join(d, slot + ".mp4")], check=True)
                continue
            im = cv2.imread(os.path.join(raw, src + ".jpg"))
            h, w = im.shape[:2]
            m = 6                                            # skip the composite's divider line
            side, _, at = (split or "").partition(":")
            c = int(at) if at else (h if side in ("top", "bottom") else w) // 2
            im = {"top": im[:c - m], "bottom": im[c + m:], "left": im[:, :c - m],
                  "right": im[:, c + m:], "": im}[side]
            cv2.imwrite(os.path.join(d, slot + ".jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    sidestep()
    phone()
    one_photo()
    upright()
    handheld("sidingvid", (1280, 720))
    handheld("sidingvid1080", (1920, 1080), walk=.04)
    handheld("sidingvid4k", (3840, 2160))
    longtake()
    sidingpan()
    print("bank ->", os.path.join(CC, "bank"))


def sidingpan():
    d, o = os.path.join(CC, "bank", "sidingvid"), os.path.join(CC, "bank", "sidingpan")
    os.makedirs(o, exist_ok=True)
    enc = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-r", "30", "-pix_fmt", "yuv420p"]
    other = os.path.join(o, "_other.mp4")                    # another part of the wall: its lower left, closer
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "1", "-i", os.path.join(d, "before.mp4"), "-t", "10", "-vf",
                    "crop=iw*0.4:ih*0.4:0:ih*0.55,scale=1280:720,setsar=1"] + enc + [other], check=True)
    for slot, parts in (("before", [other, os.path.join(d, "before.mp4"), os.path.join(d, "before.mp4")]),
                        ("after", [os.path.join(d, "after.mp4")] * 2)):
        lst = os.path.join(o, "_" + slot + ".txt")
        open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst] + enc + [os.path.join(o, slot + ".mp4")],
                       check=True)
        os.remove(lst)
    os.remove(other)
    for f in os.listdir(d):
        if f.startswith("action"):
            shutil.copy(os.path.join(d, f), os.path.join(o, f))


def longtake():
    o, d = os.path.join(CC, "bank", "longtake"), os.path.join(CC, "bank", "sidinghd")
    os.makedirs(o, exist_ok=True)
    for f in os.listdir(d):
        if f.startswith(("before", "after")):
            shutil.copy(os.path.join(d, f), os.path.join(o, f))
    shutil.copy(os.path.join(CC, "raw", "houston.mp4"), os.path.join(o, "action1.mp4"))


def phone(long_side=4032):
    for n in PHONE:
        d, o = os.path.join(CC, "bank", n), os.path.join(CC, "bank", n + "hd")
        os.makedirs(o, exist_ok=True)
        for f in os.listdir(d):
            if f.endswith(".jpg"):
                a = cv2.imread(os.path.join(d, f))
                k = long_side / max(a.shape[:2])
                cv2.imwrite(os.path.join(o, f), cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC),
                            [cv2.IMWRITE_JPEG_QUALITY, 92])


def one_photo():
    for n, of in ONE.items():
        d, o = os.path.join(CC, "bank", of), os.path.join(CC, "bank", n)
        os.makedirs(o, exist_ok=True)
        for f in ("before.jpg", "after.jpg", "action1.jpg"):
            shutil.copyfile(os.path.join(d, f), os.path.join(o, f))


def upright():
    for n, (of, bx, ax) in PORT.items():
        d, o = os.path.join(CC, "bank", of), os.path.join(CC, "bank", n)
        os.makedirs(o, exist_ok=True)
        for f, fx in (("before.jpg", bx), ("after.jpg", ax)):
            a = cv2.imread(os.path.join(d, f))
            h, w = a.shape[:2]
            cw = int(h * 3 / 4)
            x0 = int(min(max(fx * w - cw / 2, 0), w - cw))
            cv2.imwrite(os.path.join(o, f), a[:, x0:x0 + cw], [cv2.IMWRITE_JPEG_QUALITY, 92])
        shutil.copyfile(os.path.join(d, "action1.jpg"), os.path.join(o, "action1.jpg"))


def sidestep(k=.03):
    """Synthetic 'sidestep' set: the real siding pair with its after re-shot a step to the side (a mild perspective
    warp, corners moved up to 3 %). Exercises ingest.pair_window + the homography split on real pixels until a real
    step-aside landscape pair turns up. Same licence and test-only rule as its source."""
    import numpy as np
    d, o = os.path.join(CC, "bank", "siding"), os.path.join(CC, "bank", "sidestep")
    os.makedirs(o, exist_ok=True)
    a = cv2.imread(os.path.join(d, "after.jpg"))
    h, w = a.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[-k * w, k * h * .6], [w + k * w * .3, -k * h * .4], [w + k * w * .2, h + k * h * .5],
                      [-k * w * .4, h - k * h * .3]])
    cv2.imwrite(os.path.join(o, "after.jpg"), cv2.warpPerspective(a, cv2.getPerspectiveTransform(src, dst), (w, h),
                                                                  borderMode=cv2.BORDER_REFLECT), [cv2.IMWRITE_JPEG_QUALITY, 95])
    for f in os.listdir(d):
        if f.startswith(("before", "action")):
            subprocess.run(["cp", os.path.join(d, f), os.path.join(o, f)], check=True)


def shake(n, seed, deg=1.0, walk=0.0):
    """n camera poses of a phone held in two hands: slow drift + a little tremor. -> (yaw, pitch, roll in rad, scale)"""
    import numpy as np
    r, t = np.random.default_rng(seed), np.arange(n) / 30
    wave = lambda: sum(a * np.sin(2 * np.pi * (f * t + r.random())) for f, a in ((.17, .6), (.45, .25), (1.3, .1), (5.5, .025)))
    yaw, pitch, roll = (np.radians(deg) * k * (w - w[0]) for k, w in ((1, wave()), (.8, wave()), (.6, wave())))
    return yaw, pitch, roll, 1 + walk * t / t[-1]


def handheld(name, size, secs=7, deg=1.0, walk=0.0):
    """Synthetic 'video' of the real siding pair: each photo re-filmed by a phone that turns a little about its own centre
    (a true rotation homography, 65 deg lens), with sensor noise and breathing exposure. Test only, like its source."""
    import numpy as np
    d, o = os.path.join(CC, "bank", "siding"), os.path.join(CC, "bank", name)
    os.makedirs(o, exist_ok=True)
    W, H = size
    for slot, seed in (("before", 4), ("after", 21)):
        im = cv2.imread(os.path.join(d, slot + ".jpg"))
        h, w = im.shape[:2]
        g = max(W / w, H / h) * 1.09                             # the photo fills a bit more than the frame: room to move
        f = W / 2 / np.tan(np.radians(65 / 2))
        K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
        P = np.array([[g, 0, W / 2 - g * w / 2], [0, g, H / 2 - g * h / 2], [0, 0, 1.0]])
        n, r = secs * 30, np.random.default_rng(seed)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30",
                               "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                               os.path.join(o, slot + ".mp4")], stdin=subprocess.PIPE)
        noise = r.normal(0, 3, (H + 64, W + 64, 1)).astype(np.float32)
        for i, (a, b, c, z) in enumerate(zip(*shake(n, seed, deg, walk))):
            R = cv2.Rodrigues(np.array([b, a, 0.0]))[0] @ cv2.Rodrigues(np.array([0, 0, c]))[0]
            M = K @ np.diag([z, z, 1.0]) @ R @ np.linalg.inv(K) @ P
            x, y = r.integers(0, 64, 2)
            fr = cv2.warpPerspective(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
            fr = fr * (1 + .02 * np.sin(i / 40)) + noise[y:y + H, x:x + W]
            ff.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
        ff.stdin.close(); ff.wait()
    for f in os.listdir(d):
        if f.startswith("action"):
            subprocess.run(["cp", os.path.join(d, f), os.path.join(o, f)], check=True)


# what was washed (the job form's "What did you wash?", templates' SURFACES): a fence set renders as a fence job
SURFACE = {"stucco": "stucco", "fence": "fence", "fencepo": "fence", "drive": "walkway", "pool": "pooldeck"}
SURFACE.update({n + "hd": s for n, s in list(SURFACE.items()) if n + "hd" in SETS})


def render(names):
    out = os.path.join(CC, "out")
    os.makedirs(out, exist_ok=True)
    feed = "--feed" in names                    # the 4:5 feed cut (render.py --frame feed) as <set>.feed.mp4 (run 55)
    names = [n for n in names if n != "--feed"]
    for name in names or SETS:
        tpl = SETS[name][0]
        extra = []
        if name in SURFACE and os.environ.get("CREWREEL_NO_SURFACE") != "1":
            pf = os.path.join(out, name + ".params.json")
            json.dump({"surface": SURFACE[name]}, open(pf, "w"))
            extra = ["--params", pf]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "render", "render.py"), os.path.join(ROOT, "templates", tpl),
                            os.path.join(CC, "bank", name), os.path.join(out, name + (".feed" if feed else "") + ".mp4"),
                            "--vo-take", os.path.join(ROOT, "assets", "vo", tpl + "_blain.mp3")] + extra
                           + (["--frame", "feed"] if feed else []),
                           capture_output=True, text=True, env=dict(os.environ, CREWREEL_HOMOG="1"))
        keep = [l for l in r.stdout.splitlines() if l.startswith(("pair window", "align", "focus", "proof", "boards",
                                                                    "panes", "window", "colour", "close-ups", "homography", "card", "still", "nat", "stacked", "registered", "payoff", "moment", "feed", "detail", "collage", "labels", "dark after", "exposure"))]
        print(f"== {name} ({tpl}) rc={r.returncode}", *keep, sep="\n  ")
        if not r.returncode:   # one contact sheet per reel (1 frame/s, two rows): what to look at first
            base = os.path.join(out, name + (".feed" if feed else ""))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", base + ".mp4", "-vf",
                            "fps=1,scale=216:-1,tile=10x2", "-frames:v", "1", base + ".sheet.jpg"])
        if r.returncode:
            print(r.stderr[-800:])


# The pay-off audit's bar (render.Payoff, DECISIONS run 52/53): the after keeps its light and isn't under plates, and is on
# screen long enough to be seen. Its luma is NOT compared with the before's: clean wood is darker than grey weathered wood.
PAYOFF_BAR = dict(keep=.9, low=.8, covered=.2, secs=2.0)


def payoff_faults(pay):
    """What a reel's payoff (<reel>.meta.json) misses of the bar; [] = passes."""
    a = (pay or {}).get("after")
    if not a:
        return ["the after is never measured on screen (no full-frame or card layer before the end card)"]
    out = []
    if a["secs"] < PAYOFF_BAR["secs"]:
        out.append(f"after on screen {a['secs']} s")
    if a["keep"] < PAYOFF_BAR["keep"] or a["low"] < PAYOFF_BAR["low"]:
        out.append(f"after keeps {a['keep']:.0%} of its light (10th pct {a['low']:.0%})")
    if a["covered"] > PAYOFF_BAR["covered"]:
        out.append(f"{a['covered']:.0%} of the after under plates")
    return out


# The delivered sound (DECISIONS standing "Mix targets"): -14 LUFS, true peak under -1.5 dBTP, measured on the mp4 itself
# (the AAC encode adds true peak; run 63 found windowshd at -1.1).
SOUND_BAR = dict(lufs=-14.0, tol=1.0, tp=-1.5)


def sound(mp4):
    """(integrated LUFS, true peak dBTP) of a reel's audio, or None when it has none."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):] if "Summary:" in r else ""
    i = [l.split()[1] for l in tail.splitlines() if l.strip().startswith("I:")]
    p = [l.split()[1] for l in tail.splitlines() if l.strip().startswith("Peak:")]
    return (float(i[-1]), float(p[-1])) if i and p else None


def sound_faults(s):
    if not s:
        return ["no audio"]
    out = []
    if abs(s[0] - SOUND_BAR["lufs"]) > SOUND_BAR["tol"]:
        out.append(f"loudness {s[0]:.1f} LUFS")
    if s[1] > SOUND_BAR["tp"]:
        out.append(f"true peak {s[1]:.1f} dBTP")
    return out


DARK = {"roll_dark"}      # the only reel whose after is darker than its before on purpose (roll.py darker)


def dark_faults(name, path):
    """The dark-after hint (run 66) fires on the darkened roll set and on no honest bank / camera-roll reel."""
    if not os.path.exists(path):
        return []
    rep = json.load(open(path))
    has = any(w.get("code") == "dark_after" for w in (rep.get("after") or {}).get("warnings", []))
    if has and name not in DARK:
        return ["dark-after hint on an honest after"]
    if not has and name in DARK:
        return ["darkened after got no dark-after hint"]
    return []


LABELLED = ("roll_burned", "roll_burnedwa", "roll_igpost", "collage_vidlabels")     # roll sets with BEFORE / AFTER burned on (scripts/roll.py)


def label_faults(name, path):
    """Run 69: the camera-roll sets with burned BEFORE / AFTER labels get both cropped off (a missed one shows in the
    reel next to our own chip)."""
    if name not in LABELLED or not os.path.exists(path):
        return []
    rep = json.load(open(path))
    return [f"burned label left on the {n}" for n in ("before", "after")
            if not ((rep.get(n) or {}).get("labels") or {}).get("crop")]


GUIDED = ("roll_guided",)          # an after filmed on the before photo's ghost (scripts/roll.py guided)


def guided_faults(name, path):
    """A camera-roll before photo + an after filmed lined up with the Film button must come out lined up (run 73)."""
    if name not in GUIDED or not os.path.exists(path):
        return []
    rep = json.load(open(path))
    return ["filmed-on-the-ghost after came out 'not lined up'"
            for w in (rep.get("after") or {}).get("warnings", []) if w.get("code") == "not_lined_up"]


def audit(names):
    """Every rendered bank reel against the pay-off bar: one line each, exit 1 if any fails (run after render)."""
    out, bad = os.path.join(CC, "out"), 0
    for name in names or SETS:
        f = os.path.join(out, name + ".meta.json")
        if not os.path.exists(f):
            continue
        pay = json.load(open(f)).get("payoff")
        snd = sound(os.path.join(out, name + ".mp4"))
        faults = payoff_faults(pay) + sound_faults(snd) + dark_faults(name, os.path.join(out, name + ".footage.json")) \
            + label_faults(name, os.path.join(out, name + ".footage.json")) \
            + guided_faults(name, os.path.join(out, name + ".footage.json"))
        a, b = (pay or {}).get("after") or {}, (pay or {}).get("before") or {}
        print(f"{'FAIL' if faults else 'ok  '} {name:14s} after {a.get('secs', 0):4.1f} s keep {a.get('keep', 0):.0%} "
              f"share {a.get('share', 0):.0%} luma {a.get('luma', 0):3.0f} | before keep {b.get('keep', 0):.0%} luma {b.get('luma', 0):3.0f}"
              + (f" | {snd[0]:.1f} LUFS {snd[1]:.1f} dBTP" if snd else "")
              + ("  <- " + "; ".join(faults) if faults else ""))
        bad += bool(faults)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": lambda: fetch(), "render": lambda: render(sys.argv[2:]), "audit": lambda: audit(sys.argv[2:])}[sys.argv[1]]()
