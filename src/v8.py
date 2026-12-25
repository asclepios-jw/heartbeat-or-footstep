"""v8 채점: 신경망의 확률을 잇고 규칙 방법과 견준다. src/nn.py를 먼저 끝까지 돌린다. uv run --group nn python src/v8.py"""
import lab
import numpy as np

import ext
import hr
import json
import load
import nn as net
import stats
import torch
from v6 import viterbi

BPM = net.BPM


def outside(S7):
    """다른 자료: 12명으로 배운 신경망 3개의 확률 평균. 고르는 것은 없다."""
    z = torch.load(load.CACHE / 'nn_final.pt', weights_only=True); out = {}
    for n in S7['records']:
        x = hr.prepare(ext.load(n)[0]); X, G = torch.from_numpy(net.inputs(x)), torch.from_numpy(net.stack_index(x['n'])); p = 0
        for w in z['w']:
            m = net.Net(); m.load_state_dict(w); p = p + net.predict(m, X, G, torch.arange(x['n'])).numpy() / len(z['w'])
        o = np.load(load.CACHE / f'ext_{n}.npz'); e = {'nn_raw': BPM[p.argmax(1)], 'nn': hr.track(p, z['b'], BPM), 'nn_off': viterbi(p, z['b'], BPM)}
        out[n] = {k: float(np.abs(v - o['ref']).mean()) for k, v in e.items()}
    P = S7['subjects']; m = {k: [float(np.mean([out[n][k] for n, r in S7['records'].items() if r['subject'] == s])) for s in P] for k in ('nn_raw', 'nn', 'nn_off')}; m['v2'] = S7['mae']['v2']['per_subject']
    c = lab.compare(m['nn'], m['v2'], P); ps = [S7['compare'][k]['p'] for k in ('v2-base', 'v2-v1', 'off-v2')] + [c['p']]; c['p_holm_4'] = float(stats.holm(ps)[3])
    return dict(b=z['b'], records=out, mae={k: lab.analyze.ms(v) | dict(per_subject=v) for k, v in m.items()}, compare={'nn-v2': c, 'nn-base(덧붙임)': lab.compare(m['nn'], S7['mae']['base']['per_subject'], P)},
                kind={g: {k: float(np.mean([out[n][k] for n, r in S7['records'].items() if r['kind'] == g])) for k in ('nn_raw', 'nn', 'nn_off')} for g in ext.KIND.values()})

if __name__ == '__main__':
    S = load.SUBJECTS; X = {s: lab.old(s) for s in S}; Z = {s: np.load(load.CACHE / f'nn_{s}.npz') for s in S}
    est = {'v2': {s: np.load(load.CACHE / f'v2_{s}.npz')['harm'].astype(float) for s in S}, 'off': {s: np.load(load.CACHE / f'v6_{s}.npz')['off'] for s in S}, 'nn_raw': {}, 'nn': {}, 'nn_off': {}, 'mix(탐색)': {}}
    seeds = np.zeros((len(S), 3))
    for j, s in enumerate(S):
        P = Z[s]['p'].astype(float); b = float(Z[s]['b']); p = P.mean(0)
        est['nn_raw'][s] = BPM[p.argmax(1)]; est['nn'][s] = hr.track(p, b, BPM); est['nn_off'][s] = viterbi(p, b, BPM)
        est['mix(탐색)'][s] = (est['nn'][s] + est['v2'][s]) / 2
        seeds[j] = [np.abs(hr.track(q, b, BPM) - X[s]['ref']).mean() for q in P]
    rep = {k: lab.report(v, X, S) for k, v in est.items()}; m = {k: rep[k]['mae']['per_subject'] for k in rep}
    c = {'nn-v2': lab.compare(m['nn'], m['v2'], S), 'nn_off-off': lab.compare(m['nn_off'], m['off'], S)}
    for q, h in zip(c.values(), stats.holm([q['p'] for q in c.values()])): q['p_holm'] = float(h)
    O = outside(json.loads((lab.R / 'results/v7/summary.json').read_text()))
    lab.save('v8', 'summary.json', dict(outside=O, methods=rep, compare=c, seeds=seeds.mean(0), b={s: float(Z[s]['b']) for s in S}, epochs={s: Z[s]['info'][:, 1].tolist() for s in S}))
    for k in rep: print(k, {q: round(rep[k]['mae'][q], 2) for q in ('mean', 'lo', 'hi')}, 'drag', round(rep[k]['drag']['mean'], 1), 'in10', round(rep[k]['within10']['mean'], 1), {a: round(v['mean'], 1) for a, v in rep[k]['activity'].items()})
    for k, q in c.items(): print(k, {z: q[z] for z in ('mean', 'lo', 'hi', 'median', 'p', 'p_holm', 'worse')})
    print(seeds.mean(0), {s: float(Z[s]['b']) for s in S}); print(np.round(m['nn'], 1)); print(np.round(m['v2'], 1))
    print('다른 자료', {k: {q: round(v[q], 1) for q in ('mean', 'lo', 'hi')} for k, v in O['mae'].items()}, {k: {q: round(z, 1) for q, z in v.items()} for k, v in O['kind'].items()}); print({k: {z: q[z] for z in q if z != 'per_subject'} for k, q in O['compare'].items()})
