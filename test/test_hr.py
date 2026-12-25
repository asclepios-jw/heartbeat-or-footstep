import io, pickle, sys
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import hr, load, stats

T = 240


def synth(hr_bpm=80., step=110., leak=2., sec=T, noise=.05, seed=0):
    """심박과 걸음 박자를 아는 가짜 신호. leak은 맥파에 섞인 걸음 성분의 크기(맥박 1)."""
    g = np.random.default_rng(seed); t, ta = np.arange(sec * 64) / 64, np.arange(sec * 32) / 32
    bvp = np.sin(2 * np.pi * hr_bpm / 60 * t) + leak * np.sin(2 * np.pi * step / 60 * t + 1) + noise * g.normal(size=len(t))
    s = np.sin(2 * np.pi * step / 60 * ta)
    acc = np.c_[.3 * s, .2 * s, 1 + .1 * s] + .005 * g.normal(size=(len(ta), 3))
    n = (sec - 8) // 2 + 1
    return hr.prepare(dict(bvp=bvp, acc=acc, activity=np.full(sec * 4, 7), label=np.full(n, float(hr_bpm))))


def test_clean_pulse_is_found():
    for v in (45, 80, 150, 190):
        x = synth(v, leak=0); assert np.abs(hr.peak(x['pp'][:, hr.BAND]) - v).max() < 1


def test_known_step_drags_then_subtraction_recovers():
    x = synth(80, 110, 2); pp, pa = x['pp'][:, hr.BAND], x['pa'][:, hr.BAND]
    assert np.abs(x['m'] - 110).max() < 1 and hr.eligible(x['rms'], x['share']).all()
    base = hr.peak(pp)
    assert hr.dragged(base, x['ref'], x['m']).all()
    fixed = hr.peak(hr.subtract(pp, pa, x['rms'] >= hr.RMS_MIN, 1.))
    assert np.abs(fixed - 80).max() < 6 and not hr.dragged(fixed, x['ref'], x['m']).any()


def test_nlms_removes_step_keeps_pulse():
    x = synth(80, 110, 2, sec=120); n = 120 * 64
    e = hr.nlms(x['bvp'], hr.acc64(x['acc'], n), 16, .01)
    p = hr.spectrum(hr.windows(e, 64, x['n']), 64)[:, hr.BAND]
    assert np.abs(hr.peak(p)[20:] - 80).max() < 3


def test_nlms_uses_only_the_past():
    g = np.random.default_rng(1); x, r = g.normal(size=400), g.normal(size=(400, 3))
    r2 = r.copy(); r2[300:] = 0
    s = (r ** 2).mean() ** .5; s2 = (r2 ** 2).mean() ** .5
    assert np.allclose(hr.nlms(x, r / s, 8, .01)[:5], hr.nlms(x, r / s, 8, .01)[:5])
    # 크기 맞춤을 뺀 뒤에는 300번째 표본 앞의 결과가 뒤의 참조에 좌우되지 않는다
    a, b = hr.nlms(x, np.vstack([r, r]) [:400], 8, .01), hr.nlms(x, r2 * 1.0, 8, .01)
    assert abs(s - s2) > .05 and np.corrcoef(a[:300], b[:300])[0, 1] > .999


def test_overlap_is_set_aside():
    x = synth(108, 110, 2)
    assert hr.overlap(x['ref'], x['m']).all()              # 심박과 걸음이 겹침
    assert not hr.dragged(hr.peak(x['pp'][:, hr.BAND]), x['ref'], x['m']).any()
    assert hr.overlap([55.], [110.]).all() and hr.overlap([120.], [60.]).all() and not hr.overlap([80.], [110.]).any()
    assert hr.nearest([35.], [70.])[0] == 35               # 찾는 범위 밖의 절반 박자(35)는 후보가 아니다


def test_still_wrist_is_not_touched():
    x = synth(70, leak=0); pp, pa = x['pp'][:, hr.BAND], x['pa'][:, hr.BAND]
    assert np.array_equal(hr.subtract(pp, pa, np.zeros(len(pp), bool), 2.), hr.norm(pp))


def test_tracker_equals_brute_force_and_is_causal():
    g = np.random.default_rng(3); bpm = np.arange(40, 80, 2.); p = g.random((30, 20)); b = 3.
    e = np.log(hr.norm(p) + .01); s, out = e[0], [e[0].argmax()]; D = np.abs(bpm[:, None] - bpm) / b
    for t in range(1, 30): s = e[t] + (s[None] - D).max(1); out.append(s.argmax())
    assert np.array_equal(hr.track(p, b, bpm), bpm[out])
    q = p.copy(); q[20:] = g.random((10, 20)); assert np.array_equal(hr.track(p, b, bpm)[:20], hr.track(q, b, bpm)[:20])


def test_tracker_bridges_a_short_burst():
    x = synth(80, 150, 0); p = x['pp'][:, hr.BAND].copy(); burst = synth(80, 150, 3)['pp'][:, hr.BAND]; p[40:45] = burst[40:45]
    assert np.abs(hr.peak(p)[40:45] - 80).min() > 50 and np.abs(hr.track(p, 2) - 80).max() < 3


def test_windows_and_spectrum_scale():
    x = np.arange(20 * 64.); w = hr.windows(x, 64, 3); assert w.shape == (3, 512) and w[2, 0] == 4 * 64
    a = [hr.spectrum(np.sin(2 * np.pi * 1.5 * np.arange(8 * f) / f)[None], f).max() for f in (32, 64)]
    assert np.allclose(a, .25, rtol=.01)


def test_majority_activity():
    a = np.r_[np.full(20, 1), np.full(20, 7)]; assert hr.majority(a, 2).tolist() == [1, 7]


def test_unpickler_refuses_code():
    ok = {'a': np.arange(5.), 'b': [1, 'x'], 'c': np.float64(3)}
    r = load.safe_load(io.BytesIO(pickle.dumps(ok, 2))); assert np.array_equal(r['a'], ok['a']) and r['c'] == 3
    class Bad:
        def __reduce__(self): return (eval, ('1+1',))
    with pytest.raises(pickle.UnpicklingError): load.safe_load(io.BytesIO(pickle.dumps(Bad(), 2)))
    with pytest.raises(pickle.UnpicklingError): load.safe_load(io.BytesIO(b'cos\nsystem\n(S"true"\ntR.'))


def test_stats():
    assert stats.signflip(np.ones(15)) == pytest.approx(2 / 2 ** 15) and stats.signflip(np.r_[1., -1.]) == 1
    assert stats.holm([.01, .04, .03, .005]) == pytest.approx([.03, .06, .06, .02])
    lo, hi = stats.boot(np.arange(15.)); assert 4 < lo < 7 < hi < 10


def test_loso_never_sees_the_left_out_person():
    # 매개변수 0은 모두에게 1, 1은 S0에게만 0이고 남에게는 9
    e = np.c_[np.ones(5), np.r_[0, np.full(4, 9.)]]; assert stats.loso(e).tolist() == [0] * 5
