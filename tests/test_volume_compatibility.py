"""Contracts shared by CellProfiler's scikit-image and newer releases."""
import numpy as np
import pytest

from identifyfibers_engine import volume, volume_trace


@pytest.mark.parametrize("dtype, foreground", [(bool, True), (np.uint8, 255), (np.float32, .5)])
@pytest.mark.parametrize("depth", [1, 9])
def test_lee_returns_boolean_centerline_on_strided_crops(dtype, foreground, depth):
    # Single-plane crops occur inside real Z-stacks. Lee and planar thinning
    # differ at their endpoints, so exercise the entire centerline.
    mask = np.zeros((depth, 9, 25), dtype=dtype)
    mask[max(0, depth//2 - 1):depth//2 + 2, 3:6, 5:20] = foreground
    mask = mask[:, ::-1, :]
    mask.flags.writeable = False
    expected = np.zeros_like(mask, dtype=bool)
    segment = slice(5, 20) if depth == 1 else slice(6, 19)
    expected[depth//2, 4, segment] = True
    actual = volume_trace._skeletonize_volume(mask)
    assert actual.dtype == bool
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("empty", [True, False])
def test_external_mask_uses_no_full_size_float_response(monkeypatch, empty):
    image = np.arange(9 * 13 * 25, dtype=np.float32).reshape(9, 13, 25)
    foreground = np.zeros(image.shape, dtype=bool)
    if not empty:
        foreground[3:6, 5:8, 5:20] = True
    zeros = np.zeros

    def checked_zeros(shape, dtype=float, *args, **kwargs):
        if np.array_equal(shape, image.shape) and np.dtype(dtype).kind == "f":
            pytest.fail("Unexpected full-volume floating-point allocation")
        return zeros(shape, dtype, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("Sato is not part of external binary segmentation")

    monkeypatch.setattr(volume, "tubeness", forbidden)
    monkeypatch.setattr(volume.np, "zeros", checked_zeros)
    result = volume.analyze_volume(image, (.6, .25, .25),
                                   volume.Settings3D(min_length=0), binary=foreground)
    assert result.enhanced is None
    np.testing.assert_array_equal(result.labels > 0, foreground)
    if empty:
        assert not result.centers.any() and not result.fibers
    else:
        fiber, = result.fibers
        assert fiber["IntensityIntegrated"] == image[foreground].sum(dtype=float)
        assert fiber["PathLength_um"] == 12 * .25
        assert result.centers.sum() == 13
