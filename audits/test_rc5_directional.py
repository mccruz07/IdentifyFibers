"""Mechanistic controls. Inputs are generated without using reference labels."""
from dataclasses import replace
import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine.core import FiberSettings, analyze_fibers, _enhance, _segment
from identifyfibers_engine.directional import _connected

CFG = FiberSettings(tracing_method="fire2d", threshold_method="directional hysteresis")


def interrupted():
    a = np.zeros((128, 128), np.float32)
    a[42:45, 10:120] = 1
    a[42:45, 45:85] = .3
    a[90:93, 45:85] = .3
    return a


@pytest.mark.parametrize("rotation", range(4))
def test_bright_seeds_reach_aligned_dim_span_without_recruiting_isolated_line(rotation):
    a = np.rot90(interrupted(), rotation).copy()
    ordinary = analyze_fibers(a, settings=replace(CFG, threshold_method="otsu"))
    guided = analyze_fibers(a, settings=CFG)
    assert len(ordinary.fibers) == 2 and len(guided.fibers) == 1
    assert np.rot90(guided.binary_mask, -rotation)[43, 60]
    assert not np.rot90(guided.binary_mask, -rotation)[91, 60]
    np.testing.assert_array_equal(guided.enhanced, ordinary.enhanced)


def test_tangent_disallows_perpendicular_growth_and_jump_across_zero():
    valid = np.zeros((21, 43), bool)
    valid[10, :] = valid[:, 5] = True
    valid[10, 26] = False
    seed = np.zeros_like(valid)
    seed[10, 0] = True
    result = _connected(valid, seed, np.ones(valid.shape), np.zeros(valid.shape), 0.)
    assert result[10, :26].all() and result.sum() == 26


@pytest.mark.parametrize("angle", range(0, 180, 15))
def test_reflection_and_transposition_of_ridge(angle):
    a = ndi.rotate(interrupted(), angle, reshape=False, order=1)
    def binary(image):
        region = np.ones_like(image, bool)
        return _segment(_enhance(image, region, CFG), region, CFG, image)
    b = binary(a)
    assert b.any()
    np.testing.assert_array_equal(b, binary(a.T).T)
    np.testing.assert_array_equal(b, binary(a[::-1])[::-1])


def test_gain_and_zero_offset_do_not_change_masks_and_excluded_data_are_ignored():
    a = interrupted()
    mask = np.ones_like(a, bool)
    mask[:, 58:70] = False
    b = a * 2 + 1
    b[~mask] = np.nan
    x = analyze_fibers(a, settings=CFG, mask=mask)
    y = analyze_fibers(b, settings=CFG, mask=mask)
    assert not x.label_image[~mask].any() and len(x.fibers) == 2
    np.testing.assert_array_equal(x.binary_mask, y.binary_mask)


def test_external_binary_is_authoritative_and_parents_clip_at_boundary():
    a = interrupted()
    external = np.zeros_like(a, bool)
    external[10:12, 6:120] = True
    parents = np.ones_like(a, int)
    parents[:, 64:] = 2
    result = analyze_fibers(a, labels=parents, settings=CFG, segmentation_mask=external)
    np.testing.assert_array_equal(result.binary_mask, external)
    assert {f.parent_object for f in result.fibers} == {1, 2}
    assert len(result.fibers) == 2


def test_stationary_background_and_nonfinite_field():
    for a in (np.zeros((84, 91)), np.full((84, 91), np.nan),
              np.random.default_rng(31).poisson(.1, (84, 91))):
        assert not analyze_fibers(a, settings=CFG).fibers
