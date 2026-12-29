"""Numerical controls for cache-local filters and exact-zero Hessian compaction."""
import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume, volume_geometry


def _same_float32(got, expected):
    assert got.dtype == expected.dtype == np.float32
    np.testing.assert_array_equal(got.view(np.uint32), expected.view(np.uint32))


@pytest.mark.parametrize("mode", ["constant", "reflect"])
@pytest.mark.parametrize("sigma", [
    (0., 0., 0.), (1e-15, 0., .75), (2., 0., 0.),
    (1.5, 4., .1), (0., 1., 3.), (.25, 2.25, 2.75),
])
def test_cache_strips_preserve_full_gaussian_lines(monkeypatch, mode, sigma):
    # Exercise strip seams, reversed views and the in-place pooled support pass.
    monkeypatch.setattr(volume_geometry, "_STRIP_SAMPLES", 331)
    rng = np.random.default_rng(846)
    for shape in ((7, 25, 13), (1, 33, 29), (40, 1, 18)):
        a = rng.normal(size=shape).astype(np.float32)[::-1, :, ::-1]
        original = a.copy()
        ref = ndi.gaussian_filter(original, sigma, mode=mode)
        got = volume_geometry.gaussian_volume(a, sigma, mode)
        _same_float32(got, ref)
        _same_float32(a, original)
        assert not np.shares_memory(got, a)
        volume_geometry.gaussian_volume(a, sigma, mode, output=a)
        _same_float32(a, ref)


@pytest.mark.parametrize("size", [(1, 1, 1), (3, 5, 5), (9, 7, 11), (29, 65, 3)])
def test_box_envelopes_at_masked_faces(size):
    rng = np.random.default_rng(99)
    values = rng.normal(size=(7, 15, 19)).astype(np.float32)[:, ::-1]
    for valid in (values > .75, np.ones_like(values, bool), np.zeros_like(values, bool)):
        for upper, method, fill in ((True, ndi.maximum_filter, -np.inf),
                                    (False, ndi.minimum_filter, np.inf)):
            ref = method(np.where(valid, values, fill), size=size, mode="reflect")
            _same_float32(volume._box_envelope(values, valid, size, upper), ref)


def test_sparse_hessian_compaction_preserves_exact_subnormal_responses():
    # Compare a strided destination containing a previous scale to a
    # direct full-matrix calculation, including pixels next to zero samples.
    rng = np.random.default_rng(42)
    a = np.zeros((8, 30, 41), np.float32)
    a[1:7, 5:20, 7:27] = rng.random((6, 15, 20))
    a[:, -2:, -3:] = rng.random((8, 2, 3)) * 1e-20
    valid = rng.random(a.shape) > .1
    dest = np.zeros(a.shape + (2,), np.float32)[..., 1]
    dest[::2] = .1
    m = np.empty(a.shape + (3, 3), np.float32)
    for i in range(3):
        m[..., i, i] = ndi.correlate1d(a, [1, -2, 1], i)
        first = ndi.correlate1d(a, [-.5, 0, .5], i)
        for j in range(i):
            m[..., i, j] = m[..., j, i] = ndi.correlate1d(first, [-.5, 0, .5], j)
    e = np.linalg.eigvalsh(m)
    response = np.sqrt(np.maximum(-e[..., 0], 0) * np.maximum(-e[..., 1], 0))
    ref = np.where(valid, np.maximum(dest, response), dest)
    volume._sato_block(a, np.s_[:], 1., np.ones(3), valid, dest)
    _same_float32(dest, ref)
