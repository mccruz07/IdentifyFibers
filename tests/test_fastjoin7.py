"""Check that skipping other connected components preserves the traced geometry."""
import numpy as np
import pytest
from scipy import ndimage as ndi

from identifyfibers_engine import fire2d as fire
from identifyfibers_engine.path_identity import _arc


def _horizontal(y, x, length):
    return np.column_stack((np.full(length, y), np.arange(x, x+length)))


@pytest.mark.parametrize("n", [2, 3, 16, 17, 64, 65, 512])
def test_terminal_reach_is_exact_in_both_directions(n):
    # Diagonal steps make subtracting from the forward cumulative length
    # subtly different from accumulating backwards at boundary cutoffs.
    x = np.arange(n)
    path = np.column_stack((x // 2, x))
    for p in (path, path[::-1]):
        ref = _arc(p)
        points, tokens = fire._terminals([p], 5, None, None)
        expected = {}
        for side, dist in enumerate((ref, ref[-1]-ref)):
            for i in np.flatnonzero((dist <= 9.) & (dist < .4 * ref[-1])):
                expected[side, i] = dist[i]
        assert {(side, i): d for _, side, i, d in tokens} == expected
        np.testing.assert_array_equal(points, [p[i] for _, _, i, _ in tokens])


@pytest.mark.parametrize("n", [2, 3, 16, 17, 28])
def test_chain_order_unchanged_for_interleaved_components(n):
    # The large components exercise the spatial index. The neighboring rows
    # are very close but separated by an unobserved row of pixels.
    paths = [_horizontal(4, 2, 9)]
    for i in range(n):
        paths.extend([_horizontal(6, 2+5*i, 6), _horizontal(8, 2+5*i, 6)[::-1]])
    paths += [paths[1][::-1], _horizontal(10, 10, 6)]
    mask = np.zeros((16, n*5+20), bool)
    for p in paths:
        mask[tuple(p.T)] = True
    components, _ = ndi.label(mask, structure=np.ones((3, 3)))
    width = mask.astype(float)*2
    for operation, args in [(fire._deduplicate, (width, mask)),
                            (fire._join, (mask, 35., 5, width))]:
        all_pairs = operation(paths, *args)
        grouped = operation(paths, *args, components=components)
        assert len(grouped) == len(all_pairs)
        for p, q in zip(grouped, all_pairs):
            assert p.dtype == q.dtype
            np.testing.assert_array_equal(p, q)
        paths = grouped
    assert len(paths) == 4
    assert sorted(map(len, paths)) == [6, 9, 5*n+1, 5*n+1]


@pytest.mark.parametrize("diagonal", [False, True])
def test_adjacent_ends_need_both_foreground_pixels(diagonal):
    x = np.arange(2, 24)
    p = np.column_stack((x if diagonal else np.full_like(x, 5), x))
    mask = np.ones((28, 28), bool)
    for drop in (10, 11):
        m = mask.copy()
        m[tuple(p[drop])] = False
        assert len(fire._join([p[:11], p[11:]], m, 35., 5)) == 2
    got, = fire._join([p[:11], p[11:]], mask, 35., 5)
    np.testing.assert_array_equal(got, p)
