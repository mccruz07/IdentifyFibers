"""Projected crossings with adjacent sampled Z positions and unequal signal."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from identifyfibers_engine import volume as v


def crossed(pitch, gap, blur=.8, seed=4, shift=.18):
    shape = (15, 81, 81)
    center = np.array([7, 40, 40])*pitch
    samples = np.indices(shape).reshape(3, -1).T*pitch
    field = np.zeros(shape)
    tips = []
    for sign in (-1, 1):
        angle = np.deg2rad(15 + 35*sign)
        direction = np.array([0., np.sin(angle), np.cos(angle)])
        middle = center + np.array([shift+sign/2, 0, 0])*pitch
        tips.append(middle + np.array([-32, 32])[:, None]*direction)
        relative = samples-middle
        proj = np.clip(relative @ direction, -32, 32)
        radial = np.linalg.norm(relative-proj[:, None]*direction, axis=1)
        keep = (radial <= 1.4)
        if sign > 0:
            keep &= np.abs(proj) >= gap/2
        field[keep.reshape(shape)] = 1. if sign < 0 else .35
    image = ndi.gaussian_filter(field, blur/pitch)
    image += np.random.default_rng(seed).normal(0, .03, size=shape)
    return np.clip(image, 0, 1), np.array(tips)


@pytest.mark.parametrize("z_step", [2., 3.])
@pytest.mark.parametrize("cut", ["none", "signal", "mask"])
def test_both_tracks_in_one_component(z_step, cut):
    pitch = np.array([z_step, 1., 1.])
    image, tips = crossed(pitch, 4 if cut == "signal" else 0)
    roi = np.ones_like(image, bool)
    if cut == "mask":
        roi[8:, 37:44, 37:44] = False
    cfg = v.Settings3D(1., 8., 15., ridge_hysteresis=True)
    result = v.analyze_volume(image, pitch, cfg, mask=roi)
    owners, paired = [], []
    assert not np.any(result.labels[~roi])
    for i, item in enumerate(result.fibers, 1):
        path = item["path"]
        assert np.all(roi[tuple(path.T)])
        assert np.all(result.labels[tuple(path.T)] == i)
        assert np.max(np.abs(np.diff(path, axis=0))) == 1
        expected = image[result.labels == i].sum(dtype=float)
        assert item["IntensityIntegrated"] == pytest.approx(expected)
        assert item["Volume_um3"] == pytest.approx((result.labels == i).sum()*z_step)
        for j, ends in enumerate(tips):
            d = np.linalg.norm(path[[0, -1], None]*pitch-ends, axis=2)
            if max(d.min(axis=0)) <= 4:
                owners.append(i)
                paired.append(j)
    if cut == "none":
        assert sorted(paired) == [0, 1]
        assert len(set(owners)) == 2
        union = np.isin(result.labels, owners)
        assert ndi.label(union, np.ones((3, 3, 3)))[1] == 1
    else:
        assert paired == [0]


@pytest.mark.parametrize("step", [1.5, 2.])
def test_axial_spill_cannot_fill_a_gap(step):
    pitch = np.array([step, 1., 1.])
    image, tips = crossed(pitch, 4, blur=1.2, seed=5, shift=.27)
    cfg = v.Settings3D(1., 8., 15., ridge_hysteresis=True)
    result = v.analyze_volume(image, pitch, cfg)
    paired = []
    for item in result.fibers:
        for j, ends in enumerate(tips):
            delta = item["path"][[0, -1], None]*pitch - ends
            if np.linalg.norm(delta, axis=-1).min(axis=0).max() <= 4:
                paired.append(j)
    assert paired == [0]
