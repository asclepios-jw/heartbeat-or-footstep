"""v7 결과를 본 뒤의 탐색: 다른 자료에서 왜 무너졌나. 아무것도 고치지 않고 센다. uv run python tools/diag_ext.py"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import lab, hr, load, ext, method
import numpy as np


def look(x, est, conf=None):
    q = hr.norm(x['pp'][:, hr.BAND]); c = hr.norm(method.clean(x['pp'], x['pa'], x['rms'] >= hr.RMS_MIN, 4.)); ref = x['ref']; at = np.abs(hr.BPM[None] - ref[:, None]) <= 5
    a0, a1 = np.where(at, q, 0).max(1), np.where(at, c, 0).max(1); ov = hr.overlap(ref, x['m']) & hr.eligible(x['rms'], x['share']); bad = np.abs(est - ref) > 10
    beat = np.stack([k * x['m'] for k in (.5, 1)], 1); near = (np.abs(ref[:, None] - beat) <= 10).any(1) & hr.eligible(x['rms'], x['share'])
    o = dict(visible=100 * (a0 >= .5).mean(), erased=100 * ((a0 >= .5) & (a1 < .1)).mean(), overlap=100 * ov.mean(), overlap_half_or_same=100 * near.mean(), bad=100 * bad.mean(), bad_high=100 * (bad & (est > ref)).mean(), over150=100 * (est > 150).mean(), rms=float(np.median(x['rms'])),
             longest_bad=2 * max((len(g) for g in ''.join('b' if b else ' ' for b in bad).split()), default=0))
    if conf is not None: o |= dict(said=100 * conf.mean(), was=100 * (~bad).mean())
    return o


rec = {}
for n in [p.stem for p in sorted(ext.DIR.glob('*.hea'))]:
    z = np.load(load.CACHE / f'ext_{n}.npz'); rec[n] = look(hr.prepare(ext.load(n)[0]), z['v2'], z['conf']) | dict(kind=ext.KIND[n.split('_', 1)[1]]); print(n, {k: round(v) if k != 'rms' else round(v, 2) for k, v in rec[n].items() if k != 'kind'})
home = {'걷기': [], '자전거': []}
for s in load.SUBJECTS:
    x = hr.prepare(load.load(s)); e = np.load(load.CACHE / f'v2_{s}.npz')['harm']; c = np.load(load.CACHE / f'v5_{s}.npz')['conf']
    for name, a in (('걷기', 7), ('자전거', 4)):
        w = x['act'] == a
        if w.any(): home[name].append(look({k: v[w] for k, v in x.items() if k in ('pp', 'pa', 'rms', 'share', 'm', 'ref')}, e[w], c[w]))
ks = [k for k in home['걷기'][0]]
avg = lambda v: {k: float(np.mean([r[k] for r in v])) for k in ks}
out = dict(records=rec, wrist={g: avg([r for r in rec.values() if r['kind'] == g]) for g in ext.KIND.values()}, dalia={g: avg(v) for g, v in home.items()})
lab.save('v7', 'diag.json', out); print('---', *ks)
for a in ('wrist', 'dalia'):
    for g, v in out[a].items(): print(a, g, {k: round(q, 1) for k, q in v.items()})
