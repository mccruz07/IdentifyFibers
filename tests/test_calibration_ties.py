"""Regression tests for equal physical deflections in a sampled Y junction."""

import numpy as np

from identifyfibers_engine.volume import Settings3D, analyze_volume
from identifyfibers_engine.volume_trace import _graph, _ordered_paths


def pitches():
    typed = 0.001380
    converted = 13.8 * 1e-4
    assert np.nextafter(typed, np.inf) == converted
    return (np.full(3, p) for p in (typed, converted))


def test_six_voxel_y_uses_lexicographic_tie_break():
    # Both arms meet the stem at 30 degrees, since their integer displacements
    # are (-2, +1, 1) and (-2, -1, 1) versus (1, 0, -1) on a cubic grid.
    y = np.array([
        [0, 9, 2], [1, 9, 2], [2, 10, 1], [3, 10, 0], [1, 11, 2], [0, 11, 2],
    ])
    for step in pitches():
        for origin in ([0, 0, 0], [17, 29, 42]):
            p = y + origin
            paths = list(_ordered_paths(_graph(p), step, 35, 0.010))
            assert len(paths) == 2
            np.testing.assert_array_equal(paths[0], p[:4])
            np.testing.assert_array_equal(paths[1], p[[5, 4, 2]])


def test_equal_deflections_preserve_count_and_partition():
    # A 52-voxel Y. Selecting the other arm would make the short branch pass
    # the minimum length, changing the count without changing the occupied mask.
    b = np.zeros((47, 10, 6), bool)
    k = np.arange(3)
    b[k, k, 5] = True
    b[3:21, 3, 5] = True
    b[19:21, 9, 5] = True
    b[21, [4, 8], 4] = True
    b[22, [4, 8], 3] = True
    b[23, [5, 7], 3] = True
    b[24, 6, 2] = True
    b[25, 7, 1] = True
    b[26, 6, 1] = True
    b[27:, 7, 0] = True
    settings = Settings3D(width_min=0.010, width_max=0.010, min_length=0.036)
    results = [analyze_volume(b.astype("f"), step, settings, binary=b) for step in pitches()]
    assert [len(r.fibers) for r in results] == [1, 1]
    left, right = results
    np.testing.assert_array_equal(left.labels, right.labels)
    np.testing.assert_array_equal(left.centers, right.centers)
    np.testing.assert_array_equal(left.fibers[0]["path"], right.fibers[0]["path"])


def test_cubic_grid_owner_is_invariant_to_length_unit():
    """One route costs 1 + 1.5 + 2, the other 1 + 2 + 1.5 cells.

    The paths tie at voxel 3. Multiplying each edge by a pitch before the
    addition used to change that voxel's owner for adjacent float64 pitches.
    """
    from identifyfibers_engine.volume_geometry import assign
    image = np.array([0, 0, 0.25, 0.75, 1, 0.5, 0.5])[None, None, :]
    seeds = [np.array([[0, 0, 0]]), np.array([[0, 0, 6]])]
    for spacing in pitches():
        labels = assign(np.ones_like(image, bool), seeds, image, spacing)
        np.testing.assert_array_equal(labels[0, 0], [1, 1, 1, 1, 2, 2, 2])


def test_non_cubic_grid_preserves_physical_distance():
    from identifyfibers_engine.volume_geometry import assign
    mask = np.ones((3, 3, 4), bool)
    seeds = [np.array([[0, 1, 2]]), np.array([[1, 1, 0]])]
    for dz, owner in [(1., 1), (3., 2)]:
        labels = assign(mask, seeds, mask.astype('f'), np.array([dz, 1.0, 1.0]))
        assert labels[1, 1, 2] == owner
