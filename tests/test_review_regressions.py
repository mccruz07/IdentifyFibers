"""Inputs that expose measurement and detection errors on the plugin route."""
import numpy as np
import pytest

from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.fft_orientation import fft_orientation


def extract(image, **kwargs):
    return analyze_fibers(image, settings=FiberSettings(tracing_method="fire2d"), **kwargs)


def test_sparse_bright_fiber_survives_normalization():
    image = np.zeros((192, 192), dtype=float)
    image[95:98, 80:112] = 1
    result = extract(image)
    assert len(result.fibers) == 1
    assert result.fibers[0].centerline_length >= 25


@pytest.mark.parametrize("external", [False, True])
def test_area_filter_retains_a_thin_diagonal_and_rejects_a_speck(external):
    from identifyfibers_engine.core import _segment
    mask = np.zeros((64, 64), dtype=bool)
    i = np.arange(10, 46)
    mask[i, i] = True
    mask[5, 50] = True
    settings = FiberSettings(tracing_method="fire2d", minimum_area=10, closing_radius=0)
    if external:
        result = analyze_fibers(mask.astype(float), segmentation_mask=mask, settings=settings)
        actual = result.label_image > 0
        assert len(result.fibers) == 1
    else:
        actual = _segment(mask.astype(float), np.ones_like(mask), settings)
    assert actual[i, i].all()
    assert not actual[5, 50]


def test_width_of_clipped_band_is_consistent_with_explicitly_padded_field():
    mask = np.zeros((35, 75), dtype=bool)
    mask[:6, 8:67] = True
    settings = FiberSettings(tracing_method="fire2d", closing_radius=0)
    result = analyze_fibers(mask.astype(float), segmentation_mask=mask, settings=settings)
    padded = np.pad(mask, 1)
    reference = analyze_fibers(padded.astype(float), segmentation_mask=padded, settings=settings)
    assert len(result.fibers) == len(reference.fibers) == 1
    assert result.fibers[0].width_maximum == reference.fibers[0].width_maximum
    assert result.fibers[0].width_mean == pytest.approx(reference.fibers[0].width_mean)


def test_fft_distribution_is_invariant_to_signal_units():
    y, x = np.indices((64, 64))
    image = np.cos(2 * np.pi * (x - y) / 12)
    expected = fft_orientation(image, return_distribution=True)
    actual = fft_orientation(image * 1e-14, return_distribution=True)
    assert np.allclose(actual[:2], expected[:2])
    assert np.allclose(actual[2][1], expected[2][1])


@pytest.mark.parametrize("operation", [extract, fft_orientation])
def test_rejects_an_roi_mask_with_only_one_row(operation):
    image = np.ones((32, 32))
    with pytest.raises(ValueError, match="mask"):
        operation(image, mask=np.ones((1, 32), dtype=bool))
