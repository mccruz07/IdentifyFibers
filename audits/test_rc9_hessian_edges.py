"""Adversarial binary32 rounding and axis order checks for the 3D Hessian."""
from itertools import permutations

import numpy as np
import pytest

from identifyfibers_engine import volume


def _as_bits(values):
    return np.asarray(values).view(np.uint32)


def _permuted(h, order):
    return h[:, order, :][:, :, order]


def _midpoints():
    # Two equal diagonal entries a and an off-diagonal entry b give
    # eigenvalues a - b and a + b. |a ± b| is between 1 and 2, so the
    # rounding step is 2^-23. The extra half-step in b puts both exact
    # eigenvalues on float32 rounding boundaries. Adjacent b values test
    # each side. A small coupling perturbs the tie at *double* precision.
    collection = []
    for a in (-1.5, 1.5):
        for initial in (2.**-24, .125 + 2.**-24, .25 + 2.**-24):
            b0 = np.float32(initial)
            for b in (np.nextafter(b0, np.float32(0)), b0,
                      np.nextafter(b0, np.float32(1))):
                for delta in (0., 2.**-23, 2.**-18):
                    h = np.array([[a, b, delta], [b, a, 0.], [delta, 0., 3.]],
                                 dtype=np.float32)
                    for power in (-125, -60, -1, 0, 1, 60, 120):
                        collection.append(np.ldexp(h, power))
    return np.array(collection)


def test_midpoints_and_near_ties_use_lapack_in_every_axis_order(monkeypatch):
    h = _midpoints()
    h = np.concatenate([_permuted(h, order) for order in permutations(range(3))])
    ref = np.linalg.eigvalsh
    calls = []

    def count(a):
        calls.append(len(a))
        return ref(a)

    assert len(h) > 2048
    monkeypatch.setattr(np.linalg, "eigvalsh", count)
    test = volume._negative_pair(h)
    assert 0 < sum(calls) < len(h)
    # At an exact midpoint a backward stable LAPACK solve can round in
    # different directions after permuting axes. Match its answer for
    # each input in the original order, including the sign of zero.
    np.testing.assert_array_equal(_as_bits(test), _as_bits(ref(h)[:, :2]))


def test_exact_midpoints_never_accepted_by_cubic():
    a = np.float32(-1.5)
    b = np.float32(.125 + 2.**-24)
    h = np.array([[a, b, 0.], [b, a, 0.], [0., 0., 3.]], dtype=np.float32)
    matrices = np.stack([np.ldexp(h, n) for n in range(-125, 124)])
    for order in permutations(range(3)):
        _, safe = volume._rounded_roots(_permuted(matrices, order))
        assert not np.any(safe)


def test_well_separated_hessians_invariant_under_axis_permutations():
    rng = np.random.default_rng(11)
    a = rng.normal(size=(8192, 3, 3))
    h = (a + a.transpose(0, 2, 1)).astype(np.float32)
    h = np.ldexp(h, rng.integers(-100, 100, size=(len(h), 1, 1)))
    # Only compare across permutations on inputs with checked rounding
    # bins. LAPACK fallbacks are separately compared per orientation.
    _, safe = volume._rounded_roots(h)
    baseline = _as_bits(np.linalg.eigvalsh(h)[:, :2])
    assert safe.sum() > 2048
    for order in permutations(range(3)):
        batch = _permuted(h, order)
        got = _as_bits(volume._negative_pair(batch))
        np.testing.assert_array_equal(got, _as_bits(np.linalg.eigvalsh(batch)[:, :2]))
        np.testing.assert_array_equal(got[safe], baseline[safe])


@pytest.mark.parametrize("masked", [False, True])
def test_volume_in_each_axis_order_matches_reference(monkeypatch, masked):
    z, y, x = np.indices((13, 31, 43))
    image = np.exp(-((z - 7.)**2 / 2 + (y - 12. - x / 4)**2 / 10))
    image += np.exp(-((z - 8.)**2 / 3 + (y - 25. + x / 3)**2 / 6))
    image += np.random.default_rng(328).uniform(0., .03, size=image.shape)
    image = image.astype(np.float32)
    valid = ((y > 2) & (x < 41)) if masked else np.ones(image.shape, bool)
    spacing = np.array([.45, .16, .13])
    cfg = volume.Settings3D(width_min=.45, width_max=1.3)
    for order in permutations(range(3)):
        args = (image.transpose(order), valid.transpose(order), spacing[list(order)], cfg)
        test = volume.tubeness(*args)
        with monkeypatch.context() as patch:
            patch.setattr(volume, "_derivative",
                          lambda a, axis, k: volume.ndi.correlate1d(a, k, axis, mode="reflect"))
            patch.setattr(volume, "_negative_pair", lambda h: np.linalg.eigvalsh(h)[:, :2])
            reference = volume.tubeness(*args)
        np.testing.assert_array_equal(_as_bits(test), _as_bits(reference))
