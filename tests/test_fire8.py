"""The compact seed and repeat-pass paths must preserve FIRE ordering."""
import numpy as np
import pytest
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from identifyfibers_engine import fire2d as fire


def _same(left, right):
    assert len(left) == len(right)
    for a, b in zip(left, right):
        assert a.dtype == b.dtype
        np.testing.assert_array_equal(a, b)


@pytest.mark.parametrize("length", [2, 3, 4, 5, 16, 67])
@pytest.mark.parametrize("diagonal", [False, True])
def test_seed_join_agrees_with_unrestricted_cut_search(length, diagonal):
    # The first step turns, so moving the cut one pixel may alter the angle.
    mask = np.ones((160, 160), bool)
    d = mask.astype(float)
    i = np.arange(length)
    a = np.column_stack((80 + i, 80 + (i > 0) * int(diagonal)))
    b = np.column_stack((80 - i, np.full_like(i, 80)))
    for angle in (0., 5., 15., 25., 45., 90.):
        for arms in ([a, b], [b[:, ::-1], a[:, ::-1]]):
            args = arms, mask, angle, 2, d
            _same(fire._join(*args, seed_pair=True), fire._join(*args))


def test_bend_returning_to_seed_uses_general_search():
    a = np.array([[8, 8], [8, 9], [8, 10], [9, 10], [9, 9]])
    b = np.array([[8, 8], [8, 7], [8, 6], [8, 5]])
    assert fire._seed_join(a, b, 35., 3, np.ones((16, 16))) is None


@pytest.mark.parametrize("n", [255, 256, 513])
def test_pair_index_matches_ordered_distinct_endpoints(n):
    i = np.arange(n)
    points = np.column_stack((i // 35, i % 35)).tolist()
    tokens = [(int(k)//8, 0, 0, 0.) for k in i]
    expected = {(j,k) for j,k in cKDTree(points).query_pairs(1.5)
                if tokens[j][0] != tokens[k][0]}
    got = {(j,k) for j,k in fire._terminal_pairs(points, tokens, [None]*6)
           if tokens[j][0] != tokens[k][0]}
    assert got == expected


@pytest.mark.parametrize("joined", [True, False])
def test_repeated_dedup_retains_order_between_components(joined):
    mask = np.zeros((32, 64), bool)
    mask[5:10, 5:40] = True
    mask[20:25, 5:40] = True
    labels = ndi.label(mask, structure=np.ones((3, 3)))[0]
    d = mask.astype(float)
    paths = [np.column_stack((np.full(12,y), x+np.arange(12))) for y,x in (
        (7,5), (21,5), (7,17 if joined else 21), (23,5))]
    paths = fire._deduplicate(paths, d, mask, components=labels)
    args = paths, mask, 35., 4, d
    changed = set()
    compact = fire._join(*args, components=labels, changed_groups=changed)
    general = fire._join(*args, components=labels)
    assert changed == ({1} if joined else set())
    _same(compact, general)
    partial = fire._deduplicate(compact, d, mask, components=labels, changed_groups=changed)
    full = fire._deduplicate(general, d, mask, components=labels)
    _same(partial, full)
    if not changed:
        _same(compact, full)
