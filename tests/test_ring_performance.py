"""Preserve the circular peak and line semantics of the reference tracer."""
import numpy as np
from scipy.signal import find_peaks
from skimage.draw import line

from identifyfibers_engine.fire2d import _ray_offsets, _ring_peaks


def _tiled_reference(scores):
    rounded = scores.round(9)
    peak = scores.max()
    _, props = find_peaks(np.tile(rounded, 3), plateau_size=(1, None),
                          prominence=max(.02, .1 * peak))
    mid = (props["left_edges"] + props["right_edges"] + 1) // 2
    n = len(scores)
    idx = mid[(mid >= n) & (mid < 2 * n)] - n
    idx = idx[scores[idx] >= (.5 * peak if peak > 4 else .1)]
    return sorted(idx, key=lambda k: (-scores[k], k))


def test_short_circular_peaks_match_scipy():
    rng = np.random.default_rng(0)
    for template in ([3, 0, 1, 1, 0, 3, 3, 3], [2, 2, 1, 1, 1, 1, 1, 2],
                     [4, 3.6, 4, 2, 0, 2, 4, 4], [1] * 8):
        for start in range(len(template)):
            values = np.roll(np.asarray(template, float), start)
            assert _ring_peaks(values) == _tiled_reference(values)
    for radius in range(1, 17):
        for _ in range(8):
            values = rng.uniform(0, 6, 8 * radius)
            for scores in (values, values.round(), values.round(1)):
                assert _ring_peaks(scores) == _tiled_reference(scores)


def test_cached_ray_is_translation_invariant():
    for dy in range(-16, 17):
        for dx in range(-16, 17):
            ray = np.asarray(_ray_offsets(dy, dx))
            expected = np.column_stack(line(27, 30, 27 + dy, 30 + dx))
            np.testing.assert_array_equal(ray + (27, 30), expected)
