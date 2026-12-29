"""Bridge topologies that can present four apparently compatible end arms."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line_nd

from identifyfibers_engine.volume import Settings3D, analyze_volume


def make_component(shape, pitch, tilt, azimuth):
    center = np.array([18, 54, 54])
    z, a = np.deg2rad([tilt, azimuth])
    longitudinal = np.array([np.sin(z), np.cos(z)*np.sin(a), np.cos(z)*np.cos(a)])
    transverse = np.array([0., np.cos(a), -np.sin(a)])
    core = np.zeros(2*center + 1, bool)
    tips = []

    def vector(delta):
        return np.rint(delta/pitch).astype(int)

    def segment(p, q):
        core[line_nd(p, q, endpoint=True)] = True

    for sign in (-1, 1):
        length = vector(45*longitudinal)
        if shape == "H":
            offset = vector(4*sign*transverse)
            start, end = center+offset-length, center+offset+length
            segment(start, end)
            segment(center, center+offset)
        elif shape == "doubleY":
            offset = vector(5*sign*transverse)
            start, end = center+offset-length, center+offset+length
            branch = vector(25*longitudinal)
            segment(start, center-branch)
            segment(center-branch, center+branch)
            segment(center+branch, end)
        else:
            arm = vector(45*(longitudinal+sign*transverse)/np.sqrt(2))
            start, end = center-arm, center+arm
            segment(start, end)
        tips.extend((start, end))
    radius = 1.5 if shape == "X" else 2.
    return ndi.distance_transform_edt(~core, sampling=pitch) <= radius, np.array(tips)


@pytest.mark.parametrize("shape,step,tilt,azimuth", [
    ("H", 1., 15, 30),
    ("H", 2., 0, 20),
    ("doubleY", 1., 0, 10),
    ("doubleY", 2., 15, 10),
    ("X", 1., 0, 17),
    ("X", 2., 0, 17),
])
def test_native_continuation(shape, step, tilt, azimuth):
    pitch = np.array([step, 1., 1.])
    mask, tips = make_component(shape, pitch, tilt, azimuth)
    cfg = Settings3D(1, 8, 15, max_angle=90 if shape == "X" else 35)
    result = analyze_volume(mask.astype(float), pitch, cfg, binary=mask)
    pairs = []
    for item in result.fibers:
        path = item["path"]
        assert np.all(mask[tuple(path.T)])
        dist = np.linalg.norm((path[[0, -1], None] - tips)*pitch, axis=-1)
        if np.all(dist.min(axis=1) <= 4):
            pairs.append(tuple(sorted(dist.argmin(axis=1))))
    if shape == "doubleY":
        assert result.fibers
        # A single constant-caliber trunk cannot justify two through paths.
        assert len(pairs) < 2
    else:
        assert sorted(pairs) == [(0, 1), (2, 3)]
