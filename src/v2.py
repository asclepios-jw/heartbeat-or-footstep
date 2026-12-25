"""v2: 빼는 세기의 격자를 넓히고 배수 박자를 함께 뺀다. uv run python src/v2.py"""
import lab
import itertools
import time
from multiprocessing import Pool

import numpy as np

import analyze
import hr
import load
import stats

ALPHA = (.25, .5, 1., 1.5, 2., 3., 4., 6., 8., 12., 16.)
MIX = (0., .25, .5, 1.)
B = analyze.B
SUB = list(itertools.product(ALPHA, MIX, MIX))
GRID = [(*k, b) for k in SUB for b in B]
TAPS, MU = (16, 32, 64), (.05, .1, .2, .5)
NGRID = [(t, m, b) for t in TAPS for m in MU for b in B]


def run(s):
    t0 = time.time(); x = hr.prepare(load.load(s)); moving = x['rms'] >= hr.RMS_MIN
    q = hr.norm(x['pp'][:, hr.BAND])
    pa = x['pa'] / np.maximum(x['pa'][:, hr.BAND].max(1, keepdims=True), 1e-30)
    shape = np.stack([lab.extend(pa, h, d) for h in MIX for d in MIX], 1)  # (창, 16, 주파수)
    shape /= shape.max(-1, keepdims=True)
    al = np.array(ALPHA)[:, None, None]
    get = lambda t: (np.maximum(q[t] - al * shape[t], 0) if moving[t] else np.broadcast_to(q[t], (len(ALPHA), 16, lab.NB))).reshape(-1, lab.NB)
    e = lab.track_many(get, B, step=x['n']).reshape(len(GRID), -1)
    n = len(x['bvp']); r = hr.acc64(x['acc'], n); n = min(n, len(r)); f = []
    for t in TAPS:
        for m in MU:
            z = hr.nlms(x['bvp'][:n], r[:n], t, m)
            p = hr.spectrum(hr.windows(np.nan_to_num(z), hr.FS, x['n']), hr.FS)[:, hr.BAND]
            f.append(lab.track_many(p[:, None], B)[0])
    f = np.concatenate(f)
    print(s, round(time.time() - t0), '초', flush=True)
    return s, lab.maes(e, x['ref']), e.astype(np.float32), lab.maes(f, x['ref']), f.astype(np.float32)


if __name__ == '__main__':
    S = load.SUBJECTS
    with Pool(4) as p: D = {r[0]: r[1:] for r in p.imap(run, S)}
    X = {s: lab.old(s) for s in S}
    v1 = {s: X[s]['sub_track'] for s in S}
    E = np.array([D[s][0] for s in S]); N = np.array([D[s][2] for s in S])
    # 넓은 격자만(h=d=0), 배수까지, 적응 필터
    wide = np.array([i for i, g in enumerate(GRID) if g[1] == g[2] == 0]); small = np.array([i for i in wide if GRID[i][0] <= 2])
    assert np.allclose(E[:, small[stats.loso(E[:, small])]].diagonal(), [np.abs(v1[s] - X[s]['ref']).mean() for s in S], atol=1e-3)  # v1과 같은 답
    iw, ih, i_n = wide[stats.loso(E[:, wide])], stats.loso(E), stats.loso(N)
    est = {'v1': v1, 'wide': {s: D[s][1][i] for s, i in zip(S, iw)}, 'harm': {s: D[s][1][i] for s, i in zip(S, ih)}, 'nlms_wide': {s: D[s][3][i] for s, i in zip(S, i_n)}}
    r = dict(rep := {k: lab.report(v, X, S) for k, v in est.items()})
    m = {k: rep[k]['mae']['per_subject'] for k in rep}
    c = [lab.compare(m['wide'], m['v1'], S), lab.compare(m['harm'], m['wide'], S)]
    for q, h in zip(c, stats.holm([q['p'] for q in c])): q['p_holm'] = float(h)
    out = dict(methods=r, compare={'wide-v1': c[0], 'harm-wide': c[1], 'harm-v1(덧붙임)': lab.compare(m['harm'], m['v1'], S)},
               picked={s: dict(wide=GRID[a], harm=GRID[b], nlms=NGRID[k]) for s, a, b, k in zip(S, iw, ih, i_n)},
               curve_alpha={a: float(min(E[:, [i for i in wide if GRID[i][0] == a]].mean(0))) for a in ALPHA},
               curve_mix={f'h{h} d{d}': float(min(E[:, [i for i, g in enumerate(GRID) if g[1:3] == (h, d)]].mean(0))) for h in MIX for d in MIX})
    lab.save('v2', 'summary.json', out)
    for s in S: np.savez(load.CACHE / f'v2_{s}.npz', **{k: est[k][s] for k in ('wide', 'harm', 'nlms_wide')}, grid=D[s][0])
    for k in rep: print(k, {q: round(rep[k]['mae'][q], 2) for q in ('mean', 'lo', 'hi')}, 'drag', round(rep[k]['drag']['mean'], 1), rep[k]['drag_where'], {a: round(v['mean'], 1) for a, v in rep[k]['activity'].items()})
    for k, q in out['compare'].items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'worse')})
    print(out['picked']); print(out['curve_alpha']); print(out['curve_mix'])
