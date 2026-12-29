"""Recover a faded 3D bend without redirecting it along a nearby emitter."""

import numpy as np
import pytest

from audits.synthetic import neighbor_holdout as scene
from identifyfibers_engine import volume
from identifyfibers_engine.volume_companion import _axial_valley, _touches_branch
from identifyfibers_engine.volume_profile import _preserved
from identifyfibers_engine.volume_ridges import _axial_outliers


@pytest.mark.parametrize(
    "design,amount,neighbor",
    [
        (4, 0.0, True),
        (4, 0.05, True),
        (4, 0.15, True),
        (4, 1.0, True),
        (0, 0.05, True),
        (7, 0.15, True),
        (3, 0.05, False),
    ],
)
def test_bend_has_separate_emitter_and_respects_gap(design, amount, neighbor):
    d = scene.design(design)
    pitch = d["pitch"]
    image, refs, middle = next(
        (a, r, m) for f, s, a, r, m in scene.fields(d) if f == amount and s == neighbor
    )
    out = volume.analyze_volume(image, pitch, volume.Settings3D(**scene.base.CFG))
    metrics = scene.base.score(
        refs,
        [o["path"] * pitch for o in out.fibers],
        [o["PathLength_um"] for o in out.fibers],
        middle,
        d["apparent_fwhm"],
        amount == 0.0,
        neighbor,
    )
    assert metrics["paired"] == len(out.fibers) == len(refs)
    assert metrics["mixed_paths"] == metrics["stub_link"] == metrics["gap_link"] == 0
    if amount > 0:
        assert metrics["through_middle"] == 1
    for i, obj in enumerate(out.fibers, 1):
        assert np.all(out.labels[tuple(obj["path"].T)] == i)
        assert obj["PathLength_um"] > 0.0
    active = out.labels > 0
    assert np.isclose(
        sum(o["IntensityIntegrated"] for o in out.fibers),
        image[active].sum(dtype=float),
    )
    assert np.isclose(
        sum(o["Volume_um3"] for o in out.fibers), active.sum() * pitch.prod()
    )


def test_depth_split_needs_a_measured_valley_in_adjacent_columns():
    a = np.zeros((7, 4, 4), bool)
    b = np.zeros_like(a)
    a[2, 1, 1:3] = b[4, 1, 1:3] = True
    signal = (a | b).astype(float)
    valid = np.ones_like(a)
    assert _axial_valley(a, b, signal, valid, 0.05)
    assert _axial_valley(b, a, signal, None, 0.05)
    valid[3, 1, 1] = False
    assert not _axial_valley(a, b, signal, valid, 0.05)
    signal[3, 1, 1] = 0.98
    assert not _axial_valley(a, b, signal, None, 0.05)
    signal[3, 1, 1] = 0.0
    b[4, 1, 1] = False
    assert not _axial_valley(a, b, signal, None, 0.05)
    b[0, 1, 1] = True
    signal[0, 1, 1] = 1.0
    assert not _axial_valley(a, b, signal, None, 0.05)


def test_adjacent_stray_branch_blocks_recovery_but_isolated_sample_does_not():
    path = np.array([[3, 4, x] for x in range(2, 13)])
    mask = np.ones(len(path), bool)
    labels = np.zeros((7, 12, 15), int)
    fixed = np.zeros_like(labels, bool)
    labels[3, 5:8, 6] = 1
    assert not _touches_branch(path, mask, labels, fixed, np.ones(3), 2.0)
    labels[3, 8, 6] = 1
    assert _touches_branch(path, mask, labels, fixed, np.ones(3), 2.0)


def test_earlier_path_stays_in_its_voxel_neighborhood_on_coarse_z():
    pitch = np.array([3.0, 1.0, 1.0])
    earlier = np.array([[0, 0, 0], [1, 0, 1], [1, 0, 2], [1, 0, 3]])
    path = np.array([[0, 0, 0], [0, 0, 1], [0, 0, 2], [1, 0, 3], [1, 0, 4]])
    assert _preserved(path, earlier, pitch)
    assert _preserved(path, earlier[::-1], pitch)
    earlier[1, 1] = 2
    assert not _preserved(path, earlier, pitch)


def test_axial_guide_requires_three_supported_samples_and_a_concave_profile():
    center = np.array([[3, 1, 1]])
    edge = np.array([[1, 1, 1]])
    signal = np.zeros((7, 3, 3))
    support = np.ones_like(signal, bool)
    pitch = np.array([0.29, 0.1, 0.1])
    signal[2:5, 1, 1] = [0.9, 1.0, 0.3]
    assert not _axial_outliers(edge, center, signal, support, pitch, 0.4)[0]
    support[2, 1, 1] = False
    assert _axial_outliers(edge, center, signal, support, pitch, 0.4)[0]
    support[2, 1, 1] = True
    signal[2:5, 1, 1] = 1.0
    assert _axial_outliers(edge, center, signal, support, pitch, 0.4)[0]
    assert np.array_equal(center, [[3, 1, 1]])


@pytest.mark.parametrize(
    "step,radius,angle",
    [
        (1.5, 8.0, 0.0),
        (1.5, 8.0, 90.0),
        (2.0, 8.0, 0.0),
        (2.0, 8.0, 90.0),
        (1.5, 5.0, 15.0),
        (1.5, 8.0, 75.0),
        (2.0, 8.0, 105.0),
        (1.5, 4.0, 90.0),
        (1.5, 4.0, 45.0),
        (2.0, 6.0, 135.0),
    ],
)
def test_two_depth_crests_that_turn_into_each_other_keep_one_hairpin(
    step, radius, angle
):
    from scipy.spatial import cKDTree

    u = np.linspace(0.0, np.pi, 121)
    z = np.r_[np.full(90, -radius), -radius * np.cos(u), np.full(90, radius)]
    x = np.r_[
        np.linspace(-26, 19, 90), 19 + radius * np.sin(u), np.linspace(19, -26, 90)
    ]
    y = step * np.sin(x / 12)
    t = np.deg2rad(angle)
    pts = np.c_[z, y * np.cos(t) + x * np.sin(t), x * np.cos(t) - y * np.sin(t)]
    pitch = np.array([step, 1.0, 1.0])
    coords = np.moveaxis(np.indices((19, 75, 75)), 0, -1)
    dist = cKDTree(pts).query((coords - [9, 37, 37]) * pitch)[0]
    image = np.exp(-(dist**2) / (2 * 1.25**2))
    settings = volume.Settings3D(1.0, 8.0, 15.0, ridge_hysteresis=True)
    result = volume.analyze_volume(image, pitch, settings)
    assert len(result.fibers) == 1
    path = (result.fibers[0]["path"] - [9, 37, 37]) * pitch
    assert path[:, 0].min() < -radius / 2
    assert path[:, 0].max() > radius / 2
    assert cKDTree(path).query(pts)[0].max() <= settings.width_max / 2
