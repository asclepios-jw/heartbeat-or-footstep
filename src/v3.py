"""v3: 기울기, 바닥값, 절반 자리의 폭. uv run python src/v3.py"""
import lab
import itertools
import time
from multiprocessing import Pool

import numpy as np

import hr
import load
import method
import stats

A, K, W, EPS, B = (2., 3., 4., 6., 8.), (0., 1., 2., 3.), (0., 3., 6.), (.01, .03, .1, .3), (.5, 1., 2., 4.)
GRID = list(itertools.product(A, K, W, EPS, B))


def run(s):
    t0 = time.time(); x = hr.prepare(load.load(s)); mv = x['rms'] >= hr.RMS_MIN
    q = np.stack([method.tilt(x['pp'], k) for k in K], 1); m = np.stack([method.mask(x['pa'], 1, 0, w) for w in W], 1)
    al, one = np.array(A)[:, None, None, None], np.ones((len(A), 1, len(W), 1)); eps = np.tile(EPS, len(A) * len(K) * len(W))
    def get(t):
        v = q[t][None, :, None]
        v = np.maximum(v - al * m[t][None, None], 0) if mv[t] else v * one
        return np.repeat(v.reshape(-1, lab.NB), len(EPS), 0)
    e = lab.track_many(get, B, eps=eps, step=x['n']).reshape(len(GRID), -1)
    print(s, round(time.time() - t0), '초', flush=True)
    return s, lab.maes(e, x['ref']), e.astype(np.float32)


if __name__ == '__main__':
    S = load.SUBJECTS
    with Pool(4) as p: D = {r[0]: r[1:] for r in p.imap(run, S)}
    X = {s: lab.old(s) for s in S}; E = np.array([D[s][0] for s in S])
    est = {'v2': {s: np.load(load.CACHE / f'v2_{s}.npz')['harm'].astype(float) for s in S}}; picked = {s: {} for s in S}
    def use(name, ok):
        i = np.array([j for j, g in enumerate(GRID) if ok(*g)]); c = i[stats.loso(E[:, i])]
        est[name] = {s: D[s][1][j].astype(float) for s, j in zip(S, c)}
        for s, j in zip(S, c): picked[s][name] = GRID[j]
    use('기울기만', lambda a, k, w, e, b: w == 0 and e == .01); use('폭만', lambda a, k, w, e, b: k == 0 and e == .01)
    use('바닥값만', lambda a, k, w, e, b: k == 0 and w == 0); use('all', lambda *g: True)
    rep = {k: lab.report(v, X, S) for k, v in est.items()}; m = {k: rep[k]['mae']['per_subject'] for k in rep}
    base = {s: X[s]['base'] for s in S}; vs = {k: lab.versus(est[k], base, X, S) for k in ('v2', 'all')}
    out = dict(methods=rep, versus_base=vs, compare={f'{k}-v2': lab.compare(m[k], m['v2'], S) for k in m if k != 'v2'}, picked=picked,
               curve={n: {v: float(E[:, [j for j, g in enumerate(GRID) if g[i] == v]].mean(0).min()) for v in vals} for i, (n, vals) in enumerate(zip(('a', 'k', 'w', 'eps', 'b'), (A, K, W, EPS, B)))})
    lab.save('v3', 'summary.json', out)
    for s in S: np.savez(load.CACHE / f'v3_{s}.npz', all=est['all'][s], grid=D[s][0])
    for k in rep: print(k, round(rep[k]['mae']['mean'], 2), 'drag', round(rep[k]['drag']['mean'], 1), {a: round(v['mean'], 1) for a, v in rep[k]['activity'].items()})
    for k, q in out['compare'].items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'worse')})
    print({k: vs[k]['diff']['계단']['worse'] for k in vs}); print({s: v['all'] for s, v in picked.items()}); print(out['curve']); print(m['all'])
