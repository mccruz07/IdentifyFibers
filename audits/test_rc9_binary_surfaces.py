"""Face-only contacts in calibrated 3D binary masks."""
from itertools import permutations

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import volume
from identifyfibers_engine.binary_contacts import resolve_diagonals

CFG = volume.Settings3D(.24, .6, 0.)
PITCH = np.array([.13, .1, .1])


def partition(mask):
    components, count = ndi.label(mask, structure=np.ones((3, 3, 3)))
    assert count == 1
    resolve_diagonals(components, count, PITCH, CFG)
    np.testing.assert_array_equal(components > 0, mask)
    return components


def cross(height):
    z, y, x = np.indices((17, 43, 47))
    a = ((z - 4)**2 + (y - 20)**2 <= 4) & (x >= 2) & (x <= 44)
    b = ((z - height)**2 + (x - 25)**2 <= 4) & (y >= 2) & (y <= 40)
    return a, b


@pytest.mark.parametrize("order", list(permutations(range(3))))
def test_face_touching_cylinders_have_independent_ids(order):
    a, b = [obj.transpose(order) for obj in cross(9)]
    mask = a | b
    assert ndi.label(mask)[1] == 1
    image = a * .6 + b * .8
    result = volume.analyze_volume(image, PITCH[list(order)], CFG, binary=mask)
    assert len(result.fibers) == 2
    for obj in (a, b):
        assert len(np.unique(result.labels[obj])) == 1
    np.testing.assert_array_equal(result.labels > 0, mask)


def test_an_in_plane_x_keeps_its_junction():
    a, b = cross(4)
    assert partition(a | b).max() == 1


@pytest.mark.parametrize('gap', [1, 2, 8])
@pytest.mark.parametrize('width', [1, 2, 3])
def test_h_tether_remains_one_network(gap, width):
    m = np.zeros((13, 27, 43), bool)
    m[4:9, 3:8, 2:41] = True
    m[4:9, 8+gap:13+gap, 2:41] = True
    m[6:6+width, 8:8+gap, 20:20+width] = True
    assert partition(m).max() == 1


@pytest.mark.parametrize('case', ['end', 'side', 'loop', 'arm', 'rim'])
def test_terminal_attachments_and_rims_remain_connected(case):
    m = np.zeros((13, 33, 58), bool)
    if case == 'end':
        m[4:9, 4:9, 3:25] = True
        m[4:9, 4:9, 27:54] = True
        m[6, 6, 25:27] = True
    else:
        m[4:9, 4:9, 3:54] = True
        if case == 'side':
            m[4:9, 10:29, 25:30] = True
            m[6, 9, 27] = True
        if case == 'arm':
            m[6, 9:23, 27] = True
        if case in ('loop', 'rim'):
            m[4:9, 12:17, 3:54] = True
            m[5:7, 9:12, [5, 49]] = True
            if case == 'rim':
                m = np.roll(m, -4, axis=0)[:5]
    assert partition(m).max() == 1


def test_two_separate_contact_zones_do_not_cut_a_loop():
    z, y, x = np.indices((17, 34, 65))
    a = ((z - 4)**2 + (y - 16)**2 <= 4) & (x >= 2) & (x <= 62)
    height = np.where((abs(x - 16) <= 1) | (abs(x - 49) <= 1), 9, 10)
    b = ((z - height)**2 + (y - 16)**2 <= 4) & (x >= 2) & (x <= 62)
    assert ndi.label(ndi.binary_erosion(a | b))[1] == 2
    assert partition(a | b).max() == 1


def test_face_contact_without_an_isolated_shaft_tip_is_intensity_independent():
    a, b = cross(9)
    mask = a | b
    control = volume.analyze_volume(mask.astype(float), PITCH, CFG, binary=mask)
    random = np.random.default_rng(23).random(mask.shape)
    test = volume.analyze_volume(random, PITCH, CFG, binary=mask)
    np.testing.assert_array_equal(control.labels, test.labels)
    np.testing.assert_array_equal(test.labels > 0, mask)
    assert np.isclose(sum(f['IntensityIntegrated'] for f in test.fibers), random[mask].sum())
