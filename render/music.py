"""Music bed that follows the edit, in stereo.

An agency edit hits the drop on the reveal. So the bed is arranged from the template's META instead of looping:

  intro   0 .. build      pad + arp through a closed filter, soft hats, no kick (room for the hook + VO)
  build   last bar        filter opens, clap roll 8ths -> 16ths, noise riser, a 1/16 breath before the drop
  drop    reveal .. end   kick, clap on 2 & 4, hats, bass, bright arp, a soft crash; pad + bass duck to the kick
  outro   end card ..     drums out, last chord rings, fade

The beat grid is phased so a bar downbeat lands exactly on the reveal (meta['impacts'][0]); the tempo
(96-112 bpm) is picked so the end card also starts on a beat. Deterministic: same meta -> same samples.
Synthesised (no licence questions) until there's a library.
"""
import numpy as np

SR = 48000
# Chords in C: bass root, then a mid-register triad voicing (voice-led, so changes stay smooth).
CH = {"C": (130.81, (196.00, 261.63, 329.63)), "G": (98.00, (196.00, 246.94, 293.66)),
      "Am": (110.00, (220.00, 261.63, 329.63)), "F": (87.31, (220.00, 261.63, 349.23)),
      "Em": (82.41, (196.00, 246.94, 329.63))}
# Variety: a contractor posting every week shouldn't hear the same bed every time. A per-job seed picks one of
# each; the empty seed is the reference sound (first of each). All are major-key 'uplifting' loops.
PROGRESSIONS = [("Am", "F", "C", "G"), ("C", "G", "Am", "F"), ("F", "G", "Em", "Am"), ("C", "Am", "F", "G")]
KEYS = [0, 2, -3, 3, -2]                        # semitone shifts from C, kept in a warm register
ARPS = [(0, 1, 2, 3, 3, 2, 1, 0), (0, 1, 2, 3, 0, 1, 2, 3), (0, 2, 1, 3, 0, 2, 1, 3)]
TEMPOS = [104, 98, 110]                         # preferred tempo; grid() still snaps the end card to a beat


def style(seed=""):
    """seed (job id) -> dict(chords, arp, tempo). '' -> reference style."""
    import zlib
    h = zlib.crc32(str(seed).encode()) if seed else 0
    pick = lambda opts, k: opts[(h >> k) % len(opts)] if seed else opts[0]
    shift = 2 ** (pick(KEYS, 0) / 12)
    prog = pick(PROGRESSIONS, 5)
    chords = [(CH[c][0] * shift, tuple(f * shift for f in CH[c][1])) for c in prog]
    return dict(chords=chords, arp=pick(ARPS, 10), tempo=pick(TEMPOS, 15), name=f"{'-'.join(prog)} {pick(KEYS, 0):+d}")


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def _band(x, lo, hi):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1 / SR)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * (m[:, None] if x.ndim == 2 else m), x.shape[0], axis=0)


def _pan(x, p):
    """Equal-power pan, p in -1 (left) .. 1 (right) -> (n, 2)."""
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1)


def _add(buf, clip, at):
    s = int(round(at * SR))
    a = max(0, -s)
    s = max(0, s)
    e = min(len(buf), s + len(clip) - a)
    if e > s:
        buf[s:e] += clip[a: a + e - s]


# ---------- voices ----------

def _saw(f, t, n=9):
    """Band-limited soft saw (1/k harmonics, rolled off) — warmer than stacked sines."""
    return sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-k / 6) for k in range(1, n + 1))


def pad(freqs, dur):
    t = _t(dur)
    env = np.minimum(1, t / .35) * np.minimum(1, np.maximum(0, dur - t) / .25)
    L = sum(_saw(f * .996, t) + .5 * np.sin(2 * np.pi * f * .5 * t) for f in freqs)
    R = sum(_saw(f * 1.004, t + .003) + .5 * np.sin(2 * np.pi * f * .5 * t) for f in freqs)
    return np.stack([L, R], 1) * env[:, None] / len(freqs)


def pluck(f, dur=.45):
    t = _t(dur)
    w = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, 1), (2, .45), (3, .2), (4, .1)))
    return w * np.minimum(1, t / .003) * np.exp(-t / .14)


def bass(f, dur):
    t = _t(dur)
    w = np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * 2 * f * t) + .08 * np.sin(2 * np.pi * 3 * f * t)
    return w * np.minimum(1, t / .006) * np.minimum(1, np.maximum(0, dur - t) / .03) * np.exp(-t / 1.2)


def kick():
    t = _t(.4)
    body = np.sin(2 * np.pi * np.cumsum(48 + 90 * np.exp(-t * 28)) / SR) * np.exp(-t * 9)
    click = np.random.default_rng(11).standard_normal(len(t)) * np.exp(-t * 400) * .25
    return body + _band(click, 1500, 6000)


def clap(rng):
    t = _t(.28)
    n = _band(rng.standard_normal(len(t)), 900, 5000)
    env = sum(np.exp(-np.maximum(0, t - d) * 90) * (t >= d) for d in (0, .011, .022)) / 3 + np.exp(-t * 18) * .5
    return n * env


def hat(rng, open_=False):
    t = _t(.22 if open_ else .05)
    return _band(rng.standard_normal(len(t)), 6500, 11000) * np.exp(-t * (14 if open_ else 70))


def crash(rng):
    t = _t(2.2)
    return _band(rng.standard_normal((len(t), 2)), 3000, 10000) * (np.exp(-t * 1.8) * np.minimum(1, t / .004))[:, None]


def riser(rng, dur):
    t = _t(dur)
    k = t / dur
    x = rng.standard_normal(len(t))
    lo = _band(x, 300, 1500)
    hi = _band(x, 2500, 8000)
    return (lo * (1 - k) + hi * k) * k ** 2.2


# ---------- arrangement ----------

def grid(duration, meta, centre=104):
    """-> (bpm, drop, end): bar downbeat on the reveal, end card on a beat."""
    meta = meta or {}
    drop = next((x for x in meta.get("impacts", []) if 1.0 < x < duration - 1.0), duration * .45)
    later = [c for c in meta.get("cuts", []) if drop + 1.0 < c < duration - .5]
    end = later[-1] if later else max(drop + 1.0, duration - 3.0)
    err = lambda b: abs((end - drop) * b / 60 - round((end - drop) * b / 60))     # in beats
    near = [b for b in range(96, 113) if err(b) < .15]          # end card within ~80 ms of a beat
    best = min(near, key=lambda b: abs(b - centre)) if near else min(range(96, 113), key=err)
    beat = 60 / best
    end = drop + round((end - drop) / beat) * beat
    return best, drop, end


def arrange(duration, meta=None):
    """Stereo bed (n, 2), peak-normalised to ~0.7. Sections from the edit (see module doc)."""
    st = style((meta or {}).get("seed", ""))
    bpm, drop, end = grid(duration, meta, st["tempo"])
    beat = 60 / bpm
    bar = 4 * beat
    rng = np.random.default_rng(7)
    n = int(duration * SR) + SR
    harm = np.zeros((n, 2))        # pad + arp: filtered in the intro
    low = np.zeros((n, 2))         # bass: ducked by the kick
    drums = np.zeros((n, 2))
    kicks = []
    build0 = drop - bar
    first = drop - bar * np.ceil(drop / bar)               # first bar start (<= 0), downbeat-aligned to the drop
    pos, k = first, 0
    while pos < duration:
        root, tri = st["chords"][k % 4]
        _add(harm, .22 * pad(tri, bar + .2), pos)
        up = [tri[0], tri[1], tri[2], tri[0] * 2]
        for j, f in enumerate(up[i] for i in st["arp"]):      # eighth-note arp, ping-pong
            at = pos + j * beat / 2
            f *= 2
            g = .16 * (1 if j % 2 == 0 else .62) * (.6 if at >= end else 1)
            _add(harm, _pan(pluck(f), -.45 if j % 2 == 0 else .45) * g, at)
        for j in range(4):
            at = pos + j * beat
            if drop - 1e-6 <= at < end:                      # drop: kick, clap, hats, bass
                kicks.append(at)
                _add(drums, _pan(.9 * kick(), 0), at)
                if j in (1, 3):
                    _add(drums, _pan(.24 * clap(rng), .08 if j == 1 else -.08), at)
                _add(drums, _pan(.045 * hat(rng), .3), at)
                _add(drums, _pan(.055 * hat(rng, True), .3), at + beat / 2)
                for h in range(2):
                    _add(low, _pan(.30 * bass(root, beat / 2 - .02), 0), at + h * beat / 2)
            elif at < build0 - 1e-6:                         # intro: soft offbeat hats, a held root
                _add(drums, _pan(.025 * hat(rng), .3), at + beat / 2)
                if j == 0:
                    _add(low, _pan(.16 * bass(root, bar - .05), 0), at)
            elif at < drop:                                  # build: clap roll, held root
                steps = 2 if at < build0 + 2 * beat else 4
                for s in range(steps):
                    sub = at + s * beat / steps
                    if sub < drop - beat / 4 + 1e-6:          # leave a 1/16 breath before the drop
                        _add(drums, _pan(.10 * (.5 + .5 * (sub - build0) / bar) * clap(rng), 0), sub)
                if j == 0:
                    _add(low, _pan(.16 * bass(root, bar - .05), 0), at)
            elif at >= end and j == 0 and at < end + beat / 2:   # end card: one soft kick to land it
                _add(drums, _pan(.45 * kick(), 0), at)
        pos += bar
        k += 1
    _add(drums, .2 * np.stack([riser(rng, bar), riser(rng, bar)], 1), build0)
    _add(drums, .16 * crash(rng), drop)

    t = np.arange(n) / SR
    # filter sweep: closed (dark) intro, opens through the build, fully bright from the drop on
    open_ = np.clip((t - build0) / bar, 0, 1) ** 1.5
    open_ = np.maximum(open_, .15 * np.clip(t / max(build0, .1), 0, 1))
    dark = _band(harm, 30, 1100)
    harm = dark * (1 - open_)[:, None] + harm * open_[:, None]
    # breath: the music drops out for the last 1/16 before the drop, so the reveal lands on silence -> hit
    breath = 1 - .85 * np.clip(1 - np.abs(t - (drop - beat / 8)) / (beat / 8), 0, 1)
    # sidechain: pad + bass duck under every kick (the 'pump' that makes it sound produced, kept gentle)
    sc = np.ones(n)
    for kt in kicks:
        s = int(kt * SR)
        m = min(n - s, int(beat * SR))
        if m > 0:
            u = np.arange(m) / SR
            sc[s:s + m] = np.minimum(sc[s:s + m], 1 - .45 * np.exp(-u / (beat * .28)))
    out = (harm * .9 + low) * (sc * breath)[:, None] + drums * breath[:, None]
    out = out[: int(duration * SR)]
    t = t[: len(out)]
    out *= (np.minimum(1, t / .6) * np.minimum(1, np.maximum(0, duration - t) / 1.6))[:, None]
    out -= out.mean(0)
    return .7 * out / (np.abs(out).max() + 1e-9)
