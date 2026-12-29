"""Ridge continuation and parent-crop regression cases for the 2D tracer."""
import numpy as np

from identifyfibers_engine import fire2d


def test_flat_ridge_crop_uses_full_image_coordinates():
    mask = np.zeros((80, 185), bool)
    mask[30:35, 24:155] = True
    mask[12:65, 69:74] = True
    anchor = (12, 24)
    paths, d, seeds = fire2d.trace_network(mask)
    roi = np.s_[12:65, 24:155]
    clipped, crop_d, crop_seeds = fire2d.trace_network(mask[roi], origin=anchor)
    np.testing.assert_array_equal(crop_seeds + anchor, seeds)
    np.testing.assert_array_equal(crop_d, d[roi])
    assert len(paths) == len(clipped) > 0
    for full, local in zip(paths, clipped):
        np.testing.assert_array_equal(local + anchor, full)


def test_long_fiber_keeps_both_tips_across_many_seeds():
    mask = np.zeros((30, 512), bool)
    mask[12:17, :] = True
    paths, _, seeds = fire2d.trace_network(mask)
    assert len(seeds) > 30
    assert len(paths) == 1
    expected = np.column_stack((np.full(512, 14), np.arange(511, -1, -1)))
    np.testing.assert_array_equal(paths[0], expected)


def test_visited_pixels_force_a_different_continuation():
    mask = np.ones((9, 9), bool)
    center, heading = (4, 4), np.array([0., 1.])
    alternatives = [np.array([4, 6]), np.array([5, 6])]

    def peaks_at(point, radius, all_foreground):
        return alternatives if radius == 2 else []

    args = (center, heading, mask.astype(float), mask, {1: .2, 2: .8}, peaks_at)
    assert fire2d._next_step(*args)[0] == (4, 6)
    previous = {(4, 6)}
    assert fire2d._next_step(*args, previous)[0] == (5, 6)
    assert fire2d._next_step(*args, previous | {(5, 6)})[0] is None
