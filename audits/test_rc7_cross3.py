"""Shallow X must not convert other four-arm topologies to crossings."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line_nd
from identifyfibers_engine import volume as v


def generate(case):
    mask = np.zeros((19, 65, 95), bool)

    def line(y, x, end_y, end_x):
        mask[line_nd((9, y, x), (9, end_y, end_x), endpoint=True)] = True

    if case in ('parallel', 'H'):
        line(27, 4, 27, 90)
        line(37, 4, 37, 90)
        if case == 'H':
            line(27, 48, 37, 48)
    elif case == 'X':
        line(27, 4, 37, 90)
        line(37, 4, 27, 90)
    else:
        line(32, 25, 32, 70)
        for i in (-1, 1):
            line(32, 25, 32 + 6 * i, 5)
            if case == 'doubleY':
                line(32, 70, 32 + 6 * i, 90)
    return ndi.distance_transform_edt(~mask) <= 2


@pytest.mark.parametrize('case,n', [('X', 2), ('parallel', 2), ('H', 3), ('Y', 2), ('doubleY', 3)])
def test_long_stem_controls(case, n):
    mask = generate(case)
    result = v.analyze_volume(mask.astype(float), (1, 1, 1), v.Settings3D(1., 8., 3), binary=mask)
    assert len(result.fibers) == n
    for fiber in result.fibers:
        path = np.asarray(fiber['path'], dtype=int)
        assert np.all(mask[tuple(path.T)])
        assert np.max(np.abs(np.diff(path, axis=0))) <= 1
        if case == 'X':
            assert np.prod(path[[0, -1], 1] - 32) < 0
            assert np.prod(path[[0, -1], 2] - 47) < 0
        if case in ('parallel', 'H'):
            assert path[0, 1] == path[-1, 1] or path[0, 2] == path[-1, 2]
