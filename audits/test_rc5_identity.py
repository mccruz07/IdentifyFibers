"""Geometry regressions for thin fibers and long common trunks."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line

from identifyfibers_engine.fire2d import trace_network
from identifyfibers_engine.path_identity import resolve_shared_tails, resolve_shared_segments


@pytest.mark.parametrize("transpose", [False, True])
def test_two_thin_strands_with_background_between_are_both_recovered(transpose):
    mask = np.zeros((52, 131), bool)
    mask[[21, 25], 7:121] = True
    if transpose:
        mask = mask.T
    paths, _, _ = trace_network(mask)
    assert len(paths) == 2
    ownership = np.zeros(mask.shape, int)
    for path in paths:
        np.add.at(ownership, tuple(path.T), 1)
    np.testing.assert_array_equal(ownership, mask.astype(int))


@pytest.mark.parametrize("stop", [210, 415])
def test_lengthening_the_common_trunk_cannot_erase_a_supported_arm(stop):
    mask = np.zeros((110, 421), bool)
    mask[55, 5:stop] = True
    mask[line(55, 100, 40, 50)] = True
    mask = ndi.binary_dilation(mask, iterations=2)
    paths, distance, _ = trace_network(mask)
    paths, _ = resolve_shared_tails(paths, distance, mask)
    paths, _ = resolve_shared_segments(paths, distance, mask)
    assert len(paths) == 2
    assert sum(np.any(p[:, 0] <= 40) for p in paths) == 1
    assert sum(np.any(p[:, 1] <= 5) for p in paths) == 1
    assert sum(np.any(p[:, 1] >= stop-1) for p in paths) == 1
    # Every transverse section beyond the junction has just one owner.
    for x in range(110, stop):
        assert sum(np.any(p[:, 1] == x) for p in paths) == 1
