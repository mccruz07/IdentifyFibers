"""Regression for the duplicated broad fiber highlighted in the user's image.

This checks one visibly continuous structure, not ground truth for all fibers.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from identifyfibers_engine.core import FiberSettings, analyze_fibers


def test_supplied_image_broad_left_fiber_is_one_continuous_path():
    image = np.asarray(Image.open(Path(__file__).parent / 'fixtures' / '2B_D9_ROI2.tif'), dtype=float) / 255
    result = analyze_fibers(image, settings=FiberSettings(
        tracing_method='fire2d', min_width=1, max_width=8, num_scales=4,
        threshold_method='otsu', threshold_correction=1, minimum_length=8,
        minimum_area=10, closing_radius=1, crossing_max_angle=35, tangent_points=5))
    long_left = []
    for fiber in result.fibers:
        p = fiber.coordinates
        in_strip = (p[:, 0] >= 85) & (p[:, 0] <= 180) & (p[:, 1] >= 33) & (p[:, 1] <= 54)
        if in_strip.sum() >= 60:
            long_left.append(p[in_strip])
        assert result.binary_mask[p[:, 0], p[:, 1]].all()
        assert np.max(np.abs(np.diff(p, axis=0))) <= 1
    assert len(long_left) == 1
    assert np.ptp(long_left[0][:, 0]) >= 90
    # Measurement/label consistency, including paths that cross each other.
    assert set(np.unique(result.label_image)) == set(range(len(result.fibers) + 1))
