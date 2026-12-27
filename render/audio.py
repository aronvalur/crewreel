"""Reel audio: music bed + transition sounds + optional ElevenLabs voiceover, mixed to -14 LUFS.

The bed (render/music.py) is synthesised (no licence issues) and arranged on the edit: filtered intro,
build, drop on the reveal, stripped-back end card; stereo. The mix is stereo with voice and fx centred.
Whooshes land on every cut in meta['cuts']; a soft low 'thump' marks meta['impacts'].
VO lines (meta['vo'] = [{at, text}]) are rendered with ElevenLabs when ELEVENLABS_API_KEY
is set; the bed ducks ~9 dB under the voice. Without a key the reel ships without VO.
"""
import json, os, subprocess, urllib.request
import numpy as np
from music import arrange

SR = 48000
rng = np.random.default_rng(3)


def whoosh(dur=.55):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    # sweep a one-pole lowpass cutoff up then down
    t = np.arange(n) / n
    cut = 300 + 6000 * np.sin(np.pi * t) ** 2
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        a = 1 - np.exp(-2 * np.pi * cut[i] / SR)
        acc += a * (x[i] - acc)
        y[i] = acc
    y -= np.convolve(y, np.ones(64) / 64, "same")  # remove rumble
    y = _band(y, 120, 4500)                         # no fizz above ~5 kHz: air, not hiss
    return .5 * y * np.sin(np.pi * t) ** 1.5


def thump():
    t = np.arange(int(.6 * SR)) / SR
    return .35 * np.sin(2 * np.pi * (45 + 40 * np.exp(-t * 20)) * t) * np.exp(-t * 6)


def _band(x, lo, hi):
    """Band-limit noise with a soft-edged FFT mask (no scipy needed)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))


def squeegee(dur=1.3):
    """A squeegee pulled across glass: a bright wet swish that builds, a faint rubber squeak riding it,
    and a crisp stop where the blade leaves the glass."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    swish = _band(rng.standard_normal(n), 1800, 7000) * (k ** 1.4) * np.minimum(1, (dur - t) / .03)
    f = 950 + 380 * k + 25 * np.sin(2 * np.pi * 7 * t)                   # rubber chatter: slight vibrato
    squeak = np.sin(2 * np.pi * np.cumsum(f) / SR) * .22 * np.sin(np.pi * k) ** 2 * (.6 + .4 * np.sin(2 * np.pi * 13 * t))
    y = swish / (np.abs(swish).max() + 1e-9) + squeak
    return .5 * y / (np.abs(y).max() + 1e-9)


def rinse(dur=1.9):
    """Water sheeting down a roof: soft, low-passed hiss that swells and settles."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    x = _band(rng.standard_normal(n), 250, 3200)
    x *= 1 + .25 * np.sin(2 * np.pi * 3.1 * t) * np.sin(2 * np.pi * .7 * t)   # gentle surging
    env = np.sin(np.pi * np.minimum(1, k * 1.15)) ** .7 * np.minimum(1, (dur - t) / .25)
    y = x * env
    return .45 * y / (np.abs(y).max() + 1e-9)


def surface(dur=1.2):
    """A rotary surface cleaner on concrete: water hiss with a low spinning whirr (the bar turning ~20 times a
    second), steady while it moves, soft in and out."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    hiss = _band(rng.standard_normal(n), 300, 3800)
    hiss /= np.abs(hiss).max() + 1e-9
    whirr = _band(rng.standard_normal(n), 90, 600)
    whirr /= np.abs(whirr).max() + 1e-9
    whirr *= .6 + .4 * np.sin(2 * np.pi * 21 * t)                 # the spray bar sweeping past
    env = np.minimum(1, t / .12) * np.minimum(1, (dur - t) / .2)
    y = (.7 * hiss + .5 * whirr) * env
    return .45 * y / (np.abs(y).max() + 1e-9)


SFX = {"squeegee": squeegee, "rinse": rinse, "surface": surface,
       "whoosh": lambda dur: 1.6 * whoosh(dur),   # the zoom-through cut on unaligned footage (before -> after)
       "peek": lambda dur: .6 * whoosh(dur)}      # the after's card sliding into the unaligned hook: a breath of air


def _centre(x):
    return np.stack([x, x], 1) * np.sqrt(.5)


def _sweep(x, direction=1, width=.6):
    """Equal-power pan that travels from one side to the other over the clip (a whoosh that moves)."""
    p = direction * width * np.linspace(-1, 1, len(x))
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1)


def add(buf, clip, at):
    s = max(0, int(at * SR))
    e = min(len(buf), s + len(clip))
    if e > s:
        buf[s:e] += clip[: e - s]


def tts(text, path):
    """ElevenLabs TTS. Returns True if a file was written."""
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return False
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "")
    if not voice:
        return False
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
        data=json.dumps({"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
                         "voice_settings": {"stability": .5, "similarity_boost": .75, "style": .2}}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
        f.write(r.read())
    return True


def load_audio(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


# ---------- voiceover takes: one generation holding every line, split on its pauses ----------
# One TTS call for the whole script is cheaper (one request, consistent delivery) than a call per line.

def _rms_frames(x, hop=.01):
    n = int(hop * SR)
    m = len(x) // n
    return np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(1) + 1e-12), n


def split_take(samples, n_lines, min_gap=.18):
    """Split a VO take into n_lines segments at its n_lines-1 longest pauses.
    Returns [(start_s, end_s)] trimmed to speech."""
    rms, hop = _rms_frames(samples)
    db = 20 * np.log10(rms / (rms.max() + 1e-12))
    voiced = db > -38
    idx = np.where(voiced)[0]
    if not len(idx):
        return []
    first, last = idx[0], idx[-1]
    gaps, i = [], first
    while i <= last:                                    # runs of silence inside the speech
        if not voiced[i]:
            j = i
            while j <= last and not voiced[j]:
                j += 1
            if (j - i) * hop / SR >= min_gap:
                gaps.append((j - i, i, j))
            i = j
        else:
            i += 1
    cuts = sorted(sorted(gaps, reverse=True)[: n_lines - 1], key=lambda g: g[1])
    bounds, start = [], first
    for _, a, b in cuts:
        bounds.append((start, a)); start = b
    bounds.append((start, last + 1))
    return [(a * hop / SR, b * hop / SR) for a, b in bounds]


def _syllables(w):
    import re
    w = re.sub(r"[^a-z]", "", w.lower())
    n = len(re.findall(r"[aeiouy]+", w)) - (1 if w.endswith("e") and not w.endswith("le") and len(w) > 2 else 0)
    return max(1, n)


def word_times(samples, text, min_pause=.12):
    """Estimate per-word (start, end) seconds within one spoken line, from the audio itself:
    speech time is shared out by syllable count, and pauses (commas, full stops) are skipped
    over rather than smeared across words. Good to ~0.1 s, plenty for caption highlighting."""
    words = text.split()
    rms, hop = _rms_frames(samples)
    db = 20 * np.log10(rms / (rms.max() + 1e-12))
    voiced = db > -38
    # close tiny dropouts inside words
    k = int(min_pause * SR / hop)
    v = voiced.copy()
    i = 0
    while i < len(v):
        if not v[i]:
            j = i
            while j < len(v) and not v[j]:
                j += 1
            if j - i < k and i > 0 and j < len(v):
                v[i:j] = True
            i = j
        else:
            i += 1
    if not v.any() or not words:
        return []
    # voiced runs (separated by real pauses) and phrases (separated by punctuation)
    runs, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j]:
                j += 1
            runs.append((i, j)); i = j
        else:
            i += 1
    phrases, cur = [], []
    for w in words:
        cur.append(w)
        if w[-1] in ",.;:!?":
            phrases.append(cur); cur = []
    if cur:
        phrases.append(cur)
    if len(phrases) != len(runs):                 # can't pair them up: one phrase over all speech
        phrases, runs = [words], [(runs[0][0], runs[-1][1])]
    out = []
    for ph, (ra, rb) in zip(phrases, runs):
        frames = np.arange(ra, rb)
        frames = frames[v[ra:rb]] if v[ra:rb].any() else frames
        syl = np.array([_syllables(w) for w in ph], float)
        edges = np.concatenate([[0], np.cumsum(syl) / syl.sum()]) * (len(frames) - 1)
        for w, a, b in zip(ph, edges[:-1], edges[1:]):
            fa = frames[min(len(frames) - 1, int(round(a)) + (1 if a > 0 else 0))]
            fb = frames[min(len(frames) - 1, int(round(b)))]
            out.append(dict(w=w, t0=round(float(fa * hop / SR), 3), t1=round(float((fb + 1) * hop / SR), 3)))
    return out


def take_timing(take_path, lines):
    """-> [{at, dur, words}] for each template VO line, plus the segment samples for the mix."""
    x = load_audio(take_path)
    segs = split_take(x, len(lines))
    if len(segs) != len(lines):
        raise ValueError(f"take has {len(segs)} spoken lines, template expects {len(lines)}")
    timing, clips = [], []
    for line, (a, b) in zip(lines, segs):
        clip = x[int(a * SR): int(b * SR)]
        words = word_times(clip, line["text"])
        if line.get("keep") and 0 < int(line["keep"]) < len(words):
            clip, words = _keep_words(clip, words, int(line["keep"]))
        if line.get("skip") and 0 < int(line["skip"]) < len(words):
            clip, words = _skip_words(clip, words, int(line["skip"]))
        clips.append(clip)
        timing.append(dict(at=line["at"], dur=round(len(clip) / SR, 3), words=words))
    return timing, clips


def _pause(clip, words, n):
    """Sample index of the quietest 20 ms between word n-1's end and word n's start (the take's pause there)."""
    lo, hi = int((words[n - 1]["t1"] - .05) * SR), int((words[n]["t0"] + .12) * SR)
    hop = int(.02 * SR)
    e = [np.sqrt(np.mean(clip[i:i + hop] ** 2)) for i in range(lo, max(lo + hop, hi - hop), hop // 2)]
    return min(len(clip), lo + int(np.argmin(e)) * (hop // 2) + hop // 2)


def _skip_words(clip, words, n):
    """The line from word n on (windows: "Pure water," dropped — pure water is the water-fed pole's method, not
    the squeegee's): cut in the pause before word n, 30 ms fade in, word times shifted to the new start."""
    cut = _pause(clip, words, n)
    out = clip[cut:].copy()
    f = min(len(out), int(.03 * SR))
    out[:f] *= np.linspace(0, 1, f)
    d = cut / SR
    kept = [dict(w, t0=round(max(0.0, w["t0"] - d), 3), t1=round(w["t1"] - d, 3)) for w in words[n:]]
    kept[0]["w"] = kept[0]["w"][:1].upper() + kept[0]["w"][1:]   # the caption starts a sentence ("Hadn't been ...")
    return out, kept


def _keep_words(clip, words, n):
    """The line's first n words only: cut in the quietest 20 ms between word n and n+1 (a sentence pause in the
    stock take), 30 ms fade out. Lets a template drop a claim the stock take makes ("No harsh chemicals.") that
    not every crew can stand behind, without paying for a new take."""
    cut = _pause(clip, words, n)
    out = clip[:cut].copy()
    f = min(len(out), int(.03 * SR))
    out[len(out) - f:] *= np.linspace(1, 0, f)
    kept = [dict(w) for w in words[:n]]
    kept[-1]["w"] = kept[-1]["w"].rstrip(",;:") + ("" if kept[-1]["w"].rstrip(",;:")[-1:] in ".!?" else ".")
    return out, kept   # the caption ends a sentence ("Crystal clear." not "Crystal clear,")


VO_DB = -18.0          # speech RMS before final loudness normalisation
BED_DB = -26.0         # music RMS when nobody is talking
DUCK_DB = -8.0         # extra music reduction under the voice (-> ~16 dB below VO)
FX_PEAK_DB = -14.0     # whoosh / thump peaks (momentary ~6 dB under the voice: felt, not heard)
LIFT_DB = 3.0          # music lift where a stock line is muted (the crew rewrote it): the on-screen copy reads
                       # over a fuller bed instead of a dip in the voice track; measured: the span lands level with the
                       # spoken lines around it (-17 vs -17 / -14 dB RMS); 5 dB made the music louder than the voice
LIFT_RAMP = .3         # raised-cosine ramp in/out of the lift (no pumping, no audible step)


def _db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def _active_db(x):
    """RMS over the parts that actually carry sound (speech without its pauses)."""
    rms, hop = _rms_frames(x)
    on = rms > rms.max() * 10 ** (-35 / 20)
    return 20 * np.log10(np.sqrt(np.mean(rms[on] ** 2)) + 1e-12) if on.any() else -120.0


def _gain(x, from_db, to_db):
    return x * 10 ** ((to_db - from_db) / 20)


def _envelope(x, attack=.06, release=.35):
    """Smooth 0..1 'voice present' envelope with separate attack/release (no pumping)."""
    rms, hop = _rms_frames(np.abs(x), .01)
    on = (rms > rms.max() * 10 ** (-40 / 20)).astype(float) if rms.max() > 0 else rms * 0
    a, r = np.exp(-.01 / attack), np.exp(-.01 / release)
    e, out = 0.0, np.zeros_like(on)
    for i, v in enumerate(on):
        e = (a if v > e else r) * e + (1 - (a if v > e else r)) * v
        out[i] = e
    full = np.repeat(out, hop)
    return np.pad(full, (0, max(0, len(x) - len(full))), mode="edge")[: len(x)]


def _lift(n, spans, db=None, ramp=None):
    """Gain curve (n samples): 1 outside spans, LIFT_DB inside, raised-cosine ramps that stay inside each span
    (so the lift never runs under a neighbouring spoken line)."""
    db = LIFT_DB if db is None else db
    ramp = LIFT_RAMP if ramp is None else ramp
    g = np.zeros(n)
    for a, b in spans:
        i0, i1 = max(0, int(a * SR)), min(n, int(b * SR))
        if i1 - i0 < 2:
            continue
        r = min(int(ramp * SR), (i1 - i0) // 2)
        w = np.ones(i1 - i0)
        if r > 0:
            up = .5 - .5 * np.cos(np.linspace(0, np.pi, r))
            w[:r], w[-r:] = up, up[::-1]
        g[i0:i1] = np.maximum(g[i0:i1], w)
    return 10 ** (db * g / 20)


def _echo(x):
    """Tiny room on the music bed only. Never on the voice."""
    y = x.copy()
    for d, g in ((.040, .12), (.070, .08)):
        n = int(d * SR)
        y[n:] += g * x[:-n]
    return y


def mix_stems(meta, work, vo_clips=None):
    """Levelled stems (music, fx, vo) at SR, same length. Split out so tests can check balance."""
    dur = meta["duration"]
    music = arrange(dur, meta)                     # stereo (n, 2), arranged on the edit (render/music.py)
    fx = np.zeros((len(music), 2))
    for i, c in enumerate(meta.get("cuts", [])):
        if 0 < c < dur:
            add(fx, _sweep(whoosh(), 1 if i % 2 == 0 else -1), c - .32)   # travels across, alternating direction
    for c in meta.get("impacts", []):
        if 0 < c < dur:
            add(fx, _centre(thump()), c)
    # template-specific foley that matches the reveal (meta['sfx'] = [{at, dur, kind}]), kept under the
    # whooshes: it should be felt more than heard
    for e in meta.get("sfx", []):
        if e.get("kind") in SFX and 0 <= e["at"] < dur:
            add(fx, _sweep(.55 * SFX[e["kind"]](max(.3, float(e.get("dur", 1.2)))), 1, .35), e["at"])
    vo = np.zeros(len(music))
    muted = []                                     # (start, end) s of lines the crew rewrote: lift the bed there
    lines = meta.get("vo", [])
    if vo_clips:                                   # pre-rendered take, already split per line
        for line, clip in zip(meta.get("vo", []), vo_clips):
            if line.get("drop"):                   # spoken over a section this reel doesn't have (motion.js dropProcess)
                continue
            if line.get("mute"):                   # the crew rewrote what this line says (motion.js honestVo)
                muted.append((line["at"], line["at"] + len(clip) / SR))
                continue
            fade = np.minimum(1, np.minimum(np.arange(len(clip)), np.arange(len(clip))[::-1]) / (.012 * SR))
            add(vo, clip * fade, line["at"])
    else:
        for i, line in enumerate(lines):
            if line.get("drop"):
                continue
            if line.get("mute"):
                nxt = lines[i + 1]["at"] if i + 1 < len(lines) else dur
                muted.append((line["at"], min(nxt - .2, line["at"] + 3.0)))
                continue
            p = os.path.join(work, f"vo{i}.mp3")
            try:
                if tts(line["text"], p):
                    add(vo, load_audio(p), line["at"])
            except Exception as e:  # never fail a render because of VO
                print("VO skipped:", e)
    has_vo = np.abs(vo).max() > 1e-4
    if has_vo:
        vo = _gain(vo, _active_db(vo), VO_DB)
    music = _echo(_gain(music, _db(music), BED_DB if has_vo else BED_DB + 6))
    if has_vo:
        music = music * (1 - (1 - 10 ** (DUCK_DB / 20)) * _envelope(vo))[:, None]
        music = music * _lift(len(music), muted)[:, None]
    if np.abs(fx).max() > 0:
        fx = _echo(fx * 10 ** (FX_PEAK_DB / 20) / np.abs(fx).max())
    # natural sound under the process shots (meta['nat'] = [{at, dur, path, from}], render.py), dry, centred
    nat = np.zeros(len(music))
    for seg in meta.get("nat", []):
        c = nat_clip(seg["path"], seg["from"], seg["dur"])
        if c is not None and 0 <= seg["at"] < dur:
            add(nat, c, seg["at"])
    if np.abs(nat).max() > 0:
        if has_vo:
            nat = nat * (1 - (1 - 10 ** (NAT_DUCK_DB / 20)) * _envelope(vo))
        fx = fx + nat[:, None]
    return music, fx, vo


# ---------- natural sound: the crew's own spray / surface-cleaner hiss under the process shots ----------
# Pressure-washing content lives on that sound. Only noise-like sound is kept: spectral flatness per frame in
# 300 Hz–8 kHz (spray, surface cleaner, rinse ~.3–.6; speech, a truck radio, music < .12 — measured on the real
# houston clip: intro music .07–.12, washing .41–.44), so crew chatter or a radio never reaches the reel.
NAT_DB = -30.0          # RMS of the kept spray: under the music bed (-26), felt more than heard
NAT_DUCK_DB = -12.0     # further down under the voice (broadband hiss masks speech more than music does)
NAT_FLAT = (.15, .30)   # flatness -> gate 0..1
NAT_PEAK = 10 ** (-12 / 20)


def _flatness_gain(x, n=2048):
    """Per-sample gate 0..1 from the spectral flatness of n-sample frames (half overlap), smoothed ~80 ms."""
    if len(x) < n:
        return np.zeros(len(x))
    f = np.fft.rfftfreq(n, 1 / SR)
    band = (f > 300) & (f < 8000)
    win, hop = np.hanning(n), n // 2
    g = []
    for i in range(0, len(x) - n + 1, hop):
        P = np.abs(np.fft.rfft(x[i:i + n] * win))[band] ** 2 + 1e-12
        fl = np.exp(np.mean(np.log(P))) / np.mean(P)
        g.append(np.clip((fl - NAT_FLAT[0]) / (NAT_FLAT[1] - NAT_FLAT[0]), 0, 1))
    g = np.repeat(np.array(g), hop)
    g = np.pad(g, (n // 4, max(0, len(x) - len(g) - n // 4)), mode="edge")[: len(x)]
    k = int(.08 * SR)
    return np.convolve(np.pad(g, (k // 2, k - k // 2 - 1), mode="edge"), np.ones(k) / k, mode="valid")


def _band_limit(x, lo=180.0, hi=10000.0):
    """Wind rumble and handling thumps out below lo, harsh fizz above hi (soft FFT mask)."""
    F = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.clip((f - lo * .6) / (lo * .4), 0, 1) * np.clip((hi * 1.4 - f) / (hi * .4), 0, 1)
    return np.fft.irfft(F * m, len(x))


def nat_clip(path, start, dur):
    """The gated, levelled natural sound of `path` from `start` for `dur` s, or None (no audio / nothing noise-like)."""
    try:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{max(0, start):.3f}", "-t", f"{dur:.3f}", "-i", path,
                              "-vn", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
    except OSError:
        return None
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    if len(x) < .3 * SR or np.abs(x).max() < 1e-4:
        return None
    x = _band_limit(x)
    g = _flatness_gain(x)
    kept = g > .5
    if kept.mean() < .2:                       # mostly talk / music / silence: leave the shot to the music
        return None
    x = x * g * 10 ** ((NAT_DB - _db(x[kept])) / 20)
    pk = np.abs(x).max()
    if pk > NAT_PEAK:
        x *= NAT_PEAK / pk
    r = min(int(.12 * SR), len(x) // 2)
    ramp = .5 - .5 * np.cos(np.linspace(0, np.pi, r))
    x[:r] *= ramp; x[-r:] *= ramp[::-1]
    return x


def _stereo16(x):
    x = x if x.ndim == 2 else np.repeat(x[:, None], 2, axis=1)
    return (np.clip(x, -1, 1) * 32767).astype(np.int16)


def _true_peaks(x, taps=16):
    """|x| per sample including the peaks BETWEEN samples (4x oversampled, windowed-sinc, BS.1770 style): a sample-peak
    limiter at -2.6 dBFS let windowshd's mix reach -1.1 dBTP once encoded (run 63); the overshoot is inter-sample."""
    m = x if x.ndim == 2 else x[:, None]
    n = np.arange(-taps, taps)
    pk = np.abs(m).max(1)
    for frac in (.25, .5, .75):
        k = np.sinc(n + frac) * np.hanning(2 * taps)
        k /= k.sum()
        for c in range(m.shape[1]):
            y = np.convolve(m[:, c], k[::-1], mode="full")[taps - 1: taps - 1 + len(m)]
            pk = np.maximum(pk, np.abs(y))
    return pk


def _limit(x, ceiling=10 ** (-2.6 / 20), look=.005, release=.08):
    """Look-ahead true-peak limiter: gain never lets x (between samples too) exceed ceiling; smooth release, no clicks."""
    pk = _true_peaks(x)
    need = np.minimum(1.0, ceiling / (pk + 1e-12))
    n = int(look * SR)
    # min over the look-ahead window so the gain is already down when the peak arrives
    from numpy.lib.stride_tricks import sliding_window_view
    pad = np.pad(need, (0, n), constant_values=1.0)
    g = sliding_window_view(pad, n + 1).min(axis=1)
    r = np.exp(-1 / (release * SR))
    out = np.empty_like(g)
    cur = 1.0
    for i in range(len(g)):                   # instant attack, exponential release
        cur = g[i] if g[i] < cur else r * cur + (1 - r) * g[i]
        out[i] = cur
    return x * (out[:, None] if x.ndim == 2 else out)


def _lufs(x):
    """Integrated loudness (LUFS) via ffmpeg ebur128; mono input is played on both channels."""
    import wave, tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        st = _stereo16(x)
        with wave.open(f.name, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f.name, "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    vals = [l.split()[1] for l in r.splitlines() if l.strip().startswith("I:")]
    return float(vals[-1])


def true_peak_db(path):
    """True peak (dBTP) of a file's audio as ffmpeg's ebur128 measures it, or None."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):] if "Summary:" in r else ""
    p = [l.split()[1] for l in tail.splitlines() if l.strip().startswith("Peak:")]
    try:
        return float(p[-1])
    except (IndexError, ValueError):
        return None


def normalise(x, target=-14.0, passes=6):
    """Gain to the loudness target, limit peaks to -2.6 dBFS, re-measure, correct. The AAC encode adds up to ~1.1 dB
    of true peak (real driveway bank reel: -2 dBFS wav -> -0.9 dBTP mp4); -2.6 keeps the delivered file under -1."""
    y = x
    gain = 0.0
    for _ in range(passes):
        y = _limit(x * 10 ** (gain / 20))
        err = target - _lufs(y)
        if abs(err) < .3:
            break
        gain += err
    return y


def build_mix(meta, out_wav, work, vo_clips=None):
    music, fx, vo = mix_stems(meta, work, vo_clips)
    y = normalise(music + fx + vo[:, None])[: int(meta["duration"] * SR)]
    import wave
    st = _stereo16(y)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
    return out_wav
