"""Tests of optional axial compensation and its separation from photometry."""
from dataclasses import replace

import numpy as np
import pytest

from identifyfibers_engine import depth10
from identifyfibers_engine.volume import Settings3D, analyze_volume

PITCH = np.array([.75, .25, .25])
CFG = Settings3D(ridge_hysteresis=True, continuity=True, depth_correction=True)


def tube(n=33, slope=-.16):
    a = np.zeros((n, 24, 25))
    a[:, 10:14, 10:14] = np.exp(slope * PITCH[0] * np.arange(n))[:, None, None]
    return a


@pytest.mark.parametrize("n", [28, 33, 34])
def test_axial_fit_in_physical_units_and_reverse_order(n):
    image = tube(n)
    valid = np.ones_like(image, bool)
    before = image.copy()
    fit, reverse = {}, {}
    got = depth10.prepare(image, valid, PITCH, CFG, fit)
    flipped = depth10.prepare(image[::-1], valid, PITCH, CFG, reverse)
    assert fit["slope"] == pytest.approx(-.16)
    assert reverse["slope"] == pytest.approx(.16)
    np.testing.assert_allclose(got, flipped[::-1])
    np.testing.assert_array_equal(image, before)
    assert (got <= image).all() and (got >= 0).all()
    np.testing.assert_allclose(got[4:-4, 11, 11], got[n//2, 11, 11])
    # Changing the unit of physical length cannot change the detection image.
    rescaled = replace(CFG, width_min=CFG.width_min*2, width_max=CFG.width_max*2,
                       min_length=CFG.min_length*2)
    other = {}
    np.testing.assert_allclose(got, depth10.prepare(image, valid, PITCH*2, rescaled, other))
    assert other["slope"] == pytest.approx(-.08)


@pytest.mark.parametrize("case", ["empty", "constant", "short", "flat", "hot",
                                  "gaussian", "poisson", "saturated", "gap"])
def test_abstention_does_not_change_an_uninformative_volume(case):
    image = tube(6 if case == "short" else 33, slope=-.16 if case == "short" else 0.)
    roi = np.ones_like(image, bool)
    rng = np.random.default_rng(451)
    if case == "empty":
        roi.fill(False)
    elif case == "constant":
        image.fill(1.)
    elif case == "hot":
        image.fill(0.)
        image[:, 10, 10] = np.exp(-np.arange(len(image))*.1)
    elif case == "gaussian":
        image = rng.normal(size=image.shape)
    elif case == "poisson":
        image = rng.poisson(.01, image.shape)
    elif case == "saturated":
        image[:6] *= np.linspace(.5, .99, 6)[:, None, None]
    elif case == "gap":
        image[12:20] = 0.
    fit = {}
    assert depth10.prepare(image, roi, PITCH, CFG, fit) is image
    assert fit["slope"] == 0.


def test_no_intensity_transfer_across_roi_or_across_invalid_planes():
    image = tube()
    roi = np.ones_like(image, bool)
    roi[:, :, -5:] = False
    roi[8:11] = False
    altered = image.copy()
    altered[~roi] = np.inf
    altered[8:11] = np.nan
    fit, other = {}, {}
    first = depth10.prepare(image, roi, PITCH, CFG, fit)
    second = depth10.prepare(altered, roi, PITCH, CFG, other)
    assert fit == other and fit["slope"] < 0
    np.testing.assert_array_equal(first[roi], second[roi])


def test_unsigned_image_preserves_background_and_never_wraps():
    image = np.rint(tube()*50000 + 1700).astype(np.uint16)
    before = image.copy()
    valid = np.ones_like(image, bool)
    got = depth10.prepare(image, valid, PITCH, CFG)
    np.testing.assert_array_equal(before, image)
    assert np.issubdtype(got.dtype, np.floating)
    assert got.min() == 1700
    assert got.max() < image.max()


def test_opposite_attenuation_per_parent_with_original_intensities():
    raw = tube().astype(np.float32)
    image = np.concatenate([raw, raw[::-1]], axis=2)
    parents = np.ones_like(image, np.int32)
    parents[:, :, raw.shape[-1]:] = 2
    before = image.copy()
    result = analyze_volume(image, PITCH, CFG, parents=parents)
    np.testing.assert_array_equal(image, before)
    assert {f['parent'] for f in result.fibers} == {1, 2}
    for i, fiber in enumerate(result.fibers, 1):
        slope = -.16 if fiber['parent'] == 1 else .16
        assert fiber["DepthLogSlopePerUm"] == pytest.approx(slope)
        original = image[result.labels == i]
        assert np.all(parents[result.labels == i] == fiber['parent'])
        assert fiber["IntensityMean"] == pytest.approx(original.mean(dtype=float))
        assert fiber["IntensityIntegrated"] == pytest.approx(original.sum(dtype=float))


def test_depth_compensation_requires_grayscale_ridge_analysis():
    image = tube()
    with pytest.raises(ValueError):
        analyze_volume(image, PITCH, CFG, binary=image > 0)
    with pytest.raises(ValueError):
        analyze_volume(image, PITCH, Settings3D(depth_correction=True))


def test_continuous_curves_with_an_axial_gradient_reach_both_caps():
    # No count or threshold is supplied to the engine. The emitter model
    # integrates a Gaussian PSF along two physical curves, before read noise.
    from audits.synthetic.stress import emit, evaluate

    t = np.linspace(0, 1, 161)
    p = np.column_stack((2 + 20*t, 5 + 2*np.sin(t*2*np.pi), 3 + 18*t))
    refs = [(p, 1.), (p + np.array([0., 3., 0.]), 1.)]
    shape = (33, 56, 96)
    axes = [np.arange(n)*d for n, d in zip(shape, PITCH)]
    raw = sum(emit(path, width, 1., axes) for path, width in refs)
    raw *= np.exp(-np.log(40)*(axes[0]-2)/20)[:, None, None]
    raw += .015 + np.random.default_rng(1).normal(0, .005, shape)
    result = analyze_volume(raw.astype(np.float32), PITCH, CFG)
    metrics = evaluate(refs, [f["path"] * PITCH for f in result.fibers])
    assert metrics["paired"] == len(refs)
    assert not metrics["mixed_paths"] and not metrics["duplicate"]
    assert all(f["DepthLogSlopePerUm"] < 0 for f in result.fibers)
