"""Path geometry against an independent all-pairs reference and explicit ties."""

import numpy as np
import pytest
from scipy.sparse.csgraph import floyd_warshall

from identifyfibers_engine.geodesic import shortest_path, double_sweep


@pytest.mark.parametrize("shape,pitch", [
    ((9, 13), (1., 1.)),
    ((9, 13), (.26, .11)),
    ((5, 7, 4), (1., .29, .29)),
    ((1, 7, 13), (.6, .17, .31)),
])
def test_paths_minimize_the_integrated_cost(shape, pitch):
    rng = np.random.default_rng(183)
    values = rng.uniform(.1, 2., shape)
    values[rng.random(shape) < .38] = np.inf
    points = np.argwhere(np.isfinite(values))
    cost = values[tuple(points.T)]
    delta = points[:, None] - points[None]
    length = np.linalg.norm(delta * pitch, axis=-1)
    edges = length * (cost[:, None] + cost[None]) / 2
    edges[np.abs(delta).max(axis=-1) > 1] = np.inf
    expected = floyd_warshall(edges)
    for i, j in rng.integers(len(cost), size=(30, 2)):
        path = shortest_path(values, points[i], points[j], pitch)
        if not np.isfinite(expected[i, j]):
            assert path is None
            continue
        np.testing.assert_array_equal(path[[0, -1]], points[[i, j]])
        steps = np.diff(path, axis=0)
        assert np.all(np.abs(steps).max(axis=1) == 1)
        samples = values[tuple(path.T)]
        measured = np.linalg.norm(steps * pitch, axis=1) @ ((samples[1:] + samples[:-1]) / 2)
        np.testing.assert_allclose(measured, expected[i, j], rtol=2e-15, atol=0)


@pytest.mark.parametrize("dims", [2, 3])
def test_virtual_raster_border_never_connects_separate_faces(dims):
    shape = (5,)*dims
    a = np.full(shape, np.inf)
    start, stop = (1,)*(dims-1)+(4,), (1,)*(dims-2)+(2,0)
    a[start] = a[stop] = 1.
    assert shortest_path(a, start, stop) is None
    assert shortest_path(a, (0,)*dims, stop) is None
    assert shortest_path(a, start, (0,)*dims) is None
    np.testing.assert_array_equal(shortest_path(a, start, start), [start])
    assert not double_sweep(a, start, np.zeros(shape, bool), (1.,)*dims).size


def test_equal_arrival_is_independent_of_memory_layout():
    a = np.ones((3, 3))
    a[1, 1] = np.inf
    for b in (a, a.T, a[::-1, ::-1], np.asfortranarray(a)):
        path = shortest_path(b, (2, 2), (0, 0))
        np.testing.assert_array_equal(path, [(2, 2), (1, 2), (0, 1), (0, 0)])


def test_tie_3d_raster_order_with_anisotropic_spacing():
    a = np.ones((3, 3, 3))
    a[1, 1, 1] = np.inf
    expected = [(0,0,0), (0,0,1), (1,1,2), (2,2,2)]
    for b in (a, a.transpose(), a[:, ::-1]):
        result = shortest_path(b, (0,0,0), (2,2,2), (1., .29, .29))
        np.testing.assert_array_equal(result, expected)


def test_optical_sampling_changes_the_optimal_detour():
    c = np.full((3, 3, 5), np.inf)
    c[1, 1, [0,4]] = 1
    c[0, 1, 1:4] = .75
    c[1, 0, 1:4] = 1
    a, b = (1,1,0), (1,1,4)
    free = shortest_path(c, a, b)
    thick = shortest_path(c, a, b, (4., 1., 1.))
    assert np.all(free[1:-1, 0] == 0)
    assert np.all(thick[1:-1, 0] == 1)
    assert np.all(thick[1:-1, 1] == 0)


def test_geodesic_diameter_ignores_unreachable_summits():
    a = np.full((7, 6, 2), np.inf)
    a[1:6, 1, 0] = 2.
    a[6, 5, 0] = 1.
    sites = np.zeros_like(a, bool)
    sites[[1,5], 1, 0] = sites[6, 5, 0] = True
    path = double_sweep(a, (3, 1, 0), sites, (.4, .17, .17))
    np.testing.assert_array_equal(path, [[z,1,0] for z in range(1, 6)])


@pytest.mark.parametrize("pitch", [(1,), (1, 0), (-1, 1), (np.inf, 1), (1, np.nan)])
def test_invalid_sampling_is_rejected(pitch):
    with pytest.raises(ValueError):
        shortest_path(np.ones((3, 3)), (0,0), (2,2), pitch)
