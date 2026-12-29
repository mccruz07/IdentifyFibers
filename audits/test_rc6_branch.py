"""Stitching fragments must not add backtracks to the measured length."""
import numpy as np
import pytest
from skimage.draw import line

from identifyfibers_engine.fire2d import _join


def _line(a, b):
    return np.column_stack(line(*a, *b))


def _length(p):
    return np.linalg.norm(np.diff(p, axis=0), axis=1).sum()


@pytest.mark.parametrize("diagonal", [False, True])
@pytest.mark.parametrize("overlap", [0, 1, 2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_overlapping_tips_reconstruct_one_straight_path(diagonal, overlap, reverse):
    axis = _line((5, 5), (45 if diagonal else 5, 45))
    pieces = [axis[:20], axis[20-overlap:]]
    if reverse:
        pieces = [pieces[1][::-1], pieces[0]]
    mask = np.zeros((52, 52), bool)
    mask[tuple(axis.T)] = True
    paths = _join(pieces, mask, 35, 5)
    assert len(paths) == 1
    joined = paths[0]
    np.testing.assert_array_equal(joined if joined[0, 1] == 5 else joined[::-1], axis)
    assert _length(joined) == pytest.approx(_length(axis))


def test_repeated_stitches_at_a_branch_keep_the_side_arm_separate():
    axis = _line((25, 5), (25, 75))
    side = _line((25, 25), (5, 25))
    pieces = [axis[:21], axis[19:51], axis[49:], side]
    mask = np.zeros((32, 81), bool)
    mask[tuple(axis.T)] = True
    mask[tuple(side.T)] = True
    paths = _join(pieces, mask, 35, 5)
    assert len(paths) == 2
    assert sorted(_length(q) for q in paths) == [20, 70]
    assert {frozenset(map(tuple, q)) for q in paths} == {
        frozenset(map(tuple, side)), frozenset(map(tuple, axis))}
