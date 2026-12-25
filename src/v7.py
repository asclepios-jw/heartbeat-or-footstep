"""v7: 못 박은 방법을 다른 자료(PhysioNet Wrist PPG During Exercise)에서 한 번 잰다. uv run python src/v7.py"""
import lab
import json
import sys

import numpy as np

import analyze
import ext
import hr
import load
import method
import stats
import trust
from v6 import prepare_rt, viterbi


def frozen_trust():
    """PPG-DaLiA 15명 모두로 배운 신뢰도와 20% 문턱."""
    F, y = [], []
    for s in load.SUBJECTS:
        x = hr.prepare(load.load(s)); e, f = trust.features(x, 4., 1., 0., 1.); F.append(f); y.append(np.abs(e - x['ref']) <= 10)
    F, y = np.concatenate(F), np.concatenate(y).astype(float); m = trust.logistic(F, y); return m, float(np.quantile(trust.prob(m, F), .2))


def estimates(d):
    x = hr.prepare(d); mv = x['rms'] >= hr.RMS_MIN; q = x['pp'][:, hr.BAND]; r = prepare_rt(d, x['n']); c = lambda z, a, h: method.clean(z['pp'], z['pa'], z['rms'] >= hr.RMS_MIN, a, h)
    v2, f = trust.features(x, 4., 1., 0., 1.)
    return x, dict(base=hr.peak(q), track=hr.track(q, 2.), v1=hr.track(hr.subtract(q, x['pa'][:, hr.BAND], mv, 2.), 1.), v2=v2, off=viterbi(c(x, 4., 1.), 1.), rt=hr.track(c(r, 3., 1.), 1.)), f


if __name__ == '__main__':
    names = [p.stem for p in sorted(ext.DIR.glob('*.hea'))]; model, cut = frozen_trust(); rec = {}
    for n in names:
        d, info = ext.load(n); x, est, f = estimates(d); ref = x['ref']; ok = ~np.isnan(ref); el = hr.eligible(x['rms'], x['share']); ov = hr.overlap(ref, x['m']); keep = (trust.prob(model, f) >= cut) & ok
        lag = {int(k * 2): float(np.corrcoef(est['base'][max(0, k):len(ref) + min(0, k)], np.nan_to_num(ref)[max(0, -k):len(ref) + min(0, -k)])[0, 1]) for k in range(-4, 5)}
        w = el & ~ov & ok
        rec[n] = dict(subject=n.split('_')[0], kind=ext.KIND[n.split('_', 1)[1]], windows=int(ok.sum()), no_truth=int((~ok).sum()), info=info, hr=float(np.nanmean(ref)), beat=float(np.median(x['m'][el])) if el.any() else None, eligible=float(el.mean() * 100), overlap=float((el & ov).mean() * 100), lag=lag,
                      mae={k: float(np.abs(v - ref)[ok].mean()) for k, v in est.items()}, within10={k: float(100 * (np.abs(v - ref)[ok] <= 10).mean()) for k, v in est.items()},
                      drag={k: float(100 * hr.dragged(v, ref, x['m'])[w].mean()) if w.any() else None for k, v in est.items()}, held=float(100 * (1 - keep.sum() / ok.sum())), mae_kept=float(np.abs(est['v2'] - ref)[keep].mean()) if keep.any() else None)
        np.savez(load.CACHE / f'ext_{n}.npz', ref=ref, conf=trust.prob(model, f), m=x['m'], el=el, **est)
        print(n, info, 'HR', round(rec[n]['hr']), '박자', rec[n]['beat'], {k: round(v, 1) for k, v in rec[n]['mae'].items()}, '보류', round(rec[n]['held']), rec[n]['mae_kept'], '밀림', max(lag, key=lag.get), flush=True)
    P = sorted({r['subject'] for r in rec.values()}); by = lambda f: [analyze.nm([np.nan if (v := f(r)) is None else v for r in rec.values() if r['subject'] == p]) for p in P]
    K = ('base', 'track', 'v1', 'v2', 'rt', 'off'); m = {k: by(lambda r: r['mae'][k]) for k in K}
    c = {f'{a}-{b}': lab.compare(m[a], m[b], P) for a, b in (('v2', 'base'), ('v2', 'v1'), ('off', 'v2'))}
    for q, h in zip(c.values(), stats.holm([q['p'] for q in c.values()])): q['p_holm_3'] = float(h)
    out = dict(records=rec, subjects=P, mae={k: analyze.ms(v) | dict(per_subject=v) for k, v in m.items()}, within10={k: analyze.ms(by(lambda r: r['within10'][k])) for k in K}, drag={k: analyze.ms(by(lambda r: r['drag'][k])) for k in K}, compare=c,
               kind={g: {k: analyze.ms([r['mae'][k] for r in rec.values() if r['kind'] == g]) for k in K} for g in ext.KIND.values()}, held=analyze.ms(by(lambda r: r['held'])), mae_kept=analyze.ms(by(lambda r: r['mae_kept'])), cut=cut)
    lab.save('v7', 'summary.json', out)
    for k in K: print(k, {q: round(out['mae'][k][q], 2) for q in ('mean', 'lo', 'hi')}, 'in10', round(out['within10'][k]['mean'], 1), 'drag', round(out['drag'][k]['mean'], 1), {g: round(v[k]['mean'], 1) for g, v in out['kind'].items()})
    for k, q in c.items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'p_holm_3', 'worse')})
    print('보류', out['held'], out['mae_kept'])
