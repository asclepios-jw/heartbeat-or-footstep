import sys
from pathlib import Path
import numpy as np, pytest
torch = pytest.importorskip('torch'); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import importlib.util
spec = importlib.util.spec_from_file_location('hrnn', Path(__file__).resolve().parent.parent / 'src/nn.py'); N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)
from test_hr import synth


def test_never_sees_the_future():
    i = N.stack_index(20); assert i.shape == (20, N.T) and (i.max(1) == np.arange(20)).all() and (i[:, -1] == np.arange(20)).all() and i[0].tolist() == [0] * N.T
    x = torch.randn(30, 7, len(N.BPM)); g = torch.from_numpy(N.stack_index(30)); m = N.Net().eval(); a = N.predict(m, x, g, torch.arange(30)); y = x.clone(); y[20:] = 5; b = N.predict(m, y, g, torch.arange(30))
    assert torch.equal(a[:20], b[:20]) and a.shape == (30, len(N.BPM)) and sum(p.numel() for p in m.parameters()) < 1e5


def test_inputs_put_harmonics_at_the_same_place():
    x = synth(80, 110, 0); v = N.inputs(x)[5]; at = lambda c, b: v[c, np.abs(N.BPM - b).argmin()]
    assert at(3, 110) > .95 and at(4, 55) > .9 and at(0, 80) > .9 and v.shape == (7, len(N.BPM)) and np.isfinite(v).all()


def test_target_centres_on_truth():
    t = N.target(np.array([60., 150.])); assert np.allclose(t.sum(1), 1) and np.abs(N.BPM[t.argmax(1)] - [60, 150]).max() < 1
