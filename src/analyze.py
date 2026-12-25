"""15명 전체를 추정하고 채점한다: uv run python src/analyze.py [캐시 폴더] [결과 폴더]"""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ[v] = '1'
import csv
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import hr
import load
import stats

R = Path(__file__).resolve().parent.parent
ACT = ['이동 중', '앉기', '계단', '테이블 축구', '자전거', '운전', '점심', '걷기', '사무']
ALPHA, B = (.25, .5, 1., 1.5, 2.), (.5, 1., 2., 4., 8., 16., 32.)
NLMS = [(t, m) for t in (8, 16, 32) for m in (.002, .01, .05)]
METHODS = ['base', 'track', 'sub', 'sub_track', 'nlms', 'nlms_track']
KO = dict(base='기준선', track='연속성만', sub='빼기만', sub_track='빼기+연속성', nlms='필터만', nlms_track='필터+연속성')
GRID = dict(base=[()], track=[(b,) for b in B], sub=[(a,) for a in ALPHA], sub_track=[(a, b) for a in ALPHA for b in B],
            nlms=NLMS, nlms_track=[(*k, b) for k in NLMS for b in B])


def estimate(s):
    """한 사람의 모든 방법, 모든 매개변수의 추정값. 정답은 여기서 쓰지 않는다."""
    x = hr.prepare(load.load(s))
    pp, pa, moving = x['pp'][:, hr.BAND], x['pa'][:, hr.BAND], x['rms'] >= hr.RMS_MIN
    out = dict(base=[hr.peak(pp)], track=[hr.track(pp, b) for b in B], sub=[], sub_track=[], nlms=[], nlms_track=[])
    for a in ALPHA:
        p = hr.subtract(pp, pa, moving, a)
        out['sub'].append(hr.peak(p)); out['sub_track'] += [hr.track(p, b) for b in B]
    n = len(x['bvp']); ref = hr.acc64(x['acc'], n); n = min(n, len(ref))
    for taps, mu in NLMS:
        e = hr.nlms(x['bvp'][:n], ref[:n], taps, mu)
        p = hr.spectrum(hr.windows(e, hr.FS, x['n']), hr.FS)[:, hr.BAND]
        out['nlms'].append(hr.peak(p)); out['nlms_track'] += [hr.track(p, b) for b in B]
    keep = {k: x[k] for k in ('m', 'rms', 'share', 'act', 'ref')}
    print(s, x['n'], flush=True)
    return s, keep, {k: np.array(v, np.float32) for k, v in out.items()}


def choose(data, subjects):
    """LOSO로 고른 매개변수와, 고르지 않은 그 사람의 추정값."""
    est, picked = {s: {} for s in subjects}, {s: {} for s in subjects}
    grid = {}
    for k in METHODS:
        e = np.array([[np.nanmean(np.abs(q - data[s][0]['ref'])) for q in data[s][1][k]] for s in subjects])
        grid[k] = e.mean(0)
        for s, i in zip(subjects, stats.loso(e)):
            est[s][k] = data[s][1][k][i].astype(float); picked[s][k] = GRID[k][i]
    return est, picked, grid


def drag_rate(est, x, near=hr.NEAR, far=hr.FAR, rms_min=hr.RMS_MIN, act=None):
    """끌려감 비율(%). 분모는 박자가 있고 겹치지 않는 창."""
    ok = hr.eligible(x['rms'], x['share'], rms_min) & ~hr.overlap(x['ref'], x['m'], far)
    if act is not None: ok &= x['act'] == act
    return 100 * hr.dragged(est, x['ref'], x['m'], near, far)[ok].mean() if ok.any() else np.nan


def chance(est, x, reps=200, min_n=60, shift=15):
    """같은 사람, 같은 활동 안에서 움직임 주파수의 순서를 돌렸을 때의 비율과, 같은 묶음에서 잰 실제 비율(%)."""
    g = np.random.default_rng(stats.SEED); el = hr.eligible(x['rms'], x['share'])
    hit = tot = real = real_n = 0
    for a in range(9):
        i = np.flatnonzero(el & (x['act'] == a)); n = len(i)
        if n < min_n: continue
        e, r, m = est[i], x['ref'][i], x['m'][i]
        o = ~hr.overlap(r, m); real += hr.dragged(e, r, m)[o].sum(); real_n += o.sum()
        for k in g.integers(shift, n - shift + 1, reps):
            q = np.roll(m, k); o = ~hr.overlap(r, q)
            hit += hr.dragged(e, r, q)[o].sum(); tot += o.sum()
    return (100 * hit / tot, 100 * real / real_n) if tot and real_n else (np.nan, np.nan)


def ms(v):
    v = np.asarray(v, float); lo, hi = stats.boot(v)
    return dict(mean=float(np.nanmean(v)), lo=float(lo), hi=float(hi), n=int((~np.isnan(v)).sum()))


def nm(x):
    return float(np.nanmean(x)) if len(x) else np.nan


def score(data, subjects):
    est, picked, grid = choose(data, subjects)
    X = {s: data[s][0] for s in subjects}
    err = {s: {k: np.abs(est[s][k] - X[s]['ref']) for k in METHODS} for s in subjects}
    mae = {k: np.array([np.nanmean(err[s][k]) for s in subjects]) for k in METHODS}
    r = dict(subjects=subjects, windows=sum(len(X[s]['ref']) for s in subjects), nan_labels=int(sum(np.isnan(X[s]['ref']).sum() for s in subjects)),
             activity_windows={ACT[a]: int(sum((X[s]['act'] == a).sum() for s in subjects)) for a in range(9)})
    r['mae'] = {k: ms(mae[k]) | dict(sd=float(mae[k].std(ddof=1)), per_subject=mae[k].tolist()) for k in METHODS}
    r['within10'] = {k: ms([100 * np.mean(err[s][k] <= 10) for s in subjects]) for k in METHODS}
    pairs = [('track', 'base'), ('sub', 'base'), ('sub_track', 'track'), ('nlms_track', 'track')]
    p = [stats.signflip(mae[a] - mae[b]) for a, b in pairs]
    r['compare'] = [dict(a=a, b=b, **ms(mae[a] - mae[b]), p=x, p_holm=float(q), worse=[s for s, d in zip(subjects, mae[a] - mae[b]) if d > 0])
                    for (a, b), x, q in zip(pairs, p, stats.holm(p))]
    r['activity'] = []
    for a in range(9):
        d = {k: np.array([nm(err[s][k][X[s]['act'] == a]) for s in subjects]) for k in METHODS}
        r['activity'].append(dict(id=a, name=ACT[a], **{k: ms(d[k]) for k in METHODS},
                                  diff={f'{u}-{v}': ms(d[u] - d[v]) | dict(worse=[s for s, q in zip(subjects, d[u] - d[v]) if q > 0]) for u, v in (*pairs, ('sub_track', 'base'))},
                                  drag={k: ms([drag_rate(est[s][k], X[s], act=a) for s in subjects]) for k in METHODS}))
    el = {s: hr.eligible(X[s]['rms'], X[s]['share']) for s in subjects}
    ov = {s: hr.overlap(X[s]['ref'], X[s]['m']) for s in subjects}
    parts = {'박자 없음': lambda s: ~el[s], '박자 있음, 겹침': lambda s: el[s] & ov[s], '박자 있음, 겹치지 않음': lambda s: el[s] & ~ov[s]}
    r['parts'] = {n: dict(share=ms([100 * f(s).mean() for s in subjects]), mae={k: ms([nm(err[s][k][f(s)]) for s in subjects]) for k in METHODS}) for n, f in parts.items()}
    r['drag'] = {}
    for k in METHODS:
        c = np.array([chance(est[s][k], X[s]) for s in subjects])
        r['drag'][k] = dict(rate=ms([drag_rate(est[s][k], X[s]) for s in subjects]), chance=ms(c[:, 0]), same_windows=ms(c[:, 1]), excess=ms(c[:, 1] - c[:, 0]),
                            per_subject=[drag_rate(est[s][k], X[s]) for s in subjects])
    # 기준선에서 끌려간 창이 보정 뒤 어떻게 되었나
    r['fate'] = {}
    for k in METHODS[1:]:
        rows = []
        for s in subjects:
            x = X[s]; w = el[s] & ~ov[s] & hr.dragged(est[s]['base'], x['ref'], x['m'])
            if not w.any(): rows.append([np.nan] * 3); continue
            good = err[s][k][w] <= 10; still = hr.dragged(est[s][k], x['ref'], x['m'])[w]
            rows.append([100 * good.mean(), 100 * still.mean(), 100 * (~good & ~still).mean()])
        r['fate'][k] = dict(zip(('correct', 'still', 'other_wrong'), (ms(c) for c in np.array(rows).T)))
    # 기준선이 맞았는데 보정 뒤 틀린 창(전체 창 기준 %)
    r['broken'] = {k: ms([100 * np.mean((err[s]['base'] <= 10) & (err[s][k] > 10)) for s in subjects]) for k in METHODS[1:]}
    r['sensitivity'] = [dict(near=n, far=f, rms=q, **{k: nm([drag_rate(est[s][k], X[s], n, f, q) for s in subjects]) for k in ('base', 'track', 'sub', 'sub_track')})
                        for n in (3, 5, 8) for f in (5, 10, 15) for q in (.03, .05, .1)]
    r['picked'] = {s: {k: list(v) for k, v in picked[s].items()} for s in subjects}
    r['grid'] = {k: [dict(p=list(q), mae=float(v)) for q, v in zip(GRID[k], grid[k])] for k in METHODS}
    return r, est


def main(cache, out):
    load.CACHE = Path(cache); out = Path(out); out.mkdir(exist_ok=True, parents=True)
    subjects = [s for s in load.SUBJECTS if (load.CACHE / f'{s}.npz').exists()]
    with Pool(4) as p:
        data = {s: (x, e) for s, x, e in p.imap(estimate, subjects)}
    r, est = score(data, subjects)
    (out / 'summary.json').write_text(json.dumps(r, ensure_ascii=False, indent=1))
    with open(out / 'subjects.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['사람', *(KO[k] + ' MAE' for k in METHODS), *(KO[k] + ' 끌려감%' for k in METHODS)])
        for i, s in enumerate(subjects):
            w.writerow([s, *(f"{r['mae'][k]['per_subject'][i]:.2f}" for k in METHODS), *(f"{r['drag'][k]['per_subject'][i]:.1f}" for k in METHODS)])
    with open(out / 'activities.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['활동', '방법', 'MAE', '하한', '상한', '끌려감%', '하한', '상한', '사람 수'])
        for a in r['activity']:
            for k in METHODS: w.writerow([a['name'], KO[k], *(f'{a[k][q]:.2f}' for q in ('mean', 'lo', 'hi')), *(f"{a['drag'][k][q]:.1f}" for q in ('mean', 'lo', 'hi')), a[k]['n']])
    with open(out / 'sensitivity.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, ['near', 'far', 'rms', 'base', 'track', 'sub', 'sub_track']); w.writeheader()
        for q in r['sensitivity']: w.writerow({k: round(v, 2) for k, v in q.items()})
    for s in subjects:
        np.savez(load.CACHE / f'est_{s}.npz', **data[s][0], **est[s])


if __name__ == '__main__':
    main(*(sys.argv[1:] or (R / 'data' / 'cache', R / 'results')))
