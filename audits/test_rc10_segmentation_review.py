"""Independent optical controls for the revision-17 segmentation options."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import FiberSettings, analyze_fibers, depth10
from identifyfibers_engine.volume import Settings3D, analyze_volume


PITCH = np.array([.7, .27, .2])
THREE = Settings3D(ridge_hysteresis=True, continuity=True, depth_correction=True)
TWO = FiberSettings(tracing_method="fire2d", threshold_method="ridge hysteresis",
                    protect_valleys=True)


def make_stack(drift, slope=-.105):
    """A sampled Gaussian tube, moving in XY with both curvature and axial fading."""
    z, y, x = np.indices((41, 40, 69))
    depth = z * PITCH[0]
    dx = (x - 6 - depth * 2) / 2
    dy = (y - 18 - 3 * np.cos(depth / 2)) / 1.5
    return 180. + drift * z + 217. * np.exp(slope * depth - .5 * (dx**2 + dy**2))


@pytest.mark.parametrize("drift", [-3., -.5, -.2, 0., .2, .5, 3.])
def test_slow_background_drift_never_creates_a_phantom_fiber(drift):
    # The brightness at focus and the additive camera offset are distinct.
    # A tilted background used to create a loop or a terminal branch.
    data = make_stack(drift)
    previous = data.copy()
    result = analyze_volume(data, PITCH, THREE)
    np.testing.assert_array_equal(data, previous)
    assert len(result.fibers) == 1
    fiber, = result.fibers
    assert set(fiber['path'][[0, -1], 0]) == {0, len(data) - 1}
    assert fiber['DepthLogSlopePerUm'] < 0
    assert fiber['DepthBackgroundRange'] == pytest.approx(abs(drift) * (len(data) - 1))
    vox = data[result.labels == 1]
    assert fiber['IntensityIntegrated'] == pytest.approx(vox.sum(dtype=float))
    assert fiber['IntensityMean'] == pytest.approx(vox.mean(dtype=float))


@pytest.mark.parametrize("drift", [-1., 1.])
def test_invalid_flank_has_no_effect_on_estimation_or_assignment(drift):
    a = make_stack(drift)
    roi = np.ones(a.shape, bool)
    roi[:, :5] = False
    roi[:, 33:] = False
    b = a.copy()
    b[~roi] = np.nan
    ra = analyze_volume(a, PITCH, THREE, mask=roi)
    rb = analyze_volume(b, PITCH, THREE)
    assert len(ra.fibers) == len(rb.fibers) == 1
    np.testing.assert_array_equal(ra.labels, rb.labels)
    np.testing.assert_array_equal(ra.enhanced, rb.enhanced)
    assert not (ra.centers[~roi].any() or ra.labels[~roi].any())
    assert ra.fibers[0]["DepthLogSlopePerUm"] == rb.fibers[0]["DepthLogSlopePerUm"]


@pytest.mark.parametrize("drift", [-1., 1.])
def test_drift_alone_must_not_trigger_fading_correction(drift):
    image = make_stack(drift, slope=0.)
    fit = {}
    detection = depth10.prepare(image, np.ones_like(image, bool), PITCH, THREE, fit)
    assert detection is image
    assert fit["background_range"] == 0.
    assert fit["slope"] == 0.


def test_density_and_brightness_are_separate_controls():
    # Number of intersecting equal-intensity columns grows with depth.
    rng = np.random.default_rng(241)
    im = np.full((41, 60, 60), .2)
    sites = np.array([(y, x) for y in range(0, 60, 6) for x in range(0, 60, 6)])
    for n, (y, x) in enumerate(rng.permutation(sites)[:41]):
        im[n:, y:y+3, x:x+3] += 1.
    im += rng.normal(0., .02, im.shape)
    fit = {}
    result = depth10.prepare(im, np.ones_like(im, bool), PITCH, THREE, fit)
    assert result is im and fit["slope"] == 0.


@pytest.mark.parametrize("factor", [.5, 1., 3.])
def test_depth_fit_has_physical_units_under_variable_background(factor):
    image = make_stack(.25)
    mask = np.ones(image.shape, bool)
    ref, alt = {}, {}
    baseline = depth10.prepare(image, mask, PITCH, THREE, ref)
    scaled = replace(THREE, width_min=THREE.width_min * factor, width_max=THREE.width_max * factor,
                     min_length=THREE.min_length * factor)
    reverse = depth10.prepare(image[::-1], mask[::-1], PITCH * factor, scaled, alt)
    np.testing.assert_allclose(baseline, reverse[::-1], rtol=1.e-12, atol=0.)
    assert alt["slope"] == pytest.approx(-ref["slope"] / factor)
    assert ref["slope"] < 0


@pytest.mark.parametrize("transpose", [False, True])
def test_two_neighboring_curves_preserve_assigned_photometry_and_width(transpose):
    y, x = np.indices((64, 148))
    d = y - 32 - 7 * np.sin((x - 74) / 24)
    im = np.exp(-.5 * (np.maximum(abs(x - 74) - 55, 0) / 1.3)**2)
    im *= sum(np.exp(-.5 * ((d - shift) / 1.3)**2) for shift in (-2., 2.))
    if transpose:
        im = im.T
    # Two distant parents exercise the cropped-coordinate offset and the
    # independent label number within each parent.
    im = np.vstack((im, im + 1))
    parents = np.full(im.shape, 71, np.int32)
    parents[len(im)//2:] = 5031
    result = analyze_fibers(im, labels=parents, settings=TWO)
    assert len(result.fibers) == 4
    assert {f.parent_object for f in result.fibers} == {71, 5031}
    for f in result.fibers:
        mask = result.label_image == f.number
        assert np.all(parents[mask] == f.parent_object)
        expected = ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
        widths = 2 * expected[tuple(f.coordinates.T)]
        np.testing.assert_allclose(f.assigned_width_mean, widths[widths > 0].mean())
        assert f.intensity_integrated == pytest.approx(im[mask].sum())


@pytest.mark.parametrize("blur", [(1., 1.), (5., 1.), (20., 1.)])
def test_ribbon_with_spatially_correlated_noise_does_not_call_a_pair(blur):
    y, x = np.indices((64, 148))
    rng = np.random.default_rng(877)
    noise = ndi.gaussian_filter(rng.normal(size=x.shape), blur)
    band = ndi.gaussian_filter((abs(y - 32) <= 4).astype(float), 1.)
    raw = .2 + band * np.exp(-.5 * (np.maximum(abs(x - 74) - 55, 0) / 1.1)**2)
    raw += .025 * noise / noise.std()
    before = analyze_fibers(raw, settings=replace(TWO, protect_valleys=False))
    after = analyze_fibers(raw, settings=TWO)
    assert not any(f.valley_refined for f in after.fibers)
    np.testing.assert_array_equal(after.binary_mask, before.binary_mask)
    np.testing.assert_array_equal(after.label_image, before.label_image)
