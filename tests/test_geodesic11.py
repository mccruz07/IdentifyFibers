"""Require exact heap arrivals and raster tie resolution in accelerated routes."""
from math import inf

import numpy as np
import pytest

from identifyfibers_engine import geodesic as geo


def _lookup(grid):
    lookup = np.full(grid.size, -1, dtype=np.int32)
    lookup[grid.sites] = np.arange(grid.sites.size, dtype=np.int32)
    return lookup


@pytest.mark.parametrize("shape,pitch", [
    ((39, 28), (.29, .17)),
    ((9, 12, 15), (.8, .25, .25)),
    ((1, 31, 28), (.8, .25, .11)),
])
@pytest.mark.parametrize("uniform", [True, False])
def test_csr_binary64_arrivals_and_ordered_path(shape, pitch, uniform):
    rng = np.random.default_rng(906)
    cost = np.ones(shape) if uniform else rng.uniform(.05, 1.93, shape)
    cost[rng.random(shape) < .22] = np.inf
    cost[rng.random(shape) < .02] = np.nan
    cost = cost[::-1]
    grid = geo._Grid(cost, pitch)
    assert geo._use_csr(grid)
    lookup = _lookup(grid)
    graph = geo._graph(grid, lookup)
    assert graph.nnz <= len(grid.sites)*len(grid.steps)//2
    start = int(grid.sites[0])
    expected, parents = grid.search(start)
    ref = np.array([expected.get(k, inf) for k in grid.sites])
    actual = geo.dijkstra(graph, directed=False, indices=lookup[start])
    np.testing.assert_array_equal(actual.view('u8'), ref.view('u8'))
    end = max(expected, key=expected.get)
    np.testing.assert_array_equal(geo._sparse_path(grid, start, end), grid.trace(parents, end))


@pytest.mark.parametrize("shape,pitch", [((5, 5), None), ((3, 3, 3), (1., .29, .29))])
def test_direct_sparse_routes_for_every_ordered_pair_around_a_hole(shape, pitch):
    # These tiny grids normally take the heap. Exercise CSR itself because
    # SciPy can choose a different shortest path with the same total cost.
    cost = np.ones(shape)
    cost[tuple(n//2 for n in shape)] = np.inf
    grid = geo._Grid(cost, pitch)
    sites = grid.sites.tolist()
    for start in sites:
        _, parents = grid.search(start)
        for end in sites:
            if start != end:
                actual = geo._sparse_path(grid, start, end)
                np.testing.assert_array_equal(actual, grid.trace(parents, end))


def test_double_sweep_reuses_graph_and_resolves_tied_targets(monkeypatch):
    cost = np.ones((9, 11, 23))
    cost[:, :, 15] = np.inf
    targets = np.zeros_like(cost, dtype=bool)
    targets[4, 5, [0, 14, 15, 22]] = True
    seed, pitch = (4, 5, 7), (1., .3, .3)
    graphs = []
    original = geo.dijkstra

    def record(graph, **kw):
        graphs.append(graph)
        return original(graph, **kw)

    def reject(*args, **kwargs):
        pytest.fail("The positive, well-scaled sweep should use CSR")

    monkeypatch.setattr(geo, "dijkstra", record)
    monkeypatch.setattr(geo._Grid, "search", reject)
    actual = geo.double_sweep(cost, seed, targets, pitch)
    assert len(graphs) == 2 and graphs[0] is graphs[1]
    np.testing.assert_array_equal(actual, [[4, 5, x] for x in range(15)])


@pytest.mark.parametrize("low", [0., 1.e-22, np.nextafter(0., 1.)])
def test_absorbed_steps_use_ordered_heap(low, monkeypatch):
    cost = np.ones((8, 9, 10))
    cost[:, 3, 4:7] = low
    pitch = (.7, .24, .11)
    first, last = (0, 0, 0), (7, 8, 9)
    grid = geo._Grid(cost, pitch)
    assert geo._use_csr(grid) and geo._graph(grid, _lookup(grid)) is None
    _, parents = grid.search(grid.key(first))

    def reject(*args, **kwargs):
        pytest.fail("Do not send zero or numerically extreme edges to SciPy")

    monkeypatch.setattr(geo, "dijkstra", reject)
    np.testing.assert_array_equal(geo.shortest_path(cost, first, last, pitch),
                                  grid.trace(parents, grid.key(last)))


def test_small_thin_and_oversized_graphs_use_the_heap():
    assert not geo._use_csr(geo._Grid(np.ones((5, 6, 6)), None))
    assert not geo._use_csr(geo._Grid(np.ones((720, 1, 1)), None))
    assert not geo._use_csr(geo._Grid(np.ones((50, 50, 50)), None))
    a = np.full((160, 160), np.inf)
    a[80] = 1.
    # A long, sparse crop also skips the direct-address heap tables.
    grid = geo._Grid(a, None)
    assert grid.size > 48 * grid.sites.size
    np.testing.assert_array_equal(geo.shortest_path(a, (80, 0), (80, 159)),
                                  [[80, j] for j in range(160)])


def test_disconnected_targets_and_missing_sparse_solver(monkeypatch):
    cost = np.ones((40, 40))
    cost[18] = np.nan
    seed, pitch = (2, 2), (1., 1.)
    targets = np.indices(cost.shape)[0] > 18
    assert geo.shortest_path(cost, seed, (35, 35)) is None
    assert geo.double_sweep(cost, seed, targets, pitch).shape == (0, 2)
    targets[:] = True
    route = geo.double_sweep(cost, seed, targets, pitch)
    monkeypatch.setattr(geo, "dijkstra", None)
    np.testing.assert_array_equal(route, geo.double_sweep(cost, seed, targets, pitch))


def test_nearby_endpoints_allow_early_termination(monkeypatch):
    cost = np.ones((20, 20, 20))

    def reject(*args, **kwargs):
        pytest.fail("Adjacent endpoints should not require a whole-volume graph")

    monkeypatch.setattr(geo, "_graph", reject)
    a = np.array([1, 1, 2], dtype=np.uint16)
    b = np.array([1, 1, 3], dtype=np.uint16)
    np.testing.assert_array_equal(geo.shortest_path(cost, a, b), [a, b])
