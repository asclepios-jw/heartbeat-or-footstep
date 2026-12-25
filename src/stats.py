import numpy as np

SEED = 20261225


def boot(x, n=10000):
    """사람 단위 부트스트랩 평균의 95% 구간. NaN인 사람은 뺀다."""
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    m = x[np.random.default_rng(SEED).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, (2.5, 97.5)))


def signflip(d):
    """부호 바꾸기 정확 검정(양쪽)."""
    d = np.asarray(d, float); k = len(d)
    s = 1 - 2 * ((np.arange(2 ** k)[:, None] >> np.arange(k)) & 1)
    return float((np.abs(s @ d) >= abs(d.sum()) - 1e-9).mean())


def holm(p):
    p = np.asarray(p, float); o = p.argsort(); q = np.empty(len(p)); q[o] = np.minimum(np.maximum.accumulate(p[o] * (len(p) - np.arange(len(p)))), 1)
    return q


def loso(e):
    """e[사람, 매개변수] 오차. 사람마다 나머지 사람의 평균이 가장 작은 매개변수의 번호."""
    e = np.asarray(e, float)
    return ((e.sum(0) - e) / (len(e) - 1)).argmin(1)
