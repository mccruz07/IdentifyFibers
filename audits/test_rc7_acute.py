"""Isolated acute crossings and conservative vetoes for parallel tracks."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine.acute import _cross
from identifyfibers_engine.core import FiberSettings, analyze_fibers

CFG = FiberSettings(tracing_method="fire2d", closing_radius=0)


def phantom(angle=0):
    y, x = np.indices((111, 111)) - 55
    r = np.deg2rad(angle)
    u = x * np.cos(r) + y * np.sin(r)
    v = y * np.cos(r) - x * np.sin(r)
    mask = (np.abs(np.abs(v) - np.abs(u * .12)) <= 2) & (abs(u) <= 42)
    box = ndi.find_objects(mask.astype(int))[0]
    return mask[box], v[box]


@pytest.mark.parametrize("angle", [0, 5, 15, 22, 75, 90])
def test_acute_endpoints(angle):
    mask, normal = phantom(angle)
    paths = _cross(mask, None, CFG)
    assert len(paths) == 2
    for path in paths:
        assert mask[tuple(path.T)].all()
        assert np.max(np.abs(np.diff(path, axis=0))) == 1
        a, b = normal[tuple(path[[0, -1]].T)]
        assert a * b < 0
    first, second = [set(map(tuple, p)) for p in paths]
    assert len(first & second) <= 1


def test_acute_integration():
    mask, _ = phantom()
    result = analyze_fibers(mask.astype(float), settings=CFG, segmentation_mask=mask)
    assert len(result.fibers) == 2
    assert np.array_equal(result.label_image > 0, mask)


def test_acute_vetoes():
    mask, _ = phantom()
    assert _cross(mask, None, replace(CFG, minimum_length=120)) is None
    assert _cross(mask, None, replace(CFG, crossing_max_angle=5)) is None
    mid = mask.shape[1] // 2
    y_branch = mask.copy()
    y_branch[:, :mid] = mask[:, mid:mid+1]
    assert _cross(y_branch, None, CFG) is None
    pair = np.repeat(mask[:, :1], mask.shape[1], axis=1)
    pair[:, mid] = True
    assert _cross(pair, None, CFG) is None
    mask[:, mid] = False
    assert _cross(mask, None, CFG) is None
