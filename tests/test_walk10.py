"""Exact checks on FIRE walks, their ordering and safe duplicate rejection."""
from itertools import permutations

import numpy as np
import pytest
from skimage.draw import line

from identifyfibers_engine import fire2d as fire


def _sorted_step(center, direction, peaks, distance, limit, seen):
    """Independent full sort, followed by a raster and visited-pixel veto."""
    candidates = []
    for point in peaks:
        delta = np.subtract(point, center).astype(float)
        unit = delta / np.linalg.norm(delta)
        cosine = float(direction.dot(unit))
        if cosine >= limit:
            candidates.append((-cosine, -distance[point], point, unit))
    for _, _, point, unit in sorted(candidates, key=lambda item: item[:3]):
        y, x = line(*center, *point)
        pixels = tuple(zip(y[1:], x[1:]))
        if seen.isdisjoint(pixels):
            heading = direction + unit
            heading /= np.sqrt(heading.dot(heading))
            return point, heading, pixels
    return None, None, ()


@pytest.mark.parametrize("radius", [1, 2, 3])
@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_online_ranking_preserves_sorted_ties_and_revisits(radius, dtype):
    center = (6, 6)
    peaks = [(6 + step, 6 + radius) for step in (-1, 0, 1)]
    d = np.ones((13, 13), dtype=dtype)
    d[center] = 1.4
    mask = np.ones_like(d, bool)
    direction = np.array([0., 1.])
    limit = .5
    for score in (1., np.nextafter(dtype(1), dtype(2))):
        d[peaks[-1]] = score
        for order in permutations(peaks):
            def lookup(point, r, all_foreground):
                return order if r == radius else ()

            for seen in (set(), {peaks[1]}, {(6, 7)}, set(peaks)):
                actual = fire._next_step(center, direction, d, mask,
                                         dict.fromkeys(range(1, 4), limit), lookup, seen)
                expected = _sorted_step(center, direction, peaks, d, limit, seen)
                assert actual[0] == expected[0] and actual[2] == expected[2]
                if expected[1] is None:
                    assert actual[1] is None
                else:
                    assert actual[1].dtype == expected[1].dtype
                    assert actual[1].tobytes() == expected[1].tobytes()


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_taper_respects_array_precision_and_history(dtype):
    center = (2, 2)
    d = np.zeros((5, 9), dtype=dtype)
    mask = np.zeros_like(d, bool)
    mask[2, 2:6] = True
    for value in (dtype(.15), np.nextafter(dtype(.15), dtype(1))):
        d[2, 2:6] = [2., 0., value, .05]
        accepted = (np.diff(d[2, 2:6]) <= .15).all()
        expected = ((2, 3), (2, 4), (2, 5)) if accepted else ()
        args = (center, np.array([0., 1.]), d, mask, {}, lambda *args: ())
        assert fire._next_step(*args)[2] == expected
        assert fire._next_step(*args, seen={(2, 4)})[2] == ()


def test_separation_proof_only_skips_impossible_duplicates():
    rng = np.random.default_rng(709)
    mask = np.ones((121, 121), bool)
    d = np.full(mask.shape, 1.25)
    pad = 2
    checked = fallback = 0
    for _ in range(300):
        paths = []
        for length in rng.integers(3, 50, 2):
            axis = rng.choice((-1, 1)) * np.arange(length)
            side = np.cumsum(rng.integers(-1, 2, length))
            path = np.column_stack((axis, side - side[0])) + 60
            paths.append(path if rng.integers(2) else path[:, ::-1])
        earlier = fire._separate_arms(paths, pad)
        if earlier is None:
            fallback += 1
            continue
        full = fire._deduplicate(paths, d, mask)
        assert len(earlier) == len(full) == 2
        assert all(a is b for a, b in zip(earlier, full))
        checked += 1
    assert checked and fallback


def test_separation_proof_requires_strictly_more_than_allowed_misses():
    # Shorter path has n=10, so two misses are still permitted. At the
    # boundary a tip four steps outside the box can prove only two misses.
    a = np.column_stack((np.arange(12), np.zeros(12, dtype=int)))
    b = a[:10].copy()
    b[-4:, 1] = [1, 2, 3, 4]
    assert fire._separate_arms([b, a], 2) is None
    b[-5:, 1] = [1, 2, 3, 4, 5]
    proved = fire._separate_arms([b, a], 2)
    assert proved[0] is a and proved[1] is b


def test_index_cache_depends_on_length_and_window_only():
    rng = np.random.default_rng(87)
    for size in (1, 5, 6, 127, 128, 129, 1024, 6):
        for window in (1, 5, 9):
            path = rng.integers(-40, 41, (size, 2))[::-1]
            i = np.arange(len(path))
            delta = path[np.minimum(i+window, size-1)] - path[np.maximum(i-window, 0)]
            expected = delta / np.maximum(np.linalg.norm(delta, axis=1)[:, None], 1e-12)
            assert fire._tangents(path, window).tobytes() == expected.tobytes()


@pytest.mark.parametrize("layout", ["flipped", "transposed", "strided"])
def test_walks_keep_order_on_noncontiguous_readonly_masks(layout):
    mask = np.zeros((84, 96), bool)
    mask[10:15, 4:84] = True
    mask[9:75, 42:49] = True
    mask[32:36, 25:68] = True
    mask[60:63, :94] = True
    view = {"flipped": mask[::-1, ::-1], "transposed": mask.T,
            "strided": mask[:, ::2]}[layout]
    assert not view.flags.c_contiguous
    view.setflags(write=False)
    paths, d, seeds = fire.trace_network(view)
    reference, rd, rseeds = fire.trace_network(np.ascontiguousarray(view))
    np.testing.assert_array_equal(seeds, rseeds)
    assert d.tobytes() == rd.tobytes()
    assert len(paths) == len(reference) > 0
    for actual, expected in zip(paths, reference):
        np.testing.assert_array_equal(actual, expected)
