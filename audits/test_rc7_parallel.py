"""Raw ridge support, secondary crest and negative controls."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine.core import FiberSettings, analyze_fibers
from identifyfibers_engine.directional import _weak_neighbors

CFG = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis")


@pytest.mark.parametrize("angle", [0, 17, 33, 45, 63, 90])
@pytest.mark.parametrize("strength", [0., .2, 1.])
def test_unequal_rotated_parallel_ridges_have_two_long_distinct_paths(angle, strength):
    image = np.zeros((119, 128), np.float32)
    image[53:57, 10:116] = 1
    image[61:65, 10:116] = strength
    image = ndi.rotate(ndi.gaussian_filter(image, 1), angle, reshape=False, order=1)
    result = analyze_fibers(image, settings=CFG)
    assert len(result.fibers) == 1 + bool(strength)
    axis = np.radians(angle)
    normal = np.array([np.cos(axis), np.sin(axis)])
    tangent = np.array([-normal[1], normal[0]])
    midpoints = []
    for fiber in result.fibers:
        assert np.ptp(fiber.coordinates @ tangent) >= 106 - 2*CFG.max_width
        midpoints.append(np.mean(fiber.coordinates @ normal))
    if strength:
        assert abs(midpoints[1]-midpoints[0]) > 4
    assert np.isclose(sum(f.intensity_integrated for f in result.fibers),
                      image[result.label_image > 0].sum(dtype=float))


def test_unconnected_neighbor_must_be_locally_and_independently_supported():
    a = np.zeros((40, 80), bool)
    a[12:15, 10:70] = True
    domain = a.copy()
    domain[5:7, 10:70] = True
    domain[19:21, 10:70] = True
    domain[30:32, 10:70] = True
    weak = domain.copy()
    weak[19:21, 32:70] = False
    outcome = _weak_neighbors(a, weak, domain, CFG)
    assert outcome[5:7, 10:70].all()
    assert not outcome[19:21].any()
    assert not outcome[30:32].any()
    assert not outcome[~domain].any()
    assert not _weak_neighbors(np.zeros_like(a), weak, domain, CFG).any()
    assert np.array_equal(_weak_neighbors(a, weak, domain,
                                         replace(CFG, minimum_area=200)), a)
