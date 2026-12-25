import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import lab, hr
from test_hr import synth


def test_many_equals_one():
    g = np.random.default_rng(0); p = g.random((40, 3, lab.NB)) ** 4
    o = lab.track_many(p, (.5, 2., 8.))
    for i in range(3):
        for j, b in enumerate((.5, 2., 8.)): assert np.array_equal(o[i, j], hr.track(p[:, i], b))


def test_extend_adds_half_and_double_beats():
    pa = np.zeros((1, len(hr.F))); pa[0, np.isclose(hr.F * 60, 112.5)] = 1; at = lambda q, v: q[0, np.abs(hr.BPM - v).argmin()]
    assert at(lab.extend(pa, 0, 0), 112.5) == 1 and at(lab.extend(pa, 0, 0), 56.25) == 0
    assert at(lab.extend(pa, .5, 0), 56.25) == .5
    pa = np.zeros((1, len(hr.F))); pa[0, np.isclose(hr.F * 60, 60)] = 1
    assert at(lab.extend(pa, 0, .5), 120) == .5 and at(lab.extend(pa, 1, 0), 120) == 0


def test_half_beat_is_removed():
    # v2에서 고른 세기 4로 뺀다. 팔 흔들기가 맥박의 두 배로 섞이면 절반 자리의 어깨가 남아 실패한다(2f에서 가져온 봉우리는 폭이 절반이다)
    # 걸음은 가속도에 110만 보이고, 맥파에는 팔 흔들기 55가 섞인 경우
    x = synth(80, 110, 0); t = np.arange(240 * 64) / 64
    p = hr.spectrum(hr.windows(np.sin(2 * np.pi * 80 / 60 * t) + 1.2 * np.sin(2 * np.pi * 55 / 60 * t), 64, x['n']), 64)[:, hr.BAND]
    q = hr.norm(p); cut = lambda h: hr.peak(np.maximum(q - 4 * hr.norm(lab.extend(x['pa'], h, 0)), 0))
    assert np.abs(cut(0) - 55).max() < 3 and np.abs(cut(1) - 80).max() < 6


def test_trust_keeps_the_estimate_and_knows_a_clean_window():
    import trust
    x = synth(80, 110, 1.2); est, f = trust.features(x, 4., 1., 0., 1.)
    assert np.array_equal(est, hr.track(__import__('method').clean(x['pp'], x['pa'], x['rms'] >= hr.RMS_MIN, 4.), 1.)) and f.shape == (len(est), len(trust.FEATURES)) and np.isfinite(f).all()
    g = np.random.default_rng(0); noise = g.random((40, lab.NB)); clean = np.exp(-(hr.BPM - 80) ** 2 / 20)[None] + .01 * noise
    assert np.median(trust.track_gap(clean, 1.)[1]) > 2 * np.median(trust.track_gap(noise, 1.)[1])


def test_logistic_finds_the_sign():
    import trust
    g = np.random.default_rng(0); F = g.normal(size=(2000, 2)); y = (F[:, 0] + .5 * g.normal(size=2000) > 0).astype(float); m = trust.logistic(F, y)
    assert m['w'][1] > 1 and abs(m['w'][2]) < .3 and ((trust.prob(m, F) > .5) == y).mean() > .85


def test_viterbi_is_the_best_path():
    import itertools, v6
    g = np.random.default_rng(2); bpm = np.arange(40, 90, 10.); p = g.random((6, 5)); b = 7.
    e = np.log(hr.norm(p) + .01); score = lambda q: sum(e[t, i] for t, i in enumerate(q)) - sum(abs(bpm[i] - bpm[j]) / b for i, j in zip(q, q[1:]))
    best = max(itertools.product(range(5), repeat=6), key=score); assert v6.viterbi(p, b, bpm).tolist() == bpm[list(best)].tolist()


def test_causal_filter_ignores_the_future():
    import v6
    g = np.random.default_rng(4); x = g.normal(size=(2000, 3)); y = x.copy(); y[1200:] = 9
    assert np.array_equal(v6.causal(x, 64)[:1200], v6.causal(y, 64)[:1200]) and v6.causal(x[:, 0], 64).shape == (2000,)
