"""Ridge endpoint length is photometric. Never change a path or its mask."""

import numpy as np
import pytest
from scipy.special import ndtr

from identifyfibers_engine.volume_geometry import half_height_length


def _line(axis=2, bias=1, offset=0.0):
    """A finite, uniform line emitter convolved with an even Gaussian PSF."""
    spacing = np.array([0.25, 0.125, 0.125])
    grid = np.arange(65, dtype=float)
    left, right = 16 + offset, 48 + offset
    profile = ndtr((grid - left) / 1.25) - ndtr((grid - right) / 1.25)
    image = np.broadcast_to(profile, (9, 9, 65)).copy()
    curve = np.column_stack(
        (np.full(33, 4.0), np.full(33, 4.0), np.linspace(16 + bias, 48 - bias, 33))
    )
    image = np.swapaxes(image, axis, 2)
    curve[:, [axis, 2]] = curve[:, [2, axis]]
    physical = curve * spacing
    return physical, spacing, image, 0.01, np.ones_like(image, bool), 8 * spacing[axis]


@pytest.mark.parametrize("axis", [0, 1, 2])
@pytest.mark.parametrize("bias", [-1, 0, 2])
def test_endpoint_measurement_can_shorten_or_lengthen_a_truncated_trace(axis, bias):
    curve, pitch, contrast, floor, valid, width = _line(axis, bias)
    original = curve.copy()
    expected = 32 * pitch[axis]
    for ordered in (curve, curve[::-1]):
        estimate = half_height_length(ordered, pitch, contrast, floor, valid, width)
        assert estimate == pytest.approx(expected, abs=0.1 * pitch[axis])
    np.testing.assert_array_equal(original, curve)


def test_subpixel_shift_gain_and_physical_units():
    curve, pitch, contrast, floor, valid, width = _line(offset=0.43)
    measure = half_height_length(curve, pitch, contrast, floor, valid, width)
    scaled = half_height_length(
        2 * curve, 2 * pitch, 8 * contrast, 8 * floor, valid, 2 * width
    )
    assert measure == pytest.approx(32 * pitch[2], abs=0.1 * pitch[2])
    assert scaled == pytest.approx(2 * measure)


@pytest.mark.parametrize(
    "reason",
    [
        "roi",
        "image",
        "noise",
        "repeat",
        "loop",
        "nearly_closed",
        "missing",
        "coarse",
        "flat",
    ],
)
def test_unsupported_or_unresolved_terminal_profiles_remain_missing(reason):
    curve, pitch, contrast, floor, valid, width = _line()
    if reason == "roi":
        curve[:, 0] += 0.25 * pitch[0]
        valid[5, :, 14] = False  # partial support of a trilinear sample
    elif reason == "image":
        curve[:, 2] -= 10 * pitch[2]
    elif reason == "noise":
        floor = 0.6
    elif reason == "repeat":
        contrast[..., 10:12] = 1.0  # distinct terminal peak after a dark dip
    elif reason == "loop":
        curve = np.vstack([curve, curve[-2::-1]])
    elif reason == "nearly_closed":
        curve = np.vstack([curve, curve[-2:0:-1]])
    elif reason == "missing":
        contrast[..., 16] = np.nan
    elif reason == "coarse":
        width = pitch[2]
    elif reason == "flat":
        contrast.fill(1.0)
    assert np.isnan(half_height_length(curve, pitch, contrast, floor, valid, width))


def test_signal_at_an_internal_crossing_does_not_move_the_tips():
    curve, pitch, contrast, floor, valid, width = _line()
    reference = half_height_length(curve, pitch, contrast, floor, valid, width)
    contrast[..., 28:34] += 5.0
    assert half_height_length(curve, pitch, contrast, floor, valid, width) == reference


def test_rounded_caps_measure_optical_extent_instead_of_cap_center_distance():
    curve, pitch, contrast, floor, valid, width = _line()
    distance = np.maximum(np.abs(np.arange(65) - 32.0) - 16.0, 0.0)
    sigma = 1.5
    contrast[:] = np.exp(-0.5 * (distance / sigma) ** 2)
    expected = (32 + 2 * sigma * np.sqrt(2 * np.log(2))) * pitch[2]
    estimate = half_height_length(curve, pitch, contrast, floor, valid, width)
    assert estimate == pytest.approx(expected, abs=0.1 * pitch[2])


def _emitter():
    pitch = np.array([0.25, 0.125, 0.125])
    z, y, x = np.ogrid[:23, :61, :121]
    radius = ((z - 11) / 1.1) ** 2 + ((y - 35) / 1.5) ** 2
    signal = ndtr((x - 40) / 1.4) - ndtr((x - 90) / 1.4)
    return (np.exp(-0.5 * radius) * signal).astype(np.float32), pitch


def test_optical_length_uses_roi_coordinates_and_leaves_the_mask_unchanged():
    from identifyfibers_engine.volume import Settings3D, analyze_volume

    image, pitch = _emitter()
    settings = Settings3D(0.125, 0.75, 2.0, ridge_hysteresis=True)
    parents = np.zeros_like(image, dtype=int)
    parents[3:20, 24:50, 31:105] = 17
    result = analyze_volume(image, pitch, settings, parents=parents)
    (fiber,) = result.fibers
    assert fiber["parent"] == 17
    expected = 50 * pitch[2]
    assert fiber["HalfHeightLength_um"] == pytest.approx(expected, abs=0.1 * pitch[2])
    assert fiber["PathLength_um"] == pytest.approx(
        np.linalg.norm((fiber["path"][-1] - fiber["path"][0]) * pitch)
    )
    assert np.all(parents[result.labels > 0] == 17)
    assert np.isclose(
        fiber["IntensityIntegrated"], image[result.labels > 0].sum(dtype=float)
    )
    assert np.isclose(fiber["Volume_um3"], (result.labels > 0).sum() * pitch.prod())


@pytest.mark.parametrize(
    "case", ["parents", "mask", "edge", "binary", "otsu", "hysteresis"]
)
def test_unavailable_half_height_is_never_filled_with_geometric_length(case):
    from identifyfibers_engine.volume import Settings3D, analyze_volume

    image, pitch = _emitter()
    settings = Settings3D(
        0.125,
        0.75,
        2.0,
        ridge_hysteresis=case not in ("otsu", "hysteresis"),
        hysteresis=case == "hysteresis",
    )
    kwargs = {}
    if case in ("parents", "mask"):
        region = np.ones(image.shape, bool)
        region[:, :, :50] = False
        kwargs[case] = region.astype(int) if case == "parents" else region
    elif case == "edge":
        image = image[:, :, 50:]
    elif case == "binary":
        kwargs["binary"] = image > 0.5
    (fiber,) = analyze_volume(image, pitch, settings, **kwargs).fibers
    assert fiber["PathLength_um"] > 0.0
    assert np.isnan(fiber["HalfHeightLength_um"])
