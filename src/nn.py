"""v8: 작은 신경망. 사람 하나씩 빼고 배운다. GPU를 20분 넘게 잡지 않도록 시간이 되면 멈추고, 다시 부르면 이어서 한다.
flock 잠금파일 uv run --group nn python src/nn.py [초]"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '4')
import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hr
import lab
import load

T, STEP, SEEDS, EPOCHS, BATCH = 8, 2, (0, 1, 2), 4, 512
IDX = lab.IB[::STEP]; BPM = hr.F[IDX] * 60
BS = (.5, 1., 2., 4., 8.)


def inputs(x):
    """창마다 (7, 주파수): 맥파와 가속도의 진폭을 f, 2f, f/2 자리에서 읽은 것과 움직임 크기. 앞날은 보지 않는다."""
    def three(p):
        q = np.sqrt(p / np.maximum(p[:, hr.BAND].max(1, keepdims=True), 1e-30)).clip(0, 3); n = q.shape[1]
        up = np.where(2 * IDX < n, q[:, np.minimum(2 * IDX, n - 1)], 0); return [q[:, IDX], up, (q[:, IDX // 2] + q[:, np.minimum(IDX // 2 + IDX % 2, n - 1)]) / 2]
    r = np.repeat(np.log10(x['rms'] + 1e-3)[:, None], len(IDX), 1)
    return np.stack([*three(x['pp']), *three(x['pa']), r], 1).astype(np.float32)


def stack_index(n):
    """창마다 지난 T개 창의 번호. 앞이 모자라면 첫 창을 되풀이한다."""
    return np.maximum(np.arange(n)[:, None] + np.arange(1 - T, 1), 0)


def target(ref):
    d = np.exp(-(BPM[None] - ref[:, None]) ** 2 / (2 * 3. ** 2)); return (d / d.sum(1, keepdims=True)).astype(np.float32)


class Net(nn.Module):
    def __init__(self, c=24):
        super().__init__(); L = []; k = 7
        for i, (d, w) in enumerate(((1, 16), (2, c), (4, c), (8, 32))):
            L += [nn.Conv2d(k, w, (3, 7), padding=(1, 3 * d), dilation=(1, d)), nn.BatchNorm2d(w), nn.ReLU()]; k = w
        self.body, self.time, self.head = nn.Sequential(*L), nn.Conv2d(k, 32, (T, 1)), nn.Sequential(nn.ReLU(), nn.Dropout(.2), nn.Conv1d(32, 1, 1))

    def forward(self, x):  # (묶음, 7, T, 주파수)
        return self.head(self.time(self.body(x))[:, :, 0])[:, 0]


def gather(X, base, idx):
    return X[base[idx]].permute(0, 2, 1, 3)


def fit(X, G, Y, tr, va, seed, dev):
    torch.manual_seed(seed); m = Net().to(dev); opt = torch.optim.AdamW(m.parameters(), 1e-3, weight_decay=1e-3); n = len(tr); steps = EPOCHS * (n // BATCH)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps); best = (9e9, None, 0); k = 0; sc = torch.amp.GradScaler(dev, enabled=dev == 'cuda'); half = (n // BATCH) // 2
    for ep in range(EPOCHS):
        p = tr[torch.randperm(n, device=dev)]
        for b in range(n // BATCH):
            i = p[b * BATCH:(b + 1) * BATCH]
            with torch.autocast(dev, enabled=dev == 'cuda', dtype=torch.float16): z = m(gather(X, G, i))
            loss = -(Y[i] * torch.log_softmax(z.float(), 1)).sum(1).mean()
            opt.zero_grad(); sc.scale(loss).backward(); sc.step(opt); sc.update(); sch.step(); k += 1
            if k % half == 0:
                q = predict(m, X, G, va, log=True); v = float(-(Y[va] * q).sum(1).mean())
                if v < best[0]: best = (v, {a: t.clone() for a, t in m.state_dict().items()}, k)
                m.train()
    m.load_state_dict(best[1]); return m, best[0], best[2] / (n // BATCH)


@torch.no_grad()
def predict(m, X, G, idx, log=False):
    m.eval(); f = torch.log_softmax if log else torch.softmax
    with torch.autocast(X.device.type, enabled=X.is_cuda, dtype=torch.float16): z = [m(gather(X, G, i)) for i in idx.split(2048)]
    return f(torch.cat(z).float(), 1)


def main(limit):
    t0 = time.time(); dev = 'cuda' if torch.cuda.is_available() else 'cpu'; S = load.SUBJECTS; xs, gs, ys, at, k = [], [], [], {}, 0; ref = {}
    for s in S:
        x = hr.prepare(load.load(s)); n = x['n']; xs.append(inputs(x)); gs.append(stack_index(n) + k); ys.append(target(x['ref'])); ref[s] = x['ref']; at[s] = torch.arange(k, k + n, device=dev); k += n
    X, G, Y = (torch.from_numpy(np.concatenate(v)).to(dev) for v in (xs, gs, ys)); print(X.shape, sum(p.numel() for p in Net().parameters()), '매개변수', round(time.time() - t0), '초', flush=True)
    for j, s in enumerate(S):
        out = load.CACHE / f'nn_{s}.npz'
        if out.exists(): continue
        if time.time() - t0 > limit: print('시간이 되어 멈춤. 다시 부르면 이어서 한다', flush=True); return 1
        va = [S[(j + 1 + i) % len(S)] for i in range(3)]; tr = torch.cat([at[t] for t in S if t != s and t not in va]); vi = torch.cat([at[t] for t in va]); t1 = time.time(); P, V, info = [], {t: 0 for t in va}, []
        for seed in SEEDS:
            m, v, ep = fit(X, G, Y, tr, vi, seed, dev); P.append(predict(m, X, G, at[s]).cpu().numpy()); info.append((v, ep))
            for t in va: V[t] = V[t] + predict(m, X, G, at[t]).cpu().numpy() / len(SEEDS)
        grid = np.mean([[np.abs(e - ref[t]).mean() for e in lab.track_many(V[t][:, None], BS, bpm=BPM)[0]] for t in va], 0)
        np.savez_compressed(out, p=np.stack(P).astype(np.float16), b=BS[int(grid.argmin())], val=grid, info=np.array(info)); print(s, '검증', np.round(grid, 2), '회차', [round(e, 1) for _, e in info], round(time.time() - t1), '초', flush=True)
    out = load.CACHE / 'nn_final.pt'  # 다른 자료에 쓸 것: S13~S15로 멈출 때를 정하고 나머지 12명으로 배운다
    if not out.exists():
        va = S[-3:]; tr, vi = torch.cat([at[t] for t in S if t not in va]), torch.cat([at[t] for t in va]); W, V = [], {t: 0 for t in va}
        for seed in SEEDS:
            m, v, ep = fit(X, G, Y, tr, vi, seed, dev); W.append({a: t.cpu() for a, t in m.state_dict().items()})
            for t in va: V[t] = V[t] + predict(m, X, G, at[t]).cpu().numpy() / len(SEEDS)
        grid = np.mean([[np.abs(e - ref[t]).mean() for e in lab.track_many(V[t][:, None], BS, bpm=BPM)[0]] for t in va], 0); torch.save(dict(w=W, b=BS[int(grid.argmin())]), out); print('마지막', np.round(grid, 2), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(float(sys.argv[1]) if len(sys.argv) > 1 else 900))
