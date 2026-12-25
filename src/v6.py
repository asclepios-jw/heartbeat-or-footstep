"""v6: 앞날을 보지 않는 실시간 방법과, 다 듣고 되짚는 방법. uv run python src/v6.py"""
import lab
import itertools
import time
from multiprocessing import Pool

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

import analyze
import hr
import load
import method
import stats

A, B = (2., 3., 4., 6.), (.5, 1., 2., 4.)
GRID = list(itertools.product(A, B))


def causal(x, fs):
    s = butter(4, (.4, 4), 'bandpass', fs=fs, output='sos'); z = sosfilt_zi(s)
    x = np.asarray(x, float); x0 = x[0]
    return sosfilt(s, x, axis=0, zi=z[(...,) + (None,) * (x.ndim - 1)] * x0)[0]


def prepare_rt(d, n):
    """hr.prepare와 같되 필터를 한 방향으로만 건다."""
    b, a = causal(d['bvp'], hr.FS), causal(d['acc'], hr.FS_ACC); aw = hr.windows(a, hr.FS_ACC, n); pa = hr.spectrum(aw, hr.FS_ACC).sum(2); m, rms, share = hr.movement(aw, pa)
    return dict(n=n, pp=hr.spectrum(hr.windows(b, hr.FS, n), hr.FS), pa=pa, m=m, rms=rms, share=share)


def viterbi(p, b, bpm=hr.BPM, eps=.01):
    """hr.track과 같은 점수에서 끝까지 본 뒤 거꾸로 되짚은 길."""
    e = np.log(hr.norm(p) + eps); r = bpm / b; k = np.arange(len(bpm)); s = e[0].copy(); back = np.empty(e.shape, np.int32)
    for t in range(1, len(e)):
        u, v = s + r, (s - r)[::-1]
        L, V = np.maximum.accumulate(u), np.maximum.accumulate(v)
        il = np.maximum.accumulate(np.where(u >= L, k, 0)); iv = len(k) - 1 - np.maximum.accumulate(np.where(v >= V, k, 0))[::-1]
        left, right = L - r, V[::-1] + r; back[t] = np.where(left >= right, il, iv); s = e[t] + np.maximum(left, right); s -= s.max()
    o = np.empty(len(e), int); o[-1] = s.argmax()
    for t in range(len(e) - 1, 0, -1): o[t - 1] = back[t, o[t]]
    return bpm[o]


def run(s):
    d = load.load(s); x = hr.prepare(d); y = prepare_rt(d, x['n']); out = {}
    for name, z in (('now', x), ('rt', y)):
        c = [method.clean(z['pp'], z['pa'], z['rms'] >= hr.RMS_MIN, a) for a in A]
        out[name] = np.concatenate([lab.track_many(q[:, None], B)[0] for q in c])
        if name == 'now': out['off'] = np.stack([viterbi(q, b) for q in c for b in B])
    # 한 창에 드는 시간: 8초 잘라 스펙트럼, 빼기, 추적 한 걸음
    b, a = causal(d['bvp'], 64), causal(d['acc'], 32); t0 = time.perf_counter()
    for i in range(300):
        w = hr.spectrum(b[None, i * 128:i * 128 + 512], 64); v = hr.spectrum(a[None, i * 64:i * 64 + 256], 32).sum(2); hr.track(np.repeat(method.clean(w, v, np.array([True]), 4.), 2, 0), 1.)
    print(s, flush=True)
    return s, out, (time.perf_counter() - t0) / 300 * 1000


if __name__ == '__main__':
    S = load.SUBJECTS
    with Pool(4) as p: D = {r[0]: r[1:] for r in p.imap(run, S)}
    X = {s: lab.old(s) for s in S}; est, picked = {'v2': {s: np.load(load.CACHE / f'v2_{s}.npz')['harm'].astype(float) for s in S}}, {s: {} for s in S}
    for k in ('rt', 'off'):
        c = stats.loso(np.array([lab.maes(D[s][0][k], X[s]['ref']) for s in S])); est[k] = {s: D[s][0][k][i] for s, i in zip(S, c)}
        for s, i in zip(S, c): picked[s][k] = GRID[i]
    rep = {k: lab.report(v, X, S) for k, v in est.items()}; m = {k: rep[k]['mae']['per_subject'] for k in rep}
    c = {'rt-v2': lab.compare(m['rt'], m['v2'], S), 'off-v2': lab.compare(m['off'], m['v2'], S)}
    for q, h in zip(c.values(), stats.holm([q['p'] for q in c.values()])): q['p_holm'] = float(h)
    late = {k: analyze.ms([np.abs(est['rt'][s][:len(X[s]['ref']) - k] - X[s]['ref'][k:]).mean() for s in S]) for k in range(6)}
    truth = analyze.ms([np.abs(X[s]['ref'][2:] - X[s]['ref'][:-2]).mean() for s in S])
    out = dict(methods=rep, compare=c, picked=picked, late_windows=late, truth_moves_in_4s=truth, ms_per_window=float(np.median([D[s][1] for s in S])))
    lab.save('v6', 'summary.json', out)
    for s in S: np.savez(load.CACHE / f'v6_{s}.npz', rt=est['rt'][s], off=est['off'][s])
    for k in rep: print(k, round(rep[k]['mae']['mean'], 2), 'drag', round(rep[k]['drag']['mean'], 1), {a: round(v['mean'], 1) for a, v in rep[k]['activity'].items()})
    for k, q in c.items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'p_holm', 'worse')})
    print({k: round(v['mean'], 2) for k, v in late.items()}, truth['mean'], out['ms_per_window']); print(picked)
