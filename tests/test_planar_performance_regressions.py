"""Geodesic ownership and path queries across spatial-index boundaries."""
import numpy as np
import pytest

from identifyfibers_engine.geometry import partition_regions
from identifyfibers_engine.spatial import PathBoxes


@pytest.mark.parametrize('uniform', [True, False])
def test_simultaneous_frontiers_match_small_scalar_partitions(uniform):
    # 160 markers per tile use the scalar queue. Four identical, disconnected
    # tiles cross the batching threshold, with the same intensity percentiles.
    shape = (68, 132)
    mask = np.zeros(shape, bool)
    mask[2:-2, 2:-2] = True
    mask[12:55, 66] = False
    markers = np.zeros(shape, np.int32)
    markers[16, 25:105] = 9
    markers[48, 25:105] = 2
    markers[~mask] = 0
    y, x = np.indices(shape)
    image = np.ones(shape) if uniform else (x + 3*y) % 23
    tensor = None if uniform else (np.full(shape, .4), np.full(shape, .2), np.full(shape, .1))
    expected = partition_regions(mask, markers, image, tensor)
    repeat = lambda a: np.tile(a, (2, 2))
    tensor4 = None if tensor is None else tuple(repeat(a) for a in tensor)
    actual = partition_regions(repeat(mask), repeat(markers), repeat(image), tensor4)
    np.testing.assert_array_equal(actual, repeat(expected))
    assert expected[32, 35] == 2 if uniform else expected[32, 35] in (2, 9)


def test_index_includes_closed_margin_and_removes_old_extent():
    boxes = PathBoxes()
    for index, path in enumerate(([[63, 63], [61, 61]], [[64, 64], [65, 65]], [[67, 68], [71, 72]])):
        boxes.insert(index, np.asarray(path))
    assert list(boxes.neighbors(0, 1)) == [1]
    assert list(boxes.neighbors(0, 4)) == [1]
    boxes.remove(1)
    boxes.insert(1, np.array([[2, 5], [1, 4]]))
    assert list(boxes.neighbors(0, 4)) == []
