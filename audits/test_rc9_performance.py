"""Bit-level reference checks for the optimized 3D image operations."""
from itertools import product

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume


def _same_float32(actual, expected):
    assert actual.dtype == expected.dtype == np.float32
    np.testing.assert_array_equal(actual.view(np.uint32), expected.view(np.uint32))


@pytest.mark.parametrize("shape", [(1, 1, 1), (1, 12, 8), (3, 7, 15), (13, 43, 27)])
@pytest.mark.parametrize("scales", [
    (.01, .125, .25), (0., 3.5, 1.1), (1.05, 2.876, .375), (1.5, 39., 66.),
])
def test_all_valid_gaussian_normalizer_matches_scipy(shape, scales):
    expected = ndi.gaussian_filter(np.ones(shape, np.float32), scales, mode="constant")
    _same_float32(volume._full_gaussian_weights(shape, scales), expected)


def test_cubic_fast_path_and_fallback_match_lapack(monkeypatch):
    rng = np.random.default_rng(373)
    # Include every combination of eigenvalue signs, zeroes, repeated
    # roots and near ties. The rotated cases are rounded before testing.
    vals = [-2., -1., -1. + 2.**-23, -1.e-13, 0., 1.e-13, 1., 2.]
    diag = np.array(list(product(vals, repeat=3)))[:, :, None] * np.eye(3)
    q, _ = np.linalg.qr(rng.normal(size=diag.shape))
    rotated = q @ diag @ q.transpose(0, 2, 1)
    mats = np.concatenate([diag, rotated])
    powers = [-149, -132, -126, -85, -2, 0, 3, 47, 95, 120]
    mats = np.concatenate([np.ldexp(mats, power) for power in powers]).astype(np.float32)
    assert len(mats) > 2048
    original = np.linalg.eigvalsh
    expected = original(mats)[:, :2]
    fallback = []

    def count(h):
        fallback.append(len(h))
        return original(h)

    monkeypatch.setattr(np.linalg, "eigvalsh", count)
    actual = volume._negative_pair(mats)
    assert 0 < sum(fallback) < len(mats)
    _same_float32(actual, expected)


def test_mixed_sign_and_ill_conditioned_hessians():
    rng = np.random.default_rng(1924)
    a = rng.standard_normal((8192, 3, 3))
    for h in (
        a + a.transpose(0, 2, 1),
        a[:, :, :2] @ a[:, :, :2].transpose(0, 2, 1),
        a[:, :, :1] @ a[:, :, :1].transpose(0, 2, 1),
        a + a.transpose(0, 2, 1) + np.eye(3) * 1.e5,
    ):
        h = h.astype(np.float32)
        _same_float32(volume._negative_pair(h), np.linalg.eigvalsh(h)[:, :2])


@pytest.mark.parametrize("masked", [False, True])
def test_sato_matches_reference_solver_on_tiled_stack(monkeypatch, masked):
    rng = np.random.default_rng(603)
    shape = (14, 63, 61)
    image = rng.uniform(size=shape).astype(np.float32)
    image[:, 32:34, 29:31] += 2.
    valid = image > .05 if masked else np.ones_like(image, bool)
    sp = np.array([.6, .17, .25])
    cfg = volume.Settings3D(width_min=.5, width_max=1.5)
    monkeypatch.setattr(volume, "_HESSIAN_VOXELS", 6 * shape[1] * shape[2])
    actual = volume.tubeness(image, valid, sp, cfg)
    monkeypatch.setattr(volume, "_negative_pair", lambda h: np.linalg.eigvalsh(h)[:, :2])
    monkeypatch.setattr(volume, "_derivative",
                        lambda a, axis, k: ndi.correlate1d(a, k, axis, mode="reflect"))
    _same_float32(actual, volume.tubeness(image, valid, sp, cfg))


@pytest.mark.parametrize("shape", [(1, 2, 7), (11, 45, 61)])
def test_reflect_derivative_matches_scipy_on_noncontiguous_data(shape):
    rng = np.random.default_rng(297)
    values = rng.normal(size=shape) * np.exp2(rng.uniform(-149, 100, size=shape))
    values = values.astype(np.float32)[:, ::-1]
    for k in ([1, -2, 1], [-.5, 0, .5]):
        for axis in range(3):
            expected = ndi.correlate1d(values, k, axis, mode="reflect")
            actual = volume._derivative(values, axis, k)
            np.testing.assert_array_equal(actual, expected)
