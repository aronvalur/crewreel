"""The bed follows the edit: dark intro, drop on the reveal, end card on a beat, stereo, mono-safe."""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import music  # noqa: E402

SR = music.SR
META = {"duration": 15, "cuts": [2.8, 6.8, 10.4, 12.0], "impacts": [6.85]}   # driveway timings


def _rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def _seg(x, a, b):
    return x[int(a * SR):int(b * SR)]


def _centroid(x):
    m = x.mean(1)
    X = np.abs(np.fft.rfft(m))
    f = np.fft.rfftfreq(len(m), 1 / SR)
    return (X * f).sum() / X.sum()


def test_grid_puts_a_downbeat_on_the_reveal_and_the_end_card_on_a_beat():
    for meta in (META, {"duration": 16.4, "cuts": [2.6, 5, 7.4, 11.8, 13.4], "impacts": [10.95]},
                 {"duration": 20, "cuts": [2.5, 4.6, 6.8, 9, 14, 15.5, 17], "impacts": [10.6]}):
        bpm, drop, end = music.grid(meta["duration"], meta)
        beat = 60 / bpm
        assert 96 <= bpm <= 112 and drop == meta["impacts"][0]
        assert abs((end - drop) / beat - round((end - drop) / beat)) < 1e-6
        assert abs(end - meta["cuts"][-1]) < beat / 2           # end card start, snapped to the nearest beat


def test_sections_build_to_a_drop_on_the_reveal():
    x = music.arrange(15, META)
    assert x.shape == (15 * SR, 2) and np.abs(x).max() <= .71
    intro, drop, outro = _seg(x, .8, 4.0), _seg(x, 7.0, 11.8), _seg(x, 12.4, 13.8)
    assert _rms_db(drop) - _rms_db(intro) > 4                   # the reveal lifts the energy
    assert _rms_db(drop) - _rms_db(outro) > 3                   # end card strips back for the CTA
    assert _centroid(intro) < .6 * _centroid(drop)              # intro sits behind a closed filter
    # a kick lands on the reveal: low-band energy jumps right after it, after a short breath before it
    low = lambda a, b: _rms_db(music._band(_seg(x, a, b), 30, 150))
    assert low(6.85, 6.95) - low(6.74, 6.83) > 10


def test_bed_is_stereo_but_mono_safe_and_deterministic():
    x = music.arrange(15, META)
    L, R = x[:, 0], x[:, 1]
    c = np.corrcoef(L, R)[0, 1]
    assert .4 < c < .95                                         # wide, not two unrelated channels
    mono = (L + R) / 2
    assert _rms_db(mono) > _rms_db(x) - 2.0                     # no phase cancellation on a phone speaker
    assert np.array_equal(x, music.arrange(15, META))
    assert abs(x.mean()) < 1e-3


def test_without_meta_it_still_arranges():
    x = music.arrange(10.0, None)
    assert x.shape == (10 * SR, 2) and np.isfinite(x).all() and np.abs(x).max() > .1


def test_each_job_gets_its_own_bed_but_the_same_one_every_time():
    seeds = [f"job{i}" for i in range(12)]
    names = {music.style(s)["name"] for s in seeds}
    assert len(names) >= 5                                      # a weekly poster hears different beds
    assert music.style("")["name"] == "Am-F-C-G +0"             # reference sound unchanged
    a = music.arrange(15, dict(META, seed="job3"))
    assert np.array_equal(a, music.arrange(15, dict(META, seed="job3")))
    assert not np.array_equal(a, music.arrange(15, dict(META, seed="job4")))
    for s in seeds:                                             # every variant keeps the edit sync
        bpm, drop, end = music.grid(15, META, music.style(s)["tempo"])
        assert 96 <= bpm <= 112 and drop == 6.85 and abs(end - 12.0) < .3
