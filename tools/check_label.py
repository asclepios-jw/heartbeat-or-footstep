"""정답 심박이 R봉우리와 맞고 창이 밀리지 않았는지 본다: uv run python tools/check_label.py"""
import json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'src')); import load
out = {}
for s in load.SUBJECTS:
    x = load.load(s); r = x['rpeaks'] / 700; L = x['label']; d = np.diff(r)
    keep = d >= .3  # 같은 봉우리가 두 번 적힌 것(1ms 간격 따위)은 심박 계산에서 뺀다
    t, h = r[1:][keep], 60 / d[keep]; q = {}
    for off in (-4, -2, 0, 2, 4):
        a = np.searchsorted(t, 2 * np.arange(len(L)) + off); b = np.searchsorted(t, 2 * np.arange(len(L)) + off + 8)
        q[off] = np.abs(np.array([h[i:j].mean() if j > i else np.nan for i, j in zip(a, b)]) - L)
    g = np.linalg.norm(x['acc'], axis=1)
    out[s] = dict(windows=len(L), nan=int(np.isnan(L).sum()), hr=[round(float(L.min()), 1), round(float(L.max()), 1)], double_peaks=int((~keep).sum()), median_g=round(float(np.median(g)), 3),
                  bvp_sec=len(x['bvp']) / 64, acc_sec=len(x['acc']) / 32, median_err={k: round(float(np.nanmedian(v)), 3) for k, v in q.items()}, p95_err=round(float(np.nanpercentile(q[0], 95)), 2))
    assert min(q, key=lambda k: np.nanmedian(q[k])) == 0, s
    print(s, out[s])
(R / 'results' / 'label_check.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
