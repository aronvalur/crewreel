"""Voiceover + mix: lines split from one take, words timed from the audio, voice on top, -14 LUFS."""
import os, sys, subprocess
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import audio  # noqa: E402

TAKE = os.path.join(ROOT, "assets/vo/driveway_blain.mp3")
LINES = [{"at": .4, "text": "Years of grime, gone in one visit."},
         {"at": 3.4, "text": "Surface cleaner, then a soft rinse."},
         {"at": 8.6, "text": "Same day."},
         {"at": 12.4, "text": "Get your free quote at the link."}]
META = {"duration": 15, "cuts": [3, 8, 12], "impacts": [8.05], "vo": LINES}


def tone_take(spans, sr=audio.SR):
    """Synthetic 'speech': bursts of noise at the given (start, end) seconds."""
    x = np.zeros(int((spans[-1][1] + .5) * sr))
    rng = np.random.default_rng(0)
    for a, b in spans:
        x[int(a * sr):int(b * sr)] = rng.standard_normal(int(b * sr) - int(a * sr)) * .3
    return x


def test_split_take_uses_the_longest_pauses():
    x = tone_take([(.2, 1.0), (1.25, 1.6), (2.6, 3.0), (3.9, 4.5)])   # 0.25 s comma pause + two 0.9 s gaps
    segs = audio.split_take(x, 3)
    assert len(segs) == 3
    assert abs(segs[0][1] - 1.6) < .03 and abs(segs[1][0] - 2.6) < .03 and abs(segs[2][0] - 3.9) < .03


def test_words_after_a_pause_start_after_it():
    x = tone_take([(0, .8), (1.2, 1.8)])
    w = audio.word_times(x, "Soft rinse. No chemicals.")
    assert [d["w"] for d in w] == ["Soft", "rinse.", "No", "chemicals."]
    assert w[1]["t1"] <= .85 and w[2]["t0"] >= 1.15


@pytest.mark.skipif(not os.path.exists(TAKE), reason="no cached VO take")
def test_real_take_timing_and_mix_balance(tmp_path):
    timing, clips = audio.take_timing(TAKE, LINES)
    assert len(timing) == 4 and timing[2]["words"][0]["w"] == "Same"
    assert timing[0]["dur"] > 1.8 and timing[1]["dur"] > 1.8 and .4 < timing[2]["dur"] < 1   # split between the lines, not in "grime, gone"
    assert all(t["dur"] < 4 for t in timing)
    music, fx, vo = audio.mix_stems(META, str(tmp_path), clips)
    speaking = audio._envelope(vo) > .5
    assert audio._active_db(vo) - audio._db(music[speaking]) > 12      # voice clearly on top of the bed
    out = audio.build_mix(META, str(tmp_path / "m.wav"), str(tmp_path), clips)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    I = float([l.split()[1] for l in r.splitlines() if l.strip().startswith("I:")][-1])
    peak = float([l.split()[1] for l in r.splitlines() if l.strip().startswith("Peak:")][-1])
    assert abs(I + 14) < .6 and peak < -1.4
    # what's delivered is AAC at 256k (render.py): its encode adds true peak (this take -1.5 dBTP with the old -2 dBFS
    # ceiling; the busier real driveway bank mix reached -0.9). Keep ~.8 dB of margin under the -1 dBTP spec
    m4a = str(tmp_path / "m.m4a")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-c:a", "aac", "-b:a", "256k", m4a], check=True)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", m4a, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    assert float([l.split()[1] for l in r.splitlines() if l.strip().startswith("Peak:")][-1]) < -1.8


def test_reveal_foley_lands_on_its_wipe_and_stays_under_the_whooshes(tmp_path):
    """meta['sfx'] puts the squeegee / rinse sound exactly over the reveal; it is subtle (peak below the cut
    whoosh) and the squeegee stops crisply when the blade leaves the glass."""
    meta = {"duration": 6.0, "cuts": [1.0], "impacts": [], "vo": [],
            "sfx": [{"at": 2.0, "dur": 1.3, "kind": "squeegee"}, {"at": 4.0, "dur": 1.5, "kind": "rinse"}, {"at": 5, "kind": "nope"}]}
    _, fx, _ = audio.mix_stems(meta, str(tmp_path))
    SR = audio.SR
    seg = lambda a, b: np.abs(fx[int(a * SR):int(b * SR)])
    assert seg(2.2, 3.2).max() > 5 * seg(1.5, 1.9).max() + 1e-6        # nothing before, sound during
    assert seg(4.3, 5.2).max() > 0
    assert seg(2.0, 3.3).max() < seg(.6, 1.0).max()                    # whoosh stays the loudest fx
    s, SR = audio.squeegee(1.3), audio.SR
    tail, body = np.abs(s[-int(.01 * SR):]).max(), np.abs(s[int(.9 * SR):int(1.25 * SR)]).max()
    assert body > .2 and tail < body                                   # builds, then a crisp stop


def test_whooshes_travel_across_the_stereo_field(tmp_path):
    """Cut whooshes pan from one side to the other (alternating), the impact thump stays centred."""
    meta = {"duration": 5.0, "cuts": [1.0, 3.0], "impacts": [], "vo": []}
    _, fx, _ = audio.mix_stems(meta, str(tmp_path))
    SR = audio.SR
    e = lambda a, b, ch: np.sqrt(np.mean(fx[int(a * SR):int(b * SR), ch] ** 2))
    assert e(.70, .85, 0) > e(.70, .85, 1) and e(.95, 1.15, 1) > e(.95, 1.15, 0)     # first: left -> right
    assert e(2.70, 2.85, 1) > e(2.70, 2.85, 0)                                       # second: right -> left
    _, fx2, _ = audio.mix_stems({"duration": 3.0, "cuts": [], "impacts": [1.0], "vo": []}, str(tmp_path))
    assert np.allclose(fx2[:, 0], fx2[:, 1])


def test_muted_vo_line_is_silent_and_the_rest_keep_their_place(tmp_path):
    """motion.js honestVo mutes a stock line whose text the crew rewrote; the take is still split over every line
    (so the others keep their words), the muted one just isn't mixed."""
    timing, clips = audio.take_timing(TAKE, LINES)
    meta = dict(META, vo=[dict(l, mute=(i == 1)) for i, l in enumerate(LINES)])
    _, _, vo = audio.mix_stems(meta, str(tmp_path), clips)
    sr = audio.SR
    seg = lambda a, b: np.abs(vo[int(a * sr):int(b * sr)]).max()
    assert seg(LINES[1]["at"] + .1, LINES[1]["at"] + timing[1]["dur"] - .1) < 1e-4    # the method line: silent
    assert seg(LINES[0]["at"], LINES[0]["at"] + timing[0]["dur"]) > .05                 # the hook line still speaks
    assert seg(LINES[3]["at"], LINES[3]["at"] + timing[3]["dur"]) > .05


def test_muted_line_lifts_the_bed_there_and_only_there(tmp_path):
    """A muted stock line left ~3 s of quiet bed under the crew's own copy: the music lifts by LIFT_DB inside that
    line's span (smooth ramps, no step), stays put elsewhere, and never runs under the next spoken line."""
    timing, clips = audio.take_timing(TAKE, LINES)
    plain, _, _ = audio.mix_stems(META, str(tmp_path), clips)
    meta = dict(META, vo=[dict(l, mute=(i == 1)) for i, l in enumerate(LINES)])
    music, _, vo = audio.mix_stems(meta, str(tmp_path), clips)
    sr = audio.SR
    a, b = LINES[1]["at"], LINES[1]["at"] + timing[1]["dur"]
    db = lambda x, s, e: audio._db(x[int(s * sr):int(e * sr)])
    bed = db(plain, a + .5, b - .5)                                  # in the plain mix the voice ducked this span
    assert db(music, a + .5, b - .5) - bed > audio.LIFT_DB + 3      # un-ducked and lifted: a full bed under the copy
    g = audio._lift(len(music), [(a, b)])
    assert abs(20 * np.log10(g[int((a + b) / 2 * sr)]) - audio.LIFT_DB) < 1e-6
    assert g[int((a - .01) * sr)] == 1 and g[int(LINES[2]["at"] * sr)] == 1      # nothing outside the span
    assert np.abs(np.diff(20 * np.log10(g))).max() < .01                         # ramps, no step
    c, d = LINES[2]["at"], LINES[2]["at"] + timing[2]["dur"]
    assert abs(db(music, c, d) - db(plain, c, d)) < .5              # the next spoken line's bed is untouched
    speaking = audio._envelope(vo) > .5
    assert audio._active_db(vo) - audio._db(music[speaking]) > 12    # voice still clearly on top


def test_keep_drops_the_end_of_a_stock_line_in_its_pause():
    """keep: n plays the line's first n words (house wash on stucco stops before "Safe on siding"). Cut in the pause
    after word n, nothing of the next word left, faded."""
    lines = [dict(l) for l in LINES]
    lines[1]["keep"] = 2
    timing, clips = audio.take_timing(TAKE, lines)
    full_t, full_c = audio.take_timing(TAKE, LINES)
    assert [w["w"] for w in timing[1]["words"]] == ["Surface", "cleaner."]   # the caption ends a sentence (run 52)
    words = full_t[1]["words"]
    cut = len(clips[1]) / audio.SR
    assert words[1]["t1"] - .05 <= cut <= words[2]["t0"] + .12 and timing[1]["dur"] == round(cut, 3)
    assert abs(clips[1][-1]) < 1e-3                                         # faded, no click
    assert len(clips[0]) == len(full_c[0]) and len(clips[3]) == len(full_c[3])   # the other lines untouched


def test_skip_drops_the_start_of_a_stock_line_in_its_pause():
    """skip: n plays the line from word n on (a stock line opening on a method the crew didn't use): cut in the
    pause after word n-1, faded in, word times shifted to the new start. (Was windows' "Pure water," until its
    run-37 re-record; the driveway take's "Surface cleaner," pause tests the same cut.)"""
    take, lines = TAKE, [dict(l) for l in LINES]
    full_t, full_c = audio.take_timing(take, lines)
    timing, clips = audio.take_timing(take, [dict(l, skip=2) if i == 1 else l for i, l in enumerate(lines)])
    w = timing[1]["words"]
    assert w[0]["w"] == "Then" and 0 <= w[0]["t0"] < .2                    # starts right away, capitalised
    d = (len(full_c[1]) - len(clips[1])) / audio.SR
    fw = full_t[1]["words"]
    assert fw[1]["t1"] - .05 <= d <= fw[2]["t0"] + .12
    assert abs(clips[1][0]) < 1e-3 and abs(w[-1]["t1"] - (fw[-1]["t1"] - d)) < .01


def _wav(path, x, sr=audio.SR):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return str(path)


def _music(n, sr=audio.SR):
    t = np.arange(n) / sr
    return .2 * sum(np.sin(2 * np.pi * f * t) for f in (220, 277.2, 329.6, 440)) / 4


def test_nat_sound_keeps_the_spray_and_drops_talk_or_music(tmp_path):
    """Pressure-washing reels live on the spray's hiss: a process clip's own sound plays under the music, but only
    the noise-like part (spray, surface cleaner) — a truck radio or crew chatter (tonal) never reaches the reel."""
    sr, rng = audio.SR, np.random.default_rng(1)
    spray = rng.standard_normal(3 * sr) * .25
    c = audio.nat_clip(_wav(tmp_path / "spray.wav", spray), 0, 3)
    assert c is not None and abs(audio._db(c[int(.3 * sr):-int(.3 * sr)]) - audio.NAT_DB) < 1.5
    assert np.abs(c).max() <= audio.NAT_PEAK + 1e-9 and abs(c[0]) < 1e-3 and abs(c[-1]) < 1e-3   # faded in/out
    assert audio.nat_clip(_wav(tmp_path / "radio.wav", _music(3 * sr)), 0, 3) is None            # music only: none
    both = np.concatenate([spray[:int(1.5 * sr)], _music(int(1.5 * sr)) * 1.5])                  # spray, then radio
    c = audio.nat_clip(_wav(tmp_path / "both.wav", both), 0, 3)
    assert audio._db(c[int(.2 * sr):int(1.2 * sr)]) - audio._db(c[int(1.8 * sr):int(2.8 * sr)]) > 20
    assert audio.nat_clip(_wav(tmp_path / "quiet.wav", np.zeros(3 * sr)), 0, 3) is None
    # from: reads the clip from that point (the template's own clip time)
    late = audio.nat_clip(_wav(tmp_path / "late.wav", np.concatenate([_music(2 * sr), spray])), 2, 2)
    assert late is not None


def test_nat_sound_sits_in_the_mix_and_ducks_under_the_voice(tmp_path):
    sr = audio.SR
    p = _wav(tmp_path / "spray.wav", np.random.default_rng(2).standard_normal(6 * sr) * .25)
    timing, clips = audio.take_timing(TAKE, LINES)
    audio.rng = np.random.default_rng(3)                  # whooshes draw noise: same draws for both mixes
    base_music, base_fx, vo = audio.mix_stems(META, str(tmp_path), clips)
    meta = dict(META, nat=[{"at": 3.0, "dur": 5.0, "path": p, "from": 0.0}])
    audio.rng = np.random.default_rng(3)
    music, fx, vo2 = audio.mix_stems(meta, str(tmp_path), clips)
    nat = (fx - base_fx)[:, 0]
    assert np.allclose(music, base_music) and np.allclose(vo, vo2)
    assert np.abs(nat[:int(2.9 * sr)]).max() < 1e-9 and np.abs(nat[int(8.1 * sr):]).max() < 1e-9   # only in its span
    speaking, between = audio._envelope(vo) > .5, audio._envelope(vo) < .1
    span = np.zeros(len(nat), bool); span[int(3.15 * sr):int(7.85 * sr)] = True
    assert audio._db(nat[span & between]) - audio._db(nat[span & speaking]) > 8                    # ducked under VO
    assert audio._active_db(vo) - audio._db(nat[span & speaking]) > 20                              # voice far on top


def test_limiter_holds_peaks_between_samples():
    """The limiter reads true peak (4x oversampled), not sample peak (run 63): a tone at SR/4 with a 45 degree phase has
    samples at .71 but peaks at 1.0 between them; a sample-peak limiter let it through, and real windowshd's encoded
    mix reached -1.1 dBTP (spec: under -1.5)."""
    t = np.arange(audio.SR) / audio.SR
    x = np.sin(2 * np.pi * (audio.SR / 4) * t + np.pi / 4)
    assert np.abs(x).max() < .72 and audio._true_peaks(x)[100:-100].max() > .99
    y = audio._limit(x)
    assert 20 * np.log10(audio._true_peaks(y)[100:-100].max()) < -2.5
    quiet = .1 * np.sin(2 * np.pi * 440 * t)                           # far under the ceiling: untouched
    assert np.allclose(audio._limit(quiet), quiet)
