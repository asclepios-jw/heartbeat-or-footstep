"""심박 추정과 끌려감 판정. 정의는 분석계획.md에 있다."""
import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

FS, FS_ACC, WIN, HOP = 64, 32, 8, 2          # Hz, Hz, 초, 초
DF = 1 / 128                                 # 스펙트럼 간격(Hz)
F = np.arange(0, 4 + DF / 2, DF)             # 0-4Hz
LO, HI = 40 / 60, 200 / 60                   # 심박을 찾는 범위(Hz)
BAND = (F >= LO - 1e-9) & (F <= HI + 1e-9)
BPM = F[BAND] * 60
MOVE = (F >= .5) & (F <= 4)
RMS_MIN, SHARE_MIN, NEAR, FAR = .05, .30, 5., 10.
MULT = (.5, 1., 2.)


def bandpass(x, fs):
    return sosfiltfilt(butter(4, (.4, 4), 'bandpass', fs=fs, output='sos'), x, axis=0)


def windows(x, fs, n):
    """앞에서부터 n개 창. (창, 표본, ...)"""
    i = np.arange(n)[:, None] * HOP * fs + np.arange(WIN * fs)
    return x[i]


def spectrum(w, fs):
    """창마다 0-4Hz 전력. 진폭 a인 사인파의 봉우리가 표본화 속도와 무관하게 같은 값이 되도록 나눈다."""
    n = w.shape[1]
    h = np.hanning(n + 1)[:n].reshape(1, n, *[1] * (w.ndim - 2))
    s = np.fft.rfft((w - w.mean(1, keepdims=True)) * h, int(round(fs / DF)), axis=1)[:, :len(F)]
    return np.abs(s / h.sum()) ** 2


def movement(acc_w, pa):
    """움직임 주파수(bpm), RMS(g), 봉우리 +-0.25Hz의 전력 비율. pa는 세 축을 더한 스펙트럼."""
    rms = np.sqrt(((acc_w - acc_w.mean(1, keepdims=True)) ** 2).mean(1).sum(1))
    p, f = pa[:, MOVE], F[MOVE]
    m = f[p.argmax(1)]
    share = np.where(np.abs(f - m[:, None]) <= .25 + 1e-9, p, 0).sum(1) / np.maximum(p.sum(1), 1e-30)
    return m * 60, rms, share


def norm(p):
    return p / np.maximum(p.max(1, keepdims=True), 1e-30)


def subtract(pp, pa, moving, a):
    """맥파 스펙트럼에서 가속도 스펙트럼을 뺀다. 둘 다 찾는 범위만 받는다. 움직임이 작은 창은 그대로 둔다."""
    q = norm(pp)
    return np.where(moving[:, None], np.maximum(q - a * norm(pa), 0), q)


def nlms(x, ref, taps, mu):
    """정규화 LMS. ref(표본, 축)로 x의 움직임 성분을 예측하고 남은 것을 돌려준다. 지난 표본만 쓴다."""
    x = x / x.std()
    ref = ref / np.sqrt((ref ** 2).mean())
    n, k = ref.shape
    pad = np.vstack([np.zeros((taps - 1, k)), ref])
    w, e = np.zeros(taps * k), np.empty(n)
    # 가까운 표본부터 쌓은 참조 벡터
    u_all = np.lib.stride_tricks.sliding_window_view(pad, taps, axis=0).reshape(n, taps * k)
    power = (u_all ** 2).sum(1) + 1e-2 * taps * k
    for i in range(n):
        u = u_all[i]
        e[i] = x[i] - w @ u
        w += mu * e[i] / power[i] * u
    return e


def peak(p):
    return BPM[p.argmax(1)]


def track(p, b, bpm=BPM, eps=.01):
    """앞의 창만 보는 동적 계획법. 한 창에서 심박이 d bpm 바뀌면 점수를 d/b 깎는다."""
    e = np.log(norm(p) + eps)
    # 거리에 비례하는 벌점은 양쪽으로 한 번씩 훑으면 되고, 훑기는 누적 최댓값으로 쓸 수 있다
    r = bpm / b
    s, out = e[0].copy(), np.empty(len(p), int)
    out[0] = s.argmax()
    for t in range(1, len(p)):
        left = np.maximum.accumulate(s + r) - r
        right = np.maximum.accumulate((s - r)[::-1])[::-1] + r
        s = e[t] + np.maximum(left, right)
        s -= s.max()
        out[t] = s.argmax()
    return bpm[out]


def nearest(x, m):
    """후보 박자(m의 1/2, 1, 2배 가운데 40-200bpm) 중 가장 가까운 것까지의 거리."""
    c = np.multiply.outer(np.asarray(m, float), MULT)
    c = np.where((c >= 40 - 1e-6) & (c <= 200 + 1e-6), c, np.inf)
    return np.abs(np.asarray(x)[..., None] - c).min(-1)


def eligible(rms, share, rms_min=RMS_MIN):
    return (rms >= rms_min) & (share >= SHARE_MIN)


def overlap(ref, m, far=FAR):
    """정답이 후보 박자와 가까워 착각인지 가릴 수 없는 창."""
    return nearest(ref, m) <= far


def dragged(est, ref, m, near=NEAR, far=FAR):
    return (nearest(est, m) <= near) & (np.abs(est - ref) > far)


def majority(activity, n):
    """창마다 가장 긴 활동(4Hz 표시)."""
    w = windows(activity, 4, n)
    return np.array([np.bincount(r, minlength=9).argmax() for r in w])


def prepare(d):
    """한 사람의 신호를 창별 스펙트럼으로 바꾼다."""
    n = min(len(d['label']), (len(d['bvp']) // FS - WIN) // HOP + 1, (len(d['acc']) // FS_ACC - WIN) // HOP + 1, (len(d['activity']) // 4 - WIN) // HOP + 1)
    b, a = bandpass(d['bvp'].astype(float), FS), bandpass(d['acc'].astype(float), FS_ACC)
    aw = windows(a, FS_ACC, n)
    pa = spectrum(aw, FS_ACC).sum(2)
    m, rms, share = movement(aw, pa)
    return dict(n=n, bvp=b, acc=a, pp=spectrum(windows(b, FS, n), FS), pa=pa, m=m, rms=rms, share=share, act=majority(d['activity'], n), ref=d['label'][:n])


def acc64(a, n):
    return resample_poly(a, 2, 1, axis=0)[:n]
