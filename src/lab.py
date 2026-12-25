"""v2부터 함께 쓰는 것: 여러 매개변수를 한꺼번에 잇는 추적기, 사람 빼기 채점, 비교, 저장."""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(v, '1')
import json
from pathlib import Path

import numpy as np

import analyze
import hr
import load
import stats

R = Path(__file__).resolve().parent.parent
ACT = analyze.ACT
NB = int(hr.BAND.sum())
IB = np.flatnonzero(hr.BAND)


def extend(pa, h, d, only_half=False):
    """가속도 스펙트럼(0-4Hz 전체)에 절반 박자(h)와 두 배 박자(d)를 더한 빼기 모양. 찾는 범위만 돌려준다."""
    half = np.zeros((*pa.shape[:-1], NB)); ok = 2 * IB < pa.shape[-1]
    half[..., ok] = pa[..., 2 * IB[ok]]
    if only_half: return half
    j = IB // 2; dbl = (pa[..., j] + pa[..., np.minimum(j + IB % 2, pa.shape[-1] - 1)]) / 2
    return np.maximum(pa[..., IB], np.maximum(h * half, d * dbl))


def track_many(p, b, bpm=hr.BPM, eps=.01, step=None):
    """hr.track을 (창, 매개변수, 주파수)에 한꺼번에 한다. p가 함수면 창마다 불러 쓴다. (매개변수, b, 창)을 돌려준다."""
    eps = np.asarray(eps, float).reshape(-1, 1) if np.ndim(eps) else eps  # 매개변수마다 다른 바닥값도 받는다
    get, n = (p, step) if callable(p) else ((lambda t: p[t]), len(p))
    r = bpm / np.asarray(b, float)[:, None]; s = None
    for t in range(n):
        q = get(t); e = np.log(q / np.maximum(q.max(-1, keepdims=True), 1e-30) + eps)[:, None, :]
        if s is None:
            s = np.repeat(e, len(r), 1); out = np.empty((n, *s.shape[:2]), np.int32)
        else:
            left = np.maximum.accumulate(s + r, -1) - r
            right = np.maximum.accumulate((s - r)[..., ::-1], -1)[..., ::-1] + r
            s = e + np.maximum(left, right); s -= s.max(-1, keepdims=True)
        out[t] = s.argmax(-1)
    return bpm[np.moveaxis(out, 0, -1)]


def maes(est, ref):
    return np.nanmean(np.abs(est - ref), -1)


def pick(E, subjects):
    """E[사람] = (매개변수, 창) 추정값과 정답의 오차표에서 사람 빼기로 고른 번호."""
    return dict(zip(subjects, stats.loso(np.array([E[s] for s in subjects]))))


def compare(new, old, subjects):
    d = np.asarray(new) - np.asarray(old)
    return dict(**analyze.ms(d), median=float(np.median(d)), p=stats.signflip(d), worse=[s for s, q in zip(subjects, d) if q > 0], per_subject=d.tolist())


def report(est, X, subjects):
    """한 방법의 점수: 전체, 활동별, 겹침별, 끌려감과 그 자리."""
    err = {s: np.abs(est[s] - X[s]['ref']) for s in subjects}
    mae = [float(np.nanmean(err[s])) for s in subjects]
    out = dict(mae=analyze.ms(mae) | dict(per_subject=mae), within10=analyze.ms([100 * np.mean(err[s] <= 10) for s in subjects]))
    out['activity'] = {ACT[a]: analyze.ms([analyze.nm(err[s][X[s]['act'] == a]) for s in subjects]) | dict(per_subject=[analyze.nm(err[s][X[s]['act'] == a]) for s in subjects]) for a in range(9)}
    el = {s: hr.eligible(X[s]['rms'], X[s]['share']) for s in subjects}; ov = {s: hr.overlap(X[s]['ref'], X[s]['m']) for s in subjects}
    out['overlap_mae'] = analyze.ms([analyze.nm(err[s][el[s] & ov[s]]) for s in subjects])
    rate = [analyze.drag_rate(est[s], X[s]) for s in subjects]
    out['drag'] = analyze.ms(rate) | dict(per_subject=rate)
    out['drag_activity'] = {ACT[a]: analyze.ms([analyze.drag_rate(est[s], X[s], act=a) for s in subjects]) for a in range(9)}
    w = []
    for s in subjects:
        x = X[s]; ok = el[s] & ~ov[s]; k = hr.dragged(est[s], x['ref'], x['m']) & ok
        j = np.abs(est[s][:, None] - x['m'][:, None] * np.array(hr.MULT)).argmin(1)
        w.append([100 * (k & (j == i)).sum() / ok.sum() for i in range(3)])
    out['drag_where'] = dict(zip(('half', 'same', 'double'), np.mean(w, 0).tolist()))
    return out


def versus(est, base, X, subjects):
    """보정 전과 견준 것: 끌려간 창이 어떻게 되었나, 맞던 창을 얼마나 망쳤나, 활동별 차이."""
    fate, broken = [], []
    for s in subjects:
        x = X[s]; err, e0 = np.abs(est[s] - x['ref']), np.abs(base[s] - x['ref'])
        w = hr.eligible(x['rms'], x['share']) & ~hr.overlap(x['ref'], x['m']) & hr.dragged(base[s], x['ref'], x['m'])
        good, still = err[w] <= 10, hr.dragged(est[s], x['ref'], x['m'])[w]
        fate.append([100 * analyze.nm(q) for q in (good, still, ~good & ~still)]); broken.append(100 * np.mean((e0 <= 10) & (err > 10)))
    diff = {}
    for a in range(9):
        d = [analyze.nm((np.abs(est[s] - X[s]['ref']) - np.abs(base[s] - X[s]['ref']))[X[s]['act'] == a]) for s in subjects]
        diff[ACT[a]] = analyze.ms(d) | dict(worse=[s for s, q in zip(subjects, d) if q > 0])
    return dict(fate=dict(zip(('correct', 'still', 'other_wrong'), (analyze.ms(c) for c in np.array(fate).T))), broken=analyze.ms(broken), diff=diff)


def tidy(v):
    if isinstance(v, (np.floating, float)): return None if v != v else round(float(v), 4)
    if isinstance(v, np.integer): return int(v)
    if isinstance(v, dict): return {str(k): tidy(q) for k, q in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)): return [tidy(q) for q in v]
    return v


def save(ver, name, obj):
    f = R / 'results' / ver / name; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(tidy(obj), ensure_ascii=False, indent=1))


def old(s):
    """v1의 사람 빼기 추정값과 창 정보."""
    return dict(np.load(load.CACHE / f'est_{s}.npz'))
