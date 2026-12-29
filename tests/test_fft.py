import numpy as np
import pytest
from identifyfibers_engine.fft_orientation import fft_orientation, distribution_image, report_image


@pytest.mark.parametrize("degrees", [0, 45, 90, 135])
def test_known_grating_orientation(degrees):
    y, x = np.mgrid[0:256, 0:256]
    theta = np.deg2rad(degrees)
    normal = -np.sin(theta) * x + np.cos(theta) * y
    image = np.cos(2 * np.pi * normal / 16)
    angle, alignment = fft_orientation(image)
    assert abs((angle - degrees + 90) % 180 - 90) < 2
    assert alignment > 0.9


def test_empty_constant_and_invalid_band():
    image = np.ones((64, 64))
    assert np.isnan(fft_orientation(image)[0])
    assert np.isnan(fft_orientation(image, np.zeros_like(image, bool))[1])
    with pytest.raises(ValueError):
        fft_orientation(image, low_frequency=0.4, high_frequency=0.2)


def test_distribution_is_normalized_and_renderable():
    y, x = np.mgrid[0:128, 0:128]
    angle, alignment, distribution = fft_orientation(np.cos(2 * np.pi * y / 16), return_distribution=True)
    assert np.isclose(distribution[1].sum(), 1)
    rendered = distribution_image(distribution, angle, alignment)
    assert rendered.ndim == 3 and rendered.shape[2] == 3
    assert np.issubdtype(rendered.dtype, np.floating)
    assert 0 <= rendered.min() < rendered.max() <= 1
    assert np.count_nonzero((rendered[..., 2] > rendered[..., 0] + 0.1)) > 100


def test_empty_distribution_is_renderable():
    angle, alignment, distribution = fft_orientation(np.ones((64, 64)), return_distribution=True)
    assert distribution is None
    assert distribution_image(distribution, angle, alignment).shape[2] == 3


def test_report_is_renderable_for_signal_and_empty_region():
    y, x = np.mgrid[0:128, 0:128]
    image = np.cos(2 * np.pi * y / 16)
    mask = np.ones_like(image, dtype=bool)
    angle, alignment, distribution = fft_orientation(image, mask, return_distribution=True)
    for selected in (mask, np.zeros_like(mask)):
        result = report_image(image, selected, distribution if selected.any() else None,
                              angle, alignment, .02, .45)
        assert result.ndim == 3 and result.shape[2] == 3
        assert 0 <= result.min() < result.max() <= 1

