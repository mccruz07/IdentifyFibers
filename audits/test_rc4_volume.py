"""Reference checks for the bounded Hessian and geodesic optimizations."""
import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume


def test_tiled_hessian_matches_full_volume_at_internal_and_outer_faces(monkeypatch):
    rng = np.random.default_rng(67)
    image = rng.random((15, 20, 19)).astype(np.float32)
    valid = image > 0.05
    image[:, 6:8, 8:11] += 3
    sp = np.array([0.75, 0.25, 0.3])
    cfg = volume.Settings3D(width_min=0.5, width_max=1.5)
    # Force seams across the bright tube on both the Z and Y axes.
    monkeypatch.setattr(volume, "_SMOOTH_VOXELS", 3 * 20 * 19)
    monkeypatch.setattr(volume, "_HESSIAN_VOXELS", 7 * 19)
    got = volume.tubeness(image, valid, sp, cfg)
    signal = volume.normalize(image, valid)
    reference = np.zeros_like(signal)
    for sigma in np.geomspace(0.25, 0.75, 3):
        smooth = ndi.gaussian_filter(signal, sigma / sp, mode="reflect")
        # RC5 uses normalized convolution within masks. Evaluate over the
        # whole array independently of the production block and halo logic.
        weights = ndi.gaussian_filter(valid.astype(np.float32), sigma / sp, mode="reflect")
        np.divide(smooth, weights, out=smooth, where=weights > 0)
        h = np.empty(image.shape + (3, 3), np.float32)
        for i in range(3):
            second = ndi.correlate1d(smooth, [1, -2, 1], i, mode="reflect")
            h[..., i, i] = second * (sigma / sp[i]) ** 2
            first = ndi.correlate1d(smooth, [-0.5, 0, 0.5], i, mode="reflect")
            for j in range(i):
                mixed = ndi.correlate1d(first, [-0.5, 0, 0.5], j, mode="reflect")
                h[..., i, j] = h[..., j, i] = mixed * sigma**2 / (sp[i] * sp[j])
        e = np.linalg.eigvalsh(h)
        value = np.sqrt(np.maximum(-e[..., 0], 0) * np.maximum(-e[..., 1], 0))
        reference = np.maximum(reference, value)
    np.testing.assert_array_equal(got, volume.normalize(reference, valid))


@pytest.mark.parametrize("flat", [False, True])
def test_geodesic_matches_scalar_heap_with_ties_holes_and_shared_seeds(monkeypatch, flat):
    rng = np.random.default_rng(813)
    # Trigger both sparse and dense representations of the wave.
    shape = (5, 31 if flat else 13, 75)
    signal = np.ones(shape) if flat else rng.random(shape)
    mask = np.ones(shape, bool)
    mask[:, 6, 40:54] = False
    paths = [np.array([(2, y, x) for x in range(75)]) for y in (3, 9)]
    paths.append(np.array([(2, y, 37) for y in range(13)]))
    sp = np.array([0.8, 0.25, 0.25])
    batched = volume._assign(mask, paths, signal, sp)
    monkeypatch.setattr(volume, "_MIN_WAVE", mask.size + 1)
    heap = volume._assign(mask, paths, signal, sp)
    np.testing.assert_array_equal(batched, heap)
    np.testing.assert_array_equal(batched > 0, mask)
    if flat:
        assert batched[2, 6, 8] == 1
