"""Exhaustive decisions for small FIRE cases and equivalence to full searches."""

from itertools import product

import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line

from identifyfibers_engine import fire2d as fire


def _check_pair(arms, d, angle, span, signal):
    mask = np.ones_like(d, dtype=bool)
    margin = 2 * float(d.max())
    pad = max(1, int(.8 * margin)) if d.dtype == np.float64 else None
    actual = fire._seed_pair(arms, mask, angle, span, d, margin, signal, pad)
    distinct = fire._deduplicate(arms, d, mask, margin, signal)
    expected = fire._join(distinct, mask, angle, span, d)
    assert len(actual) == len(expected)
    for a, b in zip(actual, expected):
        assert a.dtype == b.dtype and a.shape == b.shape
        assert a.tobytes() == b.tobytes()


def test_opposite_one_step_arm_may_still_be_a_duplicate():
    d = np.ones((19, 19))
    b = np.array([[9, 9], [9, 10]])
    a = np.array([[9, 9], [9, 8], [9, 7], [9, 6]])
    assert fire._opposed_duplicates(a, b, 1, d)
    # At 0 degrees blindly joining would add a pixel that must be dropped.
    got, = fire._seed_pair([b, a], d > 0, 0., 5, d, 2., None, 1)
    np.testing.assert_array_equal(got, a)
    b[1, 0] += 1
    assert not fire._opposed_duplicates(a, b, 1, d)
    _check_pair([b, a], d, 45., 5, None)


def test_local_distance_bound_is_strict_and_counts_all_allowed_misses():
    a = np.column_stack((np.full(7, 10), np.arange(10, 3, -1)))
    b = np.column_stack((np.full(5, 10), np.arange(10, 15)))
    # Five samples allow one miss. Being outside at the tip is insufficient
    # when the penultimate pixel lands exactly on the local tolerance.
    d = np.full((21, 21), 1.875)
    assert fire._opposed_duplicates(a, b, 1, d) is None
    d[10, 13] = 1.8
    assert fire._opposed_duplicates(a, b, 1, d) is False
    # A large transverse excursion can put the nearest sample elsewhere.
    b[:, 0] += np.arange(len(b))
    assert fire._opposed_duplicates(a, b, 1, d) is None


@pytest.mark.parametrize("dtype", [np.float64, np.float32])
def test_seed_pairs_match_full_duplicate_and_terminal_search(dtype):
    rng = np.random.default_rng(10111)
    signal = rng.random((49, 49))
    for n, m, sign in product((2, 3, 4, 5, 10, 15), (2, 3, 7, 15), (-1, 1)):
        for _ in range(3):
            arms = []
            for size, side in ((n, -1), (m, sign)):
                offset = np.r_[0, rng.integers(-1, 2, size - 1).cumsum()]
                arms.append(np.column_stack((offset, side * np.arange(size))) + 24)
            if rng.integers(2):
                arms = [a[:, ::-1] for a in arms]
            d = rng.uniform(.25, 4., signal.shape).astype(dtype)
            _check_pair(arms, d, rng.choice([0., 35., 90.]), int(rng.integers(1, 7)), signal)


def test_patch_moments_include_only_the_local_eight_connected_component():
    rng = np.random.default_rng(241)
    for size, density in product([(1, 1), (5, 3), (20, 22)], (0., .2, .5, 1.)):
        mask = rng.random(size) < density
        mask[0, 0] = mask[-1, -1] = True
        for view in (mask, mask[::-1, ::-1], mask.T):
            for seed in np.argwhere(view)[::3]:
                lo = np.maximum(seed - 4, 0)
                hi = np.minimum(seed + 5, view.shape)
                patch = view[lo[0]:hi[0], lo[1]:hi[1]]
                labels, _ = ndi.label(patch, np.ones((3, 3)))
                coords = np.argwhere(labels == labels[tuple(seed - lo)]) + lo - seed
                expected = np.linalg.eigh(coords.T @ coords)[1][:, -1]
                axis = fire._local_axis(tuple(map(int, seed)), memoryview(view))
                assert np.asarray(axis).tobytes() == expected.tobytes()


def test_prepared_ring_lookup_keeps_unrounded_keys_and_local_mask_checks():
    d = np.zeros((40, 40))
    # The two equal rounded maxima straddle the unrounded acceptance level.
    d[20, 8] = np.nextafter(.1, 0.)
    d[20, 18] = d[20, 28] = np.nextafter(.1, 1.)
    mask = np.ones_like(d, bool)
    mask[20, 27] = False
    lookup = fire._interior_peaks(d)
    for x, result in [(5, []), (15, [(20, 18)]), (25, [])]:
        assert fire._ring_candidates((20, x), 3, d, mask, interior=lookup) == result
    rng = np.random.default_rng(11)
    d = np.ascontiguousarray(rng.uniform(0, 5, (49, 59)))
    lookup = fire._interior_peaks(d)
    mask = rng.random(d.shape) > .05
    for r, p in product(range(1, 17), ((23, 22), (0, 0), (4, 5), (30, 31))):
        expected = fire._ring_candidates(p, r, d, mask)
        assert fire._ring_candidates(p, r, d, mask, interior=lookup) == expected


@pytest.mark.parametrize("radius", [1, 3])
def test_directional_cutoff_at_axial_and_oblique_ties(radius):
    center = (5, 5)
    d = np.ones((11, 11))
    d[center] = 1.4
    mask = d > 0
    peaks = [tuple(center + delta) for delta in fire._ring_offsets(radius)]
    vectors = [fire._unit(*(np.subtract(point, center))) for point in peaks]

    def lookup(point, r, all_foreground):
        return peaks if r == radius else ()

    for direction in vectors:
        scores = [float(direction.dot(unit)) for unit in vectors]
        for limit in (.5, max(scores), np.nextafter(max(scores), np.inf)):
            seen = {peaks[int(np.argmax(scores))]}
            expected = None
            for i in sorted(range(len(peaks)), key=lambda j: (-scores[j], peaks[j])):
                if scores[i] < limit:
                    break
                rr, cc = line(*center, *peaks[i])
                pixels = tuple(zip(rr[1:], cc[1:]))
                if seen.isdisjoint(pixels):
                    expected = peaks[i]
                    heading = direction + vectors[i]
                    heading /= np.sqrt(heading.dot(heading))
                    break
            got, new_heading, step = fire._next_step(
                center, direction, d, mask, dict.fromkeys(range(1, 4), limit), lookup, seen)
            assert got == expected
            if got is not None:
                assert new_heading.tobytes() == heading.tobytes() and step == pixels
