"""신뢰도: 정답 없이 구하는 값으로 추정이 10bpm 안에 들었을 확률을 매긴다."""
import numpy as np

import hr
import method

FEATURES = ['점수 차이', '맥파 세기', '뺀 뒤 세기', '뾰족함', '움직임 크기', '박자 몫', '박자와의 거리', '직전과의 차이', '최근 흔들림', '두 봉우리 차이', '추정값']


def track_gap(p, b, bpm=hr.BPM, eps=.01, away=10.):
    """hr.track과 같은 추정값과, 고른 값에서 away 넘게 떨어진 곳과의 점수 차이."""
    e = np.log(hr.norm(p) + eps); r = bpm / b; s = e[0].copy(); out, gap = np.empty(len(p), int), np.empty(len(p))
    for t in range(len(p)):
        if t:
            s = e[t] + np.maximum(np.maximum.accumulate(s + r) - r, np.maximum.accumulate((s - r)[::-1])[::-1] + r); s -= s.max()
        out[t] = i = s.argmax(); gap[t] = s[i] - s[np.abs(bpm - bpm[i]) > away].max()
    return bpm[out], gap


def features(x, a, h, d, b):
    """x는 hr.prepare의 결과. (추정값, 창 x 특징)"""
    mv = x['rms'] >= hr.RMS_MIN; q = hr.norm(x['pp'][:, hr.BAND]); c = method.clean(x['pp'], x['pa'], mv, a, h, d); est, gap = track_gap(c, b)
    c = hr.norm(c); i = np.abs(hr.BPM[None] - est[:, None]).argmin(1); k = np.arange(len(est)); jump = np.abs(np.diff(est, prepend=est[0]))
    wob = np.array([est[max(0, t - 9):t + 1].std() for t in k])
    f = [gap, q[k, i], c[k, i], np.log(1 / q.mean(1)), np.log(x['rms'] + 1e-3), x['share'], np.minimum(hr.nearest(est, x['m']), 20), np.minimum(jump, 30), np.minimum(wob, 30), np.minimum(np.abs(hr.BPM[c.argmax(1)] - hr.BPM[q.argmax(1)]), 30), est]
    return est, np.stack(f, 1)


def logistic(F, y, l2=1., it=30):
    """표준화한 로지스틱 회귀(뉴턴법). 사람마다 무게가 같도록 부르는 쪽에서 무게를 줄 수 있다."""
    mu, sd = F.mean(0), F.std(0) + 1e-9; Z = np.c_[np.ones(len(F)), (F - mu) / sd]; w = np.zeros(Z.shape[1]); L = np.diag(np.r_[0, np.full(F.shape[1], l2)])
    for _ in range(it):
        p = 1 / (1 + np.exp(-Z @ w)); w = w + np.linalg.solve(Z.T @ (Z * (p * (1 - p))[:, None]) + L, Z.T @ (y - p) - L @ w)
    return dict(mu=mu, sd=sd, w=w)


def prob(m, F):
    return 1 / (1 + np.exp(-(np.c_[np.ones(len(F)), (F - m['mu']) / m['sd']] @ m['w'])))
