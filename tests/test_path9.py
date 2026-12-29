"""Exercise the public shared-segment pass with non-unit sample spacing."""

import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine.path_identity import resolve_shared_segments


def _row(y, xs):
    return np.column_stack((np.full(len(xs), y), xs))


def _resolve(paths, minimum=0.):
    mask = np.zeros((16, 24), bool)
    mask[6:8, :] = True
    distance = ndi.distance_transform_edt(mask)
    labels, _ = ndi.label(mask)
    return resolve_shared_segments(paths, distance, mask, minimum, components=labels)


@pytest.mark.parametrize("xs,minimum,expected", [
    ([3, 5, 7, 9, 10], 0., 0),  # five samples, only 7 px
    ([3, 5, 7, 9, 11], 8., 1),  # both limits exactly met
    ([3, 5, 7, 9, 11], 9., 0),  # neither candidate can win
    ([3, 6, 9, 12], 0., 0),     # neither has five matched samples
])
def test_short_polylines_keep_arc_and_support_requirements(xs, minimum, expected):
    a, b = _row(6, xs), _row(7, xs)
    fixed, resolved = _resolve([b[::-1], a], minimum)
    assert resolved == expected
    assert len(fixed) == 2 - expected
    np.testing.assert_array_equal(fixed[0], a)


@pytest.mark.parametrize("sparse_row", [6, 7])
def test_reciprocal_path_can_have_fewer_samples_in_either_sort_position(sparse_row):
    sparse = _row(sparse_row, range(3, 13, 3))
    dense = _row(13 - sparse_row, range(3, 13))
    # Equal lengths and turns. The existing geometric tie break keeps row 6.
    winner = sparse if sparse_row == 6 else dense
    for paths in ([sparse, dense], [dense[::-1], sparse[::-1]]):
        fixed, resolved = _resolve(paths)
        assert resolved == 1 and len(fixed) == 1
        np.testing.assert_array_equal(fixed[0], winner)


def test_sparse_segment_outside_matching_corridor_is_not_erased():
    sparse = _row(6, [3, 5, 7, 9, 11])
    sparse[2, 0] = 2
    dense = _row(7, range(3, 12))
    fixed, resolved = _resolve([dense, sparse])
    assert resolved == 0 and len(fixed) == 2
