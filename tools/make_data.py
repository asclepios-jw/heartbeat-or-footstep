"""대표 구간과 요약을 data.js로 만든다. 구간을 고르는 규칙은 분석계획.md에 있다: uv run python tools/make_data.py"""
import base64, json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import lab, hr, load, analyze, method
import numpy as np
from analyze import ACT
VER, NAME = 'v2', 'harm'  # 화면에 싣는 대표 방법
LEN = 120  # 4분 = 창 120개
subs = load.SUBJECTS; X = {s: lab.old(s) for s in subs}; Z = {s: dict(np.load(load.CACHE / f'{VER}_{s}.npz')) for s in subs}
picked = json.loads((R / 'results' / VER / 'summary.json').read_text())['picked']
E = {s: {**X[s], 'rep': Z[s][NAME].astype(float), 'off': np.load(load.CACHE / f'v6_{s}.npz')['off']} for s in subs}
C = {s: dict(np.load(load.CACHE / f'v5_{s}.npz')) for s in subs}; T = json.loads((R / 'results/v5/summary.json').read_text())
err = {s: {k: np.abs(E[s][k] - E[s]['ref']) for k in ('base', 'rep')} for s in subs}


def runs(mask):
    d = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0])); return list(zip(d[::2], d[1::2]))


def sums(x): return np.convolve(x, np.ones(LEN), 'valid') / LEN


pick = []
for a in range(1, 9):
    m = sorted((float(err[s]['base'][E[s]['act'] == a].mean()), s) for s in subs if (E[s]['act'] == a).any())
    v, s = m[(len(m) - 1) // 2]; best = None
    long = [(i, j) for i, j in runs(E[s]['act'] == a) if j - i >= LEN] or [max(runs(E[s]['act'] == a), key=lambda q: q[1] - q[0])]
    for i, j in long:
        n = min(LEN, j - i)
        for k in range(i, j - n + 1):
            g = abs(err[s]['base'][k:k + n].mean() - v)
            if best is None or g < best[0] - 1e-9: best = (g, k, k + n)
    pick.append((ACT[a], a, s, best[1], best[2], 'median'))
d = [(float(q), s, k) for s in subs for k, q in enumerate(sums(err[s]['rep'] - err[s]['base']))]
for name, (v, s, k) in (('가장 좋아진 4분', min(d)), ('가장 나빠진 4분', max(d))):
    pick.append((name, None, s, k, k + LEN, 'best' if v < 0 and name[3] == '좋' else 'worst'))

show = (hr.F >= .5 - 1e-9) & (hr.F < 4.03)  # 30-240bpm, 1/32Hz로 줄여 담는다
def pack(p, gain=None):
    p = np.pad(p, ((0, 0), (1, 6)))  # 가까운 네 칸의 최댓값
    c = np.flatnonzero(np.isclose(hr.F * 32 % 1, 0) & show); q = np.stack([p[:, 1 + np.clip(c + k, 0, len(hr.F) + 4)] for k in (-1, 0, 1, 2)]).max(0)
    q = np.sqrt(q / np.maximum(q.max(1, keepdims=True), 1e-30))
    if gain is not None: q *= gain[:, None]
    return base64.b64encode((q * 255).astype(np.uint8).tobytes()).decode(), len(c)

segs, cache = [], {}
for name, a, s, i, j, why in pick:
    if s not in cache: cache[s] = hr.prepare(load.load(s))
    x, e = cache[s], E[s]; w = slice(i, j); g = picked[s][NAME]
    pp, pa = x['pp'][w], x['pa'][w]; full = np.zeros_like(pp); full[:, hr.BAND] = method.clean(pp, pa, x['rms'][w] >= hr.RMS_MIN, *g[:3])
    el = hr.eligible(x['rms'], x['share'])[w]; ov = hr.overlap(e['ref'], e['m'])[w]
    (m1, bins), (m2, _), (m3, _) = pack(pp), pack(pa, np.minimum(x['rms'][w] / hr.RMS_MIN, 1)), pack(full)
    q = dict(name=name, why=why, who=s, start=int(i) * 2, n=int(j - i), bins=bins, ppg=m1, acc=m2, clean=m3,
             act=[int(v) for v in e['act'][w]], ref=[round(float(v), 1) for v in e['ref'][w]], move=[round(float(v), 1) for v in e['m'][w]],
             state=[0 if not u else 1 if v else 2 for u, v in zip(el, ov)], est={}, drag={}, mae={})
    for k in ('base', 'rep', 'off'):
        v = e[k][w]; q['est'][k] = [round(float(z), 1) for z in v]; q['drag'][k] = [int(z) for z in (hr.dragged(v, e['ref'][w], e['m'][w]) & el & ~ov)]; q['mae'][k] = round(float(np.abs(v - e['ref'][w]).mean()), 2)
    v5 = C[s]; q['level'] = [int(v) for v in v5['level'][w]]; q['conf'] = [int(round(100 * v)) for v in v5['conf'][w]]
    segs.append(q); print(name, s, i * 2, j - i, q['mae'], {k: sum(v) for k, v in q['drag'].items()})

est = {k: {s: E[s][k] for s in subs} for k in ('base', 'track', 'rep', 'off')}
rep = {k: lab.report(est[k], X, subs) for k in est}; vs = lab.versus(est['rep'], est['base'], X, subs)
v1 = json.loads((R / 'results' / 'summary.json').read_text())
t6 = json.loads((R / 'results/v6/summary.json').read_text())
t7 = json.loads((R / 'results/v7/summary.json').read_text()); d7 = json.loads((R / 'results/v7/diag.json').read_text())
t8 = json.loads((R / 'results/v8/summary.json').read_text())
sm = dict(nn=dict(mae=t8['methods']['nn']['mae'], off=t8['methods']['nn_off']['mae'], diff=t8['compare']['nn-v2'], stairs=t8['methods']['nn']['activity']['계단']['mean'], bike=t8['methods']['nn']['activity']['자전거']['mean'], out=t8['outside']['mae']['nn'], out_diff=t8['outside']['compare']['nn-v2'], kind={k: v['nn'] for k, v in t8['outside']['kind'].items()}),
          ext=dict(n=t7['subjects'], records=len(t7['records']), mae=t7['mae'], diff=t7['compare']['v2-base'], kind={k: {q: v[q]['mean'] for q in ('base', 'track', 'v2', 'off')} | {'n': v['v2']['n']} for k, v in t7['kind'].items()}, diag=d7['wrist'], home=d7['dalia']),
          time=dict(rt=t6['methods']['rt']['mae'], off=t6['methods']['off']['mae'], rt_diff=t6['compare']['rt-v2'], off_diff=t6['compare']['off-v2'], late=t6['late_windows']['2'], stairs=t6['methods']['off']['activity']['계단']['mean'], ms=t6['ms_per_window']),
          hold=dict(curve=[dict(target=q['target'], held=q['held']['mean'], range=q['held_range'], within10=q['within10']['mean'], **{k: q['mae'][k] for k in ('mean', 'lo', 'hi')}) for q in T['curve'][T['use']]], best=[q['mae']['mean'] for q in T['curve']['oracle']],
                    activity={a: [dict(held=q['held']['mean'], mae=q['mae']['mean']) for q in v] for a, v in T['activity'].items()}, calibration=T['calibration']),
          windows=v1['windows'], people=len(subs), subjects=subs, mae={k: rep[k]['mae'] for k in rep}, drag={k: dict(rate={q: rep[k]['drag'][q] for q in ('mean', 'lo', 'hi')}, per_subject=rep[k]['drag']['per_subject']) for k in rep},
          chance={k: v1['drag']['base'][k] for k in ('chance', 'excess')}, overlap=v1['parts']['박자 있음, 겹침']['share'], fate=vs['fate'], broken=vs['broken'],
          activity=[dict(name=a, diff=vs['diff'][a], **{k: {q: rep[k]['activity'][a][q] for q in ('mean', 'lo', 'hi', 'n')} for k in rep}, drag={k: rep[k]['drag_activity'][a]['mean'] for k in rep}) for a in ACT],
          accel=lab.compare(rep['rep']['mae']['per_subject'], rep['track']['mae']['per_subject'], subs), stairs=json.loads((R / 'results/v3/diag.json').read_text())['계단'], history=json.loads((R / 'results' / 'history.json').read_text()))
lab.save(VER, 'page.json', sm)
dst = R / 'data.js'
dst.write_text('// tools/make_data.py가 만든 파일. 자료: PPG-DaLiA(Reiss 외 2019)에서 줄여 만든 것. CC BY 4.0\nvar DATA=' + json.dumps(dict(segments=segs, summary=lab.tidy(sm)), ensure_ascii=False, separators=(',', ':')) + ';\n')
print(dst.stat().st_size, {k: rep[k]['mae']['mean'] for k in rep}, vs['fate'], vs['broken'])
