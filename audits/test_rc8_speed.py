"""Cheap bounds for tracing must preserve the original lattice decisions."""
import numpy as np
import pytest
from identifyfibers_engine import fire2d
from identifyfibers_engine.path_identity import _arc


def horizontal(y, x, n=10):
    return np.column_stack((np.full(n, y), np.arange(x, x + n)))


@pytest.mark.parametrize("shift,expected", [(3, 1), (4, 2), (-3, 1), (-4, 2)])
def test_overlap_at_four_fifths(shift, expected):
    # At shift 3, seven pixels coincide and one is one pixel away.
    base = horizontal(8, 10)
    other = horizontal(8, 10 + shift)
    kept = fire2d._deduplicate([base, other])
    assert len(kept) == expected
    np.testing.assert_array_equal(kept[0], base)


def test_local_radii_still_control_overlap():
    paths = [horizontal(y, 8) for y in (8, 11)]
    mask = np.ones((32, 32), bool)
    assert len(fire2d._deduplicate(paths, 2.0 * mask, mask)) == 1
    assert len(fire2d._deduplicate(paths, 1.5 * mask, mask)) == 2


def test_overlapping_boxes_can_exclude_impossible_match(monkeypatch):
    # The bounding boxes touch. Even with the largest permitted local
    # tolerance, fewer than 80% of points can match.
    def forbidden(*args, **kwargs):
        pytest.fail("The central-rank bound should exclude this pair")
    monkeypatch.setattr(fire2d, "cKDTree", forbidden)
    paths = [horizontal(8, 8), horizontal(8, 17)]
    assert len(fire2d._deduplicate(paths)) == 2


def test_arc_matches_original_distance_order():
    rng = np.random.default_rng(436)
    for n in [1, 2, 25, 500]:
        path = np.cumsum(rng.integers(-1, 2, (n, 2)), axis=0)
        ref = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
        np.testing.assert_array_equal(_arc(path), ref)
        np.testing.assert_array_equal(_arc(path[::-1]), np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path[::-1],axis=0),axis=1))])
