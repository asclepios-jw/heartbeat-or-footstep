import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import ext


def test_annotation_reader():
    word = lambda a, d: np.array([a << 10 | d], '<u2').tobytes()
    head = word(22, 0) + word(63, 3) + b'abc\0' + word(59, 0) + np.array([0xffff, 0xffff], '<u2').tobytes() + word(1, 1)  # 글, -1만큼 되돌리기, 0번 표본의 박동
    assert ext.beats(head + word(1, 200) + word(0, 0)).tolist() == [0, 200]
    data = word(1, 100) + word(59, 0) + np.array([1, 70000 - 65536], '<u2').tobytes() + word(1, 5) + word(63, 3) + b'abc\0' + word(1, 200) + word(0, 0)
    assert ext.beats(data).tolist() == [100, 70105, 70305]


def test_truth_is_mean_rate():
    r = np.arange(0, 60, .5); v = ext.truth(np.sort(np.r_[r, 20.001]), 27); assert np.allclose(np.delete(v, range(6, 11)), 120) and np.nanmax(np.abs(v - 120)) < 1


def test_signal_scale(tmp_path):
    (tmp_path / 'q.hea').write_text('q 2 256 3\nq.dat 16 10.0(5)/mV 0 0 0 0 0 a\nq.dat 16 2.0(-4)/g 0 0 0 0 0 b\n#x\n'); np.array([[15, 0], [25, -4], [-32768, 6]], '<i2').tofile(tmp_path / 'q.dat')
    s = ext.signals(tmp_path / 'q'); assert s['a'][:2].tolist() == [1, 2] and np.isnan(s['a'][2]) and s['b'].tolist() == [2, 0, 5]
