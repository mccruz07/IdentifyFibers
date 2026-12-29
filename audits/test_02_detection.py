import numpy as np
import pytest
from identifyfibers_engine.volume import analyze_volume, Settings3D

CFG = Settings3D(width_min=1, width_max=3, min_length=7)


def gaussian_tube(axis):
    spacing = np.array([1.5, 0.5, 0.5])
    coords = np.indices((29, 53, 73)).astype(float)
    for i in range(3):
        coords[i] = (coords[i] - coords.shape[i + 1] // 2) * spacing[i]
    r2 = sum(coords[j] ** 2 for j in range(3) if j != axis)
    return (np.exp(-r2 / (2 * 0.8**2)) * (np.abs(coords[axis]) <= 9)).astype(
        np.float32
    ), spacing


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_intensity_only_tubes_have_one_aligned_centerline(axis):
    im, sp = gaussian_tube(axis)
    a = analyze_volume(im, sp, CFG)
    assert len(a.fibers) == 1
    f = a.fibers[0]
    assert 14 <= f["PathLength_um"] <= 21
    assert f["Straightness"] > 0.9
    assert (f["Inclination_deg"] > 85) if axis == 0 else abs(f["Inclination_deg"]) < 6
    assert f["Volume_um3"] > 0


def test_sparse_long_signal_and_unit_rescaling():
    im = np.zeros((21, 48, 72), np.float32)
    im[10, 23, 12:60] = 1
    a = analyze_volume(im, (1, 1, 1), CFG)
    b = analyze_volume(im * 1e-8, (1, 1, 1), CFG)
    assert len(a.fibers) == 1
    assert np.array_equal(a.labels, b.labels)


def test_constant_nan_and_mask_hole():
    im, sp = gaussian_tube(2)
    assert not analyze_volume(np.full_like(im, 0.42), sp, CFG).fibers
    im[:, :, 35:38] = np.nan
    r = analyze_volume(im, sp, Settings3D(width_min=1, width_max=3, min_length=4))
    assert not r.labels[:, :, 35:38].any()
    assert len(r.fibers) == 2


def test_no_unintended_broadcast():
    im, sp = gaussian_tube(2)
    with pytest.raises(ValueError, match="dimensions"):
        analyze_volume(im, sp, CFG, mask=np.ones(im.shape[1:], bool))


def test_noise_field_alone_has_no_long_traces():
    im = np.random.default_rng(112).normal(120, 18, (16, 48, 50))
    r = analyze_volume(im, (0.8, 0.25, 0.25), Settings3D(0.6, 1.5, 4.0))
    assert not r.fibers


def test_dimmer_tube_is_retained_with_a_brighter_neighbor_and_noise():
    z, y, x = np.indices((17, 61, 80))
    rng = np.random.default_rng(42)
    im = rng.normal(100, 0.04, (17, 61, 80))
    for row, amplitude in [(19, 1.0), (43, 0.5)]:
        im += (
            amplitude
            * np.exp(
                -0.5 * (((z - 8) * 0.8 / 0.5) ** 2 + ((y - row) * 0.25 / 0.5) ** 2)
            )
            * ((x > 8) & (x < 72))
        )
    r = analyze_volume(im, (0.8, 0.25, 0.25), Settings3D(0.6, 1.5, 4.0, 0.75))
    assert len(r.fibers) == 2
    assert sorted(f["centroid"][1] for f in r.fibers) == pytest.approx([19, 43], abs=2)
