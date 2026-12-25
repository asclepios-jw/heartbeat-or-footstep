"""v3 까닭 찾기(탐색): 활동마다 정답 박자의 자리가 맥파에 남아 있나, 빼면서 지워지나, 추적기가 놓치나. uv run python tools/diag_stairs.py"""
import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import lab, hr, load, method
import json
import numpy as np
picked = json.loads((R / 'results/v2/summary.json').read_text())['picked']; rows = {a: [] for a in lab.ACT}
near = np.abs
for s in load.SUBJECTS:
    x = hr.prepare(load.load(s)); est = np.load(load.CACHE / f'v2_{s}.npz')['harm']; mv = x['rms'] >= hr.RMS_MIN
    q = hr.norm(x['pp'][:, hr.BAND]); c = hr.norm(method.clean(x['pp'], x['pa'], mv, *picked[s]['harm'][:3])); ref = x['ref']
    at = np.abs(hr.BPM[None] - ref[:, None]) <= 5
    top = lambda p: np.where(at, p, 0).max(1)
    a0, a1 = top(q), top(c); err = np.abs(est - ref); el = hr.eligible(x['rms'], x['share'])
    same = el & (np.abs(x['m'] - ref) <= 10); half = el & (np.abs(x['m'] / 2 - ref) <= 10); bad = err > 10
    for a, name in enumerate(lab.ACT):
        w = x['act'] == a
        if w.any():
            f = lambda k: 100 * k[w].mean()
            rows[name].append(dict(mae=err[w].mean(), visible=f(a0 >= .5), erased=f((a0 >= .5) & (a1 < .1)), same=f(same), half=f(half), mae_same=lab.analyze.nm(err[w & same]), mae_half=lab.analyze.nm(err[w & half]), mae_none=lab.analyze.nm(err[w & ~same & ~half]),
                                   bad=f(bad), bad_low=f(bad & (est < ref)), bad_nosignal=f(bad & (a0 < .5)), bad_erased=f(bad & (a0 >= .5) & (a1 < .1)), bad_lost=f(bad & (a0 >= .5) & (a1 >= .1)), hr=ref[w].mean(), beat=np.median(x['m'][w & el]) if (w & el).any() else np.nan))
out = {a: {k: float(np.nanmean([r[k] for r in v])) for k in v[0]} for a, v in rows.items()}
lab.save('v3', 'diag.json', out)
ks = list(out['계단']); print(' ' * 8, *(f'{k[:9]:>9}' for k in ks))
for a, v in out.items(): print(f'{a:8}', *(f'{v[k]:9.1f}' for k in ks))
