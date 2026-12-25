"""v5: 믿을 수 없는 창에서 답을 보류한다. uv run python src/v5.py"""
import lab
import json
from multiprocessing import Pool

import numpy as np

import analyze
import hr
import load
import stats
import trust

Q = (0, 10, 20, 30, 40, 50)
PICK = {s: v['harm'] for s, v in json.loads((lab.R / 'results/v2/summary.json').read_text())['picked'].items()}


def run(s):
    return s, *trust.features(hr.prepare(load.load(s)), *PICK[s])


if __name__ == '__main__':
    S = load.SUBJECTS
    with Pool(4) as p: D = {r[0]: r[1:] for r in p.imap(run, S)}
    X = {s: lab.old(s) for s in S}; err = {s: np.abs(D[s][0] - X[s]['ref']) for s in S}
    assert all(np.allclose(D[s][0], np.load(load.CACHE / f'v2_{s}.npz')['harm'], atol=1e-3) for s in S)
    conf = {'gap': {s: D[s][1][:, 0] for s in S}, 'learned': {}}; train = {}; models = {}
    for s in S:
        o = [t for t in S if t != s]; F = np.concatenate([D[t][1] for t in o]); y = np.concatenate([err[t] <= 10 for t in o]).astype(float)
        models[s] = m = trust.logistic(F, y); conf['learned'][s] = trust.prob(m, D[s][1]); train[s] = {t: trust.prob(m, D[t][1]) for t in o}
    curve = {}
    keep = {}
    for k in conf:
        curve[k] = []
        for q in Q:
            rows = []
            for s in S:
                pool = np.concatenate([train[s][t] if k == 'learned' else conf[k][t] for t in S if t != s]); w = conf[k][s] >= (np.quantile(pool, q / 100) if q else -np.inf)
                keep[k, q, s] = w; rows.append([100 * (1 - w.mean()), err[s][w].mean(), 100 * (err[s][w] <= 10).mean()])
            r = np.array(rows); curve[k].append(dict(target=q, held=analyze.ms(r[:, 0]), held_range=[r[:, 0].min(), r[:, 0].max()], mae=analyze.ms(r[:, 1]) | dict(per_subject=r[:, 1].tolist()), within10=analyze.ms(r[:, 2])))
    curve['oracle'] = [dict(target=q, mae=analyze.ms([np.sort(err[s])[:max(1, int(len(err[s]) * (1 - q / 100)))].mean() for s in S])) for q in Q]
    at = {k: curve[k][2]['mae']['per_subject'] for k in ('gap', 'learned')}; c = lab.compare(at['learned'], at['gap'], S)
    use = 'learned' if c['mean'] < 0 and c['p'] < .05 else 'gap'
    act = {}
    for a, name in enumerate(lab.ACT):
        act[name] = [dict(target=q, held=analyze.ms([100 * analyze.nm(~keep[use, q, s][X[s]['act'] == a]) for s in S]), mae=analyze.ms([analyze.nm(err[s][keep[use, q, s] & (X[s]['act'] == a)]) for s in S])) for q in Q]
    auc = lambda c, y: ((np.argsort(np.argsort(c))[y] + 1).sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())
    p = np.concatenate([conf['learned'][s] for s in S]); y = np.concatenate([err[s] <= 10 for s in S])
    out = dict(curve=curve, compare={'learned-gap@20': c, 'held20-all': lab.compare(at[use], curve[use][0]['mae']['per_subject'], S)}, use=use, activity=act,
               auc={k: analyze.ms([auc(conf[k][s], err[s] <= 10) for s in S]) for k in conf},
               calibration=[dict(lo=l / 10, n=int(w.sum()), said=float(p[w].mean()), was=float(y[w].mean())) for l in range(10) if (w := (p >= l / 10) & (p < (l + 1) / 10 + (l == 9))).any()],
               weights={n: float(np.mean([models[s]['w'][i + 1] for s in S])) for i, n in enumerate(trust.FEATURES)})
    lab.save('v5', 'summary.json', out)
    for s in S: np.savez(load.CACHE / f'v5_{s}.npz', conf=conf['learned'][s], gap=conf['gap'][s], level=sum(keep[use, q, s].astype(int) for q in Q[1:]))
    for k in curve: print(k, [(q['target'], round(q.get('held', {'mean': 0})['mean'], 1), round(q['mae']['mean'], 2), round(q['mae']['lo'], 2), round(q['mae']['hi'], 2), round(q.get('within10', {'mean': 0})['mean'], 1), np.round(q.get('held_range', 0), 0)) for q in curve[k]])
    for k, q in out['compare'].items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'worse')})
    print(use, {k: v['mean'] for k, v in out['auc'].items()}); print(out['weights']); print([(round(q['said'], 2), round(q['was'], 2), q['n']) for q in out['calibration']])
    for a, v in act.items(): print(a, [(q['target'], round(q['held']['mean']), round(q['mae']['mean'], 1)) for q in v])
