"""Equivalence of streamed Sato filtering and 2D work reuse."""
import numpy as np
import pytest
from audits.sato_reference import cp428_sato
from scipy import ndimage as ndi
from identifyfibers_engine import core
from identifyfibers_engine import fire2d


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("scales", [[.5], [.5, 1., 3.25, 6.], [1., 1.]])
def test_planar_sato_matches_cellprofiler_filter(dtype, scales):
    image = np.random.default_rng(4).random((73, 101)).astype(dtype)
    image[4:14] = 1
    image[-12:] = 0
    # Use a non-contiguous tile, as at acquisition edges.
    area = image[:, 3:-9]
    reference = cp428_sato(area, scales)
    output = core._sato_response(area, scales)
    np.testing.assert_array_equal(output, reference)
    assert output.dtype == reference.dtype


@pytest.mark.parametrize("polarity", ["dark", "bright"])
def test_share_contrast_preserves_native_signal(polarity):
    cfg = core.FiberSettings(threshold_method="ridge hysteresis", polarity=polarity)
    image = np.random.default_rng(17).random((101, 103)).astype(np.float32)
    image[:5, 7:12] = np.nan
    image[25:34, 14:78] = 1 if polarity == "bright" else 0
    roi = np.isfinite(image)
    roi[43:49, :40] = False
    signal = core._contrast_image(image, roi, cfg)
    original = signal.copy()
    enhanced = core._enhance(image, roi, cfg, signal)
    shared = core._segment(enhanced, roi, cfg, image, signal=signal)
    reference = core._segment(core._enhance(image, roi, cfg), roi, cfg, image)
    np.testing.assert_array_equal(signal, original)
    np.testing.assert_array_equal(shared, reference)


@pytest.mark.parametrize("minimum", [1, 4, 25])
def test_area_rule_counts_only_positive_labels(minimum):
    binary = np.random.default_rng(24).random((70, 100)) < .25
    cfg = core.FiberSettings(minimum_area=minimum, closing_radius=0)
    ids, _ = ndi.label(binary, np.ones((3, 3), bool))
    reference = binary & (np.bincount(ids.ravel())[ids] >= minimum)
    result = core._clean_mask(binary, np.ones_like(binary), cfg)
    np.testing.assert_array_equal(result, reference)


def test_ring_indexing_matches_noncontiguous_path():
    mask = np.random.default_rng(7).random((48, 45)) > .15
    distance = ndi.gaussian_filter(ndi.distance_transform_edt(mask), .5)
    other = np.asfortranarray(distance)
    for radius in range(1, 17):
        for point in [(3, 1), (23, 20), (44, 40)]:
            direct = fire2d._ring_candidates(point, radius, distance, mask)
            slow = fire2d._ring_candidates(point, radius, other, mask)
            np.testing.assert_array_equal(direct, slow)


@pytest.mark.parametrize("radius", [2.0, 7.0, 30.0])
@pytest.mark.parametrize("sign", [-1, 1])
def test_taper_stops_at_first_background_pixel(radius, sign):
    # Includes an out-of-frame ray and a ray too long for the step cache.
    center = (9, 9)
    mask = np.zeros((19, 19), dtype=bool)
    distance = np.zeros_like(mask, dtype=float)
    direction = np.array([0., sign])
    passed = tuple((9, 9 + offset * sign) for offset in range(1, 4))
    for i, point in enumerate((center,) + passed):
        mask[point] = True
        distance[point] = radius * (1 - i / 4)
    tail = fire2d._next_step(center, direction, distance, mask, {}, lambda *args: ())[2]
    assert tail == passed
    revisit = fire2d._next_step(center, direction, distance, mask, {}, lambda *args: (), {passed[-1]})[2]
    assert revisit == ()
