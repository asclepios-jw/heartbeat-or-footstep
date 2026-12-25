"""받은 압축에서 필요한 신호만 꺼내 data/cache/S*.npz로 둔다: uv run python src/load.py

pickle은 여는 것만으로 코드가 실행될 수 있어, 배열을 되살리는 데 꼭 필요한 이름만 허용한다."""
import io
import pickle
import sys
import zipfile
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parent.parent
CACHE = R / 'data' / 'cache'
SUBJECTS = [f'S{i}' for i in range(1, 16)]


def _latin1(text, encoding='latin1'):
    """파이썬 2 pickle이 바이트를 적는 방식. 문자를 바이트로 바꾸는 일만 하게 막아 둔다."""
    if not isinstance(text, str) or encoding != 'latin1':
        raise pickle.UnpicklingError('허용하지 않은 _codecs.encode 인자')
    return text.encode('latin1')


ALLOWED = {
    ('numpy.core.multiarray', '_reconstruct'): np._core.multiarray._reconstruct,
    ('numpy._core.multiarray', '_reconstruct'): np._core.multiarray._reconstruct,
    ('numpy.core.multiarray', 'scalar'): np._core.multiarray.scalar,
    ('numpy._core.multiarray', 'scalar'): np._core.multiarray.scalar,
    ('numpy', 'ndarray'): np.ndarray,
    ('numpy', 'dtype'): np.dtype,
    ('_codecs', 'encode'): _latin1,
}


class SafeUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        try:
            return ALLOWED[module, name]
        except KeyError:
            raise pickle.UnpicklingError(f'허용하지 않은 형: {module}.{name}') from None

    def persistent_load(self, pid):
        raise pickle.UnpicklingError('외부 참조는 열지 않는다')


def safe_load(f):
    return SafeUnpickler(f, encoding='latin1').load()


def pick(d):
    """쓰는 것만 남긴다. 나이, 성별, 키 같은 설문은 읽지 않고 버린다."""
    w = d['signal']['wrist']
    return dict(bvp=np.asarray(w['BVP'], np.float32).ravel(), acc=np.asarray(w['ACC'], np.float32),
                activity=np.asarray(d['activity']).ravel().astype(np.int8), label=np.asarray(d['label'], np.float64).ravel(),
                rpeaks=np.asarray(d['rpeaks']).ravel().astype(np.int64))


def load(s):
    with np.load(CACHE / f'{s}.npz') as z:
        return {k: z[k] for k in z.files}


def main(path):
    CACHE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        nested = 'data.zip' in z.namelist()  # UCI에서 받은 것은 압축 안에 압축이 들어 있다
        inner = zipfile.ZipFile(z.open('data.zip')) if nested else z
        for s in SUBJECTS:
            with inner.open(f'PPG_FieldStudy/{s}/{s}.pkl') as p:
                x = pick(safe_load(io.BufferedReader(p, 1 << 20)))
            np.savez(CACHE / f'{s}.npz', **x)
            print(s, {k: v.shape for k, v in x.items()}, flush=True)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else R / 'data' / 'PPG_FieldStudy.zip')
