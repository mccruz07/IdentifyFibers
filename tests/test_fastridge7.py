"""Exactness of cache-aware 2D ridge filtering on fields and masked crops."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.special import ndtri

from identifyfibers_engine import FiberSettings
from identifyfibers_engine import directional as ridge


@pytest.mark.parametrize("shape", [(1, 2048), (63, 512), (47, 121)])
def test_line_filters_keep_edge_and_derivative_bits(shape):
    rng = np.random.default_rng(88)
    source = rng.standard_normal(shape).astype(np.float32)
    source[0, -1] = -11
    source[-1, 0] = 17
    before = source.tobytes()
    for data in [source, source[:, ::-1], source > 0]:
        expected = ndi.uniform_filter(data, 9, output=np.float64, mode="constant")
        actual = ridge._box_sum(ridge._line_input(data), 9)
        assert actual.tobytes() == (expected * 81).tobytes()
    mask = source > 0
    assert ridge._line_filter(ndi.maximum_filter, mask, 9).tobytes() == (
        ndi.maximum_filter(mask, 9).tobytes())
    smooth = ndi.gaussian_filter(source, 1.2, mode="constant")
    c = ndi.correlate1d(smooth, [1., -2., 1.], axis=1, mode="constant")
    c -= ndi.correlate1d(smooth, [1., -2., 1.], axis=0, mode="constant")
    s = ndi.correlate1d(smooth, [-.5, 0., .5], axis=0, mode="constant")
    s = 2 * ndi.correlate1d(s, [-.5, 0., .5], axis=1, mode="constant")
    actual_c, actual_s = ridge._axis(source, 1.2)
    assert actual_c.tobytes() == c.tobytes()
    assert actual_s.tobytes() == s.tobytes()
    assert source.tobytes() == before


@pytest.mark.parametrize("masked", [False, True])
@pytest.mark.parametrize("polarity", ["dark", "bright"])
def test_contrast_support_matches_unpadded_reference(masked, polarity):
    cfg = FiberSettings(min_width=1, max_width=6, num_scales=3,
                        polarity=polarity, threshold_method="directional hysteresis")
    image = np.random.default_rng(9).normal(0, .01, (79, 256))
    image[8:71, 56:59] += 1.
    if polarity == "dark":
        image *= -1
    roi = np.ones(image.shape, bool)
    if masked:
        roi[30:37, 40:87] = False
        image[~roi] = np.nan
    before = image.tobytes()
    a = np.where(roi, image, 0.)
    a[roi] -= a[roi].min()
    if polarity == "dark":
        a *= -1
    expected = np.zeros_like(roi)

    def sums(data, width):
        return ndi.uniform_filter(data, width, output=np.float64,
                                  mode="constant") * width**2

    sides = (3, 5, 7)
    factor = np.sqrt(2 * np.log(roi.sum() * len(sides))) / ndtri(.75)
    for side in sides:
        inside = np.rint(sums(roi, side))
        surround = np.rint(sums(roi, 3 * side)) - inside
        valid = roi & (surround > 0)
        inner = sums(a, side)[valid]
        outer = sums(a, 3 * side)[valid] - inner
        n, m = inside[valid], surround[valid]
        delta = (inner / n - outer / m) / np.sqrt(1 / n + 1 / m)
        middle = np.median(delta)
        mad = np.median(np.abs(delta - middle))
        assert mad > 0
        expected[valid] |= delta > middle + factor * mad
    actual = ridge._contrast_seeds(image, roi, roi, cfg)
    assert expected.any()
    assert actual.tobytes() == expected.tobytes()
    assert image.tobytes() == before
