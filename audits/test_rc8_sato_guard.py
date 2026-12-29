"""Exercise all Hessian sign patterns and the alternate strided output path."""
from itertools import product

import numpy as np
import pytest

from identifyfibers_engine import volume


def _feed_hessians(monkeypatch, h, out):
    # One derivative stream for a, b, first(y), d, c, first(x), e and f.
    # The mixed derivatives are supplied directly, bypassing first derivatives.
    calls = iter([h[..., 0, 0], h[..., 1, 1], None, h[..., 1, 0],
                  h[..., 2, 2], None, h[..., 2, 0], h[..., 2, 1]])
    monkeypatch.setattr(volume, "_derivative", lambda *args: next(calls))
    volume._sato_block(np.ones_like(out), np.s_[:], 1., np.ones(3),
                       np.ones(out.shape, bool), out)


def _reference(h):
    ev = np.linalg.eigvalsh(h)
    return np.sqrt(np.maximum(-ev[..., 0], 0) * np.maximum(-ev[..., 1], 0))


@pytest.mark.parametrize("strided", [False, True])
def test_guard_preserves_unpruned_result(monkeypatch, strided):
    rng = np.random.default_rng(612)
    q = np.linalg.qr(rng.normal(size=(216, 3, 3)))[0]
    eigen = np.asarray(list(product([-2., -1., -1e-15, 0., 1e-15, 1.], repeat=3)))
    diag = np.eye(3) * eigen[..., None]
    rotated = q @ diag @ q.transpose(0, 2, 1)
    h = np.stack([diag, rotated])
    h = np.asarray(h[None] * np.array([1., 1e-21, 1e15])[:, None, None, None, None],
                   dtype=np.float32)
    expected = _reference(h)
    if strided:
        out = np.zeros((*expected.shape, 2), dtype=np.float32)[..., 1]
    else:
        out = np.zeros_like(expected)
    _feed_hessians(monkeypatch, h, out)
    np.testing.assert_array_equal(out, expected)
    out[:] = np.nextafter(expected, np.float32(0.))
    _feed_hessians(monkeypatch, h, out)
    np.testing.assert_array_equal(out, expected)


def test_one_negative_is_filtered_but_three_survive(monkeypatch):
    # Both determinants are negative. Only the first has an indefinite
    # leading minor. The last is singular and must go to the reference solver.
    h = np.asarray([np.diag(x) for x in ((-3, 2, 1), (-3, -2, -1), (-3, 2, 0))],
                   np.float32)
    expected = _reference(h)
    original = np.linalg.eigvalsh
    visited = []
    def record(a):
        visited.extend(a)
        return original(a)
    monkeypatch.setattr(np.linalg, "eigvalsh", record)
    out = np.zeros_like(expected)
    _feed_hessians(monkeypatch, h, out)
    np.testing.assert_array_equal(out, expected)
    np.testing.assert_array_equal(np.asarray(visited), h[1:])
