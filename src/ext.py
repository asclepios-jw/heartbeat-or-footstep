"""PhysioNet 'Wrist PPG During Exercise'를 읽어 hr.prepare가 받는 모양으로 바꾼다."""
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

import hr

DIR = Path(__file__).resolve().parent.parent / 'data' / 'wrist'
FS = 256
KIND = {'walk': '걷기', 'run': '달리기', 'low_resistance_bike': '자전거(약)', 'high_resistance_bike': '자전거(강)'}


def signals(path):
    """WFDB 형식 16. 이름 -> 실제 단위의 값."""
    L = [l for l in Path(f'{path}.hea').read_text().splitlines() if l and l[0] != '#']; _, k, fs, n = L[0].split()[:4]; k, n = int(k), int(n); assert int(fs) == FS
    raw = np.fromfile(f'{path}.dat', '<i2').reshape(n, k); out = {}
    for i, l in enumerate(L[1:]):
        f = l.split(); assert f[1] == '16'; g = f[2]; gain = float(g.split('(')[0]); base = float(g.split('(')[1].split(')')[0]); v = raw[:, i].astype(float); v[raw[:, i] == -32768] = np.nan
        out[f[-1]] = (v - base) / gain
    return out


def beats(data):
    """WFDB 주석 파일에서 박동(갈래 1)의 표본 번호. 첫머리의 시간 단위 글(갈래 22)은 뺀다."""
    w = np.frombuffer(data, '<u2'); t, i, out = 0, 0, []
    while i < len(w):
        a, d = int(w[i]) >> 10, int(w[i]) & 1023; i += 1
        if a == 0 and d == 0: break
        if a == 59: v = (int(w[i]) << 16) + int(w[i + 1]); t += v - (v >> 31 << 32); i += 2  # 먼 거리(부호 있는 32비트)
        elif a == 63: i += (d + 1) // 2                                       # 덧붙인 글
        elif a in (60, 61, 62): pass                                          # 번호, 갈래, 채널
        else:
            t += d
            if a == 1: out.append(t)
    return np.array(out)


def truth(r, n):
    """창 안에서 끝나는 R-R 간격의 순간 심박 평균(bpm). r은 초."""
    d = np.diff(r); k = d >= .3; t, h = r[1:][k], 60 / d[k]
    a, b = np.searchsorted(t, np.arange(n) * hr.HOP), np.searchsorted(t, np.arange(n) * hr.HOP + hr.WIN)
    return np.array([h[i:j].mean() if j > i else np.nan for i, j in zip(a, b)])


def fill(x):
    """빠진 표본을 앞뒤 값으로 곧게 잇는다."""
    k = np.isnan(x); x = x.copy(); x[k] = np.interp(np.flatnonzero(k), np.flatnonzero(~k), x[~k]); return x


def load(name):
    s = signals(DIR / name); acc = np.stack([s[f'wrist_wide_range_accelerometer_{a}'] for a in 'xyz'], 1) / 9.81; bvp = s['wrist_ppg']; r = beats((DIR / f'{name}.atr').read_bytes()) / FS
    clock = s['sample_times_for_all_signals_apart_from_ecg']; n = len(bvp); info = dict(sec=n / FS, clock_sec=float(np.sum(np.where(np.abs(g := (np.diff(clock[~np.isnan(clock)]) + 30) % 60 - 30) < 5, g, 0))), nan=int(np.isnan(bvp).sum() + np.isnan(acc).sum()), beats=len(r))
    b64, a32 = resample_poly(fill(bvp), 1, 4), resample_poly(np.stack([fill(a) for a in acc.T], 1), 1, 8, axis=0); m = (int(n / FS) - hr.WIN) // hr.HOP + 1
    return dict(bvp=b64, acc=a32, activity=np.zeros(m * 8 + 32, int), label=truth(r, m)), info
