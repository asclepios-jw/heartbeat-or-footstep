"""대표 구간과 요약을 data.js로 만든다. 구간을 고르는 규칙은 분석계획.md에 있다: uv run python tools/make_data.py [캐시] [결과] [출력]"""
import base64, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import hr, load, stats
from analyze import ACT
args = sys.argv[1:]; load.CACHE = Path(args[0]) if args else load.CACHE; res = Path(args[1]) if args else R / 'results'; dst = Path(args[2]) if args else R / 'data.js'
LEN = 120  # 4분 = 창 120개
r = json.loads((res / 'summary.json').read_text()); subs = r['subjects']
E = {s: dict(np.load(load.CACHE / f'est_{s}.npz')) for s in subs}
err = {s: {k: np.abs(E[s][k] - E[s]['ref']) for k in ('base', 'sub_track')} for s in subs}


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
d = [(float(q), s, k) for s in subs for k, q in enumerate(sums(err[s]['sub_track'] - err[s]['base']))]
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
    x, e = cache[s], E[s]; w = slice(i, j); alpha = r['picked'][s]['sub_track'][0]
    pp, pa = x['pp'][w], x['pa'][w]; full = np.zeros_like(pp); full[:, hr.BAND] = hr.subtract(pp[:, hr.BAND], pa[:, hr.BAND], x['rms'][w] >= hr.RMS_MIN, alpha)
    el = hr.eligible(x['rms'], x['share'])[w]; ov = hr.overlap(e['ref'], e['m'])[w]
    (m1, bins), (m2, _), (m3, _) = pack(pp), pack(pa, np.minimum(x['rms'][w] / hr.RMS_MIN, 1)), pack(full)
    q = dict(name=name, why=why, who=s, start=int(i) * 2, n=int(j - i), bins=bins, ppg=m1, acc=m2, clean=m3, alpha=alpha, b=r['picked'][s]['sub_track'][1],
             act=[int(v) for v in e['act'][w]], ref=[round(float(v), 1) for v in e['ref'][w]], move=[round(float(v), 1) for v in e['m'][w]],
             state=[0 if not u else 1 if v else 2 for u, v in zip(el, ov)], est={}, drag={}, mae={})
    for k in ('base', 'track', 'sub_track'):
        v = e[k][w]; q['est'][k] = [round(float(z), 1) for z in v]; q['drag'][k] = [int(z) for z in (hr.dragged(v, e['ref'][w], e['m'][w]) & el & ~ov)]; q['mae'][k] = round(float(np.abs(v - e['ref'][w]).mean()), 2)
    segs.append(q); print(name, s, i * 2, j - i, q['mae'], {k: sum(v) for k, v in q['drag'].items()})
keep = ('base', 'track', 'sub', 'sub_track', 'nlms', 'nlms_track')
sm = dict(windows=r['windows'], people=len(subs), subjects=subs, mae={k: {q: r['mae'][k][q] for q in ('mean', 'lo', 'hi', 'per_subject')} for k in keep}, compare=r['compare'], drag=r['drag'], fate=r['fate'], broken=r['broken'], parts=r['parts'],
          activity=[{q: a[q] for q in ('name', 'diff', *keep)} | {'drag': a['drag']} for a in r['activity']])
def tidy(v):
    if isinstance(v, float): return None if v != v else round(v, 4)
    if isinstance(v, dict): return {k: tidy(q) for k, q in v.items()}
    return [tidy(q) for q in v] if isinstance(v, list) else v
dst.write_text('// tools/make_data.py가 만든 파일. 자료: PPG-DaLiA(Reiss 외 2019)에서 줄여 만든 것. CC BY 4.0\nvar DATA=' + json.dumps(dict(segments=segs, summary=tidy(sm)), ensure_ascii=False, separators=(',', ':')) + ';\n')
print(dst.stat().st_size)
