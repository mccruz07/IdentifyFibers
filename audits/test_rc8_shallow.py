"""Regressions for components whose end arms disappear during thinning."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line_nd
from identifyfibers_engine import volume, shallow
from audits.synthetic import phantoms


@pytest.mark.parametrize("seed", [6, 61, 65, 69])
@pytest.mark.parametrize("external", [True, False])
def test_two_supported_tracks(seed, external):
    case = "near_collinear"
    rng = np.random.default_rng([seed, 3, phantoms.CASES.index(case)])
    image, mask, spacing, refs = phantoms.generate(3, case, rng)
    cfg = volume.Settings3D(1., 8., 15., ridge_hysteresis=True)
    out = volume.analyze_volume(image, spacing, cfg, binary=mask if external else None)
    paths = [f["path"] for f in out.fibers]
    assert len(paths) == 2
    assert phantoms.compare(refs, [p * spacing for p in paths])["paired"] == 2
    assert len(set(map(tuple, paths[0])) & set(map(tuple, paths[1]))) <= 1
    if external:
        np.testing.assert_array_equal(out.labels > 0, mask)
    for i, path in enumerate(paths, 1):
        assert np.all(out.labels[tuple(path.T)] > 0)
        assert np.max(np.abs(np.diff(path, axis=0))) <= 1
        item = out.fibers[i-1]
        assert item["Volume_um3"] == pytest.approx(np.sum(out.labels == i)*np.prod(spacing))
        total = image[out.labels == i].sum(dtype=float)
        assert item["IntensityIntegrated"] == pytest.approx(total)


@pytest.mark.parametrize("axis", [0, 1, 2])
@pytest.mark.parametrize("azimuth", [25, 35, 45, 55])
def test_oblique_contact_and_angle_limit(axis, azimuth):
    center = np.array([6, 50, 50])
    mask = np.zeros(2*center+1, dtype=bool)
    for angle in np.deg2rad([azimuth-6, azimuth+6]):
        step = np.rint(45*np.array([0, np.sin(angle), np.cos(angle)])).astype(int)
        mask[line_nd(center-step, center+step, endpoint=True)] = True
    mask = ndi.distance_transform_edt(~mask) <= 2
    box = ndi.find_objects(mask.astype(int))[0]
    mask = np.moveaxis(mask[box], 2, axis)
    pair = shallow.recover(mask, np.ones(3), 35, 8)
    assert len(pair) == 2
    assert all(mask[tuple(p.T)].all() for p in pair)
    assert shallow.recover(mask, np.ones(3), 0, 8) is None
    np.moveaxis(mask, axis, 0)[mask.shape[axis]//2] = False
    assert shallow.recover(mask, np.ones(3), 35, 8) is None
