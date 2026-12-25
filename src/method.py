"""대표 방법. 매개변수는 results/vN/summary.json의 picked에 있다."""
import numpy as np
from scipy.ndimage import maximum_filter1d

import hr
import lab

FB = hr.F[hr.BAND]


def tilt(pp, k):
    """맥파 전력에 f^k를 곱해 낮은 주파수의 잡음을 고른다. 찾는 범위만, 최댓값 1로 돌려준다."""
    return hr.norm(pp[:, hr.BAND] * FB ** k)


def mask(pa, h=1., d=0., w=0.):
    """빼는 모양: 가속도 스펙트럼과 그 절반 박자. 절반 자리는 둘레 w bpm의 최댓값으로 넓힌다."""
    if w and h:
        half = lab.extend(pa, 1, 0, only_half=True); n = 2 * int(round(w / (hr.DF * 60))) + 1
        m = np.maximum(lab.extend(pa, 0, d), h * maximum_filter1d(half, n, axis=-1, mode='nearest'))
    else:
        m = lab.extend(pa, h, d)
    return hr.norm(m)


def clean(pp, pa, moving, a, h=1., d=0., k=0., w=0.):
    """맥파 스펙트럼에서 가속도 스펙트럼과 그 절반 박자를 뺀 것. pp, pa는 0-4Hz 전체, 돌려주는 것은 찾는 범위."""
    q = tilt(pp, k)
    return np.where(moving[:, None], np.maximum(q - a * mask(pa, h, d, w), 0), q)
