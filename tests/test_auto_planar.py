"""Optical and negative controls for the native-grid 2D width survey."""

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine.auto_planar import measure_planar


def gaussian(distance, fwhm):
    return np.exp(-4 * np.log(2) * (distance / fwhm) ** 2)


def line(width, angle=0, n=192):
    y, x = np.indices((n, n)) - n // 2
    theta = np.deg2rad(angle)
    d = (y - 0.2) * np.cos(theta) - (x + 0.3) * np.sin(theta)
    return gaussian(d, width)


def survey(image, valid=None):
    if valid is None:
        valid = np.ones(image.shape, bool)
    result = measure_planar(image, valid)
    w, p = result["widths"], result["points"]
    assert w.ndim == 1 and p.shape == (len(w), 2)
    assert w.dtype.kind == "f" and p.dtype.kind in "iu"
    assert np.all(np.isfinite(w) & (w > 0))
    assert np.all((p >= 0) & (p < image.shape))
    assert np.all(valid[tuple(p.T)] & np.isfinite(image[tuple(p.T)]))
    assert len(np.unique(p, axis=0)) == len(p)
    assert bool(result["reason"]) == (len(w) == 0)
    assert result["paired"] >= 0
    return result


@pytest.mark.parametrize("width", (2, 4, 8, 16))
@pytest.mark.parametrize("angle", (0, 23, 45, 90, 157))
def test_perpendicular_width_independent_of_angle(width, angle):
    w = survey(line(width, angle))["widths"]
    assert len(w) >= 3
    assert abs(np.median(w) - width) < 0.5


@pytest.mark.parametrize("width", (1, 2, 5, 8, 12))
def test_flat_tops_are_one_strand_even_at_low_dynamic_range(width):
    a = np.full((128, 128), 32000, np.uint16)
    a[50:50 + width] += 1
    z = survey(a)
    assert len(z["widths"]) >= 3 and z["paired"] == 0
    np.testing.assert_allclose(z["widths"], width)
    assert np.all(np.abs(z["points"][:, 0] - (50 + (width-1)/2)) <= 0.5)


def test_widths_belong_to_the_corresponding_overlay_points():
    y, _ = np.indices((192, 192))
    z = survey(gaussian(y - 54, 3) + gaussian(y - 138, 9))
    assert set(z["points"][:, 0]) == {54, 138}
    for row, width in ((54, 3), (138, 9)):
        at = z["points"][:, 0] == row
        assert np.count_nonzero(at) >= 3
        np.testing.assert_allclose(z["widths"][at], width, atol=0.5)


def test_repeated_valley_censors_an_ambiguous_combined_width():
    y, _ = np.indices((192, 192)) - 96
    z = survey(gaussian(y - 2.5, 4) + gaussian(y + 2.5, 4))
    assert z["paired"] > 0
    assert not len(z["widths"])


def test_separable_parallel_strands_have_distinct_centers():
    y, _ = np.indices((192, 192))
    z = survey(gaussian(y - 90, 4) + gaussian(y - 102, 4))
    assert set(z["points"][:, 0]) == {90, 102}
    np.testing.assert_allclose(z["widths"], 4, atol=0.5)


def test_crossing_does_not_dilate_width_estimate():
    y, x = np.indices((192, 192)) - 96
    z = survey(gaussian(y, 4) + gaussian(x, 4))
    assert len(z["widths"]) >= 3
    np.testing.assert_allclose(z["widths"], 4, atol=0.5)
    assert np.all(np.any(np.abs(z["points"] - 96) > 2, axis=1))


@pytest.mark.parametrize("width", (2, 4, 8))
def test_noisy_strand_in_illumination_gradient(width):
    a = line(width, 24)
    a += 0.01*np.arange(a.shape[1])
    a += np.random.default_rng(49).normal(0, 0.1, a.shape)
    w = survey(a.astype(np.float32))["widths"]
    assert len(w) >= 3
    assert abs(np.median(w) - width) < 0.5


def test_shot_noise_on_broad_oblique_strand():
    y, x = np.indices((256, 256)) - 128
    signal = gaussian((y - 0.3*x) / np.hypot(1, 0.3), 24)
    image = np.random.default_rng(181).poisson(8 + 128*signal)
    w = survey(image)["widths"]
    assert len(w) >= 3
    assert abs(np.median(w) - 24) < 2


def test_crop_offset_and_outside_data_do_not_change_estimates():
    a = line(5, 31)
    reference = survey(a)
    canvas = np.full((230, 284), np.inf)
    roi = np.zeros_like(canvas, bool)
    roi[15:207, 81:273] = True
    canvas[roi] = a.ravel()
    for fill in (np.nan, np.inf, -1e10, 1e10):
        canvas[~roi] = fill
        z = survey(canvas, roi)
        np.testing.assert_array_equal(z["widths"], reference["widths"])
        np.testing.assert_array_equal(z["points"], reference["points"] + (15, 81))


def test_internal_mask_holes_are_not_background():
    a = line(4)
    roi = np.ones_like(a, bool)
    roi[:, 48:72] = False
    roi[96, 128:] = False
    masked = survey(a, roi)
    assert len(masked["widths"]) >= 3
    for fill in (np.nan, np.inf, -np.inf):
        z = survey(np.where(roi, a, fill))
        np.testing.assert_array_equal(z["widths"], masked["widths"])
        np.testing.assert_array_equal(z["points"], masked["points"])
    assert not len(survey(a, a > 0.5)["widths"])


@pytest.mark.parametrize("shape", ((0, 0), (1, 23), (32, 0), (4, 56), (32, 1)))
def test_insufficient_field_of_view(shape):
    a = np.random.default_rng(523).random(shape)
    assert not len(survey(a)["widths"])


@pytest.mark.parametrize(
    "kind", ("flat", "step", "ramp", "spot", "disc", "impulse", "noise",
             "smoothed", "invalid", "empty_roi", "checkerboard"),
)
def test_isolated_spots_background_and_masks_do_not_imply_a_fiber(kind):
    y, x = np.indices((192, 192)) - 96
    a = np.zeros_like(x, dtype=float)
    roi = np.ones_like(a, bool)
    if kind == "step":
        a = x > 0
    if kind == "ramp":
        a = y*0.33 + x*0.04
    if kind == "spot":
        a = gaussian(np.hypot(y, x), 12)
    if kind == "disc":
        a = np.hypot(y, x) <= 10
    if kind == "impulse":
        a[96, 96] = 1
    if kind in ("noise", "smoothed"):
        a = np.random.default_rng(504).normal(size=a.shape)
        if kind == "smoothed":
            a = ndi.gaussian_filter(a, 1.5)
    if kind == "invalid":
        a.fill(np.nan)
    if kind == "empty_roi":
        a = line(4)
        roi.fill(False)
    if kind == "checkerboard":
        a = (x + y) % 2
    assert not len(survey(a, roi)["widths"])


def test_determinism_strides_and_read_only_inputs():
    original = line(4, 27)
    roi = np.ones_like(original, bool)
    snapshot = original.copy()
    original.setflags(write=False)
    roi.setflags(write=False)
    z = survey(original, roi)
    assert len(z["widths"]) >= 3
    for a in (original, np.asfortranarray(original), original[::-1].copy()[::-1]):
        other = survey(a, roi)
        np.testing.assert_array_equal(z["widths"], other["widths"])
        np.testing.assert_array_equal(z["points"], other["points"])
    np.testing.assert_array_equal(original, snapshot)
    assert roi.all()


def test_shape_mismatch_and_volume_inputs_are_rejected():
    a = line(4)
    with pytest.raises(ValueError, match="2D image"):
        measure_planar(a, np.ones((a.shape[0], 1), bool))
    with pytest.raises(ValueError, match="2D image"):
        measure_planar(a[None], np.ones_like(a[None], bool))


@pytest.mark.parametrize("extent", [64, 127, 128, 129, 255, 256, 257, 510, 511, 512, 4096])
def test_opposite_rows_sampled_in_pairs(extent):
    from identifyfibers_engine.auto_planar import _balanced
    ix = _balanced(extent, 128)
    assert len(ix) == min(128, extent)
    assert np.all(ix >= 0) and np.all(np.diff(ix)>0)
    np.testing.assert_array_equal(ix, extent - 1 - ix[::-1])


@pytest.mark.parametrize("example", ["IRM", "collagen", "masked", "bands"])
def test_flips_and_axis_order_on_physical_examples(example):
    from pathlib import Path
    from tifffile import imread
    from identifyfibers_engine.preanalysis import survey_widths, proposed_settings
    from identifyfibers_engine.core import FiberSettings
    root = Path(__file__).resolve().parents[1]
    raw = imread(root / ("examples/IRM/input/IRM_000_inverted.tif" if example == "IRM" else
                         "tests/fixtures/2B_D9_ROI2.tif"))
    if example == "bands":
        raw = np.tile(raw, (2,2))[:745,:593]
    mask = np.ones(raw.shape, bool)
    if example == "masked":
        mask[199:401, 170:287] = False
        mask[40:51, 20:91] = False
    cfg = FiberSettings(threshold_method="ridge hysteresis")
    first = survey_widths(raw, mask)
    assert first.supported and first.count >= 3
    for transform in (np.fliplr, np.flipud, np.transpose, np.rot90):
        cur = survey_widths(transform(raw), transform(mask))
        assert (first.count, first.paired) == (cur.count, cur.paired)
        np.testing.assert_allclose([first.lower, first.median, first.upper],
                                   [cur.lower, cur.median, cur.upper], rtol=1e-10,atol=1e-12)
        assert proposed_settings(cur, cfg) == proposed_settings(first, cfg)
