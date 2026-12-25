"""결과를 본 뒤 덧붙인 탐색(계획에 없던 것): 끌려간 창이 어느 박자(1/2, 1, 2배)에 가 있나, S5를 빼면 어떤가. uv run python tools/explore.py"""
import json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import hr, load
r = json.loads((R / 'results' / 'summary.json').read_text()); out = {'which_beat': {}}
E = {s: dict(np.load(load.CACHE / f'est_{s}.npz')) for s in r['subjects']}
for k in ('base', 'track', 'sub_track'):
    rows = []; walk = []
    for x in E.values():
        w = hr.eligible(x['rms'], x['share']) & ~hr.overlap(x['ref'], x['m']) & hr.dragged(x[k], x['ref'], x['m'])
        d = np.abs(x[k][:, None] / 60 - x['m'][:, None] / 60 * np.array(hr.MULT)); j = d.argmin(1)
        rows.append([100 * np.mean(j[w] == i) for i in range(3)])
        q = w & (x['act'] == 7); walk.append([100 * np.mean(j[q] == i) for i in range(3)] if q.any() else [np.nan] * 3)
    out['which_beat'][k] = dict(all=dict(zip(('half', 'same', 'double'), np.nanmean(rows, 0).round(1).tolist())), walking=dict(zip(('half', 'same', 'double'), np.nanmean(walk, 0).round(1).tolist())))
a, b = (np.array(r['mae'][k]['per_subject']) for k in ('sub_track', 'track')); d = a - b
out['sub_track_minus_track'] = dict(median=round(float(np.median(d)), 2), without_S5=round(float(np.delete(d, r['subjects'].index('S5')).mean()), 2), S5=round(float(d[r['subjects'].index('S5')]), 2))
(R / 'results' / 'explore.json').write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps(out, ensure_ascii=False))
