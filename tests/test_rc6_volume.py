import numpy as np
import pytest
from identifyfibers_engine import volume_geometry as geom, volume_parallel, depth_contact


def test_peak_with_one_neighbor_stays_on_measured_face():
    a = np.zeros((3, 7, 7))
    p = np.array([[1, 0, 2], [1, 6, 0], [0, 2, 6]])
    a[tuple(p.T)] = 1
    np.testing.assert_array_equal(volume_parallel._refine(a, p), p[:, 1:])


def test_spill_ratio_requires_positive_finite_reference():
    primary = np.array([[1, 4, x] for x in range(9)])
    path = np.array([[2, y, 4] for y in range(9)])
    a = np.zeros((4, 9, 9))
    a[tuple(path.T)] = 1
    with np.errstate(all="raise"):
        assert not depth_contact._independent(primary, path, [4], a, 0, np.ones(3), 2, None)


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16])
@pytest.mark.parametrize("kind", [np.float32, np.float64])
def test_assignment_invariant_to_detector_code_representation(dtype, kind):
    rng = np.random.default_rng(8)
    scale = np.iinfo(dtype).max
    image = rng.integers(55, scale-30, size=(3, 13, 26), dtype=dtype)
    mask = image > 60
    decoded = image.astype(kind) / scale
    before = decoded.copy()
    np.testing.assert_array_equal(geom._assignment_signal(decoded, mask),
                                  geom.normalize(image, mask))
    paths = [np.array([[1,y,x] for x in range(2,21)]) for y in (2,10)]
    np.testing.assert_array_equal(geom.assign(mask, paths, decoded, np.ones(3)),
                                  geom.assign(mask, paths, image, np.ones(3)))
    np.testing.assert_array_equal(decoded, before)


def test_analog_signal_keeps_its_precision():
    a = np.array([1., 3., 7., 9.]).reshape(1, 2, 2)/255
    a[0, 0, 1] += 1e-6
    mask = np.ones(a.shape, bool)
    np.testing.assert_array_equal(geom._assignment_signal(a, mask), geom.normalize(a, mask))


@pytest.mark.parametrize("shape", [(1,3,9), (5,31,28), (38,17,19)])
def test_plane_normalization_bit_exact(shape):
    from identifyfibers_engine import volume
    from scipy import ndimage as ndi
    a = np.random.default_rng(19).random(shape).astype(np.float32)
    sigmas = np.array([1.3,3.,1.5])
    old = a / ndi.gaussian_filter(np.ones_like(a), sigmas, mode="constant")
    volume._normalize_faces(a, sigmas)
    np.testing.assert_array_equal(old.view(np.uint32), a.view(np.uint32))
